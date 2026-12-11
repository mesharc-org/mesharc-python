"""Notifications: `notify` in what the client sends, and the MCP tools that take
channels by name ("tell me on Slack")."""

import json

import pytest

from tests.test_client import scripted

CHANNELS = {"channels": [{"id": "inapp", "kind": "inapp", "name": "In the app"},
                         {"id": "email", "kind": "email", "name": "Email to members"},
                         {"id": "c1", "kind": "chat", "name": "Team Slack"}],
            "default": [{"channel": "inapp", "on": "every"}]}
TOLD = [{"channel": "c1", "on": "every"}]


def _sent(arc, i=0):
    return json.loads(arc.calls[i].content or b"{}")


def test_notify_channels_lists_the_channels_and_the_default():
    arc = scripted(CHANNELS)
    assert arc.notify_channels() == CHANNELS
    assert (arc.calls[0].method, arc.calls[0].url.path) == ("GET", "/api/v1/notify/channels")


def test_an_agent_run_a_follow_up_and_a_table_send_notify_only_when_given():
    run = {"id": "a1", "kind": "agent", "status": "queued", "data": None, "next": "/api/v1/agent/a1"}
    arc = scripted((202, run), (202, run), (202, run), (202, run),
                   (202, {"id": "b1", "kind": "agent-batch", "status": "queued"}))
    arc.agent("watch acme", notify=TOLD)
    arc.agent("no one told")
    arc.agent("tell when found", notify=[{"channel": "inapp", "on": "agent"}]).follow_up("and again", notify=TOLD)
    arc.agent_batches.start("{{url}}?", csv="url\nhttps://a.test/\n", max_credits_per_row=100, notify=TOLD)
    bodies = [_sent(arc, i) for i in range(len(arc.calls))]
    assert bodies[0]["notify"] == TOLD and "notify" not in bodies[1]
    assert (arc.calls[3].url.path, bodies[3]["notify"]) == ("/api/v1/agent/a1/follow-up", TOLD)
    assert (arc.calls[4].url.path, bodies[4]["notify"]) == ("/api/v1/agent/batch", TOLD)


def test_monitors_and_projects_send_notify_and_an_empty_list_turns_it_off():
    arc = scripted({"id": "m1"}, {"id": "m1"}, (201, {"id": "p1"}))
    arc.monitors.create("search", {"query": "acme"}, "daily", notify=TOLD)
    arc.monitors.update("m1", notify=[])
    arc.projects.create("https://acme.test/", notify=TOLD)
    assert [_sent(arc, i).get("notify") for i in range(3)] == [TOLD, [], TOLD]


mcp_mod = pytest.importorskip("mesharc.mcp", reason="needs the mcp extra")


class _Run:
    def __init__(self):
        self.id, self.envelope = "a1", {"id": "a1", "kind": "agent", "status": "queued", "data": None}

    def refresh(self):
        return None


class _Monitors:
    def __init__(self):
        self.made = []

    def create(self, kind, request, schedule, **kw):
        self.made.append(kw)
        return {"id": "m1", "kind": kind, "schedule": schedule, "status": "active"}


class _Client:
    def __init__(self):
        self.agent_calls, self.monitors = [], _Monitors()

    def notify_channels(self):
        return CHANNELS

    def agent(self, prompt, **kw):
        self.agent_calls.append(kw)
        return _Run()

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return None


@pytest.fixture
def client(monkeypatch):
    c = _Client()
    monkeypatch.setattr(mcp_mod, "_client", lambda: c)
    return c


def test_run_agent_names_channels_as_a_person_says_them(client):
    mcp_mod.run_agent("Tell me if Acme's Pro drops below $40", notify=["team slack", "In the app"],
                      notify_when="agent")
    mcp_mod.run_agent("no one told")
    assert client.agent_calls[0]["notify"] == [{"channel": "c1", "on": "agent"}, {"channel": "inapp", "on": "agent"}]
    assert client.agent_calls[1]["notify"] is None


def test_an_unknown_channel_name_is_refused_with_the_names_there_are(client):
    out = mcp_mod.run_agent("p", notify=["Telegram"])
    assert out["code"] == "validation" and "'Team Slack'" in out["error"] and "Telegram" in out["error"]
    assert client.agent_calls == []


def test_create_monitor_tells_named_channels_and_keeps_agent_for_an_agent_monitor(client):
    mcp_mod.create_monitor("search", "daily", query="acme", notify=["Team Slack"], notify_when="change")
    mcp_mod.create_monitor("agent", "daily", prompt="Acme's Pro price", urls=["https://acme.test/"],
                           notify=["In the app"], notify_when="agent")
    refused = mcp_mod.create_monitor("search", "daily", query="acme", notify=["In the app"], notify_when="agent")
    mcp_mod.create_monitor("search", "weekly", query="other")
    assert [m["notify"] for m in client.monitors.made] == [
        [{"channel": "c1", "on": "change"}], [{"channel": "inapp", "on": "agent"}], None]
    assert refused["code"] == "validation" and "kind 'agent'" in refused["error"]
