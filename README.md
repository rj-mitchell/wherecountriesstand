# Where Countries Stand

[![CI](https://github.com/rj-mitchell/wherecountriesstand/actions/workflows/ci.yml/badge.svg)](https://github.com/rj-mitchell/wherecountriesstand/actions/workflows/ci.yml)

Where Countries Stand lets you find out what countries have said at the United Nations, and how they've voted, and
check every word against the UN's own record. Ask a question in plain words ("What have the permanent members said
about the use of the veto?") and you get a short briefing, written by AI from the UN's records only, that groups the
positions countries took and quotes them, with every point linked to the verbatim record it came from. Every country
and every recorded vote also has a page of its own, written straight from the record with no AI. It's free, needs no
account and doesn't track you. It's live at [wherecountriesstand.com](https://wherecountriesstand.com), in beta, and
is a [Where They Stand](https://wheretheystand.uk) project; Where They Stand is applying to register as a charity in
England and Wales.

> Where Countries Stand is independent. It is not affiliated with or endorsed by the United Nations, and it does not
> use the UN's name or emblem.

## What's in it

- Security Council debates from 1992, the General Assembly's General Debate from 1946 (with rights of reply from
  1993), its other plenary meetings from 1994 (with explanations of vote linked to the votes they explain), General
  Assembly recorded votes from 1946, and the Security Council's votes from 1946, with the drafts it did not adopt.
- A page for each country in the UN's record: its groups, its latest statements, its recorded votes and its votes in
  the Security Council; a page for each vote; and topic briefings, prepared every week.
- The UN's own records are read in twice a day, so the newest meetings are there within hours of the UN publishing
  them. Speeches given in another language are marked as the UN's translations, older records as text recognised
  from scans, and recent General Debate statements as not yet in the official record.
- Countries' delegations and people named in the record can report an error or add a statement in their own words,
  under the charity's right-of-reply policy.

## How it works

```
UN records ──► loaders and parsers ──► Parquet (DuckDB) ──► keyword index + meaning search (LanceDB)
                                                                      │
question ──► read into filters ──► retrieve, rank, balance across groups ──► Claude writes from those sources only
                                                                                      │
                                    checks: every citation, every quotation word for word ◄─┘ ──► the briefing
```

- **The record.** Loaders turn two academic corpora (CC0), the UN's own verbatim records (`S/PV`, `A/<session>/PV`)
  and the UN Digital Library's voting data into Parquet files, queried with DuckDB. Each passage is tagged with its
  speaker, the country or group they spoke for, and that country's memberships on the date (region, regional group,
  seat at the Security Council, blocs such as the African Union, the EU or the Group of 77). The site's own parser
  for the UN's records is checked against the corpora on the years both cover ([docs/VALIDATION.md](docs/VALIDATION.md)).
- **Finding the evidence.** A question is read into filters (body, dates, countries, groups), which the page shows,
  so you can see how it was understood. LanceDB holds a keyword index and vectors from a local embedding model;
  evidence is ranked by relevance, recency and the speaker's role, and balanced across groups of countries, so no
  one bloc does all the talking.
- **Writing.** Claude, from Anthropic, writes the briefing from those sources and nothing else. If the record holds
  nothing relevant, the site says "No records found".
- **The checking.** Before a briefing is shown, every citation is checked against the source text, every quotation
  is checked word for word, and sentences that no source supports are flagged, as are loaded words. The checks catch
  many errors but not all, which is why the record is always one click away.
  [docs/EVALUATION.md](docs/EVALUATION.md) has the test set's results.
- **Running it.** A FastAPI app serves the pages (plain HTML and a little JavaScript; the vote, country and topic
  pages are written on the server and work without it) and the API. A scheduled job, `wcs update`, reads in new
  records twice a day. Spending on the AI is capped per day and per month, and identical questions are answered from
  a cache.

What the Where They Stand sites share (settings, the state database, spending limits, the checks on briefings, the
model client, backups and the right of reply) comes from their common package,
[wts-core](https://github.com/rj-mitchell/wts-core), and their look from the family's design kit, copied into
`web/site/family/`. This repository holds what is particular to the UN's record: the loaders and parsers,
attribution, groups, retrieval and ranking, the instructions to the model, and the pages in `web/`.

## Running it locally

It needs Python 3.12 or later and [uv](https://docs.astral.sh/uv/).

```bash
uv sync --all-extras                                  # the embed extra adds meaning search
uv run wcs serve                                      # http://127.0.0.1:8000
```

The site starts with no data and shows its empty states. To load data and try it from the command line:

```bash
uv run wcs fetch-sc && uv run wcs ingest-sc           # Security Council debates to 2023 (about 510 MB)
uv run wcs fetch-votes && uv run wcs ingest-votes     # General Assembly votes (about 370 MB)
uv run wcs update --no-index                          # the UN's own records from 2024
uv run wcs index                                      # keyword index
uv run wcs embed --max-seconds 3600                   # meaning search, newest years first; resumable
uv run wcs search "use of the veto" --since 2015
uv run wcs ask "How have small island developing States spoken about climate and security since 2018?"
```

`wcs ask` shows the filters and sources without an API key, and writes the briefing when `WCS_ANTHROPIC_API_KEY`
(or `ANTHROPIC_API_KEY`) is set. The General Debate corpus needs a Harvard Dataverse guestbook entry: set
`WCS_GUESTBOOK_NAME` and `WCS_GUESTBOOK_EMAIL`, then run `uv run wcs fetch-gd` and `uv run wcs ingest-gd`.
`uv run wcs --help` lists every command.

To see the vote pages and a topic's page without downloading anything, start it with two made-up votes and a
made-up topic briefing, as CI's accessibility check does:

```bash
mkdir -p /tmp/wcs-data
uv run python scripts/sample_votes.py /tmp/wcs-data
uv run python scripts/sample_topic.py /tmp/wcs-data
WCS_DATA_DIR=/tmp/wcs-data uv run wcs serve
```

## Testing

```bash
uv run ruff check src tests scripts
uv run pytest                                         # offline: the model is faked
node --test "web/tests/*.test.js"                     # the briefing's script, with no browser
```

CI also checks that the family kit's copy is the version it names (the tests check the same of the kit's blocks
of the privacy notice, in `web/partials/privacy/`), builds the Docker image, and runs every page
through axe (WCAG 2.2 AA) in light and dark, at desktop and phone widths and at 320 pixels
(`scripts/a11y.mjs`, with Playwright; `node scripts/a11y.mjs http://127.0.0.1:8000` against a running site).

## Documentation

- [docs/README.md](docs/README.md): an index of the documents, with who each is for
- [CONTRIBUTING.md](CONTRIBUTING.md): setting up, checks and style for changes
- [SECURITY.md](SECURITY.md): how to report a security problem privately
- [docs/DATA.md](docs/DATA.md): data sources, coverage and licences
- [docs/DECISIONS.md](docs/DECISIONS.md): the product decisions and their reasons
- [docs/DESIGN.md](docs/DESIGN.md) and [docs/URLS.md](docs/URLS.md): how the pages look and behave, and every address
- [docs/DEPLOY.md](docs/DEPLOY.md) and [docs/OPERATIONS.md](docs/OPERATIONS.md): running the live site
- [docs/EVALUATION.md](docs/EVALUATION.md) and [docs/VALIDATION.md](docs/VALIDATION.md): how well it works, measured

## Data sources

| Source | Coverage | Licence |
|---|---|---|
| [UN Security Council Debates](https://doi.org/10.7910/DVN/KGVSYH) (Schoenfeld, Eckhard, Patz, van Meegdenburg and others) | 1992 to 2023 | CC0 |
| [UN General Debate Corpus](https://doi.org/10.7910/DVN/0TJX8Y) (Jankin, Baturo, Dasandi) | 1946 to 2023 as used here | CC0 |
| UN verbatim records (`S/PV`, `A/<session>/PV`) | From 2024, and rights of reply from 1993 | © United Nations, non-commercial use with attribution |
| [General Assembly voting data](https://digitallibrary.un.org/record/4060887) (UN Dag Hammarskjöld Library) | From 1946 | © United Nations, non-commercial use with attribution |
| [General Assembly resolutions](https://digitallibrary.un.org/record/4060945) (UN Dag Hammarskjöld Library), for those adopted without a vote | From 1946 | © United Nations, non-commercial use with attribution |
| [Security Council voting data](https://digitallibrary.un.org/record/4055387) (UN Dag Hammarskjöld Library) | From 1946 | © United Nations, non-commercial use with attribution |
| [UN General Debate website](https://gadebate.un.org) | Recent statements until the official record is published | © United Nations |
| [UN M49 standard](https://unstats.un.org/unsd/methodology/m49/overview/) | Country names, regions and UN country lists | United Nations |

Group memberships (EU, NATO, African Union, Group of 77, Non-Aligned Movement, OIC and others) are compiled in
`data_static/` with their sources. [docs/DATA.md](docs/DATA.md) has the details.

## Known limitations

- Statements on behalf of a group are found by their wording near the start of a speech. A statement that does not
  say whom it speaks for is treated as national.
- Speakers' roles are rarely given in the Security Council record, so weighting by role mostly applies to the
  General Debate.
- The languages of General Debate speeches before 1993 are not known, so those speeches are not marked as
  translations.
- The parser for the UN's own records matches the corpus closely ([docs/VALIDATION.md](docs/VALIDATION.md)), but a
  briefer is occasionally classed as an organisation rather than a UN official, or the reverse.
- The UN publishes no joining dates for the Group of 77 or the regional groups, so some membership dates are
  approximate.

## Contributing

Spotted something wrong on the site? The [corrections page](https://wherecountriesstand.com/corrections) is the
quickest way to tell us. For code, see [CONTRIBUTING.md](CONTRIBUTING.md).

## Licence

The code is licensed under the GNU Affero General Public License v3.0 ([LICENSE](LICENSE)). Briefing text written by
the site is licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) (every briefing, including
those written before 5 December 2026, when it was CC BY-NC 4.0). Words a briefing quotes from the UN's records are
not the site's to license: they stay © United Nations, under the UN's terms, and the other data sources keep their
own licences, listed above. The Where Countries Stand name and mark, and the Where They Stand name and spines, are not
covered by these licences.

---

Made by [Rob Mitchell](https://wheretheystand.uk/about#rob-mitchell), for [Where They Stand](https://wheretheystand.uk).
