"""security.txt, SECURITY.md, the security headers and the check of the tests' email addresses (the charity's privacy
plan of December 2026, Part C, items 5 to 7; docs/DECISIONS.md, 51)."""

from __future__ import annotations

import re
import subprocess
from datetime import UTC, datetime, timedelta
from pathlib import Path

from fastapi.testclient import TestClient

from wcs.api.app import SITE_DIR, create_app

REPO = Path(__file__).resolve().parents[1]
ADDRESS = "/.well-known/security.txt"
FIELDS = {"Contact": "mailto:admin@wherecountriesstand.com",
          "Expires": "2027-12-05T00:00:00Z",
          "Preferred-Languages": "en",
          "Canonical": "https://wherecountriesstand.com/.well-known/security.txt",
          "Policy": "https://github.com/rj-mitchell/wherecountriesstand/blob/main/SECURITY.md"}


def fields_of(text: str) -> dict[str, str]:
    return dict(re.findall(r"^([A-Za-z-]+): (.+)$", text, flags=re.M))


def test_the_site_serves_security_txt_at_its_well_known_address(settings):
    """RFC 9116: the running site answers /.well-known/security.txt as plain text, with the file in web/site/ (the
    folder the image is built with), whether or not it has any data."""
    api = TestClient(create_app(settings))
    answer = api.get(ADDRESS)
    assert answer.status_code == 200
    assert answer.headers["content-type"].split(";")[0] == "text/plain"
    assert answer.text == (SITE_DIR / ".well-known" / "security.txt").read_text(encoding="utf-8")
    assert fields_of(answer.text) == FIELDS
    lines = answer.text.splitlines()
    assert lines[:2] == ["# How to report a security problem with wherecountriesstand.com (RFC 9116).",
                         "# Please write before making anything public. We acknowledge within 5 working days."]
    assert len(lines) == 2 + len(FIELDS) and answer.text.endswith("\n")
    assert api.head(ADDRESS).status_code == 200
    # a file's address only: no page of the site's, and not in the sitemap
    assert api.get(ADDRESS + "/").status_code == 404
    assert "well-known" not in api.get("/sitemap-pages.xml").text


def test_security_txt_is_not_about_to_expire():
    """The charity's nightly check warns 60 days before Expires; this fails once it has passed."""
    text = (SITE_DIR / ".well-known" / "security.txt").read_text(encoding="utf-8")
    fields = fields_of(text)
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2}T00:00:00Z", fields["Expires"])
    expires = datetime.fromisoformat(fields["Expires"].replace("Z", "+00:00"))
    assert expires > datetime.now(UTC), "security.txt has expired: set Expires a year ahead and deploy the site"
    assert expires < datetime.now(UTC) + timedelta(days=400)  # never more than about a year ahead (RFC 9116)
    assert len(re.findall(r"^Expires:", text, flags=re.M)) == 1


def test_security_md_says_how_to_report_privately():
    words = " ".join((REPO / "SECURITY.md").read_text(encoding="utf-8").split())
    assert "Email admin@wherecountriesstand.com." in words and "Please do not open a public issue" in words
    assert "We acknowledge a report within 5 working days." in words
    assert "https://wherecountriesstand.com/.well-known/security.txt" in words
    assert "https://wherecountriesstand.com/corrections.html?kind=takedown#report" in words
    assert "`web/site/.well-known/security.txt` is the file the site serves" in words
    ci = (REPO / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    assert "gitleaks" in ci and "sha256sum --check" in ci and "python3 scripts/check_fixtures.py" in ci
    assert "bash scripts/measure-ci.sh" in ci


def test_the_site_sends_no_security_headers_of_its_own(settings):
    """On the shared server the front door sets the family's security headers for every site, in place of whatever
    the site sent (Where MPs Stand's deploy/Caddyfile, which its tests/test_security.py holds). This site sends
    none, so there is no second policy here to fall out of step with it: a page, a file and an answer of the API
    carry no such header."""
    api = TestClient(create_app(settings))
    for path in ("/", "/corrections.html", "/styles.css", ADDRESS, "/api/health", "/no-such-page"):
        sent = {name.lower() for name in api.get(path).headers}
        assert not sent & {"content-security-policy", "permissions-policy", "strict-transport-security",
                           "x-content-type-options", "referrer-policy", "x-frame-options"}, path


def test_the_tests_hold_no_email_address_that_could_be_a_real_persons():
    """scripts/check_fixtures.py, which CI's "secrets" job runs: here too, so it is run with the tests."""
    import importlib.util

    spec = importlib.util.spec_from_file_location("check_fixtures", REPO / "scripts" / "check_fixtures.py")
    check = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(check)
    assert check.found(check.tracked(), check.allow_list()) == []
    assert check.allowed_domain("example.org") and check.allowed_domain("mission.example")
    assert check.allowed_domain("wherecountriesstand.com") and not check.allowed_domain("un.org")
    assert not check.allowed_domain("example.org.uk") and not check.allowed_domain("gmail.com")
    # (put together here, so that this file holds no address the check itself would stop at)
    (found,) = check.ADDRESS.findall("write to Someone.Real@" + "parliament.uk. Thanks")
    assert found == ("Someone.Real", "parliament.uk")
    assert check.ADDRESS.findall("uses: actions/checkout@v4 and pkg@2.0.1") == []


def test_no_tracked_file_holds_the_charitys_mailbox_or_any_gmail_address_of_the_sites_own():
    """The charity's operations mailbox is at Gmail, and its address is in the server's mail settings and the
    charity's own operations notes, never in this repository, which is public (decision 52). So no tracked file
    holds a Gmail address. The one exception is not the site's to change: the UN's own record of the General
    Debate, kept in data_static/ as the UN published it, where a mission gives its own address. The charity's
    address is in no tracked file at all, the UN's records included."""
    def holding(pattern: str, *paths: str) -> list[str]:
        found = subprocess.run(["git", "-C", str(REPO), "grep", "-l", "-I", "-i", "-E", pattern, "--", *paths],
                               capture_output=True, text=True)
        assert found.returncode in (0, 1), found.stderr     # 1: no file holds it
        return found.stdout.split()

    assert holding(r"[a-z0-9._-]+@gmail\.com", ".", ":(exclude)data_static") == []
    assert holding("wheretheystand" + "uk") == []
    letters = sorted((REPO / "outreach").glob("*/*.txt"))
    signed = [letter for letter in letters if "[the charity's email address]" in letter.read_text(encoding="utf-8")]
    assert [letter.name for letter in signed] == ["un-general-debate.txt", "un-library.txt"]
    assert '"[the charity\'s email address]"' in (REPO / "outreach" / "README.md").read_text(encoding="utf-8")
