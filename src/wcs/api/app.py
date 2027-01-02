"""The web service: the site's pages, and an API for questions, briefings and the record's coverage.

    wcs serve                      # http://127.0.0.1:8000
    wcs serve --behind-proxy       # on a server, behind Caddy (trusts X-Forwarded-For)

Endpoints:

* ``POST /api/ask``: a briefing, streamed as server-sent events (``plan``, ``sources``, ``text``, ``citation``,
  ``final``, ``error``), the same events as ``Pipeline.run``. When a cap is reached, or no API key is set, the
  sources are still shown, which costs nothing.
* ``POST /api/search``: the plan and ranked sources only, read by the built-in rules (no model call).
* ``GET /api/meta``: what the record covers, and whether briefings are being written.
* ``GET /api/status``: the last data update and its warnings, the latest record from each source, and whether
  briefings are available or paused by a spending cap (for ``/status``, and checks from outside).
* ``POST /api/report``: a problem report from the corrections page ("An error", "An unfair description", "Remove a
  private person's details", "A complaint about how we handle your information" or "Something else").
* ``POST /api/statements``: a statement under the right of reply, held until the owner has confirmed who sent it;
  ``GET /api/statements?page=/b/<id>`` (or ``?country=KEN``): the published statements beside a briefing (or a
  country's). They are never part of the record (``wcs.replies``).
* ``GET /api/briefings/<id>``: a saved briefing; ``GET /api/corrections``: the public log of what has been put right.
* ``GET /api/check``: counts and ages for the charity's nightly check of its sites, to whoever holds the check
  token (``WCS_CHECK_TOKEN`` in deploy/.env; wts-core docs/adr/0010). With no token set, the address isn't there.
* ``GET /api/countries``, ``GET /api/groups``: for the filters.
* The read-only addresses (meta, countries, groups, corrections, status, a briefing and the statements) are
  described for readers on ``/data`` (``web/site/data.html``; decision 54).
* ``GET /api/health``.
* ``GET /robots.txt``, ``GET /sitemap.xml``, and the pages, with the site's address filled in for link previews
  (``[site] url``, or ``WCS_SITE_URL``, or ``https://`` and ``DOMAIN``). A page's address is ``/<name>``, without
  ``.html`` (the home page's, ``/``), as its canonical link says (decision 46); ``/<name>.html``, ``/<name>/`` and
  ``/<name>.html/`` are sent there for good (301) in one step, with the query kept, as are ``/index``,
  ``/index.html`` and ``/index/`` to ``/``. Pages that moved (``MOVED_PAGES``: ``/press`` to ``/use-it``, ``/terms``
  and ``/accessibility`` to sections of ``/small-print``) are sent there in one step from any form of their old
  address; ``/developers``, where Where MPs Stand documents its API, is sent to ``/data``. The home page has the
  latest vote beside its question box (``latest_vote``). The sitemap gives the day each page last changed, from
  ``WCS_PAGE_DATES`` (``page_dates``), and no day for a page it has none for. The pages share one header and footer:
  ``<!--#include header-->`` is replaced by ``web/partials/header.html``, and ``<!--#include family/shelf-->`` by the
  Where They Stand family kit's ``web/site/family/shelf.html``, as are its footer and head (see ``render_page``). The
  privacy notice includes the blocks it shares with the family's other notices from the kit's
  ``web/partials/privacy/``, which is not served (decision 53). ``/sitemap.xml`` is an index of
  ``/sitemap-pages.xml`` (those pages), ``/sitemap-votes.xml``, ``/sitemap-topics.xml`` and
  ``/sitemap-countries.xml``.
* ``GET /votes``, ``/votes/session-<n>`` and ``/votes/<symbol>``: the General Assembly's recorded
  votes, a page for each, written on the server from the votes file (``wcs.api.votes``; decision 26).
* ``GET /countries``, ``/countries/<code>`` and ``/countries/<code>/votes``: a page for each country
  in the record, written on the server from the site's data (``wcs.api.country_pages``; decision 29), in
  ``/sitemap-countries.xml``.
* Measurement for Google Ad Grants (``wcs.api.measurement``; decision 28): off as it ships, when no page changes
  and ``/family/measure.js`` is not served. On (``[ads]``), every page loads the family kit's ``measure.js`` and has
  "Measurement choices" in its footer, and ``/privacy`` is the measurement version of the notice.

Spending is capped per day and per month (``[usage]``), each visitor has a daily limit and a per-minute rate limit,
and identical questions are answered from a cache until the data changes. The flow of a question, from its
arrival to its last event, is the Where They Stand sites' shared briefing desk (wts-core, ``wts_core.briefing``;
its docs/adr/0009): the route here describes the request (``Ask``) and streams what the desk gives back. What is
this site's own in that flow is in ``SiteHooks``, ``answer_key`` and ``sources_only`` below.
"""

from __future__ import annotations

import hashlib
import hmac
import html
import json
import logging
import mimetypes
import os
import re
import tomllib
from collections.abc import Callable, Collection, Iterator
from pathlib import Path
from typing import Any, Literal
from urllib.parse import parse_qsl, urlencode, urlsplit

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exception_handlers import http_exception_handler
from fastapi.responses import (
    FileResponse,
    HTMLResponse,
    JSONResponse,
    PlainTextResponse,
    RedirectResponse,
    Response,
    StreamingResponse,
)
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.exceptions import HTTPException as StarletteHTTPException
from wts_core.briefing import Ask, Hooks, TooManyRequests, desk_parts, sse
from wts_core.checks import curl_quotes
from wts_core.cli import backup_ages, check_route, last_day_figures, latest_week_figures
from wts_core.dates import long_date
from wts_core.events import Event
from wts_core.observe import LOGGER, SqliteBriefingLog, briefing_config, json_logging
from wts_core.ports import SYSTEM_CLOCK, SYSTEM_RANDOM, BriefingConfig, Clock, Random
from wts_core.replies import Item, Refused
from wts_core.state import StateDB
from wts_core.usage import (
    SavedBriefings,
    cache_key,
    client_address,
    token_id,
    visitor_code,
)

from wcs import adapters, erased
from wcs.api.council_votes import INDEX_PATH as COUNCIL_INDEX
from wcs.api.council_votes import CouncilVotePages
from wcs.api.country_pages import INDEX_PATH as COUNTRIES_INDEX
from wcs.api.country_pages import CountryPages
from wcs.api.crowd import Crowd, Places
from wcs.api.measurement import NEVER_SERVED, SCRIPT, measure_tag, privacy_draft, with_measurement
from wcs.api.topic_pages import INDEX_PATH as TOPICS_INDEX
from wcs.api.topic_pages import TopicPages
from wcs.api.votes import INDEX_PATH as VOTES_INDEX
from wcs.api.votes import SESSION_KEY, SLUG, VotePages, statements_html
from wcs.api.votes import STATEMENTS as STATEMENTS_HERE
from wcs.cards import card_png, counts_in_words, shown_counts
from wcs.config import INSTRUCTIONS_VERSION, REPO_ROOT, SITE, Settings, load_settings
from wcs.index.lance import has_record, open_index
from wcs.messages import MESSAGES
from wcs.profiles import for_page as profile_for_page
from wcs.rag.answer import briefing_model
from wcs.rag.checks import rechecked, shown
from wcs.rag.pipeline import AskRequest, Pipeline
from wcs.rag.query_parse import parse_model
from wcs.reference.lives import on_lives
from wcs.replies import (
    MAX_CHARS,
    NOT_ENDORSED,
    SiteItems,
    as_shown,
    briefing_id,
    check_country,
    hidden_records,
    note_in_place,
    open_complaints,
    open_replies,
    vote_item,
)
from wcs.sources import gadebate
from wcs.state import BACKUPS, ERASED_EXTRA, hidden_questions, open_state

log = logging.getLogger(__name__)
mimetypes.add_type("font/woff2", ".woff2")  # missing from slim images' MIME lists

SITE_DIR = REPO_ROOT / "web" / "site"
PARTIALS_DIR = REPO_ROOT / "web" / "partials"
# so that a proxy passes each event on as it is written
STREAM_HEADERS = {"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}
# How many visitors the per-minute limiter holds before it forgets the idle ones.
FORGET_IDLE_VISITORS_OVER = 50_000
# Pages carry this in place of the site's address (in canonical links and link previews); it is filled in as they
# are served.
SITE_MARK = "__SITE__"
PAGE_NAME = re.compile(r"[a-z0-9-]{1,40}")
# where the server writes the home page's list of topic briefings (decision 27)
TOPICS_HERE = "<!--#topics-->"
# where the server writes the home page's latest vote, beside the question box (latest_vote)
LATEST_VOTE_HERE = "<!--#latest-vote-->"
# The pages that moved on 5 December 2026 (decision 48): each old address, in each of its forms, is sent to the new
# one with one permanent redirect, keeping the query. Terms and Accessibility are sections of The small print.
MOVED_PAGES = {"press": "/use-it", "terms": "/small-print", "accessibility": "/small-print#accessibility",
               "developers": "/data"}
PAGE_DATE = re.compile(r"([a-z0-9-]{1,40}):(\d{4}-\d{2}-\d{2})")


class Turn(BaseModel):
    """An earlier question in the conversation. Only its words are taken: an earlier answer sent with it is
    ignored, as the model would read it as a briefing the site wrote."""
    question: str = Field(max_length=500)


class AskBody(BaseModel):
    question: str = Field(min_length=3, max_length=500)
    mode: Literal["summary", "comprehensive"] = "summary"
    recency: float | None = Field(default=None, ge=0, le=1)
    role_weight: float | None = Field(default=None, ge=1, le=2)
    history: list[Turn] = Field(default_factory=list, max_length=4)
    sources_only: bool = False
    # These are the fields the API takes, and all there are: a field of any other name is ignored, as it always
    # was. A search plan sent with the question is one of them: the question is always read by the site itself,
    # so a plan can neither replace the question nor put its own reading under it on a saved briefing. Nothing
    # says which saved briefing a follow-up question follows on from, so a briefing's record is never marked
    # "followed up" on this site (the record of a follow-up says that it was one).


class ReportBody(BaseModel):
    # The first two are the family's routes (the impartiality policy, section 7.1): "An error" and "An unfair
    # description". A statement in someone's own words has its own form (StatementBody). "problem" is
    # what the form sent before the routes were named, and is still taken from links and pages kept from then;
    # "takedown" is a request to remove a private person's details, which comes first; "data-protection" is a
    # complaint about how the site handles the sender's information (wcs.replies.COMPLAINT; decision 51).
    kind: Literal["error", "unfair", "problem", "takedown", "data-protection", "other"] = "error"
    page: str = Field(default="", max_length=300)
    message: str = Field(min_length=5, max_length=4000)
    contact: str = Field(default="", max_length=200)


class StatementBody(BaseModel):
    """A statement under the right of reply (``wcs.replies``): checked again in the handler, with words for the
    reader."""
    page: str = Field(max_length=300)
    name: str = Field(max_length=200)
    role: str = Field(max_length=200)
    text: str = Field(max_length=MAX_CHARS + 100)
    link: str = Field(default="", max_length=500)
    email: str = Field(max_length=200)


# Browsers and Cloudflare may keep these for a year without asking again: a stylesheet's or script's address
# carries a hash of its content (/styles.css?v=<hash>), so a changed file has a new address, and the fonts' names
# carry their own codes (a changed font must be given a new name). Pages are checked on every visit, so they always
# point at the current files.
FOREVER = "public, max-age=31536000, immutable"
ALWAYS_CHECK = "no-cache"
# The family kit's fonts keep their names when the kit changes, so they are kept for a week, not a year.
A_WEEK = "public, max-age=604800"
A_DAY = "public, max-age=86400"
ASSET_REF = re.compile(r'((?:href|src)=")/([A-Za-z0-9_-]+(?:/[A-Za-z0-9_-]+)?\.(?:css|js))(")')
# The family kit's partials are put into the pages by the server, not served on their own. Its VERSION file is
# served, as on every site of the family: the charity's nightly family check reads it at /family/VERSION.
FAMILY_PRIVATE = re.compile(r"family/[^/]+\.html")
# A partial's name, or one in a folder: ``family/shelf`` (the kit's, in the site's folder), ``privacy/rights`` and
# ``privacy/measurement/rights`` (the kit's blocks of the privacy notice, in the partials' folder; decision 53)
INCLUDE = re.compile(r"^([ \t]*)<!--#include ([a-z0-9-]+(?:/[a-z0-9-]+){0,2})-->", re.M)
NAV = re.compile(r"<nav\b.*?</nav>", re.S)
NOTICES = "<!-- wts:notices -->"  # the slot in the family kit's footer.html for the site's notices
# A link to one of the site's own pages by its old address, with ".html", in a piece of the family kit (synced from the
# kit and not edited here): written without it, as every other link on the site is (decision 46). Since kit 2.8.0 the
# kit gives this site's addresses without ".html" itself, so this has nothing to do; it is kept, as it costs nothing,
# so that a kit that wrote one again would not put a redirected link on every page (tests/test_addresses.py)
OWN_HTML_LINK = re.compile(r'(href="/(?:[a-z0-9-]+/)*[a-z0-9-]+)\.html(?=["#?])')


def asset_versions(site: Path, measure: bool = False) -> dict[str, str]:
    """A short hash of the content of each stylesheet and script in the site's folder and the family kit's (the
    kit's print.js, and its measure.js while measuring)."""
    files = [*site.glob("*.css"), *site.glob("*.js"), *site.glob("family/*.css"),
             *([site / "family" / "print.js"] if (site / "family" / "print.js").is_file() else []),  # kit 2.11.0
             *([site / SCRIPT] if measure and (site / SCRIPT).is_file() else [])]
    return {p.relative_to(site).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()[:12] for p in sorted(files)}


def versioned(page: str, versions: dict[str, str]) -> str:
    """The page with its stylesheets' and scripts' addresses carrying their content's hash."""
    return ASSET_REF.sub(lambda m: f"{m[1]}/{m[2]}?v={versions[m[2]]}{m[3]}" if m[2] in versions else m[0], page)


def expand_includes(page: str, site: Path, partials: Path) -> str:
    """The page with each ``<!--#include name-->`` replaced by ``partials/name.html``, or, for ``family/name``, by
    the family kit's ``site/family/name.html``. A partial may be in a folder of the partials: the privacy notice
    takes the blocks it shares with the family's other notices from the kit's ``partials/privacy/`` (``privacy/rights``,
    and ``privacy/measurement/rights`` in the measurement version; decision 53), a folder that is not served. Partials
    may include others (the header includes the family's endorsement, the footer the kit's shelf and footer), and the
    kit's footer has ``partials/notices.html`` in its slot for the site's notices. A missing partial is an error, so
    a mistake shows when the site starts, not on a visitor's page."""
    def one(m: re.Match) -> str:
        indent, name = m[1], m[2]
        path = site / f"{name}.html" if name.startswith("family/") else partials / f"{name}.html"
        if not path.is_file():
            raise FileNotFoundError(f"{m[0].strip()}: there is no {path}")
        lines = path.read_text(encoding="utf-8").rstrip("\n").split("\n")
        return "\n".join(indent + line if line else line for line in lines)  # indented where it is included

    for _ in range(5):
        if "<!--#include " not in page:
            break
        page = INCLUDE.sub(one, page)
    if NOTICES in page:  # the site's own notices, in the family kit's footer after its independence line
        page = page.replace(NOTICES, " ".join((partials / "notices.html").read_text(encoding="utf-8").split()))
    # the site's pages are at addresses without ".html" (decision 46): a link the kit wrote with it would be written
    # without it, so that no link on a page is redirected (none does since kit 2.8.0; OWN_HTML_LINK)
    return OWN_HTML_LINK.sub(r"\1", page)


def mark_current(page: str, here: str | None) -> str:
    """Marks the link to this page in the page's navigation with ``aria-current``, as the header and footer are
    shared by every page."""
    if not here:
        return page
    link = f'<a href="{here}">'
    return NAV.sub(lambda m: m[0].replace(link, f'<a href="{here}" aria-current="page">'), page)


def render_page(path: Path, site: Path, partials: Path, versions: dict[str, str], tag: str = "",
                name: str | None = None) -> str:
    """A page as served (before the site's address is filled in): partials included, the kit's measure.js and
    "Measurement choices" while measuring (``tag``; docs/DECISIONS.md, 28), its own link in the navigation marked,
    and its stylesheets' and scripts' addresses carrying their hash. ``name``: the page it is served as, when that
    is not its file's (the measurement version of the privacy page)."""
    name = name or path.stem
    here = None if name == "404" else "/" if name == "index" else f"/{name}"
    page = with_measurement(expand_includes(path.read_text(encoding="utf-8"), site, partials), tag)
    return versioned(mark_current(page, here), versions)


def page_dates(spec: str | None) -> dict[str, str]:
    """The day each page last changed, by name, from ``WCS_PAGE_DATES`` ("about:2026-11-19 index:2026-11-18 ..."):
    the date of the last commit to change ``web/site/<name>.html``, which deploy/update.sh reads from git and builds
    into the image. It is for the sitemap's lastmod; without it (a build that wasn't given the dates) the sitemap
    gives none, rather than a date that isn't true."""
    return dict(PAGE_DATE.findall(spec or ""))


class SiteFiles(StaticFiles):
    """The site's files, with how long each may be kept (see FOREVER)."""

    def __init__(self, *, versions: dict[str, str], hidden: Collection[str] = (), **kw: Any):
        super().__init__(**kw)
        self.versions = versions
        self.hidden = frozenset(hidden)  # files of the site's folder that are not served (the kit's measure.js, off)

    def cache_control(self, path: str, scope: dict[str, Any]) -> str:
        query = dict(p.split("=", 1) for p in scope.get("query_string", b"").decode().split("&") if "=" in p)
        if path in self.versions and query.get("v") == self.versions[path]:
            return FOREVER
        if path.startswith("fonts/") and path.endswith(".woff2"):
            return FOREVER
        if path.startswith("family/fonts/") and path.endswith(".woff2"):
            return A_WEEK
        if path.endswith((".png", ".svg", ".ico")):
            return A_DAY
        return ALWAYS_CHECK  # pages, and a script or stylesheet asked for without (or with an old) hash

    async def get_response(self, path: str, scope):
        if FAMILY_PRIVATE.fullmatch(path) or path in self.hidden:
            raise HTTPException(404, "Not found")
        if scope["path"].endswith("/"):
            # a file's address with a slash after it (/app.js/) is not an address of the site's; a page's is sent
            # to the page (page_moved), and the files are served at their own addresses only
            raise HTTPException(404, "Not found")
        response = await super().get_response(path, scope)
        if response.status_code == 404:  # Starlette's own 404.html: shown by the app instead, as for every page
            raise HTTPException(404, "Not found")
        if response.status_code in (200, 304):
            response.headers["Cache-Control"] = self.cache_control(path, scope)
        return response


def data_stamp(settings: Settings) -> str:
    """Changes whenever the index is rebuilt, so cached briefings are not served from older data."""
    path = settings.index_dir / "state.json"
    return str(int(path.stat().st_mtime)) if path.exists() else "none"


def council_first_record(settings: Settings) -> Any:
    """The first day of the site's Security Council records (where drafts not adopted are read from)."""
    from wcs.sources.council import records_begin

    try:
        return records_begin(settings)
    except Exception:  # noqa: BLE001 - a page is served whatever the record's state
        return None


def coverage(settings: Settings) -> dict[str, Any]:
    """First and last date, and number of speeches, for each source; the votes' range."""
    import duckdb

    from wcs.store.parquet import council_votes_path, record_path, votes_path, years

    out: dict[str, Any] = {}
    con = duckdb.connect()
    for source in ("sc", "gd", "ga"):
        files = [str(record_path(settings.parquet_dir, source, y)) for y in years(settings.parquet_dir, source)]
        if files:
            first, last, n = con.execute(f"SELECT min(date), max(date), count(*) FROM read_parquet({files!r}, "
                                         "union_by_name=true)").fetchone()
            out[source] = {"from": first, "to": last, "speeches": n}
    if votes_path(settings.parquet_dir).exists():
        first, last, n = con.execute(f"SELECT min(date), max(date), count(DISTINCT undl_id) FROM "
                                     f"read_parquet('{votes_path(settings.parquet_dir)}')").fetchone()
        out["votes"] = {"from": first, "to": last, "resolutions": n}
    if council_votes_path(settings.parquet_dir).exists():
        first, last, n = con.execute(f"SELECT min(date), max(date), count(DISTINCT vote_id) FROM "
                                     f"read_parquet('{council_votes_path(settings.parquet_dir)}')").fetchone()
        out["council_votes"] = {"from": first, "to": last, "votes": n}
    return out


COVERAGE_LABELS = (("gd", "General Debate"), ("ga", "General Assembly debates"), ("sc", "Security Council debates"),
                   ("votes", "General Assembly votes"), ("council_votes", "Security Council votes"))
COVERAGE_LIST = re.compile(r'(<dl class="facts" id="coverage">).*?(</dl>)', re.S)


def coverage_list(page: str, cover: dict[str, Any]) -> str:
    """The home page with what the record covers written into it, as the page's script would write it ("1946 to
    19 November 2026"), so that a reader without scripts, and a search engine that may not ask the API, sees the
    dates and never an error (A1 of the charity's review plan of 21 November 2026; Where MPs Stand's decision 40).
    The script still refreshes the list, and leaves this text in place if it can't."""
    def span(x: dict[str, Any] | None) -> str:
        return f"{str(x['from'])[:4]} to {long_date(str(x['to'])[:10])}" if x and x.get("from") and x.get("to") \
            else "not loaded yet"
    if not cover:
        return page  # nothing read in yet, or the record can't be read: the page's own words ("from 1946")
    rows = "".join(f"\n          <div><dt>{label}</dt><dd>{html.escape(span(cover.get(key)))}</dd></div>"
                   for key, label in COVERAGE_LABELS)
    return COVERAGE_LIST.sub(lambda m: f"{m.group(1)}{rows}\n        {m.group(2)}", page, count=1)


LIVE_TITLE_MAX = 110  # characters of a resolution's title in the home page's latest vote


def latest_vote(votes: VotePages, council: CouncilVotePages, hidden: Callable[[str], bool]) -> str:
    """The home page's strip beside the question box (the family kit's ``wts-live``; decision 48): the latest vote in
    the General Assembly or the Security Council, whichever is newer (the Council's on the same day), from the votes
    files, with its date, what it was on, its result in the record's words and a link to its page. Nothing if no vote
    has been read in, or the files can't be read. A vote whose page is hidden while a concern is decided is passed
    over. Written by the server, so it is there without a script; it holds facts with their dates, and nothing in it
    moves."""
    from wcs.api.votes import result_words, shorten

    try:
        ga = next((v for v in votes.catalog().newest_first if not hidden(v.path)), None)
        sc = next((v for v in council.catalog().newest_first if not hidden(v.path)), None)
    except Exception:  # noqa: BLE001 - the page is served whatever the record's state
        log.warning("home page: the latest vote could not be read", exc_info=True)
        return ""
    if ga is None and sc is None:
        return ""
    if sc is not None and (ga is None or sc.on >= ga.on):
        body, on, path, more = "Security Council", sc.on, sc.path, (COUNCIL_INDEX, "More votes in the Security Council")
        about = f"{sc.name}: {shorten(sc.subject, LIVE_TITLE_MAX)}" if sc.subject else sc.heading
        result = council.result_line(sc)
    else:
        assert ga is not None
        body, on, path, more = "General Assembly", ga.on, ga.path, (VOTES_INDEX, "More recorded votes in the General "
                                                                                 "Assembly")
        about = f"{ga.name}: {shorten(ga.title, LIVE_TITLE_MAX)}"
        words = result_words(ga.counts)
        result = words[:1].upper() + words[1:]
    esc = html.escape
    return ('      <aside class="wts-live home-live" aria-labelledby="latest-vote-head">\n'
            '        <h2 class="wts-live__label" id="latest-vote-head">Latest vote at the UN</h2>\n'
            f'        <p class="wts-live__meta">{esc(body)}, {esc(long_date(on))}</p>\n'
            f'        <p class="wts-live__title"><a href="{esc(path)}">{esc(about)}</a></p>\n'
            f'        <p class="home-live__result">{esc(result)}.</p>\n'
            f'        <p class="wts-live__more"><a href="{more[0]}">{more[1]}</a></p>\n'
            "      </aside>")


def update_status(settings: Settings) -> dict[str, Any]:
    reports = sorted((settings.data_dir / "logs").glob("update-*.json"))
    if not reports:
        return {"last_update": None}
    r = json.loads(reports[-1].read_text())
    return {"last_update": {k: r.get(k) for k in ("started", "finished", "ok", "latest_meeting", "warnings", "errors")},
            "general_debate": r.get("gd"), "general_debate_website": gadebate.last_check(settings),
            "years_written": r.get("years_written"), "updates_kept": len(reports)}


def site_url(settings: Settings, request: Request) -> str:
    """The site's public address, without a trailing slash."""
    url = settings.section("site").get("url") or os.environ.get("WCS_SITE_URL")
    if not url and os.environ.get("DOMAIN"):
        url = f"https://{os.environ['DOMAIN']}"
    return (url or str(request.base_url)).rstrip("/")


def briefing_title(when: str | None = None) -> str:
    """A briefing's title in the page's title and link preview: the site's own words and the date it was written,
    never the reader's question (decision 7), which the page shows as a reader's question."""
    return f"Briefing from UN records, {long_date(when)}" if when else "Briefing from UN records"


FAMILY_CARD = re.compile(r'(<meta property="og:image" content=")[^"]*(">)')
FAMILY_CARD_ALT = re.compile(r'(<meta property="og:image:alt" content=")[^"]*(">)')


def question_page(page: str, base: str, query: str, path: str = "/", when: str | None = None,
                  card_alt: str | None = None) -> str:
    """The home page for a shared question (``/?q=...``) or a saved briefing (``/b/<id>``, written on ``when``):
    its title and link preview are the site's own (``briefing_title``). The briefing itself is shown by the
    page's script, so the page is not for search engines to index. A saved briefing with a written answer
    (``card_alt``, its card's text alternative) has its own share card, at ``/b/<id>/card.png`` (``wcs.cards``)."""
    title = html.escape(briefing_title(when), quote=True)
    page = re.sub(r"<title>.*?</title>", f"<title>{title} | Where Countries Stand</title>", page, count=1,
                  flags=re.S)
    page = re.sub(r'<meta property="og:title" content="[^"]*">', f'<meta property="og:title" content="{title}">',
                  page, count=1)
    if when is not None:
        # the description is the site's own words about the briefing, never the reader's question (decision 7)
        said = html.escape(saved_description(when), quote=True)
        page = re.sub(r'<meta (name="description"|property="og:description") content="[^"]*">',
                      lambda m: f'<meta {m[1]} content="{said}">', page, count=2)
    if card_alt is not None:
        page = FAMILY_CARD.sub(lambda m: f"{m[1]}{SITE_MARK}{path}/card.png{m[2]}", page, count=1)
        page = FAMILY_CARD_ALT.sub(lambda m: f"{m[1]}{html.escape(card_alt, quote=True)}{m[2]}", page, count=1)
    here = path + (f"?{html.escape(query, quote=True)}" if query else "")
    page = page.replace(f'content="{SITE_MARK}/"', f'content="{SITE_MARK}{here}"')
    page = page.replace(f'href="{SITE_MARK}/"', f'href="{SITE_MARK}{here}"')
    return page.replace("</head>", '  <meta name="robots" content="noindex">\n</head>', 1).replace(SITE_MARK, base)


def shown_note(note: str | None) -> str | None:
    """The owner's public note in the corrections log as it is shown: with the curly apostrophes and quotation marks
    of the site's own text ("a reader's question" -> "a reader’s question"). It is stored as it was typed."""
    return curl_quotes(note) if note else note


# A question asked from a country's page (its form sends the home page's three choices as ``kind``, having no
# script; wcs.api.country_pages, the owner's answer of 4 December 2026), as the home page's own address has it: the
# choice's parameters after the others, as the home page's script writes them
ASKED_AS = {"summary": (), "comprehensive": (("mode", "comprehensive"),), "sources": (("sources", "1"),)}


def asked_address(query: str) -> str | None:
    """The home page's own address for a question sent with ``kind`` (``/?q=…&kind=sources`` is ``/?q=…&sources=1``,
    ``kind=comprehensive`` is ``mode=comprehensive``, and ``kind=summary`` is the question alone), so that a briefing
    has one address however it was asked for. None when there is no ``kind``: the address is the home page's own."""
    params = parse_qsl(query, keep_blank_values=True)
    kinds = [v for k, v in params if k == "kind"]
    if not kinds:
        return None
    rest = [(k, v) for k, v in params if k not in ("kind", "mode", "sources")]
    rest.sort(key=lambda kv: kv[0] != "q")  # the question first, as the home page writes it
    query = urlencode(rest + list(ASKED_AS.get(kinds[-1], ())))
    return "/?" + query if query else "/"


CORRECTIONS_FILE = "corrections.toml"  # beside the settings file: config/corrections.toml


def left_off_log(settings: Settings) -> dict[str, str]:
    """The withdrawn briefings left off the corrections log (config/corrections.toml): each id, with the reason it
    is left off. Each stays withdrawn, and its address still says so. An entry without an id or a reason stops the
    site starting, so that nothing is left off the log by mistake or without saying why."""
    path = settings.config_path.parent / CORRECTIONS_FILE
    if not path.is_file():
        return {}
    with path.open("rb") as fh:
        entries = tomllib.load(fh).get("left_off") or []
    out: dict[str, str] = {}
    for entry in entries:
        bid, reason = str(entry.get("briefing_id") or "").strip(), str(entry.get("reason") or "").strip()
        if not bid or not reason:
            raise ValueError(f"{path}: each [[left_off]] needs a briefing_id and a reason: {entry!r}")
        out[bid] = reason
    return out


def saved_description(when: str) -> str:
    """A saved briefing's description for search and link previews: what it is and when it was written, in the
    site's words. The question is not in it: it is a reader's, and the page shows it as theirs (decision 7)."""
    return (f"A briefing written by AI on {long_date(when)} from the United Nations’ own records, with each point "
            "checked against its source.")


def new_briefing_id(chance: Random) -> str:
    """A saved briefing's id, for its address (/b/<id>): eleven characters from the source of chance."""
    return token_id(8, random=chance)


def answer_key(settings: Settings, body: AskBody, *, model: bool, cache_hours: float,
               hidden: Collection[str] = ()) -> str | None:
    """The answer cache's key for a question: everything an answer depends on. The question (its case and spacing
    apart), what the reader chose, the model, the data's stamp, the version of the instructions, and the records
    hidden while a concern about each is decided (``hidden``, their ids): change any of them and an answer written
    before is not served again. So a question asked while a record is hidden is written afresh, without it, and
    not answered with a briefing written before; with nothing hidden the key is the one it always was. None when
    nothing is to be cached or looked for: there is no model or no cache, or the question follows on from another
    (its answer depends on what came before)."""
    if not model or cache_hours <= 0 or body.history:
        return None
    # "plan" was a field of the body; it is kept in the key, empty, so that keys made before stay the same
    return cache_key({"q": " ".join(body.question.lower().split()), "plan": None,
                      **body.model_dump(exclude={"question"}),
                      "model": settings.answer.get("model"), "data": data_stamp(settings),
                      "instructions": INSTRUCTIONS_VERSION, **({"hidden": sorted(hidden)} if hidden else {})},
                     length=64)


def models_called(settings: Settings) -> tuple[str, str]:
    """Every model the site calls: the one that writes briefings and the one that reads questions (the same one
    where no other is set). Each must have its own prices in the settings (``require_prices_for``)."""
    return briefing_model(settings), parse_model(settings)


def filters_set(body: AskBody) -> tuple[str, ...]:
    """Which choices the reader made beyond the question, for the record of the briefing: their names, never their
    values."""
    return tuple(sorted(name for name in ("recency", "role_weight") if getattr(body, name) is not None))


def configuration(settings: Settings, log: SqliteBriefingLog | None) -> BriefingConfig:
    """Everything that could change a briefing, and the short id of it all: what goes into each briefing's record,
    so a figure can be compared before and after a change. Never a key, and nothing about a reader. Given the record
    of briefings, the same call keeps the settings behind the id there."""
    answer, embedding = settings.answer, settings.embedding
    # source excerpts (decision 32) are part of it only while they are on: off, the id is the one it always was
    excerpt_words = int(answer.get("source_excerpt_words", 0))
    return briefing_config(
        log=log, model=str(answer.get("model")), parse_model=parse_model(settings),
        instructions=SITE.instructions_version, site_version=SITE.version,
        also={"ranking": dict(settings.ranking),
              "embedding": {k: embedding.get(k) for k in ("backend", "model", "dim", "passage_words")},
              "answer": {k: answer.get(k) for k in ("summary_sources", "comprehensive_sources", "summary_effort",
                                                    "comprehensive_effort", "query_parse_effort", "max_tokens",
                                                    "use_fallbacks", "cache_instructions")}
              | ({"source_excerpt_words": excerpt_words} if excerpt_words else {})})


def start_logging(settings: Settings, clock: Clock = SYSTEM_CLOCK) -> logging.Handler:
    """Turn the structured log on for this process: one line of JSON for each stage a briefing reaches and one for
    how it ended, in data/logs/briefings.jsonl. A line holds the record's id, a stage's name, milliseconds and an
    error's class name, and nothing else: never a question, an address or a visitor's code (wts-core
    docs/adr/0012). Kept for 14 days or 50 MB, whichever is less (``[logs]``)."""
    logs = settings.section("logs")
    handler = json_logging(settings.logs_dir / "briefings.jsonl", site=SITE, max_bytes=int(logs["max_bytes"]),
                           keep=int(logs["keep"]), days=int(logs["days"]), clock=clock)
    lines = logging.getLogger(LOGGER)
    lines.addHandler(handler)
    lines.setLevel(logging.INFO)
    lines.propagate = False
    return handler


def hidden_now(briefing_id: str | None, events: list[Event], hidden: list[dict[str, Any]]) -> list[Event] | None:
    """What is sent in place of a cached briefing that is not to be shown now, or None when it can be: the reading
    of the question, the sources that are not themselves hidden, and the note in the briefing's place. The
    briefing is hidden itself, or one of its sources is a record that is (``wcs.replies.note_in_place``)."""
    note = note_in_place(briefing_id, events, hidden)
    if note is None:
        return None
    records = hidden_records(hidden)
    kept = [{**e, "sources": [card for card in e.get("sources") or [] if card.get("record_id") not in records]}
            if e.get("type") == "sources" else e for e in events if e.get("type") in ("plan", "sources")]
    return [*kept, {"type": "final", "answer": None, "usage": None, "note": note}]


def without_counts(event: Event) -> Event:
    """An event as a reader is sent it: the token counts of a plan or a final event are for the spending record
    (which has them by then), not for the browser. Blanked, not taken out, as saved briefings have always had
    them."""
    return {**event, "usage": None} if event.get("type") in ("plan", "final") and event.get("usage") else event


WITHDRAWN = "This briefing has been withdrawn: {reason}"  # what a withdrawn briefing's address says


class SiteHooks(Hooks):
    """This site's own steps in the flow of a briefing (``wts_core.briefing.Hooks``)."""

    def __init__(self, hidden: Callable[[], list[dict[str, Any]]], archive: SavedBriefings | None = None) -> None:
        self._hidden = hidden  # the items hidden now, while a concern about each is decided
        self._archive = archive  # saved briefings: one that has been withdrawn is not played again

    def on_cached(self, ask: Ask, events: list[Event]) -> list[Event] | None:
        """A cached briefing as shown today: its points to check and its judgemental-word marks judged again by
        the current rules, and its quotes curled (``rechecked``), then the display rule for quotations (``shown``).

        A briefing that has been taken down is not played again. One that has been withdrawn, or is hidden by
        its own address while a concern is decided: None, which tells the desk to treat the question as one
        with no cached answer (wts-core 0.3.0). The caps are then checked and the briefing is written afresh in
        the same request, counted and saved as any other, and stored over the copy that was refused. (The
        commands that withdraw and hide drop the copy at once; this is for a copy they did not reach, such as
        one made before that was so.) One that has among its sources a record that is hidden: the note is sent
        in its place, with the sources that are not hidden (``hidden_now``); the cache's key carries the hidden
        records, so this is only for a copy that should not have been found."""
        final = next((e for e in events if e.get("type") == "final"), {})
        bid = final.get("briefing_id")
        hidden = self._hidden()
        saved = self._archive.get(bid) if self._archive is not None and bid else None
        if (saved is not None and saved.withdrawn_at) or (bid and any(h["item"] == f"/b/{bid}" for h in hidden)):
            return None
        instead = hidden_now(bid, events, hidden)
        return [without_counts(e) for e in (shown(rechecked(events)) if instead is None else instead)]

    def on_event(self, ask: Ask, event: Event) -> Event | None:
        """An error is sent to the reader as its message and nothing else, as it always was here: whatever else
        the pipeline put in the event (the token counts of a call the model declined) is for the spending record,
        which has it by now. So are the token counts of a plan or a final event (``without_counts``)."""
        if event.get("type") == "error":
            return {"type": "error", "message": event.get("message", "")}
        return without_counts(event)

    def for_this_reader(self, ask: Ask, final: Event) -> Event:
        """A new briefing's final event as it is sent, once it has been saved and cached as the verifier wrote it:
        through the display rule for quotations (``wcs.rag.checks.shown``), as a saved or cached one is."""
        return shown([final])[0]


def site_parts(settings: Settings, db: StateDB, clock: Clock = SYSTEM_CLOCK, random: Random = SYSTEM_RANDOM) -> Any:
    """Everything the flow of a briefing is made of, from [usage]: prices, limits, the spending record, the caps,
    the per-minute limiter, the places in progress, the answer cache, saved briefings and the notes of failed
    briefings (kept 90 days, as the privacy notice says), on the one clock. This is also the start-up check: every
    limit, price and message the flow needs, with whatever is missing named together in one error. Prices are
    strict: the model that writes briefings and the model that reads questions must each have a table of its own
    under [usage.models], so neither is ever costed at another model's prices (a dearer model costed at the base
    prices undercounts, and the caps then bite late). The site and ``wcs topics refresh`` use the same parts, so a
    topic's briefing is costed, capped and kept as a reader's is."""
    return desk_parts(settings, db, MESSAGES, new_id=lambda chance: new_briefing_id(chance),
                      at_once_per_visitor="briefings_at_once_per_visitor", forget_over=FORGET_IDLE_VISITORS_OVER,
                      require_prices_for=models_called(settings), keep_failures=True, clock=clock, random=random)


def create_app(settings: Settings | None = None, pipeline: Pipeline | None = None, state: StateDB | None = None,
               behind_proxy: bool = False, *, clock: Clock = SYSTEM_CLOCK, random: Random = SYSTEM_RANDOM) -> FastAPI:
    settings = settings or load_settings()
    db = state or open_state(settings, clock)
    parts = site_parts(settings, db, clock, random)
    # A restore from a backup must not bring back what was erased after the backup was made (wcs.erased; decision
    # 46): whatever the record of erasures says and this database does not is erased again before a request is
    # served.
    try:
        put_back = erased.reapply(Path(db.path), clock.now(), ERASED_EXTRA, forget_cached=parts.cache.delete_briefing)
        if any(put_back.values()):
            log.warning(erased.said(put_back))
    except Exception:  # noqa: BLE001 - the site still starts; the nightly tidy tries again and says so
        log.exception("what was erased before a restore could not be erased again at start")
    record = SqliteBriefingLog(db, clock=clock)  # one record for each question asked (wts-core docs/adr/0012)
    votes = VotePages(settings)  # a page for each General Assembly recorded vote (decision 26)
    council = CouncilVotePages(votes)  # and for each Security Council vote (decision 30), under /votes/ too
    council.first_record = lambda: remembered("council-first", lambda: council_first_record(settings), ttl=3600)
    replies = open_replies(db, parts.archive, clock,
                           record_exists=lambda record_id: has_record(open_index(settings.index_dir), record_id),
                           vote_exists=lambda slug: votes.exists(slug) or council.exists(slug))
    desk = parts.desk(configuration(settings, record), log=record,
                      hooks=SiteHooks(replies.all_hidden, parts.archive),
                      group_of=lambda card: card.get("group"))  # the record counts each briefing's sources by group
    # No generated API pages: Swagger's page loads its script from a CDN and runs inline code, which the site's
    # content security policy blocks, so it showed a blank page. The endpoints are listed at the top of this file.
    app = FastAPI(title="Where Countries Stand", docs_url=None, redoc_url=None, openapi_url=None)
    crowd = Crowd()  # how many requests are worked on at once (api/crowd.py)
    app.add_middleware(Places, crowd=crowd)
    app.state.parts, app.state.replies, app.state.record, app.state.db = parts, replies, record, db
    app.state.votes = votes
    app.state.council = council
    # a page for each topic briefing, written on the server (decision 27)
    topics = TopicPages(settings, db, parts.archive, replies.all_hidden)
    app.state.topics = topics
    holder: dict[str, Any] = {"pipeline": pipeline}
    memo: dict[str, tuple[float, Any]] = {}
    check_token = SITE.env("CHECK_TOKEN")

    def get_pipeline() -> Pipeline:
        if holder["pipeline"] is None:
            holder["pipeline"] = Pipeline(settings)
        p = holder["pipeline"]
        engine = getattr(p, "engine", None)
        if engine is not None and getattr(engine, "hidden_records", None) is None:
            # a record hidden while a concern about it is decided is left out of every search, and so of every
            # new briefing's sources (the engine is told the ids, and knows nothing of why)
            engine.hidden_records = lambda: hidden_records(replies.all_hidden())
        return p

    def remembered(key: str, compute: Callable[[], Any], ttl: float = 600.0) -> Any:
        hit = memo.get(key)
        if hit and clock.monotonic() - hit[0] < ttl:
            return hit[1]
        value = compute()
        memo[key] = (clock.monotonic(), value)
        return value

    def visitor(request: Request) -> str:
        """The day's code for this visitor, counted against the per-minute limit. The address itself is never
        stored or logged."""
        address = client_address(request.headers, request.client.host if request.client else None,
                                 behind_proxy=behind_proxy, trust_forwarded_first=True)
        code = visitor_code(db, address, clock=clock, random=random)
        try:
            desk.allow(code)
        except TooManyRequests as exc:
            raise HTTPException(429, exc.message) from None
        return code

    def request_for(body: AskBody) -> AskRequest:
        return AskRequest(question=body.question, mode=body.mode, recency=body.recency,
                          role_weight=body.role_weight, history=[t.model_dump() for t in body.history])

    def is_the_nightly_check(request: Request) -> bool:
        """Whether the request carries the family's check token (wts-core docs/adr/0010). Such a question skips
        the answer cache, or it would prove nothing on six nights in seven, and its record is kept apart from
        readers'."""
        wanted = (check_token or "").strip()
        scheme, _, presented = request.headers.get("authorization", "").partition(" ")
        return bool(wanted) and scheme.lower() == "bearer" and hmac.compare_digest(presented.strip().encode(),
                                                                                  wanted.encode())

    @app.get("/api/health")
    async def health():
        """Asked every 30 seconds by Docker. Async, so it needs none of the threads the pages are built on: a site
        that is only busy still answers, and one that is stuck says so (docs/DECISIONS.md, 59)."""
        if crowd.stuck():
            return JSONResponse({"ok": False}, status_code=503)
        return {"ok": True}

    def home_coverage() -> dict[str, Any]:
        """What the record covers, for the home page: nothing, so the page keeps its own words, if the record can't
        be read."""
        try:
            return dict(remembered("coverage", lambda: coverage(settings)))
        except Exception:  # noqa: BLE001 - the page is served whatever the record's state
            log.warning("home page: the record's coverage could not be read", exc_info=True)
            return {}

    def home_topics() -> str:
        """The home page's list of topic briefings (decision 27), written by the server; nothing if it can't be."""
        try:
            return str(remembered("home-topics", topics.home_section, ttl=60))
        except Exception:  # noqa: BLE001 - the page is served whatever the state database's state
            log.warning("home page: the topic briefings could not be listed", exc_info=True)
            return ""

    def home_latest_vote() -> str:
        """The home page's latest vote (``latest_vote``): nothing if it can't be read."""
        try:
            return str(remembered("home-latest-vote", lambda: latest_vote(votes, council, hidden_vote()), ttl=60))
        except Exception:  # noqa: BLE001 - the page is served whatever the state database's state
            log.warning("home page: the latest vote could not be shown", exc_info=True)
            return ""

    @app.get("/api/meta")
    def meta():
        return {"briefings": get_pipeline().has_model(), "coverage": remembered("coverage", lambda: coverage(settings)),
                "start_year": settings.start_date.year, "default_years": int(settings.archive.get("default_years", 10))}

    @app.get("/api/briefings/{bid}")
    def briefing(bid: str):
        b = parts.archive.get(bid)
        if b is None:
            raise HTTPException(404, "There is no briefing at this address.")
        if b.withdrawn_at:
            raise HTTPException(410, WITHDRAWN.format(reason=b.withdrawn_reason))
        # hidden while a concern is decided, or written from a record that is: the note is shown in its place
        note = note_in_place(b.id, b.events, replies.all_hidden())
        if note is not None:
            raise HTTPException(423, note)
        # a topic briefing (decision 27) is labelled with its topic, whose page it links to, never as a reader's
        t = topics.topic(str((b.options or {}).get("topic") or ""))

        def profile_of(code: str) -> dict[str, dict[str, str]]:
            x = country_pages.entity(code.lower()) if code else None
            return {} if x is None else {"profile": {"name": x.name, "path": x.path}}

        return {"id": b.id, "at": b.created_at, "question": b.question, "options": b.options,
                "topic": None if t is None else {"title": t.title, "path": t.path},
                # a country's summary (decision 64): the site's question, the same for every country
                **profile_of(str((b.options or {}).get("profile") or "")),
                "events": [without_counts(e) for e in shown(rechecked(b.events))]}

    left_off = left_off_log(settings)

    @app.get("/api/corrections")
    def corrections():
        """The public log of what has been put right, newest first: briefings withdrawn, with the reason (the
        question, not the briefing), and what the owner chose to say publicly when closing a report. A question
        that holds someone's personal details (`wcs withdraw --hide-question`) is not given: ``question`` is null.
        A withdrawn briefing listed in config/corrections.toml (``left_off_log``) is not in the log at all."""
        def build() -> list[dict[str, Any]]:
            hidden = hidden_questions(db)
            # the owner's notes are shown with the curly apostrophes and quotation marks of the site's own text, as
            # Where Councils Stand shows them (the UX audit of December 2026); they are stored as they were typed. A
            # reader's question is theirs, and is shown as they typed it.
            withdrawn = [{"date": w.withdrawn_at, "briefing_id": w.id,
                          "question": None if w.id in hidden else w.question,
                          "note": shown_note(w.withdrawn_reason),
                          # under the names the corrections page has always read
                          "id": w.id, "at": w.created_at, "withdrawn_at": w.withdrawn_at,
                          "reason": shown_note(w.withdrawn_reason)}
                         for w in parts.archive.withdrawn() if w.id not in left_off]
            # A report's entry is its date, its kind and the owner's public note, and nothing else: nothing the
            # reporter typed and not the briefing it was about. With no limit given, the package returns the whole log.
            return [{**c, "note": shown_note(c.get("note"))} if c.get("kind") != "withdrawn" else c
                    for c in replies.corrections(withdrawn=withdrawn)]
        return remembered("corrections", build, ttl=60)

    @app.post("/api/report")
    def report(body: ReportBody, request: Request):
        visitor(request)  # the rate limit
        about = briefing_id(body.page)
        try:
            rid = replies.report(kind=body.kind, page=body.page, message=body.message, contact=body.contact,
                                 briefing_id=about)
        except Refused as exc:
            raise HTTPException(422, str(exc)) from None
        if about and rid is not None:
            record.mark(about, reported=True)  # what happened next, on that briefing's record
        return {"ok": True, "id": rid}

    # Statements under the right of reply (decision 16)

    def site_hosts(request: Request) -> tuple[str, ...]:
        own = (urlsplit(site_url(settings, request)).hostname or "").lower()
        return (*SITE.hosts, *([own] if own else []), (request.url.hostname or "").lower())

    @app.post("/api/statements")
    def add_statement(body: StatementBody, request: Request):
        """A statement as sent: held until the owner has confirmed who sent it, then published or declined."""
        visitor(request)  # the rate limit
        try:
            beside = Item(address=SiteItems.address(body.page, site_hosts(request)))
            sid = replies.submit(item=beside, name=body.name, role=body.role, text=body.text, link=body.link,
                                 email=body.email)
        except Refused as exc:
            raise HTTPException(422, str(exc)) from None
        return {"ok": True, "id": sid}

    @app.get("/api/statements")
    def published_statements(page: str = "", country: str = ""):
        """The published statements beside one briefing (``page``, its address) or of one country (``country``)."""
        try:
            item = SiteItems.address(page) if page else None
            code = check_country(country)
        except ValueError as exc:  # Refused is one
            raise HTTPException(422, str(exc)) from exc
        if not item and not code:
            raise HTTPException(422, "Give the address of a briefing (page) or a country's code (country).")
        found = replies.published(items=[Item(address=item)] if item else [], about=code)
        # (a statement beside a briefing that is hidden, by its own address or with a record among its sources,
        # is hidden with it: ``published`` leaves it out, asking the site's ``hidden_with`` of the second kind)
        if item and code:  # both asked for: the statements beside that briefing that speak for that country
            found = [s for s in found if s["item"] == item and s["about"] == code]
        return {"statements": [as_shown(s) for s in found], "note": NOT_ENDORSED}

    def model_available() -> bool:
        """Whether briefings can be written at all (an API key is set), without loading the search engine."""
        if holder["pipeline"] is not None:
            return holder["pipeline"].has_model()
        return adapters.has_model(settings)

    @app.get("/api/status")
    def status():
        """For the status page, and to check the site from outside the server: the last data update (when, whether
        it went well, and its warnings, which are about the UN's sources and spending), the latest record from each
        source, and whether new briefings are being written, or paused because a spending cap is reached."""
        def build() -> dict[str, Any]:
            on = model_available()
            paused = parts.caps.site_paused() if on else None
            return {**update_status(settings), "checked_at": clock.now().isoformat(timespec="seconds"),
                    "briefings": "unavailable" if not on else "paused" if paused else "available",
                    "briefings_note": paused.message if paused else None,
                    "coverage": remembered("coverage", lambda: coverage(settings))}
        return remembered("status", build, ttl=60)

    # Counts and ages for whoever holds the family's check token, and for no one else: 404 with no token set on
    # this site (as any address of the API that isn't there), 401 for a wrong one. Never a question, a name or a
    # word of a report. ``weekly`` is the newest weekly report's totals, numbers only, from which the charity's
    # check writes the family's weekly summary without reaching the server (wts-core 0.3.0, its docs/adr/0010).
    check = check_route(SITE, token=check_token, replies=replies,
                        backups=lambda: backup_ages(Path(os.environ.get("WCS_BACKUP_DIR") or "/backups"), BACKUPS,
                                                    clock=clock),
                        figures=lambda: last_day_figures(record, clock=clock),
                        weekly=lambda: latest_week_figures(db), clock=clock)

    @app.get("/api/check")
    def api_check(authorization: str | None = Header(None)):
        status_code, answer = check(authorization)
        if status_code == 200 and isinstance(answer.get("waiting"), dict):
            # how many of the open reports are complaints about how information is handled, which the law says
            # are acknowledged within 30 days: a count, as the rest are (decision 51; the owner's alert reads it)
            answer["waiting"]["complaints"] = open_complaints(replies)
        return JSONResponse(answer, status_code=status_code)

    @app.get("/api/countries")
    def countries_list():
        def build():
            c = get_pipeline().engine.countries
            states = ("member_state", "observer_state", "former_member_state")
            # "lives": whether Where Lives Stand has a page for it, so the page's script links only to those
            # (decision 55)
            return sorted(({"code": x.code, "name": x.name, "kind": x.kind, "lives": on_lives(x.code, x.kind)}
                           for x in c.by_code.values() if x.kind in states), key=lambda x: x["name"])
        return remembered("countries", build, ttl=86400)

    @app.get("/api/groups")
    def groups_list():
        c = get_pipeline().engine.countries
        return [{"key": k, "label": v} for k, v in c.group_labels.items()]

    def sources_only(body: AskBody, note: str) -> Iterator[dict[str, Any]]:
        """The plan and the sources, and no briefing, ending with ``note`` for the reader. The question is always
        read by the built-in rules here, whoever asks and whatever stopped the briefing: it costs nothing."""
        from datetime import date

        from wcs.rag.query_parse import parse_offline

        p = get_pipeline()
        req = request_for(body)
        plan = parse_offline(body.question, p.engine.countries, p.today or date.today(),
                             int(settings.archive.get("default_years", 10)), settings.start_date)
        result, votes, sources = p.find(plan, req)
        yield {"type": "plan", "plan": plan.to_dict(), "usage": None}
        yield {"type": "sources", "sources": [s.card() for s in sources], "candidates": result.candidates,
               "semantic": result.semantic_available, "evidence": {**result.evidence, "votes": len(votes)}}
        yield {"type": "final", "answer": None, "usage": None, "note": note}

    @app.post("/api/search")
    def search(body: AskBody, request: Request):
        """The plan and ranked sources, read by the built-in rules (no model call)."""
        visitor(request)
        out: dict[str, Any] = {}
        for ev in sources_only(body, ""):
            out[ev["type"]] = ev
        # sources carry dates (a General Assembly vote's, for one), which plain JSON cannot write
        return JSONResponse(jsonable_encoder({"plan": out["plan"]["plan"],
                                              **{k: v for k, v in out["sources"].items() if k != "type"}}))

    @app.post("/api/ask")
    def ask(body: AskBody, request: Request):
        who = visitor(request)
        p = get_pipeline()
        model_on = p.has_model()
        nightly = is_the_nightly_check(request)
        events = desk.handle(Ask(
            question=body.question,
            visitor=who,
            write=lambda: p.run(request_for(body)),
            sources_only=lambda note, free: sources_only(body, note),  # always the built-in rules, free or not
            # a follow-up has no key (answer_key), and neither has the nightly check's question
            cache_key=None if nightly else answer_key(settings, body, model=model_on, cache_hours=parts.cache_hours,
                                                      hidden=hidden_records(replies.all_hidden())),
            only_sources=body.sources_only,
            model_available=model_on,
            follow_up=bool(body.history),
            mode=body.mode,
            filters_set=filters_set(body),
            kind="check" if nightly else "reader",
            options=body.model_dump(exclude={"question", "history"}),  # saved with the briefing
        ))
        return StreamingResponse(sse(events), media_type="text/event-stream", headers=STREAM_HEADERS)

    # a page for each country in the record, written on the server from the site's data (decision 29)
    country_pages = CountryPages(
        votes, topics, settings.parquet_dir, today=lambda: clock.now().date(),
        hidden_records=lambda: hidden_records(replies.all_hidden()),
        statements=lambda code: [as_shown(s) for s in replies.published(items=[], about=code)],
        not_endorsed=NOT_ENDORSED, briefings=model_available, council=council,
        # each country's summary, once the owner has read some (decision 64)
        profile=(lambda code: profile_for_page(db, parts.archive, code, replies.all_hidden()))
        if settings.section("profiles").get("shown") is True else None)
    app.state.countries = country_pages

    site = Path(settings.section("site").get("dir") or SITE_DIR)
    partials = Path(settings.section("site").get("partials") or PARTIALS_DIR)
    # The measurement switch (docs/DECISIONS.md, 28): the Google tag's ID while it is on, else "". Off, the pages are
    # as they always were, and the kit's measure.js is not served.
    tag = measure_tag(settings) if (site / SCRIPT).is_file() else ""
    versions = asset_versions(site, measure=bool(tag)) if site.exists() else {}
    # Every page is put together once, as the site starts: a missing partial stops it starting, and so does an
    # unfinished privacy notice while measuring.
    files = {p.stem: p for p in sorted(site.glob("*.html")) if PAGE_NAME.fullmatch(p.stem)} if site.exists() else {}
    if tag and "privacy" in files:
        files["privacy"] = privacy_draft(partials, lambda page: expand_includes(page, site, partials))
    rendered = {name: render_page(p, site, partials, versions, tag, name) for name, p in files.items()}
    # the frame of the pages written from the record (the vote pages and their lists), with the same head, header
    # and footer as every other page
    frame = partials / "record-page.html"
    if site.exists() and frame.is_file():
        base = versioned(with_measurement(expand_includes(frame.read_text(encoding="utf-8"), site, partials), tag),
                         versions)
        # each under its own link in the menu, as the pages the menu links are: the Assembly's and the Council's
        # votes under "Votes" (the owner, 4 December 2026)
        votes.frame = mark_current(base, VOTES_INDEX)
        topics.frame = mark_current(base, TOPICS_INDEX)
        country_pages.frame = mark_current(base, COUNTRIES_INDEX)

    def html_page(text: str, status_code: int = 200) -> HTMLResponse:
        return HTMLResponse(text, status_code=status_code, headers={"Cache-Control": ALWAYS_CHECK})

    def pages() -> list[str]:
        return sorted(name for name in rendered if name != "404")

    dates = page_dates(os.environ.get("WCS_PAGE_DATES"))

    @app.api_route("/robots.txt", methods=["GET", "HEAD"], include_in_schema=False)
    def robots(request: Request):
        # /api/ is closed to crawlers, so that a crawler that runs the page's script never asks for a briefing; the
        # free, read-only answers the pages are drawn from are open (as Where MPs Stand's decision 40)
        return PlainTextResponse("User-agent: *\nAllow: /\nAllow: /api/meta\nAllow: /api/countries\n"
                                 "Allow: /api/groups\nAllow: /api/corrections\nAllow: /api/status\n"
                                 "Disallow: /api/\n\n"
                                 f"Sitemap: {site_url(settings, request)}/sitemap.xml\n")

    def xml(body: str) -> Response:
        return Response(f'<?xml version="1.0" encoding="UTF-8"?>\n{body}', media_type="application/xml")

    def urlset(rows: list[tuple[str, str]]) -> Response:
        urls = "".join(f"  <url><loc>{html.escape(loc)}</loc>{f'<lastmod>{when}</lastmod>' if when else ''}</url>\n"
                       for loc, when in rows)
        return xml(f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{urls}</urlset>\n')

    def page_rows(base: str) -> list[tuple[str, str]]:
        return [(f"{base}/{'' if name == 'index' else name}", dates.get(name, "")) for name in pages()]

    def hidden_vote() -> Callable[[str], bool]:
        """Whether a vote's page (by its address, ``/votes/<slug>``) is hidden: filed as ``vote_item`` gives it."""
        hidden = {h["item"] for h in replies.all_hidden()}
        return lambda path: vote_item(path.removeprefix("/votes/")) in hidden

    def vote_rows(base: str) -> list[tuple[str, str]]:
        return [(base + path, when) for path, when in votes.sitemap(hidden_vote())]

    def council_rows(base: str) -> list[tuple[str, str]]:
        return [(base + path, when) for path, when in council.sitemap(hidden_vote())]

    def topic_rows(base: str) -> list[tuple[str, str]]:
        return [(base + path, when) for path, when in topics.sitemap()]

    def country_rows(base: str) -> list[tuple[str, str]]:
        return [(base + path, when) for path, when in country_pages.sitemap()]

    @app.api_route("/sitemap.xml", methods=["GET", "HEAD"], include_in_schema=False)
    def sitemap(request: Request):
        """The sitemap index (robots.txt names it): the site's pages, the pages written from the record's votes
        (decision 26), the topic briefings (decision 27) and the country pages (decision 29), each with the newest
        date it has for a page in it, and none if it has none."""
        base = site_url(settings, request)
        entries = []
        for name, rows in (("pages", page_rows(base)), ("votes", vote_rows(base)),
                           ("council-votes", council_rows(base)), ("topics", topic_rows(base)),
                           ("countries", country_rows(base))):
            newest = max((when for _, when in rows if when), default="")
            entries.append(f"  <sitemap><loc>{base}/sitemap-{name}.xml</loc>"
                           f"{f'<lastmod>{newest}</lastmod>' if newest else ''}</sitemap>\n")
        return xml(f'<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{"".join(entries)}'
                   "</sitemapindex>\n")

    @app.api_route("/sitemap-pages.xml", methods=["GET", "HEAD"], include_in_schema=False)
    def sitemap_pages(request: Request):
        """The site's own pages, with the day each last changed (``page_dates``), and no day for one it has none
        for."""
        return urlset(page_rows(site_url(settings, request)))

    @app.api_route("/sitemap-votes.xml", methods=["GET", "HEAD"], include_in_schema=False)
    def sitemap_votes(request: Request):
        """The votes' index, each session's list and each vote's page that is not hidden, dated by the newest vote
        on it: a date from the record, never one made up (5,730 votes in the record of 15 October 2026, well
        within a sitemap's 50,000)."""
        return urlset(vote_rows(site_url(settings, request)))

    @app.api_route("/sitemap-council-votes.xml", methods=["GET", "HEAD"], include_in_schema=False)
    def sitemap_council_votes(request: Request):
        """The Security Council votes' index, each year's list and each vote's page that is not hidden, dated by the
        newest vote on it (decision 30)."""
        return urlset(council_rows(site_url(settings, request)))

    @app.api_route("/sitemap-topics.xml", methods=["GET", "HEAD"], include_in_schema=False)
    def sitemap_topics(request: Request):
        """The topics' index and each topic with a briefing, dated by when its briefing was prepared."""
        return urlset(topic_rows(site_url(settings, request)))

    @app.api_route("/sitemap-countries.xml", methods=["GET", "HEAD"], include_in_schema=False)
    def sitemap_countries(request: Request):
        """The countries' index, each country's page and each country's list of votes, dated by the newest
        statement or vote in it: a date from the record, never one made up."""
        return urlset(country_rows(site_url(settings, request)))

    def page(request: Request, name: str) -> HTMLResponse:
        if name not in rendered or name == "404":
            raise HTTPException(404, "Not found")
        text, base = rendered[name], site_url(settings, request)
        q = request.query_params.get("q", "") if name == "index" else ""
        if name == "index":
            text = (coverage_list(text, home_coverage()).replace(TOPICS_HERE, home_topics(), 1)
                    .replace(LATEST_VOTE_HERE, home_latest_vote(), 1))
        elif name == "use-it":  # the site in brief: the same list as the home page's
            text = coverage_list(text, home_coverage())
        if len(q.strip()) >= 3:
            return html_page(question_page(text, base, request.url.query))
        return html_page(text.replace(SITE_MARK, base))

    # GET and HEAD: with GET alone, a HEAD for the home page fell through to the files and was answered 404
    @app.api_route("/", methods=["GET", "HEAD"], include_in_schema=False)
    def home(request: Request):
        # a question from a country's page, sent to the home page's own address for it (asked_address); 303, as the
        # form's address is a step on the way, not an address of the site's
        to = asked_address(request.url.query)
        if to is not None:
            return RedirectResponse(to, status_code=303)
        return page(request, "index")

    def page_moved(request: Request) -> RedirectResponse:
        """A page asked for at another form of its address (``/about.html``, ``/about/``, ``/about.html/``): sent,
        for good and in one step, to the one its canonical link gives (``/about``; decision 46), with the query
        kept. The address sent is a path, so the browser keeps the scheme and host it asked with, and the part after
        "#", which the browser never sends, is kept by the browser."""
        name = request.url.path.strip("/").removesuffix(".html")
        query = f"?{request.url.query}" if request.url.query else ""
        return RedirectResponse(("/" if name == "index" else f"/{name}") + query, status_code=301)

    def named_page(request: Request) -> HTMLResponse:
        return page(request, request.url.path.strip("/"))

    for name in pages():
        if name != "index":
            app.add_api_route(f"/{name}", named_page, methods=["GET", "HEAD"], include_in_schema=False)
        for other in (f"/{name}.html", f"/{name}/", f"/{name}.html/", *(("/index",) if name == "index" else ())):
            app.add_api_route(other, page_moved, methods=["GET", "HEAD"], include_in_schema=False)

    def moved_away(request: Request) -> RedirectResponse:
        """A page that moved (``MOVED_PAGES``): ``/press``, ``/press.html``, ``/press/`` or ``/press.html/`` is sent,
        for good and in one step, to ``/use-it``, and ``/terms`` (in any form) to ``/small-print``, whose first section is the terms, with the
        query kept, before the section. A link with a section of its own (``/terms#reuse``) keeps it only where the
        new address names none, as browsers do: so the old sections' names are kept on the new pages too."""
        name = request.url.path.strip("/").removesuffix(".html")
        to, _, section = MOVED_PAGES[name].partition("#")
        query = f"?{request.url.query}" if request.url.query else ""
        return RedirectResponse(to + query + (f"#{section}" if section else ""), status_code=301)

    for old in MOVED_PAGES:
        for other in (f"/{old}", f"/{old}.html", f"/{old}/", f"/{old}.html/"):
            app.add_api_route(other, moved_away, methods=["GET", "HEAD"], include_in_schema=False)

    # The pages written from the record's votes (decision 26). Each is at one address, as its canonical link says;
    # the other forms a reader or a crawler might try are sent there for good, as for the other pages.

    def votes_moved(request: Request, to: str) -> RedirectResponse:
        query = f"?{request.url.query}" if request.url.query else ""
        return RedirectResponse(to + query, status_code=301)

    @app.api_route(VOTES_INDEX, methods=["GET", "HEAD"], include_in_schema=False)
    def votes_index(request: Request):
        # a search of every vote's title (``q``, from the plain form at the top of the index; the plan of
        # 8 December 2026, N2)
        return html_page(votes.index(request.query_params.get("q", "")).replace(SITE_MARK, site_url(settings, request)))

    def votes_index_moved(request: Request) -> RedirectResponse:
        return votes_moved(request, VOTES_INDEX)

    for other in ("/votes.html", "/votes/", "/votes.html/"):
        app.add_api_route(other, votes_index_moved, methods=["GET", "HEAD"], include_in_schema=False)

    @app.api_route("/votes/{rest:path}", methods=["GET", "HEAD"], include_in_schema=False)
    def vote_pages(request: Request, rest: str):
        base = site_url(settings, request)
        name = rest if SLUG.fullmatch(rest) else None  # a page's own address, without ".html" (decision 46)
        if name and name.startswith("session-") and SESSION_KEY.fullmatch(name.removeprefix("session-")):
            text = votes.session_page(name.removeprefix("session-"))
            if text is not None:
                return html_page(text.replace(SITE_MARK, base))
        elif name and votes.exists(name):
            item = vote_item(name)  # the name its statements and its hiding are filed under (wcs.replies)
            hidden = replies.hidden(item)
            if hidden is not None:  # while a concern about it is decided (the impartiality policy, 7.3)
                return html_page((votes.hidden_page(name, str(hidden["note"])) or "").replace(SITE_MARK, base))
            text = votes.vote_page(name) or ""
            found = [as_shown(s) for s in replies.published(items=[Item(address=item)])]
            return html_page(text.replace(STATEMENTS_HERE, statements_html(found, NOT_ENDORSED), 1)
                             .replace(SITE_MARK, base))
        elif name and council.exists(name):  # a Security Council vote (decision 30)
            item = vote_item(name)
            hidden = replies.hidden(item)
            if hidden is not None:
                return html_page((council.hidden_page(name, str(hidden["note"])) or "").replace(SITE_MARK, base))
            text = council.vote_page(name) or ""
            found = [as_shown(s) for s in replies.published(items=[Item(address=item)])]
            return html_page(text.replace(STATEMENTS_HERE, statements_html(found, NOT_ENDORSED), 1)
                             .replace(SITE_MARK, base))
        to = votes.moved(rest) or council.moved(rest)
        if to is not None and to != request.url.path:
            return votes_moved(request, to)
        raise HTTPException(404, "Not found")

    # The Security Council's votes (decision 30): the index and each year's list; each vote is under /votes/ above.

    @app.api_route(COUNCIL_INDEX, methods=["GET", "HEAD"], include_in_schema=False)
    def council_index(request: Request):
        return html_page(council.index().replace(SITE_MARK, site_url(settings, request)))

    def council_index_moved(request: Request) -> RedirectResponse:
        return votes_moved(request, COUNCIL_INDEX)

    for other in ("/security-council-votes.html", "/security-council-votes/", "/security-council-votes.html/"):
        app.add_api_route(other, council_index_moved, methods=["GET", "HEAD"], include_in_schema=False)

    @app.api_route("/security-council-votes/{rest:path}", methods=["GET", "HEAD"], include_in_schema=False)
    def council_years(request: Request, rest: str):
        m = re.fullmatch(r"(\d{4})", rest)
        if m:
            text = council.year_page(int(m[1]))
            if text is not None:
                return html_page(text.replace(SITE_MARK, site_url(settings, request)))
        to = council.year_moved(rest)
        if to is not None and to != request.url.path:
            return votes_moved(request, to)
        raise HTTPException(404, "Not found")

    # The topic briefings' pages (decision 27): at one address each, the other forms sent there for good.

    @app.api_route(TOPICS_INDEX, methods=["GET", "HEAD"], include_in_schema=False)
    def topics_index(request: Request):
        return html_page(topics.index().replace(SITE_MARK, site_url(settings, request)))

    def topics_index_moved(request: Request) -> RedirectResponse:
        return votes_moved(request, TOPICS_INDEX)

    for other in ("/topics.html", "/topics/", "/topics.html/"):
        app.add_api_route(other, topics_index_moved, methods=["GET", "HEAD"], include_in_schema=False)

    def topic_counts(slug: str) -> Any:
        cur = topics.current(slug)
        return (cur, None) if cur is None else (cur, shown_counts(cur.briefing.events))

    @app.api_route("/topics/{rest:path}", methods=["GET", "HEAD"], include_in_schema=False)
    def topic_pages(request: Request, rest: str):
        base = site_url(settings, request)
        name = rest if re.fullmatch(r"[a-z0-9-]+", rest) else None  # its own address, without ".html"
        if name and topics.topic(name) is not None:
            cur, counts = topic_counts(name)
            found = [as_shown(s) for s in replies.published(items=[Item(address=f"/b/{cur.briefing.id}")])] \
                if cur is not None else []
            text = topics.topic_page(name, counts_words=None if counts is None else counts_in_words(counts),
                                     statements=statements_html(found, NOT_ENDORSED)) or ""
            # the briefing's stylesheet and scripts, added to the frame here, carry their hash as every page's do
            return html_page(versioned(text, versions).replace(SITE_MARK, base))
        card = re.fullmatch(r"([a-z0-9-]+)/card\.png", rest)
        if card and topics.topic(card[1]) is not None:
            cur, counts = topic_counts(card[1])
            if cur is None or counts is None:
                raise HTTPException(404, "Not found")
            t = topics.topic(card[1])
            path = card_png(settings.data_dir / "cards", cur.briefing.id, t.question, counts, cur.prepared_at,
                            topic=t.slug)
            return FileResponse(path, media_type="image/png", headers={"Cache-Control": A_DAY})
        to = topics.moved(rest)
        if to is not None and to != request.url.path:
            return votes_moved(request, to)
        raise HTTPException(404, "Not found")

    # The country pages (decision 29): at one address each, the other forms sent there for good.

    @app.api_route(COUNTRIES_INDEX, methods=["GET", "HEAD"], include_in_schema=False)
    def countries_index(request: Request):
        # its filter box's script, added here, carries its hash as every page's scripts do
        return html_page(versioned(country_pages.index(), versions).replace(SITE_MARK, site_url(settings, request)))

    def countries_index_moved(request: Request) -> RedirectResponse:
        return votes_moved(request, COUNTRIES_INDEX)

    for other in ("/countries.html", "/countries/", "/countries.html/"):
        app.add_api_route(other, countries_index_moved, methods=["GET", "HEAD"], include_in_schema=False)

    @app.api_route("/countries/{rest:path}", methods=["GET", "HEAD"], include_in_schema=False)
    def country_page(request: Request, rest: str):
        base = site_url(settings, request)
        m = re.fullmatch(r"([a-z]{3})(/votes|/security-council-votes)?", rest)  # without ".html" (decision 46)
        if m:
            text = country_pages.votes_page(m[1]) if m[2] == "/votes" else \
                country_pages.council_page(m[1]) if m[2] else country_pages.country_page(m[1])
            if text is not None:
                return html_page(text.replace(SITE_MARK, base))
        to = country_pages.moved(rest)
        if to is not None and to != request.url.path:
            return votes_moved(request, to)
        raise HTTPException(404, "Not found")

    @app.api_route("/{name}.html", methods=["GET", "HEAD"], include_in_schema=False)
    def no_page(name: str):
        """An address with ".html" that is not one of the pages' old addresses (each of which is sent on above):
        nothing there. Never the site's folder, which would serve a page's file as it is, with nothing included."""
        raise HTTPException(404, "Not found")

    @app.get("/b/{bid}", include_in_schema=False)
    def shared_briefing(request: Request, bid: str):
        """A saved briefing: the home page, which loads it, with the site's title for it (``briefing_title``)."""
        b = parts.archive.get(bid) if re.fullmatch(r"[A-Za-z0-9_-]{6,20}", bid) else None
        text, base = rendered["index"], site_url(settings, request)
        if b is None:
            return html_page(text.replace(SITE_MARK, base), status_code=404)
        if note_in_place(b.id, b.events, replies.all_hidden()) is not None:
            # hidden for now, itself or with a record among its sources: the page says so (its script asks), and
            # names nothing
            return html_page(text.replace(SITE_MARK, base).replace(
                "</head>", '  <meta name="robots" content="noindex">\n</head>', 1))
        counts = shown_counts(b.events)
        alt = None if counts is None else (f"{briefing_title(b.created_at)}: a briefing written by AI, checked "
                                           f"against the UN record. {counts_in_words(counts)}. Where Countries Stand.")
        return html_page(question_page(text, base, "", f"/b/{bid}", when=b.created_at, card_alt=alt))

    @app.get("/b/{bid}/card.png", include_in_schema=False)
    def briefing_card(bid: str):
        """A saved briefing's share card (``wcs.cards``): drawn once and kept. Nothing for a briefing that is not
        there, has been withdrawn or is hidden for now."""
        b = parts.archive.get(bid) if re.fullmatch(r"[A-Za-z0-9_-]{6,20}", bid) else None
        if b is None or b.withdrawn_at or note_in_place(b.id, b.events, replies.all_hidden()) is not None:
            raise HTTPException(404, "Not found")
        counts = shown_counts(b.events)
        if counts is None:
            raise HTTPException(404, "Not found")
        path = card_png(settings.data_dir / "cards", b.id, briefing_title(b.created_at), counts, b.created_at)
        return FileResponse(path, media_type="image/png", headers={"Cache-Control": A_DAY})

    @app.exception_handler(StarletteHTTPException)
    async def not_found(request: Request, exc: StarletteHTTPException):
        """A page of the site's own for an address with nothing there; the API keeps its JSON answers."""
        if exc.status_code == 404 and not request.url.path.startswith("/api/") and "404" in rendered:
            return html_page(rendered["404"].replace(SITE_MARK, site_url(settings, request)), status_code=404)
        return await http_exception_handler(request, exc)

    @app.api_route("/favicon.ico", methods=["GET", "HEAD"], include_in_schema=False)
    def favicon():
        """Browsers ask for /favicon.ico whatever the page says: the family kit's, the site's spine in its cloth."""
        icon = site / "family" / "favicon.ico"
        if not icon.is_file():
            raise HTTPException(404, "Not found")
        return FileResponse(icon, media_type="image/x-icon", headers={"Cache-Control": A_DAY})

    if site.exists():
        app.mount("/", SiteFiles(directory=site, html=True, versions=versions,
                                 hidden={*NEVER_SERVED, *(() if tag else (SCRIPT,))}), name="site")
    return app
