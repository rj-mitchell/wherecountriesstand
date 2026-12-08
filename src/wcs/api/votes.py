"""A page for each General Assembly recorded vote, a page for each session's votes, and their index (decision 26).

    /votes                  the index: the latest votes, then every session, newest first
    /votes/session-80       a session's votes, newest first (``session-es-11``, ``session-s-8`` for the
                            emergency special and special sessions)
    /votes/a-res-79-123     one vote: the resolution's symbol, in lower case, with every run of other
                            characters made one hyphen

Each address is the page's one address, without ``.html`` (the owner, 5 December 2026; decision 46); the same
address with ``.html``, and the other forms ``moved`` takes, are sent to it for good.

Every page is written on the server from the votes file (``votes_path``, from the UN Dag Hammarskjöld Library's
voting data, ``wcs.sources.votes``), so a reader without scripts and a search engine see all of it. No AI writes
any of it. A vote has a page only if the record lists how countries voted on it; a vote the record gives no table
for gets none.

The list of votes is read once (one query, under a fifth of a second over the whole file), and each vote's page
is put together when it is first asked for and kept, the most recent ``KEEP`` of them. Both are read again when the
votes file changes (its stamp: the time it was written and its size), which happens only when the update reads in a
new file from the UN, so the update itself does no more work than it did.

Titles: each page's title and heading begin with the vote's name, the resolution's symbol ("A/RES/79/123"), and
then its title as the record gives it. If two votes in the record ever share a symbol, each name adds the date, and
then the record's number in the UN Digital Library, so that no two pages share a title (the lesson of Where Councils
Stand's decision 28).
"""

from __future__ import annotations

import html
import json
import re
import threading
import unicodedata
from collections import OrderedDict
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any
from urllib.parse import quote

from wts_core.adapters.duckdb import shared
from wts_core.checks import curl_quotes
from wts_core.dates import long_date

from wcs.config import Settings
from wcs.rag.sources import VOTE_LABEL
from wcs.reference.countries import Countries, countries
from wcs.store.parquet import outcomes_path, votes_path

SITE_NAME = "Where Countries Stand"
SITE_MARK = "__SITE__"  # as in wcs.api.app: filled in with the site's address as a page is served
INDEX_PATH = "/votes"
INDEX_NAME = "Recorded votes in the General Assembly"
KEEP = 1000  # vote pages kept once written (about 30 KB each)
LATEST = 20  # votes listed first on the index
FOUND_MOST = 200  # votes listed for a search of their titles (/votes?q=…), newest first
QUERY_MOST = 200  # characters of a search read
TITLE_SUBJECT_MAX = 70  # characters of a resolution's title in a page's <title>
DESCRIPTION_MAX = 160
VOTES_IN_ORDER = ("Y", "N", "A", "X")
# how a country voted, beside its explanation of the vote
HOW_IT_VOTED = {"Y": "voted in favour", "N": "voted against", "A": "abstained", "X": "did not vote"}
UNDOCS = "https://undocs.org/en/"
# the family kit's mark for a source opened, on each link to the record (decision 28)
OPENED = ' data-wts-conversion="source_opened"'
# the kinds of place with a page of their own at /countries/<code> (decision 29; wcs.api.country_pages)
COUNTRY_PAGE_KINDS = ("member_state", "observer_state", "former_member_state", "other_state")

_SUFFIX = re.compile(r"\s*:\s*(?:resolutions?|decisions?)\s*/?\s*adopted by the General Assembly\.?\s*$", re.I)
_ES = re.compile(r"^A/(?:RES|DEC)/ES-(\d+)/", re.I)
_S = re.compile(r"^A/(?:RES|DEC)/S-(\d+)/", re.I)
_OLD_SPECIAL = re.compile(r"\((ES|S)-([IVXLC]+|\d+)\)\s*$", re.I)
_REGULAR = re.compile(r"^A/(?:RES|DEC)/(\d+)/", re.I)
_ROMAN = re.compile(r"\(([IVXLC]+)\)\s*$", re.I)
SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
# Names the UN writes with "the" in a sentence ("What has the Russian Federation said about …")
THE = {"Bahamas", "Comoros", "Congo", "Gambia", "Holy See", "Maldives", "Marshall Islands",
       "Netherlands (Kingdom of the)", "Niger", "Philippines", "Solomon Islands", "Sudan"}
THE_STARTS = ("Central African Republic", "Democratic People", "Democratic Republic", "Dominican Republic",
              "German Democratic", "Lao People", "Republic of", "Russian Federation", "State of", "Syrian",
              "Union of", "United ")


# What a General Assembly vote does, on every vote page under its result, so that a screenshot of how a country voted
# carries it: the owner's words (answer 13 of the plan of 8 December 2026; decision 56)
BINDING = ("General Assembly resolutions are recommendations. They don’t bind member states, except on the UN’s own "
           "budget and workings.")


def in_a_sentence(name: str) -> str:
    """The name as the UN writes it inside a sentence: "the Russian Federation", "Italy"."""
    return f"the {name}" if name in THE or name.startswith(THE_STARTS) else name
SESSION_KEY = re.compile(r"(?:\d{1,3}|es-\d{1,2}|s-\d{1,2}|other)")


def slug_of(symbol: str) -> str:
    """A symbol as it is written in a vote page's address: "A/RES/ES-11/1" is "a-res-es-11-1"."""
    return re.sub(r"[^a-z0-9]+", "-", (symbol or "").lower()).strip("-")


def ordinal(n: int) -> str:
    suffix = "th" if 10 <= n % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suffix}"


def _roman(text: str) -> int | None:
    if text.isdigit():
        return int(text)
    values = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100}
    total, last = 0, 0
    for ch in reversed(text.upper()):
        v = values.get(ch)
        if v is None:
            return None
        total += -v if v < last else v
        last = max(last, v)
    return total or None


@dataclass(frozen=True)
class SessionOf:
    key: str      # "80", "es-11", "s-8", "other"
    kind: str     # "regular", "emergency", "special", "other"
    number: int
    label: str    # "80th session", "11th emergency special session"


def session_of(symbol: str, session: int | None) -> SessionOf:
    """The session a vote was held at, from its symbol (an emergency special or special session's symbol says so,
    "A/RES/ES-11/1", "A/RES/997(ES-I)") or, for a regular session, the record's session ("80"), or else the
    symbol's ("A/RES/80/288", "A/RES/3379(XXX)")."""
    s = (symbol or "").strip()
    m = _ES.match(s) or _S.match(s)
    if m:
        kind = "emergency" if m.re is _ES else "special"
        n = int(m[1])
    elif (m := _OLD_SPECIAL.search(s)) and (n := _roman(m[2]) or 0):
        kind = "emergency" if m[1].upper() == "ES" else "special"
    else:
        n = session or 0
        if not n and (m := _REGULAR.match(s)):
            n = int(m[1])
        if not n and (m := _ROMAN.search(s)):
            n = _roman(m[1]) or 0
        if not n:
            return SessionOf("other", "other", 0, "Session not recorded")
        return SessionOf(str(n), "regular", n, f"{ordinal(n)} session")
    word = "emergency special session" if kind == "emergency" else "special session"
    return SessionOf(f"{'es' if kind == 'emergency' else 's'}-{n}", kind, n, f"{ordinal(n)} {word}")


def clean_title(title: str | None, agenda: str | None = None) -> str:
    """A resolution's title as the record gives it, without the catalogue's "resolution / adopted by the General
    Assembly" and with its parts joined by a colon as in English ("… Campaign: actions and activities")."""
    t = _SUFFIX.sub("", title or "").strip()
    t = re.sub(r"\s+:\s+", ": ", re.sub(r"\s+", " ", t)).strip(" .:")
    return curl_quotes(t or (agenda or "").strip(" .") or "Untitled in the record")


def shorten(text: str, most: int) -> str:
    """At most ``most`` characters, cut at a word and marked with an ellipsis."""
    if len(text) <= most:
        return text
    cut = text[:most - 1].rsplit(" ", 1)[0].rstrip(" ,;:.(")
    return f"{cut}…"


def _plural(n: int, one: str, many: str) -> str:
    return f"{n:,} {one if n == 1 else many}"


def result_words(counts: dict[str, int]) -> str:
    """"adopted by 157 votes to 8, with 7 abstentions", as the UN's records put it."""
    y, n, a = counts.get("Y", 0), counts.get("N", 0), counts.get("A", 0)
    abstentions = "no abstentions" if not a else _plural(a, "abstention", "abstentions")
    if y > n:
        return f"adopted by {_plural(y, 'vote', 'votes')} to {n:,}, with {abstentions}"
    return f"{y:,} in favour and {n:,} against, with {abstentions}"


def not_voting_words(counts: dict[str, int]) -> str:
    x = counts.get("X", 0)
    return f"{_plural(x, 'Member State', 'Member States')} did not vote." if x else "Every Member State voted."


def _sort_name(name: str) -> str:
    return unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().casefold()


def e(text: Any) -> str:
    return html.escape(str(text), quote=True)


@dataclass(frozen=True)
class Vote:
    undl_id: str
    slug: str
    name: str                 # "A/RES/79/123", or with the date where two votes share a symbol
    symbol: str
    on: date
    session: SessionOf
    meeting: str
    draft: str
    title: str
    agenda: str
    note: str
    counts: dict[str, int]    # how many of the countries listed voted each way
    totals: dict[str, int | None]  # the record's own totals, and its number of Member States ("M")
    url: str
    recorded: bool = True     # False: a resolution adopted without a vote (decision 57, N4), with no country's vote

    @property
    def path(self) -> str:
        return f"/votes/{self.slug}"

    @property
    def heading(self) -> str:
        return f"{self.name}: {self.title}"

    @property
    def page_title(self) -> str:
        return f"{self.name}: {shorten(self.title, TITLE_SUBJECT_MAX)} | {SITE_NAME}"


@dataclass
class Session:
    of: SessionOf
    votes: list[Vote] = field(default_factory=list)   # newest first
    adopted: list[Vote] = field(default_factory=list)  # the resolutions adopted without a vote, newest first

    @property
    def path(self) -> str:
        return f"/votes/session-{self.of.key}"

    @property
    def name(self) -> str:
        if not self.votes:
            return f"Resolutions adopted without a vote, {self.of.label}"
        return f"Recorded votes, {self.of.label}"


@dataclass
class Catalog:
    """Every vote in one votes file, with the sessions they were held at."""
    votes: dict[str, Vote]            # by slug
    by_undl: dict[str, str]           # UN Digital Library record -> slug
    sessions: dict[str, Session]      # by key
    adopted: dict[str, Vote] = field(default_factory=dict)  # adopted without a vote, by slug (decision 57, N4)

    _titles: dict[str, list[str]] | None = field(default=None, repr=False)

    @property
    def newest_first(self) -> list[Vote]:
        return sorted(self.votes.values(), key=lambda v: (v.on, v.symbol), reverse=True)

    def get(self, slug: str) -> Vote | None:
        """A recorded vote, or a resolution adopted without a vote, by its page's slug."""
        return self.votes.get(slug) or self.adopted.get(slug)

    def same_title(self, v: Vote) -> list[Vote]:
        """Every vote and resolution adopted without a vote with this one's title (``title_groups``), itself included,
        newest first; empty if it has none."""
        if self._titles is None:
            self._titles = title_groups(list(self.votes.values()) + list(self.adopted.values()))
        return [x for s in self._titles.get(v.slug, []) if (x := self.get(s)) is not None]

    def sessions_of(self, kind: str) -> list[Session]:
        return sorted((s for s in self.sessions.values() if s.of.kind == kind), key=lambda s: s.of.number,
                      reverse=True)


def catalog_of(rows: list[tuple], adopted: list[tuple] | tuple = ()) -> Catalog:
    """The catalogue from one row per vote: (undl_id, symbol, date, session, meeting, draft, title, agenda, note,
    total_yes, total_no, total_abstentions, total_non_voting, total_ms, url, yes, no, abstaining, not voting); and from
    one row per resolution adopted without a vote (``adopted``: undl_id, symbol, date, session, meeting, draft, title,
    agenda, note, url; decision 57, N4). Both are named and given addresses in the same way, from their symbols."""
    rows = [(*r, True) for r in rows if r[0] is not None]
    rows += [(*a[:9], None, None, None, None, None, a[9], 0, 0, 0, 0, False) for a in adopted if a[0] is not None]
    rows = sorted(rows, key=lambda r: (r[2] or date.min, str(r[0])))  # the earliest keeps the plain address
    by_symbol: dict[str, int] = {}
    by_symbol_day: dict[tuple[str, date], int] = {}
    for r in rows:
        by_symbol[r[1]] = by_symbol.get(r[1], 0) + 1
        by_symbol_day[(r[1], r[2])] = by_symbol_day.get((r[1], r[2]), 0) + 1
    votes: dict[str, Vote] = {}
    without: dict[str, Vote] = {}
    by_undl: dict[str, str] = {}
    sessions: dict[str, Session] = {}
    for r in rows:
        (undl_id, symbol, on, session, meeting, draft, title, agenda, note, ty, tn, ta, tx, tm, url,
         y, n, a, x, recorded) = r
        if not symbol or on is None or (recorded and not (y or n or a or x)):
            continue  # a recorded vote with no table of votes: no page
        undl_id = str(undl_id)
        name = symbol
        if by_symbol[symbol] > 1:
            name = f"{symbol}, {long_date(on)}"
            if by_symbol_day[(symbol, on)] > 1:
                name += f", UN Digital Library record {undl_id}"
        slug = slug_of(symbol)
        if slug in votes or slug in without or not SLUG.fullmatch(slug):
            slug = f"{slug}-{slug_of(undl_id)}".strip("-")
        of = session_of(symbol, session)
        v = Vote(undl_id=undl_id, slug=slug, name=name, symbol=symbol, on=on, session=of,
                 meeting=(meeting or "").strip(), draft=(draft or "").strip(), title=clean_title(title, agenda),
                 agenda=curl_quotes((agenda or "").strip()), note=curl_quotes((note or "").strip()),
                 counts={"Y": y or 0, "N": n or 0, "A": a or 0, "X": x or 0},
                 totals={"Y": ty, "N": tn, "A": ta, "X": tx, "M": tm}, url=(url or "").strip(), recorded=recorded)
        (votes if recorded else without)[slug] = v
        by_undl[undl_id] = slug
        held = sessions.setdefault(of.key, Session(of))
        (held.votes if recorded else held.adopted).append(v)
    for s in sessions.values():
        s.votes.sort(key=lambda v: (v.on, v.symbol), reverse=True)
        s.adopted.sort(key=lambda v: (v.on, v.symbol), reverse=True)
    return Catalog(votes, by_undl, sessions, without)


def undocs(symbol: str) -> str:
    return UNDOCS + quote(symbol.replace(" ", ""), safe="/()-.")


def breadcrumbs(trail: list[tuple[str, str]]) -> dict[str, Any]:
    """schema.org: where a page sits (Where Countries Stand, Recorded votes, this vote). The only structured data
    the pages carry."""
    return {"@context": "https://schema.org", "@type": "BreadcrumbList",
            "itemListElement": [{"@type": "ListItem", "position": n, "name": name, "item": SITE_MARK + path}
                                for n, (name, path) in enumerate(trail, 1)]}


def _same_title_note(x: Vote, v: Vote) -> str:
    """The title of a vote listed under another's, where the record spells it differently."""
    return f": {e(x.title)}" if x.title != v.title else ""


def outcome_words(v: Vote) -> str:
    """A recorded vote's result, or "adopted without a vote"."""
    return result_words(v.counts) if v.recorded else "adopted without a vote"


def _vote_line(v: Vote) -> str:
    return (f'<li><a href="{v.path}">{e(v.heading)}</a><span class="vote-index__meta">{e(long_date(v.on))}, '
            f"{e(outcome_words(v))}</span></li>")


def session_meta(s: Session) -> str:
    """How many recorded votes a session had, and how many resolutions it adopted without a vote."""
    said = [_plural(len(s.votes), "recorded vote", "recorded votes") if s.votes else "no recorded vote"]
    if s.adopted:
        said.append(_plural(len(s.adopted), "resolution adopted without a vote",
                            "resolutions adopted without a vote"))
    return ", ".join(said)


def _words(text: str) -> list[str]:
    """Lower-case words without accents: "Côte d’Ivoire" is ["cote", "d", "ivoire"]."""
    plain = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()
    return re.findall(r"[a-z0-9]+", plain.replace("'", "").replace("’", ""))


def matches(v: Vote, asked: list[str]) -> bool:
    """Whether every word asked is in the vote's title or symbol: a word of letters as the start of a word there
    ("palestin" finds "Palestinian"), a number as a whole word ("79" finds A/RES/79/123, not 1979)."""
    have = _words(f"{v.title} {v.symbol}")
    return all(any(h == w if w.isdigit() else h.startswith(w) for h in have) for w in asked)


# Votes under the same title (N7 of the research plan of 8 December 2026; decision 57): a resolution the Assembly
# adopts each year usually keeps its title, so a vote's page lists the other recorded votes whose title is the same,
# allowing for the voting data's misspellings ("Unites States", "nulear") and British or American spelling, but never
# for a different word or number ("Ghana" and "Oman", "2015" and "2020")
TITLE_STOP = frozenset({"a", "an", "and", "the", "of", "on", "in", "to", "for"})
TITLE_JUNK = re.compile(r"\s*\b[a-z]*resol\w*\s+adopted\s+by\s+the\s+general\s+ass\w*$")


def title_words(title: str) -> tuple[str, ...]:
    """A title's words for comparing it with others: lower case, no accents or punctuation, without small words or a
    misspelt catalogue suffix left in it ("… resolultion adopted by the General Assemly")."""
    plain = " ".join(_words(title.replace("-", " ")))
    plain = TITLE_JUNK.sub("", plain)
    return tuple(w for w in plain.split() if w not in TITLE_STOP)


def _close(a: str, b: str) -> bool:
    """Two words that are one word spelt two ways: no digits, and at most one letter different (two in a word of seven
    letters or more), counting letters added, dropped or changed."""
    if any(c.isdigit() for c in a + b) or min(len(a), len(b)) < 4:
        return False
    most = 2 if min(len(a), len(b)) >= 7 else 1
    if abs(len(a) - len(b)) > most:
        return False
    row = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        prev, row[0] = row[0], i
        for j, cb in enumerate(b, 1):
            prev, row[j] = row[j], min(row[j] + 1, row[j - 1] + 1, prev + (ca != cb))
        if min(row) > most:
            return False
    return row[-1] <= most


def same_title(a: tuple[str, ...], b: tuple[str, ...]) -> bool:
    """Whether two titles' words are the same title: the same words in the same order, at most two of them spelt
    differently."""
    if len(a) != len(b) or not a:
        return False
    differ = [(x, y) for x, y in zip(a, b, strict=True) if x != y]
    return len(differ) <= 2 and all(_close(x, y) for x, y in differ)


def title_groups(votes: list[Vote]) -> dict[str, list[str]]:
    """Each vote's slug, and the slugs of every vote with the same title (itself included), newest first. Titles are
    compared only with those of as many words, so the whole record takes well under a second."""
    exact: dict[tuple[str, ...], list[Vote]] = {}
    for v in votes:
        exact.setdefault(title_words(v.title), []).append(v)
    keys = list(exact)
    parent = {k: k for k in keys}

    def root(k: tuple[str, ...]) -> tuple[str, ...]:
        while parent[k] != k:
            parent[k] = parent[parent[k]]
            k = parent[k]
        return k

    by_length: dict[int, list[tuple[str, ...]]] = {}
    for k in keys:
        by_length.setdefault(len(k), []).append(k)
    for group in by_length.values():
        for i, a in enumerate(group):
            for b in group[i + 1:]:
                if root(a) != root(b) and same_title(a, b):
                    parent[root(b)] = root(a)
    members: dict[tuple[str, ...], list[Vote]] = {}
    for k, vs in exact.items():
        if k:
            members.setdefault(root(k), []).extend(vs)
    out: dict[str, list[str]] = {}
    for vs in members.values():
        if len(vs) < 2:
            continue
        order = [v.slug for v in sorted(vs, key=lambda v: (v.on, v.symbol), reverse=True)]
        for v in vs:
            out[v.slug] = order
    return out


# The two indexes of votes, one for each body: "Votes" in the menu leads to the Assembly's (the owner, 4 December
# 2026), and each index opens with this choice between them, its own marked
COUNCIL_INDEX_PATH, COUNCIL_INDEX_NAME = "/security-council-votes", "Votes in the Security Council"


def bodies_nav(here: str) -> str:
    """The choice between the General Assembly's recorded votes and the Security Council's votes, at the top of each
    index, with the page it is on marked as the current one."""
    current = ' aria-current="page"'
    items = "".join(f'<li><a href="{path}"{current if path == here else ""}>{name}</a></li>'
                    for path, name in ((INDEX_PATH, INDEX_NAME), (COUNCIL_INDEX_PATH, COUNCIL_INDEX_NAME)))
    return f'<nav class="vote-bodies" aria-label="Votes by body"><ul>{items}</ul></nav>'


def _named_aside(path: str | None) -> str:
    """The family's words for people and bodies a page names (GLOSSARY, "Corrections and the right of reply")."""
    if path is None:
        return ('<p class="vote-named">Named on these pages? See <a href="/named">If you’re named on this '
                "site</a> to tell us something is wrong or unfair, or to add a statement in your own words.</p>")
    page = quote(path, safe="/")
    return ('<aside class="vote-side wts-panel" aria-labelledby="named-head">'
            '<h2 id="named-head">If you’re named</h2>'
            "<p>A country’s delegation, permanent mission or government can tell us that something on this page is "
            "wrong or unfair, or add a short statement in its own words, shown beside this vote. We reply within 5 "
            "working days, and decide within 20 working days.</p>"
            '<ul class="plain-list">'
            '<li><a href="/named">If you’re named on this site</a></li>'
            f'<li><a href="/corrections?kind=error&amp;page={page}#report">Tell us what is wrong</a></li>'
            f'<li><a href="/corrections?kind=statement&amp;page={page}#report">Add a statement</a></li>'
            "</ul></aside>")


def statements_html(rows: list[dict[str, Any]], not_endorsed: str) -> str:
    """Statements under the right of reply beside a vote (decision 16), in the markup the briefing's page uses:
    headed "Statement from [name], [date]" and ending with the words that say they are the author's own.
    ``data-nosnippet``: a search engine may show the page, but never quotes a statement as the site's words."""
    out = []
    for s in rows:
        head = f"statement-{int(s['id'])}"
        paras = [p.strip() for p in re.split(r"\n\s*\n", s.get("text") or "") if p.strip()]
        link = s.get("link") or ""
        out.append(f'<section class="statement" aria-labelledby="{head}" data-nosnippet>'
                   f'<h2 class="statement__head" id="{head}">Statement from {e(s["name"])}, '
                   f"{e(long_date(s['shown_on']))}</h2>"
                   f'<p class="statement__role">{e(s["role"])}</p>'
                   f'<div class="statement__text">{"".join(f"<p>{e(p)}</p>" for p in paras)}</div>'
                   + (f'<p class="statement__link">The record it points to: <a href="{e(link)}" '
                      f'rel="ugc nofollow noopener">{e(link)}</a></p>' if re.match(r"https?://", link, re.I) else "")
                   + f'<p class="statement__note">{e(not_endorsed)}</p></section>')
    return f'<div class="statements">{"".join(out)}</div>' if out else ""


STATEMENTS = "<!--statements-->"


class VotePages:
    """The vote pages of one site, over its votes file. ``frame`` is the page they are written into (the site's
    header, footer and head, from ``web/partials/record-page.html``), given once the site's pages are put
    together."""

    def __init__(self, settings: Settings, reference: Countries | None = None, keep: int = KEEP):
        self.path: Path = votes_path(settings.parquet_dir)
        self.outcomes: Path = outcomes_path(settings.parquet_dir)
        self.record = str(settings.sources.get("votes_record") or "https://digitallibrary.un.org/record/4060887")
        self.outcomes_record = str(settings.sources.get("outcomes_record")
                                   or "https://digitallibrary.un.org/record/4060945")
        self._countries = reference
        self.keep = keep
        self.frame = ""
        self._shared: Any = None
        self._lock = threading.Lock()
        self._stamp: str | None = None
        self._catalog = Catalog({}, {}, {})
        self._pages: OrderedDict[str, tuple[str, str]] = OrderedDict()

    # The record

    @property
    def countries(self) -> Countries:
        if self._countries is None:
            self._countries = countries()
        return self._countries

    @property
    def _con(self) -> Any:
        if self._shared is None:
            self._shared = shared()  # one connection, a cursor for each thread
        return self._shared

    def stamp(self) -> str | None:
        """Changes whenever the votes file, or the file of resolutions adopted without a vote, is written again."""
        try:
            st = self.path.stat()
        except OSError:
            return None
        try:
            more = self.outcomes.stat()
            also = f":{more.st_mtime_ns}:{more.st_size}"
        except OSError:
            also = ""
        return f"{st.st_mtime_ns}:{st.st_size}{also}"

    def catalog(self) -> Catalog:
        stamp = self.stamp()
        if stamp == self._stamp:
            return self._catalog
        with self._lock:
            if stamp != self._stamp:
                self._catalog = catalog_of(self._rows(), self._adopted_rows()) if stamp else Catalog({}, {}, {})
                self._pages.clear()
                self._stamp = stamp
        return self._catalog

    def _rows(self) -> list[tuple]:
        path = str(self.path).replace("'", "''")
        counted = ", ".join(f"count(*) FILTER (WHERE vote = '{v}')" for v in VOTES_IN_ORDER)
        return self._con.execute(f"""
            SELECT undl_id, any_value(resolution), any_value(date), any_value(session), any_value(meeting),
                   any_value(draft), any_value(title), any_value(agenda_title), any_value(vote_note),
                   any_value(total_yes), any_value(total_no), any_value(total_abstentions),
                   any_value(total_non_voting), any_value(total_ms), any_value(url), {counted}
            FROM read_parquet('{path}') GROUP BY undl_id""").fetchall()

    def _adopted_rows(self) -> list[tuple]:
        """The resolutions adopted without a vote (decision 57, N4); none if the file is not there."""
        if not self.outcomes.exists():
            return []
        path = str(self.outcomes).replace("'", "''")
        return self._con.execute(f"""
            SELECT undl_id, resolution, date, session, meeting, draft, title, agenda_title, vote_note, url
            FROM read_parquet('{path}') WHERE modality = 'Without a vote'""").fetchall()

    def exists(self, slug: str) -> bool:
        """Whether a vote, or a resolution adopted without a vote, has a page at /votes/<slug> (for the right of
        reply, ``wcs.replies``)."""
        return self.catalog().get(slug) is not None

    def _members(self, v: Vote) -> dict[str, list[tuple[str, str]]]:
        """Each way of voting, with the countries that voted so: each country's name on the day and its code."""
        path = str(self.path).replace("'", "''")
        rows = self._con.execute(f"SELECT country_code, vote FROM read_parquet('{path}') WHERE date = ? AND "
                                 "undl_id = ?", [v.on, v.undl_id]).fetchall()
        out: dict[str, list[tuple[str, str]]] = {}
        for code, how in rows:
            out.setdefault(how, []).append((curl_quotes(self.countries.name_on(code, v.on)), code or ""))
        return {k: sorted(names, key=lambda x: _sort_name(x[0])) for k, names in out.items()}

    def _country(self, name: str, code: str) -> str:
        """A country in a vote's lists, linked to its page (decision 29) where it has one."""
        if self.countries.kind(code) in COUNTRY_PAGE_KINDS:
            return f'<li><a href="/countries/{code.lower()}">{e(name)}</a></li>'
        return f"<li>{e(name)}</li>"

    # The pages

    def page(self, *, title: str, description: str, path: str, trail: list[tuple[str, str]], main: str,
             noindex: bool = False, frame: str | None = None) -> str:
        """A page in the frame (``frame``, or the vote pages' own): its head (title, description, canonical link,
        link preview and breadcrumbs) and its main content."""
        data = json.dumps(breadcrumbs(trail), ensure_ascii=False, indent=2).replace("</", "<\\/")
        data = "\n".join("    " + line for line in data.split("\n"))
        head = (f"  <title>{e(title)}</title>\n"
                f'  <meta name="description" content="{e(description)}">\n'
                f'  <link rel="canonical" href="{SITE_MARK}{path}">\n'
                f'  <meta property="og:title" content="{e(title)}">\n'
                f'  <meta property="og:description" content="{e(description)}">\n'
                f'  <meta property="og:url" content="{SITE_MARK}{path}">\n'
                + ('  <meta name="robots" content="noindex">\n' if noindex else "")
                + f'  <script type="application/ld+json">\n{data}\n  </script>\n')
        return (frame or self.frame).replace("<!--#head-->", head.rstrip("\n"), 1).replace("<!--#main-->", main, 1)

    def index(self, q: str = "") -> str:
        """The index: the latest votes, then every session. With ``q``, the words of a search of every vote's title
        (the plain form at its top, which needs no script), the votes found take the latest votes' place, and the
        page is kept out of search engines, its canonical address the index's own."""
        cat = self.catalog()
        trail = [(SITE_NAME, "/"), (INDEX_NAME, INDEX_PATH)]
        votes = cat.newest_first
        q = " ".join(q[:QUERY_MOST].split())
        asked = _words(q)
        parts = [f"<h1>{INDEX_NAME}</h1>", bodies_nav(INDEX_PATH)]
        if not votes:
            parts.append('<p class="wts-lede">No recorded votes have been read in yet.</p>')
        else:
            first, last = votes[-1], votes[0]
            parts.append(f'<p class="wts-lede">Every resolution and decision the General Assembly has adopted by recorded '
                         f"vote, with how each Member State voted, from the UN’s own voting data: "
                         f"{len(votes):,} votes, from {e(long_date(first.on))} to {e(long_date(last.on))}.</p>")
            parts.append(self._find_form(q))
            parts.append("<p>Votes on separate paragraphs of a draft, and drafts that were not adopted, are not in the "
                         "UN’s voting data, so they are not listed here. Each vote’s page links to the UN’s own "
                         "record of it.</p>")
            if cat.adopted:
                parts.append(f"<p>Most of the Assembly’s resolutions are adopted without a vote. Those have pages too, "
                             f"listed with each session: {len(cat.adopted):,} of them, from the UN Library’s file of "
                             "its resolutions. With no vote, they give no country’s vote.</p>")
            parts.append('<p>The Security Council’s votes, with the drafts it did not adopt, are in <a '
                         f'href="{COUNCIL_INDEX_PATH}">{COUNCIL_INDEX_NAME}</a>.</p>')
            if asked:
                parts.append(self._found(votes, q, asked))
                parts.append(self._found_adopted(cat, asked))
            else:
                parts.append('<h2 id="latest">Latest votes</h2><ul class="vote-index">'
                             + "".join(_vote_line(v) for v in votes[:LATEST]) + "</ul>")
            for kind, heading in (("regular", "Regular sessions"), ("emergency", "Emergency special sessions"),
                                  ("special", "Special sessions"), ("other", "Session not recorded")):
                listed = cat.sessions_of(kind)
                if not listed:
                    continue
                parts.append(f'<h2 id="{kind}">{heading}</h2><ul class="session-index">' + "".join(
                    f'<li><a href="{s.path}">{e(s.of.label[0].upper() + s.of.label[1:])}</a>, '
                    f'<span class="session-index__meta">{e(session_meta(s))}, '
                    f"{e(self._span(s))}</span></li>" for s in listed) + "</ul>")
        parts.append(f'<p class="vote-source">From the <a href="{e(self.record)}"{OPENED}>General Assembly voting '
                     "data</a> of the UN Dag Hammarskjöld Library, © United Nations, used for non-commercial purposes "
                     'with attribution. How the record is read in: <a href="/methodology#record">The record</a>, '
                     "on the methodology page.</p>")
        if cat.adopted:
            parts.append(self._adopted_source())
        parts.append(_named_aside(None))
        description = ("Every General Assembly resolution adopted by recorded vote since 1946, with how each Member "
                       "State voted, by session, from the UN’s own voting data.")
        title = f"“{shorten(q, TITLE_SUBJECT_MAX)}”: {INDEX_NAME} | {SITE_NAME}" if asked else f"{INDEX_NAME} | {SITE_NAME}"
        return self.page(title=title, description=description, path=INDEX_PATH, trail=trail,
                         main="".join(parts), noindex=bool(asked))

    @staticmethod
    def _find_form(q: str) -> str:
        """A search of every vote's title and symbol: a plain GET form to the index, which needs no script."""
        return ('<form class="vote-find" action="/votes" method="get" role="search" aria-labelledby="find-label">'
                '<label class="wts-label" id="find-label" for="find-q">Find a vote by its title</label>'
                '<p class="wts-hint" id="find-hint">Words from its title, such as Gaza or nuclear disarmament, or its '
                "symbol, such as A/RES/79/123.</p>"
                '<div class="vote-find__row">'
                f'<input class="wts-field" id="find-q" name="q" type="search" value="{e(q)}" maxlength="{QUERY_MOST}" '
                'autocomplete="off" spellcheck="false" aria-describedby="find-hint">'
                '<button type="submit" class="wts-button">Find</button></div></form>')

    @staticmethod
    def _found(votes: list[Vote], q: str, asked: list[str]) -> str:
        """The votes whose title or symbol has every word asked, newest first, the newest ``FOUND_MOST`` of them."""
        found = [v for v in votes if matches(v, asked)]
        head = f'<h2 id="found">Votes found for “{e(q)}”</h2>'
        back = f'<p><a href="{INDEX_PATH}">The latest votes</a></p>'
        if not found:
            return (head + "<p>No recorded vote has every word you typed in its title or symbol. Try fewer words, or "
                    "another spelling.</p>" + back)
        n = len(found)
        if n == 1:
            said = "1 recorded vote has every word you typed in its title or symbol."
        elif n > FOUND_MOST:
            said = (f"{n:,} recorded votes have every word you typed in their title or symbol. The newest {FOUND_MOST} "
                    "are listed: add a word to narrow them.")
        else:
            said = f"{n:,} recorded votes have every word you typed in their title or symbol, newest first."
        return (head + f'<p>{said}</p><ul class="vote-index">'
                + "".join(_vote_line(v) for v in found[:FOUND_MOST]) + "</ul>" + back)

    @staticmethod
    def _found_adopted(cat: Catalog, asked: list[str]) -> str:
        """The resolutions adopted without a vote whose title or symbol has every word asked, newest first, below the
        recorded votes found (decision 57, N4)."""
        if not cat.adopted:
            return ""
        found = sorted((v for v in cat.adopted.values() if matches(v, asked)), key=lambda v: (v.on, v.symbol),
                       reverse=True)
        head = '<h2 id="found-without">Adopted without a vote</h2>'
        n = len(found)
        if not n:
            return head + "<p>No resolution adopted without a vote has every word you typed in its title or symbol.</p>"
        if n == 1:
            said = "1 resolution adopted without a vote has every word you typed in its title or symbol."
        elif n > FOUND_MOST:
            said = (f"{n:,} resolutions adopted without a vote have every word you typed in their title or symbol. The "
                    f"newest {FOUND_MOST} are listed: add a word to narrow them.")
        else:
            said = (f"{n:,} resolutions adopted without a vote have every word you typed in their title or symbol, "
                    "newest first.")
        return head + f'<p>{said}</p><ul class="vote-index">' + "".join(_vote_line(v) for v in found[:FOUND_MOST]) + "</ul>"

    def _adopted_source(self) -> str:
        return (f'<p class="vote-source">The resolutions adopted without a vote are from the <a '
                f'href="{e(self.outcomes_record)}"{OPENED}>General Assembly resolutions data</a> of the UN Dag '
                "Hammarskjöld Library, © United Nations, used for non-commercial purposes with attribution.</p>")

    @staticmethod
    def _span(s: Session) -> str:
        days = [v.on for v in s.votes + s.adopted]
        first, last = min(days), max(days)
        return long_date(first) if first == last else f"{long_date(first)} to {long_date(last)}"

    def session_page(self, key: str) -> str | None:
        s = self.catalog().sessions.get(key)
        if s is None:
            return None
        trail = [(SITE_NAME, "/"), (INDEX_NAME, INDEX_PATH), (s.name, s.path)]
        n = len(s.votes)
        m = len(s.adopted)
        what = "vote" if n == 1 else "votes"
        parts = [f'<p class="crumbs"><a href="{INDEX_PATH}">{INDEX_NAME}</a></p>', f"<h1>{e(s.name)}</h1>"]
        if n:
            parts.append(f'<p class="wts-lede">The General Assembly’s {_plural(n, "recorded vote", "recorded votes")} '
                         f"at its {e(s.of.label)}, {e(self._span(s))}, newest first, as the UN’s voting data records "
                         f"{'it' if n == 1 else 'them'}. Each vote’s page gives how each Member State voted.</p>"
                         '<ul class="vote-index">' + "".join(_vote_line(v) for v in s.votes) + "</ul>")
        else:
            parts.append(f'<p class="wts-lede">The General Assembly took no recorded vote at its {e(s.of.label)}, '
                         f"{e(self._span(s))}, that the UN’s voting data lists.</p>")
        if m:
            parts.append('<h2 id="without-a-vote">Adopted without a vote</h2>'
                         f"<p>{_plural(m, 'resolution', 'resolutions')} the Assembly adopted without a vote at this "
                         "session, newest first. No vote was taken on these, so the record gives no country’s vote.</p>"
                         '<ul class="vote-index">' + "".join(_vote_line(v) for v in s.adopted) + "</ul>")
            parts.append(self._adopted_source())
        main = "".join(parts) + _named_aside(None)
        if n:
            description = shorten(f"How each Member State voted in the General Assembly’s {n:,} recorded {what} at its "
                                  f"{s.of.label}, {self._span(s)}, from the UN’s own voting data.", DESCRIPTION_MAX)
        else:
            description = shorten(f"The {m:,} resolutions the General Assembly adopted without a vote at its "
                                  f"{s.of.label}, {self._span(s)}.", DESCRIPTION_MAX)
        return self.page(title=f"{s.name} | {SITE_NAME}", description=description, path=s.path, trail=trail,
                         main=main)

    def vote_page(self, slug: str) -> str | None:
        """A vote's page, with ``STATEMENTS`` where its statements go (they are filled in as it is served). A page kept
        is written again when its year of plenary records changes (its explanations of vote, decision 31)."""
        cat = self.catalog()
        v = cat.get(slug)
        if v is None:
            return None
        ga = self._plenary_stamp(v.on.year)
        with self._lock:
            kept = self._pages.get(slug)
            if kept is not None and kept[0] == ga:
                self._pages.move_to_end(slug)
                return kept[1]
        text = self._vote_page(v) if v.recorded else self._adopted_page(v)
        with self._lock:
            if self._stamp == self.stamp():
                self._pages[slug] = (ga, text)
                while len(self._pages) > self.keep:
                    self._pages.popitem(last=False)
        return text

    def _plenary_stamp(self, year: int) -> str:
        try:
            st = (self.path.parent / "records" / "ga" / f"{year}.parquet").stat()
        except OSError:
            return ""
        return f"{st.st_mtime_ns}:{st.st_size}"

    def description(self, v: Vote) -> str:
        return shorten(f"How each Member State voted on General Assembly {self._kind(v)} {v.name}, on "
                       f"{long_date(v.on)}: {result_words(v.counts)}. {v.title}.", DESCRIPTION_MAX)

    @staticmethod
    def _kind(v: Vote) -> str:
        return "decision" if "/DEC/" in v.symbol.upper() else "resolution"

    def _vote_page(self, v: Vote) -> str:
        members = self._members(v)
        counts = {k: len(members.get(k, [])) for k in VOTES_IN_ORDER}
        trail = [(SITE_NAME, "/"), (INDEX_NAME, INDEX_PATH), (v.heading, v.path)]
        kind = self._kind(v)
        # each link to the record carries the family kit's mark for a source opened, inert unless measurement is on
        # (decision 28)
        facts = [(kind.capitalize(), f'<a href="{e(undocs(v.symbol))}"{OPENED}>{e(v.symbol)}</a>'),
                 ("Title", e(v.title)),
                 ("Date", e(long_date(v.on))),
                 ("Session", f'<a href="/votes/session-{v.session.key}">{e(v.session.label)}</a>')]
        if v.meeting:
            facts.append(("Meeting record", f'<a href="{e(undocs(v.meeting))}"{OPENED}>{e(v.meeting)}</a>'))
        # the voting data joins two symbols or agenda items with "|" ("A/64/L.22|A/64/L.22/Add.1")
        drafts = [d.strip() for d in v.draft.split("|") if d.strip()]
        if drafts:
            facts.append(("Draft" if len(drafts) == 1 else "Drafts", ", ".join(
                f'<a href="{e(undocs(d))}"{OPENED}>{e(d)}</a>' for d in drafts)))
        items = [a.strip().rstrip(".") for a in v.agenda.split("|") if a.strip()]
        if items:
            facts.append(("Agenda item" if len(items) == 1 else "Agenda items", "<br>".join(e(a) for a in items)))
        result = f"{result_words(counts)[0].upper()}{result_words(counts)[1:]}. {not_voting_words(counts)}"
        facts.append(("Result", e(result)))
        links = [f'<li><a href="{e(undocs(v.symbol))}"{OPENED}>The {kind}, {e(v.symbol)}, on undocs.org</a></li>']
        if v.url:
            links.append(f'<li><a href="{e(v.url)}"{OPENED}>The voting record in the UN Digital Library</a></li>')
        if v.meeting:
            links.append(f'<li><a href="{e(undocs(v.meeting))}"{OPENED}>The record of the meeting, {e(v.meeting)}, on '
                         "undocs.org</a></li>")
        totals = "".join(f'<tr><th scope="row">{VOTE_LABEL[k]}</th><td>{counts[k]:,}</td></tr>'
                         for k in VOTES_IN_ORDER)
        listed = sum(counts.values())
        parts = [f'<p class="crumbs"><a href="{INDEX_PATH}">{INDEX_NAME}</a></p>',
                 f"<h1>{e(v.heading)}</h1>",
                 f'<p class="wts-lede">A recorded vote of the General Assembly on {e(long_date(v.on))}, at its '
                 f"{e(v.session.label)}: {e(result_words(counts))}. {e(not_voting_words(counts))}</p>",
                 f'<p class="vote-binding">{BINDING}</p>',
                 '<div class="vote-layout"><div class="vote-main">',
                 '<dl class="facts vote-facts">' + "".join(f"<div><dt>{k}</dt><dd>{val}</dd></div>"
                                                           for k, val in facts) + "</dl>",
                 '<h2 id="record">In the UN’s records</h2><ul class="plain-list">' + "".join(links) + "</ul>"]
        if v.note:
            parts.append(f"<p>The UN’s voting data notes: “{e(v.note)}”</p>")
        recorded = {k: v.totals.get(k) for k in VOTES_IN_ORDER}
        if all(recorded[k] is not None for k in VOTES_IN_ORDER) and any(recorded[k] != counts[k]
                                                                       for k in VOTES_IN_ORDER):
            parts.append("<p>The totals the UN’s voting data gives for this vote ("
                         + e(", ".join(f"{recorded[k]} {VOTE_LABEL[k].lower()}" for k in VOTES_IN_ORDER))
                         + ") differ from the votes it lists for each Member State, which are given here.</p>")
        parts.append('<h2 id="how">How each country voted</h2>'
                     f'<table class="vote-totals"><caption>Totals, of {_plural(listed, "Member State", "Member States")}'
                     f" listed</caption>"
                     '<thead><tr><th scope="col">Vote</th><th scope="col">Countries</th></tr></thead>'
                     f"<tbody>{totals}</tbody></table>")
        for k in VOTES_IN_ORDER:
            names = members.get(k) or []
            if not names:
                continue
            anchor = slug_of(VOTE_LABEL[k])
            parts.append(f'<h3 id="{anchor}">{VOTE_LABEL[k]} ({len(names):,})</h3>'
                         f'<ul class="vote-list" aria-labelledby="{anchor}">'
                         + "".join(self._country(name, code) for name, code in names) + "</ul>")
        parts.append(self._explanations_html(v, members))
        parts.append(self._same_title_html(v))
        parts.append('<p class="vote-source">Each country is given the UN’s short name, as everywhere on this site; '
                     "China’s seat to 25 October 1971 is the Republic of China’s, and Germany before 3 October "
                     "1990 is the Federal Republic of Germany. The voting data itself gives each Member State’s "
                     f'official name at the time. From the <a href="{e(self.record)}"{OPENED}>General Assembly voting '
                     "data</a> of the UN Dag Hammarskjöld Library, © United Nations.</p>")
        parts.append(STATEMENTS)
        parts.append("</div>" + _named_aside(v.path) + "</div>")
        return self.page(title=v.page_title, description=self.description(v), path=v.path, trail=trail,
                         main="".join(parts))

    def _adopted_page(self, v: Vote) -> str:
        """The page of a resolution adopted without a vote (decision 57, N4): what the record gives of it, that no
        vote was taken, and the other resolutions and votes with its title. No country's vote is given, as none was
        recorded."""
        trail = [(SITE_NAME, "/"), (INDEX_NAME, INDEX_PATH), (v.heading, v.path)]
        facts = [("Resolution", f'<a href="{e(undocs(v.symbol))}"{OPENED}>{e(v.symbol)}</a>'),
                 ("Title", e(v.title)),
                 ("Date", e(long_date(v.on))),
                 ("Session", f'<a href="/votes/session-{v.session.key}">{e(v.session.label)}</a>')]
        if v.meeting:
            facts.append(("Meeting record", f'<a href="{e(undocs(v.meeting))}"{OPENED}>{e(v.meeting)}</a>'))
        drafts = [d.strip() for d in v.draft.split("|") if d.strip()]
        if drafts:
            facts.append(("Draft" if len(drafts) == 1 else "Drafts", ", ".join(
                f'<a href="{e(undocs(d))}"{OPENED}>{e(d)}</a>' for d in drafts)))
        items = [a.strip().rstrip(".") for a in v.agenda.split("|") if a.strip()]
        if items:
            facts.append(("Agenda item" if len(items) == 1 else "Agenda items", "<br>".join(e(a) for a in items)))
        facts.append(("Result", "Adopted without a vote"))
        links = [f'<li><a href="{e(undocs(v.symbol))}"{OPENED}>The resolution, {e(v.symbol)}, on undocs.org</a></li>']
        if v.url:
            links.append(f'<li><a href="{e(v.url)}"{OPENED}>Its record in the UN Digital Library</a></li>')
        if v.meeting:
            links.append(f'<li><a href="{e(undocs(v.meeting))}"{OPENED}>The record of the meeting, {e(v.meeting)}, on '
                         "undocs.org</a></li>")
        meeting = f" in the record of the meeting, {e(v.meeting)}" if v.meeting else " in the record of the meeting"
        parts = [f'<p class="crumbs"><a href="{INDEX_PATH}">{INDEX_NAME}</a></p>',
                 f"<h1>{e(v.heading)}</h1>",
                 f'<p class="wts-lede">A resolution the General Assembly adopted without a vote on '
                 f"{e(long_date(v.on))}, at its {e(v.session.label)}.</p>",
                 '<p class="vote-binding">' + BINDING + "</p>",
                 '<div class="vote-layout"><div class="vote-main">',
                 '<dl class="facts vote-facts">' + "".join(f"<div><dt>{k}</dt><dd>{val}</dd></div>"
                                                           for k, val in facts) + "</dl>",
                 '<h2 id="without-a-vote">Adopted without a vote</h2>'
                 "<p>No vote was taken on this resolution, so the record lists no country’s vote, and this page gives "
                 "none. Adopted without a vote does not by itself mean that every Member State agreed with all of it: "
                 f"a delegation may say where it disagrees, in explanation of its position{meeting}. This site does "
                 "not yet list those explanations on this page.</p>",
                 '<h2 id="record">In the UN’s records</h2><ul class="plain-list">' + "".join(links) + "</ul>"]
        if v.note:
            parts.append(f"<p>The UN’s data notes: “{e(v.note)}”</p>")
        parts.append(self._same_title_html(v))
        parts.append(self._adopted_source())
        parts.append(STATEMENTS)
        parts.append("</div>" + _named_aside(v.path) + "</div>")
        description = shorten(f"General Assembly resolution {v.name}, adopted without a vote on {long_date(v.on)}. "
                              f"{v.title}.", DESCRIPTION_MAX)
        return self.page(title=v.page_title, description=description, path=v.path, trail=trail,
                         main="".join(parts))

    # Explanations of vote (decision 31)

    def explanations(self, v: Vote) -> list[dict[str, Any]]:
        """The statements made in explanation of this vote at the plenary meeting, in the record's order, where the
        link is certain: the statement or the President's announcement names this resolution or its draft
        (``wcs.sources.unga.explanations``)."""
        path = self.path.parent / "records" / "ga" / f"{v.on.year}.parquet"
        if not path.exists():
            return []
        rows = self._con.execute(
            f"SELECT record_id, symbol, speech_number, country_code, country_label, entity_kind, on_behalf_of, eov, "
            f"explains, text, url FROM read_parquet('{str(path).replace(chr(39), chr(39) * 2)}', union_by_name=true) "
            "WHERE date = ? AND eov IN ('before', 'after') AND explains IS NOT NULL ORDER BY symbol, speech_number",
            [v.on]).fetchall()
        drafts = {d.strip() for d in v.draft.split("|") if d.strip()}
        out = []
        for record_id, symbol, n, code, label, kind, behalf, eov, explains, text, url in rows:
            linked = set(explains.split("|"))
            if v.symbol in linked or (symbol == v.meeting and drafts & linked):
                out.append({"record_id": record_id, "symbol": symbol, "n": n, "code": code, "label": label,
                            "kind": kind, "behalf": behalf, "eov": eov, "text": text or "", "url": url or ""})
        return out

    def _explanations_html(self, v: Vote, members: dict[str, list[tuple[str, str]]] | None = None) -> str:
        """The explanations, each a card with who gave it and, for a country speaking for itself, how it voted
        (``members``, the page's lists), so a reader need not look back up the page. A group's explanation has no
        vote beside it: its members may have voted differently (decision 7)."""
        found = self.explanations(v)
        if not found:
            return self._no_record_note(v)
        voted = {code: how for how, names in (members or {}).items() for _, code in names if code}
        items = []
        for i, x in enumerate(found, 1):
            if x["behalf"]:
                who = e(curl_quotes(f"On behalf of the {x['behalf']}" if not x["behalf"].startswith("the ")
                                    else f"On behalf of {x['behalf']}"))
            elif x["code"] and self.countries.kind(x["code"]) in COUNTRY_PAGE_KINDS:
                who = (f'<a href="/countries/{x["code"].lower()}">'
                       f"{e(curl_quotes(self.countries.name_on(x['code'], v.on)))}</a>")
            else:
                who = e(curl_quotes(x["label"] or "A speaker"))
            if not x["behalf"] and x["code"] in voted:
                who += f" ({HOW_IT_VOTED[voted[x['code']]]})"
            words = x["text"].split()
            first = curl_quotes(" ".join(words[:40])) + (" …" if len(words) > 40 else "")
            when = "Before the vote" if x["eov"] == "before" else "After the vote"
            items.append(f'<li class="country-statement" id="explanation-{i}">'
                         f'<p class="country-statement__meta">{who}. {when}, {e(x["symbol"])}</p>'
                         f"<blockquote><p>{e(first)}</p></blockquote>"
                         + ('<details class="explanation"><summary>The whole explanation</summary>'
                            + "".join(f"<p>{e(curl_quotes(p.strip()))}</p>" for p in re.split(r"\n\s*\n", x["text"])
                                      if p.strip()) + "</details>" if len(words) > 40 else "")
                         + f'<p class="country-statement__link"><a href="{e(x["url"])}"{OPENED}>Read it in '
                         f"{e(x['symbol'])}</a></p></li>")
        return ('<h2 id="explanations">Explanations of vote</h2>'
                f"<p>What delegations said in explanation of this vote at the meeting, before or after it, in the "
                f"record’s order: {_plural(len(found), 'statement', 'statements')}, with how each country that "
                "spoke for itself voted. A statement made on behalf of a group is the group’s. Only explanations the record ties to this vote are listed: those that name it "
                "or its draft, or were given in a round of voting on it alone.</p>"
                f'<ol class="country-statements">{"".join(items)}</ol>')

    def _same_title_html(self, v: Vote) -> str:
        """The other recorded votes under the same title, with their results, newest first, this one among them
        unlinked: a resolution's earlier and later versions, where the Assembly adopts it each year (decision 57)."""
        found = self.catalog().same_title(v)
        if len(found) < 2:
            return ""
        lines = []
        this = "this vote" if v.recorded else "this resolution"
        for x in found:
            meta = f"{e(long_date(x.on))}, {e(outcome_words(x))}"
            if x.slug == v.slug:
                lines.append(f'<li aria-current="page"><strong>{e(x.name)}</strong> ({this})'
                             f'<span class="vote-index__meta">{meta}</span></li>')
            else:
                lines.append(f'<li><a href="{x.path}">{e(x.name)}</a>{_same_title_note(x, v)}'
                             f'<span class="vote-index__meta">{meta}</span></li>')
        voted = sum(1 for x in found if x.recorded and x.slug != v.slug)
        unvoted = sum(1 for x in found if not x.recorded and x.slug != v.slug)
        said = [_plural(voted, "other recorded vote", "other recorded votes")] if voted else []
        if unvoted:
            said.append(_plural(unvoted, "resolution adopted without a vote", "resolutions adopted without a vote"))
        one = len(found) - 1 == 1
        if self.catalog().adopted:
            missing = ("A year not listed had no resolution of this title in the UN’s data, or one that this site "
                       "does not match to it.")
        else:
            missing = ("A year with no recorded vote is not listed: the resolution may have been adopted without a "
                       "vote, or not at all.")
        return ('<h2 id="same-title">Others with the same title</h2>'
                f"<p>{e(' and '.join(said))} of the General Assembly {'has' if one else 'have'} this title, newest "
                "first, with this one among them. A resolution the Assembly adopts every year usually keeps its "
                "title, so these are often its earlier and later versions; some titles cover several different "
                f"resolutions, even in one session. {missing}</p>"
                f'<ul class="vote-index">{"".join(lines)}</ul>')

    def _record_held(self, v: Vote) -> bool | None:
        """Whether the site holds any statement from the plenary meetings of the vote's day; None where it holds none
        of the plenary record from that year on (before the 49th session, or a site with none of it loaded)."""
        folder = self.path.parent / "records" / "ga"
        held = sorted(int(p.stem) for p in folder.glob("*.parquet") if p.stem.isdigit()) if folder.exists() else []
        if not held or v.on.year < held[0]:
            return None
        path = folder / f"{v.on.year}.parquet"
        if not path.exists():
            return False
        n = self._con.execute(
            f"SELECT count(*) FROM read_parquet('{str(path).replace(chr(39), chr(39) * 2)}', union_by_name=true) "
            "WHERE date = ?", [v.on]).fetchone()[0]
        return bool(n)

    def _no_record_note(self, v: Vote) -> str:
        """Where the record of the vote's meeting is not in the site's data, so no explanation can be listed: a line
        that says so, rather than a page that looks as if nobody explained their vote (decision 57). Since 2025 the
        UN has issued many of the Assembly's meeting records long after the meeting (the 80th session's from its 38th
        meeting on were not issued by December 2026)."""
        if self._record_held(v) is not False:
            return ""
        meeting = f", {e(v.meeting)}," if v.meeting else ""
        late = (" The UN has issued many of the General Assembly’s meeting records since 2025 long after the meeting; "
                "this site reads each one in once it is issued." if v.on.year >= 2025 else "")
        return ('<h2 id="explanations">Explanations of vote</h2>'
                f'<p class="vote-no-record">The record of the meeting{meeting} is not yet in this site’s data, so '
                f"what delegations said in explanation of this vote can’t be listed here yet.{late}</p>")

    def hidden_page(self, slug: str, note: str) -> str | None:
        """What stands in place of a vote's page while a concern about it is decided (the impartiality policy,
        7.3): its name and the note, and nothing of the vote."""
        v = self.catalog().get(slug)
        if v is None:
            return None
        main = (f'<p class="crumbs"><a href="{INDEX_PATH}">{INDEX_NAME}</a></p><h1>{e(v.name)}</h1>'
                f'<p class="wts-note">{e(note)}</p>' + _named_aside(None))
        return self.page(title=f"{v.name} | {SITE_NAME}", description=f"General Assembly {self._kind(v)} {v.name}.",
                         path=v.path, trail=[(SITE_NAME, "/"), (INDEX_NAME, INDEX_PATH), (v.name, v.path)],
                         main=main, noindex=True)

    # Addresses

    def moved(self, rest: str) -> str | None:
        """The address a page asked for at another form of its address is sent to for good: a vote by its symbol
        in any case or spelling ("/votes/A/RES/79/123", "/votes/A-RES-79-123", ".../a-res-79-123/"), or by its UN
        Digital Library number ("/votes/4126622"), and a page's own address with ".html" (decision 46)."""
        asked = re.sub(r"(?:\.html)?/*$", "", rest.strip().strip("/"), flags=re.I)
        if not asked:
            return INDEX_PATH
        cat = self.catalog()
        if asked.isdigit() and asked in cat.by_undl:
            return cat.get(cat.by_undl[asked]).path  # type: ignore[union-attr]
        slug = slug_of(asked)
        if slug.startswith("session-") and slug.removeprefix("session-") in cat.sessions:
            return cat.sessions[slug.removeprefix("session-")].path
        found = cat.get(slug)
        return found.path if found is not None else None

    def sitemap(self, hidden: Callable[[str], bool] = lambda _: False) -> list[tuple[str, str]]:
        """Every page here, with the date of its newest vote (a date from the record, never a made-up one): the
        index, each session, each vote and each resolution adopted without a vote that is not hidden."""
        cat = self.catalog()
        out: list[tuple[str, str]] = []
        votes = cat.newest_first
        out.append((INDEX_PATH, votes[0].on.isoformat() if votes else ""))
        for kind in ("regular", "emergency", "special", "other"):
            out += [(s.path, max(v.on for v in s.votes + s.adopted).isoformat()) for s in cat.sessions_of(kind)]
        out += [(v.path, v.on.isoformat()) for v in votes if not hidden(v.path)]
        adopted = sorted(cat.adopted.values(), key=lambda v: (v.on, v.symbol), reverse=True)
        out += [(v.path, v.on.isoformat()) for v in adopted if not hidden(v.path)]
        return out
