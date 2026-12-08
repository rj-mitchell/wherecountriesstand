"""Turn ranked records and votes into numbered, citable sources.

Each source's title tells the model who spoke and in what capacity, using only facts from the record and the
reference data: the speaker as printed, the country's UN name on the day, the groups it belonged to, whether the
statement was made on behalf of a group, the language spoken and the meeting.

A long statement can be sent as an excerpt (decision 32; ``[answer] source_excerpt_words``, 0 as it ships: every
statement whole): the passage the search matched and the text before and after it. The excerpt is a run of the
statement's own citable blocks, so its text is the record's word for word; the title says it is an excerpt, and the
address is still the whole statement's.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date
from typing import Any

from wts_core.ports import Document

from wcs.rank.evidence import GROUP_LABELS, evidence_group
from wcs.reference.roles import ROLE_LABEL
from wcs.sources.speech import untie

_SENTENCE = re.compile(r"(?<=[.!?])\s+(?=[A-Z\"“(])")
BLOCK_WORDS = 70
TITLE_GROUPS = ("p5", "council_elected", "council_guest", "eu", "nato", "au", "au_suspended", "oic", "nam", "g77",
                "sids", "ldc", "income:low", "income:lower_middle", "income:upper_middle", "income:high")
STATUS_LABEL = {"observer_state": "a non-member observer State of the United Nations (it does not vote in the "
                                  "General Assembly)"}
VOTE_LABEL = {"Y": "In favour", "N": "Against", "A": "Abstaining", "X": "Not voting"}
# the Security Council's records say a member that took no part "did not participate in the voting" (decision 30)
COUNCIL_VOTE_LABEL = {**VOTE_LABEL, "X": "Did not participate in the voting"}


@dataclass
class Source:
    n: int                      # 1-based number shown as [Source n]
    kind: str                   # "record" | "vote"
    title: str
    url: str
    blocks: list[str]           # citable text, verbatim from the record
    meta: dict[str, Any] = field(default_factory=dict)

    def document(self) -> Document:
        """This source as the model is given it: its address, its title and its citable passages."""
        return Document(number=self.n, title=self.title, source=self.url, passages=tuple(self.blocks))

    def card(self) -> dict[str, Any]:
        return {"n": self.n, "kind": self.kind, "title": self.title, "url": self.url, **self.meta}


def fmt_date(iso: str | date) -> str:
    d = date.fromisoformat(iso) if isinstance(iso, str) else iso
    return f"{d.day} {d.strftime('%B %Y')}"


def blocks_for(text: str, words: int = BLOCK_WORDS) -> list[str]:
    """Paragraphs, with long ones split into runs of whole sentences, so a citation points at a few sentences."""
    out: list[str] = []
    for para in [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]:
        if len(para.split()) <= words:
            out.append(" ".join(para.split()))
            continue
        buf: list[str] = []
        n = 0
        for sent in _SENTENCE.split(para):
            buf.append(" ".join(sent.split()))
            n += len(sent.split())
            if n >= words:
                out.append(" ".join(buf))
                buf, n = [], 0
        if buf:
            out.append(" ".join(buf))
    return out or [text]


def excerpt_span(blocks: list[str], passage: str | None, words: int) -> tuple[int, int] | None:
    """Which of a long statement's citable blocks to send (decision 32): ``(first, end)``, for ``blocks[first:end]``,
    or None to send them all. ``passage`` is the passage the search matched, as the index holds it; ``words`` the
    most an excerpt may hold (0: no excerpts).

    The excerpt starts as the blocks the matched passage lies in. It then grows by one block at a time, the next
    after and the next before in turn, for as long as it stays within ``words``; a side stops at the first block that
    does not fit, or at the end of the statement. So it is always a single run of the statement, in order, and never
    less than the matched passage. A statement of ``words`` or fewer is sent whole, and so is one the matched passage
    cannot be found in (no passage was given, or the index is behind the store): never a guess at which part."""
    sizes = [len(b.split()) for b in blocks]
    if words <= 0 or sum(sizes) <= words:
        return None
    # blocks_for keeps every word in order, so the blocks joined by spaces are the text with its spacing evened out,
    # and so is a passage from the index (wcs.index.build.chunk_text)
    text, wanted = " ".join(blocks), " ".join((passage or "").split())
    at = text.find(wanted) if wanted else -1
    if at < 0:
        return None
    starts = [0]
    for b in blocks[:-1]:
        starts.append(starts[-1] + len(b) + 1)
    first = max(i for i, start in enumerate(starts) if start <= at)
    end = max(i for i, start in enumerate(starts) if start < at + len(wanted)) + 1
    total = sum(sizes[first:end])
    after = before = True
    while after or before:
        after = after and end < len(blocks) and total + sizes[end] <= words
        if after:
            total += sizes[end]
            end += 1
        before = before and first > 0 and total + sizes[first - 1] <= words
        if before:
            first -= 1
            total += sizes[first]
    return first, end


def groups_label(r: dict[str, Any]) -> str | None:
    """The groups that may explain a country's position, in plain words."""
    groups = set(r.get("groups") or [])
    names = [GROUP_LABELS[g] for g in TITLE_GROUPS if g in groups]
    region = next((GROUP_LABELS[g] for g in sorted(groups) if g.startswith("region:")), None)
    if region:
        names.insert(0, region)
    return "; ".join(names) or None


def speaker_label(r: dict[str, Any]) -> str:
    """e.g. 'Mr. Delattre (France) (spoke in French), representative; France: European States; Permanent members of
    the Security Council; European Union member States; NATO members'."""
    who = r.get("speaker_name") or "Unnamed speaker"
    kind = r.get("entity_kind")
    if kind == "chair":
        head = f"{who}, the President of the Security Council, speaking for the Council" if r.get("on_behalf_of") \
            else f"{who}, presiding"
        return head
    country = r.get("country_name") or r.get("country_label") or "unknown"
    lang = f" (spoke in {r['language']})" if r.get("language") else ""
    role = ROLE_LABEL.get(r.get("speaker_role") or "")
    post = r.get("speaker_post")
    label = f"{who} ({country}){lang}"
    if post:
        label += f", {post}"
    elif role:
        label += f", {role}"
    if r.get("on_behalf_of"):
        label += f", speaking on behalf of the {r['on_behalf_of']}"
    groups = groups_label(r)
    if kind in STATUS_LABEL:  # the UN's own status (docs/DECISIONS.md, 6): an observer State does not vote
        groups = "; ".join(x for x in (STATUS_LABEL[kind], groups) if x)
    if groups and kind not in ("organisation", "un"):
        label += f"; {country}: {groups}"
    return label


def when_label(r: dict[str, Any]) -> str:
    if r.get("date_precision") == "session":
        return f"{r['meeting']} ({r['year']})"
    return f"{r['body']}, {r['meeting']}, {fmt_date(r['date'])}"


# Texts published before the official record (the General Debate's records come about a year later).
TEXT_SOURCE_NOTES = {
    "delegation": "text issued by the delegation, as prepared for delivery; not yet the official record",
    "transcript": "AI transcript of the UN's English interpretation, not yet the official record; may contain errors",
    "annex": "a statement shown as a recorded video: the text is printed in an annex to the official record, as "
             "provided by the delegation",
    "corpus": "text from the UN General Debate Corpus, not yet the official record: for recent sessions it is the "
              "delegation's own text or a transcript of the interpretation",
}


def record_source(n: int, r: dict[str, Any], group_by: str = "region", excerpt_words: int = 0) -> Source:
    """A statement as a numbered source. ``excerpt_words``: the most words of a long statement to send (decision
    32; 0, as it ships: all of it). The card keeps the whole text either way, for the reader."""
    notes = []
    if r.get("language"):
        notes.append(f"English translation from {r['language']} provided by the delegation"
                     if r.get("text_source") == "annex" else f"English text is the UN's translation from {r['language']}")
    if r.get("ocr"):
        notes.append("text recognised from a scanned record and may contain errors")
    if r.get("text_source") in TEXT_SOURCE_NOTES:
        notes.append(TEXT_SOURCE_NOTES[r["text_source"]])
    # an explanation of vote the record ties to a vote (decision 31), said so in its title (decision 57)
    explained = [x for x in (r.get("explains") or "").split("|") if x]
    if r.get("eov") in ("before", "after") and explained:
        notes.append(f"an explanation of vote, {r['eov']} the vote on {' and '.join(explained)}")
    # a record stored before ligatures were written as letters is sent, checked and shown with them as letters too
    r = {**r, "text": untie(r["text"]), "excerpt": untie(r["excerpt"]) if r.get("excerpt") else r.get("excerpt")}
    blocks = blocks_for(r["text"])
    span = excerpt_span(blocks, r.get("excerpt"), excerpt_words)
    excerpted = None
    if span:
        whole = sum(len(b.split()) for b in blocks)
        blocks = blocks[span[0]:span[1]]
        excerpted = {"words": sum(len(b.split()) for b in blocks), "of": whole}
        notes.append("an excerpt of a longer statement: the passage the search matched and the text around it, "
                     f"{excerpted['words']:,} of the statement's {whole:,} words; the rest is not given here")
    ref = r.get("symbol")
    title = " — ".join(x for x in (speaker_label(r), when_label(r), ref, r.get("agenda"),
                                   "; ".join(notes) if notes else None) if x)
    group = evidence_group(r, group_by)
    meta = {
        "record_id": r["record_id"],
        "date": r["date"],
        "date_precision": r.get("date_precision"),
        "body": r.get("body"),
        "meeting": r.get("meeting"),
        "symbol": r.get("symbol"),
        "agenda": r.get("agenda"),
        "heading": r.get("heading"),
        "speaker_name": r.get("speaker_name"),
        "country_code": r.get("country_code"),
        "country_name": r.get("country_name"),
        "entity_kind": r.get("entity_kind"),
        "on_behalf_of": r.get("on_behalf_of"),
        "language": r.get("language"),
        "ocr": r.get("ocr"),
        "text_source": r.get("text_source"),
        "group": GROUP_LABELS.get(group, "Other"),
        "text": r["text"],
        "ranking": r.get("ranking"),
    }
    if excerpted:  # only on a source sent in part, so that every other card is as it was
        meta["excerpted"] = excerpted
    return Source(n, "record", title, r["url"], blocks, meta)


VOTE_WORDS = {"Y": "in favour", "N": "against", "A": "abstained", "X": "did not vote"}


def council_vote_source(n: int, v: dict[str, Any], speakers: list[str] | None = None) -> Source:
    """A Security Council vote (decision 30): a resolution adopted, or a draft not adopted, with the record's own
    words for the result, the permanent members whose negative vote defeated a vetoed draft, and each member's vote
    where the record gives it."""
    adopted = v.get("outcome") == "adopted"
    what = "resolution" if adopted else (v.get("what") or "draft resolution")
    symbol = v["resolution"]
    status = "adopted" if adopted else "not adopted"
    title = f"Security Council vote on {what} {symbol} ({status}) — {fmt_date(v['date'])} — {v.get('title') or ''}"
    totals = (f"{v.get('total_yes') or 0} in favour, {v.get('total_no') or 0} against, "
              f"{v.get('total_abstentions') or 0} abstaining")
    if adopted and v.get("modality") == "Without Vote":
        blocks = [f"Resolution {symbol} was adopted by the Security Council without a vote on {fmt_date(v['date'])}."]
    elif adopted:
        blocks = [f"Resolution {symbol} was adopted by the Security Council on {fmt_date(v['date'])} by a vote of "
                  f"{totals}."]
    elif v.get("result"):
        blocks = [f"The {what} {symbol} was put to the vote in the Security Council on {fmt_date(v['date'])}. The "
                  f"record of the meeting: “{v['result']}”"]
    else:
        blocks = [f"The {what} {symbol} was not adopted by the Security Council on {fmt_date(v['date'])}, owing to "
                  "the negative vote of a permanent member of the Council (the UN Library's list of vetoes)."]
    if v.get("vetoed_by"):
        blocks.append(f"Permanent members voting against: {', '.join(v['vetoed_by'])}.")
    if v.get("agenda_title"):
        blocks.append(f"Agenda item: {v['agenda_title']}")
    for code in ("Y", "N", "A", "X"):
        names = (v.get("votes") or {}).get(code) or []
        if names:
            blocks.append(f"{COUNCIL_VOTE_LABEL[code]} ({len(names)}): {', '.join(names)}.")
    if speakers and v.get("votes"):
        how = {name: VOTE_WORDS[code] if code != "X" else "did not participate in the voting"
               for code, names in v["votes"].items() for name in names if code in VOTE_WORDS}
        listed = [f"{name}: {how[name]}" for name in speakers if name in how]
        if listed:
            blocks.append("How the members whose statements are among the sources voted: " + "; ".join(listed) + ".")
    name = f"Resolution {symbol}" if adopted else f"{what[0].upper()}{what[1:]} {symbol}, not adopted"
    meta = {"resolution": symbol, "date": v["date"], "title": v.get("title"), "meeting": v.get("meeting"),
            "body": "Security Council", "vote_name": name,
            "totals": {"yes": v.get("total_yes"), "no": v.get("total_no"), "abstain": v.get("total_abstentions"),
                       "non_voting": v.get("total_non_voting")},
            "group": "Votes"}
    return Source(n, "vote", title, v.get("url") or "", blocks, meta)


def vote_source(n: int, v: dict[str, Any], speakers: list[str] | None = None) -> Source:
    """A General Assembly recorded vote: what was voted on, the totals, and how each country voted. ``speakers``:
    the countries whose statements are among the sources, whose votes are also listed on their own (found in
    real briefings: picking one country out of a list of 140 names goes wrong). A Security Council vote is made by
    ``council_vote_source``."""
    if v.get("body") == "Security Council":
        return council_vote_source(n, v, speakers)
    totals = f"{v['total_yes']} in favour, {v['total_no']} against, {v['total_abstentions']} abstaining"
    title = (f"General Assembly recorded vote on resolution {v['resolution']} — {fmt_date(v['date'])} — "
             f"{v['title']}")
    blocks = [f"Resolution {v['resolution']} was adopted on {fmt_date(v['date'])} by a recorded vote of {totals}"
              + (f", with {v['total_non_voting']} not voting" if v.get("total_non_voting") else "") + "."]
    if v.get("agenda_title"):
        blocks.append(f"Agenda item: {v['agenda_title']}")
    for code in ("Y", "N", "A", "X"):
        names = v["votes"].get(code) or []
        if names:
            blocks.append(f"{VOTE_LABEL[code]} ({len(names)}): {', '.join(names)}.")
    if speakers:
        how = {name: VOTE_WORDS[code] for code, names in v["votes"].items() for name in names if code in VOTE_WORDS}
        listed = [f"{name}: {how.get(name, 'not recorded (not a Member State then, or absent)')}" for name in speakers]
        blocks.append(f"How the countries whose statements are among the sources voted: {'; '.join(listed)}.")
    meta = {"resolution": v["resolution"], "date": v["date"], "title": v["title"], "meeting": v.get("meeting"),
            "totals": {"yes": v["total_yes"], "no": v["total_no"], "abstain": v["total_abstentions"],
                       "non_voting": v.get("total_non_voting")},
            "group": "Votes"}
    return Source(n, "vote", title, v["url"], blocks, meta)


def build_sources(records: list[dict[str, Any]], votes: list[dict[str, Any]] | None = None,
                  group_by: str = "region", excerpt_words: int = 0) -> list[Source]:
    out = [record_source(i, r, group_by, excerpt_words) for i, r in enumerate(records, 1)]
    speakers = list(dict.fromkeys(r["country_name"] for r in records if r.get("country_code") and r.get("country_name")
                                  and not r.get("on_behalf_of")))
    out += [vote_source(len(out) + i, v, speakers) for i, v in enumerate(votes or [], 1)]
    return out
