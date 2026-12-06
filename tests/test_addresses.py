"""Every page's address is without ".html" (the owner, 5 December 2026; docs/DECISIONS.md, 46), and the pages that
moved on the same day (decision 48: Press to Use it, Terms and Accessibility to The small print) are reached from
every form of their old addresses in one step.

Over a site with every kind of page (the site's own pages, the General Assembly's and the Security Council's votes, a
topic briefing and the country pages): each page in the sitemaps is served at its address with a 200, and its
canonical link and link preview give that address; the same address with ".html" is sent there with one 301,
keeping the query; and no link on any page is to an address with ".html", or to one that is sent somewhere else or
not found.
"""

import re
from urllib.parse import urlsplit

import pyarrow.parquet as pq
import pytest
from conftest import speech
from test_api import make
from test_council_votes import council_data
from test_country_pages import TODAY, older_votes, records, sample_topic
from test_pipeline import D, FakeClient
from test_votes import votes_file
from wts_core.adapters.hashing import HashingEmbedder

from wcs.config import load_settings
from wcs.index.build import Indexer, embed_pending
from wcs.reference.countries import countries
from wcs.store.parquet import votes_path, write_by_year, write_votes

BASE = "https://countries.example"
SITEMAPS = ("pages", "votes", "council-votes", "topics", "countries")


@pytest.fixture(scope="module")
def pages(tmp_path_factory):
    """The site with every kind of page, and every page in its sitemaps with its text: fetched once for the module,
    as there are some hundreds."""
    mp = pytest.MonkeyPatch()
    mp.setenv("WCS_DATA_DIR", str(tmp_path_factory.mktemp("addresses") / "data"))
    mp.setenv("WCS_SITE_URL", BASE)
    # the indexed fixture's settings and records (tests/test_pipeline.py), once for the module
    settings = load_settings(**{"embedding.backend": "hashing", "embedding.dim": 64, "live.gd_bundled": ""})
    write_by_year(settings.parquet_dir, "sc", [
        speech("sc:S/PV.9000:0005", D, "KEN", "Kenya says climate finance for adaptation is too slow.", n=5),
        speech("sc:S/PV.9000:0006", D, "FJI", "Fiji warns climate finance must reach small islands.",
               participant="guest", n=6, language="French")])
    idx = Indexer(settings, countries())
    idx.index_all()
    embed_pending(settings, idx.index, idx.state, HashingEmbedder(64))
    votes_file(settings)
    rows = pq.read_table(votes_path(settings.parquet_dir)).to_pylist()
    write_votes(settings.parquet_dir, rows + older_votes())
    records(settings)
    council_data(settings)
    sample_topic.write(settings.data_dir)
    api, _ = make(settings, FakeClient(), requests_per_minute=100_000)
    api.app.state.countries.today = lambda: TODAY
    paths = ["/"]
    for name in SITEMAPS:
        xml = api.get(f"/sitemap-{name}.xml").text
        paths += [loc.removeprefix(BASE) or "/" for loc in re.findall(r"<loc>(.*?)</loc>", xml)]
    paths = list(dict.fromkeys(paths))
    texts = {}
    for path in paths:
        r = api.get(path, follow_redirects=False)
        assert r.status_code == 200, path
        texts[path] = r.text
    yield api, texts
    mp.undo()


def test_every_page_has_every_kind_and_its_address_has_no_html(pages):
    _, texts = pages
    paths = set(texts)
    for kind in ("/about", "/methodology", "/votes", "/votes/a-res-79-81", "/votes/session-79",
                 "/security-council-votes", "/security-council-votes/2024", "/votes/s-2024-239", "/topics",
                 "/topics/war-in-ukraine", "/countries", "/countries/ita", "/countries/gbr/votes",
                 "/countries/usa/security-council-votes"):
        assert kind in paths, kind
    assert not [p for p in paths if p.endswith(".html") or (p != "/" and p.endswith("/"))]


def test_every_pages_canonical_link_and_link_preview_give_its_address_without_html(pages):
    _, texts = pages
    for path, text in texts.items():
        assert re.findall(r'<link rel="canonical" href="([^"]*)">', text) == [BASE + path], path
        assert re.findall(r'<meta property="og:url" content="([^"]*)">', text) == [BASE + path], path
        for item in re.findall(r'"item": "([^"]*)"', text):  # the breadcrumbs, where a page has them
            assert not item.endswith(".html"), (path, item)


def test_every_old_address_with_html_is_sent_to_the_address_in_one_step(pages):
    api, texts = pages
    for path in texts:
        old = "/index.html" if path == "/" else f"{path}.html"
        for method in (api.get, api.head):
            r = method(old, follow_redirects=False)
            assert (r.status_code, r.headers["location"]) == (301, path), old
        # with its query kept, and the address it is sent to is the page itself: no second step
        r = api.get(f"{old}?from=old", follow_redirects=False)
        assert r.headers["location"] == f"{path}?from=old", old
        assert api.get(r.headers["location"], follow_redirects=False).status_code == 200, old


def test_no_link_on_any_page_is_to_an_address_with_html_or_one_that_moves(pages):
    """Every link to the site itself, in every page's text (its header, footer, body and head), is to a page's own
    address: never with ".html", never sent on by a redirect, and never not found. Asked once each."""
    api, texts = pages
    own = re.compile(r'(?:href|src|content)="((?:' + re.escape(BASE) + r')?/[^"/][^"]*|/)"')
    found: dict[str, str] = {}
    for path, text in texts.items():
        for link in own.findall(text):
            parts = urlsplit(link.replace("&amp;", "&"))
            found.setdefault(parts.path or "/", path)
    with_html = sorted(p for p in found if p.endswith(".html"))
    assert with_html == [], with_html
    moved = {}
    for target, on in sorted(found.items()):
        if target.startswith(("/api/", "/b/")):
            continue  # the API, and a briefing's address, which pages link only in examples
        r = api.get(target, follow_redirects=False)
        if r.status_code != 200:
            moved[target] = (r.status_code, on)
    assert moved == {}


def test_an_old_link_to_a_section_of_a_page_lands_on_it():
    """A link such as /about.html#licences: the part after "#" is never sent to the server, so the browser keeps it
    across the redirect and lands on the section of the page at its new address (/about). The sections that old
    links name are still there."""
    from wcs.api.app import SITE_DIR

    for page, section in (("about", "licences"), ("about", "ai-briefings"), ("methodology", "ai-briefings"), ("methodology", "checked"),
                          ("methodology", "record"), ("corrections", "report"), ("use-it", "cite"),
                          ("small-print", "terms"), ("small-print", "reuse"), ("small-print", "accessibility")):
        assert f'id="{section}"' in (SITE_DIR / f"{page}.html").read_text(encoding="utf-8"), (page, section)


MOVED = {"/press": "/use-it", "/terms": "/small-print", "/accessibility": "/small-print#accessibility",
         "/developers": "/data"}


@pytest.mark.parametrize("old, new", MOVED.items())
def test_a_page_that_moved_is_reached_from_every_form_of_its_old_address_in_one_step(pages, old, new):
    """/press, /press.html, /press/ and /press.html/ are each sent to /use-it with one 301, keeping the query (before
    the section, where the new address names one), and the address they are sent to is the page itself."""
    api, texts = pages
    path, _, section = new.partition("#")
    assert path in texts  # in the sitemap, served with a 200
    for form in (old, f"{old}.html", f"{old}/", f"{old}.html/"):
        for method in (api.get, api.head):
            r = method(form, follow_redirects=False)
            assert (r.status_code, r.headers["location"]) == (301, new), form
        r = api.get(f"{form}?from=old", follow_redirects=False)
        assert r.headers["location"] == f"{path}?from=old" + (f"#{section}" if section else ""), form
        assert api.get(r.headers["location"].partition("#")[0], follow_redirects=False).status_code == 200, form
    # the old page is in no sitemap, and no page links it
    assert old not in texts
    assert not [p for p, text in texts.items() if f'href="{old}"' in text or f'href="{old}#' in text]


def test_the_footer_has_the_familys_links_without_a_rewrite(pages):
    """The kit's footer (2.8.0) gives this site's pages without ".html" itself: the server's rewrite of such links
    (OWN_HTML_LINK) is kept as a guard, and has nothing to do."""
    from wcs.api.app import OWN_HTML_LINK, SITE_DIR

    footer = (SITE_DIR / "family" / "footer.html").read_text(encoding="utf-8")
    assert not OWN_HTML_LINK.search(footer)
    _, texts = pages
    for link in ("/about", "/methodology", "/use-it", "/corrections", "/privacy", "/small-print", "/status"):
        assert f'<a href="{link}">' in texts["/votes"], link
    assert 'Made by <a href="https://wheretheystand.uk/about#rob-mitchell">Rob Mitchell</a>' in texts["/votes"]


def test_the_home_page_shows_the_latest_vote_beside_the_question_box(pages):
    """The latest vote in the General Assembly or the Security Council (decision 48), written by the server into the
    kit's wts-live strip beside the question box, so it is there without a script: its body and date, what it was
    on, its result in the record's words, and a link to its page, which is served."""
    api, texts = pages
    home = texts["/"]
    live = home[home.index('<aside class="wts-live home-live"'):]
    live = live[:live.index("</aside>")]
    assert home.index('<form class="wts-ask"') < home.index('<aside class="wts-live home-live"') \
        < home.index('<section class="wts-proof')
    assert '<h2 class="wts-live__label" id="latest-vote-head">Latest vote at the UN</h2>' in live
    meta = re.search(r'<p class="wts-live__meta">([^<]+)</p>', live)[1]
    assert re.fullmatch(r"(Security Council|General Assembly), \d{1,2} [A-Z][a-z]+ \d{4}", meta), meta
    link = re.search(r'<p class="wts-live__title"><a href="(/votes/[a-z0-9-]+)">', live)[1]
    assert link in texts and "<script" not in live
    # the newest of all the votes in the two files (the Council's on a day both voted)
    body, on = meta.split(", ", 1)
    newest = max([*api.app.state.votes.catalog().newest_first[:1], *api.app.state.council.catalog().newest_first[:1]],
                 key=lambda v: (v.on, v in api.app.state.council.catalog().newest_first))
    assert link == newest.path


def test_humans_txt_names_the_maker_and_the_source(pages):
    api, _ = pages
    r = api.get("/humans.txt")
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/plain")
    assert "Maker: Rob Mitchell" in r.text and "https://github.com/rj-mitchell/wherecountriesstand" in r.text
