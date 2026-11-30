"""A page longer than the cap is read in parts.

One page's bodies come back 12,000 characters at a time. Until 0.7.14 the
rest was out of reach: the cut said how much was left and nothing more, and
in a demo recording Claude had to tell the person the page was cut off. The
cut now names a free call and the offset that read on: list_pages for a
project's page, get_job for a scraped or crawled one. scrape_urls itself takes
no offset, since a repeated scrape can fetch, and charge, again.
"""
import copy
import re

import pytest

mcp_mod = pytest.importorskip("mesharc.mcp", reason="needs the mcp extra")

CAP = mcp_mod.MARKDOWN_CAP


def _long(chars=30_000):
    # Distinct characters, so a part read from the wrong place shows.
    body = "".join(chr(ord("a") + (i // 1000) % 26) for i in range(chars))
    return {"url": "https://x.test/long", "status": 200, "markdown": body, "text": body[:5_000]}


def _next_offset(body):
    m = re.search(r"offset=(\d+) to read on\]$", body)
    return int(m.group(1)) if m else None


def test_the_cut_says_how_to_read_on():
    out = mcp_mod._trim_page(_long(), more="call list_pages again with the same url and")
    assert out["markdown"].startswith(_long()["markdown"][:CAP])
    assert "cap for one page" in out["markdown"], "the cut still says why it stopped"
    assert out["markdown"].endswith("call list_pages again with the same url and offset=12000 to read on]")
    assert out["text"] == _long()["text"], "a body under the cap is untouched"


def test_reading_on_from_each_cut_gives_back_the_whole_page():
    whole, got, offset = _long()["markdown"], "", 0
    while offset is not None:
        part = mcp_mod._trim_page(_long(), offset, "call it again with")["markdown"]
        cut = part.find("\n… [")
        got += part if cut < 0 else part[:cut]
        offset = _next_offset(part)
    assert got == whole


def test_an_offset_past_the_end_says_so():
    out = mcp_mod._trim_page(_long(chars=500), 900)
    assert out["markdown"] == "[offset 900 is past the end: this body has 500 characters]"


def test_without_a_way_to_read_on_the_cut_does_not_invent_one():
    out = mcp_mod._trim_page(_long())
    assert out["markdown"].endswith("is the cap for one page]")
    assert "offset=" not in out["markdown"]


class _Arc:
    """Enough of a client for the single-page tools: each call gets a fresh
    copy, as each API response is."""

    def __init__(self, page=None, extract=None, batch=None):
        self._page, self._extract, self._batch = page, extract, batch
        self.keys = []

    def page(self, _project_id, url, _run_id=None):
        return dict(copy.deepcopy(self._page), url=url)

    def scrape_one(self, url, idempotency_key=None, **_kw):
        self.keys.append(idempotency_key)
        return {"id": "s1", "status": "done", "data": [dict(copy.deepcopy(self._page), url=url)]}

    def get_extract(self, _id):
        return copy.deepcopy(self._extract)

    def batch(self, _id, **_kw):
        return copy.deepcopy(self._batch)

    def __enter__(self):
        return self

    def __exit__(self, *_exc):
        return None


def test_list_pages_reads_one_page_from_an_offset(monkeypatch):
    monkeypatch.setattr(mcp_mod, "_client", lambda: _Arc(page=_long()))
    out = mcp_mod.list_pages("p" * 32, url="https://x.test/long", offset=12_000)
    assert out["markdown"].startswith(_long()["markdown"][12_000:12_100])
    assert out["markdown"].endswith("call list_pages again with the same url and offset=24000 to read on]")


def test_list_pages_reads_on_in_the_run_its_copy_came_from(monkeypatch):
    """Without run_id the newest copy is read; reading on names its run, so a
    run that finishes in between cannot hand over the rest of another copy."""
    page = dict(_long(), versions=[{"runId": "r-new"}, {"runId": "r-old"}])
    monkeypatch.setattr(mcp_mod, "_client", lambda: _Arc(page=page))
    out = mcp_mod.list_pages("p" * 32, url="https://x.test/long")
    assert out["markdown"].endswith(
        "call list_pages again with the same url, run_id='r-new' and offset=12000 to read on]")
    asked = mcp_mod.list_pages("p" * 32, url="https://x.test/long", run_id="r-old")
    assert "run_id='r-old'" in asked["markdown"], "a run asked for is the run read on in"


def test_list_pages_names_the_run_of_the_copy_it_read_not_just_the_newest(monkeypatch):
    """Matched by crawl time, so the run named is this copy's whatever order
    the versions come in -- a newer blocked run listed first, say."""
    page = dict(_long(), crawledAt="2026-11-01T00:00:00Z",
                versions=[{"runId": "r-blocked", "crawledAt": "2026-11-30T00:00:00Z", "status": "blocked"},
                          {"runId": "r-read", "crawledAt": "2026-11-01T00:00:00Z", "status": "ok"}])
    monkeypatch.setattr(mcp_mod, "_client", lambda: _Arc(page=page))
    out = mcp_mod.list_pages("p" * 32, url="https://x.test/long")
    assert "run_id='r-read'" in out["markdown"]


def test_a_polled_scrape_logs_what_a_limit_held_back_once(monkeypatch):
    """batch() logs the finished job's notices; the helper does not log them
    again (it did once, in review)."""
    told = []
    monkeypatch.setattr(mcp_mod, "_tell", lambda answer: told.append(answer) or answer)

    class _Polled(_Arc):
        def scrape_one(self, url, **_kw):
            return {"id": "s1", "status": "running", "data": []}

        def batch(self, _id, **_kw):
            return {"id": "s1", "kind": "scrape", "status": "done", "data": [dict(_long())],
                    "notices": [{"message": "credits ran short"}]}

    monkeypatch.setattr(mcp_mod, "_budget", lambda: None)
    monkeypatch.setattr(mcp_mod, "_client", lambda: _Polled())
    mcp_mod.scrape_urls(["https://x.test/long"])
    assert told == [], "polled: batch() already logged it"
    monkeypatch.setattr(mcp_mod, "_client", lambda: _Arc(page=_long()))
    mcp_mod.scrape_urls(["https://x.test/long"])
    assert len(told) == 1, "done in the request: logged here, once"


def test_reading_a_project_page_on_through_its_own_hints_gives_back_the_whole_page(monkeypatch):
    monkeypatch.setattr(mcp_mod, "_client", lambda: _Arc(page=_long()))
    got, offset = "", 0
    while offset is not None:
        part = mcp_mod.list_pages("p" * 32, url="https://x.test/long", offset=offset)["markdown"]
        cut = part.find("\n… [")
        got += part if cut < 0 else part[:cut]
        offset = _next_offset(part)
    assert got == _long()["markdown"]


def test_list_pages_takes_an_offset_only_with_a_url(monkeypatch):
    monkeypatch.setattr(mcp_mod, "_client", lambda: _Arc(page=_long()))
    assert mcp_mod.list_pages("p" * 32, offset=10)["code"] == "validation"


def test_a_one_url_scrape_reads_on_through_get_job(monkeypatch):
    """Not through a repeated scrape_urls call: its key changes every ten
    minutes, so a repeat could fetch (and charge) again and its parts need not
    line up. get_job reads the same read back, for free."""
    page = dict(_long(), url="https://x.test/long")
    arc = _Arc(page=_long(), batch={"id": "s1", "kind": "scrape", "status": "done", "data": [page]})
    monkeypatch.setattr(mcp_mod, "_client", lambda: arc)
    first = mcp_mod.scrape_urls(["https://x.test/long"])
    assert first["pages"][0]["markdown"].endswith(
        "call get_job with kind='batch', id='s1' and offset=12000 to read on]")
    second = mcp_mod.get_job("batch", "s1", offset=12_000)
    assert second["pages"][0]["markdown"].startswith(_long()["markdown"][12_000:12_100])
    assert len(arc.keys) == 1, "reading on fetched nothing again"


def test_scrape_urls_has_no_offset_of_its_own():
    """Given one, an assistant would scrape again to read on: a new read past
    the key's ten-minute window, and a new paid extract every time with
    full=true. Reading on is get_job's."""
    import inspect
    assert "offset" not in inspect.signature(mcp_mod.scrape_urls).parameters
    assert "offset" in inspect.signature(mcp_mod.get_job).parameters
    assert "offset" in inspect.signature(mcp_mod.list_pages).parameters


def test_a_full_read_reads_on_through_get_job_for_free(monkeypatch):
    r = {"id": "e1", "status": "done", "page": _long()}
    monkeypatch.setattr(mcp_mod, "_client", lambda: _Arc(extract=r))
    out = mcp_mod.get_job("extract", "e1")
    assert out["page"]["markdown"].endswith(
        "call get_job with kind='extract', id='e1' and offset=12000 to read on]")
    more = mcp_mod.get_job("extract", "e1", offset=24_000)
    assert more["page"]["markdown"] == _long()["markdown"][24_000:]


def test_a_one_url_batch_reads_on_through_get_job(monkeypatch):
    b = {"kind": "scrape", "status": "done", "data": [_long()]}
    monkeypatch.setattr(mcp_mod, "_client", lambda: _Arc(batch=b))
    out = mcp_mod.get_job("batch", "b1")
    assert out["pages"][0]["markdown"].endswith("call get_job with kind='batch', id='b1' and offset=12000 to read on]")


@pytest.mark.parametrize("kind", ["run", "search", "agent"])
def test_get_job_refuses_an_offset_where_there_is_no_one_page(kind):
    out = mcp_mod.get_job(kind, "x1", project_id="p" * 32, offset=12_000)
    assert out["code"] == "validation"


def test_get_job_takes_an_offset_on_a_crawl_only_with_a_url():
    assert mcp_mod.get_job("crawl", "c1", offset=12_000)["code"] == "validation"
