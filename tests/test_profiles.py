"""The countries' summaries (decision 64): which statements each is written from, chosen from the record by one rule;
what keeps one from being saved; the run that writes them, its limit and its second attempt; and where one is shown."""

from __future__ import annotations

from datetime import date, timedelta

import pytest
from conftest import model_of, speech
from fastapi.testclient import TestClient
from test_pipeline import TODAY, FakeClient, FakeStream
from wts_core.adapters.hashing import HashingEmbedder
from wts_core.state import StateDB
from wts_core.testing import FixedClock

from wcs import profiles as P
from wcs.api.app import create_app, site_parts
from wcs.engine import Engine
from wcs.rag.pipeline import Pipeline
from wcs.state import open_state
from wcs.store.parquet import write_by_year

CLOCK = FixedClock("2026-10-24T09:00:00+00:00")
LONG = "Kenya calls for the reform of the Security Council and for two permanent seats for Africa. " + "We say so. " * 40
MIDDLE_EAST = "The situation in the Middle East"


def records(settings):
    """Kenya: three General Debate statements and seven others; Fiji: two debates; Tuvalu: one."""
    gd = [speech(f"gd:{y - 1945}:{code}", date(y, 9, 25), code, LONG, source="gd", agenda="General debate")
          for code, years in (("KEN", (2021, 2023, 2024, 2025)), ("FJI", (2024, 2025)), ("TUV", (2025,))) for y in years]
    gd.append(speech("gd:80:KEN:reply", date(2025, 9, 28), "KEN", LONG, source="gd",
                     agenda="General debate: right of reply"))
    sc = [speech(f"sc:S/PV.9{i}:0001", date(2024, 1, 5) + timedelta(days=30 * i), "KEN", LONG, agenda=agenda)
          for i, agenda in enumerate([MIDDLE_EAST] * 4 + ["The situation in Haiti (S/2024/12)"] * 2
                                     + ["Maintenance of international peace and security"] * 8)]
    sc.append(speech("sc:S/PV.950:0001", date(2026, 9, 1), "KEN", LONG, behalf="African Group", agenda=MIDDLE_EAST))
    sc.append(speech("sc:S/PV.951:0001", date(2026, 9, 2), "KEN", "Thank you.", agenda=MIDDLE_EAST))
    write_by_year(settings.parquet_dir, "gd", gd)
    write_by_year(settings.parquet_dir, "sc", sc)


def good(kw):
    first = next(b for b in kw["messages"][0]["content"] if b["type"] == "search_result")
    said = first["content"][0]["text"]
    cite = [{"search_result_index": 0, "cited_text": said, "source": "x"}]
    return [{"text": "**In brief**\n- "},
            {"text": "On 25 September 2025 Kenya called for two permanent seats for Africa.", "citations": cite},
            {"text": "\n- "}, {"text": "It called for reform of the Security Council.", "citations": cite},
            {"text": "\n\n**Reform of the Security Council**\n"}, {"text": "Kenya asked for change.", "citations": cite},
            {"text": "\n\nAbout the evidence: the records supplied run from 2023 to 2025."}]


def bad(kw):
    return [*good(kw)[:-1], {"text": " Kenya has long led on this subject, and Mr. Kimani agreed."}]


class Scripted(FakeClient):
    """Writes each of ``briefings`` in turn, then the last again and again."""

    def __init__(self, *briefings):
        super().__init__()
        self.briefings = list(briefings)

    def _stream(self, **kw):
        write = self.briefings[min(len(self.calls), len(self.briefings) - 1)]
        self.calls.append(kw)
        if isinstance(write, Exception):
            raise write
        return FakeStream(write(kw))


@pytest.fixture
def run(settings):
    records(settings)
    db = open_state(settings)
    parts = site_parts(settings, db, CLOCK)

    def go(client, **kw):
        pipe = Pipeline(settings, Engine(settings, embedder=HashingEmbedder(64), today=TODAY), client=model_of(client),
                        today=TODAY)
        kw.setdefault("max_cost_usd", 5.0)
        return P.write_profiles(settings, db, pipe, parts.archive, clock=CLOCK, progress=lambda _: None, **kw)
    go.db, go.archive, go.settings = db, parts.archive, settings
    return go


# The evidence


@pytest.mark.parametrize(("agenda", "subject"), [
    ("Report of the Secretary-General on the situation in Abyei (S/2026/821)", "The situation in Abyei"),
    ("Agenda item 123: Strengthening of the United Nations system", "Strengthening of the United Nations system"),
    ("Agenda item 13 and 117: Follow-up to the outcomes of the major summits",
     "Follow-up to the outcomes of the major summits"),
    ("The situation in the Middle East, including the Palestinian question",
     "The situation in the Middle East, including the Palestinian question"),
    ("Small arms", "Small arms"), ("", ""), (None, "")])
def test_an_agenda_items_subject_is_named_without_the_words_around_it(agenda, subject):
    assert P.subject_of(agenda) == subject


def test_only_a_countrys_own_statements_since_2022_are_read(settings):
    records(settings)
    said = P.spoken(settings.parquet_dir / "records", hidden=["sc:S/PV.90:0001"])
    kenya = {s.record_id for s in said["KEN"]}
    assert {"gd:78:KEN", "gd:79:KEN", "gd:80:KEN", "sc:S/PV.91:0001"} <= kenya
    # not before 2022, nor on behalf of a group, nor a right of reply, nor one hidden while a concern is decided
    assert not kenya & {"gd:76:KEN", "sc:S/PV.950:0001", "gd:80:KEN:reply", "sc:S/PV.90:0001"}


def test_the_statements_are_chosen_by_one_rule_debates_first_then_each_subject_in_turn(settings):
    records(settings)
    said = P.spoken(settings.parquet_dir / "records")
    overall, recent = P.counted(said["KEN"], TODAY)
    # an item that names no subject is never said to be what a country spoke on, however often it did
    assert overall == [(MIDDLE_EAST, 5), ("The situation in Haiti", 2)] and recent == [(MIDDLE_EAST, 1)]
    picked = [s.record_id for s in P.chosen(said["KEN"], TODAY)]
    assert picked[:7] == ["gd:80:KEN", "gd:79:KEN", "sc:S/PV.93:0001", "sc:S/PV.95:0001", "sc:S/PV.92:0001",
                          "sc:S/PV.94:0001", "gd:78:KEN"]
    assert "sc:S/PV.951:0001" not in picked  # "Thank you." says nothing
    assert len(picked) == len(set(picked)) <= P.STATEMENTS
    assert [s.record_id for s in P.chosen(said["FJI"], TODAY)] == ["gd:80:FJI", "gd:79:FJI"]


def test_no_country_is_read_beyond_the_same_bounds():
    said = [P.Spoken(f"r{i}", "sc", date(2026, 1, 1) + timedelta(days=i), f"Subject {i % 9}", 1000) for i in range(200)]
    picked = P.chosen(said, TODAY)
    assert sum(s.words for s in picked) == P.WORDS and len(picked) == 10
    assert len(P.chosen([P.Spoken(s.record_id, "sc", s.on, s.agenda, 100) for s in said], TODAY)) == P.STATEMENTS


def test_a_sample_runs_from_the_longest_record_to_the_shortest():
    assert P.spread(list(range(193)), 3) == [0, 96, 192] and P.spread([1, 2], 10) == [1, 2] and P.spread([1, 2], 1) == [1]
    assert P.spread([1, 2], 0) == []


# What keeps one from being saved


def test_what_keeps_a_summary_from_being_saved():
    def answer(*segs, **kw):
        return {"markdown": "", "quotes_unverified": 0, **kw, "segments": [
            {"text": t, "status": s, "sources": [], "misquotes": [], "loaded": []} for t, s in segs]}
    name = "Iran (Islamic Republic of)"
    fine = answer(("It called for talks.", "cited"), ("About the evidence: Iran's records run to 2026.", "unsupported"))
    assert P.fault(fine, [], name) is None
    for text, why in (("Mr. Smith agreed.", "names a person"), ("The vote was 12 in favour.", "gives a vote tally"),
                      ("Iran wants this.", "says something of the country")):
        assert why in P.fault(answer((text, "unsupported")), [], name)[0]
    assert P.fault(answer(("Iranians agreed on it.", "unsupported")), [], name) is None  # one passage, naming no one
    assert "3 passages" in P.fault(answer(*[("It was so.", "unsupported")] * 3), [], name)[0]
    assert "markup" in P.fault(answer(markdown="<cite>x</cite>"), [], name)[0]
    misquoted = answer(("It said so.", "cited"), quotes_unverified=1)
    misquoted["segments"][0]["misquotes"] = [{"start": 0, "end": 2, "text": "no such words"}]
    assert P.fault(misquoted, [], name) == ("a quotation is not in its source word for word", ["no such words"])
    loaded = answer(("The regime said so.", "cited"))
    loaded["segments"][0]["loaded"] = [{"start": 4, "end": 10, "word": "regime"}]
    assert P.fault(loaded, [], name)[1] == ["regime"]
    twice = answer(markdown='It said "we must act now" and that "we must act now" [Source 1].')
    assert "given twice" in P.fault(twice, [], name)[0]


# The run


def test_a_summary_is_written_from_the_chosen_statements_and_kept(run):
    client = Scripted(good)
    done = run(client, only=["ken", "fji", "tuv"])
    assert [(o.code, bool(o.briefing_id)) for o in done.outcomes] == [
        ("KEN", True), ("FJI", True), ("TUV", False)]  # most statements first
    assert "too few for a summary" in done.outcomes[2].outcome
    assert done.written == 2 and len(client.calls) == 2 and done.stopped is None and done.spent_usd > 0
    call = client.calls[0]["messages"][0]["content"]
    results = [b for b in call if b["type"] == "search_result"]
    assert 7 <= len(results) <= P.STATEMENTS and all("Kenya" in r["title"] for r in results)
    asked = call[-1]["text"]
    assert "Question: What has Kenya said at the United Nations since 2022?" in asked
    assert "no groups of countries and no stance labels" in asked and f"{MIDDLE_EAST} (5 days)" in asked
    version, b = P.current(run.db, run.archive, "KEN")
    assert b.options == {"mode": "summary", "profile": "KEN"} and version["cost_usd"] > 0
    assert [e["type"] for e in b.events] == ["plan", "sources", "text", "final"]
    assert all(not e.get("usage") for e in b.events)
    # not again, unless asked
    assert [o.outcome for o in run(client, only=["ken"]).outcomes] == ["already written"] and len(client.calls) == 2
    assert run(client, only=["ken"], force=True).written == 1 and len(P.versions(run.db, "KEN")) == 2


def test_what_a_run_spends_is_outside_the_sites_caps(run):
    run(Scripted(good), only=["ken"])
    with run.db.connect() as con:
        assert con.execute("SELECT count(*) FROM wts_spending").fetchone()[0] == 0


def test_one_that_could_mislead_is_written_once_more_told_what_was_wrong(run):
    client = Scripted(bad, good)
    done = run(client, only=["ken"])
    assert done.written == 1 and len(client.calls) == 2
    again = client.calls[1]["messages"][0]["content"][-1]["text"]
    assert "An earlier version was not used" in again and "Mr. Kimani agreed" in again
    client = Scripted(bad)
    done = run(client, only=["fji"])
    assert done.written == 0 and done.outcomes[0].outcome.startswith("held back: ") and len(client.calls) == 2
    assert P.current(run.db, run.archive, "FJI") is None and done.spent_usd > 0


def test_a_run_stops_before_its_limit_and_after_failures_in_a_row(run, monkeypatch):
    done = run(Scripted(good), max_cost_usd=0.1)
    assert done.written == 0 and "limit of $0.10" in done.stopped
    monkeypatch.setattr(P, "FAILURES", 2)
    done = run(Scripted(RuntimeError("overloaded")), only=["ken", "fji"])
    assert done.stopped == "2 failures, one after another" and P.versions(run.db, "KEN") == []
    with pytest.raises(ValueError, match="no such country: xyz"):
        run(Scripted(good), only=["xyz"])
    assert run(None, only=["ken"]).stopped == "no API key"


def test_one_withdrawn_or_hidden_is_passed_over(run):
    run(Scripted(good), only=["ken"])
    first = P.current(run.db, run.archive, "KEN")[1].id
    run(Scripted(good), only=["ken"], force=True)
    second = P.current(run.db, run.archive, "KEN")[1].id
    hidden = [{"item": f"/b/{second}", "note": "Hidden for now."}]
    assert P.current(run.db, run.archive, "KEN", hidden)[1].id == first != second
    record = [{"item": "record:gd:80:KEN", "note": "Hidden for now."}]
    assert P.for_page(run.db, run.archive, "KEN", record) is None  # a record among its sources is hidden


# Where it is shown


def page_of(run, shown):
    run.settings.raw["profiles"] = {"shown": shown}
    pipe = Pipeline(run.settings, Engine(run.settings, embedder=HashingEmbedder(64), today=TODAY), today=TODAY)
    return TestClient(create_app(run.settings, pipeline=pipe, state=StateDB(run.db.path)))


def test_a_countrys_page_shows_it_only_once_the_owner_says_so(run, settings):
    assert settings.section("profiles") == {"shown": False}  # as it ships
    run(Scripted(good), only=["ken"])
    bid = P.current(run.db, run.archive, "KEN")[1].id
    off = page_of(run, False).get("/countries/ken").text
    assert "country-profile" not in off and "with no AI. The UN’s names" in off and bid not in off
    site = page_of(run, True)
    on = site.get("/countries/ken").text
    assert '<h2 id="profile-head">What it has said since 2022</h2>' in on and "A summary written by AI on" in on
    assert "<li>On 25 September 2025 Kenya called for two permanent seats for Africa.</li>" in on
    assert "[Source" not in on and f'<a href="/b/{bid}">Read the whole summary, with its sources</a>' in on
    assert "but for the summary marked as AI’s" in on and "but for the summary at the top" in site.get("/countries").text
    assert "country-profile" not in site.get("/countries/fji").text  # none written


def test_its_own_address_says_the_question_is_the_sites(run):
    run(Scripted(good), only=["ken"])
    bid = P.current(run.db, run.archive, "KEN")[1].id
    got = page_of(run, False).get(f"/api/briefings/{bid}").json()
    assert got["profile"] == {"name": "Kenya", "path": "/countries/ken"} and got["topic"] is None
    assert got["question"].startswith("What has Kenya said at the United Nations since 2022?")
