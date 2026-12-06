"""The blocks the privacy notice shares with the family's other notices come from the family kit (kit 2.9.0; the
charity's privacy plan of December 2026, Part C, item 10; docs/DECISIONS.md, 53).

The kit writes them for this site into ``web/partials/privacy/`` (``sync.mjs --privacy``): "Data controller", the
paragraph about Cloudflare, "Outside the UK", "Your rights", "Complaints" and, for the notice used while
measurement is on (``measurement/``), "Measuring visits for Google's advertising grant". The folder is the kit's and
untouched; each notice, as served, holds each block's words once, in the place the block had; and nothing in the
folder is at an address of the site, since the measurement version is a draft that says "charity number NNNNNNN".
"""

from __future__ import annotations

import hashlib
import html
import json
import re

import pytest
from fastapi.testclient import TestClient
from test_measure import data, finished, switched  # noqa: F401

from wcs.api.app import PARTIALS_DIR, SITE_DIR, create_app, expand_includes

KIT = PARTIALS_DIR / "privacy"
BLOCKS = json.loads((KIT / "privacy.json").read_text(encoding="utf-8"))
FILES = {"controller": "controller", "cloudflare": "cloudflare", "outsideUk": "outside-uk", "rights": "rights",
         "complaints": "complaints", "measurement": "measurement"}
# every <h2> of each notice, in order: the kit's blocks keep the places they had among the site's own sections
PLAIN_H2 = ["Data controller", "Information stored", "Information about people in the record",
            "Other organisations", "Outside the UK", "Legal basis", "Your rights", "Complaints"]
MEASUREMENT_H2 = [PLAIN_H2[0], "Measuring visits for Google’s advertising grant", *PLAIN_H2[1:]]
LINK = re.compile(r"\[([^\]]+)\]\(([^)\s]+)\)")
# The charity's number as the kit writes it until the charity has one, and as the tests' finished copy has it
DRAFT_NUMBER, TEST_NUMBER = "NNNNNNN", "1234567"


def version(folder) -> dict[str, str]:
    return dict(line.split(" ", 1) for line in (folder / "VERSION").read_text(encoding="utf-8").splitlines()[1:4])


def main_of(page: str) -> str:
    return page.split("<main", 1)[1].split("</main>", 1)[0]


def words(markup: str) -> str:
    """What a reader reads: the text without its tags and comments, on one line."""
    markup = re.sub(r"<!--.*?-->", " ", markup, flags=re.S)
    markup = re.sub(r"</?a\b[^>]*>", "", markup)   # a link is part of its sentence; every other tag ends a piece
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", markup)).split())


def plain_text(paragraph: str) -> str:
    """A paragraph of privacy.json as a reader reads it: [words](address) is the words."""
    return " ".join(LINK.sub(r"\1", paragraph).split())


@pytest.fixture
def notices(data, finished):  # noqa: F811
    """Each version of the notice as the site serves it at /privacy, with the blocks it should hold: the one readers
    get today, and the measurement version with the switch on (in the tests' finished copy, where the charity number
    is 1234567)."""
    plain = TestClient(create_app(data)).get("/privacy")
    measuring = TestClient(create_app(switched(data, True, partials=str(finished)))).get("/privacy")
    assert plain.status_code == measuring.status_code == 200
    finished_blocks = json.loads(json.dumps(BLOCKS["measurement"]).replace(DRAFT_NUMBER, TEST_NUMBER))
    return {"plain": (plain.text, BLOCKS["plain"], PLAIN_H2),
            "measurement": (measuring.text, finished_blocks, MEASUREMENT_H2)}


def test_the_privacy_folder_is_the_kits_and_untouched():
    """Its VERSION names the kit version the family folder was synced to and this site, and its hash is the one
    worked out again from the files: every file but VERSION, in order of their paths, each as its path, a zero byte,
    its bytes and a zero byte (family/kit/sync.mjs, renderPrivacy)."""
    named, family = version(KIT), version(SITE_DIR / "family")
    assert named["kit"] == family["kit"] and named["site"] == family["site"] == "countries"
    paths = sorted(p.relative_to(KIT).as_posix() for p in KIT.rglob("*") if p.is_file() and p.name != "VERSION")
    assert paths == sorted(["privacy.json", *(f"{name}.html" for name in FILES.values() if name != "measurement"),
                            *(f"measurement/{name}.html" for name in FILES.values())])
    assert paths[0] == "cloudflare.html" and paths.index("measurement/cloudflare.html") < paths.index("privacy.json")
    digest = hashlib.sha256()
    for path in paths:
        digest.update(path.encode("utf-8") + b"\0" + (KIT / path).read_bytes() + b"\0")
    assert digest.hexdigest() == named["sha256"]
    assert BLOCKS["kit"] == named["kit"] and BLOCKS["site"] == "countries"
    # the HTML the notices include says what privacy.json says
    for variant, folder in (("plain", KIT), ("measurement", KIT / "measurement")):
        assert set(BLOCKS[variant]) == {k for k in FILES if variant == "measurement" or k != "measurement"}
        for key, block in BLOCKS[variant].items():
            said = words((folder / f"{FILES[key]}.html").read_text(encoding="utf-8"))
            expected = " ".join([block.get("heading", ""), *map(plain_text, block["paragraphs"])]).strip()
            assert said == expected, (variant, key)


def test_each_notice_takes_the_blocks_from_the_kit_and_holds_no_copy_of_its_own():
    """The notices' own files name the kit's files where the blocks were, and hold none of the blocks' headings or
    words themselves."""
    for path, folder, variant in ((SITE_DIR / "privacy.html", "privacy/", "plain"),
                                  (PARTIALS_DIR / "privacy-measurement.html", "privacy/measurement/", "measurement")):
        source = path.read_text(encoding="utf-8")
        included = re.findall(r"^ *<!--#include (privacy/[a-z/-]+)-->$", source, re.M)
        order = ["controller", *(["measurement"] if variant == "measurement" else []), "cloudflare", "outside-uk",
                 "rights", "complaints"]
        assert included == [folder + name for name in order], path.name
        own = words(main_of(source))
        for key, block in BLOCKS[variant].items():
            if "heading" in block:
                assert f">{block['heading']}</h2>" not in source, (path.name, key)
            for paragraph in block["paragraphs"]:
                assert plain_text(paragraph)[:60] not in own, (path.name, key)
        # the paragraph about Cloudflare is still an item of the list under "Other organisations"
        assert re.search(rf"<li>\n +<!--#include {folder}cloudflare-->\n +</li>", source), path.name


def test_each_notice_as_served_holds_each_block_once_where_it_was(notices):
    for variant, (page, blocks, headings) in notices.items():
        main = main_of(page)
        text = words(main)
        assert "<!--#include" not in page, variant
        assert [words(h) for h in re.findall(r"<h2[^>]*>(.*?)</h2>", main, re.S)] == headings, variant
        for key, block in blocks.items():
            if "heading" in block:
                attr = f' id="{block["id"]}"' if "id" in block else ""
                assert main.count(f"<h2{attr}>{block['heading']}</h2>") == 1, (variant, key)
            said = [plain_text(p) for p in block["paragraphs"]]
            for paragraph in said:
                assert text.count(paragraph) == 1, (variant, key, paragraph[:60])
                assert text.count(paragraph[:60]) == 1, (variant, key, paragraph[:60])   # nor a reworded copy of it
            # the block is whole and in the kit's order: its heading, then its paragraphs, with nothing between
            assert " ".join([block.get("heading", ""), *said]).strip() in text, (variant, key)
            for paragraph in block["paragraphs"]:
                for label, address in LINK.findall(paragraph):
                    assert f'<a href="{html.escape(address)}">{html.escape(label, quote=False)}</a>' in main, address
        # one of each, however it is worded: the things only these blocks say
        for once in ("is the data controller" if variant == "measurement" else "who is the data controller",
                     "Contact:", "Cloudflare’s privacy policy", "Data Privacy Framework",
                     "You can ask us for a copy of these safeguards.", "Under UK data protection law",
                     "You also have the right to object", "We acknowledge every complaint"):
            assert text.count(once) == 1, (variant, once)
        for address in ("https://www.cloudflare.com/privacypolicy/", "cloudflare-customer-dpa", "ico.org.uk"):
            assert main.count(address) == 1, (variant, address)
        # the paragraph about Cloudflare is in the list under "Other organisations", after Anthropic's item and
        # before the server's, as it was
        others = main.split("<h2>Other organisations</h2>")[1].split("<h2>")[0]
        items = [words(item) for item in re.findall(r"<li>(.*?)</li>", others, re.S)]
        assert [item.split()[0] for item in items] == ["Anthropic", "Cloudflare", "The", "Email"], variant
        assert items[1] == plain_text(blocks["cloudflare"]["paragraphs"][0]), variant
    plain, measuring = notices["plain"][0], notices["measurement"][0]
    assert 'id="measurement"' not in plain and "Google Ad Grants" not in plain and "Google LLC" not in plain
    assert DRAFT_NUMBER not in plain and DRAFT_NUMBER not in measuring
    assert words(main_of(measuring)).count("Google Ad Grants") == 1
    for sentence in ("If you accept measurement, what the Google tag sends goes to Google LLC in the United States, "
                     "under the same certification.",
                     "You can withdraw your consent to measurement at any time, as above; this does not affect "
                     "measurement made before you withdrew it."):
        assert sentence in words(main_of(measuring)) and sentence not in words(main_of(plain))


def test_nothing_in_the_privacy_folder_is_at_an_address_of_the_site(data, finished):  # noqa: F811
    """The folder is in web/partials/, which the server reads from and never serves: only web/site/ is served, and
    the folder is not in it. With the switch off and on, no address a file of the folder might be thought to have
    is answered with anything but "not found", with ".html" or without it (decision 46)."""
    assert SITE_DIR not in KIT.parents and not (SITE_DIR / "privacy").exists() and not (SITE_DIR / "partials").exists()
    files = sorted(p.relative_to(KIT).as_posix() for p in KIT.rglob("*") if p.is_file())
    assert len(files) == 13 and "measurement/controller.html" in files and "VERSION" in files
    assert DRAFT_NUMBER in (KIT / "measurement" / "controller.html").read_text(encoding="utf-8")
    for settings in (data, switched(data, True, partials=str(finished))):
        api = TestClient(create_app(settings))
        assert api.get("/privacy").status_code == 200
        for file in files:
            for name in {file, file.removesuffix(".html")}:
                for path in (f"/privacy/{name}", f"/partials/privacy/{name}", f"/web/partials/privacy/{name}",
                             f"/family/privacy/{name}", f"/{name}", f"/privacy/{name}/"):
                    answer = api.get(path)   # followed, were it sent on
                    assert answer.status_code == 404, path
                    assert DRAFT_NUMBER not in answer.text and "privacy notice," not in answer.text, path
        for path in ("/privacy/measurement", "/privacy/measurement/", "/partials/privacy/", "/partials/"):
            assert api.get(path).status_code == 404, path
        sitemap = api.get("/sitemap-pages.xml").text
        assert "/privacy</loc>" in sitemap and "/privacy/" not in sitemap and "partials" not in sitemap


def test_an_include_may_name_a_file_in_a_folder_of_the_partials(tmp_path):
    """How the notices take the blocks: ``<!--#include privacy/rights-->`` is ``partials/privacy/rights.html``, and
    ``privacy/measurement/rights`` the one in its ``measurement`` folder, indented where it is included. A name
    that would leave the folder is not an include at all."""
    partials, site = tmp_path / "partials", tmp_path / "site"
    (partials / "privacy" / "measurement").mkdir(parents=True)
    site.mkdir()
    (partials / "privacy" / "rights.html").write_text("<h2>Your rights</h2>\n<p>Plain.</p>\n", encoding="utf-8")
    (partials / "privacy" / "measurement" / "rights.html").write_text("<p>Measuring.</p>\n", encoding="utf-8")
    assert expand_includes("<main>\n  <!--#include privacy/rights-->\n</main>", site, partials) == \
        "<main>\n  <h2>Your rights</h2>\n  <p>Plain.</p>\n</main>"
    assert expand_includes("<li>\n  <!--#include privacy/measurement/rights-->\n</li>", site, partials) == \
        "<li>\n  <p>Measuring.</p>\n</li>"
    with pytest.raises(FileNotFoundError):
        expand_includes("<!--#include privacy/measurement/nothing-->", site, partials)
    for name in ("../site/secret", "privacy/../../secret", "/etc/passwd", "privacy/a/b/c"):
        line = f"<!--#include {name}-->"
        assert expand_includes(line, site, partials) == line
