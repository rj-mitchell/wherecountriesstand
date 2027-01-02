"""Command line: fetch and load the data, build the index, search and ask.

    wcs fetch-sc && wcs ingest-sc          # Security Council debates, 1992-2023
    wcs fetch-gd && wcs ingest-gd          # General Debate corpus (needs a guestbook entry: docs/DATA.md)
    wcs fetch-votes && wcs ingest-votes    # General Assembly votes
    wcs index && wcs embed                 # keyword index, then meaning search (slow; resumable)
    wcs update                             # new votes, Security Council and General Debate records (scheduled)
    wcs backup --to /backups               # copy the state database (scheduled)
    wcs restore /backups/wcs-state-<day>.sqlite.gz   # put a backup back (with the site stopped)
    wcs reapply-erased                     # after a restore: erase again what was erased since the backup was made
    wcs reports && wcs statements          # problem reports, and statements under the right of reply
    wcs waiting                            # what is waiting for a decision, and for how long
    wcs would-lapse                        # what has waited three months and would lapse, read and not done
    wcs briefing-stats --since 7d          # how briefings went: speed, cost, what the checks found (weekly: scheduled)
    wcs tidy                               # the nightly housekeeping (scheduled)
    wcs evaluate && wcs eval run           # the test questions: how each is read (free); each briefing written (paid)
    wcs topics list && wcs topics refresh  # the topic briefings: their state; each written afresh (weekly: scheduled)
    wcs profiles list && wcs profiles write --max-cost 5  # the countries' summaries: those kept; those missing, by hand
    wcs search "climate finance" --group sids
    wcs ask "How have small island States spoken about climate change since 2015?"
"""

from __future__ import annotations

import json
import logging
from collections.abc import Mapping
from datetime import date
from typing import Any

import typer
from wts_core.cli import (
    BackupWords,
    Change,
    OpsWording,
    RepliesCommands,
    RepliesWording,
    RestoreWords,
    StatsNames,
    eval_commands,
    ops_commands,
    replies_commands,
    replies_tidy,
    stats_commands,
)
from wts_core.observe import config_id
from wts_core.ports import SYSTEM_CLOCK, Clock, Embedder
from wts_core.replies import Item, Replies, word_count
from wts_core.state import StateDB
from wts_core.usage import BriefingArchive, PriceTable, SqliteAnswerCache, token_id

from wcs.config import SITE, Settings, load_settings
from wcs.replies import COMPLAINT, COMPLAINT_LABEL
from wcs.state import BACKUPS

app = typer.Typer(add_completion=False, no_args_is_help=True)
# the clock the owner's commands read: a test stands its own in here
CLOCK: Clock = SYSTEM_CLOCK


def _years(spec: str | None) -> set[int] | None:
    """"2015" or "2010-2015" or "2001,2005"."""
    if not spec:
        return None
    out: set[int] = set()
    for part in spec.split(","):
        a, _, b = part.partition("-")
        out.update(range(int(a), int(b or a) + 1))
    return out


@app.callback()
def main(verbose: bool = typer.Option(False, "--verbose", "-v")) -> None:
    logging.basicConfig(level=logging.INFO if verbose else logging.WARNING, format="%(levelname)s %(message)s")


@app.command()
def serve(host: str = "127.0.0.1", port: int = 8000,
          behind_proxy: bool = typer.Option(False, help="trust X-Forwarded-For (behind Caddy or another proxy)")) -> None:
    """Run the site and its API."""
    import uvicorn

    from wcs.api.app import create_app, start_logging

    settings = load_settings()
    # Requests are not logged: the privacy notice (web/site/privacy.html) says so. What is logged is the site's own
    # work on each briefing (the stages it reached and how it ended), with nothing of the reader's in it.
    start_logging(settings)
    uvicorn.run(create_app(settings, behind_proxy=behind_proxy), host=host, port=port, access_log=False,
                proxy_headers=behind_proxy, forwarded_allow_ips="*" if behind_proxy else None)


@app.command()
def bootstrap(embed_hours: float = typer.Option(0, help="embed for up to this long at the end (0: leave it to the "
                                                         "scheduled updates)"),
              replies_since: int = typer.Option(48, help="first General Debate session for rights of reply")) -> None:
    """First load on a new server, in order, skipping whatever is already there (so it can be run again): the
    voting data, the Security Council corpus, the General Debate corpus (when it can be downloaded), the UN's records
    since the corpora, rights of reply, the keyword index, and meaning search."""
    from wcs.index.build import SOURCES, Indexer
    from wcs.reference.countries import countries
    from wcs.sources import undocs, ungd, unsc, votes
    from wcs.store.parquet import votes_path, write_by_year, years
    from wcs.update import Report, gd_from_session, live_from, run, update_general_debate

    s = load_settings()
    ref = countries()
    if not votes_path(s.parquet_dir).exists():
        typer.echo("General Assembly votes: downloading and converting")
        votes.ingest(s, votes.fetch(s))
    from wcs.sources import council, outcomes
    from wcs.store.parquet import outcomes_path

    if not outcomes_path(s.parquet_dir).exists():
        typer.echo("General Assembly resolutions adopted without a vote: downloading and converting")
        outcomes.ingest(s, outcomes.fetch(s))

    if council.latest_csv(s) is None:
        typer.echo("Security Council votes: downloading the voting data and the list of vetoes")
        council.fetch(s)
        council.fetch_veto_list(s)
    start = live_from(s)
    if not [y for y in years(s.parquet_dir, "sc") if y < start.year]:
        typer.echo("Security Council corpus: downloading (about 510 MB) and loading")
        unsc.fetch(s)
        write_by_year(s.parquet_dir, "sc", (r for r in unsc.iter_records(s, ref) if r["date"] < start))
    if not ungd.archive_path(s):
        try:
            typer.echo("General Debate corpus: downloading (about 71 MB)")
            ungd.fetch(s)
        except Exception as exc:
            typer.echo(f"  could not download it: {exc}")
    if ungd.archive_path(s) and not [y for y in years(s.parquet_dir, "gd") if y < 1945 + gd_from_session(s)
                                     and y < 1993]:
        typer.echo("General Debate corpus: loading")
        from wcs.sources.unga import is_reply

        first = gd_from_session(s)
        write_by_year(s.parquet_dir, "gd", (r for r in ungd.iter_records(s, ref) if r["session"] < first),
                      keep=is_reply)
    elif not ungd.archive_path(s):
        typer.echo(f"General Debate corpus: not there (put it in {ungd.raw_dir(s)}: see docs/DATA.md); "
                   "carrying on without it")
    typer.echo("The UN's records since the corpora (first time: several hours, resumable)")
    report = run(s, do_votes=False, do_index=False, reference=ref)
    typer.echo(f"  {len(report.fetched)} records fetched; latest meeting {report.latest_meeting}")
    typer.echo("Rights of reply in past General Debates")
    update_general_debate(s, ref, undocs.UNDocs(s), Report(started="bootstrap"),
                          sessions=range(replies_since, gd_from_session(s)))
    typer.echo(f"  languages of {ungd.add_languages(s, gd_from_session(s))} corpus statements, from the UN's records")
    typer.echo("Security Council votes: the drafts not adopted, from the records")
    built = council.build(s, ref, undocs.UNDocs(s))
    council.mark_built(s)
    typer.echo(f"  {built.resolutions} resolutions and {built.drafts} drafts not adopted; {len(built.problems)} problems")
    typer.echo("Keyword index")
    n = Indexer(s, ref).index_all(SOURCES)
    typer.echo(f"  {n} passages")
    if embed_hours:
        run(s, do_votes=False, do_sc=False, do_gd=False, embed_seconds=embed_hours * 3600, reference=ref)
    typer.echo("Done. Meaning search fills in over the next scheduled updates (`wcs update --embed-seconds`).")


@app.command()
def evaluate(with_model: bool = typer.Option(False, help="have the model read each question (needs an API key)"),
             only: list[str] = typer.Option(None, help="question ids"),
             save: bool = typer.Option(True, help="save the results in the data folder, under eval/runs/")) -> None:
    """Score the site against the test set (eval/questions.toml): how each question is read, and the evidence."""
    from wcs import evaluate as ev

    settings = load_settings()
    results = ev.run(settings, with_model, set(only) if only else None)
    for r in results:
        mark = "ok " if r.plan_ok and r.evidence_ok is not False else "-- "
        typer.echo(f"{mark}{r.id:28} {r.records:3} sources {r.votes} votes  " + "; ".join(r.problems))
    s = ev.summary(results)
    typer.echo(f"\nquestions read right: {s['plans_right']}/{s['questions']} (filters {s['fields_right']}/"
               f"{s['fields']}); evidence right: {s['evidence_right']}/{s['evidence_checked']}")
    for cat, c in s["by_category"].items():
        typer.echo(f"  {cat:10} {c['plans_right']}/{c['questions']}")
    if save:
        typer.echo(f"saved {ev.save(results, with_model, settings.eval_runs_dir)}")


@app.command("fetch-sc")
def fetch_sc(force: bool = False) -> None:
    """Download the Security Council debates corpus (about 510 MB)."""
    from wcs.sources import unsc

    for p in unsc.fetch(load_settings(), force=force):
        typer.echo(p)


@app.command("ingest-sc")
def ingest_sc(years: str = typer.Option(None, help="e.g. 2015 or 2010-2015")) -> None:
    """Load Security Council speeches from the corpus into the Parquet store (the years before [live] sc_from;
    later years come from `wcs update`)."""
    from wcs.reference.countries import countries
    from wcs.sources import unsc
    from wcs.store.parquet import write_by_year
    from wcs.update import live_from

    s = load_settings()
    start = live_from(s)
    counts = write_by_year(s.parquet_dir, "sc", (r for r in unsc.iter_records(s, countries(), _years(years))
                                                 if r["date"] < start))
    typer.echo(f"{sum(counts.values())} speeches in {len(counts)} years")


@app.command()
def update(votes: bool = typer.Option(True, help="check the voting data"),
           sc: bool = typer.Option(True, help="check for new Security Council records"),
           gd: bool = typer.Option(True, help="check for new General Debate records"),
           plenary: bool = typer.Option(True, help="check for new General Assembly plenary records (the current and "
                                                   "last sessions)"),
           index: bool = typer.Option(True, help="re-index the years that changed"),
           embed_seconds: float = typer.Option(600, help="embed new passages for up to this long (0: none)"),
           max_new: int = typer.Option(None, help="process at most this many records (for a first, partial run)"),
           as_json: bool = typer.Option(False, "--json")) -> None:
    """Bring the data up to date: new votes, new and corrected Security Council and General Debate records, the
    index. For a
    scheduled job: exits 1 when something needs attention (see the report in data/logs/)."""
    from wcs.update import run

    report = run(load_settings(), do_votes=votes, do_sc=sc, do_gd=gd, do_index=index, embed_seconds=embed_seconds or None,
                 max_new=max_new, do_plenary=plenary)
    if as_json:
        typer.echo(json.dumps(report.to_dict(), default=str, indent=1))
    else:
        typer.echo(f"new records: {len(report.fetched)}; corrected: {len(report.refetched)}; reparsed: "
                   f"{report.reparsed}; communiqués: {len(report.communiques)}; not yet available: "
                   f"{len(report.missing)}; failed: {len(report.failed)}")
        typer.echo(f"latest meeting: {report.latest_meeting}; years written: {report.years_written}; "
                   f"passages indexed: {report.indexed}; embedded: {report.embedded}")
        if report.votes:
            typer.echo(f"votes: {report.votes}")
        if report.outcomes:
            typer.echo(f"resolutions file: {report.outcomes}")
        if report.council_votes:
            typer.echo(f"Security Council votes: {report.council_votes}")
        for key, info in report.plenary.get("sessions", {}).items():
            typer.echo(f"General Assembly plenary, {key}: {info['parsed']} meetings, {info['statements']} statements")
        for session, info in report.gd.items():
            if "statements" not in info:
                # an older session whose records were only stored again (a new parser version): no count, as in
                # wcs.update.health
                typer.echo(f"General Debate, session {session}: records stored again")
                continue
            typer.echo(f"General Debate, session {session}: {info['statements']} statements and {info['replies']} "
                       f"rights of reply from {info['meetings']} meetings{' (complete)' if info['concluded'] else ''}; "
                       f"{info['awaiting']} meetings not yet published")
        for w in report.warnings:
            typer.echo(f"warning: {w}")
        for e in report.errors:
            typer.echo(f"error: {e}")
        for b in report.backups:
            typer.echo(f"{b['level']}: backup: {b['text']}")
    if report.needs_attention:
        raise typer.Exit(1)


# Backups (wts-core, ``wts_core.cli.ops_commands``): `wcs backup`, `wcs restore`, `wcs offsite`
#
# The copy, the checks before a restore and the off-site store are the Where They Stand sites' shared ones
# (``wts_core.ops``); what the backups are called and hold is ``wcs.state.BACKUPS``, and every line printed is this
# site's, as it was.

OPS_WORDING = OpsWording(
    backup=BackupWords(
        folder=None, keep=BACKUPS.keep,
        nothing_to_back_up="nothing to back up yet (no state database)", backed_up="backup: {archive}", failed=None,
        offsite_stored="Off-site copy: stored in {bucket} ({stored} kept there)",
        offsite_not_set_up="Off-site copy: not set up", offsite_failed="The off-site copy failed: {error}",
        help="Copy the state database (spending, saved briefings, reports): the one thing that cannot be rebuilt. "
             "The copy also goes to a Backblaze B2 bucket when one is set up (WCS_B2_* in deploy/.env).",
        to_help="folder for the backups", keep_help="how many to keep"),
    restore=RestoreWords(
        archive_must_exist=False, says_aborted=False,
        confirm="Replace {state_db} with {archive}? Stop the site first.",
        restored="restored {state_db} from {archive}", replaced="; the database it replaced is {kept}",
        not_restored="Not restored: {error}",
        help="Put a backup of the state database back (spending, saved briefings, reports). Stop the site first "
             "(docs/DEPLOY.md, \"Backups\"). The backup is checked before anything is replaced, and the database it "
             "replaces is kept as data/state.db.before-restore. A kept copy from an earlier restore is never "
             "written over: move or delete it first.",
        archive_help="a backup: /backups/wcs-state-YYYY-MM-DD.sqlite.gz", yes_help="don't ask first"),
    backup_check=None,  # a stopped backup is noticed by `wcs update`, which runs every day and is emailed
    errors_to_stderr=True,
    offsite_help="Check the off-site backup bucket: whether the key works, and how many of this site's backups are "
                 "there.")


def _note_erased() -> None:
    """Before a backup or a restore: add to the record of erasures what the database has erased (``wcs.erased``),
    so a restore first records what the database it replaces had erased. Never in the way of the command itself."""
    from wcs import erased
    from wcs.state import ERASED_EXTRA

    try:
        state_db = load_settings().state_db
        if state_db.with_name(state_db.name + ".before-restore").exists():
            return  # an earlier restore's kept copy is still there: nothing is touched until the owner has dealt with it
        erased.note(state_db, CLOCK.now(), ERASED_EXTRA)
    except Exception:  # noqa: BLE001 - a database too damaged to read is the very thing being restored
        logging.getLogger(__name__).warning("the record of erasures could not be brought up to date", exc_info=True)


app.add_typer(ops_commands(SITE, load_settings, BACKUPS, OPS_WORDING, clock=lambda: CLOCK,
                           before=lambda: _note_erased()))


def _forget_cached(briefing_id: str) -> None:
    """Drop a withdrawn briefing's cached answers, as withdrawing it does (`wcs withdraw`)."""
    SqliteAnswerCache(_state(), clock=_clock()).delete_briefing(briefing_id)


def _reapply_erased() -> dict[str, int]:
    """Erase again whatever a restore from a backup brought back (``wcs.erased``). The database is opened as the
    site opens it first, so that a backup from before the shared package has its rows brought across, and one from
    before a question could be hidden has the table for it, before anything is looked for."""
    from wcs import erased
    from wcs.state import ERASED_EXTRA

    db = _state()
    return erased.reapply(db.path, CLOCK.now(), ERASED_EXTRA, forget_cached=_forget_cached)


def _tidy_old_reports() -> list[str]:
    """The nightly step: what was written in a report closed more than six years ago is deleted
    (``wcs.old_reports``; decision 52)."""
    from wcs import old_reports

    return [old_reports.said(old_reports.forget_old_reports(load_settings().state_db, CLOCK.now()))]


def _tidy_erased() -> list[str]:
    """The nightly step: erase again whatever a restore brought back, then note the day's erasures."""
    from wcs import erased
    from wcs.state import ERASED_EXTRA

    done = _reapply_erased()
    return [erased.said(done, erased.note(load_settings().state_db, CLOCK.now(), ERASED_EXTRA))]


@app.command("reapply-erased")
def reapply_erased() -> None:
    """After a restore: erase again what was erased after the backup was made (report contact addresses, ended
    statements, withdrawn briefings, questions kept off the corrections page), from the record kept beside the
    database. The site does the same when it starts and every night; this is for doing it at once, and for seeing
    what was put back."""
    from wcs import erased

    typer.echo(erased.said(_reapply_erased()))


@app.command()
def usage(days: int = typer.Option(7, help="list each day's spend for today and the days before it, this many "
                                           "days in all, and the failures of this many days back"),
          as_json: bool = typer.Option(False, "--json")) -> None:
    """Spending on briefings today and this month against the caps, and briefings that failed (from data/state.db).
    Exits 1 when spending is at 80% of a cap or more, or a briefing failed in the last day."""
    from wcs.spending import summary, warnings

    s = load_settings()
    if not s.state_db.exists():
        typer.echo(f"no spending recorded yet ({s.state_db} does not exist)")
        return
    report = summary(s, _state(s), _clock(), days=days)
    alerts = warnings(report)
    if as_json:
        typer.echo(json.dumps({**report, "warnings": alerts}, indent=1))
    else:
        for name, label in (("today", "Today (UTC)"), ("month", "This month")):
            r = report[name]
            share = f" ({r['spent_usd'] / r['cap_usd']:.0%})" if r["cap_usd"] else ""
            typer.echo(f"{label}: ${r['spent_usd']:.2f} of ${r['cap_usd']:.2f}{share}; briefings written: "
                       f"{r['briefings']}; visitors who asked: {r['visitors']}")
        typer.echo(f"\nToday and the {days - 1} days before:" if days > 1 else "\nToday:")
        for d in report["by_day"]:
            typer.echo(f"  {d['day']}  ${d['spent_usd']:.2f}  briefings: {d['briefings']}")
        typer.echo(f"\nFailures in the last {days} days: {len(report['failures'])}")
        for f in report["failures"][:20]:
            typer.echo(f"  {f['at']}  {f['kind']}: {f['error']}\n      question: {f['question']}")
        for w in alerts:
            typer.echo(f"warning: {w}")
    if alerts:
        raise typer.Exit(1)


# Reports, statements under the right of reply, and hidden items (decision 16)
#
# The commands are the Where They Stand sites' shared ones (wts-core, ``wts_core.cli.replies_commands``), in the one
# shape every site has: `wcs reports list|show|close`, `wcs statements list|show|publish|decline|update|withdraw|
# remove|log`, `wcs hide`, `wcs unhide`, `wcs hidden`, `wcs waiting`, `wcs would-lapse`. Every line they print is
# this site's, below. The names the site had before (`wcs reports`, `wcs close-report 3`, `wcs statements`,
# `wcs publish-statement 3`…) still work, for this release: the two listings as each group's own action when no
# command is given, the rest as further names for the same commands. A command run under one of those further
# names does its work and prints what it always printed, and first says on standard error what it is called now
# (wts-core 0.3.0; ``OLD_NAME`` below). Nothing of the site's own reads that: its timers run none of them.

def _vote_exists(votes: Any) -> Any:
    """Whether a vote has a page at /votes/<slug>: the General Assembly's (decision 26) or the Security
    Council's (decision 30)."""
    from wcs.api.council_votes import CouncilVotePages

    council = CouncilVotePages(votes)
    return lambda slug: votes.exists(slug) or council.exists(slug)


def _clock() -> Clock:
    return CLOCK


def _state(settings: Settings | None = None) -> StateDB:
    from wcs.state import open_state

    return open_state(settings or load_settings(), _clock())


def _briefings(db: StateDB) -> BriefingArchive:
    return BriefingArchive(db, new_id=lambda: token_id(8), clock=_clock())


def _replies() -> Replies:
    from wcs.api.votes import VotePages
    from wcs.index.lance import has_record, open_index
    from wcs.replies import open_replies

    db = _state()
    return open_replies(db, _briefings(db), _clock(),
                        record_exists=lambda record_id: has_record(open_index(load_settings().index_dir), record_id),
                        vote_exists=_vote_exists(VotePages(load_settings())))


def _report_lines(r: Mapping[str, Any]) -> list[str]:
    lines = [f"#{r['id']}  {r['at']}  {r['kind']}  {r['page'] or '-'}{'  (closed)' if r['closed_at'] else ''}",
             f"    {r['message']}"]
    if r["contact"]:
        lines.append(f"    reply to: {r['contact']}")
    if r["kind"] == COMPLAINT and not r["closed_at"]:
        # the law's timetable for it (Data Protection Act 2018, section 164A; decision 51)
        lines.append(f"    {COMPLAINT_LABEL}")
    if r["closed_at"] and (r["resolution"] or r["public_note"]):
        lines.append(f"    {r['status']}" + (f": {r['resolution']}" if r["resolution"] else "")
                     + (f" (said publicly: {r['public_note']})" if r["public_note"] else ""))
    return lines


def _statement_lines(st: Mapping[str, Any]) -> list[str]:
    shown_from = max(st["published_at"] or "", st["updated_at"] or "")[:10]  # the date of the words now shown
    lines = [f"#{st['id']}  {st['at']}  {st['status']}  {st['item']}"
             + (f"  (speaks for {st['about']})" if st["about"] else ""),
             f"    from: {st['name']}, {st['role']}"]
    if st["email"]:
        lines.append(f"    confirm with: {st['email']}")
    if st["link"]:
        lines.append(f"    record: {st['link']}")
    lines += [f"    {para}" for para in st["text"].splitlines() if para.strip()]
    # the owner's note of how the sender was confirmed, from the log's entry for the publishing
    lines += [f"    sender confirmed: {e['note']}" for e in st["log"] if e["action"] == "published" and e["note"]]
    lines.append(f"    ({st['words']} words"
                 + (f"; shown from {shown_from}" if st["status"] == "published" else "")
                 + (f"; {st['status']}: {st['reason']}" if st["reason"] else "") + ")")
    return lines


def _lapsing(would: Mapping[str, Any]) -> str:
    """`wcs would-lapse`: what has waited three months undecided, and so lapses at the next write to those tables,
    the next listing for the owner or the night's tidy, whichever comes first. Numbers, dates and ages, never who
    sent what."""
    lines = [f"sent before {would['before']} and still undecided: {would['statements']} statements, "
             f"{would['reports']} reports with a contact address"]
    for entry in would["entries"]:
        about = (f"    {entry['what']} {entry['id']}: sent {entry['at'][:10]}, {entry['days']} days ago: ")
        lines.append(about + ("it would be declined as lapsed, and its confirming address deleted"
                              if entry["what"] == "statement" else
                              "it would stay open, and its contact address would be deleted"))
    return "\n".join(lines)


# said on standard error when a command is run under the name it had before the shared package
OLD_NAME = "`wcs {old}` is the older name for this command: it is now `wcs {new}`."

REPLIES_COMMANDS = RepliesCommands(
    listed=("pending", "published"),
    about_option="--country",
    withdraw_note="Withdrawn by its author.",
    outcome="resolved",  # how `reports close` records a report when --outcome is not given
    tidy=None,  # the nightly housekeeping is a step of `wcs tidy`
    # the names these commands had before, kept out of the help
    also={"close-report": "reports_close", "list-statements": "statements_list",
          "publish-statement": "statements_publish", "decline-statement": "statements_decline",
          "update-statement": "statements_update", "withdraw-statement": "statements_withdraw"},
    help={
        "reports": "Problems and takedown requests sent through the site's form. With no command, those still open.",
        "statements": "Statements under the right of reply sent through the site. With no command, those waiting "
                      "for a decision and those shown.",
        "reports_list": "Problems and takedown requests sent through the site's form: takedown requests first, "
                        "then newest first.",
        "reports_close": "Mark a report dealt with. Its contact address is deleted (the privacy notice says so).",
        "statements_list": "Statements under the right of reply sent through the site, newest first: those waiting "
                           "for a decision and those shown. Confirm who sent one (reply to its address, ideally a "
                           "mission's or government's) before publishing.",
        "statements_publish": "Show a waiting statement beside its briefing, dated today, as written (never "
                              "edited), once you have confirmed who sent it: --checked says how.",
        "statements_publish.checked": "how you confirmed who sent it, for the log (never shown on the site), e.g. "
                                      "'Reply from the mission's published address, 14 November.' Do not put the "
                                      "sender's email address in it: the privacy notice promises that address is "
                                      "deleted",
        "statements_publish.about": "the country it speaks for (ISO alpha-3, e.g. KEN), for that country's page "
                                    "once there is one",
        "statements_decline": "Decline a waiting statement, with the reason (tell its author). Its address is "
                              "deleted three months later.",
        "statements_decline.reason": "for the author and the log, e.g. 'It is about another delegation's conduct.'",
        "statements_update": "Change a statement at its author's request (confirmed from their address). A "
                             "published one with new words is dated afresh.",
        "statements_update.text": "the author's new wording, as sent",
        "statements_update.text_file": "the new wording, from a file",
        "statements_update.link": "the link to the record ('' for none)",
        "statements_update.about": "the country it speaks for (ISO alpha-3)",
        "statements_withdraw": "Take a statement down at its author's request. Its address is deleted three months "
                               "later.",
        "statements_remove": "Take a published statement down because it breaks the rules (policy 7.2: say why). "
                             "Its address is deleted three months later.",
        "hide": "Hide an item while a concern about it is decided: a saved briefing (/b/<id>), or a record of the "
                "archive (record:<its id, from its source card>). The note is shown in its place.",
    },
)
REPLIES_WORDING = RepliesWording(
    report=_report_lines,
    statement=_statement_lines,
    log_entry=lambda e: [f"    {e['at']}  {e['action']}" + (f": {e['note']}" if e["note"] else "")],
    hidden_item=lambda h: [f"{h['item']}  hidden since {h['at'][:10]}", f"    shown in its place: {h['note']}"],
    waiting="waiting for a decision: {reports} reports, {statements} statements; hidden for now: {hidden} items; "
            "the oldest has waited {oldest_working_days} working days",
    nothing_waiting="nothing is waiting for a decision; hidden for now: {hidden} items",
    published="published", declined="declined", updated="updated", withdrawn="withdrawn", removed="removed",
    closed="closed", hid="hidden: {item}", unhid="shown again: {item}",
    lapsing=_lapsing, old_name=OLD_NAME,
    tidied="right of reply: {lapsed} statements lapsed undecided, {emails} confirming addresses deleted, "
           "{contacts} old reports' contact details deleted, {counts} old daily counts deleted",
    not_done="error: {message}", refused="error: {message}", errors_to_stderr=True,
)


def _country(code: str) -> str:
    from wcs.replies import check_country

    return check_country(code) or ""


reports_app = typer.Typer(help=REPLIES_COMMANDS.help["reports"])
statements_app = typer.Typer(help=REPLIES_COMMANDS.help["statements"])


@reports_app.callback(invoke_without_command=True)
def list_reports(ctx: typer.Context,
                 all_: bool = typer.Option(False, "--all", help="include reports already dealt with")) -> None:
    if ctx.invoked_subcommand is not None:
        return  # one of the commands was asked for: nothing to do here
    for r in _replies().reports(open_only=not all_):  # `wcs reports`, as it always was
        typer.echo("\n".join(_report_lines(r)))


@statements_app.callback(invoke_without_command=True)
def list_statements(ctx: typer.Context, all_: bool = typer.Option(
        False, "--all", help="include declined, withdrawn and removed statements")) -> None:
    if ctx.invoked_subcommand is not None:
        return
    desk = _replies()  # `wcs statements`, as it always was
    for st in desk.statements():
        if all_ or st["status"] in REPLIES_COMMANDS.listed:
            typer.echo("\n".join(_statement_lines({**st, "words": word_count(st["text"]), "log": desk.log(st["id"])})))


def _after_a_change(change: Mapping[str, Any], kind: Change) -> None:
    """After a change a page may show (``wts_core.cli.replies_commands``, which says what kind of change it was):
    when a briefing has just been hidden, its copy in the answer cache goes, so that the same question asked again
    is written afresh and not answered with the sources and the note for as long as the copy would have lasted."""
    item = str(change.get("item") or "")
    if kind == "hidden" and item.startswith("/b/"):
        SqliteAnswerCache(_state(), clock=_clock()).delete_briefing(item.removeprefix("/b/"))


app.add_typer(replies_commands(_replies, REPLIES_COMMANDS, REPLIES_WORDING, about=_country, changed=_after_a_change,
                               groups={"reports": reports_app, "statements": statements_app}))


# How briefings went: statistics, the weekly report, the nightly tidy (wts-core docs/adr/0012)
#
# `wcs briefing-stats --since 7d` (and --json, --themes, --check), `wcs weekly-report`, `wcs tidy`: the Where They
# Stand sites' shared commands (``wts_core.cli.stats_commands``) over the record of each briefing. The statistics
# command is the family's `stats` under another name, because `wcs stats` already says what is loaded and indexed.
# `wcs tidy` is the one command the nightly timer runs: it deletes what the privacy notice says is deleted in time
# (a briefing's record after 13 months, the question of a failed one after 90 days, a visitor's code after its day,
# weekly reports after 13 months, the note of a failed briefing after 90 days, every visitor secret but the day's,
# a cached answer after the hours the site keeps one, the copy of the database made before the move once it is
# older than the backups), then does the right of reply's housekeeping (a statement's confirming address three
# months after it ends, what nobody decided in three months), then deletes what was written in a report closed more
# than six years ago (``wcs.old_reports``; decision 52), then erases again whatever a restore from a backup brought
# back and notes the day's erasures (``wcs.erased``; decision 51), then keeps the old tables within the same
# promises, and last writes the file out afresh, so that nothing deleted is left in it. The order and all but the
# lines of the site's three steps are the package's (wts-core 0.3.0). `wcs propose-questions` writes readers' questions that found no
# records, or whose briefings the checks or a reader marked down, to a file for the owner to read: never one whose
# briefing is hidden, withdrawn or reported (``_never_proposed``), and nothing is added to the test set.

def _prices() -> PriceTable:
    s = load_settings()
    return PriceTable.from_settings(s.usage, file=s.config_path)


def _embedder() -> Embedder:
    from wcs.adapters import get_embedder

    return get_embedder(load_settings())


def _never_proposed(briefing: str) -> bool:
    """Whether a saved briefing's question is never to be proposed as a test question (`wcs propose-questions`):
    the briefing is not shown at its address now. It is hidden while a concern about it is decided, by its own
    address (the package's to know) or with a record among its sources, or it has been withdrawn or is not there
    (``SiteItems.shown``): what its page asks. A briefing a reader has reported, and one withdrawn with
    `wcs withdraw`, are left out by the record's own marks as well."""
    desk = _replies()
    address = f"/b/{briefing}"
    return desk.hidden(address) is not None or not desk.items.shown(Item(address=address))


app.add_typer(stats_commands(
    SITE, _state,
    thresholds=lambda: load_settings().section("alerts"),
    folder=lambda: load_settings().reports_dir,
    # readers' questions are grouped into themes by meaning with the site's own embedding model, on the server
    embedder=lambda: _embedder(), similarity=lambda: float(load_settings().embedding["theme_similarity"]),
    pricing=_prices,
    names=StatsNames(stats="briefing-stats", weekly_report="weekly-report", tidy="tidy"),
    backup_days=BACKUPS.keep_offsite,  # nothing that holds old rows outlives the backups
    # the site's three steps of its own: the right of reply's deletions; then the words of reports closed more than
    # six years ago (``wcs.old_reports``; decision 52); then the record of erasures (``wcs.erased``; decision 51),
    # where what a restore brought back is erased again and the day's erasures are noted. The command does the rest
    # itself, and after these steps goes over the old tables and writes the file out afresh
    also_tidy=[replies_tidy(_replies, REPLIES_WORDING), lambda: _tidy_old_reports(), lambda: _tidy_erased()],
    # a cached answer older than the site would serve is deleted each night, whether or not a new one is stored
    cache_hours=lambda: float(load_settings().usage["answer_cache_hours"]),
    proposals_leave_out=lambda briefing: _never_proposed(briefing),
    clock=lambda: CLOCK))


# The test questions with each briefing written (wts-core, ``wts_core.cli.eval_commands``)
#
# `wcs eval run` asks every question in eval/questions.toml of the real pipeline, each briefing written (it spends
# money: no more than [eval] max_cost_usd unless --max-cost says otherwise), saves the run in the data folder
# (<data>/eval/runs/: on the server /data/eval/runs/, the one place a command there can write and have kept) and
# holds it to [eval.thresholds]; `wcs eval compare` sets two saved runs side by side; `wcs eval replay` runs the
# checks again over briefings a run kept (--record-fixtures), free and with no model. `wcs evaluate`, above, stays:
# it scores how questions are read and what evidence is found, with no briefing.
#
# What a run spends is its own: the questions go to the pipeline directly, not through the flow readers' questions
# take, so nothing is written to the spending record. It is not in `wcs usage` and counts towards neither cap; the
# run has its own limit, says so as it starts, and reports what it spent.

NOT_IN_USAGE = ("What this run spends is not in `wcs usage` and counts towards neither the daily nor the monthly "
                "cap: it stops at its own limit ([eval] max_cost_usd, or --max-cost), and says below what it spent.")


def _eval_site() -> Any:
    from wcs.evaluate import CountriesEval

    typer.echo(NOT_IN_USAGE, err=True)
    return CountriesEval(load_settings())


def _configuration() -> Mapping[str, Any]:
    """What an evaluation run is a run of: the configuration the settings give as they stand, with the same id the
    record of briefings gives it. Nothing is kept by asking (a run is not a reader's briefing)."""
    from wcs.api.app import configuration

    return configuration(load_settings(), None).settings


def _checks(name: str) -> Any:
    from wcs.rag import checks

    return getattr(checks, name)


def _runs() -> Any:
    return load_settings().eval_runs_dir


app.add_typer(eval_commands(
    lambda: _eval_site(),  # looked up when a command runs, so a test can stand another in its place
    config=_configuration, config_id=config_id,  # the id the record of briefings gives the same parts
    pricing=_prices,
    thresholds=lambda: load_settings().section("eval")["thresholds"],
    runs=lambda: _runs(),
    max_cost_usd=lambda: float(load_settings().section("eval")["max_cost_usd"]),  # no run starts without a limit
    verifier=lambda: _checks("VERIFIER"), loaded_words=lambda: _checks("LOADED_WORDS"), curled=True,
    clock=lambda: CLOCK))


@app.command()
def withdraw(briefing_id: str, reason: str = typer.Option(..., help="shown at its address and on the corrections "
                                                                   "page, e.g. 'It misattributed a statement.'"),
             hide_question: bool = typer.Option(False, "--hide-question",
                                                help="list it on the corrections page without its question, which "
                                                     "holds someone's personal details")) -> None:
    """Withdraw a saved briefing (/b/<id>): its address then says why, and the corrections page lists it, with its
    question unless --hide-question is given (the privacy notice says so)."""
    from wts_core.observe import SqliteBriefingLog
    from wts_core.state import iso

    from wcs.state import hide_withdrawn_question

    db = _state()
    if hide_question and _briefings(db).get(briefing_id) is not None:
        # first, so that the question is never listed, not even for a moment
        hide_withdrawn_question(db, briefing_id, iso(_clock()))
    ok = _briefings(db).withdraw(briefing_id, reason)
    if ok:
        SqliteBriefingLog(db, clock=_clock()).mark(briefing_id, corrected=True)  # on that briefing's record
        # and its copy in the answer cache goes, or the same question would be answered with it for up to a week
        SqliteAnswerCache(db, clock=_clock()).delete_briefing(briefing_id)
    typer.echo("withdrawn" if ok else "no briefing with that id")
    if not ok:
        raise typer.Exit(1)


@app.command("hide-question")
def hide_question_of(briefing_id: str) -> None:
    """Keep the question of a briefing that is already withdrawn off the corrections page, because it holds
    someone's personal details. The reason and the date of withdrawal stay as they are (`wcs withdraw
    --hide-question` on such a briefing would replace both)."""
    from wts_core.state import iso

    from wcs.state import hide_withdrawn_question

    db = _state()
    briefing = _briefings(db).get(briefing_id)
    if briefing is None:
        typer.echo("no briefing with that id")
        raise typer.Exit(1)
    if briefing.withdrawn_at is None:
        typer.echo("that briefing has not been withdrawn: use `wcs withdraw --hide-question`")
        raise typer.Exit(1)
    hide_withdrawn_question(db, briefing_id, iso(_clock()))
    typer.echo("question hidden")


@app.command("gd-website")
def gd_website(now: bool = typer.Option(False, "--now", help="also let the next `wcs update` read the website "
                                                            "straight away, rather than after 20 hours")) -> None:
    """Check the UN's General Debate website from here: whether it answers, and how many statements its sitemap
    lists for the sessions whose official records aren't complete. Prints what came back if it refuses."""
    from datetime import date

    from wcs.sources import gadebate, unga
    from wcs.update import gd_from_session

    s = load_settings()
    sessions = set(range(gd_from_session(s), unga.current_session(date.today()) + 1))
    site = gadebate.Website(pause=1)
    try:
        r = site.get(f"{gadebate.SITE}/sitemap.xml")
        typer.echo(f"sitemap: {r.status_code} {r.headers.get('content-type')}, {len(r.text)} bytes")
        index = gadebate._sitemap(site, f"{gadebate.SITE}/sitemap.xml")
        pages: dict[str, str] = {}
        for sub in gadebate.sitemap_pages(index) or [f"{gadebate.SITE}/sitemap.xml"]:
            text = gadebate._sitemap(site, sub) if sub != f"{gadebate.SITE}/sitemap.xml" else index
            pages.update(gadebate.sitemap_statements(text, sessions))
        for session in sorted(sessions):
            listed = [u for u in pages if u.split("/")[4] == str(session)]
            typer.echo(f"session {session}: {len(listed)} statements listed")
        if pages:
            url = sorted(pages)[-1]
            info = gadebate.parse_page(site.get(url).text, url)
            typer.echo(f"one page ({url}): speaker {info.get('label')!r}, English text: "
                       f"{'yes' if 'english' in info['files'] else 'no'}, transcript: "
                       f"{'yes' if info.get('transcript') else 'no'}")
    except gadebate.Blocked as exc:
        typer.echo(f"REFUSED: {exc}")
    except Exception as exc:
        typer.echo(f"FAILED: {type(exc).__name__}: {exc}")
    typer.echo(f"last reading by the update: {json.dumps(gadebate.last_check(s, sessions), default=str)}")
    if now:
        state = gadebate.load_state(s)
        state.pop("sitemap_checked", None)
        gadebate.save_state(s, state)
        typer.echo("the next `wcs update` will read the website")


@app.command("import-gd-website")
def import_gd_website(sources: list[str] = typer.Argument(..., help="records-<session>.json files: paths or web "
                                                                    "addresses")) -> None:
    """Load General Debate website statements read elsewhere, for a server the website refuses (docs/OPERATIONS.md).
    Then run `wcs update --no-votes --no-sc` to store and index them."""
    from wcs.sources import gadebate

    for session, n in sorted(gadebate.import_records(load_settings(), sources).items()):
        typer.echo(f"session {session}: {n} statements imported")
    typer.echo("now run: wcs update --no-votes --no-sc")


@app.command("backfill-replies")
def backfill_replies(since: int = typer.Option(..., help="first session, e.g. 48 (1993)"),
                     until: int = typer.Option(None, help="last session (default: the one before [live] "
                                                          "gd_from_session)")) -> None:
    """Add the General Debate's rights of reply for past sessions, from the UN's records (the corpus has only the
    statements), and the languages of the corpus's statements. Resumable; records without a text layer (scanned,
    before the late 1990s) are skipped."""
    from wcs.reference.countries import countries
    from wcs.sources import undocs
    from wcs.update import Report, gd_from_session, update_general_debate

    s = load_settings()
    last = until or gd_from_session(s) - 1
    report = Report(started="backfill")
    changed = update_general_debate(s, countries(), undocs.UNDocs(s), report, sessions=range(since, last + 1))
    for session, info in report.gd.items():
        typer.echo(f"session {session}: {info['replies']} rights of reply from {info['meetings']} meetings")
    from wcs.sources import ungd

    typer.echo(f"languages of {ungd.add_languages(s, gd_from_session(s))} corpus statements, from the UN's records")
    typer.echo(f"years written: {sorted(changed)}; run `wcs index --source gd` to index them")
    if report.failed:
        typer.echo(f"could not parse: {', '.join(report.failed)}")


@app.command("backfill-plenary")
def backfill_plenary(since: int = typer.Option(None, help="first regular session (default: [live] "
                                                          "plenary_from_session, 49: 1994)"),
                     until: int = typer.Option(None, help="last regular session (default: three before the one "
                                                          "open now; the update keeps the two before it)"),
                     hours: float = typer.Option(None, help="stop starting new records after this long "
                                                            "(resumable)"),
                     max_new: int = typer.Option(None, help="download at most this many records"),
                     gaps: int = typer.Option(400, help="numbers the catalogue skipped, tried on ODS, per session"),
                     sessions: list[str] = typer.Option(None, help="only these sessions: 80, es-11, s-27")) -> None:
    """The rest of the General Assembly's plenary record (decision 31): every plenary meeting of past sessions, the
    emergency special sessions and the special sessions, newest first, through the same client, cache and manifest
    as the update. Resumable: stop it at any time and run it again. It takes no update lock and leaves the index to
    the update, which indexes and embeds the years it writes on its next runs; it shares one manifest with the update
    safely. Run it beside the live site, at low priority (docs/OPERATIONS.md)."""
    import time

    from wcs.reference.countries import countries
    from wcs.sources import undocs, unga
    from wcs.update import Report, backfill_plenary_sessions, plenary_from_session, update_plenary

    s = load_settings()
    first = since or plenary_from_session(s)
    last = until or unga.current_session() - 3
    keys = list(sessions) if sessions else backfill_plenary_sessions(first, last)
    report = Report(started="backfill-plenary")
    deadline = time.monotonic() + hours * 3600 if hours else None
    written = update_plenary(s, countries(), undocs.UNDocs(s), report, keys, max_new=max_new, probe_misses=12,
                             gaps=gaps, deadline=deadline)
    for key, info in report.plenary.get("sessions", {}).items():
        typer.echo(f"{key}: {info['parsed']} meetings ({info['fetched']} fetched now, {info['reparsed']} read again "
                   f"from the cache, {info['missing']} not published), {info['statements']} statements; "
                   f"explanations of vote: {info['explanations']}")
    typer.echo(f"years written: {sorted(written)}; the next `wcs update` indexes them")
    if report.failed:
        typer.echo(f"could not parse: {', '.join(report.failed[:20])}")


@app.command("ingest-gd")
def ingest_gd(years: str = typer.Option(None)) -> None:
    """Load General Debate statements (from data/raw/ungd/) into the Parquet store (the sessions before [live]
    gd_from_session; later sessions come from `wcs update`)."""
    from wcs.reference.countries import countries
    from wcs.sources import ungd
    from wcs.sources.unga import is_reply
    from wcs.store.parquet import write_by_year
    from wcs.update import gd_from_session

    s = load_settings()
    first = gd_from_session(s)
    # rights of reply, added from the UN's records (`wcs backfill-replies`), are kept
    counts = write_by_year(s.parquet_dir, "gd", (r for r in ungd.iter_records(s, countries(), _years(years))
                                                 if r["session"] < first), keep=is_reply)
    typer.echo(f"{sum(counts.values())} statements in {len(counts)} years; languages from the UN's records: "
               f"{ungd.add_languages(s, first)}")


@app.command("fetch-gd")
def fetch_gd(force: bool = False) -> None:
    """Download the General Debate corpus (latest version) from Harvard Dataverse, making the guestbook entry it asks
    for (WCS_GUESTBOOK_NAME and WCS_GUESTBOOK_EMAIL)."""
    from wcs.sources import ungd

    for path in ungd.fetch(load_settings(), force=force):
        typer.echo(f"{path} ({path.stat().st_size // 1_000_000} MB)")


@app.command("fetch-votes")
def fetch_votes(force: bool = False) -> None:
    """Download the General Assembly voting data."""
    from wcs.sources import votes

    typer.echo(votes.fetch(load_settings(), force=force))


@app.command("fetch-outcomes")
def fetch_outcomes(force: bool = False) -> None:
    """Download the UN Library's file of the General Assembly's resolutions, with how each was adopted, and convert it
    (decision 57, N4). The update does this itself whenever a new version is published."""
    from wcs.sources import outcomes

    s = load_settings()
    typer.echo(f"{outcomes.ingest(s, outcomes.fetch(s, force=force))} resolutions adopted without a vote")


@app.command("council-votes")
def council_votes(fetch: bool = typer.Option(True, help="download a new voting data file and the list of vetoes "
                                                       "first"),
                  max_fetch: int = typer.Option(40, help="records of listed vetoes read again from the UN's PDFs, "
                                                          "at most")) -> None:
    """The Security Council's votes (decision 30): its voting data, the UN Library's list of vetoes, and the drafts
    not adopted read from the stored Council records, checked against the list. The update does this itself; this
    is for a first load or after changing how the drafts are read."""
    from wcs.reference.countries import countries
    from wcs.sources import council, undocs

    s = load_settings()
    if fetch:
        typer.echo(f"voting data: {council.fetch(s)}")
        typer.echo(f"list of vetoes: {council.fetch_veto_list(s)}")
    built = council.build(s, countries(), undocs.UNDocs(s), max_fetch=max_fetch)
    council.mark_built(s)
    typer.echo(f"{built.resolutions} resolutions; {built.drafts} drafts not adopted ({built.vetoes_found} vetoes and "
               f"{built.failed_for_votes} without the votes needed, read from the records since "
               f"{built.first_record}; {built.vetoes_from_list} vetoes from the list alone); {built.vetoes_listed} "
               f"vetoes listed since the records begin; {len(built.from_pdfs)} records read from the UN's PDFs")
    for p in built.problems:
        typer.echo(f"problem: {p}")


@app.command("ingest-votes")
def ingest_votes() -> None:
    """Convert the voting data to Parquet."""
    from wcs.sources import votes

    typer.echo(f"{votes.ingest(load_settings())} votes")


@app.command()
def index(years: str = typer.Option(None), source: list[str] = typer.Option(None),
          re_embed: bool = typer.Option(False, help="drop the vectors too, so every passage is embedded again (after "
                                                    "changing the embedding model)")) -> None:
    """Build the keyword index from the Parquet store, and the search indices afresh. Passages whose text is
    unchanged keep their vectors."""
    from wcs.index.build import SOURCES, Indexer
    from wcs.reference.countries import countries

    s = load_settings()
    index = None
    if re_embed:
        # The index records which embedding model made its vectors, and is not opened for another: the vectors are
        # thrown away and the model now in the settings recorded, before anything is written.
        from wcs.adapters import get_embedder
        from wcs.index.lance import open_index

        index = open_index(s.index_dir)
        index.start_again(get_embedder(s))
    n = Indexer(s, countries(), index, keep_vectors=not re_embed).index_all(tuple(source) if source else SOURCES,
                                                                             _years(years))
    typer.echo(f"{n} passages indexed")


@app.command()
def optimize() -> None:
    """Merge rows waiting outside the search indices, compact small files, and delete versions of the index over an
    hour old (each update does this itself; this is for a one-off clean-up)."""
    from wcs.index.lance import open_index

    idx = open_index(load_settings().index_dir)
    before = idx.versions()
    idx.tidy()
    typer.echo(f"Done: table versions {before} -> {idx.versions()}")


@app.command()
def regroup() -> None:
    """Update each passage's groups after the reference data changes (memberships.csv, groups.csv), without
    re-indexing or re-embedding."""
    from wcs.index.build import regroup as run_regroup
    from wcs.reference.countries import countries

    for table, n in run_regroup(load_settings(), countries()).items():
        typer.echo(f"{table}: {n} passages regrouped")


@app.command()
def embed(max_seconds: float = typer.Option(None, help="stop after about this long (resumable)")) -> None:
    """Embed indexed passages for meaning search, newest years first."""
    from wcs.adapters import get_embedder
    from wcs.index.build import State, embed_pending, refresh_indices
    from wcs.index.lance import open_index

    s = load_settings()
    embedder = get_embedder(s)
    idx = open_index(s.index_dir, embedder)
    state = State(s.index_dir / "state.json")
    n = embed_pending(s, idx, state, embedder, max_seconds=max_seconds)
    if n:
        refresh_indices(idx, state)
    typer.echo(f"{n} passages embedded")


@app.command()
def stats() -> None:
    """What is loaded and indexed."""
    from wcs.index.lance import open_index
    from wcs.store.parquet import votes_path, years

    s = load_settings()
    for src in ("sc", "gd", "ga"):
        ys = years(s.parquet_dir, src)
        typer.echo(f"{src}: {len(ys)} years" + (f" ({ys[0]}-{ys[-1]})" if ys else ""))
    typer.echo(f"votes: {'loaded' if votes_path(s.parquet_dir).exists() else 'not loaded'}")
    typer.echo(f"index: {open_index(s.index_dir).stats()}")


@app.command()
def search(query: str, country: list[str] = typer.Option(None), group: list[str] = typer.Option(None),
           source: list[str] = typer.Option(None), since: int = typer.Option(None), until: int = typer.Option(None),
           limit: int = 12, group_by: str = "region", as_json: bool = typer.Option(False, "--json")) -> None:
    """Search speeches (no model call): balanced evidence for a question."""
    from wcs.engine import Engine, Filters

    s = load_settings()
    eng = Engine(s)
    codes = [eng.countries.resolve(c) or c for c in country or []]
    f = Filters(date_from=date(since, 1, 1) if since else None, date_to=date(until, 12, 31) if until else None,
                sources=list(source or []), countries=codes, groups=list(group or []))
    res = eng.search(query, f, limit=limit, group_by=group_by)
    if as_json:
        typer.echo(json.dumps({"evidence": res.evidence, "records": res.records}, default=str, indent=1))
        return
    typer.echo(f"{res.candidates} candidates; meaning search {'on' if res.semantic_available else 'off'}")
    typer.echo(json.dumps(res.evidence, default=str))
    for r in res.records:
        who = r["country_name"] + (f" for the {r['on_behalf_of']}" if r.get("on_behalf_of") else "")
        typer.echo(f"\n[{r['ranking']['score']:.3f}] {r['date']} {r.get('symbol') or r['meeting']} — {who} "
                   f"({r.get('speaker_name') or 'unnamed'})")
        typer.echo("   " + " ".join(r["excerpt"].split())[:300])


@app.command()
def ask(question: str, mode: str = "summary", as_json: bool = typer.Option(False, "--json")) -> None:
    """Ask a question: plan, evidence and (with an API key) a cited briefing."""
    from wcs.rag.pipeline import AskRequest, Pipeline, answer_once

    out = answer_once(Pipeline(load_settings()), AskRequest(question, mode))
    if as_json:
        typer.echo(json.dumps(out, default=str, indent=1))
        return
    typer.echo(out["plan"]["plan"]["interpretation"])
    for src in out["sources"]["sources"]:
        typer.echo(f"[Source {src['n']}] {src['title']}")
    final = out.get("final") or {}
    if final.get("answer"):
        typer.echo("\n" + final["answer"]["markdown"])
    elif final.get("note"):
        typer.echo("\n" + final["note"])
    elif out.get("error"):
        typer.echo("\n" + out["error"]["message"])

# Topic briefings (decision 27): `wcs topics list`, `wcs topics refresh`

topics_app = typer.Typer(no_args_is_help=True, help="Topic briefings (config/topics.toml, decision 27).")
app.add_typer(topics_app, name="topics")


def _records_up_to(settings: Settings) -> Any:
    """The latest date in the record, kept with each version of a topic's briefing."""
    def latest() -> str | None:
        from wcs.api.app import coverage

        try:
            cover = coverage(settings)
        except Exception:  # noqa: BLE001 - a briefing is kept without it rather than lost
            return None
        dates = [str(x["to"])[:10] for x in cover.values() if isinstance(x, dict) and x.get("to")]
        return max(dates) if dates else None
    return latest


@topics_app.command("list")
def topics_list() -> None:
    """Each topic, the version its page shows and when it was last refreshed."""
    from wcs.topics import current, last_run, load_topics, topics_file

    s = load_settings()
    db = _state(s)
    archive = _briefings(db)
    hidden = _replies().all_hidden()
    for t in load_topics(topics_file(s)):
        cur = current(db, archive, t.slug, hidden)
        run = last_run(db, t.slug)
        shown = f"{cur.briefing.id}, prepared {cur.prepared_at[:10]}" if cur else "no briefing yet"
        typer.echo(f"{t.slug:40} {shown}")
        if run:
            typer.echo(f"{'':40} last run {run.get('at', '')[:16]}: {run.get('outcome', '')}")


@topics_app.command("refresh")
def topics_refresh(only: list[str] = typer.Option(None, "--only", help="just this topic (its slug); may be repeated"),
                   force: bool = typer.Option(False, help="write it again even if written in the last "
                                                          "[topics] min_days")) -> None:
    """Write each topic's briefing afresh, through the same pipeline and checks as a reader's question (about 17
    cents each). The previous version stands if a run fails, finds no records or is stopped at a spending cap, and
    when a passage of the new briefing with no source names a person or gives a vote tally (decision 55): that topic
    is written once more first (decision 60). Exits 1 when a topic could not be written or was held back twice, or
    the run stopped at a cap or at its own limit."""
    from wcs.api.app import site_parts
    from wcs.rag.pipeline import Pipeline
    from wcs.topics import refresh

    s = load_settings()
    db = _state(s)
    parts = site_parts(s, db, _clock())
    typer.echo("Topic briefings:")
    try:
        done = refresh(s, db, Pipeline(s), parts, only=only, force=force, records_up_to=_records_up_to(s),
                       clock=_clock(), progress=typer.echo)
    except ValueError as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(2) from None
    written = sum(1 for o in done.outcomes if o.briefing_id)
    typer.echo(f"{written} written, ${done.spent_usd:.2f} spent" + (f"; stopped: {done.stopped}" if done.stopped
                                                                      else ""))
    if not done.ok:
        raise typer.Exit(1)


# The countries' summaries (decision 64): `wcs profiles write`, `wcs profiles list`

profiles_app = typer.Typer(no_args_is_help=True, help="Each country's summary, for its page (decision 64).")
app.add_typer(profiles_app, name="profiles")


@profiles_app.command("write")
def profiles_write(max_cost: float = typer.Option(..., help="stop before the run's spending would pass this (USD)"),
                   only: list[str] = typer.Option(None, "--only", help="just this country (its code, as in its page's "
                                                                     "address: ken); may be repeated"),
                   sample: int = typer.Option(None, help="just so many, spread from those with most statements to those "
                                                         "with fewest"),
                   force: bool = typer.Option(False, help="write again the ones already written")) -> None:
    """Write a checked summary for each country that has none: what it has said at the United Nations since 2022, from
    its own statements (src/wcs/profiles.py). What a run spends counts towards neither of the site's caps: it has its
    own limit. Nothing is shown on the countries' pages until [profiles] shown is true. Stopping it (Ctrl+C) loses only
    the one being written: run it again to go on. Exits 1 when the run stopped before the end."""
    from wcs.profiles import write_profiles
    from wcs.rag.pipeline import Pipeline

    s = load_settings()
    db = _state(s)
    try:
        done = write_profiles(s, db, Pipeline(s), _briefings(db), max_cost_usd=max_cost, only=only, sample=sample,
                              force=force, hidden=_replies().all_hidden(), records_up_to=_records_up_to(s),
                              clock=_clock(), progress=typer.echo)
    except ValueError as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(2) from None
    held = sum(1 for o in done.outcomes if o.outcome.startswith("held back"))
    typer.echo(f"{done.written} written, {held} held back, ${done.spent_usd:.2f} spent"
               + (f"; stopped: {done.stopped}" if done.stopped else ""))
    if done.stopped:
        raise typer.Exit(1)


@profiles_app.command("list")
def profiles_list() -> None:
    """Each country's standing summary: its address, when it was prepared and what it cost."""
    from wcs.profiles import KINDS, current
    from wcs.reference.countries import countries

    s = load_settings()
    db = _state(s)
    archive, hidden = _briefings(db), _replies().all_hidden()
    n, spent = 0, 0.0
    for c in sorted(countries().by_code.values(), key=lambda c: c.name):
        found = current(db, archive, c.code, hidden) if c.kind in KINDS else None
        if found is not None:
            version, b = found
            n, spent = n + 1, spent + float(version.get("cost_usd") or 0)
            typer.echo(f"{c.name:45} /b/{b.id}  {b.created_at[:10]}")
    typer.echo(f"{n} summaries, ${spent:.2f} in all; "
               + ("shown" if s.section("profiles").get("shown") else "not shown") + " on the countries' pages")


if __name__ == "__main__":
    app()
