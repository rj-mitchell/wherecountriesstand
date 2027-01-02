"""Question -> plan -> evidence -> grounded briefing -> verification.

``Pipeline.run`` yields events as it goes (the plan, the sources, text as it is written, then the verified answer),
so a web page can show each step; ``answer_once`` collects them into one result for the command line and tests.
"""

from __future__ import annotations

import logging
import re
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from datetime import date
from typing import Any

from wts_core.briefing import current_stages
from wts_core.checks import curl_event, to_british
from wts_core.events import Completed, blocks_as_today, to_reader
from wts_core.ports import ModelClient, NoStructuredAnswer

from wcs.adapters import has_model, model_client
from wcs.config import Settings
from wcs.engine import Engine, Filters
from wcs.messages import MESSAGES, NO_MODEL
from wcs.rag.answer import briefing_request
from wcs.rag.checks import checked
from wcs.rag.prompts import NO_RECORDS
from wcs.rag.query_parse import QueryPlan, dates_in, parse_offline, parse_with_model
from wcs.rag.sources import build_sources
from wcs.votes import VoteFinder

log = logging.getLogger(__name__)


@dataclass
class AskRequest:
    question: str
    mode: str = "summary"                       # summary | comprehensive | profile (a country's page, wcs.profiles)
    plan: dict[str, Any] | None = None          # a plan to use instead of reading the question (tests and tools;
                                                # the public API takes none): never its own question
    recency: float | None = None
    role_weight: float | None = None
    history: list[dict[str, str]] = field(default_factory=list)
    note: str = ""                               # what a topic's briefing is asked besides its question
                                                # (prompts.topic_note); never from a reader
    records: list[dict[str, Any]] | None = None  # the statements a country's summary is written from, chosen from the
                                                # record by rule (wcs.profiles): nothing is then searched for


def plan_note(plan: QueryPlan, engine: Engine, evidence: dict[str, Any] | None = None) -> str:
    """The filters, in words, for the model (so it knows what the evidence was limited to), and the States the
    question names that the search found no relevant statement by (docs/DECISIONS.md, 21)."""
    f = plan.filters
    c = engine.countries
    bits = []
    if f.sources:
        bits.append("bodies: " + ", ".join({"sc": "Security Council", "gd": "General Assembly General Debate",
                                            "ga": "General Assembly plenary meetings"}[s]
                                           for s in f.sources))
    if f.countries:
        bits.append("countries: " + ", ".join(c.name_on(x) for x in f.countries))
    if f.groups:
        bits.append("groups: " + ", ".join(c.label(g) for g in f.groups))
    if f.date_from or f.date_to:
        bits.append("dates: " + (f.date_from.isoformat() if f.date_from else "the start") + " to " +
                    (f.date_to.isoformat() if f.date_to else "today"))
    unheard = [n["name"] for n in (evidence or {}).get("named", []) if not n["records"]]
    if unheard:
        bits.append("no relevant statement found by " + ", ".join(unheard))
    return "; ".join(bits)


VOTES_ASKED = 6  # resolutions shown when a question asks about votes
VOTES_EXPLAINED = 2  # votes a question names whose explanations are taken from each side (decision 57)


def assembly_symbol(resolution: str | None) -> str:
    """A General Assembly vote's symbol as the plenary record links explanations to it: "A/RES/79/81" (the voting
    data can write "A/RES/79/81 "), or a decision's "A/DEC/80/506"."""
    return re.sub(r"\s+", "", resolution or "")


def no_records() -> dict[str, Any]:
    """The final event when nothing in the record answers the question: no model writes it."""
    return {"type": "final", "answer": {"segments": [{"text": NO_RECORDS + " The archive contains no records "
            "matching this question and these filters.", "sources": [], "cited": [], "status": "connective"}],
            "markdown": NO_RECORDS, "no_records": True, "citations_total": 0, "citations_invalid": 0,
            "grounded_ratio": 1.0, "unsupported_segments": 0}, "usage": None}


class Pipeline:
    """Where Countries Stand's pipeline. ``client`` is the model that reads questions and writes briefings (the
    shared package's ``ports.ModelClient``); left out, it is made from the settings when first needed and kept for
    the life of the process."""

    def __init__(self, settings: Settings, engine: Engine | None = None, client: ModelClient | None = None,
                 today: date | None = None):
        self.settings = settings
        self.engine = engine or Engine(settings, today=today)
        self.votes = VoteFinder(settings, self.engine.countries)
        self._client = client
        self.today = today

    @property
    def client(self) -> ModelClient:
        if self._client is None:
            self._client = model_client(self.settings)
        return self._client

    def has_model(self) -> bool:
        """Whether briefings can be written at all: a model was given, or an API key is set."""
        return self._client is not None or has_model(self.settings)

    def make_plan(self, req: AskRequest) -> tuple[QueryPlan, dict[str, int] | None]:
        if req.plan:
            return QueryPlan.from_dict({**req.plan, "question": req.question}), None
        today = self.today or date.today()
        default_years = int(self.settings.archive.get("default_years", 10))
        offline = parse_offline(req.question, self.engine.countries, today, default_years, self.settings.start_date)
        if not self.has_model():
            return offline, None
        try:
            plan, usage = parse_with_model(self.client, self.settings, req.question, self.engine.countries, today)
            plan.interpretation = to_british(plan.interpretation)
            return plan, usage.as_stored()
        except NoStructuredAnswer as exc:
            # The model answered, and was paid, but gave nothing that reads as a plan (it declined, wrote nothing,
            # was cut off, or wrote what does not fit): the built-in rules read the question, and the reading's
            # cost is recorded as any other's, so it counts towards the caps.
            log.warning("model query parsing failed (%s); using offline rules", exc)
            offline.parse_error = f"{type(exc).__name__}: {exc}"
            return offline, exc.usage.as_stored()
        except Exception as exc:
            log.warning("model query parsing failed (%s); using offline rules", exc)
            offline.parse_error = f"{type(exc).__name__}: {exc}"
            return offline, None

    def find(self, plan: QueryPlan, req: AskRequest):
        """The evidence for a plan: (search result, votes, numbered sources). Free: no model call."""
        if req.records is not None:
            result = self.engine.given(req.records, plan.group_by)
            return result, [], build_sources(result.records, [], plan.group_by, 0)
        limit = int(self.settings.answer.get(
            "comprehensive_sources" if req.mode == "comprehensive" else "summary_sources", 24))
        by_symbol = self.votes.by_symbol(req.question, VOTES_ASKED)
        votes = []
        sources = plan.filters.sources
        # resolution titles are matched on the question's own subject words first: the model's search words add
        # debate vocabulary ("territorial integrity, sovereignty") that titles such as "Aggression against Ukraine"
        # lack
        n = VOTES_ASKED if plan.wants_votes else 1
        reading = parse_offline(req.question, self.engine.countries, self.today or date.today())
        own, own_countries = reading.search_text, reading.filters.countries
        strict = not plan.wants_votes
        if not sources or "gd" in sources or "ga" in sources:
            votes = self.votes.find(own, plan.filters, n, strict) or \
                self.votes.find(plan.search_text, plan.filters, n, strict)
        if not sources or "sc" in sources:
            # the Security Council's votes, with its drafts not adopted (decision 30): half as many when the
            # Assembly's are searched too
            m = n if sources == ["sc"] else max(1, n // 2)
            council = "Security Council"
            votes += self.votes.find(own, plan.filters, m, strict, body=council) or \
                self.votes.find(plan.search_text, plan.filters, m, strict, body=council)
        # a vote the question names by its symbol is the vote it is about, whatever its words and dates: first, and once;
        # then, for a question about vetoes, the vetoes cast by the countries it names: over the whole record when the
        # question gives no dates ("Has France ever used its veto?", "Why does America always ..."), as the list of
        # vetoes is short and goes back to 1946
        asked = plan.filters.countries + [c for c in plan.named_countries if c not in plan.filters.countries]
        dated = any(dates_in(req.question, self.today or date.today()))
        named = by_symbol + \
            self.votes.vetoes(req.question, asked + own_countries, plan.filters if dated else Filters(), VOTES_ASKED)
        if named:
            key = lambda v: (v.get("body"), v.get("vote_id") or v.get("undl_id"))  # noqa: E731
            named = [v for i, v in enumerate(named) if key(v) not in {key(w) for w in named[:i]}][:VOTES_ASKED]
            seen = {key(v) for v in named}
            votes = named + [v for v in votes if key(v) not in seen]
        # the explanations of the vote the question is about, from each side (decision 57): a vote it names by its
        # symbol, or, for a question about votes, the one found first
        about = [v for v in by_symbol if v.get("body") in (None, "General Assembly")][:VOTES_EXPLAINED] or \
            ([votes[0]] if plan.wants_votes and votes and votes[0].get("body") in (None, "General Assembly") else [])
        # (a question that chooses its speakers hears only them: the sides are cut to its countries)
        chosen = set(plan.filters.countries)
        also = [r for v in about for r in self.engine.vote_explanations(
            assembly_symbol(v.get("resolution")), v["date"],
            {k: [c for c in codes if not chosen or c in chosen] for k, codes in self.votes.codes_on(v["undl_id"]).items()})]
        result = self.engine.search(plan.search_text, plan.filters, req.recency, req.role_weight, limit,
                                    diversify=True, group_by=plan.group_by, named=plan.named_countries,
                                    permanent=True, also=also)
        # a long statement in part, if the settings say so (decision 32; 0, as it ships: every statement whole)
        excerpt_words = int(self.settings.answer.get("source_excerpt_words", 0))
        return result, votes, build_sources(result.records, votes, plan.group_by, excerpt_words)

    def run(self, req: AskRequest, keep: Callable[..., None] | None = None) -> Iterator[dict[str, Any]]:
        """The events of one briefing. ``keep``, if given, is handed what the model was sent and what it wrote back
        (the documents, the finished blocks and each source's heading): how an evaluation run keeps a briefing, so
        that the checks can be run over it again later without the model."""
        plan, parse_usage = self.make_plan(req)
        ev: dict[str, Any] = {"type": "plan", "plan": plan.to_dict(), "usage": parse_usage}
        if plan.parse_error:
            ev["parse_error"] = plan.parse_error
        yield curl_event(ev)  # the interpretation in curly quotes, as the briefing
        if plan.off_topic:
            # read as about nothing the UN discusses: "No records found", with nothing searched and no briefing
            # paid for (whatever a search found would only be near in wording)
            yield {"type": "sources", "sources": [], "candidates": 0, "semantic": False, "evidence": {}}
            yield no_records()
            return
        result, votes, sources = self.find(plan, req)
        yield {"type": "sources", "sources": [s.card() for s in sources], "candidates": result.candidates,
               "semantic": result.semantic_available, "evidence": {**result.evidence, "votes": len(votes)}}
        if not result.records and not votes:
            yield no_records()
            return
        if not self.has_model():
            yield {"type": "final", "answer": None, "usage": None, "note": NO_MODEL}
            return
        request = briefing_request(self.settings, plan.question, sources, req.mode,
                                   plan_note(plan, self.engine, result.evidence),
                                   req.history, self.today or date.today(), plan.group_by, note=req.note)
        done: Completed | None = None
        stream = self.client.stream(request)
        try:
            for event in stream:
                if isinstance(event, Completed):
                    done = event
                else:
                    yield to_reader(event)  # text and citations, as they are written
        finally:
            stream.close()  # if the reader has gone, this stops the model: nothing more is written or paid for
        current_stages().mark("written")
        if done is None:
            raise RuntimeError("the model returned no answer")
        if done.stop_reason == "refusal":
            # the model declined: an error for the reader, never an empty briefing shown as fully grounded (as Where
            # MPs Stand). The call was still paid for, so its token counts go with the event to be recorded.
            yield {"type": "error", "message": MESSAGES.model_declined, "usage": done.usage.as_stored(),
                   "model": done.model}
            return
        # the text is written and the checks begin: the page shows that they are running until the final event, so
        # the few seconds they take do not look finished (the family's BRIEFINGS.md, "The wait", stage 4)
        yield {"type": "progress", "step": "checking"}
        # Every check, in the one order: citations, openers about the records dropped, the model's own words made
        # British (quotations stay verbatim), judgemental words in its own voice highlighted (not hidden),
        # quotations not found word for word marked; then curly quotes and apostrophes, last, once the checks have
        # read the text as the model wrote it (wcs.rag.checks).
        if keep is not None:
            keep(request.documents, done.blocks, tuple(str(s.meta.get("heading") or "") for s in sources))
        yield {"type": "final", "answer": checked(blocks_as_today(done), sources),
               "usage": done.usage.as_stored(), "model": done.model, "stop_reason": done.stop_reason}


def answer_once(pipeline: Pipeline, req: AskRequest) -> dict[str, Any]:
    """Run a question to the end and collect the plan, sources and answer."""
    out: dict[str, Any] = {}
    for ev in pipeline.run(req):
        if ev["type"] in ("plan", "sources", "final", "error"):
            out[ev["type"]] = ev
    return out
