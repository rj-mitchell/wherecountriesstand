"""What was written in a closed report is deleted six years after it is closed (src/wcs/old_reports.py; the
charity's retention schedule; docs/DECISIONS.md, 47)."""

from __future__ import annotations

import sqlite3
from datetime import UTC, datetime

from test_observe import ask, run, site  # noqa: F401  (``site`` is the fixture)

from wcs import old_reports
from wcs.api.app import PARTIALS_DIR, SITE_DIR

GONE = "Reports: {n} closed more than 6 years ago had what was written in them deleted."


def rows(api, sql, *args):
    con = sqlite3.connect(api.db.path)
    con.row_factory = sqlite3.Row
    try:
        return [dict(r) for r in con.execute(sql, args)]
    finally:
        con.close()


def test_a_closed_reports_words_go_after_six_years_and_what_the_corrections_log_shows_stays(site):  # noqa: F811
    replies = site.app.state.replies
    bid = ask(site)[-1]["briefing_id"]
    page = f"https://wherecountriesstand.com/b/{bid}"
    for message, contact in (("The date in the second point is wrong.", "reader@example.org"),
                             ("This one is closed without a public note.", ""),
                             ("This one stays open however long it waits.", "open@example.org")):
        assert site.post("/api/report", json={"kind": "error", "message": message, "contact": contact,
                                              "page": page}).status_code == 200
    listed, quiet, still_open = (r["id"] for r in reversed(replies.reports()))
    replies.close(listed, outcome="resolved", note="Checked against S/PV.9000 and put right.",
                  public_note="A date in one briefing was wrong; it was written again.")
    replies.close(quiet, outcome="dismissed", note="The briefing was right.")
    before = {r["id"]: r for r in rows(site, "SELECT * FROM wts_reports")}
    assert all(before[rid]["briefing_id"] == bid and before[rid]["page"] for rid in (listed, quiet, still_open))

    def log():  # the corrections log as readers are given it, worked out afresh (the site remembers it a minute)
        site.clock.advance(61)
        return site.get("/api/corrections").json()

    log_before = log()
    assert [entry["note"] for entry in log_before] == ["A date in one briefing was wrong; it was written again."]

    site.clock.advance(days=6 * 365)                 # a day or two short of six years: nothing goes
    assert GONE.format(n=0) in run("tidy").splitlines()
    assert rows(site, "SELECT message, resolution FROM wts_reports WHERE id = ?", listed) == [
        {"message": "The date in the second point is wrong.", "resolution": "Checked against S/PV.9000 and put right."}]
    site.clock.advance(days=3)                       # six years and a day
    said = run("tidy").splitlines()
    assert GONE.format(n=2) in said
    # the step comes after the right of reply's and before the record of erasures'
    here = said.index(GONE.format(n=2))
    assert said[here - 1].startswith("right of reply: ") and said[here + 1].startswith("Nothing erased had come back")
    kept = {r["id"]: r for r in rows(site, "SELECT * FROM wts_reports")}
    for rid in (listed, quiet):
        assert (kept[rid]["message"], kept[rid]["resolution"], kept[rid]["page"], kept[rid]["briefing_id"],
                kept[rid]["contact"]) == ("", None, None, None, None)
        # its day, its kind and how it ended stay
        assert {k: kept[rid][k] for k in ("at", "kind", "status", "closed_at", "public_note")} \
            == {k: before[rid][k] for k in ("at", "kind", "status", "closed_at", "public_note")}
        assert kept[rid]["kind"] == "error" and kept[rid]["closed_at"] and kept[rid]["at"]
    assert kept[listed]["public_note"] == "A date in one briefing was wrong; it was written again."
    assert kept[quiet]["public_note"] is None
    # the open report is as it was, apart from the contact a report nobody decided loses after three months
    assert kept[still_open] == {**before[still_open], "contact": None}
    assert kept[still_open]["message"] == "This one stays open however long it waits."
    assert log() == log_before                        # the public log is made of what stays
    assert GONE.format(n=0) in run("tidy").splitlines()   # and it is done once
    assert {r["id"]: r for r in rows(site, "SELECT * FROM wts_reports")} == kept


def test_the_notices_say_six_years_and_a_database_with_no_reports_is_left_alone(tmp_path):
    for notice in (SITE_DIR / "privacy.html", PARTIALS_DIR / "privacy-measurement.html"):
        words = " ".join(notice.read_text(encoding="utf-8").split())
        assert "What you wrote is deleted six years after the report is closed." in words, notice.name
        assert ("Report contact details are deleted when the report is closed, and what was written in a report six "
                "years after that.") in words, notice.name
        assert "Last updated 6 December 2026" in words, notice.name
    assert old_reports.REPORT_YEARS == 6
    leap = datetime(2032, 2, 29, 12, tzinfo=UTC)
    assert old_reports._years_before(leap, 6) == "2026-02-28"
    assert old_reports.forget_old_reports(tmp_path / "nothing.db", leap) == 0
    sqlite3.connect(tmp_path / "empty.db").close()
    assert old_reports.forget_old_reports(tmp_path / "empty.db", leap) == 0
