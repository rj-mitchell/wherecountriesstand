"""Which places have a page on Where Lives Stand, the sister site of quality-of-life figures (decision 55).

A country's page here, and the links offered after a briefing, link to the place's page there
(``https://wherelivesstand.com/country/<ISO-3>``) only when both hold: the place is one Where Lives Stand covers by
this site's rule (the Member States, the State of Palestine and Kosovo; not the Holy See, for which it has no figures,
nor the former Member States; decision 29), and its code is in ``data_static/lives_pages.txt``, the committed copy of
that site's list of pages. Tuvalu is a Member State with no page there, so it has no link. tests/test_lives_pages.py
fails if a place the rule would link to is missing from the list and not named in ``NO_PAGE``, so a link never leads
nowhere and a change on that site is noticed.
"""

from __future__ import annotations

from functools import cache
from pathlib import Path

from wcs.config import STATIC_DIR

LIVES = "https://wherelivesstand.com/country/"

# Places the rule covers that Where Lives Stand has no page for, and why (checked by the tests)
NO_PAGE = {"TUV": "Tuvalu: no page on Where Lives Stand (the owner, 7 December 2026)"}


@cache
def lives_pages(static_dir: Path = STATIC_DIR) -> frozenset[str]:
    """The ISO-3 codes of the places with a page on Where Lives Stand."""
    lines = (static_dir / "lives_pages.txt").read_text(encoding="utf-8").splitlines()
    return frozenset(line.strip() for line in lines if line.strip() and not line.startswith("#"))


def covered(code: str, kind: str) -> bool:
    """Whether this site's rule says Where Lives Stand covers the place (decision 29), before its list is read."""
    return kind in ("member_state", "other_state") or code == "PSE"


def on_lives(code: str, kind: str) -> bool:
    """Whether to link the place to its page on Where Lives Stand."""
    return covered(code, kind) and code in lives_pages() and code not in NO_PAGE
