"""A page for each country in the record, and their index (decision 29)."""

import json
import re
import sys
from datetime import date
from pathlib import Path

import pyarrow.parquet as pq
import pytest
from conftest import speech
from test_api import make
from test_pipeline import FakeClient, indexed  # noqa: F401  (the fixture)
from test_votes import title_of, vote, votes_file

from wcs.api.country_pages import UNLISTED, in_a_sentence, terms
from wcs.index.build import Indexer
from wcs.reference.countries import countries
from wcs.store.parquet import votes_path, write_by_year, write_votes

sys.path.insert(0, str(Path(__file__).parents[1] / "scripts"))
import sample_topic  # noqa: E402

BASE = "https://countries.example"
TODAY = date(2026, 11, 22)


def records(settings):
    """Statements in the record: Italy's twelve of its own and one for the European Union, the Republic of China's
    and China's either side of 25 October 1971, the USSR's, Kosovo's and the two observer States'."""
    sc = [speech(f"sc:S/PV.99{i:02d}:0001", date(2025, 1 + i % 12, 1 + i), "ITA", text=f"Italy statement {i}. " * 20,
                 symbol=f"S/PV.99{i:02d}", url=f"https://undocs.org/en/S/PV.99{i:02d}", participant="guest")
          for i in range(12)]
    sc += [speech("sc:S/PV.9950:0002", date(2025, 12, 30), "ITA", "On behalf of the European Union, we call for "
                  "restraint.", behalf="European Union", symbol="S/PV.9950", participant="guest"),
           speech("sc:S/PV.9951:0003", date(2025, 9, 1), "XKX", "Kosovo statement.", kind="other_state",
                  symbol="S/PV.9951", participant="guest"),
           speech("sc:S/PV.9952:0004", date(2025, 3, 2), "PSE", "Palestine statement.", kind="observer_state",
                  symbol="S/PV.9952", participant="guest"),
           speech("sc:S/PV.7900:0004", date(2017, 3, 2), "ITA", "Italy at the table.", symbol="S/PV.7900")]
    gd = [speech("gd:25:CHN", date(1970, 10, 1), "CHN", "Republic of China statement in 1970.", source="gd",
                 url="https://undocs.org/en/A/PV.1870"),
          speech("gd:26:CHN", date(1971, 11, 15), "CHN", "China statement in 1971.", source="gd",
                 url="https://undocs.org/en/A/PV.1983"),
          speech("gd:40:SUN", date(1985, 9, 24), "SUN", "USSR statement.", source="gd", kind="former_member_state",
                 url="https://undocs.org/en/A/40/PV.5"),
          speech("gd:79:VAT", date(2024, 9, 28), "VAT", "Holy See statement.", source="gd", kind="observer_state",
                 url="https://undocs.org/en/A/79/PV.12")]
    write_by_year(settings.parquet_dir, "sc", sc)
    write_by_year(settings.parquet_dir, "gd", gd)
    Indexer(settings, countries()).index_all()  # so that a record can be hidden


def older_votes():
    """Votes before and after 25 October 1971, and the USSR's last ones."""
    rows = vote("70001", "A/RES/2500(XXIV)", date(1969, 11, 20), "An older vote : resolution / adopted by the General "
                "Assembly", {"CHN": "Y", "SUN": "N", "ITA": "A"}, session=24)
    rows += vote("70002", "A/RES/2800(XXVI)", date(1971, 12, 1), "A later vote : resolution / adopted by the General "
                 "Assembly", {"CHN": "N", "SUN": "Y", "ITA": "Y"}, session=26)
    rows += vote("70003", "A/RES/46/1", date(1991, 12, 10), "The USSR's last vote : resolution / adopted by the "
                 "General Assembly", {"SUN": "Y", "ITA": "Y", "CHN": "Y"}, session=46)
    return rows


@pytest.fixture
def site(indexed, monkeypatch):  # noqa: F811
    monkeypatch.setenv("WCS_SITE_URL", BASE)
    votes_file(indexed)
    rows = pq.read_table(votes_path(indexed.parquet_dir)).to_pylist()
    write_votes(indexed.parquet_dir, rows + older_votes())
    records(indexed)
    sample_topic.write(indexed.data_dir)  # cites Kenya's statement
    api, _ = make(indexed, FakeClient(), requests_per_minute=1000)
    api.app.state.countries.today = lambda: TODAY
    return api


def main_of(page: str) -> str:
    return page[page.index("<main"):page.index("</main>")]


def words(page: str) -> str:
    text = re.sub(r"<[^>]+>", " ", main_of(page))
    return " ".join(text.split())


def test_a_member_state_has_a_page_of_its_own(site):
    r = site.get("/countries/ita")
    assert r.status_code == 200 and r.headers["cache-control"] == "no-cache"
    page = r.text
    assert title_of(page) == "Italy | Where Countries Stand"
    assert re.findall(r"<h1[ >].*?</h1>", page) == ["<h1>Italy</h1>"]
    assert f'<link rel="canonical" href="{BASE}/countries/ita">' in page
    assert "noindex" not in page and "__SITE__" not in page and "<!--#" not in page
    data = json.loads(re.findall(r'<script type="application/ld\+json">(.*?)</script>', page, re.S)[-1])
    assert [i["name"] for i in data["itemListElement"]] == ["Where Countries Stand", "Countries in the record",
                                                            "Italy"]
    assert "<script src=" not in page  # written on the server: nothing to run
    text = words(page)
    # the status in the UN's words: the site holds no date of admission for today's members, so none is given
    assert "Member State of the United Nations." in text and "since" not in text.split("Groups on")[0]
    # its groups on today's date, with the Security Council terms the meeting records hold
    assert "Groups on 22 November 2026" in text
    for row in ("<dt>Region</dt><dd>Europe, Southern Europe</dd>",
                "<dt>UN regional group</dt><dd>Western European and other States</dd>",
                "<dt>Security Council</dt><dd>Elected member in 2017, as the Council’s meeting records since 1992 "
                "show it</dd>",
                "<dt>Other groups</dt><dd>European Union member States<br>NATO members</dd>",
                "<dt>Income group</dt><dd>High-income economies (World Bank)</dd>"):
        assert row in page, row
    assert page.index('id="groups"') < page.index('id="ask-head"') < page.index('id="statements"') \
        < page.index('id="votes"')


def test_the_ask_form_works_without_a_script_and_names_the_country(site):
    page = site.get("/countries/ita").text
    form = page[page.index('<form class="wts-panel country-ask"'):page.index("</form>")]
    assert 'action="/" method="get"' in form
    # the family kit's question box (kit 2.5.0)
    assert '<div class="wts-ask"><textarea class="wts-field wts-ask__box" id="q" name="q"' in form and ">What has Italy said about </textarea>" in form
    # the home page's three choices under the box (the owner's answer of 4 December 2026), in the same markup, sent as
    # "kind" with no script; the first is chosen
    assert '<button type="submit" class="wts-button wts-ask__go">Ask</button>' in form
    assert ('<div class="wts-ask__under"><fieldset class="wts-ask__kind"><legend class="wts-visually-hidden">What to '
            'show</legend><label class="wts-choice"><input type="radio" name="kind" value="summary" checked> Executive '
            'summary <span class="wts-ask__note">(AI)</span></label><label class="wts-choice"><input type="radio" '
            'name="kind" value="comprehensive"> Detailed briefing <span class="wts-ask__note">(AI, longer)</span>'
            '</label><label class="wts-choice"><input type="radio" name="kind" value="sources"> Sources only <span '
            'class="wts-ask__note">(no AI)</span></label></fieldset></div>') in form
    home = (Path(__file__).parents[1] / "web" / "site" / "index.html").read_text()
    for choice in re.findall(r'<label class="wts-choice">.*?</label>', form):
        assert choice.replace(" checked", "") in home.replace(" checked", ""), choice  # word for word the home page's
    assert "Prepare briefing" not in form and 'name="sources"' not in form
    assert "<script" not in form
    assert ">What has the Russian Federation said about </textarea>" in site.get("/countries/rus").text
    assert in_a_sentence("Holy See") == "the Holy See" and in_a_sentence("Niger") == "the Niger"
    assert in_a_sentence("Nigeria") == "Nigeria" and in_a_sentence("Democratic Yemen") == "Democratic Yemen"


def test_with_no_model_the_country_form_finds_sources_as_the_home_page_does(site):
    site.app.state.countries.briefings = lambda: False
    form = site.get("/countries/ita").text
    form = form[form.index('<form class="wts-panel country-ask"'):form.index("</form>")]
    assert ('<button type="submit" class="wts-button wts-ask__go" name="sources" value="1">Find sources</button>'
            in form)
    assert 'name="kind"' not in form


def test_a_question_from_a_country_page_goes_to_the_home_pages_own_address_for_it(site):
    """The form sends the choice as "kind"; the home page sends that on, before anything is shown, to the address its
    own box gives the same question (decision 33), so a briefing has one address however it was asked for."""
    q = "What has Italy said about Libya?"
    for kind, address in (("summary", "/?q=What+has+Italy+said+about+Libya%3F"),
                          ("comprehensive", "/?q=What+has+Italy+said+about+Libya%3F&mode=comprehensive"),
                          ("sources", "/?q=What+has+Italy+said+about+Libya%3F&sources=1")):
        sent = site.get("/", params={"q": q, "kind": kind}, follow_redirects=False)
        assert sent.status_code == 303 and sent.headers["location"] == address, kind
        assert site.get(address).status_code == 200
    # the choice wins over an address's own parameters; one the form does not know is the default
    sent = site.get("/?kind=sources&mode=comprehensive&q=Libya%3F", follow_redirects=False)
    assert sent.headers["location"] == "/?q=Libya%3F&sources=1"
    assert site.get("/?q=Libya%3F&kind=other", follow_redirects=False).headers["location"] == "/?q=Libya%3F"
    # the home page's own addresses are served as they always were
    for address in ("/", "/?q=Libya%3F", "/?q=Libya%3F&mode=comprehensive&sources=1"):
        assert site.get(address, follow_redirects=False).status_code == 200, address


def test_its_latest_statements_are_its_own_newest_first(site):
    page = site.get("/countries/ita").text
    found = re.findall(r'<li class="country-statement"><p class="country-statement__meta">(.*?)</p>', page)
    assert len(found) == 10
    assert found[0].startswith("12 December 2025, Security Council, 9000th meeting, "
                               '<a href="https://undocs.org/en/S/PV.9911" data-wts-conversion="source_opened">'
                               "S/PV.9911</a>")
    assert "Italy statement 11. Italy statement 11." in page and "…" in page  # the first words only
    assert '<a href="https://undocs.org/en/S/PV.9911" data-wts-conversion="source_opened">Read S/PV.9911</a>' in page
    assert "Maintenance of international peace and security" in page
    # a statement made on behalf of a group is the group's (decision 7)
    assert "we call for restraint" not in page
    # a record hidden while a concern is decided is left out
    site.app.state.replies.hide("record:sc:S/PV.9911:0001", "Hidden while a concern is decided.")
    page = site.get("/countries/ita").text
    assert "S/PV.9911" not in page and "S/PV.9901" in page
    assert "No statements in the record." in site.get("/countries/fra").text


def test_its_recorded_votes_are_counted_and_listed_and_never_compared(site):
    page = site.get("/countries/gbr").text
    section = page[page.index('id="votes"'):]
    # the counts run to the newest vote in the data (3 December 2024 here), not to today (decision 55)
    assert "<caption>Its recorded votes from 3 December 2014 to 3 December 2024</caption>" in section
    assert ("counts and the list of votes only. Adopted resolutions only: not votes on separate paragraphs, nor drafts "
            "that failed. Over the last 10 years of the voting data:</p>") in section
    assert '<tr><th scope="row"><a href="/glossary#not-voting">Not voting</a></th><td>0</td></tr>' in section
    assert '<tr><th scope="row">In favour</th><td>1</td></tr>' in section
    assert '<tr><th scope="row">Abstaining</th><td>1</td></tr>' in section
    assert '<tr><th scope="row">Against</th><td>0</td></tr>' in section
    assert "Its 2 most recent recorded votes" in section
    assert ('<a href="/votes/a-res-79-81">A/RES/79/81: Peaceful settlement of the question of Palestine</a>'
            '<span class="vote-index__meta">3 December 2024. Its vote: Abstaining. Result: adopted by 5 votes to 1, '
            "with 1 abstention.</span>") in section
    assert '<a href="/countries/gbr/votes">Every recorded vote of the United Kingdom of Great Britain and ' \
           "Northern Ireland, by session</a>: 2 votes, from 2 March 2022." in section
    full = site.get("/countries/gbr/votes")
    assert full.status_code == 200
    # its title in the words people search with, and the country's page links to it under its own name (the plan of
    # 8 December 2026, N1)
    assert title_of(full.text) == ("How the United Kingdom of Great Britain and Northern Ireland has voted at the UN: "
                                   "General Assembly voting record | Where Countries Stand")
    assert ("<h1>How the United Kingdom of Great Britain and Northern Ireland has voted at the UN: General Assembly "
            "voting record</h1>") in full.text
    assert ('id="votes">Recorded votes in the General Assembly</h2><p class="record-more"><a '
            'href="/countries/gbr/votes">The United Kingdom of Great Britain and Northern Ireland’s voting record</a>: '
            "every recorded vote, by session.</p>") in section
    # under its decade, each session in a disclosure, the newest three open (here there are only two: nothing is
    # folded, so there is no list of sessions at the top)
    assert ('<h2 id="decade-2020s">2020s</h2><details class="vote-group" id="session-79" open><summary>79th session, '
            '1 vote</summary><ul class="vote-index full-list">') in full.text
    assert ('<details class="vote-group" id="session-es-11" open><summary>11th emergency special session, 1 vote'
            "</summary>") in full.text
    assert full.text.index("session-79") < full.text.index("session-es-11")
    assert 'id="jump-head"' not in full.text and "<details" in full.text and "<script" not in main_of(full.text)


def test_a_long_list_of_votes_shows_the_newest_sessions_and_folds_the_rest():
    """The owner's answer of 4 December 2026: China's full list was over 1 MB on one page. It keeps its one address
    (decision 29); the newest three sessions (or years) are open, each earlier one is folded in a disclosure that
    opens without a script, under a heading for its decade, with a list of them by decade at the top. Links to a
    session (#session-80) still go to it."""
    from wcs.api.country_pages import OPEN_GROUPS, Group, disclosed

    groups = [Group(f"session-{n}", f"{n}th session", year, n, f"<li>vote {n}</li>")
              for n, year in ((50, 2021), (49, 2020), (48, 2019), (47, 2018), (46, 2009))]
    page = disclosed(groups, "Sessions by decade", "session")
    assert OPEN_GROUPS == 3
    assert page.startswith("<p>The three most recent sessions are shown in full, and each earlier one opens from its "
                           "line. The list below goes to any of them.</p>"
                           '<nav class="country-jump decade-jump" aria-labelledby="jump-head">'
                           '<h2 id="jump-head">Sessions by decade</h2>')
    assert ('<div><dt><a href="#decade-2020s">2020s</a></dt><dd><a href="#session-50">50th session</a>, '
            '<a href="#session-49">49th session</a></dd></div><div><dt><a href="#decade-2010s">2010s</a></dt><dd>'
            '<a href="#session-48">48th session</a>, <a href="#session-47">47th session</a></dd></div>') in page
    assert re.findall(r'<details class="vote-group" id="([^"]+)"( open)?>', page) == [
        ("session-50", " open"), ("session-49", " open"), ("session-48", " open"), ("session-47", ""),
        ("session-46", "")]
    assert re.findall(r'<h2 id="(decade-[^"]+)">', page) == ["decade-2020s", "decade-2010s", "decade-2000s"]
    assert '<summary>47th session, 47 votes</summary><ul class="vote-index full-list"><li>vote 47</li></ul>' in page
    # the anchors are each there once, and the list at the top links every one of them
    for g in groups:
        assert page.count(f'id="{g.anchor}"') == 1 and f'<a href="#{g.anchor}">' in page
    # with no more than three there is nothing folded, and no list at the top
    assert "<nav" not in disclosed(groups[:3], "Sessions by decade", "session")
    assert "<details" in disclosed(groups[:1], "Years by decade", "year") and " open>" in disclosed(groups[:1], "x", "y")


NO_COMPARISON = re.compile(r"%|per ?cent|voted with|voted as|same way as|agreement (?:score|rate)|alignment|"
                           r"aligned with|coincidence|similarity|in common with|score|in line with|closest to|"
                           r"furthest from", re.I)


def test_no_page_compares_one_countrys_votes_with_anothers(site):
    paths = ["/countries"] + [loc.removeprefix(BASE) for loc in
                                   re.findall(r"<loc>(.*?)</loc>", site.get("/sitemap-countries.xml").text)]
    assert len(paths) > 200
    for path in dict.fromkeys(paths):
        text = words(site.get(path).text)
        found = NO_COMPARISON.findall(text)
        assert not found, (path, found)


def test_an_observer_state_does_not_vote_and_has_its_status(site):
    pse = site.get("/countries/pse").text
    text = words(pse)
    assert "Non-member observer State of the United Nations since 29 November 2012." in text
    assert "As a non-member observer State, it does not vote in the General Assembly." in text
    assert "Palestine statement." in pse and "/countries/pse/votes" not in pse
    assert ">What has the State of Palestine said about </textarea>" in pse
    vat = site.get("/countries/vat").text
    assert "Non-member observer State of the United Nations." in words(vat)
    assert "As a non-member observer State, it does not vote in the General Assembly." in words(vat)
    assert site.get("/countries/pse/votes").status_code == 404


def test_a_former_member_state_shows_its_record_to_its_last_day(site):
    page = site.get("/countries/sun").text
    text = words(page)
    assert title_of(page) == "Union of Soviet Socialist Republics | Where Countries Stand"
    assert "Former Member State, 1945 to 1991." in text
    assert "The Russian Federation continued the USSR’s membership of the United Nations" in text
    assert 'Successor: <a href="/countries/rus">Russian Federation</a>.' in page
    assert "Groups on its last day as a Member State, 23 December 1991" in text
    assert "<dt>Security Council</dt><dd>Permanent member</dd>" in page
    assert "<caption>Its recorded votes from 23 December 1981 to 23 December 1991</caption>" in page
    assert "Its last 3 recorded votes" in text and "A/RES/46/1" in page
    assert "a-res-79-81" not in page  # nothing after its last day
    assert "USSR statement." in page
    assert ">Between 1945 and 1991, what did the Union of Soviet Socialist Republics say about </textarea>" in page
    sun = site.get("/countries/sun/votes")
    assert sun.status_code == 200
    assert title_of(sun.text).startswith("How the Union of Soviet Socialist Republics voted at the UN: ")


def test_kosovo_has_a_page_under_the_records_own_name(site):
    page = site.get("/countries/xkx").text
    text = words(page)
    assert title_of(page) == "Kosovo | Where Countries Stand"
    assert "Not a member of the United Nations." in text
    assert "Kosovo has no vote in the General Assembly" in text and "Kosovo statement." in text
    assert site.get("/countries/xkx/votes").status_code == 404
    index = site.get("/countries").text
    others = index[index.index('id="others"'):index.index('id="no-page"')]
    assert '<a href="/countries/xkx">Kosovo</a>' in others
    assert "/countries/xkx" not in index[:index.index('id="others"')]


def test_the_sister_link_is_for_members_palestine_and_kosovo_only(site):
    """Not the Holy See, nor Tuvalu, a Member State with no page on Where Lives Stand (decision 55); and the list the
    page's script reads says the same, so a briefing's links after it never lead to a page that is not there."""
    link = re.compile(r'<a href="https://wherelivesstand.com/country/([A-Z]{3})"><svg class="wts-spine '
                      r'wts-cloth--lives"[^>]*>.*?</svg>This country on Where Lives Stand</a>', re.S)
    for code, shown in (("ita", True), ("pse", True), ("xkx", True), ("vat", False), ("tuv", False), ("sun", False),
                        ("ddr", False)):
        page = site.get(f"/countries/{code}").text
        found = link.findall(page)
        assert found == ([code.upper()] if shown else []), code
        assert ("Where Lives Stand</a>" in main_of(page)) is shown, code
    lives = {c["code"]: c["lives"] for c in site.get("/api/countries").json()}
    assert lives["ITA"] and lives["PSE"] and not lives["VAT"] and not lives["TUV"] and not lives["SUN"]


def test_topic_briefings_that_cite_a_country_are_linked(site):
    ken = site.get("/countries/ken").text
    assert '<h2 id="topics">Topic briefings that cite it</h2>' in ken
    assert '<a href="/topics/war-in-ukraine">' in ken
    assert 'id="topics"' not in site.get("/countries/ita").text


def test_its_published_statements_are_shown(site):
    replies = site.app.state.replies
    assert 'id="right-of-reply"' not in site.get("/countries/ken").text
    r = site.post("/api/statements", json={
        "page": "/votes/a-res-79-81", "name": "Ms. Amina Odhiambo",
        "role": "Deputy Permanent Representative of Kenya to the United Nations",
        "text": "Kenya voted in favour, as it has since 1993.", "link": "", "email": "press@kenyamission.example"})
    replies.publish(r.json()["id"], checked="Replied from the mission's published address.", about="KEN")
    page = site.get("/countries/ken").text
    assert '<h2 id="right-of-reply">Statements in their own words</h2>' in page
    assert "Statement from Ms. Amina Odhiambo" in page and "data-nosnippet" in page
    assert 'Published beside <a href="/votes/a-res-79-81">the vote’s page</a>.' in page
    assert "In their own words. Not checked or endorsed by Where Countries Stand." in page


def test_chinas_seat_before_25_october_1971_has_a_section_of_its_own(site):
    page = site.get("/countries/chn").text
    head = '<h2 id="period-head">China’s seat, 1945 to 1971: the Republic of China</h2>'
    assert head in page
    main, period = page[:page.index(head)], page[page.index(head):page.index("</section>", page.index(head))]
    # the main sections begin on 25 October 1971
    assert "China statement in 1971." in main and "Republic of China statement in 1970." not in main
    assert "A/RES/2800(XXVI)" in main and "A/RES/2500(XXIV)" not in main
    # the section holds that period's statements and votes, labelled as decision 5 labels them
    assert "Republic of China statement in 1970." in period and "China statement in 1971." not in period
    assert "Recorded as China (Republic of China)." in period
    assert "A/RES/2500(XXIV)" in period and "A/RES/2800(XXVI)" not in period
    assert "Recorded as China (Republic of China), to 25 October 1971." in period
    # the counts of the last 10 years are unaffected
    assert "<caption>Its recorded votes from 3 December 2014 to 3 December 2024</caption>" in main
    # the note on the seat goes with the list of latest votes it is about, after the counts, not before them
    votes = main[main.index('<h2 id="votes">'):]
    assert votes.index("Over the last 10 years of the voting data:</p><table") < votes.index('<h3 id="latest-votes">') \
        < votes.index("<p>Listed from 26 October 1971.") < votes.index('<ul class="vote-index">')
    # the full list marks the votes before 25 October 1971
    full = site.get("/countries/chn/votes").text
    marked = re.findall(r'<li><a href="/votes/([a-z0-9-]+)">[^<]*</a> ?<span>([^<]*)</span>', full)
    before = {slug for slug, meta in marked if "Recorded as China (Republic of China), to 25 October 1971" in meta}
    assert before == {"a-res-2500-xxiv"}
    # no page for Taiwan or the Republic of China, and neither is called a former Member State
    for path in ("/countries/twn", "/countries/roc", "/countries/twn/votes"):
        assert site.get(path).status_code == 404, path


def test_taiwan_and_the_republic_of_china_are_never_called_former_members(site):
    pages = [site.get(p).text for p in ("/countries", "/countries/chn", "/countries/chn/votes")]
    for page in pages:
        text = words(page)
        for m in re.finditer(r"Taiwan|Republic of China", text):
            near = text[max(0, m.start() - 120):m.end() + 120]
            assert not re.search(r"former", near, re.I), near
    index = pages[0]
    former = index[index.index('id="former"'):index.index('id="others"')]
    assert "Taiwan" not in former and "Republic of China" not in former and "China" not in former


def test_the_index_lists_every_place_with_a_page(site):
    r = site.get("/countries")
    assert r.status_code == 200
    page = r.text
    assert title_of(page) == "Countries in the record | Where Countries Stand"
    assert re.findall(r"<h1[ >].*?</h1>", page) == ["<h1>Countries in the record</h1>"]
    az = page[page.index('id="a-z"'):page.index('id="regions"')]
    assert len(re.findall(r"<li[ >]", az)) == 195
    assert '<li data-also="Palestine (State of)"><a href="/countries/pse">State of Palestine</a><span class="country-list__status">, non-member ' \
           "observer State</span></li>" in az  # the status in words, not by colour
    assert '<a href="/countries/sun">' not in az and '<a href="/countries/xkx">' not in az
    for region in ("africa", "americas", "asia", "europe", "oceania"):
        assert f'<h3 id="region-{region}">' in page and f'href="#region-{region}"' in page
    europe = page[page.index('id="region-europe"'):page.index('id="region-oceania"')]
    assert '<a href="/countries/ita">Italy</a>' in europe and "/countries/ken" not in europe
    former = page[page.index('id="former"'):page.index('id="others"')]
    assert len(re.findall(r"<li[ >]", former)) == 8
    assert ('<li data-also="Soviet Union; USSR"><a href="/countries/sun">Union of Soviet Socialist Republics</a>'
            '<span class="country-list__status">, 1945 to 1991</span></li>') in former
    assert page.index('id="former"') < page.index('id="others"') < page.index('id="no-page"')
    assert "implies no view on any place’s status" in page
    # in the menu, after Topics; the footer keeps the family's six links
    menu = page[page.index('<nav class="sections wts-nav"'):]
    assert re.findall(r'href="([^"]+)"', menu[:menu.index("</nav>")]) == [
        "/", "/topics", "/countries", "/votes", "/about"]
    assert '<a href="/countries" aria-current="page">Countries</a>' in page
    assert '<a href="/countries">Countries in the record</a>' in site.get("/").text


def test_the_index_has_a_filter_box_that_knows_other_names(site):
    """A box to find a country (the UX audit of December 2026), shown by its script, which narrows the A to Z list, the
    lists by region (the owner, 6 December 2026), the former Member States and Kosovo to the places whose name, or
    another name the record uses for them (data_static/aliases.csv), matches. Without a script it stays hidden and the
    lists are whole."""
    page = site.get("/countries").text
    az = page[page.index('id="a-z"'):page.index('id="regions"')]
    assert '<div class="country-filter" id="country-filter" hidden>' in az
    assert '<label class="wts-label" for="country-q">Find a country</label>' in az
    assert 'role="status">Type a name, such as Turkey or North Korea' in az
    assert '<li data-also="Turkey"><a href="/countries/tur">Türkiye</a></li>' in az
    assert '<li data-also="North Korea"><a href="/countries/prk">' in az
    # the abbreviations readers use (the owner's answer of 4 December 2026), "USA" with them, though it is a code
    assert '<li data-also="US; USA"><a href="/countries/usa">United States of America</a></li>' in az
    assert '<li data-also="UK"><a href="/countries/gbr">' in az
    assert '<li data-also="UAE"><a href="/countries/are">' in az
    # a name already in the UN's ("Russia" in "Russian Federation") and a bare code ("GER") are not repeated
    assert '<li><a href="/countries/rus">Russian Federation</a></li>' in az
    assert '<li><a href="/countries/deu">Germany</a></li>' in az
    assert page.count("<ul class=\"country-list\" data-filtered>") == 3  # A to Z, former, others
    # the regions too, each in a part of its own that the script hides when nothing in it matches; a place is counted
    # once, so the regions' lists are marked apart
    regions = page[page.index('<div class="country-regions" id="country-regions"><h2 id="regions">'):
                   page.index('<h2 id="former">')]
    assert regions.count('<div class="country-region"><h3 id="region-') == 5
    assert regions.count('<ul class="country-list" data-filtered="region">') == 5
    assert re.search(r'<script src="/countries\.js\?v=[0-9a-f]{12}" defer></script>', page)
    script = (Path(__file__).parents[1] / "web" / "site" / "countries.js").read_text()
    assert 'document.querySelectorAll("ul[data-filtered] > li")' in script and "box.hidden = false;" in script
    assert "No place with a page matches. Places with no page of their own are listed at the end." in script
    assert 'counted: li.parentElement.dataset.filtered !== "region",' in script
    assert "region.hidden = !any;" in script and "if (jump) jump.hidden = !any;" in script
    assert "byRegion.hidden = regions.length > 0 && regionsShown === 0;" in script


def test_the_places_with_no_page_have_a_sentence_and_a_search(site):
    page = site.get("/countries").text
    section = page[page.index('<h2 id="no-page">Places with no page of their own</h2>'):]
    assert "This follows the UN’s own lists and records, and implies no view on any place’s status." in section
    for slug, name, sentence in UNLISTED:
        assert f'<h3 id="no-page-{slug}">{name}</h3><p>{sentence}</p>' in section
    # the Republic of China is placed for a reader who does not know the name, without saying the two are the same
    assert ("China’s seat at the United Nations was held by the Republic of China, whose government has been based in "
            "Taiwan since 1949, until 25 October 1971 (General Assembly resolution 2758 (XXVI)). Taiwan has not "
            "spoken or voted in the United Nations’ records since.") in section
    assert section.count("A Special Administrative Region of China. It does not speak or vote separately in the "
                         "United Nations’ records.") == 2
    assert ("A Non-Self-Governing Territory on the United Nations’ list. It is discussed in the records but does not "
            "speak or vote in them.") in section
    # a search of the records, sources only, as the home page's form sends one with no script
    assert '<a href="/?q=What+has+been+said+about+Taiwan%3F&amp;sources=1">Search the records about Taiwan</a>' \
           in section
    assert '<a href="/?q=What+has+been+said+about+Western+Sahara%3F&amp;sources=1">' in section
    for code in ("twn", "hkg", "mac", "esh"):
        r = site.get(f"/countries/{code}", follow_redirects=False)
        assert r.status_code == 404 and "<h1>Page not found</h1>" in r.text, code
        assert f"/countries/{code}" not in site.get("/sitemap-countries.xml").text


def test_other_forms_of_a_countrys_address_are_sent_to_its_own_for_good(site):
    for asked, sent in (("/countries.html", "/countries"), ("/countries/", "/countries"),
                        ("/countries.html/", "/countries"),
                        ("/countries/ita.html", "/countries/ita"), ("/countries/ita/", "/countries/ita"),
                        ("/countries/ita.html/", "/countries/ita"), ("/countries/ITA.html", "/countries/ita"),
                        ("/countries/ITA", "/countries/ita"), ("/countries/Ita.HTML", "/countries/ita"),
                        ("/countries/sun.html", "/countries/sun"),
                        ("/countries/gbr/votes.html", "/countries/gbr/votes"),
                        ("/countries/GBR/votes.html", "/countries/gbr/votes"),
                        ("/countries/gbr/votes/", "/countries/gbr/votes"),
                        ("/countries/ita.html?from=list", "/countries/ita?from=list")):
        for method in (site.get, site.head):
            r = method(asked, follow_redirects=False)
            assert (r.status_code, r.headers["location"]) == (301, sent), asked
    for path in ("/countries", "/countries/ita", "/countries/sun", "/countries/gbr/votes"):
        assert site.get(path, follow_redirects=False).status_code == 200, path


def test_an_unknown_country_is_not_found(site):
    for path in ("/countries/zzz.html", "/countries/zzz", "/countries/it", "/countries/italy.html",
                 "/countries/twn", "/countries/hkg", "/countries/pse/votes", "/countries/vat/votes.html",
                 "/countries/ita/other", "/countries/ita/other.html", "/countries/%3Cscript%3E.html"):
        r = site.get(path, follow_redirects=False)
        assert r.status_code == 404 and "<h1>Page not found</h1>" in r.text, path


def test_no_two_pages_on_the_site_share_a_title(site):
    seen: dict[str, str] = {}
    paths = ["/"]
    for name in ("pages", "votes", "topics", "countries"):
        paths += [loc.removeprefix(BASE) or "/" for loc in
                  re.findall(r"<loc>(.*?)</loc>", site.get(f"/sitemap-{name}.xml").text)]
    assert "/countries/ita" in paths and "/countries/gbr/votes" in paths
    for path in dict.fromkeys(paths):
        page = site.get(path)
        assert page.status_code == 200, path
        title = title_of(page.text)
        assert title not in seen, (path, seen.get(title))
        seen[title] = path


def test_the_sitemap_lists_the_country_pages_with_dates_from_the_record(site):
    index = site.get("/sitemap.xml").text
    assert re.findall(r"<loc>(.*?)</loc>", index)[-1] == f"{BASE}/sitemap-countries.xml"
    xml = site.get("/sitemap-countries.xml").text
    assert xml.startswith('<?xml version="1.0" encoding="UTF-8"?>\n<urlset ')
    for line in (f"<url><loc>{BASE}/countries</loc><lastmod>2025-12-12</lastmod></url>",
                 f"<url><loc>{BASE}/countries/ita</loc><lastmod>2025-12-12</lastmod></url>",
                 f"<url><loc>{BASE}/countries/gbr</loc><lastmod>2024-12-03</lastmod></url>",
                 f"<url><loc>{BASE}/countries/gbr/votes</loc><lastmod>2024-12-03</lastmod></url>",
                 f"<url><loc>{BASE}/countries/xkx</loc><lastmod>2025-09-01</lastmod></url>",
                 f"<url><loc>{BASE}/countries/tza</loc></url>"):  # nothing in the record: no date
        assert line in xml, line
    assert xml.count("<url>") == 1 + 204 + len(re.findall(r"/votes</loc>", xml))
    assert "/countries/pse/votes" not in xml and "/countries/hkg" not in xml


def test_a_votes_page_links_each_country_to_its_page(site):
    page = site.get("/votes/a-res-es-11-1").text
    assert '<li><a href="/countries/rus">Russian Federation</a></li>' in page
    assert '<li><a href="/countries/ven">Venezuela (Bolivarian Republic of)</a></li>' in page


def test_the_security_council_terms_are_joined_into_runs():
    assert terms([1995, 1996, 2007, 2008, 2017]) == ["1995 to 1996", "2007 to 2008", "2017"]
    assert terms([]) == []


def test_with_nothing_read_in_the_pages_still_stand(indexed, monkeypatch):  # noqa: F811
    api, _ = make(indexed, FakeClient())
    assert api.get("/countries").status_code == 200
    page = api.get("/countries/ita").text
    assert "No recorded votes in the record." in page
    assert api.get("/countries/ita/votes").status_code == 404


def test_the_republic_of_china_held_the_seat_to_the_end_of_25_october_1971():
    """Its delegation was in the hall for the votes of 25 October 1971 and left before the vote on resolution 2758;
    the People's Republic's first took the seat on 15 November 1971. So that day is the Republic of China's."""
    from datetime import date

    from wcs.reference.countries import Countries

    countries = Countries()
    assert countries.name_on("CHN", date(1971, 10, 25)) == "China (Republic of China)"
    assert countries.name_on("CHN", date(1971, 10, 26)) == "China"


def test_on_this_page_links_the_sections_a_country_page_has(site):
    """The contents at the top (decision 54) follow what each page holds: China's seat to 1971, the topic briefings
    that cite a country."""
    def jumps(path: str) -> list[str]:
        nav = re.search(r'<nav class="country-jump" aria-label="On this page"><ul>(.*?)</ul></nav>', site.get(path).text)
        return re.findall(r'<a href="#[a-z-]+">([^<]+)</a>', nav[1]) if nav else []
    assert "China’s seat, 1945 to 1971" in jumps("/countries/chn")
    assert jumps("/countries/ken")[-1] == "Topic briefings"
    assert "Topic briefings" not in jumps("/countries/ita")
    assert not any("%" in j for path in ("/countries/chn", "/countries/ken", "/countries/gbr") for j in jumps(path))


def test_the_voting_record_in_everyday_words():
    """N1 of the plan of 8 December 2026: "{name}’s voting record", and a name with a part in brackets takes none."""
    from wcs.api.country_pages import voting_record

    assert voting_record("Italy") == "Italy’s voting record"
    assert voting_record("Philippines") == "The Philippines’ voting record"
    assert voting_record("Iran (Islamic Republic of)") == "Voting record of Iran (Islamic Republic of)"
