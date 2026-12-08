"""Parse a UN verbatim record (S/PV, A/PV) into its meeting details and speeches.

Works on positioned lines (``pdftext.Line``), so it can be tested without PDFs. Two stages:

1. **Front matter** (the first page, before "The meeting was called to order"): the date, the President and their
   country, the Council members listed, and the agenda.
2. **Speeches**: paragraphs are rebuilt from text boxes and first-line indents; a paragraph that opens with a bold
   name followed only by bracketed notes and a colon ("**Mr. Delattre** (France) (*spoke in French*):") starts a new
   speech. If a record has no bold type at all (a changed template), the wording of the attribution is used instead,
   and the result says so (``Meeting.detection``), so the update job can report it.

Running headers and footers are dropped by their position and their wording; headings inside the record (agenda
items) are kept as the current agenda item, not as speech text. General Assembly records number their items
("Agenda item 8 (continued)", then "General debate") and give heads of State a heading of their own ("Address by Mr.
Petr Pavel, President of the Czech Republic"), which is kept with the speech it introduces (``Speech.heading``).

``PARSER_VERSION`` is stored with every parsed record: when the parser changes, cached PDFs are parsed again.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date
from typing import Any

from wcs.sources.pdftext import Line, two_column_order

# 3: an agenda item or heading wrapped onto a line that starts with a capital ("...Representative of Sierra" /
#    "Leone to the United Nations ...") is kept whole: its lines share a text box
# 4: lines whose pieces the PDF interleaves are read top to bottom; a hyphen ending a line is kept unless the record
#    has the word without it; no space inside a word whose letters are set a little apart (wcs.sources.pdftext)
# 5: "The meeting was called order" (a misprint, A/80/PV.3) starts the meeting as "called to order" does
PARSER_VERSION = 5

MONTHS = {m: i for i, m in enumerate(["January", "February", "March", "April", "May", "June", "July", "August",
                                      "September", "October", "November", "December"], 1)}
DATE = re.compile(r"\b(?:Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday),\s+(\d{1,2})\s+(" +
                  "|".join(MONTHS) + r")\s+(\d{4})")
# (A/80/PV.3 prints "The meeting was called order at 10.05 a.m.": without "to", its first page was lost)
START = re.compile(r"^The meeting (?:was called (?:to )?order|was resumed|was opened|opened|resumed)\b")
END = re.compile(r"^The meeting (?:rose|was adjourned|was suspended and adjourned)\b")
LEADER = re.compile(r"\s*(?:\.\s?){3,}\s*")
# in the members list, two dots can be all that is left before a long name's representative
MEMBER_LEADER = re.compile(r"\s+(?:\.\s?){2,}\s*")
# header and footer lines, wherever they fall: symbols, dates, page and job numbers, barcodes
FURNITURE = re.compile(r"^(?:[SA]/(?:\d+/)?PV\.\d+(?:\s*\(Resumption\s*\d+\))?|\d{2}/\d{2}/\d{4}|\d+/\d+|"
                       r"\d{2}-\d{5}(?:\s*\([A-Z]\))?|\*\d+\*|Provisional|Official Records)$")
PARENS = re.compile(r"\(((?:[^()]|\([^()]*\))*)\)")
# Wording of an attribution, for records without bold type.
FALLBACK_ATTRIBUTION = re.compile(
    r"^(?P<attr>(?:The (?:Acting )?President|The (?:Deputy )?Secretary-General|"
    r"(?:Mr|Mrs|Ms|Miss|Dr|Sir|Dame|Lord|Lady|Baroness|Archbishop|Cardinal|Monsignor|Sheikh|Sheikha|Prince|Princess|"
    r"King|Queen|President|Prime Minister|Minister|Ambassador|Judge|General)\b\.?[^:()]{0,80}?)"
    r"(?:\s*\((?:[^()]|\([^()]*\))*\))*)\s*:\s+")
CAPACITY = re.compile(r"[^.!?]*\bin\s+(?:my|its)\s+(?:national\s+)?capacity\s+as\s+(?:the\s+)?(?:representative|"
                      r"President)\s+of\b[^.!?]*[.!?]|[^.!?]*\bin\s+my\s+national\s+capacity\b[^.!?]*[.!?]", re.I)
RESUME = re.compile(r"[^.!?]*\bresume\s+(?:my\s+)?functions\s+as\s+(?:the\s+)?President\b[^.!?]*[.!?]", re.I)


@dataclass
class Speech:
    attribution: str
    speaker: str             # "Mr. Delattre", "The President"
    label: str | None        # the bracketed country or organisation: "France"
    language_note: str | None
    text: str
    agenda: str | None = None
    heading: str | None = None  # "Address by Mr. Petr Pavel, President of the Czech Republic"
    # a General Assembly record's agenda item: its number as printed ("69", "34 and 35") and its title, kept apart
    # from ``agenda`` (the last heading, which may be a report's or a draft's under the item)
    item: str | None = None
    item_title: str | None = None


@dataclass
class Annex:
    """A statement printed in an annex after the meeting: in sessions held virtually (2020, partly 2021) the
    statements shown as recorded videos are printed there, each under its own heading ("Address by ...")."""
    number: str           # "IV"
    heading: str          # "Address by His Holiness Pope Francis"
    original: str | None  # "[Original: Spanish; English translation provided by the delegation]"
    text: str


@dataclass
class Meeting:
    symbol: str
    meeting_date: date | None = None
    president: str | None = None
    president_country: str | None = None
    members: list[str] = field(default_factory=list)
    agenda: list[str] = field(default_factory=list)
    speeches: list[Speech] = field(default_factory=list)
    briefers: dict[str, str] = field(default_factory=dict)  # surname -> post, from the rule 39 invitations
    detection: str = "bold"  # "bold" or "wording" (records without bold type)
    warnings: list[str] = field(default_factory=list)
    annexes: list[Annex] = field(default_factory=list)  # statements printed after the meeting (read_annexes)


# Front matter

def front_matter(lines: list[Line], m: Meeting) -> None:
    # top to bottom, then left to right; heights rounded so a label and its first entry ("Members:", "Albania")
    # printed on one line sort together
    first = sorted((ln for ln in lines if ln.page == 0), key=lambda ln: (-round(ln.y1 / 3), ln.x0))
    state = None
    pres: list[str] = []
    agenda: list[tuple[str, bool]] = []  # each agenda line, and whether it wraps on from the line before
    last: Line | None = None              # the agenda line before
    pending: list[str] = []
    for ln in first:
        t = ln.text
        if START.match(t):
            break
        if m.meeting_date is None and (d := DATE.search(t)):
            m.meeting_date = date(int(d.group(3)), MONTHS[d.group(2)], int(d.group(1)))
        if t.startswith("President:"):
            state = "president"
            t = t[len("President:"):].strip()
        elif t.startswith("Members:"):
            state = "members"
            t = t[len("Members:"):].strip()
        elif t == "Agenda" or (t.startswith("Agenda") and ln.bold > 0.8 and len(t) < 12):
            state = "agenda"
            continue
        elif ln.size < 9.5 and state == "agenda":
            state = None  # the boxed notice under the agenda
        if not t:
            continue
        if state == "president":
            pres.append(t)
        elif state == "members":
            if MEMBER_LEADER.search(t):
                country = " ".join([*pending, MEMBER_LEADER.split(t)[0].strip()]).strip()
                pending = []
                if country:
                    m.members.append(country)
            elif not t.startswith(("Mr", "Ms", "Mrs", "Miss", "Dr", "Sir", "Dame")):
                pending.append(t)  # a long name wrapped onto the next line ("United Kingdom of Great Britain and")
        elif state == "agenda" and ln.size >= 9.5 and not FURNITURE.match(t):
            # an item's lines share a text box and sit a line apart; the next item has a box of its own
            wraps = last is not None and ln.box == last.box and 0 < last.y1 - ln.y1 <= 1.6 * ln.size
            agenda.append((t, wraps))
            last = ln
    if pres:
        joined = " ".join(pres)
        m.president = LEADER.split(joined)[0].strip() or None
        found = [p for p in PARENS.findall(joined)]
        m.president_country = " ".join(found[0].split()) if found else None
    m.agenda = join_agenda(agenda)


def join_agenda(lines: list[tuple[str, bool]]) -> list[str]:
    """Agenda lines as items: a line that continues the one before (wrapped in the same text box, a lower-case
    start, or the line before ending in "of" or "the") joins it."""
    items: list[str] = []
    for t, wraps in lines:
        if items and (wraps or t[:1].islower() or items[-1].endswith((",", "and", "of", "the", "-"))):
            items[-1] = f"{items[-1]} {t}"
        else:
            items.append(t)
    return [re.sub(r"\s*\(continued\)$", "", i).strip() for i in items if i.strip()]


# Body

@dataclass
class Para:
    lines: list[Line]
    # the words of the whole record, for telling a word broken at a line's end from a hyphenated one
    words: Words | None = None

    @property
    def text(self) -> str:
        out = ""
        for ln in self.lines:
            t = ln.text
            if out.endswith("-") and not out.endswith(" -"):
                out = out + t if (self.words or Words()).hyphenated(out, t) else out[:-1] + t
            else:
                out = f"{out} {t}" if out else t
        return out

    @property
    def bold_prefix(self) -> str:
        return self.lines[0].bold_prefix

    @property
    def heading(self) -> bool:
        """A heading inside the record (an agenda item): bold (a "(continued)" may be in italics), short, no
        attribution colon."""
        return self.bold and ":" not in self.text and len(self.text) < 300

    @property
    def bold(self) -> bool:
        """Set in bold throughout (a "(continued)" may be in italics)."""
        return all(ln.bold > 0.9 or (ln.bold >= 0.5 and ln.bold + ln.italic >= 0.9) for ln in self.lines)


_WORD_EDGE = ".,;:!?()[]“”‘’\"'"
# the end of a word broken after its first syllables ("oppres-sion", "demon-strations")
_WORD_END = re.compile(r"[a-z]{0,4}(?:tions?|sions?|ments?|ness|ity|ities|ences?|ances?|isms?|ous|ive|ible|able|"
                       r"ally|ings?)")


class Words:
    """The words of a record, to read a hyphen at the end of a line.

    The UN's records break a line at a hyphen far more often than inside a word: in 14 records of 1994 to 2026, 90
    words broken at a line's end were found hyphenated elsewhere in the same record ("so-called", "long-overdue",
    "Under-Secretary-General") and 2 unbroken ("oppression"). So the hyphen is kept, unless the word is found without
    it elsewhere in the record and never with it, or the two pieces are the start and end of a word ("oppres-sion",
    "demon-strations"), neither found as a word of its own in the record."""

    def __init__(self, lines: list[Line] | None = None):
        from collections import Counter

        self.count: Counter[str] = Counter()
        broken = False
        for ln in lines or []:
            # not the pieces of a word broken at the end of a line
            words = ln.text.split()[1 if broken else 0:]
            broken = ln.text.endswith("-")
            if broken:
                words = words[:-1]
            self.count.update(w.strip(_WORD_EDGE).lower() for w in words)

    def hyphenated(self, before: str, after: str) -> bool:
        """Whether the hyphen ending ``before`` (a line) belongs to the word it breaks, continued by ``after``."""
        head = before.split()[-1][:-1].strip(_WORD_EDGE)
        tail = after.split()[0].strip(_WORD_EDGE) if after.split() else ""
        if not head or not tail:
            return True
        joined, kept = (head + tail).lower(), f"{head}-{tail}".lower()
        if self.count[kept]:
            return True
        if self.count[joined]:
            return False
        return not (_WORD_END.fullmatch(tail) and not self.count[tail.lower()] and not self.count[head.lower()])


def body_lines(lines: list[Line]) -> list[Line]:
    start = next((i for i, ln in enumerate(lines) if ln.zone == "body" and START.match(ln.text)), None)
    if start is None:
        start = next((i for i, ln in enumerate(lines) if ln.page >= 1), len(lines)) - 1
    out = []
    for ln in lines[start + 1:]:
        if END.match(ln.text):
            break
        if ln.zone != "body" or FURNITURE.match(ln.text):
            continue
        out.append(ln)
    return out


def paragraphs(lines: list[Line]) -> list[Para]:
    """Rebuild paragraphs. A line starts one when it is indented from its column's left edge (the first line of a
    paragraph is indented in these records), or when it opens a new text box after a finished sentence. Text boxes
    alone are not enough: pdfminer sometimes splits one paragraph over two boxes."""
    from wcs.sources.pdftext import column_edges

    edges = column_edges(lines)

    def indented(ln: Line) -> bool:
        lefts = [e for e in edges[ln.page] if e <= ln.x0 + 1]
        return bool(lefts) and ln.x0 > lefts[-1] + 6 or (not lefts)

    words = Words(lines)
    paras: list[Para] = []
    prev: Line | None = None
    for ln in lines:
        finished = prev is not None and prev.text.rstrip().endswith((".", ":", "?", "!", "”", '"', "’", ")"))
        new = prev is None or indented(ln) or (ln.box != prev.box and finished) or \
            (bool(ln.bold_prefix) and not prev.bold_prefix and finished)
        # a sentence carried over to the next column or page, or past an indented quotation, continues
        carried = prev is not None and not finished and (ln.text[:1].islower() or ln.text[:1].isdigit()) and \
            not ln.bold_prefix
        # a speaker's bold name alone in its text box, with the brackets or colon in the next one
        carried = carried or (prev is not None and prev.bold > 0.9 and ":" not in prev.text and
                              ln.text.startswith(("(", ":")))
        if new and not carried:
            paras.append(Para([ln], words))
        else:
            paras[-1].lines.append(ln)
        prev = ln
    return paras


NAME_PARTICLES = {"de", "da", "das", "do", "dos", "del", "della", "di", "du", "la", "le", "van", "von", "der", "den",
                  "al", "el", "bin", "binti", "ibn", "y", "e", "and", "ter", "zu", "of"}


def attribution_by_font(p: Para) -> tuple[str, str] | None:
    """(attribution, rest) when the paragraph opens with a bold name and bracketed notes before a colon.

    The bold run sometimes breaks inside the name ("**Mr.** Klavinskis"), so up to five more capitalised words may
    follow it before the brackets or the colon."""
    bold = p.bold_prefix.strip().rstrip(":").strip()
    if len(bold) < 2:
        return None
    text = p.text
    if not text.startswith(bold):
        return None
    after = text[len(bold):]
    m = re.match(r"^(?P<more>[^():]{0,60}?)(?P<parens>(?:\s*\((?:[^()]|\([^()]*\))*\))*)\s*:\s*", after)
    if not m:
        return None
    more = m.group("more").split()
    if len(more) > 5 or any(w[:1].islower() and w.lower() not in NAME_PARTICLES for w in more):
        return None
    return (bold + m.group("more") + m.group("parens")).strip(), after[m.end():].strip()


def attribution_by_wording(p: Para) -> tuple[str, str] | None:
    m = FALLBACK_ATTRIBUTION.match(p.text)
    return (m.group("attr").strip(), p.text[m.end():].strip()) if m else None


def split_attr(attr: str) -> tuple[str, str | None, str | None]:
    """"Mr. Delattre (France) (spoke in French)" -> ("Mr. Delattre", "France", "(spoke in French)")."""
    name = attr.split("(", 1)[0].strip()
    label, note = None, None
    for inner in PARENS.findall(attr):
        inner = " ".join(inner.split())
        if re.match(r"(?:spoke in|interpretation from)\b", inner, re.I):
            note = f"({inner})"
        elif label is None:
            label = inner
    return name, label, note


SUBHEADING = re.compile(r"^(?:Address|Statement) by\b")
AGENDA_ITEM = re.compile(r"^Agenda items?\s+\d+(?:\s*(?:,|and|to)\s*\d+)*(?:\s*\(continued\))?\s*", re.I)
HEADING_OPENER = re.compile(r"^(?:Agenda items?\s+\d|Address by\b|Statement by\b)")
CONNECTOR = re.compile(r"(?:\b(?:of|the|and|for|to|on|in|by|at)|[,\-\u2013\u2014])$")
CHAIR_SPEAKER = re.compile(r"^The (?:Acting |Temporary )?President\b")


def join_headings(texts: list[str], boxes: list[int] | None = None) -> list[str]:
    """Consecutive heading paragraphs as headings: a line that continues the one before (a wrapped "Address by ..."
    heading, a lower-case start, a line ending in "of" or "the", or a line in the same text box, given ``boxes``)
    joins it."""
    out: list[str] = []
    boxes = boxes or [-1] * len(texts)
    # headings printed one after another can come back as one paragraph ("General debate Address by Mr. ...")
    split = [(part, b) for t, b in zip(texts, boxes, strict=True)
             for part in re.split(r"\s+(?=Agenda items?\s+\d|Address by\b|Statement by\b)", t)]
    prev_box = None
    for t, box in split:
        t = " ".join(t.split())
        same_box = box >= 0 and box == prev_box
        prev_box = box
        if out and not HEADING_OPENER.match(t) and not AGENDA_ITEM.fullmatch(out[-1]) and (
                same_box or t[:1].islower() or CONNECTOR.search(out[-1]) or SUBHEADING.match(out[-1])):
            out[-1] = f"{out[-1]} {t}"
        else:
            out.append(t)
    return out


def speeches(lines: list[Line], m: Meeting) -> None:
    paras = paragraphs(body_lines(lines))
    any_bold = any(p.bold_prefix for p in paras)
    detect = attribution_by_font if any_bold else attribution_by_wording
    m.detection = "bold" if any_bold else "wording"
    agenda = m.agenda[0] if m.agenda else None
    current: Speech | None = None
    pending: list[str] = []      # heading paragraphs not yet read
    pending_boxes: list[int] = []  # the text box each starts in: a heading's lines indented on their own share one
    subheading: str | None = None  # an "Address by ..." heading, for the next speech that is not the chair's
    item: str | None = None        # "Agenda item 69": its number, and the title printed under it
    item_title: str | None = None
    wants_title = False

    def read_headings() -> None:
        nonlocal agenda, subheading, item, item_title, wants_title
        for h in join_headings(pending, pending_boxes):
            if SUBHEADING.match(h):
                subheading = h
            elif AGENDA_ITEM.match(h):
                number = re.match(r"Agenda items?\s+(\d+(?:\s*(?:,|and|to)\s*\d+)*)", h, re.I)
                item = " ".join(number.group(1).split()) if number else None
                title = AGENDA_ITEM.sub("", h).strip()
                item_title, wants_title = (title or None), not title
                if title:  # "Agenda item 8 (continued)" alone: the title is the next heading
                    agenda = _match_agenda(title, m.agenda) or agenda
            else:
                if wants_title:
                    item_title, wants_title = " ".join(h.split()), False
                agenda = _match_agenda(h, m.agenda) or agenda
        pending.clear()
        pending_boxes.clear()

    for p in paras:
        found = detect(p)
        # an attribution the record forgot to print in bold, straight after the President ("Prime Minister Schoof
        # (Kingdom of the Netherlands):"): accepted by its wording when it names a country or body in brackets
        if found is None and any_bold and current is not None and CHAIR_SPEAKER.match(current.speaker) and \
                (w := attribution_by_wording(p)) and "(" in w[0] and not CHAIR_SPEAKER.match(w[0]):
            found = w
        # a heading's line with a colon in it ("Court of Justice: list of nominations") is still the heading when it is
        # in bold in the heading's text box
        if found is None and (p.heading or (pending_boxes and p.lines[0].box == pending_boxes[-1] and p.bold and
                                            len(p.text) < 300)):
            pending.append(p.text)
            pending_boxes.append(p.lines[0].box)
            continue
        read_headings()
        if found is not None:
            attr, rest = found
            name, label, note = split_attr(attr)
            current = Speech(attr, name, label, note, rest, agenda, item=item, item_title=item_title)
            if subheading and not CHAIR_SPEAKER.match(name):
                current.heading, subheading = subheading, None
            m.speeches.append(current)
        elif current is not None:
            current.text += "\n\n" + p.text
    for sp in m.speeches:
        if sp.speaker.startswith("The President") or sp.speaker.startswith("The Acting President"):
            m.briefers.update(briefers_in(sp.text))
    if not m.speeches:
        m.warnings.append("no speeches found")


# "In accordance with rule 39 ..., I invite the following briefers to participate in this meeting: Ms. Rosemary
# DiCarlo, Under-Secretary-General for Political and Peacebuilding Affairs; and Mr. Bankole Adeoye, Commissioner for
# Political Affairs, Peace and Security of the African Union." or "I invite Mr. X, Special Envoy ..., to participate"
RULE_39 = re.compile(r"rule\s+39\b[^.]*?\binvite\s+(?:the\s+following\s+(?:briefers?|participants?)\s+to\s+"
                     r"participate\s+in\s+(?:this|the)\s+meeting:\s*(?P<list>.+?)\.(?:\s|$)|(?P<one>.+?),?\s+to\s+"
                     r"participate\s+in\s+(?:this|the)\s+meeting)", re.I | re.S)
HONORIFIC = r"(?:Mr|Mrs|Ms|Miss|Dr|Sir|Dame|Lord|Lady|Judge|General|Major General|Lieutenant General|Professor|Prof)"


def briefers_in(text: str) -> dict[str, str]:
    """Surname -> post for the briefers a President invites under rule 39."""
    out: dict[str, str] = {}
    # the full stops of honorifics ("Ms. Rosemary DiCarlo") are not the end of the list
    text = re.sub(r"\b(Mr|Mrs|Ms|Dr|Prof|St|Lt|Gen|Maj|Col|No)\.(?=\s)", lambda m: m.group(1) + "\u00a7", text)
    for m in RULE_39.finditer(text):
        chunk = m.group("list") or m.group("one") or ""
        for item in re.split(r";\s*(?:and\s+)?|\s+and\s+(?=" + HONORIFIC + r"[.\u00a7]?\s)", chunk):
            im = re.match(r"\s*(?:and\s+)?(?:his|her)?\s*(?:Excellency\s+)?(?P<name>" + HONORIFIC +
                          r"[.\u00a7]?\s+[^,]+?),\s*(?P<post>.+?)\s*$", item, re.S)
            if im:
                name = " ".join(im.group("name").replace("\u00a7", ".").split())
                out[name.split()[-1]] = " ".join(im.group("post").split()).rstrip(",;")
    return out


def _match_agenda(heading: str, items: list[str]) -> str | None:
    h = " ".join(heading.split()).lower()
    # items can open with the same words ("Note by the Secretary-General on the election of ..."): the document
    # symbol at the end tells them apart
    symbol = re.search(r"\(([as]/[^()\s]+)\)$", h)
    for item in items:
        if symbol and item.lower().endswith(f"({symbol.group(1)})"):
            return item
    for item in items:
        if item.lower().startswith(h[:40]) or h.startswith(item.lower()[:40]):
            return item
    return " ".join(heading.split()) if len(heading) > 8 else None


def parse(lines: list[Line], symbol: str) -> Meeting:
    # the General Assembly's records of the 1990s print two columns whose lines the PDF interleaves
    if (session := re.match(r"A/(\d+)/PV\.", symbol)) and int(session.group(1)) < 55:
        lines = two_column_order(lines)
    m = Meeting(symbol)
    front_matter(lines, m)
    speeches(lines, m)
    m.annexes = read_annexes(lines)
    if m.meeting_date is None:
        m.warnings.append("no meeting date on the first page")
    return m


ANNEX_MARK = re.compile(r"^(?P<before>.*?)\s*\bAnnex\s+(?P<n>[IVXLC]+|\d{1,3})\s*$")
PAGE_FURNITURE = re.compile(r"[\d/\-\s*()E]+|A/\d+/PV\.\d+")


def read_annexes(lines: list[Line]) -> list[Annex]:
    """The statements printed after "The meeting rose at ...": "Annex I", a bold heading, an optional
    "[Original: ...]" note, then the text, its paragraphs marked by their indent. Page numbers and the document's
    job number are left out. A marker run onto the end of the line before ("Thank you very much! Annex VIII") still
    starts an annex."""
    rose = max((i for i, ln in enumerate(lines) if "meeting rose at" in ln.text), default=None)
    if rose is None:
        return []
    found: list[dict[str, Any]] = []
    for ln in lines[rose + 1:]:
        text = " ".join(ln.text.split())
        if ln.zone != "body" or not text or PAGE_FURNITURE.fullmatch(text):
            continue
        mark = ANNEX_MARK.match(text) if ln.bold > 0 else None
        if mark:
            if mark.group("before") and found:
                found[-1]["body"].append((ln.x0, mark.group("before")))
            found.append({"n": mark.group("n"), "heading": [], "original": None, "body": []})
            continue
        if not found:
            continue
        cur = found[-1]
        if not cur["body"] and cur["original"] is None and ln.bold >= 0.5:
            cur["heading"].append(text)
        elif not cur["body"] and text.startswith("[Original"):
            cur["original"] = text
        elif not cur["body"] and cur["original"] and not cur["original"].endswith("]"):
            cur["original"] += " " + text   # the note runs onto a second line
        else:
            cur["body"].append((ln.x0, text))
    out = []
    for a in found:
        if not a["body"]:
            continue
        left = min(x for x, _ in a["body"])
        paras: list[str] = []
        for x, t in a["body"]:
            if not paras or x > left + 15:   # an indented line starts a paragraph
                paras.append(t)
            else:
                paras[-1] += ("" if paras[-1].endswith("-") else " ") + t
        out.append(Annex(a["n"], " ".join(a["heading"]), a["original"], "\n\n".join(paras)))
    return out


# The President's statements in their national capacity

def split_chair(text: str) -> list[tuple[str, str]]:
    """A presiding speaker's text as [("chair" | "national", text)]: from "in my capacity as the representative of X"
    to "I now resume my functions as President" is the President's own country speaking."""
    parts: list[tuple[str, str]] = []
    pos = 0
    while True:
        m = CAPACITY.search(text, pos)
        if not m:
            break
        start = m.start() + (len(m.group(0)) - len(m.group(0).lstrip()))
        if text[pos:start].strip():
            parts.append(("chair", text[pos:start].strip()))
        r = RESUME.search(text, m.end())
        end = r.start() + (len(r.group(0)) - len(r.group(0).lstrip())) if r else len(text)
        parts.append(("national", text[start:end].strip()))
        pos = end
    if text[pos:].strip():
        parts.append(("chair", text[pos:].strip()))
    return parts or [("chair", text)]


def summary(m: Meeting) -> dict[str, Any]:
    return {"symbol": m.symbol, "date": m.meeting_date.isoformat() if m.meeting_date else None,
            "president": m.president, "president_country": m.president_country, "members": len(m.members),
            "agenda": m.agenda, "speeches": len(m.speeches), "detection": m.detection, "warnings": m.warnings}
