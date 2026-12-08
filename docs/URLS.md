# Addresses

Every page of Where Countries Stand has one address, which its canonical link, its link preview (`og:url`), its
breadcrumbs and the sitemap all give. Since 5 December 2026 no address ends in `.html`
([decision 46](DECISIONS.md#46-addresses-without-html-the-owner-5-december-2026)): `/about`, not `/about.html`. The
app serves every page and makes every redirect itself (`src/wcs/api/app.py`, and the `moved` method of each kind of
record page in `src/wcs/api/`), so the front door (Caddy) and Cloudflare need no rule for them.
`tests/test_addresses.py` checks the rules below over a site with every kind of page; change the code, this file and
the tests together.

## Pages

| Address | Shows |
|---|---|
| `/` | The home page: the question box, what the record covers and the topic briefings |
| `/?q=<question>` | A question's briefing, written or opened from the cache by the page's script. `&mode=comprehensive` for the detailed briefing, `&sources=1` for sources only (no AI) |
| `/b/<id>` | A saved briefing, at its permanent address (the address the Use it page tells people to cite) |
| `/b/<id>/card.png` | A saved briefing's share card |
| `/about`, `/methodology`, `/glossary`, `/corrections`, `/named`, `/privacy`, `/small-print`, `/use-it`, `/status`, `/data` | The site's own pages (`web/site/<name>.html`). The small print holds the terms (`#terms`, with `#reuse`) and the accessibility statement (`#accessibility`); `/data`, Data and API, describes the read-only API |
| `/corrections?kind=error&page=<address>#report` | The report form, filled in. `kind` is `error`, `unfair`, `takedown`, `statement` or `other` |
| `/votes` | The General Assembly's recorded votes: the latest, then every session |
| `/votes?q=<words>` | The recorded votes whose title or symbol has every word, newest first (the form at the top of `/votes`). Its canonical address is `/votes`, and it is kept out of search engines (`noindex`) |
| `/votes/session-<n>` | A session's votes (`session-79`, `session-es-11`, `session-s-8`, `session-other`) |
| `/votes/<symbol>` | One vote, by its symbol in lower case with every run of other characters made one hyphen: `/votes/a-res-79-123`, `/votes/a-res-es-11-1`; a Security Council resolution or draft the same way: `/votes/s-res-2728-2024`, `/votes/s-2024-239` |
| `/security-council-votes` | The Security Council's votes: the latest, the drafts not adopted, and every year |
| `/security-council-votes/<year>` | A year's Council votes |
| `/topics` | The topic briefings, by area |
| `/topics/<slug>` | A topic's briefing: `/topics/war-in-ukraine` |
| `/topics/<slug>/card.png` | A topic's share card |
| `/countries` | Every place with a page, A to Z, then by region |
| `/countries/<code>` | A country's page, by its ISO 3166 alpha-3 code in lower case: `/countries/chn`, a former Member State `/countries/sun` |
| `/countries/<code>/votes` | A country's recorded votes in the General Assembly |
| `/countries/<code>/security-council-votes` | A country's votes in the Security Council |
| anything else | "Page not found", status 404 |

Index pages have no trailing slash: `/votes`, `/topics`, `/countries` and `/security-council-votes` are the
canonical forms, and `/topics/` and the others are sent to them, as every page's address with a trailing slash is.

## Other forms of an address

Each of these is sent to the page's address with one permanent redirect (301), never two, keeping the query. The
redirect gives a path, so the browser keeps the `https` it asked with; the part after `#` never reaches the server,
and the browser keeps it, so `/about.html#ai-briefings` lands on `/about#ai-briefings`.

| Asked for | Sent to |
|---|---|
| `/about.html`, `/about/`, `/about.html/` | `/about` |
| `/index`, `/index.html`, `/index/`, `/index.html/` | `/` |
| `/corrections.html?kind=error#report` | `/corrections?kind=error#report` |
| `/votes.html`, `/votes/` | `/votes` |
| `/votes/a-res-79-123.html`, `/votes/A/RES/79/123`, `/votes/A-RES-79-123/`, the UN Digital Library number `/votes/4126622` | `/votes/a-res-79-123` |
| `/votes/session-80.html` | `/votes/session-80` |
| `/security-council-votes.html`, `/security-council-votes/2024.html` | `/security-council-votes`, `/security-council-votes/2024` |
| `/topics.html`, `/topics/war-in-ukraine.html`, `/topics/War-in-Ukraine` | `/topics`, `/topics/war-in-ukraine` |
| `/countries.html`, `/countries/afg.html`, `/countries/AFG`, `/countries/afg/` | `/countries`, `/countries/afg` |
| `/countries/chn/votes.html`, `/countries/CHN/votes/` | `/countries/chn/votes` |

### Pages that moved

On 5 December 2026 the Press page became Use it, and Terms and Accessibility became sections of The small print
([decision 48](DECISIONS.md#48-kit-280-and-the-owners-new-direction-the-owner-5-december-2026)). Each old address,
in each of its forms, is sent to the new one in one permanent redirect (301), keeping the query; the new address
names the section, so a browser opens it there. A link that named a section of its own (`/terms#reuse`) keeps it only
where the redirect names none, as browsers do: `/terms#reuse` lands on `/small-print#terms`, a few lines above the
section, which is still `#reuse` there. (`MOVED_PAGES` in `src/wcs/api/app.py`.)

| Asked for | Sent to |
|---|---|
| `/press`, `/press.html`, `/press/`, `/press.html/` | `/use-it` |
| `/terms`, `/terms.html`, `/terms/`, `/terms.html/` | `/small-print#terms` |
| `/accessibility`, `/accessibility.html`, `/accessibility/`, `/accessibility.html/` | `/small-print#accessibility` |
| `/press.html?from=x` | `/use-it?from=x` |
| `/developers`, `/developers.html`, `/developers/`, `/developers.html/` | `/data` (6 December 2026, decision 54: Where MPs Stand's address for its API page) |

An address with `.html` that was never a page's (`/nope.html`, `/countries/zzz.html`) is not found (404). The
pages' files in `web/site/` are never served as they are.

## Files and the API

| Address | What |
|---|---|
| `/humans.txt` | Who makes the site, and where its code is |
| `/robots.txt` | Lets crawlers read every page and the free, read-only API answers the pages are drawn from; keeps them out of the rest of `/api/` |
| `/sitemap.xml` | An index of `/sitemap-pages.xml`, `/sitemap-votes.xml`, `/sitemap-council-votes.xml`, `/sitemap-topics.xml` and `/sitemap-countries.xml` |
| `/styles.css?v=<hash>`, `/app.js?v=<hash>` and the other scripts | The site's stylesheet and scripts, each address carrying a hash of its content |
| `/family/…` | The family kit's files (`web/site/family/`, synced from the kit; never edited here) |
| `/favicon.ico` | The kit's icon |
| `/api/…` | The API (`src/wcs/api/app.py` lists it, and `/data` describes the read-only part for readers). `/api/briefings/<id>` gives a topic briefing's page as `topic.path` (`/topics/<slug>`), and `/api/statements` each statement's page as `page` (`/b/<id>` or `/votes/<symbol>`) |

## Inside the state database

A statement beside a vote's page, and a vote's page hidden while a concern about it is decided, are filed in the
state database under the page's address before 5 December 2026, `/votes/<symbol>.html` (`vote_item` in
`src/wcs/replies.py`), so that nothing filed before then is lost. It is a name there, never a link: what the site
shows and the API gives is the page's address, `/votes/<symbol>`. `wcs hide`, the report form and
`/api/statements` take a vote page's address with `.html` or without.
