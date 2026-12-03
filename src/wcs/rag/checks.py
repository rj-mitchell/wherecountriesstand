"""The checks every briefing passes through before a reader sees it, with this site's own words and rules.

The checks themselves are the Where They Stand sites' shared ones (wts-core, ``wts_core.checks``): every citation
is looked up in its source, a sentence with no citation is marked as a point to check, a quotation is looked for
word for word, American spellings in the site's own words are made British, and judgemental words in the site's own
voice are highlighted (never hidden, and never inside a quotation). What is this site's own is passed in here:

* the words a "no records" answer opens with (``rag/prompts.py`` tells the model to use them);
* the judgemental words: the family's common list, and this site's labels for governments and blocs
  (docs/DECISIONS.md, 7): "regime" (say "government"), "rogue state", "puppet", and "the West" as a bloc, which is
  matched with its capital letter so "the west of the country" is not marked;
* what counts as a note about the evidence, which is not a claim to check. This site has the wider of the family's
  two forms, as it always has: a sentence saying something "was supplied" or "were retrieved" counts as one; and a
  sentence that says only what kind of text a source is ("The text is as prepared for delivery, not the official
  record.") counts as one too;
* curly quotation marks: this site shows its briefings with them, put in last, once the checks have read the text
  as the model wrote it.

What a reader is shown passes one more, shared step (``shown``): the display rule for quotations, wts-core's
``quotes_beside``. A quotation the verifier found word for word in the source cited straight after it is shown as
that source's quotation, never as text with no source; the checks and the counts are unchanged.
"""

from __future__ import annotations

import re
from typing import Any

from wts_core.checks import (
    COMMON_HONORIFICS,
    COMMON_LOADED_WORDS,
    EVIDENCE_NOTES_WIDE,
    LoadedWords,
    Verifier,
    check_briefing,
    curl_events,
    quotes_beside,
)
from wts_core.events import Answer, Event

from wcs.rag.prompts import NO_RECORDS

# "Regime" is the UN's own word for a set of rules ("the Mali sanctions regime", "the non-proliferation regime"),
# which is no label for a government: after these words it is not marked. Found in the audit run of
# 2 December 2026, where "extending the Mali sanctions regime" was marked twice.
RULES_REGIME = ("sanctions", "sanction", "non-proliferation", "nonproliferation", "verification", "inspection",
                "safeguards", "monitoring", "disarmament", "arms control", "legal", "treaty", "ceasefire", "visa",
                "trade", "customs", "reporting", "compliance", "liability", "protection")
# "The West" as a bloc, only with its capital letter, and not as part of a place's name ("the West Bank", found twice
# in the same audit run, "West Africa").
WEST_PLACES = ("Bank", "Africa", "African", "Indies", "Asia", "Asian", "Coast", "Balkans", "Pacific", "Papua",
               "Sahara", "Midlands", "End")
LOADED_WORDS = LoadedWords(re.compile(
    rf"\b({COMMON_LOADED_WORDS}|"
    + "".join(f"(?<!{re.escape(w)} )" for w in RULES_REGIME) + r"regimes?|"
    r"rogue state|rogue states|puppet government|puppet governments|puppet state|puppet states)\b"
    r"|\b(?-i:the West)\b(?!\s+(?-i:" + "|".join(WEST_PLACES) + r")\b)", re.IGNORECASE))

# A sentence that says only what kind of text a source is, in the words its label gives the model (``rag/sources.py``,
# decision 12: "as prepared for delivery; not yet the official record", "AI transcript"), is a note about the
# evidence, as the wide rule's notes are. An outside review of 3 December 2026 found "The text is as prepared for
# delivery, not the official record." marked as a point to check, after a quotation from a delegation's text. The
# sentence must be about the text alone: one that names what anyone said is still a claim.
SOURCE_STATUS_NOTE = (r"^\W*(?:the|this|that|its|these|those|both|their)\s+(?:\w+\s+){0,2}?(?:texts?|statements?|"
                      r"speech(?:es)?|versions?|records?|sources?)\b[^.;:!?]{0,40}?\b(?:is|are|was|were)\b"
                      r"[^.;:!?]{0,40}?\b(?:as prepared for delivery|not (?:yet )?(?:the|an|part of the) official record|"
                      r"an? (?:AI )?transcript)\b[^.;:!?]{0,60}[.;]?\s*$")
EVIDENCE_NOTES = re.compile(f"{SOURCE_STATUS_NOTE}|{EVIDENCE_NOTES_WIDE.pattern}", EVIDENCE_NOTES_WIDE.flags)

VERIFIER = Verifier(no_records=NO_RECORDS, evidence_notes=EVIDENCE_NOTES, honorifics=COMMON_HONORIFICS)


def checked(blocks: list[dict[str, Any]], sources: list[Any]) -> Answer:
    """The model's finished blocks as the briefing a reader is sent: every check, in the family's one order
    (citations, openers about the records dropped, spelling, judgemental words, quotations), then curly quotes."""
    return check_briefing(blocks, sources, VERIFIER, LOADED_WORDS, curled=True)


def rechecked(events: list[Event]) -> list[Event]:
    """A saved or cached briefing as shown today: its points to check and its judgemental-word marks judged again
    by the current rules, so a mark since found to be wrong is not shown. Nothing is ever newly flagged, and a
    briefing written under today's rules is left as it is. Its text is read with straight quotes, as the checks
    first read it, and comes back as it was saved; then its quotes are curled, as a new briefing's are, for one
    saved before they were."""
    return curl_events([{**e, "answer": LOADED_WORDS.still_loaded(VERIFIER.recheck(e["answer"], curled=True))}
                        if e.get("type") == "final" and isinstance(e.get("answer"), dict) else e for e in events])


def shown(events: list[Event]) -> list[Event]:
    """Events as a reader is shown them: each final event's answer through the display rule for quotations
    (``quotes_beside``), so that a quotation found word for word in the source cited beside it is never shown as text
    with no source. Only what is sent changes: saved and cached copies keep the verifier's own segments, and every
    count is the verifier's. The family's account is ``family/BRIEFINGS.md`` in the charity's repository."""
    return [{**e, "answer": quotes_beside(e["answer"])}
            if e.get("type") == "final" and isinstance(e.get("answer"), dict) else e for e in events]
