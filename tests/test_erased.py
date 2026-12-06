"""A restore from a backup does not bring back what was erased after the backup was made (wcs/erased.py; the
charity's privacy plan of December 2026, Part C, item 8; docs/DECISIONS.md, 51).

The scenario is the one the plan names: a backup is made; then a report is closed (its contact address deleted), a
statement is withdrawn by its author, a briefing is withdrawn, and, this site's own, the questions of two withdrawn
briefings are kept off the corrections page because they hold someone's personal details (`wcs hide-question`,
`wcs withdraw --hide-question`); then the backup is restored with `wcs restore`. Without the record of erasures
every one of them would be back, and the two questions listed again.

Until 1 February 2027 `wcs restore` takes only a database that still has the tables the site made before the shared
package (``wcs.state.BACKUPS``), as the server's has and a database begun in a test has not. So the scenario is run
twice: on the old database of tests/golden/old-state.sql, moved to the shared package as the server's was, on the
day the other tests start (13 November 2026); and on a database begun afresh, on a day after the old tables have
gone (2 February 2027). The tests that hold the nightly tidy's exact words are run on the second alone."""

from __future__ import annotations

import json
import sqlite3
from datetime import UTC, datetime, timedelta

import pytest
import shared
from fastapi.testclient import TestClient
from test_observe import ask, run
from wts_core.adapters.hashing import HashingEmbedder
from wts_core.replies import Item
from wts_core.testing import FixedClock

from wcs import cli, erased
from wcs.api.app import create_app
from wcs.reference.countries import countries
from wcs.state import BACKUPS, ERASED_EXTRA, QUESTION_HIDDEN, hidden_questions, open_state

WITH_THE_OLD_TABLES = "the old database, moved, before the old tables go"
AFRESH = "a database begun afresh, after the old tables have gone"

STATEMENT = {"role": "Permanent Representative", "text": "Our position is set out in the record we gave.",
             "link": None}
PRIVATE = "What did Jane Example of 12 High Street say?"
PRIVATE_TOO = "What did John Example of 3 Low Road tell the Council?"
CREATE_REPORTS = ("CREATE TABLE wts_reports (id INTEGER PRIMARY KEY, at TEXT NOT NULL, kind TEXT, page TEXT, message "
                  "TEXT NOT NULL, contact TEXT, briefing_id TEXT, status TEXT, closed_at TEXT, resolution TEXT, "
                  "public_note TEXT)")


def started(settings, monkeypatch, which):
    """The site over a scripted pipeline, on a fixed clock (tests/test_observe.py's ``site``, on either database)."""
    if which == WITH_THE_OLD_TABLES:
        settings.data_dir.mkdir(parents=True, exist_ok=True)
        con = sqlite3.connect(settings.state_db)
        con.executescript((shared.GOLDEN / "old-state.sql").read_text(encoding="utf-8"))
        con.close()
    clock = FixedClock(shared.START if which == WITH_THE_OLD_TABLES else "2027-02-02T12:00:00+00:00")
    monkeypatch.setattr(cli, "CLOCK", clock)
    monkeypatch.setattr(cli, "_embedder", lambda: HashingEmbedder(64))  # no model is fetched in a test
    pipeline = shared.ScriptedPipeline(clock.advance, settings.answer["model"], countries())
    db = open_state(settings, clock)
    api = TestClient(create_app(settings, pipeline=pipeline, state=db, clock=clock))
    api.clock, api.settings, api.db, api.pipeline = clock, settings, db, pipeline
    return api


@pytest.fixture(params=[WITH_THE_OLD_TABLES, AFRESH])
def site(request, settings, monkeypatch):
    return started(settings, monkeypatch, request.param)


@pytest.fixture
def fresh(settings, monkeypatch):
    return started(settings, monkeypatch, AFRESH)


def rows(api, sql, *args):
    con = sqlite3.connect(api.db.path)
    con.row_factory = sqlite3.Row
    try:
        return [dict(r) for r in con.execute(sql, args)]
    finally:
        con.close()


def flags(api):
    return rows(api, "SELECT briefing_id, at FROM withdrawn_questions_hidden ORDER BY briefing_id")


def cached(api, bid):
    """How many cached answers are the briefing's."""
    return rows(api, "SELECT count(*) AS n FROM wts_answer_cache WHERE events LIKE ?", f"%{bid}%")[0]["n"]


def log_of_corrections(api, ids):
    """The corrections log as readers are given it, worked out afresh (the site remembers it for a minute): the
    question it gives for each of ``ids`` that it lists, and the whole of what it said."""
    api.clock.advance(61)
    answer = api.get("/api/corrections")
    return {entry["id"]: entry["question"] for entry in answer.json() if entry["id"] in ids}, answer.text


def set_up(api):
    """What the site holds before the backup: a briefing with two published statements beside it, two reports with
    a contact address, a briefing withdrawn with its question listed, and one more saved."""
    replies, archive = api.app.state.replies, api.app.state.parts.archive
    bid = ask(api)[-1]["briefing_id"]
    assert api.post("/api/report", json={"kind": "error", "contact": "closed-later@example.org",
                                         "message": "The date in the second point is wrong."}).status_code == 200
    assert api.post("/api/report", json={"kind": "other", "contact": "stays-open@example.org",
                                         "message": "A report that stays open throughout."}).status_code == 200
    beside = Item(address=f"/b/{bid}")
    withdrawn = replies.submit(item=beside, name="Ada Example", email="ada@mission.example", **STATEMENT)
    shown = replies.submit(item=beside, name="Bea Example", email="bea@mission.example", **STATEMENT)
    for sid in (withdrawn, shown):
        replies.publish(sid, checked="Replied from the mission's published address")
    archive.save(PRIVATE, {}, [{"type": "final"}], id="Private01")
    archive.save(PRIVATE_TOO, {}, [{"type": "final"}], id="Private02")
    assert run("withdraw", "--reason", "It was wrong about a date.", "--", "Private01") == "withdrawn\n"
    return bid, withdrawn, shown


def back_up(api, tmp_path):
    """The nightly backup, as the timer makes it. (The command first notes what the database has erased.)"""
    backups = tmp_path / "backups"
    assert run("backup", "--to", str(backups)).startswith("backup: ")
    (archive,) = backups.glob(f"{BACKUPS.prefix}*")
    return archive


def report_of(api, contact):
    return next(r["id"] for r in api.app.state.replies.reports() if r["contact"] == contact)


def held(api):
    """Everything the scenario could change, as the database holds it."""
    return {"contacts": rows(api, "SELECT id, at, contact FROM wts_reports ORDER BY id"),
            "statements": rows(api, "SELECT id, status, closed_at, email FROM wts_statements ORDER BY id"),
            "briefings": rows(api, "SELECT id, created_at, question, withdrawn_at, withdrawn_reason FROM "
                                   "wts_briefings ORDER BY id"),
            "flags": flags(api)}


def test_a_restore_does_not_bring_back_what_was_erased_since_the_backup(site, tmp_path):
    replies = site.app.state.replies
    bid, withdrawn, shown = set_up(site)
    mine = (bid, "Private01", "Private02")
    assert cached(site, bid) == 1
    archive = back_up(site, tmp_path)
    already = {(e["what"], e["id"]) for e in erased.read(site.db.path)}   # what the database had erased before
    in_the_backup = held(site)

    # the next day: a report is closed, a statement withdrawn, a briefing withdrawn, and two questions that hold
    # someone's personal details come off the corrections page (one of a briefing already withdrawn, one withdrawn
    # now)
    site.clock.advance(days=1)
    closed, open_ = report_of(site, "closed-later@example.org"), report_of(site, "stays-open@example.org")
    replies.close(closed, outcome="resolved", note="Put right.")
    replies.withdraw(withdrawn, note="Its author asked.")
    assert run("withdraw", "--reason", "It attributed a statement to the wrong country.", "--", bid) == "withdrawn\n"
    assert run("hide-question", "--", "Private01") == "question hidden\n"
    assert run("withdraw", "--reason", "It named a private person.", "--hide-question", "--", "Private02") \
        == "withdrawn\n"
    before = held(site)
    contact = {r["id"]: r["contact"] for r in before["contacts"]}
    assert contact[closed] is None and contact[open_] == "stays-open@example.org"
    assert [f["briefing_id"] for f in before["flags"]] == ["Private01", "Private02"]
    assert cached(site, bid) == 0
    listed, said = log_of_corrections(site, mine)
    assert listed == {bid: listed[bid], "Private01": None, "Private02": None}
    assert "Jane" not in said and "John" not in said

    # the restore: the command notes what the live database had erased, then puts the backup in its place
    assert run("restore", str(archive), "--yes").startswith("restored ")
    assert held(site) == in_the_backup                                       # all of it back, as a backup must be
    assert rows(site, "SELECT contact FROM wts_reports WHERE id = ?", closed) == [{"contact": "closed-later@example.org"}]
    assert rows(site, "SELECT status FROM wts_statements WHERE id = ?", withdrawn) == [{"status": "published"}]
    assert rows(site, "SELECT withdrawn_at FROM wts_briefings WHERE id IN (?, 'Private02')", bid) \
        == [{"withdrawn_at": None}] * 2
    assert flags(site) == [] and hidden_questions(site.db) == set()
    # and the question that was kept off the corrections page is listed on it again, for anyone to read
    listed, said = log_of_corrections(site, mine)
    assert listed == {"Private01": PRIVATE} and "Jane Example of 12 High Street" in said
    record = {(e["what"], e["id"]) for e in erased.read(site.db.path)}
    assert already <= record and record - already == {
        ("report-contact", closed), ("statement", withdrawn), ("briefing", bid), ("briefing", "Private02"),
        (QUESTION_HIDDEN, "Private01"), (QUESTION_HIDDEN, "Private02")}
    # numbers and times: no address, and not a word of a question
    written = erased.record_path(site.db.path).read_text()
    for kept_back in ("example.org", "mission.example", "Jane", "High Street", "John", "Low Road", "climate"):
        assert kept_back not in written, kept_back
    assert erased.record_path(site.db.path) == site.settings.data_dir / "erased.jsonl"   # beside the database
    assert oct(erased.record_path(site.db.path).stat().st_mode & 0o777) == "0o600"

    # erased again, by the command the restore notes name (the site does the same when it starts, and each night)
    assert run("reapply-erased") == ("Erased again after a restore: 1 report contact address(es) deleted, "
                                     "1 statement(s) ended, 2 briefing(s) withdrawn, 2 question-hidden.\n")
    # everything is as it was before the restore: what was erased is erased, each flag has the time the question
    # was first hidden, and nothing else has changed
    assert held(site) == before
    assert rows(site, "SELECT action, note FROM wts_statement_log WHERE statement = ? ORDER BY id DESC LIMIT 1",
                withdrawn) == [{"action": "withdrawn",
                                "note": "Ended again after a restore from a backup made before it ended."}]
    # the withdrawn briefing's cached answer went again with it, or the same question would be answered with it
    assert cached(site, bid) == 0
    listed, said = log_of_corrections(site, mine)
    assert listed == {bid: listed[bid], "Private01": None, "Private02": None}
    assert "Jane" not in said and "John" not in said
    # the statement still shown and the report still open are as they were
    assert rows(site, "SELECT status, email FROM wts_statements WHERE id = ?", shown) \
        == [{"status": "published", "email": "bea@mission.example"}]
    assert run("reapply-erased") == "Nothing erased had come back: no restore to make good.\n"
    assert held(site) == before


def test_the_site_erases_again_when_it_starts_and_the_nightly_tidy_says_what_it_did(fresh, tmp_path):
    site, replies = fresh, fresh.app.state.replies
    set_up(site)
    archive = back_up(site, tmp_path)
    site.clock.advance(days=1)
    closed = report_of(site, "closed-later@example.org")
    replies.close(closed, outcome="resolved")
    assert run("hide-question", "--", "Private01") == "question hidden\n"
    hidden_at = flags(site)
    # the night's tidy notes both, after the right of reply's own line and old reports' (decision 52, which put
    # its step between the two: the place looked at here moved one line down for it)
    said = run("tidy").splitlines()
    noted = "Nothing erased had come back: no restore to make good. 2 new erasure(s) noted in erased.jsonl."
    after = next(n for n, line in enumerate(said) if line.startswith("right of reply: "))
    assert said[after + 1].startswith("Reports: 0 closed more than 6 years ago") and said[after + 2] == noted
    run("restore", str(archive), "--yes")
    assert rows(site, "SELECT contact FROM wts_reports WHERE id = ?", closed) == [{"contact": "closed-later@example.org"}]
    assert flags(site) == []
    # the site is started again on the restored database, as the restore notes say: before it answers anything
    again = TestClient(create_app(site.settings, pipeline=site.pipeline, state=open_state(site.settings, site.clock),
                                  clock=site.clock))
    assert rows(site, "SELECT contact FROM wts_reports WHERE id = ?", closed) == [{"contact": None}]
    assert flags(site) == hidden_at
    log = again.get("/api/corrections")
    assert {entry["id"]: entry["question"] for entry in log.json()} == {"Private01": None} and "Jane" not in log.text
    assert "Nothing erased had come back: no restore to make good. 0 new erasure(s) noted in erased.jsonl." \
        in run("tidy").splitlines()

    # and where the site was not started first, the night's tidy does it and says so
    (site.settings.data_dir / "state.db.before-restore").unlink()   # the owner has dealt with the kept copy
    run("restore", str(archive), "--yes")
    assert flags(site) == []
    assert ("Erased again after a restore: 1 report contact address(es) deleted, 1 question-hidden. 0 new "
            "erasure(s) noted in erased.jsonl.") in run("tidy").splitlines()
    assert flags(site) == hidden_at


def test_until_the_old_tables_go_the_tidy_after_a_restore_takes_the_address_from_them_too(settings, monkeypatch,
                                                                                         tmp_path):
    """Until 1 February 2027 the database still has the tables the site made before the shared package, kept within
    the site's promises each night (``wcs.state.OLD_TABLES``). A restore brings a deleted address back in both: the
    package's row is put right when the site starts, and the old row by `wcs tidy`, which is why the restore
    instructions say to run it straight after a restore."""
    site = started(settings, monkeypatch, WITH_THE_OLD_TABLES)
    replies = site.app.state.replies
    named = report_of(site, "named@example.org")   # a request to remove a name, sent before the move
    run("tidy")                                    # a night's tidy before the backup: what goes by its age has gone
    archive = back_up(site, tmp_path)
    site.clock.advance(days=1)
    replies.close(named, outcome="resolved", note="Removed.")
    run("tidy")
    assert rows(site, "SELECT contact FROM wts_reports WHERE id = ?", named) == [{"contact": None}]
    assert rows(site, "SELECT contact FROM reports WHERE id = ?", named) == [{"contact": ""}]
    run("restore", str(archive), "--yes")
    assert rows(site, "SELECT contact FROM wts_reports WHERE id = ?", named) == [{"contact": "named@example.org"}]
    assert rows(site, "SELECT contact FROM reports WHERE id = ?", named) == [{"contact": "named@example.org"}]
    assert ("Erased again after a restore: 1 report contact address(es) deleted. 0 new erasure(s) noted in "
            "erased.jsonl.") in run("tidy").splitlines()
    assert rows(site, "SELECT contact FROM wts_reports WHERE id = ?", named) == [{"contact": None}]
    assert rows(site, "SELECT contact FROM reports WHERE id = ?", named) == [{"contact": ""}]
    assert b"named@example.org" not in site.settings.state_db.read_bytes()   # written out afresh: not in the file


def test_a_backup_made_while_an_earlier_restores_copy_is_kept_leaves_the_record_alone(fresh, tmp_path):
    """Between a restore and the owner dealing with the copy it kept (data/state.db.before-restore), nothing
    brings the record up to date from the database: a backup then is made without touching it."""
    site = fresh
    set_up(site)
    archive = back_up(site, tmp_path)
    site.clock.advance(days=1)
    assert run("hide-question", "--", "Private01") == "question hidden\n"
    run("restore", str(archive), "--yes")
    assert (site.settings.data_dir / "state.db.before-restore").is_file()
    assert (QUESTION_HIDDEN, "Private01") in {(e["what"], e["id"]) for e in erased.read(site.db.path)}
    written = erased.record_path(site.db.path).read_bytes()
    site.clock.advance(days=1)
    run("backup", "--to", str(tmp_path / "more"))
    assert erased.record_path(site.db.path).read_bytes() == written


def test_a_number_alone_is_never_enough_and_old_entries_go(tmp_path):
    """After a restore the next report takes the number of one that came after the backup: an entry is matched by
    its number and its time of arrival together. An entry no backup could still contradict is dropped."""
    db = tmp_path / "state.db"
    con = sqlite3.connect(db)
    con.execute(CREATE_REPORTS)
    now = datetime(2026, 12, 5, 12, tzinfo=UTC)
    con.execute("INSERT INTO wts_reports (id, at, message, contact, closed_at) VALUES (1, ?, 'x', NULL, ?)",
                ((now - timedelta(days=3)).isoformat(), (now - timedelta(days=1)).isoformat()))
    con.commit()
    assert erased.note(db, now) == 1 and erased.note(db, now) == 0
    # a different report now has the number 1 (the database was restored, and a new report arrived)
    con.execute("UPDATE wts_reports SET at = ?, contact = 'new@example.org', closed_at = NULL WHERE id = 1",
                (now.isoformat(),))
    con.commit()
    assert erased.reapply(db, now) == {"report-contact": 0, "statement": 0, "briefing": 0}
    assert con.execute("SELECT contact FROM wts_reports").fetchone() == ("new@example.org",)
    con.close()
    later = now + timedelta(days=erased.KEEP_DAYS + erased.THREE_MONTHS + 5)
    assert json.loads(erased.record_path(db).read_text().splitlines()[0])["id"] == 1
    erased.note(db, later)
    assert erased.read(db) == []                     # too old for any backup still kept to hold the address
    assert BACKUPS.keep_offsite < erased.KEEP_DAYS   # an erasure is remembered longer than any backup lasts
    assert erased.note(tmp_path / "nowhere" / "state.db", now) == 0
    assert not erased.record_path(tmp_path / "nowhere" / "state.db").exists()


def test_a_hidden_question_is_matched_by_its_briefings_id_and_time_and_is_forgotten_with_the_backups(tmp_path):
    """This site's own kind of erasure (``wcs.state.ERASED_EXTRA``): the flag is put back only on the briefing it
    was set on (its id and the time it was written together), with the time it was first hidden; on a database
    with no such briefing, or without the site's table, nothing is done; and the entry goes once no backup still
    kept could have been made before the question was hidden."""
    db = tmp_path / "state.db"
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE wts_briefings (id TEXT PRIMARY KEY, created_at TEXT NOT NULL, question TEXT, "
                "withdrawn_at TEXT, withdrawn_reason TEXT)")
    con.execute("CREATE TABLE withdrawn_questions_hidden (briefing_id TEXT PRIMARY KEY, at TEXT NOT NULL)")
    now = datetime(2026, 12, 5, 12, tzinfo=UTC)
    # written and withdrawn long ago (no backup still kept holds it as it was before), its question hidden yesterday
    written, hidden = (now - timedelta(days=200)).isoformat(), (now - timedelta(days=1)).isoformat()
    con.execute("INSERT INTO wts_briefings (id, created_at, question, withdrawn_at) VALUES ('Private01', ?, 'q', ?)",
                (written, (now - timedelta(days=150)).isoformat()))
    con.execute("INSERT INTO withdrawn_questions_hidden VALUES ('Private01', ?)", (hidden,))
    con.commit()
    assert erased.note(db, now, ERASED_EXTRA) == 1 and erased.note(db, now, ERASED_EXTRA) == 0
    (entry,) = erased.read(db)
    assert entry == {"what": "question-hidden", "id": "Private01", "at": written, "hidden_at": hidden,
                     "noted": now.isoformat()}
    nothing = {"report-contact": 0, "statement": 0, "briefing": 0, "question-hidden": 0}
    assert erased.reapply(db, now, ERASED_EXTRA) == nothing             # the flag is there: nothing to do

    # the flag gone, as after a restore: put back, with the time it had
    con.execute("DELETE FROM withdrawn_questions_hidden")
    con.commit()
    assert erased.reapply(db, now, ERASED_EXTRA) == {**nothing, "question-hidden": 1}
    assert con.execute("SELECT * FROM withdrawn_questions_hidden").fetchall() == [("Private01", hidden)]
    assert erased.said({**nothing, "question-hidden": 1}) == "Erased again after a restore: 1 question-hidden."
    # another briefing under the same id (written at another time) is not the one whose question was hidden
    con.execute("DELETE FROM withdrawn_questions_hidden")
    con.execute("UPDATE wts_briefings SET created_at = ?", ((now - timedelta(days=199)).isoformat(),))
    con.commit()
    assert erased.reapply(db, now, ERASED_EXTRA) == nothing
    assert con.execute("SELECT count(*) FROM withdrawn_questions_hidden").fetchone() == (0,)
    # a database from before a question could be hidden, not yet opened by the site: nothing is done, and no error
    con.execute("DROP TABLE withdrawn_questions_hidden")
    con.commit()
    assert erased.reapply(db, now, ERASED_EXTRA) == nothing and erased.note(db, now, ERASED_EXTRA) == 0
    con.close()
    # remembered for as long as any backup could have been made before the question was hidden, and no longer
    erased.note(db, now + timedelta(days=erased.KEEP_DAYS - 1), ERASED_EXTRA)
    assert len(erased.read(db)) == 1
    erased.note(db, now + timedelta(days=erased.KEEP_DAYS + 1), ERASED_EXTRA)
    assert erased.read(db) == []
