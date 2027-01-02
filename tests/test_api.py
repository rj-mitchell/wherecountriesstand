"""The web service, with the fake model client from test_pipeline (no network)."""

import json
import re

import pytest
from conftest import model_of
from fastapi.testclient import TestClient
from test_pipeline import TODAY, FakeClient, RefusingClient, UnreadableClient, indexed  # noqa: F401  (the fixture)
from wts_core.adapters.hashing import HashingEmbedder
from wts_core.dates import long_date
from wts_core.ports import Usage
from wts_core.testing import FixedClock
from wts_core.usage import Failures, PriceTable, network_of, visitor_code

from wcs.api.app import SITE_DIR as SITE
from wcs.api.app import create_app
from wcs.engine import Engine
from wcs.rag.pipeline import Pipeline
from wcs.spending import spending_record, summary, warnings
from wcs.state import open_state

QUESTION = {"question": "What has been said about climate finance since 2020?"}


def events(response) -> list[dict]:
    out = []
    for chunk in response.text.split("\n\n"):
        data = [ln[6:] for ln in chunk.splitlines() if ln.startswith("data: ")]
        if data:
            out.append(json.loads(data[0]))
    return out


def make(settings, client=None, **usage):
    settings.raw["usage"] = {**settings.raw.get("usage", {}), **usage}
    eng = Engine(settings, embedder=HashingEmbedder(64), today=TODAY)
    pipe = Pipeline(settings, eng, client=model_of(client), today=TODAY)
    state = open_state(settings)
    return TestClient(create_app(settings, pipeline=pipe, state=state)), state


def cost(settings, usage, model):
    """What the site's prices make of one call's token counts."""
    return PriceTable.from_settings(settings.usage).cost(Usage.from_mapping(usage), model)


def test_meta_and_lists(indexed):  # noqa: F811
    api, _ = make(indexed, FakeClient())
    assert api.get("/api/health").json() == {"ok": True}
    meta = api.get("/api/meta").json()
    assert meta["briefings"] is True and meta["coverage"]["sc"]["speeches"] == 2
    countries = api.get("/api/countries").json()
    assert any(c["code"] == "KEN" and c["name"] == "Kenya" for c in countries)
    assert any(g["key"] == "p5" for g in api.get("/api/groups").json())


def test_search_costs_nothing(indexed):  # noqa: F811
    client = FakeClient()
    api, _ = make(indexed, client)
    out = api.post("/api/search", json=QUESTION).json()
    assert out["plan"]["parser"] == "offline" and len(out["sources"]) == 2
    assert client.calls == []


def test_search_writes_sources_that_carry_dates(indexed):  # noqa: F811
    """A General Assembly vote's source has a date object; the live site failed on every question that found one."""
    from datetime import date

    api, _ = make(indexed, FakeClient())
    real = Pipeline.find

    class Dated:
        def __init__(self, s):
            self.s = s

        def card(self):
            return {**self.s.card(), "voted_on": date(2024, 12, 17)}

    def find(self, plan, req):
        result, votes, sources = real(self, plan, req)
        return result, votes, [Dated(s) for s in sources]

    Pipeline.find = find
    try:
        r = api.post("/api/search", json=QUESTION)
    finally:
        Pipeline.find = real
    assert r.status_code == 200 and r.json()["sources"][0]["voted_on"] == "2024-12-17"


def test_ask_streams_records_spend_and_caches(indexed):  # noqa: F811
    client = FakeClient()
    api, state = make(indexed, client)
    evs = events(api.post("/api/ask", json=QUESTION))
    assert [e["type"] for e in evs][:2] == ["plan", "sources"] and evs[-1]["type"] == "final"
    assert any(e["type"] == "text" for e in evs) and evs[-1]["answer"]["citations_total"] == 1
    assert evs[-2] == {"type": "progress", "step": "checking"}  # the checks begun, after the writing, sent as it is
    with state.connect() as con:
        kind, spent = con.execute("SELECT kind, cost_usd FROM wts_spending").fetchone()
    assert kind == "answer" and spent == pytest.approx(cost(indexed, {"input_tokens": 1000, "output_tokens": 200},
                                                            "claude-sonnet-5-5"))
    again = events(api.post("/api/ask", json=QUESTION))
    assert again[-1]["cached"] is True and len(client.calls) == 1   # answered from the cache


def test_a_refusal_is_an_error_and_nothing_is_saved_or_cached(indexed):  # noqa: F811
    """The model declining to answer was once shown, saved and cached as an empty briefing with nothing to check.
    The reader is told, the owner has a note of it, and the call is still counted as spent."""
    client = RefusingClient()
    api, state = make(indexed, client)
    evs = events(api.post("/api/ask", json=QUESTION))
    assert [e["type"] for e in evs] == ["plan", "sources", "error"]
    assert evs[-1] == {"type": "error", "message": "The model declined to answer this question."}
    with state.connect() as con:
        assert con.execute("SELECT count(*) FROM wts_briefings").fetchone()[0] == 0
        assert con.execute("SELECT count(*) FROM wts_answer_cache").fetchone()[0] == 0
        assert [tuple(r) for r in con.execute("SELECT question, error FROM wts_failures WHERE kind = 'briefing'")] \
            == [(QUESTION["question"], "The model declined to answer this question.")]
        kind, spent = con.execute("SELECT kind, cost_usd FROM wts_spending").fetchone()
    assert kind == "answer" and spent == pytest.approx(cost(indexed, {"input_tokens": 1000, "output_tokens": 200},
                                                            "claude-sonnet-5-5"))
    again = events(api.post("/api/ask", json=QUESTION))
    assert again[-1]["type"] == "error" and len(client.calls) == 2   # asked afresh: nothing was kept to replay


def test_caps_fall_back_to_sources(indexed):  # noqa: F811
    client = FakeClient()
    api, _ = make(indexed, client, daily_spend_cap_usd=0.0)
    evs = events(api.post("/api/ask", json=QUESTION))
    assert evs[-1]["answer"] is None and "budget" in evs[-1]["note"]
    assert len(evs[1]["sources"]) == 2 and client.calls == []


def test_rate_limit(indexed):  # noqa: F811
    api, _ = make(indexed, FakeClient(), requests_per_minute=2)
    assert [api.post("/api/search", json=QUESTION).status_code for _ in range(3)] == [200, 200, 429]


def test_without_an_api_key(indexed, monkeypatch):  # noqa: F811
    for name in ("WCS_ANTHROPIC_API_KEY", "ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN"):
        monkeypatch.delenv(name, raising=False)
    api, _ = make(indexed, None)
    evs = events(api.post("/api/ask", json=QUESTION))
    assert evs[-1]["answer"] is None and "no Anthropic API key" in evs[-1]["note"]


def test_visitor_codes_change_daily(settings):
    state = open_state(settings)
    a, b = visitor_code(state, "203.0.113.5", day="2026-10-24"), visitor_code(state, "203.0.113.5", day="2026-10-25")
    assert a != b and "203.0.113.5" not in a


def test_ipv6_visitors_are_counted_by_their_64():
    """One connection is given a whole IPv6 /64, so each address in it is the same visitor for the limits."""
    assert network_of("2001:db8:1:2:aaaa::1") == network_of("2001:db8:1:2:ffff::9") == "2001:db8:1:2::/64"
    assert network_of("2001:db8:1:3::1") != network_of("2001:db8:1:2::1")
    assert network_of("203.0.113.5") == "203.0.113.5"
    assert network_of("::ffff:203.0.113.5") == "203.0.113.5"
    assert network_of("::1") == "::1"
    assert network_of(None) == "-" and network_of("testclient") == "testclient"


def test_visitor_codes_group_an_ipv6_64(settings):
    state = open_state(settings)
    day = "2026-11-06"
    assert visitor_code(state, "2001:db8::1", day=day) == visitor_code(state, "2001:db8::abcd:1", day=day)
    assert visitor_code(state, "2001:db8::1", day=day) != visitor_code(state, "2001:db8:0:1::1", day=day)


def test_question_length_is_checked(indexed):  # noqa: F811
    api, _ = make(indexed, FakeClient())
    assert api.post("/api/ask", json={"question": "x" * 501}).status_code == 422


class ReadingClient(FakeClient):
    """The model reads the question too, and says what the reading cost."""

    def _parse(self, **kw):
        from types import SimpleNamespace as NS

        from wcs.rag.query_parse import ParsedQuery

        self.read_with = kw["model"]
        parsed = ParsedQuery(search_text="climate finance", date_from="2020-01-01", date_to=None, sources=[],
                             countries=[], groups=[], group_by="region", wants_votes=False,
                             interpretation="What countries have said about climate finance since 2020.")
        return NS(stop_reason="end_turn", parsed_output=parsed,
                  usage=NS(input_tokens=1_000_000, output_tokens=0, cache_read_input_tokens=0,
                           cache_creation_input_tokens=0))


def test_reading_a_question_is_priced_as_the_model_that_read_it(indexed):  # noqa: F811
    """As Where MPs Stand: with no model set for reading questions, the briefing's model reads them, and the cost is
    recorded against that model and at its prices (it was recorded against no model, at the base prices)."""
    indexed.raw["usage"] = {**indexed.raw["usage"], "models": {
        "claude-haiku-5-5": {"price_input_per_mtok": 0.1}, "claude-sonnet-5-5": {"price_input_per_mtok": 3.0}}}

    def parse_row(client):
        api, state = make(indexed, client)
        assert events(api.post("/api/ask", json=QUESTION))[0]["plan"]["parser"] == "model"
        with state.connect() as con:
            return tuple(con.execute("SELECT model, cost_usd FROM wts_spending WHERE kind = 'parse' ORDER BY id "
                                     "DESC").fetchone())

    client = ReadingClient()
    assert parse_row(client) == ("claude-haiku-5-5", pytest.approx(0.1)) and client.read_with == "claude-haiku-5-5"
    indexed.raw["answer"] = {**indexed.raw["answer"], "query_parse_model": ""}
    with open_state(indexed).connect() as con:
        con.execute("DELETE FROM wts_answer_cache")
    client = ReadingClient()
    assert parse_row(client) == ("claude-sonnet-5-5", pytest.approx(3.0)) and client.read_with == "claude-sonnet-5-5"


def test_a_reading_with_nothing_in_it_is_in_the_spending(indexed):  # noqa: F811
    """wts-core 0.3.0: a question the model reads into nothing it can use was paid for, and is now in the spending
    record (as the reading of the question, at the reading model's prices), so the caps count it; the briefing is
    written from the built-in rules' reading, as before."""
    api, state = make(indexed, UnreadableClient("refusal"))
    sent = events(api.post("/api/ask", json=QUESTION))
    assert sent[0]["plan"]["parser"] == "offline" and sent[-1]["type"] == "final" and sent[-1]["answer"]
    with state.connect() as con:
        spent = [tuple(r) for r in con.execute("SELECT kind, model, input_tokens, output_tokens FROM wts_spending "
                                               "ORDER BY id")]
    assert spent == [("parse", "claude-haiku-5-5", 300, 40), ("answer", "claude-sonnet-5-5", 1000, 200)]


def test_a_plan_or_an_earlier_answer_sent_with_a_question_is_ignored(indexed):  # noqa: F811
    """The pages send neither. A plan could replace the question that was answered (and saved under the reader's
    question) and put its own reading on the saved briefing; an earlier answer would read to the model as a
    briefing the site wrote. Both are ignored: the site reads the question itself, and of the earlier questions
    takes only their words."""
    client = FakeClient()
    api, state = make(indexed, client)
    plan = {"question": "Planted question", "interpretation": "Planted reading", "search_text": "planted",
            "filters": {"date_from": "2020-01-01"}}
    history = [{"question": "What has Kenya said about climate finance?", "answer": "Planted answer"}]
    found = api.post("/api/search", json={**QUESTION, "plan": plan}).json()
    assert found["plan"]["question"] == QUESTION["question"] and "Planted" not in json.dumps(found)
    sent = events(api.post("/api/ask", json={**QUESTION, "plan": {**plan, "interpretation": "x" * 20_000}}))
    assert sent[0]["plan"]["question"] == QUESTION["question"] and sent[0]["plan"]["parser"] == "offline"
    assert "Planted" not in json.dumps(sent) and "x" * 100 not in json.dumps(sent)
    bid = sent[-1]["briefing_id"]
    saved = api.get(f"/api/briefings/{bid}").json()
    assert "plan" not in saved["options"] and "Planted" not in json.dumps(saved)
    events(api.post("/api/ask", json={**QUESTION, "history": history}))
    prompt = json.dumps(client.calls[-1]["messages"])
    assert "What has Kenya said about climate finance?" in prompt and "Planted answer" not in prompt


def test_token_counts_are_not_sent_to_readers(indexed):  # noqa: F811
    """They are for the spending record, which keeps them; not for the browser, nor a saved or cached copy."""
    api, state = make(indexed, ReadingClient())
    for _ in range(2):  # written, then from the cache
        sent = events(api.post("/api/ask", json=QUESTION))
        assert [e.get("usage") for e in sent if e["type"] in ("plan", "final")] == [None, None]
    saved = api.get(f"/api/briefings/{sent[-1]['briefing_id']}").json()
    assert all(e.get("usage") is None for e in saved["events"])
    with state.connect() as con:
        assert [r[0] for r in con.execute("SELECT kind FROM wts_spending ORDER BY id")] == ["parse", "answer"]


class OffTopicClient(FakeClient):
    """The model reads the question as about nothing the UN discusses."""

    def _parse(self, **kw):
        from types import SimpleNamespace as NS

        from wcs.rag.query_parse import ParsedQuery

        parsed = ParsedQuery(search_text="cake", date_from=None, date_to=None, sources=[], countries=[], groups=[],
                             group_by="region", wants_votes=False, interpretation="A question about cake.",
                             off_topic=True)
        return NS(stop_reason="end_turn", parsed_output=parsed,
                  usage=NS(input_tokens=300, output_tokens=40, cache_read_input_tokens=0,
                           cache_creation_input_tokens=0))


def test_an_off_topic_question_is_not_written_up(indexed):  # noqa: F811
    """A question read as about nothing the UN discusses ("cake") is "No records found" at once: nothing is
    searched for it and the model that writes briefings is not called. The reading is still paid for and
    counted."""
    client = OffTopicClient()
    api, state = make(indexed, client)
    sent = events(api.post("/api/ask", json={"question": "What is the best recipe for cake?"}))
    assert [e["type"] for e in sent] == ["plan", "sources", "final"]
    assert sent[0]["plan"]["off_topic"] is True and sent[1]["sources"] == []
    assert sent[-1]["answer"]["no_records"] is True and client.calls == []
    with state.connect() as con:
        assert [r[0] for r in con.execute("SELECT kind FROM wts_spending")] == ["parse"]
        assert con.execute("SELECT count(*) FROM wts_briefings").fetchone()[0] == 0
    # a question the model reads as an ordinary one is written up as before
    client = ReadingClient()
    api, _ = make(indexed, client)
    sent = events(api.post("/api/ask", json=QUESTION))
    assert sent[0]["plan"]["parser"] == "model" and "off_topic" not in sent[0]["plan"]
    assert sent[-1]["answer"]["citations_total"] == 1 and len(client.calls) == 1


def test_pages_robots_sitemap_and_link_previews(indexed, monkeypatch):  # noqa: F811
    monkeypatch.setenv("WCS_SITE_URL", "https://countries.example")
    api, _ = make(indexed, FakeClient())
    robots = api.get("/robots.txt").text
    assert "Disallow: /api/" in robots and "Sitemap: https://countries.example/sitemap.xml" in robots
    # the free, read-only answers the home page is drawn from are open to crawlers; briefings are not
    for path in ("/api/meta", "/api/countries", "/api/groups", "/api/corrections", "/api/status"):
        assert f"Allow: {path}\n" in robots
    assert "Allow: /api/ask" not in robots and "Allow: /api/briefings" not in robots
    assert "Allow: /api/statements" not in robots and "Allow: /api/check" not in robots
    sitemap = api.get("/sitemap-pages.xml").text
    for loc in ("https://countries.example/</loc>", "/privacy</loc>", "/small-print</loc>",
                "/use-it</loc>", "/glossary</loc>"):
        assert loc in sitemap
    for loc in ("/accessibility</loc>", "/terms</loc>", "/press</loc>"):  # moved (decision 48)
        assert loc not in sitemap
    home = api.get("/").text
    # the family's link card, in Record blue (the kit's head partial)
    assert '<meta property="og:image" content="https://wherecountriesstand.com/family/card.png">' in home
    assert "__SITE__" not in home and "noindex" not in home
    shared = api.get("/", params={"q": 'What has Chad said about the "Sahel"?'}).text
    # the title and link preview are the site's own words, never the reader's (decision 7)
    assert '<meta property="og:title" content="Briefing from UN records">' in shared
    assert "<title>Briefing from UN records | Where Countries Stand</title>" in shared and "&quot;Sahel" not in shared
    assert 'content="noindex"' in shared
    assert 'href="https://countries.example/?q=' in shared
    assert api.get("/privacy").status_code == 200 and api.get("/nope").status_code == 404 and api.get("/nope.html").status_code == 404
    assert api.get("/styles.css").status_code == 200


def test_failures_are_kept_for_90_days(settings):
    """The privacy notice says so; the notes are the shared package's, made by the briefing desk."""
    state = open_state(settings)
    with state.connect() as con:
        con.execute("INSERT INTO wts_failures (at, kind, question, error) VALUES ('2020-01-01T00:00:00+00:00', 'x', "
                    "'old', 'e')")
    Failures(state).note("briefing", "new", "e")
    with state.connect() as con:
        assert [r[0] for r in con.execute("SELECT question FROM wts_failures")] == ["new"]


def test_usage_report_warns_near_a_cap(settings):
    settings.raw["usage"] = {**settings.raw["usage"], "daily_spend_cap_usd": 1.0, "monthly_spend_cap_usd": 50.0,
                             "price_input_per_mtok": 2.0, "price_output_per_mtok": 10.0}
    state = open_state(settings)
    spending = spending_record(settings, state)
    spending.add("answer", "m", {"input_tokens": 300_000, "output_tokens": 10_000}, visitor="v1")  # $0.70
    report = summary(settings, state)
    assert report["today"]["briefings"] == 1 and report["today"]["spent_usd"] == 0.7 and warnings(report) == []
    spending.add("answer", "m", {"input_tokens": 50_000}, visitor="v2")                              # $0.80
    assert warnings(summary(settings, state)) == ["spending: today's cap of $1.00 80% used ($0.80 spent)"]
    spending.add("answer", "m", {"input_tokens": 100_000}, visitor="v2")
    Failures(state).note("briefing", "q", "APIError: overloaded")
    alerts = warnings(summary(settings, state))
    assert "reached: new briefings are paused" in alerts[0] and "APIError: overloaded" in alerts[1]
    assert summary(settings, state)["today"]["visitors"] == 2


def test_briefings_are_saved_shared_and_withdrawn(indexed, monkeypatch):  # noqa: F811
    monkeypatch.setenv("WCS_SITE_URL", "https://countries.example")
    clock = FixedClock()
    state = open_state(indexed, clock)
    api = TestClient(create_app(indexed, pipeline=Pipeline(
        indexed, Engine(indexed, embedder=HashingEmbedder(64), today=TODAY), client=model_of(FakeClient()),
        today=TODAY), state=state, clock=clock))
    briefings, replies = api.app.state.parts.archive, api.app.state.replies
    final = events(api.post("/api/ask", json=QUESTION))[-1]
    bid = final["briefing_id"]
    saved = api.get(f"/api/briefings/{bid}").json()
    assert saved["question"] == QUESTION["question"] and [e["type"] for e in saved["events"]][-1] == "final"
    assert saved["events"][-1]["briefing_id"] == bid and saved["events"][-1]["usage"] is None
    assert events(api.post("/api/ask", json=QUESTION))[-1]["briefing_id"] == bid   # the cached answer keeps it
    page = api.get(f"/b/{bid}").text
    written = long_date(briefings.get(bid).created_at)
    assert f"<title>Briefing from UN records, {written} | Where Countries Stand</title>" in page
    assert f'<meta property="og:title" content="Briefing from UN records, {written}">' in page
    assert QUESTION["question"] not in page
    # its description is the site's own words about it, with the date, not the home page's (decision 7)
    said = (f"A briefing written by AI on {written} from the United Nations’ own records, with each point checked "
            "against its source.")
    assert f'<meta name="description" content="{said}">' in page
    assert f'<meta property="og:description" content="{said}">' in page
    assert saved["topic"] is None  # a reader's question, not a topic's
    assert f'<link rel="canonical" href="https://countries.example/b/{bid}">' in page and "noindex" in page
    assert api.get("/b/nosuchbriefing").status_code == 404 and api.get("/api/briefings/nope99").status_code == 404
    assert api.get("/api/corrections").json() == []
    assert briefings.withdraw(bid, "It misread a statement.")
    gone = api.get(f"/api/briefings/{bid}")
    assert gone.status_code == 410 and "It misread a statement." in gone.json()["detail"]
    clock.advance(61)  # the corrections log is worked out again after a minute
    assert api.get("/api/corrections").json()[0]["reason"] == "It misread a statement."
    assert api.post("/api/report", json={"message": "x"}).status_code == 422
    r = api.post("/api/report", json={"kind": "problem", "page": f"/b/{bid}", "message": "A quotation is wrong.",
                                      "contact": "reader@example.org"}).json()
    assert replies.reports()[0]["contact"] == "reader@example.org"
    assert replies.reports()[0]["briefing_id"] == bid  # the report names the briefing it is about
    replies.close(r["id"], outcome="resolved")
    assert replies.reports() == [] and replies.reports(open_only=False)[0]["contact"] is None
    # what happened next is on that briefing's record: it was reported
    with state.connect() as con:
        assert con.execute("SELECT reported FROM wts_briefing_log WHERE briefing_id = ? AND outcome = 'completed'",
                           (bid,)).fetchone()[0] == 1


def test_a_briefing_whose_id_is_taken_is_kept_under_another(indexed, monkeypatch):  # noqa: F811
    """As Where MPs Stand: a clash of ids (64 random bits) once lost a briefing that had been written and paid for.
    It is kept under a new id, which the reader, the saved copy and the cached copy all carry."""
    ids = iter(["SAMEid11", "SAMEid11"])
    real = __import__("wcs.api.app", fromlist=["new_briefing_id"]).new_briefing_id
    monkeypatch.setattr("wcs.api.app.new_briefing_id", lambda chance: next(ids, None) or real(chance))
    api, state = make(indexed, FakeClient())
    first = events(api.post("/api/ask", json=QUESTION))[-1]
    assert first["briefing_id"] == "SAMEid11"
    other = {"question": "What has Kenya said about climate finance?"}
    second = events(api.post("/api/ask", json=other))[-1]
    bid = second["briefing_id"]
    assert second["type"] == "final" and bid != "SAMEid11" and len(bid) >= 6
    saved = api.get(f"/api/briefings/{bid}").json()
    assert saved["question"] == other["question"] and saved["events"][-1]["briefing_id"] == bid
    assert api.get("/api/briefings/SAMEid11").json()["question"] == QUESTION["question"]   # the first is untouched
    assert events(api.post("/api/ask", json=other))[-1]["briefing_id"] == bid                # and the cached copy
    with state.connect() as con:
        assert con.execute("SELECT count(*) FROM wts_briefings").fetchone()[0] == 2
        assert con.execute("SELECT count(*) FROM wts_failures WHERE kind = 'briefing'").fetchone()[0] == 0


def test_pages_use_absolute_paths(indexed):  # noqa: F811
    """The home page is also served at /b/<id>, so its files and links must not be relative."""
    import re
    api, _ = make(indexed, FakeClient())
    for name in ("/", "/about", "/corrections", "/named", "/privacy", "/accessibility"):
        html_text = api.get(name).text
        local = [u for u in re.findall(r'(?:href|src)="([^"]+)"', html_text)
                 if not u.startswith(("https://", "http://", "mailto:", "#", "/", "data:"))]  # data: the kit's inline cartridge
        assert local == [], (name, local)

def test_status_reports_the_last_update(indexed):  # noqa: F811
    api, _ = make(indexed, FakeClient())
    st = api.get("/api/status").json()
    assert st["last_update"] is None and st["briefings"] == "available" and st["briefings_note"] is None
    assert st["coverage"]["sc"]["to"] and st["coverage"]["sc"]["speeches"] == 2
    logs = indexed.data_dir / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    (logs / "update-20261101T0300.json").write_text(json.dumps({"started": "2026-11-01T03:00:00+00:00", "ok": True,
        "warnings": ["the General Debate website refused access (403)"], "errors": [], "gd": {"81": {"website": 0}}}))
    api, _ = make(indexed, FakeClient())
    st = api.get("/api/status").json()
    assert st["last_update"]["warnings"] == ["the General Debate website refused access (403)"]
    assert st["general_debate"] == {"81": {"website": 0}}


def test_stream_stops_when_the_reader_leaves():
    """A briefing nobody is reading any more must stop being written: its events are closed, which closes the
    model's stream (found on the live site: a reader who left kept the briefing running, and paid for)."""
    import threading
    import time

    from wcs.api.app import sse

    closed = threading.Event()
    made = []

    def briefing():
        try:
            while True:
                made.append(1)
                yield {"type": "text", "text": "word "}
                time.sleep(0.01)
        finally:
            closed.set()

    events = briefing()  # held here, so only an explicit close (not the garbage collector) can stop it
    out = sse(events, keep_alive=1)
    assert next(out).startswith(b"event: text")
    out.close()  # the reader has gone: the server closes the response
    assert closed.wait(2)
    n = len(made)
    time.sleep(0.1)
    assert len(made) == n  # nothing more is written


def test_briefings_in_progress_count_against_the_caps(indexed):  # noqa: F811
    api, _ = make(indexed, FakeClient(), daily_spend_cap_usd=1.0, monthly_spend_cap_usd=50.0,
                  price_input_per_mtok=2.0, briefings_at_once_per_visitor=2, briefings_at_once=3,
                  briefing_estimate_usd=0.25)
    parts = api.app.state.parts
    parts.spending.add("answer", "m", {"input_tokens": 300_000}, visitor="v1")      # $0.60 spent
    flight = parts.in_progress
    assert flight.start("a") is None and flight.start("a") is None
    assert flight.start("a").reason == "visitor"
    assert flight.start("b") is None and flight.start("c").reason == "site"
    assert flight.pending_usd(besides=1) == 0.5
    assert parts.caps.refusal(visitor="v2") is None                                  # $0.60 alone is under $1
    late = parts.caps.refusal(visitor="v2", pending_usd=flight.pending_usd(besides=1))  # with $0.50 more on the way
    assert "budget" in late.message
    flight.finish("a"), flight.finish("a"), flight.finish("b")
    assert flight.running == {} and flight.pending_usd() == 0


def test_a_second_briefing_at_once_waits_its_turn(indexed):  # noqa: F811
    """While one briefing is being written for a visitor, another question from them gets the sources only."""
    import threading

    class SlowClient(FakeClient):
        def __init__(self):
            super().__init__()
            self.started, self.release = threading.Event(), threading.Event()

        def _stream(self, **kw):
            self.started.set()
            assert self.release.wait(10)
            return super()._stream(**kw)

    client = SlowClient()
    api, _ = make(indexed, client, briefings_at_once_per_visitor=1)
    first: list = []
    t = threading.Thread(target=lambda: first.append(events(api.post("/api/ask", json=QUESTION))))
    t.start()
    try:
        assert client.started.wait(10)
        second = events(api.post("/api/ask", json={"question": "What has Fiji said about climate finance?"}))
    finally:
        client.release.set()
        t.join(10)
    assert second[-1]["answer"] is None and "already being written for you" in second[-1]["note"]
    assert first[0][-1]["answer"]["citations_total"] == 1 and len(client.calls) == 1
    third = events(api.post("/api/ask", json={"question": "What has Fiji said about climate finance?"}))
    assert third[-1]["answer"] is not None  # once the first is done, the next is written


def test_saved_briefings_are_shown_with_flags_judged_again(indexed):  # noqa: F811
    """A mark made by an older rule that has since been corrected (a lead-in taken for an unsupported claim, a
    neutral "claimed" taken for a loaded word) is not shown on a briefing saved before the correction."""
    api, state = make(indexed, FakeClient())
    answer = {"markdown": "Kenya said climate finance is slow. The savings claimed were large.",
              "segments": [{"text": "Kenya said ", "status": "unsupported"},
                           {"text": "climate finance is slow.", "status": "cited", "sources": [1]},
                           {"text": " The savings claimed were large.", "status": "cited", "sources": [1],
                            "loaded": [{"start": 13, "end": 20, "word": "claimed"}]}],
              "unsupported_segments": 1, "grounded_ratio": 0.5, "loaded_words": 1}
    api.app.state.parts.archive.save(QUESTION["question"], {}, [{"type": "final", "answer": answer}], id="OldOne12")
    shown = api.get("/api/briefings/OldOne12").json()["events"][-1]["answer"]
    assert shown["segments"][0]["status"] == "connective" and shown["unsupported_segments"] == 0
    assert shown["loaded_words"] == 0 and shown["segments"][2]["loaded"] == []


def test_saved_briefings_are_shown_with_curly_quotes(indexed):  # noqa: F811
    """A briefing saved before quotes were curled is shown with them curled, its marks where they were."""
    api, state = make(indexed, FakeClient())
    text = 'Kenya called it "too slow" and the Council\'s regime was mentioned.'
    mark = {"start": text.index("regime"), "end": text.index("regime") + 6, "word": "regime"}
    answer = {"segments": [{"text": text, "status": "cited", "sources": [1], "loaded": [mark]}], "loaded_words": 1}
    api.app.state.parts.archive.save(QUESTION["question"], {}, [{"type": "final", "answer": answer}], id="Quoted12")
    shown = api.get("/api/briefings/Quoted12").json()["events"][-1]["answer"]["segments"][0]
    assert shown["text"] == "Kenya called it “too slow” and the Council’s regime was mentioned."
    assert shown["loaded"] == [mark] and shown["text"][mark["start"]:mark["end"]] == "regime"


def test_a_saved_curled_briefing_keeps_its_points_to_check(indexed):  # noqa: F811
    """The recheck reads a briefing saved with curly quotes as it read the straight ones: a sentence that ends in a
    closing quote is still a claim of its own, not a lead-in to the quotation after it."""
    from wts_core.checks import curl_answer

    api, state = make(indexed, FakeClient())
    answer = {"segments": [{"text": 'He said "no." Mr Smith said ', "status": "unsupported"},
                           {"text": "we will act", "status": "cited", "sources": [1]}],
              "unsupported_segments": 1}
    for bid, saved in (("Straight1", answer), ("Curled12", curl_answer(answer))):
        api.app.state.parts.archive.save(QUESTION["question"], {}, [{"type": "final", "answer": saved}], id=bid)
        shown = api.get(f"/api/briefings/{bid}").json()["events"][-1]["answer"]["segments"][0]
        assert shown["status"] == "unsupported", bid
        assert shown["text"] == "He said “no.” Mr Smith said ", bid


def test_no_generated_api_pages(indexed):  # noqa: F811
    """Swagger's page needs a CDN and inline script, which the site's content security policy blocks: it was blank."""
    api, _ = make(indexed, FakeClient())
    for path in ("/api/docs", "/api/openapi.json", "/redoc", "/docs", "/openapi.json"):
        assert api.get(path).status_code == 404, path


def test_scripts_and_styles_carry_their_hash_and_are_kept_long(indexed):  # noqa: F811
    """Without a hash in their addresses, browsers asked again for the scripts and styles on every visit."""
    import re
    api, _ = make(indexed, FakeClient())
    home = api.get("/")
    assert home.headers["cache-control"] == "no-cache"
    refs = re.findall(r'(?:href|src)="(/[a-z/]+\.(?:css|js)[^"]*)"', home.text)
    # the family kit's print.js on the pages that load a script already (kit 2.11.0, decision 55)
    assert {r.split("?")[0] for r in refs} == {"/styles.css", "/app.js", "/briefing.js", "/family/kit.css",
                                               "/family/print.js"}
    for ref in refs:
        assert re.fullmatch(r"/[a-z/]+\.(css|js)\?v=[0-9a-f]{12}", ref), ref
        assert api.get(ref).headers["cache-control"] == "public, max-age=31536000, immutable"
    assert api.get("/styles.css").headers["cache-control"] == "no-cache"          # no hash: checked each time
    assert api.get("/styles.css?v=000000000000").headers["cache-control"] == "no-cache"   # an old hash
    font = re.search(r"url\((fonts/[^)]+\.woff2)\)", api.get("/family/kit.css").text)[1]
    assert api.get(f"/family/{font}").headers["cache-control"] == "public, max-age=604800"   # the kit's: a week
    for page in ("/about", "/corrections", "/b/nosuchbriefing"):
        r = api.get(page)
        assert r.headers["cache-control"] == "no-cache" and "?v=" in r.text, page


def test_unknown_addresses_get_a_page_and_the_api_keeps_json(indexed):  # noqa: F811
    api, _ = make(indexed, FakeClient())
    for path in ("/nothing-here", "/nope", "/nope.html", "/404", "/404.html", "/fonts/missing.woff2", "/a/b/c"):
        r = api.get(path)
        assert r.status_code == 404 and r.headers["content-type"].startswith("text/html"), path
        assert "<h1>Page not found</h1>" in r.text and "?v=" in r.text and 'content="noindex"' in r.text
    for path in ("/api/nothing", "/api/briefings/nope99"):
        r = api.get(path)
        assert r.status_code == 404 and r.headers["content-type"] == "application/json", path
    assert api.post("/api/nothing", json={}).status_code in (404, 405)
    assert "404" not in api.get("/sitemap-pages.xml").text


def test_the_home_page_robots_sitemaps_and_icon_answer_head_as_they_answer_get(indexed):  # noqa: F811
    """A HEAD for the home page, robots.txt, the sitemaps and the icon is answered as a GET is, headers and no body:
    with GET alone each fell through to the files and was answered 404 (found on the live site, 22 November 2026)."""
    api, _ = make(indexed, FakeClient())
    for path in ("/", "/robots.txt", "/sitemap.xml", "/sitemap-pages.xml", "/sitemap-votes.xml",
                 "/sitemap-topics.xml", "/favicon.ico"):
        got, head = api.get(path), api.head(path)
        assert (got.status_code, head.status_code) == (200, 200), path
        assert head.headers["content-type"] == got.headers["content-type"] and head.content == b"", path
    assert api.head("/?q=veto").status_code == 200


def test_a_page_asked_for_at_another_form_of_its_address_is_sent_to_its_own_for_good(indexed):  # noqa: F811
    """A page's address is the one its canonical link gives (/about, without ".html", and / for the home page;
    decision 46). The others a reader or a crawler might try, its old address with ".html" first, are sent there
    with a 301, in one step, keeping the query, as a path so that the browser keeps the scheme it asked with
    (behind the proxy, the app may not know it was https)."""
    api, _ = make(indexed, FakeClient())
    for asked, sent in (("/about.html", "/about"), ("/about/", "/about"), ("/about.html/", "/about"),
                        ("/named.html", "/named"), ("/status/", "/status"), ("/index.html", "/"),
                        ("/index", "/"), ("/index/", "/"), ("/index.html/", "/"),
                        ("/corrections.html?kind=error", "/corrections?kind=error"),
                        ("/corrections.html?kind=statement&page=/votes/a-res-79-81",
                         "/corrections?kind=statement&page=/votes/a-res-79-81"),
                        ("/index.html?q=veto", "/?q=veto")):
        for method in (api.get, api.head):
            r = method(asked, follow_redirects=False)
            assert (r.status_code, r.headers["location"]) == (301, sent), asked
    # the page itself, and the files at their own addresses only: a file's address with a slash after it served the
    # page's template, unfilled
    for path in ("/about", "/named", "/corrections", "/privacy"):
        for method in (api.get, api.head):
            assert method(path, follow_redirects=False).status_code == 200, path
    assert "<!--#include" not in api.get("/about").text
    for path in ("/app.js/", "/styles.css/", "/404/", "/404.html/", "/family/", "/family/VERSION/", "/nope/"):
        r = api.get(path, follow_redirects=False)
        assert r.status_code == 404 and "<h1>Page not found</h1>" in r.text, path
    assert api.get("/app.js").status_code == 200


def test_the_sitemap_gives_the_day_each_page_last_changed_and_none_it_does_not_know(indexed, monkeypatch):  # noqa: F811
    monkeypatch.setenv("WCS_SITE_URL", "https://countries.example")
    monkeypatch.setenv("WCS_PAGE_DATES", "about:2026-11-19 index:2026-11-18 privacy:2026-11-19 status:")
    sitemap = make(indexed, FakeClient())[0].get("/sitemap-pages.xml").text
    assert "<url><loc>https://countries.example/</loc><lastmod>2026-11-18</lastmod></url>" in sitemap
    assert "<url><loc>https://countries.example/about</loc><lastmod>2026-11-19</lastmod></url>" in sitemap
    assert "<url><loc>https://countries.example/status</loc></url>" in sitemap  # no date: none is made up
    assert ".html" not in sitemap
    monkeypatch.delenv("WCS_PAGE_DATES")
    assert "lastmod" not in make(indexed, FakeClient())[0].get("/sitemap-pages.xml").text


def test_the_home_page_says_what_the_site_is_and_who_publishes_it(indexed, monkeypatch):  # noqa: F811
    monkeypatch.setenv("WCS_SITE_URL", "https://countries.example")
    home = make(indexed, FakeClient())[0].get("/").text
    title = re.search(r"<title>(.*?)</title>", home)[1]
    assert title.startswith("Where Countries Stand: ") and len(title) > 40
    # one heading of the first rank, in the site's words; the reader's question, when there is one, takes its place
    # (app.js makes the question's heading an h1 then: decision 54), so the page as served has one, never an empty one
    assert re.findall(r"<h1[ >]", home) == ["<h1 "] and '<h2 id="question"></h2>' in home
    # who publishes it: the family kit's publisher.html, on every page (kit 2.5.0)
    blocks = re.findall(r'<script type="application/ld\+json">(.*?)</script>', home, re.S)
    assert len(blocks) == 1
    graph = {x["@type"]: x for x in json.loads(blocks[0])["@graph"]}
    assert graph["WebSite"]["url"] == "https://wherecountriesstand.com/" and graph["WebSite"]["inLanguage"] == "en-GB"
    assert graph["WebSite"]["publisher"] == {"@id": "https://wheretheystand.uk/#org"}
    assert graph["Organization"] == {"@type": "Organization", "@id": "https://wheretheystand.uk/#org",
                                     "name": "Where They Stand", "url": "https://wheretheystand.uk/",
                                     "founder": {"@id": "https://wheretheystand.uk/about#rob-mitchell"}}
    # the maker, as the site's creator (kit 2.8.0)
    assert graph["Person"]["name"] == "Rob Mitchell"
    assert graph["WebSite"]["creator"] == {"@id": "https://wheretheystand.uk/about#rob-mitchell"}
    assert not {"potentialAction", "mainEntity"} & set(graph["WebSite"])


def test_beta_notice_links_to_the_report_form(indexed):  # noqa: F811
    """The phase tag beside the site's name (the family kit's phase.html, kit 2.8.0; the owner, 5 December 2026): the
    word "Beta", linking to the report form, with the whole of the family's banner for a screen reader, "Beta. This
    site is still being improved. Report a problem". The strip under the header is gone. The report form's
    introduction starts with the sentence, so a sighted reader meets it too."""
    api, _ = make(indexed, FakeClient())
    for page in ("/", "/about", "/corrections", "/privacy", "/small-print", "/votes", "/topics", "/countries",
                 "/missing"):
        text = " ".join(re.sub(r"<!--.*?-->", "", api.get(page).text, flags=re.S).split())
        assert ('<a class="wts-masthead__name" href="/">Where Countries Stand</a> <a class="wts-phase-tag" '
                'href="/corrections#report"><span class="wts-phase-tag__word">Beta</span><span '
                'class="wts-visually-hidden">. This site is still being improved. Report a problem</span></a>') \
            in text, page
        assert 'class="wts-phase"' not in text and "Beta notice" not in text, page
        assert "Alpha" not in text and "alpha" not in text.replace("ISO 3166 alpha-3", ""), page
    corrections = " ".join(api.get("/corrections").text.split())
    assert '<form class="report" id="report"> <p class="report__intro">This site is still being improved.' in corrections
    assert "<noscript>" in api.get("/").text


PAGES = ("/", "/about", "/methodology", "/corrections", "/named", "/privacy",
         "/small-print", "/glossary", "/use-it", "/status", "/data", "/missing")
# The family kit's short form in every footer (kit 2.5.0), and the full line on the About page (family GLOSSARY,
# "Independence")
INDEPENDENCE = "Independent. Not affiliated with the United Nations, and does not use the UN’s name or emblem."
INDEPENDENCE_IN_FULL = ("Where Countries Stand is independent. It is not affiliated with or endorsed by the United "
                        "Nations, and it does not use the UN’s name or emblem.")


def test_every_page_carries_the_family_binding_and_the_standard_furniture(indexed):  # noqa: F811
    """The header and footer are written once (web/partials/) and put into every page as it is served."""
    import re
    api, _ = make(indexed, FakeClient())
    for page in PAGES:
        text = api.get(page).text
        assert "<!--#include" not in text, page
        assert '<body class="wts-base wts-headings wts-cloth--countries">' in text and '<meta name="theme-color" content="#1F5F8B" media="(prefers-color-scheme: light)">' in text, page
        assert '<a class="wts-endorse" href="https://wheretheystand.uk/">' in text, page    # under the name
        assert '<nav class="wts-shelf"' in text, page                                         # the footer shelf
        footer = text[text.index("<footer>"):]
        assert INDEPENDENCE in " ".join(footer.split()), page                                # the footer's notices
        assert INDEPENDENCE_IN_FULL not in " ".join(footer.split()), page
        # the licence led by the permission to use it ("Use and quote", the owner, 5 December 2026)
        # and the briefings under CC BY 4.0 (decision 49)
        assert ("Quote it, share it, use it: just say where it came from. The code is under AGPL-3.0 and the "
                'briefings under <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>. Quotations '
                "from the UN’s records are © United Nations.") in " ".join(footer.split()), page
        assert "BY-NC" not in footer, page
        assert '<a class="wts-skip" href="#main">Skip to main content</a>' in text, page
        assert 'aria-label="Main"' in text and 'aria-label="About this site"' in footer, page
        assert "Where They Stand is applying to register as a charity in England and Wales." in text, page
        # no Gmail address on any page (the privacy notice names Gmail as where the site's email goes, from the
        # owner's privacy audit of 2 December 2026, but never the address)
        assert "the charity Where They Stand" not in text and "gmail.com" not in text.lower(), page
        assert '<a href="https://github.com/rj-mitchell/wherecountriesstand">Source code</a>' in text, page
        # the family's footer links, in the family's order (family GLOSSARY, "Footer links", kit 2.8.0), then the
        # maker's credit
        links = footer[footer.index('<nav aria-label="About this site">'):]
        links = re.findall(r'href="([^"]+)"', links[:links.index("</nav>")])
        assert links == ["/about", "/methodology", "/use-it", "/corrections", "/privacy", "/small-print", "/status",
                         "https://github.com/rj-mitchell/wherecountriesstand"], page
        assert '<p class="wts-foot__maker">Made by <a href="https://wheretheystand.uk/about#rob-mitchell">Rob ' \
               'Mitchell</a></p>' in footer, page
        # the hello in the page's source (decision 48)
        assert "<!-- Hello. You’re reading the source of Where Countries Stand." in text, page
        # the menu, in the family kit's header (decision 34): the main tasks first and About last. Methodology is in
        # the footer (above) and the glossary is linked from About (the test below)
        assert '<header class="wts-masthead">' in text and '<a class="wts-phase-tag"' in text, page
        sections = text[text.index('<nav class="sections wts-nav"'):]
        assert re.findall(r'href="([^"]+)"', sections[:sections.index("</nav>")]) == \
            ["/", "/topics", "/countries", "/votes", "/about"], page
        assert footer.index('<nav class="wts-shelf"') < footer.index('<nav aria-label="About this site">'), page
        assert " · " not in text and " — " not in text, page


def test_pages_left_out_of_the_footer_are_linked_from_about(indexed):  # noqa: F811
    api, _ = make(indexed, FakeClient())
    about = api.get("/about").text
    for page in ("/named", "/use-it", "/status", "/glossary", "/data"):
        assert f'<a href="{page}">' in about[about.index("<main"):], page


def test_data_and_api_says_what_each_read_only_address_returns(indexed):  # noqa: F811
    """A short page at /data (the owner, 6 December 2026; decision 54): each public, read-only address the pages use,
    an example, the licence and "please be gentle"; linked from About and Use it, not the footer, and in the sitemap.
    Each address it names answers here with JSON, and robots.txt lets crawlers read the free ones."""
    api, _ = make(indexed, FakeClient())
    r = api.get("/data")
    assert r.status_code == 200
    page = r.text
    main = page[page.index("<main"):page.index("</main>")]
    assert re.findall(r"<h1[ >].*?</h1>", main) == ["<h1>Data and API</h1>"]
    for address in ("/api/meta", "/api/countries", "/api/groups", "/api/corrections", "/api/status"):
        assert f"<dt><code>{address}</code></dt>" in main, address
        assert api.get(address).headers["content-type"].startswith("application/json"), address
        assert f"Allow: {address}\n" in api.get("/robots.txt").text, address
    assert "<dt><code>/api/briefings/</code> and a briefing’s code</dt>" in main
    assert "<dt><code>/api/statements?country=KEN</code></dt>" in main
    assert "curl https://wherecountriesstand.com/api/countries" in main
    assert '{"code": "AFG", "name": "Afghanistan", "kind": "member_state"}' in main
    # the licence as the small print words it: the site's own text CC BY 4.0, the UN's record under the UN's terms
    words = " ".join(re.sub(r"<[^>]+>", " ", main).split())
    assert "are under CC BY 4.0" in words and "is © United Nations and isn’t ours to license" in words
    assert "(non-commercial use, with attribution)" in words
    assert '<h2 id="gentle">Please be gentle</h2>' in main
    assert "'" not in words  # curly apostrophes only
    # linked from About and Use it, not from the footer (the family glossary, "Footer links")
    assert '<a href="/data">Data and API</a>' in api.get("/use-it").text
    footer = page[page.index("<footer>"):]
    assert 'href="/data"' not in footer
    assert re.search(r"<loc>[^<]*/data</loc>", api.get("/sitemap-pages.xml").text)
    # Where MPs Stand's address for its API page is sent here
    moved = api.get("/developers", follow_redirects=False)
    assert (moved.status_code, moved.headers["location"]) == (301, "/data")


def test_the_current_page_is_marked_in_the_navigation(indexed):  # noqa: F811
    api, _ = make(indexed, FakeClient())
    assert '<a href="/" aria-current="page">Ask</a>' in api.get("/").text
    about = api.get("/about").text
    assert about.count('<a href="/about" aria-current="page">') == 2      # the sections and the footer
    assert '<a href="/" aria-current="page">' not in about
    assert 'aria-current="page"' not in api.get("/missing").text
    assert '<a class="wts-masthead__name" href="/">Where Countries Stand</a>' in about   # the header's name is not marked


def test_family_files_are_served_and_its_partials_are_not(indexed):  # noqa: F811
    api, _ = make(indexed, FakeClient())
    icon = api.get("/favicon.ico")
    assert icon.status_code == 200 and icon.headers["content-type"] == "image/x-icon"
    assert icon.content == (SITE / "family" / "favicon.ico").read_bytes()
    assert api.get("/family/card.png").headers["cache-control"] == "public, max-age=86400"
    font = api.get("/family/fonts/source-serif-4-normal-latin.woff2")
    assert font.status_code == 200 and font.headers["cache-control"] == "public, max-age=604800"
    for path in ("/family/shelf.html", "/family/head.html", "/family/shelf", "/family/head", "/family/"):
        assert api.get(path).status_code == 404, path
    # the kit's VERSION is served, for the charity's nightly family check
    version = api.get("/family/VERSION")
    assert version.status_code == 200 and version.text.startswith("Where They Stand family kit")
    assert "site countries" in version.text


def test_a_missing_partial_stops_the_site_starting(tmp_path):
    from wcs.api.app import expand_includes
    (tmp_path / "header.html").write_text("<p>masthead</p>\n")
    assert expand_includes("<body>\n  <!--#include header-->\n</body>", tmp_path, tmp_path) == \
        "<body>\n  <p>masthead</p>\n</body>"
    with pytest.raises(FileNotFoundError):
        expand_includes("<!--#include footer-->", tmp_path, tmp_path)


def test_the_family_kit_copy_matches_its_version_file():
    """web/site/family/ is the kit as synced (family/kit/sync.mjs, which CI also checks when it can): its VERSION
    names the site and the hash of the files, and none of them has been edited since."""
    import hashlib
    family = SITE / "family"
    lines = dict(line.split(" ", 1) for line in (family / "VERSION").read_text().splitlines()[1:5])
    assert lines["site"] == "countries" and lines["base"] == "/family/"
    digest = hashlib.sha256()
    for path in sorted(p.relative_to(family).as_posix() for p in family.rglob("*")
                       if p.is_file() and p.name != "VERSION"):
        digest.update(path.encode() + b"\0" + (family / path).read_bytes() + b"\0")
    assert digest.hexdigest() == lines["sha256"]


def test_a_saved_briefing_comes_first_on_its_own_page():
    """On /b/<id> the script moves the briefing above the question box, as on Where MPs Stand and Where Councils
    Stand. Its question is the page's one h1 (decision 54), and the home page's display heading is not shown; while it
    is opened, its title is. A topic briefing is labelled with its topic. scripts/a11y.mjs opens saved briefings in a
    browser and checks the headings."""
    script = (SITE / "app.js").read_text()
    assert 'if (shared) { savedFirst(); openSaved(shared[1]); return; }' in script
    assert '$("lede").after($("result"));' in script
    assert 'questionHeading().textContent = question || "Briefing from UN records";' in script
    assert 'const h1 = el("h1", { id: "question" });' in script and "h.replaceWith(h1);" in script
    assert '$("lede").textContent' not in script
    css = (SITE / "styles.css").read_text()
    assert ".showing-result :is(#lede, .wts-lede, #proof, .home-live, .home-top__line) { display: none; }" in css
    assert 'if (b.topic) $("asked").replaceChildren("Topic briefing, ", el("a", { href: b.topic.path }, ' \
        'b.topic.title), ":");' in script
    assert '$("asked").replaceChildren("A reader asked:");' in script  # put back for the next question


def test_a_briefing_links_to_sister_sites(indexed):  # noqa: F811
    """After a briefing, with its address and report link, the same question is offered on Where MPs Stand, with
    that site's spine copied from the family shelf; only once a briefing is written (decision 24). scripts/a11y.mjs
    opens a saved briefing and a "No records found" one in a browser and checks the link is on the first only."""
    api, _ = make(indexed, FakeClient())
    for path in ("/", "/b/nosuchbriefing"):
        home = api.get(path).text
        main = home[home.index('id="briefing"'):home.index('id="sources-section"')]
        # after the briefing and its notes (address, report link), before any statements
        assert main.index('id="notes"') < main.index('id="sisters"') < main.index('id="statements"'), path
        # the spine it copies is the kit's own drawing, in the footer shelf of the same page
        assert '<svg class="wts-spine wts-cloth--mps"' in home[home.index('<nav class="wts-shelf"'):], path
    script = (SITE / "app.js").read_text()
    assert 'const MPS = "https://wherempsstand.com/";' in script
    assert 'const LIVES = "https://wherelivesstand.com/country/";' in script
    assert 'el("a", { href: `${MPS}?q=${encodeURIComponent(question)}` },\n      spine("mps"), ' \
        '"Ask the same question on Where MPs Stand")' in script
    assert 'document.querySelector(`.wts-shelf .wts-cloth--${site}`)' in script
    # shown on a written briefing only, never on "No records found", and cleared for each new question
    assert 'if (ev.answer && !ev.answer.no_records && !st.topic && !st.profile) sisters($("question").textContent, st.countries);' \
        in script
    # nor for a topic's briefing opened at its own address, as on the topic's page (decision 27)
    assert "const st = { drafting: null, saved: b.at.slice(0, 10), sources: [], id, topic: b.topic || null, profile: b.profile || null };" in script
    assert script.count("sisters(") == 3 and 'sisters("");' in script


def test_the_methodology_page_holds_the_method_and_about_links_to_it(indexed, monkeypatch):  # noqa: F811
    """The method moved from About to its own page, named as on the sister sites (decision 23): one heading of the
    first rank, its own title and address, in the sitemap, and the About page's old anchors still lead to it."""
    monkeypatch.setenv("WCS_SITE_URL", "https://countries.example")
    api, _ = make(indexed, FakeClient())
    method = api.get("/methodology").text
    assert "<title>Methodology | Where Countries Stand</title>" in method
    assert '<link rel="canonical" href="https://countries.example/methodology">' in method
    assert re.findall(r"<h1[ >]", method) == ["<h1>"] and "<h1>Methodology</h1>" in method
    for anchor in ("ai-briefings", "given", "checked", "record", "how", "impartiality"):
        assert f'id="{anchor}"' in method, anchor
    # the family's headings for the AI briefings (GLOSSARY, "AI briefings")
    for heading in ('<h2 id="ai-briefings">AI briefings</h2>', '<h3 id="given">What the model is given</h3>',
                    '<h3 id="checked">How it is checked</h3>'):
        assert heading in method
    assert "Briefings are written by AI." in method and "sentences that\n        no source supports are flagged" in method
    assert '<a href="/methodology" aria-current="page">' in method
    assert "<url><loc>https://countries.example/methodology</loc></url>" in api.get("/sitemap-pages.xml").text
    about = api.get("/about").text
    main = about[about.index("<main"):about.index("</main>")]
    # the old anchors on About, which others may link to, are kept, and About links each part of the methodology
    for anchor, link in (("ai-briefings", "/methodology#ai-briefings"), ("how", "/methodology"),
                         ("record", "/methodology#record"), ("impartiality", "/methodology#impartiality")):
        assert f'id="{anchor}"' in main and f'<a href="{link}"' in main, anchor
    assert 'id="given"' in main and 'id="checked"' in main and 'id="licences"' in main
    assert "Briefings are written by AI" in main
    # the family's words (GLOSSARY, "About pages"): the page is named for its footer link, opens with what the site is
    # for, the full independence line, who runs it with the charity's status, the family, the code and mistakes
    assert "<h1>About</h1>" in main and INDEPENDENCE_IN_FULL in " ".join(main.split())
    assert main.index('<p class="wts-lede">') < main.index("<h2")
    words = " ".join(re.sub(r"<[^>]+>", "", main).split())
    assert ("Where They Stand is applying to register as a charity in England and Wales; until it is registered, the "
            "site is run by its founder, Rob Mitchell, and once it is registered, the charity will run it.") in words
    for link in ("https://wheretheystand.uk/about#rob-mitchell", "https://wheretheystand.uk/",
                 "https://wheretheystand.uk/about#money", "https://wheretheystand.uk/donate",
                 "https://github.com/rj-mitchell/wherecountriesstand", "https://wherempsstand.com/",
                 "https://wherelivesstand.com/"):
        # a link whose words are its address prints without it again (kit 2.11.0: wts-print-bare)
        assert f'<a href="{link}">' in main or f'<a class="wts-print-bare" href="{link}">' in main, link
    assert '<a class="wts-print-bare" href="https://wheretheystand.uk/">wheretheystand.uk</a>' in main
    for shared in ("Running the site", "In the family", "More about the site", "Who runs it"):
        assert f">{shared}</h2>" not in main, shared
    assert '<a href="/named">If you’re named on this site</a>' in main
    corrections = api.get("/corrections").text
    assert '<a href="/named">If you’re named on this site</a>' in corrections[corrections.index("<main"):]
    assert '<a href="/methodology#ai-briefings">' in api.get("/").text   # the home page's disclosure


def test_a_sentence_whose_citations_all_failed_is_marked_like_one_with_no_source():
    """The verifier calls a sentence "invalid" when it carried citations and every one failed the check against the
    source's text, so all were removed: the page marks it as it does a sentence with no source (a dotted underline,
    never grey), and says why in words (decision 25, which replaces decision 20's grey). web/tests/ renders such a
    briefing, and scripts/a11y.mjs opens one in a browser, light and dark, and checks each mark."""
    script = (SITE / "briefing.js").read_text()
    assert 'const flagged = (seg) => seg.status === "unsupported" || seg.status === "invalid";' in script
    assert '"its citation did not match the source and was removed"' in script
    assert "so the citation was removed" not in (SITE / "app.js").read_text()  # the old note under the briefing
    css = (SITE / "styles.css").read_text()
    assert ".unsupported" not in css and "grey" not in (SITE / "methodology.html").read_text()
    assert "marked with a dotted underline" in (SITE / "methodology.html").read_text()


def test_cost_copes_with_the_sdks_own_names_and_records_cache_writes(settings):
    """Token counts in the SDK's own names cost the same as the site's (whose input includes the cache writes), and
    cache writes are recorded (as Where Councils Stand does)."""
    settings.raw["usage"] = {**settings.raw["usage"], "price_input_per_mtok": 4.0, "price_output_per_mtok": 20.0,
                             "price_cache_read_per_mtok": 0.4, "models": {}}
    ours = {"input_tokens": 1500, "output_tokens": 200, "cache_read_tokens": 3000, "cache_write_tokens": 500}
    raw = {"input_tokens": 1000, "output_tokens": 200, "cache_read_input_tokens": 3000,
           "cache_creation_input_tokens": 500}
    assert cost(settings, raw, "m") == cost(settings, ours, "m") == pytest.approx(
        1000 / 1e6 * 4 + 500 / 1e6 * 4 * 1.25 + 200 / 1e6 * 20 + 3000 / 1e6 * 0.4)
    assert cost(settings, {"input_tokens": 1000, "cache_read_input_tokens": None}, "m") == pytest.approx(0.004)
    state = open_state(settings)
    spending_record(settings, state).add("answer", "m", raw, visitor="v1")
    with state.connect() as con:
        row = con.execute("SELECT input_tokens, cache_read_tokens, cache_write_tokens FROM wts_spending").fetchone()
    assert tuple(row) == (1500, 3000, 500)


def test_status_says_when_briefings_are_paused_or_unavailable(indexed, monkeypatch):  # noqa: F811
    api, state = make(indexed, FakeClient(), daily_spend_cap_usd=0.5)
    api.app.state.parts.spending.add("answer", "m", {"input_tokens": 300_000}, visitor="v1")
    st = api.get("/api/status").json()
    assert st["briefings"] == "paused" and "Today’s budget" in st["briefings_note"]
    for name in ("WCS_ANTHROPIC_API_KEY", "ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN"):
        monkeypatch.delenv(name, raising=False)
    api, _ = make(indexed, None)
    assert api.get("/api/status").json()["briefings"] == "unavailable"


def test_status_keeps_the_backups_private(indexed):  # noqa: F811
    logs = indexed.data_dir / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    (logs / "update-20261101T0300.json").write_text(json.dumps({"started": "2026-11-01T03:00:00+00:00", "ok": True,
        "warnings": [], "errors": [], "needs_attention": True,
        "backups": [{"level": "error", "text": "the last off-site copy failed: secret detail"}]}))
    api, _ = make(indexed, FakeClient())
    st = api.get("/api/status")
    assert st.json()["last_update"]["ok"] is True and "secret detail" not in st.text and "backups" not in st.text


def test_the_use_it_page(indexed):  # noqa: F811
    """The page for anyone who wants to quote, cite or reuse the site (family GLOSSARY, "Use it"; decision 48): it
    opens with the owner's paragraph, then how to cite a briefing and a record, contact, the site in brief, and logo
    files that are really there. Briefings are CC BY 4.0 (decision 49), with nothing said against republishing them."""
    import re

    api, _ = make(indexed, FakeClient())
    text = api.get("/use-it").text
    assert "<title>Use it | Where Countries Stand</title>" in text
    main = " ".join(text[text.index("<main"):text.index("</main>")].split())
    assert main.startswith('<main class="columns prose" id="main"> <h1>Use it</h1> <p class="wts-lede">Use it. Quote '
                           "it, cite it, screenshot it and share it, in print, on air or online, commercial newsroom or "
                           "not. That’s what it’s for. Just say where it came from: credit Where Countries Stand and "
                           "link to the page.</p>")
    assert "doesn’t allow" not in main and "BY-NC" not in main and "non-commercial" not in main
    assert "mailto:admin@wherecountriesstand.com" in main and INDEPENDENCE_IN_FULL.replace("'", "’") in main
    assert "https://wherecountriesstand.com/b/[code]" in text and "S/PV.[number]" in text and "CC BY 4.0." in text
    # what the record covers, written in by the server as on the home page, so it reads without a script; the
    # page's own words ("from 1992") where the record can't be read
    assert 'id="coverage"' in text and "<dt>Security Council debates</dt><dd>2023 to 1 March 2023</dd>" in text
    assert "from 1992" in (SITE / "use-it.html").read_text()
    # the same five sources as the home page's list, in its order, and the mark called a mark
    listed = lambda page: re.findall(r"<dt>([^<]+)</dt>", page[page.index('id="coverage"'):])[:5]  # noqa: E731
    assert listed(text) == listed(api.get("/").text) == ["General Debate", "General Assembly debates",
                                                         "Security Council debates", "General Assembly votes",
                                                         "Security Council votes"]
    assert '<a href="/icon.svg">Mark (SVG)</a>' in main and "Logo (SVG)" not in main
    assert "[c.gd, c.ga, c.sc, c.votes, c.council_votes]" in (SITE / "use-it.js").read_text()
    files = re.findall(r'href="(/(?:family/)?[\w-]+\.(?:svg|png))"', main)
    assert {"/icon.svg", "/family/icon.svg", "/family/icon-512.png", "/family/card.png"} <= set(files)
    for f in files:
        assert api.get(f).status_code == 200, f


def test_the_status_page_reads_without_javascript(indexed):  # noqa: F811
    api, _ = make(indexed, FakeClient())
    text = api.get("/status").text
    noscript = text[text.index("<noscript>"):text.index("</noscript>")]
    assert '<a href="/api/status">/api/status</a>' in noscript
    assert '<script src="/status.js?v=' in text and 'id="status-live"' in text
    assert "/status</loc>" in api.get("/sitemap-pages.xml").text and "/use-it</loc>" in api.get("/sitemap-pages.xml").text


def test_the_home_page_carries_the_records_dates_without_a_script(indexed):  # noqa: F811
    """A crawler that may not ask /api/meta sees the dates, never an error (the review plan's A1)."""
    api, _ = make(indexed, FakeClient())
    home = api.get("/").text
    listed = home.split('id="coverage">', 1)[1].split("</dl>", 1)[0]
    assert "<dt>Security Council debates</dt><dd>2023 to 1 March 2023</dd>" in listed
    assert "<dt>General Debate</dt><dd>not loaded yet</dd>" in listed
    assert "could not be loaded" not in home
    # the same dates on a shared question's page
    assert "<dt>Security Council debates</dt><dd>2023 to 1 March 2023" in api.get("/", params={"q": "climate finance"}).text


def test_the_home_page_keeps_its_own_words_if_the_record_cannot_be_read(indexed, monkeypatch):  # noqa: F811
    import wcs.api.app as app_module

    def broken(settings):
        raise OSError("the record is being rewritten")

    monkeypatch.setattr(app_module, "coverage", broken)
    api, _ = make(indexed, FakeClient())
    home = api.get("/")
    assert home.status_code == 200
    assert "<dt>General Debate</dt><dd>from 1946</dd>" in home.text and "could not be loaded" not in home.text


def test_each_example_question_asks_what_it_says():
    """Each example on the home page links to the question it shows, and the General Debate it names is one the record
    holds in full (the 2025 debate, after the UX audit of December 2026)."""
    from urllib.parse import parse_qs, urlsplit

    home = (SITE / "index.html").read_text()
    examples = re.findall(r'<li><a href="(/\?q=[^"]+)">([^<]+)</a></li>', home[home.index('id="examples"'):])
    assert len(examples) == 5
    for href, text in examples:
        assert parse_qs(urlsplit(href).query)["q"] == [text], text
    assert "What did countries say about artificial intelligence in the 2025 General Debate?" in dict(examples).values()
    # and why the General Assembly's debates end about a year before the rest of the record
    assert "The General Assembly’s verbatim records are published about a year after each meeting" in " ".join(
        home.split())


def test_the_zoom_the_accessibility_statement_claims_is_checked():
    """400% zoom, as the family's other sites claim, backed by scripts/a11y.mjs's check at 320 pixels wide."""
    page = " ".join((SITE / "small-print.html").read_text().split())
    assert "Text can be enlarged to 400% without loss of content or sideways scrolling" in page and "200%" not in page
    script = (SITE.parents[1] / "scripts" / "a11y.mjs").read_text()
    assert "viewport: { width: 320, height: 800 }" in script and "`320px ${path}: the page scrolls sideways" in script


def test_briefings_are_under_cc_by_on_every_page(indexed):  # noqa: F811
    """Briefings moved from CC BY-NC 4.0 to CC BY 4.0 on 5 December 2026 (decision 49): no page offers them under the
    old licence or says they may not be sold or republished for profit. The small print says the change covers
    every briefing, and that quotations from the UN's records keep the UN's own terms."""
    api, _ = make(indexed, FakeClient())
    for page in PAGES:
        text = " ".join(api.get(page).text.split())
        assert "by-nc" not in text.lower() or page == "/small-print", page
        assert "for profit" not in text and "NonCommercial" not in text, page
    small = " ".join(api.get("/small-print").text.split())
    assert "Creative Commons Attribution 4.0 International licence (CC BY 4.0)" in small
    assert "This covers every briefing, including those written before 5 December 2026" in small
    assert "Quotations from the UN’s verbatim records, and the UN’s voting data, are © United Nations." in small
    assert "To the extent the law allows, Where They Stand is not liable for any loss arising from use of, or " \
           "reliance on, the site or its briefings." in small
    for section in ('id="terms"', 'id="reuse"', 'id="accessibility"', '<a href="/status">Status</a>'):
        assert section in small, section


def test_the_report_form_thanks_the_reader_and_the_tab_says_how_far_a_briefing_has_got():
    """The thank-you after a report (decision 48: every report is read by a person, docs/OPERATIONS.md), the empty
    corrections log, and the tab's title while a briefing is written (app.js)."""
    script = (SITE / "corrections.js").read_text()
    assert ('"Thank you. We have your report. Every report is read by a person, and spotting mistakes is how the '
            'record stays right."') in script
    assert "Nothing yet. When we put something right, it’s listed here with the date." in \
        (SITE / "corrections.html").read_text()
    app = (SITE / "app.js").read_text()
    for words in ('tabSays("Searching the record…")', 'tabSays("Writing…")', '"✓ Briefing ready" + SITE_TITLE',
                  'const SITE_TITLE = " | Where Countries Stand";'):
        assert words in app, words
