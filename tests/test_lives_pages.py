"""Links to Where Lives Stand go only to pages it has (decision 55): every place this site's rule would link to is on
the committed copy of that site's list of pages (data_static/lives_pages.txt), or named in NO_PAGE with its reason,
so a link never leads nowhere; Tuvalu and the Holy See are not linked."""

from wcs.reference.countries import countries
from wcs.reference.lives import NO_PAGE, covered, lives_pages, on_lives


def test_every_linked_place_is_on_lives_list():
    pages = lives_pages()
    assert len(pages) > 150 and all(len(c) == 3 and c.isupper() for c in pages)
    missing = {c.code for c in countries().by_code.values() if covered(c.code, c.kind) and c.code not in pages}
    # a place missing from the list must be named, with its reason, so a change on that site is noticed here
    assert missing == set(NO_PAGE), missing
    # and a place named as having no page must really have none, so the exception is dropped when it gets one
    assert not set(NO_PAGE) & pages


def test_tuvalu_and_the_holy_see_are_not_linked():
    kinds = {c.code: c.kind for c in countries().by_code.values()}
    assert kinds["TUV"] == "member_state" and not on_lives("TUV", kinds["TUV"])
    assert not on_lives("VAT", kinds["VAT"])
    assert on_lives("GBR", kinds["GBR"]) and on_lives("PSE", kinds["PSE"]) and on_lives("XKX", kinds["XKX"])
