"""How many tool calls the hosted server runs at once, and how many of them one
workspace may hold.

A sync tool runs on a thread of anyio's pool, which has 40, and a tool may hold
its thread for 35 s: 40 slow calls, from one workspace or from forty, made
every other caller wait. These stand the server up as it is deployed and send
it real HTTP over real sockets, because the pool belongs to the event loop the
server runs on, and a client that hangs up needs a connection to close.
"""
import json
import threading
import time

import pytest

mcp_mod = pytest.importorskip("mesharc.mcp", reason="needs the mcp extra")

import anyio  # noqa: E402
import httpx  # noqa: E402

from mesharc import MeshArcError  # noqa: E402

RESOURCE = "http://mcp.example.test/mcp"
OLD, NEW = "2025-06-18", "2026-07-28"


class _Api:
    """What stands in for the API: list_projects is held until `gate` opens."""

    def __init__(self):
        self.gate, self.lock = threading.Event(), threading.Lock()
        self.now = self.peak = self.asked = 0
        self.fails = False

    def list(self):
        with self.lock:
            self.now, self.asked = self.now + 1, self.asked + 1
            self.peak = max(self.peak, self.now)
        try:
            self.gate.wait(20)
            if self.fails:
                raise MeshArcError(500, "the API broke")
            return []
        finally:
            with self.lock:
                self.now -= 1


class _Caller:
    """One connection of one workspace. The token says which: `<org>.<who>`."""

    def __init__(self, http, token, version=OLD):
        self.http, self.token, self.version, self.session, self.n = http, token, version, None, 0

    async def send(self, method, params=None, id=None):
        params = dict(params or {})
        headers = {"Accept": "application/json, text/event-stream", "Authorization": "Bearer " + self.token,
                   "MCP-Protocol-Version": self.version}
        if self.version == NEW:
            # No handshake on this protocol: each request says who it is.
            params["_meta"] = {"io.modelcontextprotocol/protocolVersion": NEW,
                               "io.modelcontextprotocol/clientInfo": {"name": "selftest", "version": "0"},
                               "io.modelcontextprotocol/clientCapabilities": {}}
            headers["Mcp-Method"] = method
            if "name" in params:
                headers["Mcp-Name"] = params["name"]
        if self.session:
            headers["mcp-session-id"] = self.session
        body = {"jsonrpc": "2.0", "method": method, "params": params, **({"id": id} if id else {})}
        return await self.http.post("/mcp", json=body, headers=headers)

    async def ask(self, method, params=None, id=None):
        self.n += 1
        r = await self.send(method, params, id or self.n)
        assert r.status_code == 200, r.text
        data = [ln[5:] for ln in r.text.splitlines() if ln.startswith("data:") and ln[5:].strip()]
        self.session = self.session or r.headers.get("mcp-session-id")
        return json.loads(data[-1] if data else r.text)["result"]

    async def open(self):
        if self.version == OLD:
            await self.ask("initialize", {"protocolVersion": OLD, "capabilities": {},
                                          "clientInfo": {"name": "selftest", "version": "0"}})
            await self.send("notifications/initialized")
        return self

    async def call(self, tool="list_projects", args=None, id=None):
        return await self.ask("tools/call", {"name": tool, "arguments": args or {}}, id)


async def _until(what, seconds=5.0):
    """Wait for `what()` to be true; the assertion after it says what it was."""
    with anyio.move_on_after(seconds):
        while not what():
            await anyio.sleep(0.01)


@pytest.fixture
def hosted(monkeypatch):
    """`run(test)` runs `test(api, connect)` against the deployed server, with
    the API and its introspection answered in this process."""
    import uvicorn

    def run(test):
        api = _Api()

        class Stub:
            def __init__(self, token, base_url=None):
                self.projects = api

            def __enter__(self):
                return self

            def __exit__(self, *exc):
                return None

        async def introspect(token):
            return {"active": True, "scope": "read write", "client_id": "grant-" + token,
                    "org": token.split(".")[0], "exp": 4000000000, "aud": RESOURCE}

        monkeypatch.setattr(mcp_mod, "_HTTP", True)
        monkeypatch.setattr(mcp_mod, "_Shared", Stub)
        # authorize() rebinds the module's server: setattr puts it back.
        monkeypatch.setattr(mcp_mod, "server", mcp_mod.server)
        mcp_mod._CLIENTS.clear()
        verifier = mcp_mod.authorize("http://api.example.test", RESOURCE, "s3cret")
        monkeypatch.setattr(verifier, "_ask", introspect)
        app = mcp_mod.server.streamable_http_app(
            streamable_http_path="/mcp", transport_security=mcp_mod._transport_security(RESOURCE))
        serving = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=0, log_level="error"))
        thread = threading.Thread(target=serving.run, daemon=True)
        thread.start()
        until = time.monotonic() + 10
        while not serving.started and time.monotonic() < until:
            time.sleep(0.01)
        port = serving.servers[0].sockets[0].getsockname()[1]

        async def main():
            async with httpx.AsyncClient(base_url=f"http://127.0.0.1:{port}", timeout=30,
                                         limits=httpx.Limits(max_connections=None)) as http:
                try:
                    await test(api, lambda token, version=OLD: _Caller(http, token, version).open())
                finally:
                    api.gate.set()

        try:
            anyio.run(main)
        finally:
            serving.should_exit = True
            thread.join(10)
            mcp_mod._CLIENTS.clear()

    return run


def test_a_hundred_calls_run_together(hosted):
    async def test(api, connect):
        callers = [await connect(f"org{i}.a") for i in range(10)]
        async with anyio.create_task_group() as tg:
            for c in callers:
                for _ in range(10):
                    tg.start_soon(c.call)
            # A hundred calls take a slow machine a while to start.
            await _until(lambda: api.now >= 100, 15.0)
            together = api.now
            api.gate.set()
        assert together == 100

    hosted(test)


def test_the_pool_is_the_size_the_environment_says(hosted, monkeypatch):
    monkeypatch.setenv("MESHARC_MCP_CALLS", "3")

    async def test(api, connect):
        c = await connect("org.a")
        async with anyio.create_task_group() as tg:
            for _ in range(6):
                tg.start_soon(c.call)
            await _until(lambda: api.now >= 6, 1.0)
            api.gate.set()
        assert (api.peak, api.asked) == (3, 6), "three at a time, and the rest wait their turn"

    hosted(test)


@pytest.mark.parametrize("version", [OLD, NEW])
def test_a_workspace_past_its_share_is_told_at_once(hosted, monkeypatch, version):
    # A pool with no thread to spare: an answer that needed one would wait.
    monkeypatch.setenv("MESHARC_MCP_CALLS", "10")

    async def test(api, connect):
        one, other = await connect("org.a", version), await connect("org.b", version)
        async with anyio.create_task_group() as tg:
            for _ in range(10):
                tg.start_soon(one.call)
            await _until(lambda: api.now >= 10)
            assert api.now == 10
            with anyio.fail_after(3):
                # Another person's token, the same workspace.
                said = await other.call()
            assert said["isError"] is True
            assert said["structuredContent"] == {
                "error": "You already have 10 MeshArc calls running. Wait for one to finish, then try again.",
                "status": 429, "code": "too_many_calls", "request_id": None}
            assert json.loads(said["content"][0]["text"]) == said["structuredContent"]
            assert api.asked == 10, "a refused call must not reach the API"
            assert len(mcp_mod._CLIENTS) == 1, "nor get as far as a client of its own"
            api.gate.set()
        assert (await other.call()).get("isError") is not True, "and it works once they are done"

    hosted(test)


def test_the_share_is_the_workspaces_own_and_only_calls_count(hosted, monkeypatch):
    monkeypatch.setenv("MESHARC_MCP_CALLS_PER_WORKSPACE", "2")

    async def test(api, connect):
        full = await connect("org.a")
        async with anyio.create_task_group() as tg:
            for _ in range(2):
                tg.start_soon(full.call)
            await _until(lambda: api.now >= 2)
            assert "already have 2 " in (await full.call())["structuredContent"]["error"]
            # Signing in, listing tools, a ping and the metadata still answer.
            with anyio.fail_after(3):
                again = await connect("org.c")
                assert (await again.ask("tools/list"))["tools"]
                assert await again.ask("ping") == {}
                assert (await full.http.get("/.well-known/oauth-protected-resource/mcp")).status_code == 200
            # Another workspace is not held back by this one.
            tg.start_soon((await connect("else.a")).call)
            await _until(lambda: api.now >= 3)
            assert api.now == 3
            api.gate.set()

    hosted(test)


@pytest.mark.parametrize("version", [OLD, NEW])
def test_a_place_comes_back_however_a_call_ends(hosted, version):
    async def test(api, connect):
        c = await connect("org.a", version)

        async def all_ten_are_free(after):
            await _until(lambda: not mcp_mod._CALLS)
            assert mcp_mod._CALLS == {}, after
            api.gate.clear()
            async with anyio.create_task_group() as tg:
                for _ in range(10):
                    tg.start_soon(c.call)
                await _until(lambda: api.now >= 10)
                together = api.now
                api.gate.set()
            assert together == 10, after

        await all_ten_are_free("ten that answered")

        api.fails = True
        for _ in range(12):
            assert (await c.call())["structuredContent"]["error"]
        api.fails = False
        await all_ten_are_free("an API error")

        for _ in range(12):
            assert (await c.call("get_project", {"project_id": ["not", "an", "id"]}))["isError"] is True
        await all_ten_are_free("arguments the tool refuses")

        api.gate.clear()
        async with anyio.create_task_group() as tg:
            for _ in range(10):
                tg.start_soon(c.call)
            await _until(lambda: api.now >= 10)
            tg.cancel_scope.cancel()                      # closes the ten connections
        await anyio.sleep(0.2)
        # Nothing can stop a thread that is waiting on the API, so its place is
        # still taken: or hanging up and calling again would empty the pool.
        assert api.now == 10 and mcp_mod._CALLS == {"org": 10}
        api.gate.set()
        await all_ten_are_free("a client that hung up")

        if version == OLD:                                # NEW cancels by hanging up
            api.gate.clear()
            async with anyio.create_task_group() as tg:
                for i in range(10):
                    tg.start_soon(c.send, "tools/call", {"name": "list_projects", "arguments": {}}, 900 + i)
                await _until(lambda: api.now >= 10)
                for i in range(10):
                    await c.send("notifications/cancelled", {"requestId": 900 + i})
                api.gate.set()
            await all_ten_are_free("a cancelled call")

    hosted(test)


def test_a_call_cancelled_before_it_had_a_thread_gives_its_place_back(hosted, monkeypatch):
    monkeypatch.setenv("MESHARC_MCP_CALLS", "1")

    async def test(api, connect):
        c = await connect("org.a")
        async with anyio.create_task_group() as tg:
            tg.start_soon(c.call)
            await _until(lambda: api.now >= 1)
            tg.start_soon(c.send, "tools/call", {"name": "list_projects", "arguments": {}}, 900)
            await _until(lambda: mcp_mod._CALLS.get("org") == 2)
            await c.send("notifications/cancelled", {"requestId": 900})
            await _until(lambda: mcp_mod._CALLS.get("org") == 1)
            assert mcp_mod._CALLS == {"org": 1} and api.asked == 1
            api.gate.set()

    hosted(test)


@pytest.mark.parametrize("said, means", [(None, 100), ("", 100), ("many", 100), ("0", 1), ("-5", 1), ("7", 7)])
def test_a_bad_setting_is_never_no_calls_at_all(monkeypatch, said, means):
    if said is None:
        monkeypatch.delenv("MESHARC_MCP_CALLS", raising=False)
    else:
        monkeypatch.setenv("MESHARC_MCP_CALLS", said)
    assert mcp_mod._most("MESHARC_MCP_CALLS", mcp_mod.CALLS_DEFAULT) == means


def test_a_token_that_names_no_workspace_counts_on_its_own():
    """An API older than `org` in its introspection: two callers must not share
    one count for having no name."""
    from mcp.server.auth.middleware.auth_context import AuthenticatedUser, auth_context_var
    from mcp.server.auth.provider import AccessToken

    seen = set()
    for token in ("one", "two"):
        was = auth_context_var.set(AuthenticatedUser(
            AccessToken(token=token, client_id="g", scopes=[], claims={"org": None})))
        seen.add(mcp_mod._workspace())
        auth_context_var.reset(was)
    assert len(seen) == 2


def test_run_locally_nothing_is_counted_and_the_pool_is_left_alone():
    from mcp.server.mcpserver import MCPServer

    local = mcp_mod._build()
    assert local.settings.lifespan is None
    assert len(local.middleware) == len(MCPServer("plain").middleware)
