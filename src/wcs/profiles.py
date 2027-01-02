"""A checked summary for each country's page: what it has said at the United Nations since 2022 (decision 64).

Written by hand with ``wcs profiles write`` and kept: each says when it was prepared, like any saved briefing, and is
written again only when the owner says so. The Member States and the two observer States have one; the former Member
States and Kosovo do not (too little since 2022, or none).

The summary is the site's own, never a reader's: a fixed question in the site's words and a fixed reading of it (no
model reads the question). Its evidence is chosen from the record without AI, by the same rule for every country:

* its newest statements in the General Debate, which are its own account of what matters to it;
* its newest statements on each of the agenda items it spoke on, on the most separate days, since 2022 and in the last
  twelve months in turn (``subjects``).

So a country the Council hears every week and one that speaks twice a year are each read the same way, and within about
the same number of words (``WORDS``), which also holds the cost. A statement on behalf of a group is the group's and is
not used (decision 7), nor is a right of reply, which answers another speaker, nor a record hidden while a concern about
it is decided.

It is written through the site's pipeline and passes the same checks as a reader's briefing, never weaker, and is kept
like one, at ``/b/<id>``. As nobody asked for it and nobody reads it before it is saved, it is also not kept if what it
says with no source could mislead (``fault``): it is written once more, told what was wrong, and if that fails too the
country has none until the next run.

What a run spends is counted towards neither of the site's caps, as a test run's is not, so that it cannot pause
readers' briefings: the run has its own limit (``--max-cost``) and says what it spent.
"""

from __future__ import annotations

import json
import logging
import re
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, replace
from datetime import date, timedelta
from itertools import zip_longest
from pathlib import Path
from typing import Any

from wts_core.ports import SYSTEM_CLOCK, Clock, Usage
from wts_core.state import StateDB
from wts_core.usage import PriceTable

from wcs.config import Settings
from wcs.reference.countries import Country
from wcs.replies import hidden_records, note_in_place
from wcs.topics import _holding, _without_usage

log = logging.getLogger(__name__)

KEY = "profile:{}"  # in the state database's key-value table, as a topic's versions are: backed up with the briefings
SINCE = date(2022, 1, 1)  # as the topic briefings
KINDS = ("member_state", "observer_state")
RECENT = timedelta(days=365)
DEBATES = 2  # the newest General Debate statements read first; older ones fill what room is left
EACH = 2  # statements read on each agenda item
SUBJECTS = 6  # agenda items read
STATEMENTS = 16  # statements in all, at most
WORDS = 10_000  # words of statements in all, at most: about 3 US cents to read
SHORTEST, LONGEST = 60, 2500  # a statement of fewer words says little; one of more would crowd out the rest
MIN_STATEMENTS = 2  # fewer since 2022: no summary, rather than a thin one
MAX_UNSOURCED = 2  # passages with no source, the closing note aside, before a summary is written again
ATTEMPTS = 2
FAILURES = 3  # one after another: the run stops, as the same cause would fail every other one too
DEAREST = 0.12  # what one is taken to cost, in US dollars, before any has been written
KEPT = 20  # versions kept in a country's list; the briefings themselves are never deleted

GENERAL_DEBATE = re.compile(r"general debate\b", re.I)
# the wrapping round an agenda item's subject: "Agenda item 123: ", "Report of the Secretary-General on ", "(S/2026/1)"
_ITEM = re.compile(r"^agenda items? [\d, and()a-z]{1,40}?(?: \(continued\))?\s*:\s*", re.I)
_REPORT = re.compile(r"^(?:\w+ )?(?:reports?|briefing) (?:of|by) the (?:Secretary-General|President)\b[^,]*? (?:on|pursuant to) ",
                     re.I)
_SYMBOL = re.compile(r"\s*\((?:[AS]/[^()]*|continued)\)", re.I)
# agenda items that name no subject: the same words cover debates on anything, so they are read but never named as what
# a country spoke on
_NO_SUBJECT = re.compile(r"^(?:maintenance of international peace and security|threats to international peace and security"
                         r"|letters? dated|reports? of the|report by the|implementation of the note|organi[sz]ation of"
                         r"|other matters|agenda items?\b|adoption of the agenda|tribute|statement by|note by)", re.I)


def question_for(name: str) -> str:
    """The summary's question, in the site's words: the same for every country but its name."""
    return f"What has {name} said at the United Nations since 2022? Start with what matters most in its record."


NOTE = (
    "This summary goes on {name}'s own page with nobody having asked for it, so it must be fair to its whole record.\n"
    "- The results are all {name}'s own statements. Its General Debate statements are its own account of its priorities: "
    "let them, the newest first, decide what comes first and what has most space. {counted}"
    "The results are a selection: never say from them that a subject is its main, largest or most frequent one, and do "
    "not say that subjects or days were counted.\n"
    "- The Security Council's agenda is set by the Council, and a member of it speaks on most items. Never present the "
    "number of its statements on an item as a sign of its interest.\n"
    "- Every sentence outside the \"About the evidence:\" paragraph carries a citation on all its words, its opening words "
    "included, and above all where it names a person or gives how many voted each way. Write each sentence once: never "
    "write one without a citation and then the same point or quotation again with one. If a point cannot be cited, "
    "leave it out.\n"
    "- What it said about another country or a person is its statement and not a fact: attribute it, in every sentence, "
    "and never repeat it in your own voice.")
COUNTED = ("The agenda items it spoke on, on the most separate days, were, most first: since 2022, {overall}; in the last "
           "twelve months, {recent}. ")
AGAIN = ("An earlier version was not used, because {why}. The passages were:\n{passages}\nWrite the summary afresh from "
         "the search results, citing each such point where you make it, or leaving it out.")


@dataclass(frozen=True)
class Spoken:
    """One of a country's own statements, without its text."""
    record_id: str
    source: str
    on: date
    agenda: str
    words: int

    @property
    def debate(self) -> bool:
        return self.source == "gd" or bool(GENERAL_DEBATE.match(self.agenda))

    @property
    def reply(self) -> bool:
        return "right of reply" in self.agenda.lower()


def subject_of(agenda: str | None) -> str:
    """An agenda item's subject, without the words around it: "Report of the Secretary-General on the situation in
    Abyei (S/2026/821)" is "the situation in Abyei"."""
    text = " ".join((agenda or "").split())
    text = _SYMBOL.sub("", _ITEM.sub("", text))
    text = _REPORT.sub("", text).strip(" .;,")
    return text[:1].upper() + text[1:]


def spoken(records_dir: Path, hidden: Iterable[str] = (), since: date = SINCE) -> dict[str, list[Spoken]]:
    """Every country's own statements since ``since``, newest first."""
    import duckdb

    files = [p for p in sorted(Path(records_dir).glob("*/*.parquet")) if p.stem.isdigit() and int(p.stem) >= since.year]
    if not files:
        return {}
    listed = ", ".join("'" + str(p).replace("'", "''") + "'" for p in files)
    kinds = ", ".join(f"'{k}'" for k in KINDS)
    with duckdb.connect() as con:
        rows = con.execute(f"""
            SELECT country_code, record_id, source, date, agenda, len(regexp_split_to_array(trim(text), '\\s+'))
            FROM read_parquet([{listed}], union_by_name=true)
            WHERE country_code IS NOT NULL AND entity_kind IN ({kinds}) AND date >= ?
                  AND coalesce(on_behalf_of, '') = '' AND trim(coalesce(text, '')) <> ''
            ORDER BY date DESC, source, record_id DESC""", [since]).fetchall()
    out: dict[str, list[Spoken]] = {}
    gone = set(hidden)
    for code, rid, source, on, agenda, words in rows:
        s = Spoken(rid, source, on, agenda or "", int(words))
        if rid not in gone and not s.reply:
            out.setdefault(code, []).append(s)
    return out


def counted(said: list[Spoken], today: date) -> tuple[list[tuple[str, int]], list[tuple[str, int]]]:
    """The agenda items a country spoke on, on the most separate days, most first, with the days: in all, and in the
    last twelve months. An item that names no subject is not among them."""
    def most(since: date) -> list[tuple[str, int]]:
        days: dict[str, set[date]] = {}
        for s in said:
            subject = subject_of(s.agenda)
            if s.on >= since and not s.debate and subject and not _NO_SUBJECT.match(subject):
                days.setdefault(subject, set()).add(s.on)
        return sorted(((k, len(v)) for k, v in days.items()), key=lambda x: (-x[1], x[0]))[:SUBJECTS]
    return most(date.min), most(today - RECENT)


def in_turn(*lists: list[tuple[str, int]]) -> list[str]:
    return list(dict.fromkeys(x[0] for row in zip_longest(*lists) for x in row if x))[:SUBJECTS]


def chosen(said: list[Spoken], today: date) -> list[Spoken]:
    """The statements a country's summary is written from: its newest in the General Debate, then the newest on each of
    its subjects in turn, then whatever else is newest, within ``STATEMENTS`` and ``WORDS``."""
    usable = [s for s in said if SHORTEST <= s.words <= LONGEST]
    debates = [s for s in usable if s.debate]
    by_subject: dict[str, list[Spoken]] = {}
    for s in usable:
        if not s.debate:
            by_subject.setdefault(subject_of(s.agenda), []).append(s)
    queues = [by_subject[k] for k in in_turn(*counted(said, today)) if k in by_subject]
    rest = [s for s in usable if s not in debates[:DEBATES]]
    order = debates[:DEBATES] + [s for n in range(EACH) for q in queues for s in q[n:n + 1]] + debates[DEBATES:] + rest
    out: list[Spoken] = []
    words = 0
    for s in order:
        if s in out or words + s.words > WORDS:
            continue
        out.append(s)
        words += s.words
        if len(out) == STATEMENTS:
            break
    return out


def records_of(parquet_dir: Path, picked: list[Spoken]) -> list[dict[str, Any]]:
    """The statements as the record holds them, in the order chosen."""
    from wcs.store.parquet import read_records

    parts: dict[tuple[str, int], set[str]] = {}
    for s in picked:
        parts.setdefault((s.source, s.on.year), set()).add(s.record_id)
    found = {r["record_id"]: r for (source, year), ids in parts.items()
             for r in read_records(parquet_dir, source, year, ids)}
    return [found[s.record_id] for s in picked if s.record_id in found]


def note_for(name: str, overall: list[tuple[str, int]], recent: list[tuple[str, int]]) -> str:
    """What the summary is asked besides its question."""
    def listed(found: list[tuple[str, int]]) -> str:
        return "; ".join(f"{k} ({n} day{'s' if n != 1 else ''})" for k, n in found) or "none"
    said = COUNTED.format(overall=listed(overall), recent=listed(recent)) if overall else ""
    return NOTE.format(name=name, counted=said)


def plan_for(c: Country, name: str, found: list[str]) -> dict[str, Any]:
    """The fixed reading of the question, handed to the pipeline so that no model reads it."""
    about = f", and on agenda items it has spoken on most: {'; '.join(found[:5])}" if found else ""
    return {"search_text": "; ".join(found) or c.name,
            "filters": {"date_from": SINCE.isoformat(), "countries": [c.code]},
            "interpretation": f"Statements of {name}’s own since 2022: in the General Debate{about}.",
            "parser": "fixed"}


# markup the model wrote into the text itself: its own citation tags, whose citations are then lost, or HTML
_MARKUP = re.compile(r"</?[a-z][^<>\n]*>|\bcite index\b", re.I)
_QUOTED = re.compile(r"[\"“]([^\"“”]+)[\"”]")


def _repeated(markdown: str) -> list[str]:
    """Each line that gives the same quotation twice: a sentence written without its source, then again with it."""
    out = []
    for line in markdown.splitlines():
        said = [" ".join(re.findall(r"[\w'’]+", q.lower())) for q in _QUOTED.findall(line)]
        said = [q for q in said if len(q.split()) >= 3]
        if any(a in b or b in a for i, a in enumerate(said) for b in said[i + 1:]):
            out.append(line.strip())
    return out


def fault(answer: Mapping[str, Any], sources: Iterable[Mapping[str, Any]], name: str) -> tuple[str, list[str]] | None:
    """Why a summary is not kept, and the passages at fault, or None. A topic briefing's rule first (a passage with no
    source that names a person or gives a vote's tally), then what matters on a page about one country: a passage with
    no source that says something of it, a quotation not found word for word, a judgemental word in the site's own
    voice, and more than a couple of passages with no source. The closing note on the evidence needs none."""
    markdown = str(answer.get("markdown") or "")
    marked = [line.strip() for line in markdown.splitlines() if _MARKUP.search(line)]
    if marked:
        return "markup is left in the text", marked
    segments = list(answer.get("segments") or [])
    bare = [s for s in segments if s.get("status") in ("unsupported", "invalid")
            and "about the evidence" not in str(s.get("text") or "").lower()]
    held = list(_holding({"segments": bare}, sources))
    if held:
        return held[0][0], [" ".join(text.split()) for _, text in held]
    texts = [" ".join(str(s.get("text") or "").split()) for s in bare]
    short = re.sub(r"^the |\s*\(.*\)$", "", name)
    about = [t for t in texts if re.search(rf"(?<!\w){re.escape(short)}(?!\w)", t)]
    if about:
        return "a passage with no source says something of the country", about
    misquoted = [str(m.get("text") or "") for s in segments for m in s.get("misquotes") or []]
    if answer.get("quotes_unverified"):
        return "a quotation is not in its source word for word", list(dict.fromkeys(misquoted))
    loaded = [str(m.get("word") or "") for s in segments for m in s.get("loaded") or []]
    if loaded:
        return "a judgemental word is used in the site's own voice", list(dict.fromkeys(loaded))
    twice = _repeated(markdown)
    if twice:
        return "a quotation is given twice", twice
    if len(texts) > MAX_UNSOURCED:
        return f"{len(texts)} passages have no source", texts
    return None


# What is kept


def versions(db: StateDB, code: str) -> list[dict[str, Any]]:
    """Every version of a country's summary, newest first."""
    raw = db.get(KEY.format(code))
    try:
        found = json.loads(raw) if raw else []
    except ValueError:
        log.warning("profile %s: its list of versions could not be read, and is started again", code)
        found = []
    return [v for v in found if isinstance(v, dict) and v.get("briefing_id")] if isinstance(found, list) else []


def keep_version(db: StateDB, code: str, version: Mapping[str, Any]) -> None:
    db.set(KEY.format(code), json.dumps([dict(version), *versions(db, code)][:KEPT], ensure_ascii=False))


def current(db: StateDB, archive: Any, code: str, hidden: Iterable[Mapping[str, Any]] = ()) -> tuple[dict[str, Any],
                                                                                                    Any] | None:
    """A country's newest summary still standing, with its saved briefing: one withdrawn, or hidden while a concern is
    decided, is passed over."""
    hidden = list(hidden)
    for v in versions(db, code):
        b = archive.get(v["briefing_id"])
        if b is not None and not b.withdrawn_at and note_in_place(b.id, b.events, hidden) is None:
            return v, b
    return None


# Writing


@dataclass
class Outcome:
    code: str
    name: str
    outcome: str
    briefing_id: str | None = None
    cost_usd: float = 0.0


@dataclass
class Written:
    outcomes: list[Outcome]
    spent_usd: float = 0.0
    stopped: str | None = None

    @property
    def written(self) -> int:
        return sum(1 for o in self.outcomes if o.briefing_id)


def spread(items: list[Any], n: int) -> list[Any]:
    """``n`` of ``items``, evenly spaced from the first to the last: a sample of countries with long records and short."""
    if n >= len(items):
        return items
    if n <= 1:
        return items[:max(n, 0)]
    return [items[round(i * (len(items) - 1) / (n - 1))] for i in range(n)]


def write_profiles(settings: Settings, db: StateDB, pipeline: Any, archive: Any, *, max_cost_usd: float,
                   only: Iterable[str] | None = None, sample: int | None = None, force: bool = False,
                   hidden: Iterable[Mapping[str, Any]] = (), records_up_to: Callable[[], str | None] = lambda: None,
                   clock: Clock = SYSTEM_CLOCK, progress: Callable[[str], None] = log.info) -> Written:
    """Write a summary for each country that has none (or every one, with ``force``), those with most statements first,
    stopping before the run's spending would pass ``max_cost_usd``. ``only``: these countries' codes; ``sample``: so
    many, spread from the most statements to the fewest, to read and to measure the price before a full run."""
    from wcs.api.votes import in_a_sentence
    from wcs.rag.pipeline import AskRequest

    hidden = list(hidden)
    today = clock.now().date()
    prices = PriceTable.from_settings(settings.usage, file=settings.config_path)
    said = spoken(settings.parquet_dir / "records", hidden_records(hidden))
    reference = pipeline.engine.countries
    countries = sorted((c for c in reference.by_code.values() if c.kind in KINDS),
                       key=lambda c: (-len(said.get(c.code, [])), c.code))
    if only:
        wanted = {x.upper() for x in only}
        unknown = wanted - {c.code for c in countries}
        if unknown:
            raise ValueError(f"no such country: {', '.join(sorted(unknown)).lower()}")
        countries = [c for c in countries if c.code in wanted]
    if sample is not None:
        countries = spread([c for c in countries if len(said.get(c.code, [])) >= MIN_STATEMENTS], sample)
    done = Written([])
    costs: list[float] = []
    failures = 0

    def note(c: Country, outcome: str, cost: float = 0.0, bid: str | None = None) -> None:
        done.outcomes.append(Outcome(c.code, c.name, outcome, bid, round(cost, 6)))
        progress(f"  {c.name} ({c.code.lower()}): {outcome}" + (f", ${cost:.3f}" if cost else ""))

    for c in countries:
        if not force and current(db, archive, c.code, hidden) is not None:
            note(c, "already written")
            continue
        own = said.get(c.code, [])
        picked = chosen(own, today)
        if len(picked) < MIN_STATEMENTS:
            note(c, f"not written: {len(picked)} statement(s) of its own since 2022, too few for a summary")
            continue
        if not pipeline.has_model():
            done.stopped = "no API key"
            break
        if done.spent_usd + max(costs, default=DEAREST) * 1.25 > max_cost_usd:
            done.stopped = f"this run's limit of ${max_cost_usd:.2f} would be reached"
            break
        name = in_a_sentence(c.name)
        overall, recent = counted(own, today)
        first = AskRequest(question=question_for(name), mode="profile", plan=plan_for(c, name, in_turn(overall, recent)),
                           records=records_of(settings.parquet_dir, picked), note=note_for(name, overall, recent))
        cost, wrong, error = 0.0, None, None
        kept: list[dict[str, Any]] = []
        text: list[str] = []
        final: dict[str, Any] = {}
        for attempt in range(ATTEMPTS):
            req = first
            if attempt and wrong:
                passages = "\n".join(f"- {t[:300]}" for t in wrong[1][:8])
                req = replace(first, note=first.note + "\n\n" + AGAIN.format(why=wrong[0], passages=passages))
            kept, text, final, error = [], [], {}, None
            try:
                for ev in pipeline.run(req):
                    if ev.get("type") == "text":
                        text.append(str(ev.get("text") or ""))
                    elif ev.get("type") in ("plan", "sources"):
                        kept.append(dict(ev))
                    elif ev.get("type") in ("final", "error"):
                        if ev["type"] == "error":
                            error = str(ev.get("message") or "the model declined")
                        else:
                            final = dict(ev)
                        if ev.get("usage"):
                            cost += prices.cost(Usage.from_mapping(ev["usage"]), ev.get("model"))
            except Exception as exc:  # noqa: BLE001 - one country's failure is noted, and the run goes on
                log.exception("profile %s: the summary could not be written", c.code)
                error = f"{type(exc).__name__}: {exc}"
            answer = final.get("answer")
            if error or not isinstance(answer, dict) or answer.get("no_records"):
                break
            sources = next((e.get("sources") or [] for e in kept if e["type"] == "sources"), [])
            wrong = fault(answer, sources, name)
            if wrong is None:
                break
        done.spent_usd += cost
        if cost:
            costs.append(cost)
        answer = final.get("answer")
        if error or not isinstance(answer, dict):
            note(c, f"failed: {error or 'no summary was written'}", cost)
            failures += 1
            if failures >= FAILURES:
                done.stopped = f"{FAILURES} failures, one after another"
                break
            continue
        failures = 0
        if answer.get("no_records"):
            note(c, "not written: no records found", cost)
            continue
        if wrong:
            note(c, f"held back: {wrong[0]}", cost)
            continue
        bid = archive.new_id()
        events = [_without_usage(e) for e in kept]
        events += [{"type": "text", "text": "".join(text)}, {**_without_usage(final), "briefing_id": bid}]
        # shown as a summary briefing is; "profile" says whose, and that the question is the site's own
        saved = archive.save(first.question, {"mode": "summary", "profile": c.code}, events, id=bid,
                             extra={"profile": c.code})
        keep_version(db, c.code, {"briefing_id": saved.id, "prepared_at": saved.created_at,
                                  "records_up_to": records_up_to(), "cost_usd": round(cost, 6)})
        note(c, f"written ({saved.id})", cost, saved.id)
    return done


# What a country's page shows

_LINK = re.compile(r"\s*\[Source[^\]]*\]")


def opening(answer: Mapping[str, Any] | None) -> list[str]:
    """The summary's opening points ("In brief"), as plain text without their source numbers."""
    out: list[str] = []
    inside = False
    for line in str((answer or {}).get("markdown") or "").splitlines():
        text = line.strip()
        if re.fullmatch(r"(?:#+\s*)?\**in brief:?\**:?", text, re.I):
            inside = True
        elif inside and re.match(r"[-*•]\s+", text):
            point = _LINK.sub("", re.sub(r"^[-*•]\s+", "", text))
            out.append(re.sub(r"\s+([.,;:])", r"\1", re.sub(r"\*\*|__", "", point)).strip())
        elif inside and text:
            break
    return out


def for_page(db: StateDB, archive: Any, code: str, hidden: Iterable[Mapping[str, Any]] = ()) -> dict[str, Any] | None:
    """What a country's page shows of its summary: its opening points, its address and when it was prepared."""
    from wcs.rag.checks import rechecked, shown

    found = current(db, archive, code, hidden)
    if found is None:
        return None
    version, b = found
    final = next((x for x in shown(rechecked(b.events)) if x.get("type") == "final"), {})
    points = opening(final.get("answer"))
    if not points:
        return None
    return {"path": f"/b/{b.id}", "points": points, "prepared_at": str(version.get("prepared_at") or b.created_at),
            "records_up_to": version.get("records_up_to")}
