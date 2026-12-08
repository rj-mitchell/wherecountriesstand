"""Find recorded votes on a question's subject, and how countries voted: the General Assembly's, and the Security
Council's (decision 30).

A vote is found by the words of its resolution's title, agenda item and subjects (a Council draft that was not
adopted, by its agenda item, and for a veto also the words "veto" and "vetoed"). Each vote found lists every
country's vote under the country's UN name on the day (China's seat to 25 October 1971 as the Republic of
China), so a briefing can set how countries voted beside what they said.
"""

from __future__ import annotations

import re
from datetime import date
from typing import Any

from wts_core.adapters.duckdb import shared

from wcs.config import Settings
from wcs.engine import Filters
from wcs.reference.countries import Countries, countries
from wcs.store.parquet import council_votes_path, votes_path

STOP = set("""a an and are as at be been by did do does for from had has have how in into is it its of on or over
said say says the their them they this those to was were what when where which who why will with would about
countries country states state nations united general assembly security council vote votes voted voting resolution
resolutions position positions stand stance since between res""".split())  # noqa: SIM905


# Symbols a question can name a vote by: a vote found by its symbol is the vote the question is about, whatever its
# words and dates (found in the audit run of 2 December 2026: "What is S/RES/2728 (2024) and who voted for it?" and
# "What happened to draft resolution S/2024/312?" were written with no vote among their sources).
COUNCIL_RESOLUTION = re.compile(r"\bS/RES/(\d{1,4})\s*\(\s*(\d{4})\s*\)|"
                                r"\bSecurity Council resolution (\d{1,4})\s*\(\s*(\d{4})\s*\)|"
                                r"\bresolution (\d{1,4})\s*\(\s*((?:19[4-9]|20[0-9])\d)\s*\)", re.I)
COUNCIL_RESOLUTION_BARE = re.compile(r"\bS/RES/(\d{1,4})\b(?!\s*\()", re.I)
COUNCIL_DRAFT = re.compile(r"\bS/((?:19[4-9]|20[0-9])\d)/(\d{1,4})\b")
ASSEMBLY_RESOLUTION = re.compile(r"\bA/RES/((?:ES-|S-)?\d{1,4}(?:/\d{1,4})?(?:\s*\((?:[IVXL]+|ES-[IVX]+|S-[IVX]+)\))?)",
                                 re.I)


def symbols_in(question: str) -> dict[str, list[str]]:
    """The vote symbols a question names, written as the votes data writes them, without spaces: Council resolutions
    ("S/RES/2728(2024)", or "S/RES/1325(" for one named without its year), Council drafts ("S/2024/312") and
    Assembly resolutions ("A/RES/ES-11/1")."""
    council = [f"S/RES/{a or c or e}({b or d or f})" for a, b, c, d, e, f in
               ((m.group(1), m.group(2), m.group(3), m.group(4), m.group(5), m.group(6))
                for m in COUNCIL_RESOLUTION.finditer(question))]
    council += [f"S/RES/{m.group(1)}(" for m in COUNCIL_RESOLUTION_BARE.finditer(question)]
    drafts = [f"S/{m.group(1)}/{m.group(2)}" for m in COUNCIL_DRAFT.finditer(question)]
    assembly = [f"A/RES/{re.sub(r'\s+', '', m.group(1)).upper()}" for m in ASSEMBLY_RESOLUTION.finditer(question)]
    return {"council": list(dict.fromkeys(council)), "drafts": list(dict.fromkeys(drafts)),
            "assembly": list(dict.fromkeys(assembly))}


# A document symbol in a question ("S/RES/2728 (2024)", "A/ES-10/L.30") is no subject word: its letters ("res") match
# every resolution's title ("res" is a stop word too, for the question's words as the built-in reading leaves them,
# "s res 2728"). Found in the confirming run of 2 December 2026, where "What is S/RES/2728 (2024)?" also
# brought six of the Council's latest votes, on Haiti, Sudan and the rest, to the model.
DOCUMENT_SYMBOL = re.compile(r"\b[A-Za-z]{1,3}(?:/[\w.\-]+)+(?:\s*\(\s*\d{4}\s*\))?")
# A question that asks about vetoes and names a permanent member: its vetoes are looked up by who cast them, not by
# words (found in the audit runs: "Why does America always protect Israel with its veto?" was answered with a veto of
# 2017 by China and Russia, and "Has France ever used its veto on its own?" without France's vetoes).
VETO = re.compile(r"\bveto(?:e?s|ed|ing)?\b", re.I)


def terms(text: str) -> list[str]:
    seen: list[str] = []
    for w in re.findall(r"[a-z][a-z'-]{2,}", DOCUMENT_SYMBOL.sub(" ", text or "").lower()):
        w = w.strip("'-")
        if w not in STOP and w not in seen:
            seen.append(w)
    return seen[:12]


def _symbol_is(column: str, symbol: str) -> str:
    """SQL: the column (a symbol, upper case and without spaces) is ``symbol``, or, for one ending in "(", begins
    with it; an Assembly resolution's symbol also matches with a part letter after it ("A/RES/181(II)[A]")."""
    s = symbol.upper().replace("'", "''")
    if s.endswith("("):
        return f"starts_with({column}, '{s}')"
    return f"({column} = '{s}' OR starts_with({column}, '{s}['))"


class VoteFinder:
    def __init__(self, settings: Settings, reference: Countries | None = None):
        self.settings = settings
        self.countries = reference or countries()
        self.path = votes_path(settings.parquet_dir)
        self.council_path = council_votes_path(settings.parquet_dir)
        # one per site, used by every request's thread: each thread gets its own cursor, so two questions at once
        # never read each other's results
        self.con = shared()

    def available(self) -> bool:
        return self.path.exists()

    def council_available(self) -> bool:
        return self.council_path.exists()

    def find(self, text: str, filters: Filters, limit: int = 3, every_word: bool = False,
             body: str = "General Assembly", symbols: list[str] | None = None) -> list[dict[str, Any]]:
        """Resolutions whose title, agenda item or subjects contain the words of ``text`` (whole words, or their
        start: "sanction" finds "sanctions"; found in real briefings: "rise" was matching "enterprises").
        ``every_word``: all of them, for a vote shown alongside statements when the question did not ask about
        votes. ``symbols``: instead, the resolutions with these symbols (``symbols_in``), whatever their dates."""
        words = terms(text)
        if body == "Security Council":
            return self.find_council(words, filters, limit, every_word)
        if not (words or symbols) or not self.available():
            return []
        need = len(words) if every_word or len(words) <= 2 else max(2, (len(words) + 1) // 2)
        hits = " + ".join(f"(CASE WHEN regexp_matches(haystack, '\\b{re.escape(w).replace(chr(39), chr(39) * 2)}') "
                          f"THEN 1 ELSE 0 END)" for w in words) or "0"
        match = f"{hits} >= {need}"
        if symbols:
            filters = Filters()
            match = "(" + " OR ".join(_symbol_is("symbol", x) for x in symbols) + ")"
        clauses, params = [], []
        if filters.date_from:
            clauses.append("date >= ?")
            params.append(filters.date_from)
        if filters.date_to:
            clauses.append("date <= ?")
            params.append(filters.date_to)
        where = ("WHERE " + " AND ".join(clauses)) if clauses else ""
        rows = self.con.execute(f"""
            WITH res AS (
              SELECT undl_id, any_value(resolution) resolution, any_value(date) date, any_value(title) title,
                     upper(regexp_replace(coalesce(any_value(resolution), ''), '\\s+', '', 'g')) symbol,
                     any_value(agenda_title) agenda_title, any_value(meeting) meeting, any_value(total_yes) total_yes,
                     any_value(total_no) total_no, any_value(total_abstentions) total_abstentions,
                     any_value(total_non_voting) total_non_voting, any_value(url) url,
                     lower(concat_ws(' ', any_value(title), any_value(agenda_title), any_value(subjects))) haystack
              FROM read_parquet('{self.path}') {where} GROUP BY undl_id)
            SELECT *, {hits} AS hits FROM res WHERE {match}
            ORDER BY hits DESC, date DESC, undl_id LIMIT {int(limit)}""", params).fetchall()
        cols = [d[0] for d in self.con.description]
        out = []
        for row in rows:
            v = dict(zip(cols, row, strict=True))
            v.pop("haystack", None)
            v.pop("symbol", None)
            v["title"] = re.sub(r"\s*:\s*resolution\s*/\s*adopted by the General Assembly\.?$", "", v["title"] or "")
            v["votes"] = self.votes_on(v["undl_id"], v["date"])
            out.append(v)
        return out

    @staticmethod
    def _hits(words: list[str]) -> str:
        return " + ".join(f"(CASE WHEN regexp_matches(haystack, '\\b{re.escape(w).replace(chr(39), chr(39) * 2)}') "
                          f"THEN 1 ELSE 0 END)" for w in words)

    # The Council often votes on several drafts at one meeting, so votes tie on words and date; without a fixed order
    # the same question got a different three each time. Ties go to what the Council did (a resolution adopted, then a
    # draft vetoed), then to drafts that failed for want of votes, then in the order of their symbols.
    COUNCIL_TIES = ("CASE WHEN outcome = 'adopted' THEN 0 WHEN reason = 'veto' THEN 1 ELSE 2 END, "
                    "length(vote_id), vote_id")

    def find_council(self, words: list[str], filters: Filters, limit: int, every_word: bool,
                     symbols: dict[str, list[str]] | None = None,
                     vetoed_by: list[str] | None = None) -> list[dict[str, Any]]:
        """Security Council votes (resolutions and drafts not adopted) whose description, agenda item or subjects
        contain the words, as ``find`` does for the General Assembly's. ``symbols``: instead, the votes on these
        resolutions and drafts (``symbols_in``), whatever their dates. ``vetoed_by``: instead, the drafts these
        permanent members vetoed within the dates, those with most of the words first, then the latest."""
        if not (words or symbols or vetoed_by) or not self.council_available():
            return []
        need = len(words) if every_word or len(words) <= 2 else max(2, (len(words) + 1) // 2)
        # a place the question names ("the war in Ukraine") is enough with it: the Council's agenda items name the
        # place ("Maintenance of peace and security of Ukraine"), not the question's other words
        places = [w for w in words if self.countries.resolve(w)]
        if places and not every_word:
            need = min(need, max(1, need - 1))
        clauses, params = [], []
        if filters.date_from:
            clauses.append("date >= ?")
            params.append(filters.date_from)
        if filters.date_to:
            clauses.append("date <= ?")
            params.append(filters.date_to)
        where = ("WHERE " + " AND ".join(clauses)) if clauses else ""
        path = str(self.council_path).replace("'", "''")
        hits = self._hits(words) or "0"
        place_clause = f" AND ({self._hits(places)}) >= 1" if places and not every_word else ""
        match = f"{hits} >= {need}{place_clause}"
        if vetoed_by:
            match = "list_has_any(vetoed_by, [" + ", ".join(
                "'" + c.replace("'", "''") + "'" for c in vetoed_by) + "])"
        if symbols:
            where, params = "", []
            match = "(" + " OR ".join([_symbol_is("symbol", x) for x in symbols.get("council", [])] +
                                      [_symbol_is("draft_symbol", x) for x in symbols.get("drafts", [])]) + ")"
        rows = self.con.execute(f"""
            WITH res AS (
              SELECT vote_id, any_value(outcome) outcome, any_value(reason) reason, any_value(what) what,
                     any_value(coalesce(resolution, draft)) resolution, any_value(date) date, any_value(title) title,
                     any_value(agenda) agenda_title, any_value(meeting) meeting, any_value(total_yes) total_yes,
                     any_value(total_no) total_no, any_value(total_abstentions) total_abstentions,
                     any_value(total_non_voting) total_non_voting, any_value(result) result,
                     any_value(vetoed_by) vetoed_by, any_value(modality) modality, any_value(url) url,
                     upper(regexp_replace(coalesce(any_value(resolution), ''), '\\s+', '', 'g')) symbol,
                     upper(regexp_replace(coalesce(any_value(draft), ''), '\\s+', '', 'g')) draft_symbol,
                     lower(concat_ws(' ', any_value(title), any_value(agenda), any_value(subjects),
                                     CASE WHEN any_value(reason) = 'veto' THEN 'veto vetoed draft not adopted'
                                          WHEN any_value(outcome) = 'not adopted' THEN 'draft not adopted' END)) haystack
              FROM read_parquet('{path}') {where} GROUP BY vote_id)
            SELECT *, {hits} AS hits FROM res WHERE {match}
            ORDER BY hits DESC, date DESC, {self.COUNCIL_TIES} LIMIT {int(limit)}""", params).fetchall()
        cols = [d[0] for d in self.con.description]
        out = []
        for row in rows:
            v = dict(zip(cols, row, strict=True))
            for k in ("haystack", "symbol", "draft_symbol"):
                v.pop(k, None)
            from wcs.api.council_votes import resolution_title

            v["body"] = "Security Council"
            v["title"] = resolution_title(v["title"], v["agenda_title"]) if v["outcome"] == "adopted" else \
                (v["agenda_title"] or "")
            v["vetoed_by"] = [self.countries.name_on(c, v["date"]) for c in v["vetoed_by"] or []]
            v["votes"] = self.council_votes_on(v["vote_id"], v["date"])
            out.append(v)
        return out

    def by_symbol(self, question: str, limit: int = 6) -> list[dict[str, Any]]:
        """The votes a question names by symbol (``symbols_in``): the Assembly's, then the Council's."""
        named = symbols_in(question)
        out: list[dict[str, Any]] = []
        if named["assembly"]:
            out += self.find("", Filters(), limit, symbols=named["assembly"])
        if named["council"] or named["drafts"]:
            out += self.find_council([], Filters(), limit, False, symbols=named)
        return out[:limit]

    def vetoes(self, question: str, codes: list[str], filters: Filters, limit: int = 6) -> list[dict[str, Any]]:
        """For a question about vetoes (``VETO``), the drafts that the countries it names (``codes``) vetoed, within
        its dates, those on its subject first. Nothing for a question that does not ask about vetoes."""
        if not codes or not VETO.search(question):
            return []
        return self.find_council(terms(question), filters, limit, False, vetoed_by=list(dict.fromkeys(codes)))

    def council_votes_on(self, vote_id: str, on: date) -> dict[str, list[str]]:
        path = str(self.council_path).replace("'", "''")
        rows = self.con.execute(f"SELECT country_code, vote FROM read_parquet('{path}') WHERE vote_id = ? AND "
                                "country_code IS NOT NULL AND coalesce(modality, '') <> 'Without Vote'",
                                [vote_id]).fetchall()
        out: dict[str, list[str]] = {}
        for code, vote in rows:
            out.setdefault(vote, []).append(self.countries.name_on(code, on))
        return {k: sorted(v) for k, v in out.items()}

    def codes_on(self, undl_id: str) -> dict[str, list[str]]:
        """How each Member State voted on a General Assembly vote: "Y", "N", "A", "X" to their codes."""
        if not self.available():
            return {}
        rows = self.con.execute(f"SELECT country_code, vote FROM read_parquet('{self.path}') WHERE undl_id = ? AND "
                                "country_code IS NOT NULL", [undl_id]).fetchall()
        out: dict[str, list[str]] = {}
        for code, vote in rows:
            out.setdefault(vote, []).append(code)
        return out

    def votes_on(self, undl_id: str, on: date) -> dict[str, list[str]]:
        rows = self.con.execute(f"SELECT country_code, vote FROM read_parquet('{self.path}') WHERE undl_id = ?",
                                [undl_id]).fetchall()
        out: dict[str, list[str]] = {}
        for code, vote in rows:
            out.setdefault(vote, []).append(self.countries.name_on(code, on))
        return {k: sorted(v) for k, v in out.items()}
