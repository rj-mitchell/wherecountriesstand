"""A page for each General Assembly recorded vote, each session's list and their index (decision 26)."""

import json
import re
from datetime import date

import pyarrow.parquet as pq
import pytest
from test_api import make
from test_pipeline import FakeClient, indexed  # noqa: F401  (the fixture)

from wcs.api.votes import catalog_of, clean_title, result_words, session_of, slug_of
from wcs.store.parquet import votes_path, write_votes

UKRAINE = "4045155"
PALESTINE = "4069004"


def vote(undl_id, symbol, on, title, how, **kw):
    """One vote as the UN's voting data has it: a row for each Member State listed."""
    totals = {k: sum(1 for v in how.values() if v == k) for k in "YNAX"}
    return [{"undl_id": undl_id, "country_code": code, "country_name": code, "vote": v, "date": on,
             "session": kw.get("session", 76), "resolution": symbol, "draft": kw.get("draft", "A/ES-11/L.1"),
             "meeting": kw.get("meeting", "A/ES-11/PV.5"), "title": title, "agenda_title": kw.get("agenda"),
             "subjects": None, "vote_note": kw.get("note"), "total_yes": totals["Y"], "total_no": totals["N"],
             "total_abstentions": totals["A"], "total_non_voting": totals["X"], "total_ms": len(how),
             "url": f"https://digitallibrary.un.org/record/{undl_id}"} for code, v in how.items()]


def votes_file(settings):
    rows = vote(UKRAINE, "A/RES/ES-11/1", date(2022, 3, 2),
                "Aggression against Ukraine : resolution / adopted by the General Assembly",
                {"GBR": "Y", "FRA": "Y", "KEN": "Y", "RUS": "N", "BLR": "N", "CHN": "A", "IND": "A", "VEN": "X"},
                session=None, agenda="Letter from the Permanent Representative of Ukraine.",
                draft="A/ES-11/L.1|A/ES-11/L.1/Add.1")
    rows += vote(PALESTINE, "A/RES/79/81", date(2024, 12, 3),
                 "Peaceful settlement of the question of Palestine : resolution / adopted by the General Assembly",
                 {"GBR": "A", "FRA": "Y", "KEN": "Y", "USA": "N", "PRK": "Y", "CIV": "Y", "TUR": "Y"},
                 session=79, draft="A/79/L.24", meeting="A/79/PV.45", agenda="Question of Palestine.")
    # a record with no vote listed for anyone: no table, so no page
    rows += [{**rows[0], "undl_id": "1", "resolution": "A/RES/1/1", "vote": None}]
    write_votes(settings.parquet_dir, rows)


@pytest.fixture
def site(indexed, monkeypatch):  # noqa: F811
    monkeypatch.setenv("WCS_SITE_URL", "https://countries.example")
    votes_file(indexed)
    api, _ = make(indexed, FakeClient(), requests_per_minute=1000)
    return api


def title_of(page: str) -> str:
    return re.search(r"<title>(.*?)</title>", page, re.S)[1]


def test_a_vote_has_a_page_of_its_own(site):
    r = site.get("/votes/a-res-es-11-1")
    assert r.status_code == 200 and r.headers["cache-control"] == "no-cache"
    page = r.text
    assert title_of(page) == "A/RES/ES-11/1: Aggression against Ukraine | Where Countries Stand"
    assert re.findall(r"<h1[ >].*?</h1>", page) == ["<h1>A/RES/ES-11/1: Aggression against Ukraine</h1>"]
    assert '<link rel="canonical" href="https://countries.example/votes/a-res-es-11-1">' in page
    assert '<meta property="og:url" content="https://countries.example/votes/a-res-es-11-1">' in page
    assert "noindex" not in page and "__SITE__" not in page and "<!--#" not in page and "<!--statements" not in page
    # the date in full, the session from the symbol, the meeting, and the result in the UN's words
    assert "on 2 March 2022, at its 11th emergency special session: adopted by 3 votes to 2, with 2 abstentions." \
           in page and "1 Member State did not vote." in page
    assert '<a href="/votes/session-es-11">11th emergency special session</a>' in page
    # what such a vote does, under the result, in the owner's words (answer 13 of the plan of 8 December 2026)
    assert ("1 Member State did not vote.</p><p class=\"vote-binding\">General Assembly resolutions are "
            "recommendations. They don’t bind member states, except on the UN’s own budget and workings.</p>") in page
    # the UN's record of it: the resolution and the meeting through undocs.org, and the Digital Library's record
    for link in ('href="https://undocs.org/en/A/RES/ES-11/1"', 'href="https://undocs.org/en/A/ES-11/PV.5"',
                 'href="https://undocs.org/en/A/ES-11/L.1"', 'href="https://undocs.org/en/A/ES-11/L.1/Add.1"', f'href="https://digitallibrary.un.org/record/{UKRAINE}"'):
        assert link in page, link
    assert "<dt>Drafts</dt>" in page and "|" not in page[page.index("<main"):page.index("</main>")]
    # the totals, and every country under how it voted, by the UN's name for it on the day, alphabetically
    assert '<tr><th scope="row">In favour</th><td>3</td></tr>' in page
    assert '<tr><th scope="row">Not voting</th><td>1</td></tr>' in page
    assert "Totals, of 8 Member States listed" in page
    lists = dict(re.findall(r'<h3 id="[a-z-]+">(.*?)</h3><ul class="vote-list"[^>]*>(.*?)</ul>', page))
    # each linked to the country's page (decision 29)
    lists = {k: re.sub(r'<a href="/countries/[a-z]{3}">(.*?)</a>', r"\1", v) for k, v in lists.items()}
    assert lists == {"In favour (3)": "<li>France</li><li>Kenya</li><li>United Kingdom of Great Britain and Northern Ireland</li>",
                     "Against (2)": "<li>Belarus</li><li>Russian Federation</li>",
                     "Abstaining (2)": "<li>China</li><li>India</li>",
                     "Not voting (1)": "<li>Venezuela (Bolivarian Republic of)</li>"}
    assert '<li><a href="/countries/gbr">United Kingdom of Great Britain and Northern Ireland</a></li>' in page
    # votes are counts in words, never coloured (docs/DESIGN.md)
    assert "green" not in page and "red;" not in page


def test_a_vote_page_carries_only_breadcrumbs_and_the_site_furniture(site):
    page = site.get("/votes/a-res-79-81").text
    found = re.findall(r'<script type="application/ld\+json">(.*?)</script>', page, re.S)
    # the family kit's publisher block (every page, kit 2.5.0), then the page's breadcrumbs
    assert len(found) == 2 and "WebSite" in {x["@type"] for x in json.loads(found[0])["@graph"]}
    data = json.loads(found[1])
    assert data == {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": "Where Countries Stand", "item": "https://countries.example/"},
        {"@type": "ListItem", "position": 2, "name": "Recorded votes in the General Assembly",
         "item": "https://countries.example/votes"},
        {"@type": "ListItem", "position": 3, "name": "A/RES/79/81: Peaceful settlement of the question of Palestine",
         "item": "https://countries.example/votes/a-res-79-81"}]}
    assert "<script src=" not in page  # written on the server: nothing to fetch
    assert '<a class="wts-endorse" href="https://wheretheystand.uk/">' in page and '<nav class="wts-shelf"' in page
    footer = page[page.index('<nav aria-label="About this site">'):]
    assert re.findall(r'href="([^"]+)"', footer[:footer.index("</nav>")]) == [
        "/about", "/methodology", "/use-it", "/corrections", "/privacy", "/small-print", "/status",
        "https://github.com/rj-mitchell/wherecountriesstand"]
    menu = page[page.index('<nav class="sections wts-nav"'):]
    assert re.findall(r'href="([^"]+)"', menu[:menu.index("</nav>")]) == ["/", "/topics", "/countries",
                                                                         "/votes", "/about"]
    assert '<link rel="stylesheet" href="/styles.css?v=' in page
    assert "Côte d’Ivoire" in page and "Democratic People’s Republic of Korea" in page and "Türkiye" in page
    assert " · " not in page and " — " not in page


def test_a_vote_page_says_how_to_reply_if_you_are_named(site):
    page = site.get("/votes/a-res-79-81").text
    side = page[page.index('<aside class="vote-side'):]
    assert "<h2 id=\"named-head\">If you’re named</h2>" in side
    assert '<a href="/named">If you’re named on this site</a>' in side
    assert '<a href="/corrections?kind=statement&amp;page=/votes/a-res-79-81#report">Add a statement</a>' \
           in side
    assert "We reply within 5 working days, and decide within 20 working days." in side
    named = site.get("/named").text
    assert '<a href="/votes">pages for each recorded vote</a>' in named
    assert "beside the briefing or the vote it is about" in named


def test_a_statement_sits_beside_a_vote_and_a_hidden_vote_shows_only_its_note(site):
    replies = site.app.state.replies
    body = {"page": "https://wherecountriesstand.com/votes/a-res-79-81", "name": "Ms. Amina Odhiambo",
            "role": "Deputy Permanent Representative of Kenya to the United Nations",
            "text": "Kenya voted in favour, as it has since 1993.", "link": "https://undocs.org/en/A/79/PV.45",
            "email": "press@kenyamission.example"}
    r = site.post("/api/statements", json=body)
    assert r.status_code == 200
    assert site.post("/api/statements", json={**body, "page": "/votes/a-res-99-1"}).status_code == 422
    assert site.post("/api/statements", json={**body, "page": "/votes/session-79"}).status_code == 422
    assert "Statement from" not in site.get("/votes/a-res-79-81").text  # held until it is confirmed
    replies.publish(r.json()["id"], checked="Replied from the mission's published address.", about="KEN")
    page = site.get("/votes/a-res-79-81").text
    assert re.search(r'<section class="statement" aria-labelledby="statement-\d+" data-nosnippet><h2 '
                     r'class="statement__head" id="statement-\d+">Statement from Ms\. Amina Odhiambo, \d{1,2} '
                     r'[A-Z][a-z]+ \d{4}</h2>', page)
    assert "In their own words. Not checked or endorsed by Where Countries Stand." in page
    for asked in ("/votes/a-res-79-81", "/votes/a-res-79-81.html"):  # its address, or its old one with ".html"
        assert site.get("/api/statements", params={"page": asked}).json()["statements"][0][
            "page"] == "/votes/a-res-79-81"
    assert "Statement from" not in site.get("/votes/a-res-es-11-1").text
    # hidden while a concern is decided: its name and the note, nothing of the vote, and out of the sitemap
    replies.hide("https://wherecountriesstand.com/votes/A-RES-79-81.html", "Hidden while a concern is decided.")
    hidden = site.get("/votes/a-res-79-81")
    assert hidden.status_code == 200 and "Hidden while a concern is decided." in hidden.text
    assert "noindex" in hidden.text and "Kenya" not in hidden.text and "Statement from" not in hidden.text
    assert "/votes/a-res-79-81</loc>" not in site.get("/sitemap-votes.xml").text
    replies.unhide("/votes/a-res-79-81")
    assert "Statement from" in site.get("/votes/a-res-79-81").text


def test_no_two_vote_pages_share_a_title():
    """The lesson of Where Councils Stand's decision 28: every page's title and heading is its own, even where two
    votes in the record share a symbol, or a symbol and a day."""
    def row(undl_id, symbol, on, title="Question of Palestine : resolution / adopted by the General Assembly"):
        return (undl_id, symbol, on, 41, "A/41/PV.94", None, title, None, None, 1, 1, 0, 0, 2, "", 1, 1, 0, 0)
    cat = catalog_of([row("1", "A/RES/41/60A", date(1986, 12, 3)), row("2", "A/RES/41/60A", date(1986, 12, 4)),
                      row("3", "A/RES/41/60A", date(1986, 12, 4)), row("4", "A/RES/41/61", date(1986, 12, 4)),
                      row("5", "A/RES/42/1", date(1987, 10, 1))])
    titles = [v.page_title for v in cat.votes.values()]
    headings = [v.heading for v in cat.votes.values()]
    paths = [v.path for v in cat.votes.values()]
    assert len(set(titles)) == len(set(headings)) == len(set(paths)) == 5
    assert cat.votes["a-res-41-60a"].name == "A/RES/41/60A, 3 December 1986"  # the earliest keeps the address
    assert {v.name for v in cat.votes.values()} >= {"A/RES/41/60A, 4 December 1986, UN Digital Library record 2",
                                                     "A/RES/41/60A, 4 December 1986, UN Digital Library record 3"}
    assert cat.votes["a-res-41-61"].name == "A/RES/41/61"


def test_no_two_pages_on_the_site_share_a_title(site):
    seen = {}
    paths = ["/votes"] + [loc.removeprefix("https://countries.example") for loc in
                               re.findall(r"<loc>(.*?)</loc>", site.get("/sitemap-votes.xml").text)]
    paths += [loc.removeprefix("https://countries.example") or "/" for loc in
              re.findall(r"<loc>(.*?)</loc>", site.get("/sitemap-pages.xml").text)]
    for path in dict.fromkeys(paths):
        page = site.get(path)
        assert page.status_code == 200, path
        title = title_of(page.text)
        assert title not in seen, (path, seen.get(title))
        seen[title] = path
        assert " | Where Countries Stand" in title or path == "/", path


def test_the_index_and_each_sessions_list_link_every_vote(site):
    index = site.get("/votes")
    assert index.status_code == 200
    page = index.text
    assert title_of(page) == "Recorded votes in the General Assembly | Where Countries Stand"
    assert re.findall(r"<h1[ >].*?</h1>", page) == ["<h1>Recorded votes in the General Assembly</h1>"]
    assert '<link rel="canonical" href="https://countries.example/votes">' in page
    assert "2 votes, from 2 March 2022 to 3 December 2024" in page
    latest = page[page.index('id="latest"'):page.index('id="regular"')]
    assert latest.index("/votes/a-res-79-81") < latest.index("/votes/a-res-es-11-1")  # newest first
    assert "a-res-1-1" not in page  # no table, no page
    assert '<a href="/votes/session-79">79th session</a>, ' in page
    assert '<a href="/votes/session-es-11">11th emergency special session</a>, ' in page
    assert page.index('id="regular"') < page.index('id="emergency"')
    session = site.get("/votes/session-79").text
    assert title_of(session) == "Recorded votes, 79th session | Where Countries Stand"
    assert '<a href="/votes/a-res-79-81">A/RES/79/81: Peaceful settlement of the question of Palestine</a>' \
           in session and "3 December 2024, adopted by 5 votes to 1, with 1 abstention" in session
    data = json.loads(re.findall(r'<script type="application/ld\+json">(.*?)</script>', session, re.S)[-1])
    assert data["@type"] == "BreadcrumbList" and [i["name"] for i in data["itemListElement"]] == [
        "Where Countries Stand", "Recorded votes in the General Assembly", "Recorded votes, 79th session"]
    # reached from the home page, in the record's section, with no script
    home = site.get("/").text
    assert '<a href="/votes">Recorded votes in the General Assembly</a>' in home[home.index('id="record-head"'):]


def test_a_vote_is_found_by_words_from_its_title_with_no_script(site):
    """N2 of the plan of 8 December 2026: a plain form on /votes searches every recorded vote's title and symbol."""
    page = site.get("/votes").text
    form = page[page.index('<form class="vote-find"'):page.index("</form>")]
    assert 'action="/votes" method="get" role="search"' in form and 'name="q"' in form and 'value=""' in form
    assert '<label class="wts-label" id="find-label" for="find-q">Find a vote by its title</label>' in form
    assert "<script" not in page[page.index("<main"):page.index("</main>")]
    assert 'id="found"' not in page and "noindex" not in page

    found = site.get("/votes", params={"q": "palestin"}).text  # the start of a word
    assert '<h2 id="found">Votes found for “palestin”</h2>' in found
    assert "1 recorded vote has every word you typed in its title or symbol." in found
    listed = found[found.index('id="found"'):found.index('id="regular"')]
    assert "/votes/a-res-79-81" in listed and "/votes/a-res-es-11-1" not in listed
    assert 'id="latest"' not in found and 'value="palestin"' in found
    # one canonical address, kept out of search engines
    assert '<link rel="canonical" href="https://countries.example/votes">' in found
    assert '<meta name="robots" content="noindex">' in found
    assert title_of(found) == "“palestin”: Recorded votes in the General Assembly | Where Countries Stand"

    # every word must be there, in any case and with or without accents; a number is a whole word of the symbol
    assert "/votes/a-res-es-11-1" in site.get("/votes", params={"q": "AGGRESSION  ukraine"}).text
    assert "/votes/a-res-es-11-1" in site.get("/votes", params={"q": "Ukraïne"}).text
    assert "/votes/a-res-79-81" in site.get("/votes", params={"q": "A/RES/79/81"}).text
    assert "No recorded vote has every word" in site.get("/votes", params={"q": "aggression palestine"}).text
    assert "No recorded vote has every word" in site.get("/votes", params={"q": "7"}).text
    # what was typed is shown as text, never as markup
    odd = site.get("/votes", params={"q": '<b>"x"</b>'}).text
    assert "<b>" not in odd and "&lt;b&gt;" in odd


def test_a_vote_found_lists_at_most_the_newest():
    from wcs.api.votes import FOUND_MOST, VotePages, catalog_of

    rows = [(str(n), f"A/RES/70/{n}", date(2015, 12, 1 + n % 28), 70, "", "", f"Nuclear item {n}", "", "",
             None, None, None, None, None, "", 1, 0, 0, 0) for n in range(1, FOUND_MOST + 6)]
    votes = catalog_of(rows).newest_first
    text = VotePages._found(votes, "nuclear", ["nuclear"])
    assert f"{FOUND_MOST + 5:,} recorded votes have every word you typed" in text
    assert f"The newest {FOUND_MOST} are listed: add a word to narrow them." in text
    assert text.count("<li>") == FOUND_MOST


def test_the_sitemap_is_an_index_of_the_pages_and_the_votes(site):
    index = site.get("/sitemap.xml")
    assert index.headers["content-type"] == "application/xml"
    assert re.findall(r"<loc>(.*?)</loc>", index.text) == ["https://countries.example/sitemap-pages.xml",
                                                          "https://countries.example/sitemap-votes.xml",
                                                          "https://countries.example/sitemap-council-votes.xml",
                                                          "https://countries.example/sitemap-topics.xml",
                                                          "https://countries.example/sitemap-countries.xml"]
    assert "<sitemap><loc>https://countries.example/sitemap-votes.xml</loc><lastmod>2024-12-03</lastmod>" in index.text
    votes = site.get("/sitemap-votes.xml").text
    assert votes.startswith('<?xml version="1.0" encoding="UTF-8"?>\n<urlset ')
    # each dated by the newest vote on it, a date from the record
    for line in ("<url><loc>https://countries.example/votes</loc><lastmod>2024-12-03</lastmod></url>",
                 "<url><loc>https://countries.example/votes/session-79</loc><lastmod>2024-12-03</lastmod></url>",
                 "<url><loc>https://countries.example/votes/session-es-11</loc><lastmod>2022-03-02</lastmod></url>",
                 "<url><loc>https://countries.example/votes/a-res-es-11-1</loc><lastmod>2022-03-02</lastmod></url>",
                 "<url><loc>https://countries.example/votes/a-res-79-81</loc><lastmod>2024-12-03</lastmod></url>"):
        assert line in votes, line
    assert votes.count("<url>") == 5
    assert "/votes" not in site.get("/sitemap-pages.xml").text
    assert "Sitemap: https://countries.example/sitemap.xml\n" in site.get("/robots.txt").text


def test_other_forms_of_a_votes_address_are_sent_to_its_own_for_good(site):
    """Each page's address is without ".html" (decision 46); its old address with it, and the other forms, are
    sent there in one step."""
    for asked, sent in (("/votes.html", "/votes"), ("/votes/", "/votes"), ("/votes.html/", "/votes"),
                        ("/votes/a-res-79-81.html", "/votes/a-res-79-81"),
                        ("/votes/a-res-79-81/", "/votes/a-res-79-81"),
                        ("/votes/a-res-79-81.html/", "/votes/a-res-79-81"),
                        ("/votes/A-RES-79-81.html", "/votes/a-res-79-81"),
                        ("/votes/A-RES-79-81", "/votes/a-res-79-81"),
                        ("/votes/A/RES/79/81", "/votes/a-res-79-81"),
                        (f"/votes/{UKRAINE}", "/votes/a-res-es-11-1"),
                        (f"/votes/{UKRAINE}.html", "/votes/a-res-es-11-1"),
                        ("/votes/session-79.html", "/votes/session-79"),
                        ("/votes/session-79/", "/votes/session-79"),
                        ("/votes/a-res-79-81.html?from=list", "/votes/a-res-79-81?from=list")):
        for method in (site.get, site.head):
            r = method(asked, follow_redirects=False)
            assert (r.status_code, r.headers["location"]) == (301, sent), asked
    for path in ("/votes", "/votes/a-res-79-81", "/votes/session-79"):
        assert site.get(path, follow_redirects=False).status_code == 200, path


def test_an_unknown_vote_or_session_is_not_found(site):
    for path in ("/votes/a-res-99-1", "/votes/a-res-99-1.html", "/votes/session-12", "/votes/session-12.html",
                 "/votes/a-res-1-1", "/votes/nope", "/votes/session-", "/votes/session-.html",
                 "/votes/%3Cscript%3E.html"):
        r = site.get(path, follow_redirects=False)
        assert r.status_code == 404 and "<h1>Page not found</h1>" in r.text, path


def test_with_no_votes_read_in_the_index_says_so(indexed, monkeypatch):  # noqa: F811
    api, _ = make(indexed, FakeClient())
    page = api.get("/votes")
    assert page.status_code == 200 and "No recorded votes have been read in yet." in page.text
    assert api.get("/votes/a-res-79-81").status_code == 404
    assert "<url>" in api.get("/sitemap-votes.xml").text  # the index alone, undated
    assert "<url><loc>http://testserver/votes</loc></url>" in api.get("/sitemap-votes.xml").text


def test_a_new_votes_file_is_read_again(site):
    """Pages are kept until the votes file changes, and then written afresh."""
    first = site.get("/votes/a-res-79-81").text
    assert site.get("/votes/a-res-79-81").text == first
    votes = site.app.state.votes
    write_votes(votes.path.parent, vote("9", "A/RES/80/1", date(2025, 9, 9), "Something new : resolution / adopted "
                                        "by the General Assembly", {"KEN": "Y"}, session=80))
    import os
    st = votes.path.stat()
    os.utime(votes.path, ns=(st.st_atime_ns, st.st_mtime_ns + 10**9))
    assert site.get("/votes/a-res-79-81").status_code == 404
    assert "Something new" in site.get("/votes/a-res-80-1").text


def test_the_record_is_read_as_the_un_writes_it():
    assert slug_of("A/RES/ES-11/1") == "a-res-es-11-1" and slug_of("A/RES/104(S-1)") == "a-res-104-s-1"
    assert session_of("A/RES/ES-11/1", None).label == "11th emergency special session"
    assert session_of("A/RES/997(ES-I)", None).key == "es-1"
    assert session_of("A/RES/1622(S-III)", None).label == "3rd special session"
    assert session_of("A/RES/S-8/2", None).key == "s-8"
    assert session_of("A/RES/80/288", None).label == "80th session"
    assert session_of("A/RES/3379(XXX)", 30).label == "30th session"
    assert session_of("A/RES/3379(XXX)", None).label == "30th session"
    assert session_of("A/RES/41/60A", 41).key == "41" and session_of("A/RES/11/1", 11).label == "11th session"
    assert clean_title("Review : World Disarmament Campaign : resolution / adopted by the General Assembly") == \
           "Review: World Disarmament Campaign"
    assert clean_title("Report of the Special Committee : resolutions / adopted by the General Assembly.") == \
           "Report of the Special Committee"
    assert clean_title("Peoples' rights : decision / adopted by the General Assembly") == "Peoples’ rights"
    assert result_words({"Y": 120, "N": 1, "A": 0}) == "adopted by 120 votes to 1, with no abstentions"


# Votes with the same title (N7 of the research plan of 8 December 2026; decision 57)

def test_votes_with_the_same_title_allow_for_misspellings_but_not_other_words_or_numbers():
    from wcs.api.votes import catalog_of, same_title, title_words

    def row(n, symbol, on, title, y=180, no=2, a=1):
        return (str(n), symbol, on, None, "", "", title, "", "", None, None, None, None, None, "", y, no, a, 0)

    cuba = "Necessity of ending the economic, commercial and financial embargo imposed by the United States of " \
           "America against Cuba : resolution / adopted by the General Assembly"
    cat = catalog_of([
        row(1, "A/RES/80/4", date(2025, 10, 29), cuba, 165, 7, 12),
        row(2, "A/RES/79/7", date(2024, 10, 30), cuba, 187, 2, 1),
        row(3, "A/RES/59/11", date(2004, 10, 28), cuba.replace("United States", "Unites States"), 179, 4, 1),
        row(4, "A/RES/58/7", date(2003, 11, 4), cuba.replace(" : resolution / adopted by the General Assembly",
                                                              ": resolultion / adopted by the General Assemly")),
        row(5, "A/RES/13/1", date(1958, 12, 1), "Admission of Ghana to membership in the United Nations"),
        row(6, "A/RES/14/1", date(1959, 12, 1), "Admission of Oman to membership in the United Nations"),
        row(7, "A/RES/70/1", date(2015, 12, 1), "2015 Review Conference of the Parties to the Treaty"),
        row(8, "A/RES/74/1", date(2019, 12, 1), "2020 Review Conference of the Parties to the Treaty"),
        row(9, "A/RES/40/1", date(1985, 12, 1), "Prevention of an arms race in outer space"),
        row(10, "A/RES/41/1", date(1986, 12, 1), "Prevention of arms race in outer space"),
    ])
    v = cat.votes["a-res-80-4"]
    assert [x.symbol for x in cat.same_title(v)] == ["A/RES/80/4", "A/RES/79/7", "A/RES/59/11", "A/RES/58/7"]
    assert cat.same_title(cat.votes["a-res-13-1"]) == []      # Ghana and Oman: another word
    assert cat.same_title(cat.votes["a-res-70-1"]) == []      # 2015 and 2020: another number
    assert len(cat.same_title(cat.votes["a-res-41-1"])) == 2  # "an" left out
    assert not same_title(title_words("Arms embargo against South Africa"),
                          title_words("Oil embargo against South Africa"))


def test_a_vote_page_lists_the_other_votes_with_its_title_and_their_results(site, indexed):  # noqa: F811
    rows = pq.read_table(votes_path(indexed.parquet_dir)).to_pylist()
    title = "Peaceful settlement of the question of Palestine : resolution / adopted by the General Assembly"
    rows += vote("4080001", "A/RES/78/85", date(2023, 12, 5), title, {"GBR": "Y", "USA": "N", "KEN": "Y"},
                 session=78, meeting="A/78/PV.45")
    rows += vote("4070001", "A/RES/77/25", date(2022, 11, 30), title.replace("question", "Question"),
                 {"GBR": "A", "USA": "N", "KEN": "Y", "FRA": "Y"}, session=77, meeting="A/77/PV.47")
    write_votes(indexed.parquet_dir, rows)
    page = site.get("/votes/a-res-78-85").text
    section = page[page.index('id="same-title"'):page.index("</ul>", page.index('id="same-title"'))]
    assert "Others with the same title" in page
    assert "2 other recorded votes of the General Assembly have this title, newest first" in section
    assert section.index("A/RES/79/81") < section.index("A/RES/78/85") < section.index("A/RES/77/25")
    assert '<a href="/votes/a-res-79-81">A/RES/79/81</a>' in section
    assert '<strong>A/RES/78/85</strong> (this vote)' in section and 'href="/votes/a-res-78-85"' not in section
    assert "30 November 2022, adopted by 2 votes to 1, with 1 abstention" in section
    # a vote with no other of its title has no such section
    assert 'id="same-title"' not in site.get("/votes/a-res-es-11-1").text


# Resolutions adopted without a vote (decision 57, N4)

OUTCOMES_HEAD = ("undl_id,resolution,session,date,title,modality,draft,amended_draft,committee_report,meeting,"
                 "agenda_title,subjects,vote_note,total_yes,total_no,total_abstentions,total_non_voting,total_ms,"
                 "undl_link\n")


def outcomes_file(settings, lines):
    """The UN Library's file of the Assembly's resolutions, as it is published, cut down to ``lines``; read in."""
    from wcs.sources import outcomes

    folder = settings.raw_dir / "outcomes"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "2026_10_15_outcomes_ga.csv"
    path.write_text(OUTCOMES_HEAD + "".join(line + "\n" for line in lines), encoding="utf-8")
    return outcomes.ingest(settings, path)


TITLE = "Peaceful settlement of the question of Palestine : resolution / adopted by the General Assembly"
ADOPTED = [
    # adopted without a vote, with the same title as A/RES/79/81
    f'4000001,A/RES/78/300,78,2024-06-01,{TITLE},Without a vote,A/78/L.90,,,A/78/PV.99,Question of Palestine.,,,,,,,,'
    "https://digitallibrary.un.org/record/4000001",
    # a special session's, whose session has no recorded vote
    "4000002,A/RES/S-30/1,30sp,2016-04-19,Our world drug problem : resolution / adopted by the General Assembly,"
    "Without a vote,A/S-30/L.1,,,A/S-30/PV.1,World drug problem.,,,,,,,,https://digitallibrary.un.org/record/4000002",
    # adopted by recorded vote: in the voting data already, and not read from this file
    f"{PALESTINE},A/RES/79/81,79,2024-12-03,{TITLE},\"Vote, recorded\",A/79/L.24,,,A/79/PV.45,Question of Palestine.,"
    ",,157.0,8.0,7.0,1.0,193.0,https://digitallibrary.un.org/record/4069004",
]


def test_the_resolutions_file_is_read_in_with_how_each_was_adopted(indexed):  # noqa: F811
    from wcs.store.parquet import outcomes_path

    assert outcomes_file(indexed, ADOPTED) == 2
    rows = pq.read_table(outcomes_path(indexed.parquet_dir)).to_pylist()
    assert [(r["resolution"], r["modality"], r["session"]) for r in rows] == [
        ("A/RES/S-30/1", "Without a vote", None), ("A/RES/78/300", "Without a vote", 78),
        ("A/RES/79/81", "Vote, recorded", 79)]
    assert rows[1]["date"] == date(2024, 6, 1) and rows[1]["meeting"] == "A/78/PV.99"


def test_a_resolution_adopted_without_a_vote_has_a_page_with_no_countrys_vote(site, indexed):  # noqa: F811
    outcomes_file(indexed, ADOPTED)
    page = site.get("/votes/a-res-78-300").text
    assert title_of(page).startswith("A/RES/78/300: Peaceful settlement of the question of Palestine |")
    assert "A resolution the General Assembly adopted without a vote on 1 June 2024, at its 78th session." in page
    assert "<dt>Result</dt><dd>Adopted without a vote</dd>" in page
    assert "the record lists no country’s vote" in page
    assert 'id="how"' not in page and "/countries/" not in page.split('id="same-title"')[0]
    assert "record/4060945" in page   # the Library's file it comes from, credited
    # listed with the recorded vote of the same title, on both pages
    section = page[page.index('id="same-title"'):page.index("</ul>", page.index('id="same-title"'))]
    assert "1 other recorded vote of the General Assembly has this title" in section
    assert '<a href="/votes/a-res-79-81">A/RES/79/81</a>' in section and "(this resolution)" in section
    other = site.get("/votes/a-res-79-81").text
    section = other[other.index('id="same-title"'):other.index("</ul>", other.index('id="same-title"'))]
    assert "1 resolution adopted without a vote of the General Assembly has this title" in section
    assert "1 June 2024, adopted without a vote" in section
    # by its symbol or its record in the UN Digital Library
    assert site.get("/votes/A/RES/78/300", follow_redirects=False).headers["location"].endswith("/votes/a-res-78-300")
    assert site.get("/votes/4000001", follow_redirects=False).headers["location"].endswith("/votes/a-res-78-300")
    # in its session's list, a session with no recorded vote has a page of its own, and both are in the sitemap
    session = site.get("/votes/session-78").text
    assert 'id="without-a-vote"' in session and 'href="/votes/a-res-78-300"' in session
    special = site.get("/votes/session-s-30")
    assert special.status_code == 200
    assert "Resolutions adopted without a vote, 30th special session" in title_of(special.text)
    assert "no recorded vote, 1 resolution adopted without a vote" in site.get("/votes").text
    sitemap = site.get("/sitemap-votes.xml").text
    assert "/votes/a-res-78-300</loc>" in sitemap and "/votes/session-s-30</loc>" in sitemap
    # found by a search of titles, below the recorded votes
    found = site.get("/votes", params={"q": "palestine"}).text
    assert found.index('id="found"') < found.index('id="found-without"')
    assert "1 resolution adopted without a vote has every word you typed" in found
    # the recorded votes' index is as it was: the latest votes are recorded votes
    latest = site.get("/votes").text
    latest = latest[latest.index('id="latest"'):]
    assert "a-res-78-300" not in latest.split("</ul>")[0]
