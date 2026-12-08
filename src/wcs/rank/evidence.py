"""Choose a balanced evidence set for synthesis, and summarise it.

A briefing that says "permanent members argued X, African States Y, small island States Z" needs evidence from each
of those groups, not the twelve highest-scoring speeches (which are often six speeches by one country). Selection is
deterministic:

1. drop candidates far weaker than the best match (``min_relevance_ratio``);
2. cap contributions per speaker and per country (``max_per_speaker``, ``max_per_country``);
3. take the best remaining record from each group in turn (groups ordered by their best score), then fill any
   remaining places by score.

Before the groups take turns, a State the question names (``named``) that has spoken on the subject is given its
best records, ``named_each`` of them, if they clear the same relevance floor (docs/DECISIONS.md, 21); then each
permanent member of the Security Council the question does not name (``reserved``) its best one, on the same terms,
when the question leaves its speakers open (docs/DECISIONS.md, 57). They take places within the same number, so the
turns that would have come last are the ones that make way.

So is a group the question restricts speakers to, where the group itself speaks (``voices``: "What is the EU's line
on Gaza?"): its own statements, made on its behalf, are taken first, ``voice_each`` of them, and are held to that
number rather than to the cap of two a country (docs/DECISIONS.md, 39). The audit run of 2 December 2026 found such
briefings with exactly two of the group's own statements among 24, the rest its members' national ones.

How records are grouped (``group_by``):

* ``region`` (default): the country's geographic region (UN M49); group statements form their own group, and
  organisations, UN officials and the presiding chair theirs;
* ``council``: at a Security Council meeting, permanent members, elected members and invited countries;
* ``bloc``: the European Union, NATO, the African Union, small island developing States and least developed
  countries, each country counted in the first of these it belongs to, others by region.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from typing import Any

from wts_core.checks import round_robin

from wcs.rank.composite import Scored

GROUP_LABELS = {
    "region:africa": "African States",
    "region:americas": "States of the Americas",
    "region:asia": "Asian States",
    "region:europe": "European States",
    "region:oceania": "States of Oceania",
    "p5": "Permanent members of the Security Council",
    "council_elected": "Elected members of the Security Council",
    "council_guest": "Invited non-members of the Security Council",
    "eu": "European Union member States",
    "nato": "NATO members",
    "au": "African Union member States",
    "oic": "Organisation of Islamic Cooperation member States",
    "nam": "Non-Aligned Movement members",
    "g77": "Group of 77 members",
    "ungroup:african": "African Group (UN regional group)",
    "ungroup:asia_pacific": "Asia-Pacific Group (UN regional group)",
    "ungroup:eastern_european": "Eastern European Group (UN regional group)",
    "ungroup:latin_american_caribbean": "Latin American and Caribbean Group (UN regional group)",
    "ungroup:western_european_other": "Western European and other States (UN regional group)",
    "income:low": "Low-income economy (World Bank, that year)",
    "income:lower_middle": "Lower-middle-income economy (World Bank, that year)",
    "income:upper_middle": "Upper-middle-income economy (World Bank, that year)",
    "income:middle": "Middle-income economies (World Bank)",
    "income:high": "High-income economy (World Bank, that year)",
    "au_suspended": "suspended from the African Union's activities on this date",
    "sids": "Small island developing States",
    "ldc": "Least developed countries",
    "group_statement": "Statements on behalf of groups",
    "organisation": "Organisations and other speakers",
    "un": "UN officials",
    "chair": "The presiding chair",
    "other": "Other",
}
# the smaller and more specific blocs first: most members of the Organisation of Islamic Cooperation and nearly all
# of the African Union are also in the Group of 77 and the Non-Aligned Movement
BLOC_ORDER = ("eu", "nato", "au", "oic", "sids", "ldc", "nam", "g77")
GROUP_BY = ("region", "council", "bloc")


# Who speaks for a group key the question may restrict speakers to: words found in the name of the group a statement
# was made on behalf of (``on_behalf_of``, as wcs.sources.speech.canonical_group gives it, or as the record wrote it).
GROUP_VOICES: dict[str, tuple[str, ...]] = {
    "eu": ("european union",),
    "au": ("african union",),
    "nam": ("non-aligned",),
    "oic": ("islamic cooperation", "islamic conference"),
    "g77": ("group of 77", "group of seventy-seven"),
    "sids": ("small island",),
    "ldc": ("least developed",),
    "lldc": ("landlocked",),
    "ungroup:african": ("group of african states", "african group"),
    "ungroup:asia_pacific": ("asia-pacific",),
    "ungroup:eastern_european": ("eastern european",),
    "ungroup:latin_american_caribbean": ("latin american and caribbean",),
    "ungroup:western_european_other": ("western european and other",),
}
# names that hold those words but are not the group speaking ("the African Union Commission" is an organisation)
NOT_A_VOICE = ("commission",)


def voice_of(rec: dict[str, Any], voices: Sequence[str]) -> str | None:
    """Which of ``voices`` (group keys) a record was made on behalf of, if any."""
    behalf = (rec.get("on_behalf_of") or "").lower()
    if not behalf or any(w in behalf for w in NOT_A_VOICE):
        return None
    for key in voices:
        if any(w in behalf for w in GROUP_VOICES.get(key, ())):
            return key
    return None


def evidence_group(rec: dict[str, Any], group_by: str = "region") -> str:
    """Group key for a record (as returned by the engine, or a passage row)."""
    if rec.get("on_behalf_of") or rec.get("group_statement"):
        return "group_statement"
    kind = rec.get("entity_kind")
    if kind in ("organisation", "un", "chair"):
        return kind
    groups = set(rec.get("groups") or [])
    if group_by == "council":
        for g in ("p5", "council_elected", "council_guest"):
            if g in groups:
                return g
    if group_by == "bloc":
        for g in BLOC_ORDER:
            if g in groups:
                return g
    for g in sorted(groups):
        if g.startswith("region:"):
            return g
    return "other"


def own_statement_of(rec: dict[str, Any]) -> str | None:
    """The State whose own statement a record is: none for a statement on behalf of a group."""
    if rec.get("on_behalf_of") or rec.get("group_statement"):
        return None
    return rec.get("country_code")


def select_evidence(scored: list[Scored], k: int, *, group_by: str = "region", max_per_speaker: int = 2,
                    max_per_country: int = 2, min_relevance_ratio: float = 0.25, named: Sequence[str] = (),
                    named_each: int = 1, voices: Sequence[str] = (), voice_each: int = 0,
                    reserved: Sequence[Sequence[str]] = ()) -> list[Scored]:
    """The balanced set: the turn-taking between groups is the Where They Stand sites' shared one (wts-core,
    ``wts_core.checks.round_robin``, whose ``seeds`` are taken first); the relevance floor, the grouping, the
    caps, the States named in the question and the groups whose own statements it asks for are this site's."""
    if not scored:
        return []
    best_rel = max(s.relevance for s in scored)
    pool = [s for s in scored if s.relevance >= best_rel * min_relevance_ratio]  # already in score order
    seeds: list[Scored] = []
    for code in named:
        seeds += [s for s in pool if own_statement_of(s.candidate.data) == code][:named_each]
    # then one statement for each seat ``reserved`` holds (the permanent members, docs/DECISIONS.md, 57), its codes
    # as the evidence carries them, if it clears the same floor
    for codes in reserved:
        seeds += [s for s in pool if own_statement_of(s.candidate.data) in codes and s not in seeds][:1]
    voices = list(voices) if voice_each > 0 else []
    for key in voices:
        seeds += [s for s in pool if voice_of(s.candidate.data, voices) == key][:voice_each]

    def voice(s: Scored) -> str | None:
        return voice_of(s.candidate.data, voices) if voices else None

    # a group's own statement is held to its group's number (voice_each), not to its speaker's or to the cap of a
    # country: each is counted on its own there
    def who(s: Scored) -> str:
        d = s.candidate.data
        if voice(s):
            return "record|" + s.candidate.record_id
        return f"{d.get('country_code') or d.get('country_name')}|{d.get('speaker_name')}"

    def country(s: Scored) -> str:
        d = s.candidate.data
        if voice(s):
            return "record|" + s.candidate.record_id
        return d.get("on_behalf_of") or d.get("country_code") or d.get("country_name") or s.candidate.record_id

    def group_voice(s: Scored) -> str:
        return voice(s) or "record|" + s.candidate.record_id

    caps = [(who, max_per_speaker), (country, max_per_country)]
    if voices:
        caps.append((group_voice, voice_each))
    return round_robin(pool, k, group_of=lambda s: evidence_group(s.candidate.data, group_by),
                       key_of=lambda s: s.candidate.record_id, score_of=lambda s: s.score,
                       caps=caps, seeds=seeds[:k])


def evidence_summary(records: list[dict[str, Any]], group_by: str = "region",
                     named: dict[str, str] | None = None) -> dict[str, Any]:
    """Deterministic description of the evidence base (shown to the reader, not model-written). ``named``: the
    States the question names, code to name, each listed with how many of its own statements are in the
    evidence (none: it has said nothing on the subject that the search found relevant)."""
    groups: Counter[str] = Counter()
    bodies: Counter[str] = Counter()
    countries: set[str] = set()
    meetings: set[str] = set()
    translated = ocr = 0
    dates = []
    for r in records:
        groups[GROUP_LABELS.get(evidence_group(r, group_by), "Other")] += 1
        bodies[r.get("body") or ""] += 1
        countries.add(r.get("on_behalf_of") or r.get("country_code") or r.get("country_name") or r["record_id"])
        meetings.add(r.get("symbol") or r.get("meeting") or r["record_id"])
        translated += bool(r.get("language"))
        ocr += bool(r.get("ocr"))
        dates.append(r["date"])
    return {
        "records": len(records),
        "countries": len(countries),
        "meetings": len(meetings),
        "date_from": min(dates) if dates else None,
        "date_to": max(dates) if dates else None,
        "groups": dict(groups.most_common()),
        "bodies": dict(bodies.most_common()),
        "translated": translated,   # speeches given in another language: the English text is the UN's translation
        "ocr": ocr,                 # speeches from scanned records, which may contain recognition errors
        **({"named": [{"code": code, "name": name,
                       "records": sum(1 for r in records if own_statement_of(r) == code)}
                      for code, name in named.items()]} if named else {}),
    }
