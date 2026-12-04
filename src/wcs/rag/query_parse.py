"""Turn a plain-English question into structured, editable search filters.

This is the only model-driven step before retrieval. Its output is shown to the reader as filters they can change;
retrieval itself is deterministic. Without an API key, :func:`parse_offline` applies simple rules.
"""

from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass, field
from datetime import date
from typing import Any, Literal

from pydantic import BaseModel, Field
from wts_core.ports import ModelClient, ModelRequest, Usage

from wcs.engine import MAX_NAMED, Filters
from wcs.rank.evidence import GROUP_BY
from wcs.reference.countries import Countries, norm
from wcs.votes import symbols_in

log = logging.getLogger(__name__)

GROUP_KEYS = ("p5", "council_elected", "council_guest", "eu", "nato", "au", "g77", "nam", "oic", "ldc", "lldc", "sids",
              "ungroup:african", "ungroup:asia_pacific", "ungroup:eastern_european", "ungroup:latin_american_caribbean", "ungroup:western_european_other", "income:low", "income:lower_middle", "income:upper_middle", "income:middle", "income:high",
              "region:africa", "region:americas", "region:asia", "region:europe", "region:oceania")
GroupKey = Literal["p5", "council_elected", "council_guest", "eu", "nato", "au", "g77", "nam", "oic", "ldc", "lldc",
                   "sids", "ungroup:african", "ungroup:asia_pacific", "ungroup:eastern_european", "ungroup:latin_american_caribbean", "ungroup:western_european_other", "income:low", "income:lower_middle", "income:upper_middle", "income:middle", "income:high",
                   "region:africa", "region:americas", "region:asia", "region:europe", "region:oceania"]
SourceKey = Literal["sc", "gd", "ga"]
GroupBy = Literal["region", "council", "bloc"]

# Phrases that name a group, longest first when matching.
GROUP_PHRASES = {
    "permanent members": "p5", "permanent five": "p5", "p5": "p5", "p-5": "p5",
    "elected members": "council_elected", "non-permanent members": "council_elected",
    "european union": "eu", "eu members": "eu", "eu member states": "eu", "eu countries": "eu",
    "nato": "nato",
    "african union": "au", "au members": "au", "au member states": "au",
    "group of 77": "g77", "group of seventy-seven": "g77", "g77": "g77", "g-77": "g77", "g 77": "g77",
    "non-aligned movement": "nam", "non-aligned countries": "nam", "non-aligned states": "nam", "non-aligned": "nam",
    "nam members": "nam",
    "african group": "ungroup:african", "asia-pacific group": "ungroup:asia_pacific",
    "asia-pacific states": "ungroup:asia_pacific", "eastern european group": "ungroup:eastern_european",
    "eastern european states": "ungroup:eastern_european", "grulac": "ungroup:latin_american_caribbean",
    "latin american and caribbean group": "ungroup:latin_american_caribbean",
    "group of latin american and caribbean states": "ungroup:latin_american_caribbean",
    "weog": "ungroup:western_european_other", "western european and other states": "ungroup:western_european_other",
    "western european and others group": "ungroup:western_european_other",
    "low-income countries": "income:low", "low income countries": "income:low",
    "lower-middle-income countries": "income:lower_middle", "upper-middle-income countries": "income:upper_middle",
    "middle-income countries": "income:middle", "middle income countries": "income:middle",
    "high-income countries": "income:high", "high income countries": "income:high",
    "organisation of islamic cooperation": "oic", "organization of islamic cooperation": "oic",
    "organisation of the islamic conference": "oic", "organization of the islamic conference": "oic", "oic": "oic",
    "small island developing states": "sids", "small island states": "sids", "small island": "sids", "sids": "sids",
    "least developed countries": "ldc", "least developed": "ldc", "ldcs": "ldc",
    "landlocked developing countries": "lldc", "landlocked": "lldc",
    "african states": "region:africa", "african countries": "region:africa", "african nations": "region:africa",
    "asian states": "region:asia", "asian countries": "region:asia",
    "european states": "region:europe", "european countries": "region:europe",
    "latin american": "region:americas", "caribbean": "region:americas", "countries of the americas": "region:americas",
    "pacific island": "region:oceania", "pacific states": "region:oceania", "oceania": "region:oceania",
}


@dataclass
class QueryPlan:
    question: str
    search_text: str
    filters: Filters
    wants_votes: bool = False
    interpretation: str = ""
    parser: str = "offline"
    group_by: str = "region"
    unresolved_countries: list[str] = field(default_factory=list)
    parse_error: str | None = None
    off_topic: bool = False  # the model read the question as about nothing the UN discusses: no briefing is written
    # States the question names that are not speaker filters: each is heard if it has spoken on the subject
    # (docs/DECISIONS.md, 21)
    named_countries: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {"question": self.question, "search_text": self.search_text, "filters": self.filters.as_dict(),
                "wants_votes": self.wants_votes, "interpretation": self.interpretation, "parser": self.parser,
                "group_by": self.group_by, "unresolved_countries": self.unresolved_countries,
                **({"off_topic": True} if self.off_topic else {}),
                **({"named_countries": self.named_countries} if self.named_countries else {})}

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> QueryPlan:
        f = d.get("filters") or {}
        filters = Filters(
            date_from=_iso(f.get("date_from")), date_to=_iso(f.get("date_to")),
            sources=[s for s in f.get("sources") or [] if s in ("sc", "gd", "ga")],
            countries=list(f.get("countries") or []),
            groups=[g for g in f.get("groups") or [] if g in GROUP_KEYS],
            kinds=list(f.get("kinds") or []),
            group_statements=bool(f.get("group_statements", True)))
        return cls(question=d.get("question", ""), search_text=d.get("search_text") or d.get("question", ""),
                   filters=filters, wants_votes=bool(d.get("wants_votes")), interpretation=d.get("interpretation", ""),
                   parser=d.get("parser", "edited"),
                   group_by=d.get("group_by") if d.get("group_by") in GROUP_BY else "region",
                   named_countries=[str(c) for c in d.get("named_countries") or []][:MAX_NAMED])


def _iso(v: Any) -> date | None:
    if not v:
        return None
    try:
        return date.fromisoformat(str(v)[:10])
    except ValueError:
        return None


# Offline rules

_YEAR = r"((?:19|20)\d\d)"


def dates_in(question: str, today: date) -> tuple[date | None, date | None]:
    q = question.lower()
    m = re.search(rf"\bbetween {_YEAR} and {_YEAR}\b|\bfrom {_YEAR} to {_YEAR}\b|\b{_YEAR}\s*[-–]\s*{_YEAR}\b|"
                  rf"\bin {_YEAR} and {_YEAR}\b", q)
    if m:
        a, b = [int(x) for x in m.groups() if x]
        return date(min(a, b), 1, 1), date(max(a, b), 12, 31)
    m = re.search(rf"\b(?:since|from|after) {_YEAR}\b", q)
    if m:
        return date(int(m.group(1)), 1, 1), None
    m = re.search(rf"\b(?:before|until|up to) {_YEAR}\b", q)
    if m:
        return None, date(int(m.group(1)) - 1, 12, 31)
    m = re.search(rf"\bin {_YEAR}\b", q)
    if m:
        y = int(m.group(1))
        return date(y, 1, 1), date(y, 12, 31)
    # a year on its own ("the 2026 General Debate"), unless it's in the future ("Agenda 2030")
    years = [int(y) for y in re.findall(rf"(?<![\d/.-]){_YEAR}(?![\d/.-])", q) if int(y) <= today.year]
    if len(set(years)) == 1:
        return date(years[0], 1, 1), date(years[0], 12, 31)
    m = re.search(r"\b(?:last|past) (\d+|five|ten|twenty) years\b", q)
    if m:
        n = {"five": 5, "ten": 10, "twenty": 20}.get(m.group(1)) or int(m.group(1))
        return date(today.year - n, 1, 1), None
    return None, None


# Words of the question itself, not of its subject: left out of the search words.
QUESTION_WORDS = {
    "what", "which", "who", "whom", "how", "why", "when", "where", "whether", "has", "have", "had", "been", "was",
    "were", "is", "are", "be", "did", "do", "does", "said", "say", "says", "saying", "spoken", "speak", "spoke",
    "described", "describe", "explained", "explain", "argued", "argue", "discussed", "discuss", "talked", "mentioned",
    "stated", "raised", "taken", "made", "used", "the", "a", "an", "of", "to", "in", "on", "for", "and", "or", "their",
    "its", "they", "them", "there", "any", "most", "often", "countries", "country", "delegations", "members", "member",
    "states", "positions", "position", "views", "view", "un", "united", "nations", "at", "by", "about", "between",
}

# A country named after one of these words is the subject ("about Haiti", "the war in Sudan"), not who spoke.
TOPIC_WORDS = {"about", "on", "regarding", "concerning", "towards", "toward", "against", "over", "into", "of",
               "in", "with", "for", "between", "situation", "question", "crisis", "conflict", "war", "invasion"}
MEMBER_WORDS = {"members", "states", "countries", "nations", "governments", "leaders"}
# ... and so is one followed by one of these ("the United States embargo", "the South China Sea", "NATO enlargement")
TOPIC_AFTER = {"embargo", "sanctions", "blockade", "invasion", "occupation", "war", "nuclear", "programme", "program",
               "dam", "border", "conflict", "crisis", "situation", "question", "issue", "dispute", "sea",
               "enlargement", "expansion", "membership", "summit", "operation", "operations", "intervention",
               "bombing", "mission", "role", "accession"}


def _mentions(question: str, countries: Countries) -> list[tuple[int, str, str, bool]]:
    """Every country the question names: (where in it, code, matched words, named as the subject), longest names
    first, no overlaps. A territory named other than as the subject is not one."""
    words = norm(question).split()
    found: list[tuple[int, str, str, bool]] = []
    used: set[int] = set()
    for size in range(6, 0, -1):
        for i in range(len(words) - size + 1):
            if any(j in used for j in range(i, i + size)):
                continue
            phrase = " ".join(words[i:i + size])
            # short words and everyday words name a country only with a capital letter in the question
            if size == 1 and (len(phrase) < 4 or phrase in ("chad", "niger", "guinea", "jordan", "turkey")) and \
                    not re.search(rf"\b{re.escape(phrase.capitalize())}\b", question):
                continue
            code = countries.resolve(phrase)
            after = words[i + size] if i + size < len(words) else ""
            if code and ((i > 0 and words[i - 1] in TOPIC_WORDS) or after in TOPIC_AFTER):
                found.append((i, code, phrase, True))
                used.update(range(i, i + size))
            elif code and countries.kind(code) != "territory":
                found.append((i, code, phrase, False))
                used.update(range(i, i + size))
    return found


def countries_in(question: str, countries: Countries) -> list[tuple[str, str]]:
    """Countries named in the question as speakers: (code, matched words), longest names first, no overlaps. A
    country named as the subject ("what did France say about Haiti") is left to the search words."""
    found: list[tuple[str, str]] = []
    for _, code, phrase, subject in _mentions(question, countries):
        if not subject and code not in {c for c, _ in found}:
            found.append((code, phrase))
    return found


# Short forms the country names leave out, matched only as written here: "U.S.", "U.K.", "America" (not "Latin
# America", "the Americas"). "US", "UK" and the other abbreviations are in data_static/aliases.csv, marked "as
# written", and found the same way (``Countries.written_in``): "US", never "us".
SHORT_FORMS = re.compile(r"(?<![\w.])(U\.S\.A\.|U\.S\.|U\.K\.)(?![\w])|"
                         r"(?<!Latin )(?<!South )(?<!Central )(?<!North )\bAmerica\b(?!s)")
SHORT_CODES = {"U.S.A.": "USA", "U.S.": "USA", "U.K.": "GBR", "America": "USA"}


def countries_named(question: str, countries: Countries) -> list[str]:
    """The States the question names, whether as speakers or as its subject, in the order it names them and at most
    ``MAX_NAMED``: those whose statements on the subject, if they have made any, a briefing must include
    (docs/DECISIONS.md, 21). A group ("the EU", "Western countries") is not a State and is not expanded into its
    members. "Russia's" is read as "Russia"."""
    plain = re.sub(r"(?<=\w)['\u2019]s\b", "", question)
    found = [(i, code) for i, code, _, _ in _mentions(plain, countries)]
    short = [(m.start(), SHORT_CODES[m.group(0)]) for m in SHORT_FORMS.finditer(plain)]
    for at, code in short + countries.written_in(plain):  # placed by the number of words before it, as names are
        found.append((len(norm(plain[:at]).split()), code))
    out: list[str] = []
    for _, code in sorted(found):
        if countries.kind(code) not in ("territory", "organisation") and code not in out:
            out.append(code)
    return out[:MAX_NAMED]


def groups_in(question: str) -> list[tuple[str, str]]:
    """Groups named as speakers ("NATO members"); a group named as the subject ("NATO enlargement", "about the
    African Union") is left to the search words."""
    q = " " + norm(question) + " "
    out: list[tuple[str, str]] = []
    for phrase in sorted(GROUP_PHRASES, key=len, reverse=True):
        p = " " + norm(phrase) + " "
        at = q.find(p)
        if at < 0:
            continue
        before = q[:at].split()[-2:] or [""]
        after = q[at + len(p):].split()[:1] or [""]
        # "members of the OIC" names speakers, though "of" usually marks a subject
        members_of = before[-1] == "of" and len(before) == 2 and before[0] in MEMBER_WORDS
        if (members_of or before[-1] not in TOPIC_WORDS) and after[0] not in TOPIC_AFTER:
            out.append((GROUP_PHRASES[phrase], phrase))
        q = q.replace(p, " ")
    return out


def not_filtered(named: list[str], filters: Filters) -> list[str]:
    """The named States to make sure of: none when the question limits who spoke to certain countries (it asks
    what they said), else those named that are not among the filters."""
    return [] if filters.countries else list(named)


def parse_offline(question: str, countries: Countries, today: date | None = None, default_years: int = 10,
                  start: date = date(1992, 1, 1)) -> QueryPlan:
    today = today or date.today()
    ql = question.lower()
    date_from, date_to = dates_in(question, today)
    sources = []
    # "Security Council reform" (or its veto, membership, working methods) is a subject debated everywhere, not a
    # request for the Council's own debates
    council_topic = re.search(r"security council(?:'s)?\s+(?:reform|veto|membership|expansion|enlargement|seats?|"
                              r"working methods|composition)|(?:seats?|reform|expansion|enlargement|membership|"
                              r"composition)\s+(?:on|of|in)\s+the\s+security council", ql)
    if "security council" in ql and not council_topic:
        sources.append("sc")
    # a vote named by its symbol (wcs.votes.symbols_in): the question is about that vote, and a Council symbol is the
    # Council's; a draft's symbol gives its year when the question gives none (found in the confirming run of
    # 2 December 2026, where the built-in reading took "What happened to draft resolution S/2024/312?" for a question
    # about the last ten years, with no votes)
    symbols = symbols_in(question)
    if (symbols["council"] or symbols["drafts"]) and "sc" not in sources:
        sources.append("sc")
    if symbols["drafts"] and date_from is None and date_to is None and len({d[2:6] for d in symbols["drafts"]}) == 1:
        year = int(symbols["drafts"][0][2:6])
        date_from, date_to = date(year, 1, 1), date(year, 12, 31)
    if "general debate" in ql or "general assembly" in ql:
        sources.append("gd")
    # the Assembly's other plenary meetings (decision 31): "the General Assembly", but not "the General Debate" alone
    if "general assembly" in ql and "general debate" not in ql:
        sources.append("ga")
    named = countries_in(question, countries)
    groups = groups_in(question)
    if date_from is None and date_to is None:
        date_from = date(today.year - default_years, 1, 1)
    elif date_from is None:
        date_from = start
    wants_votes = bool(re.search(r"\bvot(?:e|ed|es|ing)\b", ql)) or any(symbols.values())
    group_by = "council" if sources == ["sc"] and re.search(r"\bmembers\b", ql) and not groups else \
        ("bloc" if sum(1 for g, _ in groups if not g.startswith("region:")) >= 2 else "region")
    strip = [w for _, w in named] + [w for _, w in groups]
    # a body named as a filter is not a search word: "security council" is in every Council speech
    strip += (["security council"] if "sc" in sources else []) + (["general debate", "general assembly"]
                                                                  if "gd" in sources else [])
    text = norm(question)
    for w in sorted(strip, key=len, reverse=True):
        text = re.sub(rf"\b{re.escape(w)}\b", " ", text)
    text = re.sub(rf"\b(?:between|since|from|after|before|until|in|to|and)\s+{_YEAR}\b|\b{_YEAR}\b", " ", text)
    # the question's own wording ("what has been said about ...") would match every speech: only the subject is kept
    text = " ".join(w for w in text.split() if w not in QUESTION_WORDS) or " ".join(text.split()) or question
    bits = []
    if named:
        bits.append("countries: " + ", ".join(countries.name_on(c, today) for c, _ in named))
    if groups:
        bits.append("groups: " + ", ".join(countries.label(g) for g, _ in groups))
    if sources:
        bits.append("bodies: " + ", ".join({"sc": "Security Council", "gd": "General Debate",
                                            "ga": "General Assembly plenary meetings"}[s] for s in sources))
    bits.append(f"from {date_from.year}" + (f" to {date_to.year}" if date_to else ""))
    filters = Filters(date_from=date_from, date_to=date_to, sources=sources, countries=[c for c, _ in named],
                      groups=[g for g, _ in groups])
    return QueryPlan(question=question, search_text=text, filters=filters, wants_votes=wants_votes,
                     interpretation="Searching " + "; ".join(bits) + ".", parser="offline", group_by=group_by,
                     named_countries=not_filtered(countries_named(question, countries), filters))


# Model-based


class ParsedQuery(BaseModel):
    """Schema the model fills in (structured output)."""

    search_text: str = Field(description="Keywords for retrieval, in the vocabulary of UN debates")
    date_from: str | None = Field(description="YYYY-MM-DD or null")
    date_to: str | None = Field(description="YYYY-MM-DD or null")
    sources: list[SourceKey]
    countries: list[str]
    groups: list[GroupKey]
    group_by: GroupBy
    wants_votes: bool
    interpretation: str = Field(description="One sentence: how the question was interpreted")
    off_topic: bool = Field(default=False, description="True only if the question is about nothing the UN "
                            "discusses, so that no records could answer it")


def system_prompt(today: date, start: date, archive_start: date, default_years: int) -> str:
    return f"""You convert research questions about what countries have said at the United Nations into search filters.
Today's date is {today.isoformat()}. The main collection covers {start.year} to today; the General Debate and General
Assembly votes go back to {archive_start.year}.

Rules:
- Only set a filter when the question clearly asks for it. Never invent constraints.
- search_text: the topic, in the vocabulary used in UN debates (e.g. "climate finance, adaptation, loss and damage";
  "use of force, self-defence, Article 51"). Leave out words that only express filters (dates, country names, groups).
  Add only terms that mean the same thing in UN usage, never broader or general words ("sport", "policy", "history")
  that would match unrelated speeches. If the topic is not one the UN would discuss, keep just the question's words
  and set off_topic: "No records found" is then the right answer.
- date_from/date_to: ISO dates for explicit or clearly implied periods ("between 2015 and 2020" -> 2015-01-01 to
  2020-12-31; "since 2022" -> 2022-01-01). When the question gives no period, set date_from to
  {today.year - default_years}-01-01 (the last {default_years} years) and date_to to null.
- sources: "sc" for the Security Council, "gd" for the General Assembly's General Debate, "ga" for the General
  Assembly's other plenary meetings (its debates on agenda items, and explanations of vote). "The General Assembly"
  means both "gd" and "ga". Leave empty for all three.
- countries: the countries the question restricts speakers to, by name as written ("France", "Brazil").
  A topic about a country ("the situation in Syria") is not a country filter unless the question asks what that
  country itself said.
- groups: only when the question restricts speakers to a group: p5 (permanent members of the Security Council),
  council_elected (elected members), council_guest (invited non-members), eu, nato, au (African Union), g77 (Group of
  77), nam (Non-Aligned Movement), oic (Organisation of Islamic Cooperation), the UN regional groups
  (ungroup:african, ungroup:asia_pacific, ungroup:eastern_european, ungroup:latin_american_caribbean,
  ungroup:western_european_other: for "the African Group", "GRULAC", "WEOG" ...), the World Bank income groups
  (income:low, income:lower_middle, income:upper_middle, income:middle, income:high), ldc (least developed countries), lldc (landlocked developing countries), sids (small island developing States), or a region:
  region:africa, region:americas, region:asia, region:europe, region:oceania. When the question compares groups
  ("how do African and European States differ"), leave groups empty and set group_by.
- group_by: "council" when the question is about positions within the Security Council (permanent vs elected
  members); "bloc" when it compares blocs (EU, NATO, AU, OIC,
  Non-Aligned Movement, G77, SIDS, LDCs); otherwise "region".
- wants_votes: true if the question is about how countries voted.
- off_topic: true only when the question is about nothing that countries discuss at the United Nations (a recipe,
  a sports result, a film). Then no briefing is written and the reader is told no records were found, so when in
  doubt (a question that could touch on the UN's work, however loosely) leave it false.
- interpretation: one plain sentence describing the filters you chose, in British English."""


# The reading is shown to the reader as the site's description of what it searched for, never as an instruction: the
# model sometimes writes it as one ("Find statements by countries and groups on ...", seen on a topic page by an
# outside review of 3 December 2026), which reads as a leaked prompt.
_ORDERS = {"find": "Finding", "search": "Searching", "look": "Looking", "retrieve": "Retrieving", "show": "Showing",
           "identify": "Identifying", "list": "Listing", "gather": "Gathering", "collect": "Collecting",
           "compare": "Comparing", "summarise": "Summarising", "summarize": "Summarising", "get": "Getting"}


def described(reading: str) -> str:
    """The model's reading of a question as a description: an opening order ("Find ...") becomes what is being done
    ("Finding ...")."""
    m = re.match(r"\s*(\w+)\b", reading or "")
    if not m or m.group(1).lower() not in _ORDERS or m.group(1)[:1].islower():
        return reading
    return _ORDERS[m.group(1).lower()] + reading[m.end():]


def parse_model(settings) -> str:
    return settings.answer.get("query_parse_model") or settings.answer.get("model", "claude-sonnet-5-5")


def parse_with_model(client: ModelClient, settings, question: str, countries: Countries,
                     today: date | None = None) -> tuple[QueryPlan, Usage]:
    """The question as the model reads it, and what the reading cost. A refusal, or an answer with nothing in it,
    raises (the shared model client's ``structured``), and the caller falls back to the built-in rules."""
    today = today or date.today()
    default_years = int(settings.archive.get("default_years", 10))
    request = ModelRequest(
        model=parse_model(settings), max_tokens=2000,
        instructions=system_prompt(today, settings.start_date, settings.archive_start, default_years),
        question=f"Question: {question}", effort=settings.answer.get("query_parse_effort", "low"),
        cache_instructions=settings.answer.get("cache_instructions", "short"))
    p, usage = client.structured(request, ParsedQuery)
    codes, unresolved = [], []
    for name in p.countries:
        code = countries.resolve(name)
        (codes if code else unresolved).append(code or name)
    date_to = _iso(p.date_to)
    plan = QueryPlan(
        question=question,
        search_text=p.search_text.strip() or question,
        filters=Filters(date_from=_iso(p.date_from), date_to=None if date_to and date_to >= today else date_to,
                        sources=sorted(set(p.sources)), countries=codes,
                        groups=[g for g in p.groups if g in GROUP_KEYS]),
        wants_votes=p.wants_votes,
        interpretation=described(p.interpretation),
        parser="model",
        group_by=p.group_by,
        unresolved_countries=unresolved,
        off_topic=p.off_topic,
    )
    plan.named_countries = not_filtered(countries_named(question, countries), plan.filters)
    return plan, usage


def plan_json(plan: QueryPlan) -> str:
    return json.dumps(plan.to_dict(), default=str)
