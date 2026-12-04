"""PDF to positioned lines of text, with which characters are bold or italic.

A UN verbatim record prints each speaker's name in bold at the start of a paragraph ("**Mr. Delattre** (France)
(*spoke in French*):"), procedural notes in italics, and a running header and footer on every page. Keeping the font
of each character lets the parser find speakers by their typography, with their wording as a fallback, so a change of
font or a reworded heading does not silently break it.

Uses pdfminer.six (pure Python), which keeps the reading order of two-column pages.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path

# pdfminer warns about every font that lacks a bounding box (common in the UN's PDFs, and harmless)
logging.getLogger("pdfminer").setLevel(logging.ERROR)

# Running headers sit above 90.5% of the page height and footers below 6% (S/PV records 1995-2026 and A/PV
# records). Body text can reach lower still on a full page, so a line there of more than six words is body text, not
# footer. The parser also drops header and footer lines by their wording, in case a layout moves.
HEADER_ZONE = 0.905
FOOTER_ZONE = 0.06
FOOTER_MAX_WORDS = 6
# The UN's PDFs since about 2000 print a space character between words, and space their letters out a little in a
# justified line. pdfminer adds a space of its own wherever two letters are more than a tenth of the font size apart,
# so a letter set a point apart at the end of a justified line split its word ("attenti on", "t he", "conflict
# -related": S/PV.10187, S/PV.10162). In a line that has space characters, a space pdfminer adds is kept only where
# the gap is as wide as a real space, a quarter of the font size or more.
INFERRED_SPACE = 0.25


@dataclass
class Line:
    page: int                # 0-based
    x0: float
    y0: float
    y1: float
    size: float              # largest font size on the line
    text: str
    bold_prefix: str         # the bold characters at the start of the line ("Mr. Delattre ")
    italic: float            # share of characters in italics
    bold: float              # share of characters in bold
    box: int                 # the text box (paragraph-ish block) the line belongs to, numbered through the document
    zone: str                # "header", "footer" or "body"
    x1: float = 0.0


def _font_flags(fontname: str) -> tuple[bool, bool]:
    f = fontname.lower()
    return ("bold" in f or "black" in f or "heavy" in f or "semibold" in f), ("italic" in f or "oblique" in f)


def read_lines(path: Path) -> list[Line]:
    """Every line of text in reading order, page by page."""
    from pdfminer.high_level import extract_pages
    from pdfminer.layout import LAParams, LTChar, LTTextContainer, LTTextLine

    out: list[Line] = []
    box_no = 0
    for page_no, page in enumerate(extract_pages(str(path), laparams=LAParams())):
        height = float(page.height) or 792.0
        for el in page:
            if not isinstance(el, LTTextContainer):
                continue
            box_no += 1
            for line in el:
                if not isinstance(line, LTTextLine):
                    continue
                chars = [c for c in line if isinstance(c, LTChar)]
                text = line_text(list(line))
                if not text or not chars:
                    continue
                flags = [_font_flags(c.fontname) for c in chars]
                bold_letters = 0
                for c, (b, _) in zip(chars, flags, strict=True):
                    if not b:
                        break
                    bold_letters += len("".join(c.get_text().split()))
                zone = "header" if line.y0 > height * HEADER_ZONE else (
                    "footer" if line.y1 < height * FOOTER_ZONE and len(text.split()) <= FOOTER_MAX_WORDS else "body")
                out.append(Line(page_no, float(line.x0), float(line.y0), float(line.y1),
                                max(float(c.size) for c in chars), text, bold_run(text, bold_letters),
                                sum(i for _, i in flags) / len(flags), sum(b for b, _ in flags) / len(flags),
                                box_no, zone, float(line.x1)))
    return merge_fragments(out)


def line_text(items: list) -> str:
    """A line's text from its characters and the spaces pdfminer added between them (see ``INFERRED_SPACE``), with
    runs of spaces made one."""
    from pdfminer.layout import LTChar

    explicit = any(isinstance(c, LTChar) and c.get_text() == " " for c in items)
    out: list[str] = []
    prev = None
    inferred = False
    for c in items:
        if isinstance(c, LTChar):
            if inferred:
                size = max(float(c.size), float(prev.size)) if prev is not None else 0.0
                if not explicit or prev is None or c.x0 - prev.x1 >= INFERRED_SPACE * size:
                    out.append(" ")
                inferred = False
            out.append(c.get_text())
            prev = c
        elif c.get_text().isspace():
            inferred = True
    return " ".join("".join(out).split())


def bold_run(text: str, letters: int) -> str:
    """The start of ``text`` holding its first ``letters`` letters (spaces not counted), as printed: the bold run of
    a line. Some PDFs (the UN's of the 1990s) have no space characters between words, so the bold characters alone
    run together ("Mr.ANSARI"); the line's text keeps the spaces."""
    if letters <= 0:
        return ""
    seen = 0
    for i, ch in enumerate(text):
        if not ch.isspace():
            seen += 1
            if seen == letters:
                return text[:i + 1]
    return text


def column_edges(lines: list[Line]) -> dict[int, list[int]]:
    """Left edges of the text columns on each page: frequent left positions, keeping the leftmost of each cluster
    (first-line indents are frequent too, about 18-24 points in)."""
    from collections import Counter

    edges: dict[int, list[int]] = {}
    for page in {ln.page for ln in lines}:
        counts = Counter(round(ln.x0) for ln in lines if ln.page == page)
        frequent = sorted(x for x, n in counts.items() if n >= 3) or sorted(counts)
        cols: list[int] = []
        for x in frequent:
            if not cols or x - cols[-1] > 40:
                cols.append(x)
        edges[page] = cols
    return edges


def merge_fragments(lines: list[Line]) -> list[Line]:
    """Join pieces of one printed line that the layout analysis put in separate boxes.

    A justified line with wide gaps (often a speaker's attribution: "Ms. Koumby Missambo (Gabon) (spoke in French):")
    can come back as several boxes, in the wrong order. Pieces on the same page, in the same column and at the same
    height are joined left to right, at the place of the first of them, and lines whose pieces were interleaved are
    put in order from the top."""
    edges = column_edges(lines)

    def column(ln: Line) -> int:
        cols = edges.get(ln.page) or [0]
        return max((i for i, e in enumerate(cols) if ln.x0 >= e - 2), default=0)

    groups: dict[tuple[int, int, int], list[int]] = {}
    for i, ln in enumerate(lines):
        if ln.zone != "body":
            continue
        key = (ln.page, column(ln), round(ln.y0 / 2.5))
        groups.setdefault(key, []).append(i)
    replace: dict[int, Line] = {}
    last: dict[int, int] = {}    # the first piece's place: the last piece's
    drop: set[int] = set()
    for idx in groups.values():
        if len(idx) < 2:
            continue
        parts = sorted((lines[i] for i in idx), key=lambda ln: ln.x0)
        lengths = [max(len(p.text), 1) for p in parts]
        total = sum(lengths)
        prefix = ""
        for p in parts:
            prefix = f"{prefix} {p.bold_prefix}".strip() if p.bold_prefix else prefix
            if p.bold < 0.99:
                break
        merged = Line(parts[0].page, parts[0].x0, min(p.y0 for p in parts), max(p.y1 for p in parts),
                      max(p.size for p in parts), " ".join(p.text for p in parts), prefix,
                      sum(p.italic * n for p, n in zip(parts, lengths, strict=True)) / total,
                      sum(p.bold * n for p, n in zip(parts, lengths, strict=True)) / total,
                      parts[0].box, "body", max(p.x1 for p in parts))
        first = min(idx)
        replace[first] = merged
        last[first] = max(idx)
        drop.update(i for i in idx if i != first)
    # The pieces of two printed lines can come back interleaved, the second line's first piece before the first
    # line's ("integrity", "territorial", "Eritrea firmly believes", "that respect for", "and", "the", "sovereignty,":
    # A/ES-11/PV.5), which put the second line first. Lines whose pieces overlap in that order are put top to bottom.
    kept = [i for i in range(len(lines)) if i not in drop]
    out: list[Line] = []
    k = 0
    while k < len(kept):
        run, end = [kept[k]], last.get(kept[k], kept[k])
        k += 1
        while k < len(kept) and kept[k] <= end:
            run.append(kept[k])
            end = max(end, last.get(kept[k], kept[k]))
            k += 1
        joined = [replace.get(i, lines[i]) for i in run]
        if len(joined) > 1 and len({ln.page for ln in joined}) == 1:
            joined.sort(key=lambda ln: (column(ln), -round(ln.y1, 1), ln.x0))
        out += joined
    return out


def two_column_order(lines: list[Line]) -> list[Line]:
    """Lines in reading order on pages printed in two columns whose lines the PDF interleaves (the UN's records of the
    1990s): on each page, the left column top to bottom, then the right. A line wider than a column stays with the
    left one. Pages in one column, and the header and footer zones, keep their order."""
    out: list[Line] = []
    for page in sorted({ln.page for ln in lines}):
        on_page = [ln for ln in lines if ln.page == page]
        body = [ln for ln in on_page if ln.zone == "body"]
        if not body:
            out += on_page
            continue
        mid = (min(ln.x0 for ln in body) + max(ln.x1 for ln in body)) / 2
        left = [ln for ln in body if ln.x0 < mid]
        right = [ln for ln in body if ln.x0 >= mid]
        if len(right) < 5 or len(left) < 5:
            out += on_page
            continue
        key = lambda ln: (-round(ln.y1, 1), ln.x0)  # noqa: E731
        out += [ln for ln in on_page if ln.zone == "header"] + sorted(left, key=key) + sorted(right, key=key) + \
            [ln for ln in on_page if ln.zone == "footer"]
    return out
