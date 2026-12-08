# Design

How the site looks and behaves, and the rules it follows on the UN's name and emblem. Where Countries Stand uses the
Where They Stand family design (family kit 2.9.0): white pages with no grey boxes, a band in the site's cloth colour
across the top of every page ending in two thin gilt lines, large confident type, Source Serif 4 for headings and
Source Sans 3 for everything else ([decision 48](DECISIONS.md#48-kit-280-and-the-owners-new-direction-the-owner-5-december-2026)). The family's rules
are in the charity's glossary (`family/GLOSSARY.md`, "Design", in the charity's private repository,
wheretheystand-charity); this document records what is particular to this site.

The pages are in [`web/site/`](../web/site/) and the stylesheet is
[`web/site/styles.css`](../web/site/styles.css). Since kit 2.5.0 the page itself is the kit's: every page's
`<body>` is `wts-base wts-headings wts-cloth--countries`, which gives the column, the type, the links, the focus ring
and the footer at the foot, and the skip link, hidden text, buttons, fields, notes, panels, the question box and the
source cards are the kit's classes (`wts-skip`, `wts-visually-hidden`, `wts-button`, `wts-field`, `wts-note`,
`wts-panel`, `wts-ask`, `wts-source`), so `styles.css` holds only what is this site's own
([decision 36](DECISIONS.md#36-the-family-kit-250)). The header (with its phase tag) and the footer are written once in
[`web/partials/`](../web/partials/) and included in each page by the server. The family kit is copied into
`web/site/family/` by the kit's `sync.mjs`, and the blocks the privacy notice shares with the family's other
notices into `web/partials/privacy/`, which is not served ([decision 53](DECISIONS.md#53-the-privacy-notices-shared-blocks-come-from-the-family-kit));
don't edit those copies (see [`DEPLOY.md`](DEPLOY.md), "Pages and the family kit").

## The United Nations' name and emblem

The UN's name, its abbreviation and its emblem are reserved for the UN's official purposes under General Assembly
resolution 92(I) (1946) and protected internationally under Article 6ter of the Paris Convention. Using them needs
the Secretary-General's authorisation. The site therefore follows these rules:

- There is no UN emblem and nothing that resembles it: no world map seen from above the North Pole and no olive
  branches.
- There is no "United Nations" or "UN" wordmark or logo, and neither appears in the site's name or domain. The words
  appear only in ordinary sentences ("at the United Nations").
- UN document symbols (`S/PV.7565`) appear only as citations of real UN documents. Briefings carry no reference
  numbers that could pass for UN ones.
- Every page says, in the footer, that the site is independent and not affiliated with the United Nations (the
  family's short form, decision 35). The About and Use it pages carry the full line: that it is not affiliated
  with or endorsed by the United Nations, and does not use the UN's name or emblem.
- A screenshot of the site must never pass for a UN document.

Where MPs Stand follows the same approach with Parliament: it does not use Parliament's logo or the crowned
portcullis.

## Colour

All colours come from the family kit's tokens (`web/site/family/family.css`), mapped to the site's own names at the
top of `styles.css`. Each token holds a light and a dark value through `light-dark()`, and dark mode follows the
system setting.

| Token in `styles.css` | Kit token | Use |
|---|---|---|
| `--page` | `--wts-paper-light` | The page: white in light mode |
| `--ink`, `--ink-muted` | `--wts-ink`, `--wts-ink-muted` | Text, and secondary text such as dates and notes |
| `--rule`, `--rule-faint` | `--wts-rule`, `--wts-rule-faint` | Hairlines between rows of lists and tables |
| (none) | `--wts-band`, `--wts-link`, `--wts-focus` | Set by the kit's `wts-cloth--countries` on `<body>`: the header band in the site's cloth (`#1F5F8B`, `#22699A` in dark mode), and links, buttons, the radio accent and the focus ring in the cloth's text colour (the cloth in light mode, a lighter blue in dark mode) |
| (none) | `--wts-warn`, `--wts-danger`, `--wts-ok` | Points to check and the question box's "Type a question first." (warning), the border of an error note (`wts-note--error`), and success |
| (none) | `--wts-warn-bg`, `--wts-mark` | A briefing's marks: points to check and the record's highlight in the site's cloth (the kit's `briefing.css`) |

Colour is used only where it carries meaning. Votes are given as counts in words, never coloured green or red, since
that would imply one way of voting is right. When more contrast is requested (`prefers-contrast: more`) muted text and
faint rules take the full ink colour, and in forced-colours mode panels, notes and source cards get a visible
border.

## Type

Source Serif 4 sets the headings (`h1` to `h3`) and the site's name in the header band. Source Sans 3 sets
everything else, including the briefing text. Quotations from the record (the text of each source card and the full
statement under it, a briefing's record quotations, and the passages in the record beside it) are set in the serif, so
they read as the record rather than the site's own words. Both fonts
are bundled with the family kit in `web/site/family/fonts/`; nothing is loaded from Google.

The sizes are the kit's (`wts-base`): body text 17px on a phone and 18px on a computer (`--wts-text`) with a line
height of 1.55, a page's first paragraph 19px to 22px (`wts-lede`), and headings from 32px to 44px (`h1`) and 24px to
30px (`h2`), scaling with the window. Headings and labels are in sentence case at normal letter spacing.

Quotation marks and apostrophes are curly throughout. The model writes straight ones, which are curled once a
briefing has been checked (`wcs.rag.checks`, with the shared package's `curl_quotes`); those inside a web address,
`code` or an HTML tag are left as they are.

## Layout

Every block lines up to the kit's 72rem column (`wts-wrap`, `--wts-page`) as the header and footer do, with the kit's
gutter (16px on a phone, 48px on a computer). Running text is held to the kit's reading width of 46rem
(`--wts-reading`); panels, grids and tables use the full column.

- The header is the family kit's (`wts-masthead` and `wts-nav` in `family.css`, since kit 2.4.0;
  [decision 34](DECISIONS.md#34-the-familys-header-and-a-menu-of-four)), the same on every Where They Stand site: a
  band in the site's cloth (`--wts-band`), ending in two thin gilt lines, holding the site's tile mark (a link home),
  the site's name, the phase tag beside it (the kit's `phase.html`: a small "Beta" linking to the report form, which
  a screen reader hears as "Beta. This site is still being improved. Report a problem"), the family endorsement ("A Where They Stand project", with the site's spine) and the menu: Ask, Topics, Countries, Votes,
  About. On a computer the menu is on the right; on a phone it is one line under the name, at 360 pixels too. The kit
  sets the sizes, the gaps, the mark of the current page and the phone layout; `styles.css` keeps only a smallest
  width for a link in the menu.
- There is no strip under the band: the grey beta notice (decision 45) became the phase tag in kit 2.8.0, and the
  report form's introduction starts with its sentence, "This site is still being improved."
- The home page opens with its one display heading (the kit's `wts-display`, 40 to 72px), "Every country, on the
  record.", and the lede. Then the question box, as on Where MPs Stand
  ([decision 33](DECISIONS.md#33-the-question-box-as-on-where-mps-stand)): one wide line with "Ask" beside it,
  "Clear" after it, as underlined text, while the box has text (decision 54), and under them what to show, as three choices ("Executive summary (AI)", "Detailed briefing (AI, longer)" and "Sources
  only (no AI)"; on a phone two to a row, without the bracketed notes), and the family's line on AI briefings under
  it. Beside the box from 56rem, and under it on a phone (the kit's `wts-ask-live`), is the latest vote at the UN
  ([below](#the-latest-vote)). Then the proof ([below](#the-home-pages-proof)), then the example questions beside a
  short list of what the record covers. Below 56rem the grids become a single column.
- A briefing puts the reader's question, the page's one `h1` (the display heading and the lede are then not shown;
  decision 54), in a wide column with the filters used in a panel beside it, then the check
  strip across both, then the briefing with the record beside it on wide screens
  ([below](#checked-briefings)). The sources follow as the kit's numbered cards (`wts-source`), two to a row on
  wide screens and one on narrow ones.
- Text pages (About, Methodology, Glossary, Privacy and the others) use the reading width; the glossary sets each
  term beside its meaning across the full column.
- The footer is the family shelf, then the kit's `footer.html`: the links "About this site" (About, Methodology,
  Use it, Corrections, Privacy, The small print, Status, Source code, in the family's order) at 15px, the kit's line
  on independence followed by the site's own notices (`web/partials/notices.html`, put in the kit's
  `<!-- wts:notices -->` slot as the page is served: "Quote it, share it, use it: just say where it came from.",
  the licences, and the note on translations), and last the maker's credit, "Made by Rob Mitchell".

Panels have square corners and no shadow, and no grey ground: since kit 2.8.0 a panel (`wts-panel`) is set apart by
a book's spine down its left edge, in the site's cloth with gilt bands, and a note (`wts-note`) by a rule above it.
The citation templates on Use it sit under a rule, in the record's serif. Buttons and fields are the kit's: at least 44px tall with a 3px radius, a
button filled with the link colour (in dark mode a light button with dark words), a field edged in muted ink. There
are no plain coloured stripes down the side of boxes (a stripe is a spine, with its bands), double rules, small tracked capitals or gold text; gold appears only
in the bands on the book spines and in the mark's table and frame.

## The mark

The mark is fifteen seats around a horseshoe table, open towards the viewer. It suggests where countries sit and
stand, and the fifteen seats are the Security Council's. It looks nothing like the UN emblem. Since kit 2.5.0 it is a
tile, the same in the header, the favicon, the app icons and the link card: cream seats and a gilt table on the
site's blue, in a gilt frame (`web/site/icon.svg`, and `web/site/icon-dark.svg` on the dark band, both copied from
the charity's `brand/assets/marks/countries/`). In the header it is a link home, hidden from screen readers and the
keyboard since the site's name beside it is the same link. The kit's own icons (`/family/icon.svg` and the PNGs)
are drawn with nine larger seats, to stay clear at 16 and 32 pixels.

## Statements under the right of reply

A statement in someone's own words ([decision 16](DECISIONS.md#16-corrections-and-the-right-of-reply)) is the one
text on the site that is neither the record nor the site's own. It follows the briefing's notes in a box with a
dashed border, headed "Statement from [name], [date]" with the author's role beneath, and ends "In their own words.
Not checked or endorsed by Where Countries Stand." The "If you're named" page (`/named`) shows an example.

## Pages for each recorded vote

The index of recorded votes (`/votes`), each session's list and each vote's page
([decision 26](DECISIONS.md#26-a-page-for-each-recorded-vote-in-the-general-assembly)) are written on the server
into `web/partials/record-page.html`, which carries the same head, header and footer as every other page, by
[`src/wcs/api/votes.py`](../src/wcs/api/votes.py). They need no script.

- Above the heading, a link back to the index ("Recorded votes in the General Assembly"), which is also the page's
  breadcrumb trail. The heading is the vote's symbol and title; the line under it gives the date, the session and the
  result in words. On a General Assembly vote's page the next line, in the body text, says what such a vote does, in
  the owner's words: "General Assembly resolutions are recommendations. They don’t bind member states, except on the
  UN’s own budget and workings." ([decision 56](DECISIONS.md#56-after-the-research-plan-of-8-december-2026)).
- On screens 64rem wide and over, the facts (a label beside each value, on one rule each) and the lists sit in the
  main column with the "If you're named" panel (the kit's, with its spine) beside them; on narrower screens the panel follows the
  facts. Running text keeps to the reading width.
- The totals are a small table. Every Member State is listed under how it voted, in columns about 10rem wide (two
  on a phone, four on a computer), each name on its own hairline. Nothing is coloured by how a country voted.
- Statements beside a vote use the same dashed box as beside a briefing, after the table.
- The index has a search of every vote's title and symbol straight after its opening line ("Find a vote by its title"): the
  kit's label, hint, field and button in a plain GET form to `/votes`, with no script. The votes found take the
  latest votes' place, under "Votes found for “…”", with a line saying how many and a link back to the latest votes.
- Lists of votes give the vote's heading as the link and its date and result under it in muted text; the sessions
  are listed in columns, each with its number of votes and its dates.
- "Votes" in the menu (the owner, 4 December 2026) leads to this index. Under its heading, and under the Security
  Council index's, a line of two links gives the choice between the two bodies, "Recorded votes in the General
  Assembly" and "Votes in the Security Council", the page it is on in bold with a thicker underline, as the menu marks
  its current page. Every vote page, the Assembly's and the Council's, marks "Votes" in the menu.

Screenshots of a vote's page, a session's list and the index at 390 and 1,280 pixels wide were looked at on
21 November 2026.

## Explanations of vote

A General Assembly vote's page lists the explanations of vote the record ties to it
([decision 31](DECISIONS.md#31-the-rest-of-the-general-assemblys-plenary-record-with-explanations-of-vote)) after
the lists of how each Member State voted, under "Explanations of vote", in the record's order, as the country pages
list statements: a row between hairlines with the speaking country (linked to its page) or "On behalf of" the group,
"Before the vote" or "After the vote" and the record's symbol; the first 40 words in the serif, as a quotation from
the record; "The whole explanation", a disclosure with the rest; and "Read it in A/ES-11/PV.5". A country's page has
"Its explanations of vote" after its recorded votes in the same form, each row naming the vote it explains, linked.
Plenary statements are labelled with the session and meeting ("General Assembly, 79th session, 46th plenary
meeting") and their agenda item.

Screenshots of a vote's page with 23 explanations and of the country pages of China and the United States, at 360,
390, 768, 1,024, 1,280 and 1,536 pixels (and 390 and 1,280 dark), were looked at on 22 November 2026.

## Votes in the Security Council

The Council's votes ([decision 30](DECISIONS.md#30-votes-in-the-security-council-including-vetoes)) are written on
the server into the vote pages' frame, by [`src/wcs/api/council_votes.py`](../src/wcs/api/council_votes.py), in the
same layout as the Assembly's: the link back to "Votes in the Security Council" and the vote's year above the
heading, the result as the lede, the facts with a label beside each value, the "If you're named" panel beside them on
wide screens, the totals as a small table, and every member under how it voted in columns. A permanent member is
marked "(permanent member)" after its name, in muted text, so that nothing depends on colour or position. The
record's announcement of the result is quoted in the facts, with "(the meeting record)" after it; a fact taken from
the voting data's description or the list of vetoes says so in the same way. A vetoed draft's page adds one plain
paragraph on Article 27 of the Charter. A draft known only from the list of vetoes has no table, and says why.

The index lists the 20 latest votes, then every draft not adopted, newest first, then the years in columns; each
year's page lists its votes. On a country's page, the section "Votes in the Security Council" follows the Assembly's
votes, in the same form: a line on its terms, the counts table, its latest Council votes and the drafts not adopted
that it voted against.

Screenshots of the index, a year, a resolution, a vetoed draft, a veto known only from the list, the United States,
China and Algeria's full list at 360, 390, 768, 1,024, 1,280 and 1,536 pixels (and 390 and 1,280 dark) were looked at
on 22 November 2026, with the real voting data and records of 2022 to 2026.

## Topic briefings

The topics' index (`/topics`) and each topic's page (`/topics/<slug>`,
[decision 27](DECISIONS.md#27-topic-briefings)) are written on the server into the same frame as the vote pages
(`web/partials/record-page.html`), by [`src/wcs/api/topic_pages.py`](../src/wcs/api/topic_pages.py).

- A topic's page is a briefing laid out as on the ask page: the link back to "Topic briefings", the topic's name as
  the page's heading, the question asked every week, and "Briefing of [day], written by AI from the sources below,
  from the UN's records up to [day]", with the filters used beside them; then the check strip across the column, the
  briefing with its chips and marks, "How this briefing was checked", the address of this version with the link to
  report a problem, any statements beside it, and the sources. Other topics with a briefing follow.
- The briefing's markup is the family's ([Checked briefings](#checked-briefings)), written by
  [`src/wcs/api/briefing_html.py`](../src/wcs/api/briefing_html.py), the page script's renderer written again in
  Python, so the page reads whole with no script. `web/tests/briefing.test.js` checks that the script makes exactly
  the server's HTML for two briefings (`web/tests/fixtures/server-briefings.json`, written by
  `tests/test_topics.py`). Where scripts run, `app.js` opens the same briefing from `/api/briefings/<id>` and draws it
  again, adding the record beside it on wide screens and the sheet a chip opens on a phone. If that fetch fails (a
  search engine, which robots.txt keeps out of `/api/briefings/`), the server's page stays.
- The index lists the topics under their areas, each with its one-line description, the day of its briefing (or
  "Not written yet", with no link) and its question. The home page lists the topics with a briefing, with their
  days, above the example questions, and links to the index. "Topics" is in the menu after Ask.
- A topic's share card (`/topics/<slug>/card.png`) is drawn as a briefing's is ([Share cards](#share-cards)), with
  the topic's question as its title.

Screenshots of the index, a topic's page (with its script and without) and the home page at 390 and 1,280 pixels
wide were looked at on 21 November 2026, with a made-up briefing that has each kind of mark.

## Country pages

The index of countries (`/countries`), each country's page (`/countries/<code>`) and each country's list of
votes (`/countries/<code>/votes`) ([decision 29](DECISIONS.md#29-a-page-for-each-country-in-the-record)) are
written on the server into the vote pages' frame (`web/partials/record-page.html`), by
[`src/wcs/api/country_pages.py`](../src/wcs/api/country_pages.py), with "Countries" marked in the menu. They need no
script.

- A country's page has the vote pages' layout: the link back to "Countries in the record" above the heading, the
  status line as the lede, a line of links to the sections it has ("On this page": statements, the Assembly's votes,
  explanations of vote, the Council's votes, vetoes or the drafts it voted against, China's seat to 1971, topic
  briefings, statements in their own words; the index's `country-jump`, decision 54), then the main column with the "If you're named" panel beside it on screens 64rem wide and
  over (after it on narrower ones). The groups are facts, a label beside each value. The question about the country
  is a question box in a panel, prefilled with the start of a question that names it ("What has Italy said
  about "), with "Ask" beside it and the home page's three choices under it ("Executive summary (AI)", "Detailed
  briefing (AI, longer)" and "Sources only (no AI)"; the owner, 4 December 2026), in the home page's markup. It is a
  plain GET form to `/` that needs no script: the choice is sent as `kind`, and the server sends the request on
  (303) to the address the home page's own box gives the same question (`?q=…`, `&mode=comprehensive` or
  `&sources=1`; `asked_address` in `wcs.api.app`), which the home page's script reads as it reads a shared address.
  The button says "Ask" whichever is chosen, having no script to change it. With no model configured there are no
  choices and the one button says "Find sources", as on the home page. The box gives up its line a little later than
  the home page's (10rem), so that "Ask" stays beside it inside the panel at 360 pixels.
- Each statement is a row between hairlines: the date (the year for a General Debate statement whose record gives
  only the session), the body, the meeting and the document symbol, linked to the document, in bold; the agenda item
  in muted text; the first 40 words in the serif, as a quotation from the record; the notes the source cards give
  (translation, not yet the official record, scanned); and "Read S/PV.…". A record whose name for the country differs
  from today's says "Recorded as …".
- The counts over the last 10 years are the vote pages' small table; the latest votes are the vote pages' list, each
  with the date, how the country voted and the result in the UN's words. Nothing is coloured by how a country voted.
- China's page has a section of its own for the Republic of China's seat, 1945 to 1971, after the votes, under a
  rule, in the same form.
- The sister link is the briefing's (`.sisters`), with Where Lives Stand's spine copied from the shelf in the footer.
- The index has a line of links to its sections, then the Member States and observer States from A to Z in columns
  about 15rem wide (two narrower columns on a phone), an observer State marked "non-member observer State" in words;
  the same countries by M49 region; the former Member States with their years; Kosovo; and the places with no page,
  each with its sentence and a link to a search of the records, sources only. The filter box narrows every list
  but the last, the regions too, and hides a region with no match (decision 54).
- A country's full lists of votes, the Assembly's by session and the Council's by year, stay one page each, at one
  address (the owner, 4 December 2026). The newest three sessions (or years) are open; each earlier one is a native
  `<details>` disclosure, which opens without a script, its line ("44th session, 61 votes") in the link colour and
  bold, with a hairline under it. They are grouped under a heading for each decade (by the year of the session's
  newest vote), and the page starts with a line saying so and a list of every session (or year) by decade, a decade
  to a row, which links each disclosure: the anchor (`#session-80`, `#year-2024`) is on the disclosure itself, so it
  is shown, closed, at the top of the window, in every browser. Most browsers also open a disclosure when the page is
  searched for words in it. A list of three or fewer has no list at the top. Each vote is a line with its date and
  how the country voted under it in muted text, styled by the list (`full-list`), not by a class on each of the
  thousands of lines. China's list of Assembly votes, rebuilt from the live page of 4 December 2026, went from
  1,068,255 bytes (100,738 gzipped) to 927,031 (97,298), and its Council list from 555,271 (60,649) to 485,914
  (59,976); a browser lays out only the open part.

Screenshots of the index, Italy, China, the State of Palestine, the Holy See, the USSR, Kosovo and two lists of votes
at 360, 390, 768, 1,024, 1,280 and 1,536 pixels wide (and 390 and 1,280 dark) were looked at on 22 November 2026, with
made-up records and votes.

## Links to sister sites

After a briefing, with its address and the link to report a problem, links to sister sites each show that site's
spine, copied from the family shelf in the footer: "Ask the same question on Where MPs Stand"
(`https://wherempsstand.com/?q=…`) and, for each country the question is about, "Quality of life in … on Where Lives
Stand" (`https://wherelivesstand.com/country/<ISO alpha-3>`). They are offered only once a briefing has been written:
not for "No records found", a briefing that failed, or sources shown without a briefing (decision 24). A country's
page ends with "This country on Where Lives Stand", with the same spine, for the Member States, the State of Palestine
and Kosovo (decision 29).

## Accessibility and behaviour

- Targets are at least 24px, and 44px on a touch screen (`pointer: coarse`).
- Focus rings are always visible; hover styles apply only with a fine pointer.
- Nothing scrolls sideways on a phone. Pages are checked at 390px wide by `scripts/a11y.mjs`, light and dark.
- The header's menu is one line at 1280, 390 and 360px, each link at least 24 by 24px (44px tall); the same script
  checks it.
- The question box grows with the question, from one line to four (`field-sizing: content`); Enter asks and
  Shift+Enter starts a new line. Where a browser can't size a box to its text, it is two lines tall (on the home
  page three on a phone and four on the narrowest, as tall as its placeholder there) and can be pulled taller.
- The home page's choices of what to show are radio buttons in a fieldset with a legend, each 44px tall. Asked with
  nothing typed, the box says "Type a question first." in a status line of its own, which the box is described by,
  and takes the focus.
- Printing keeps the site's name, the check strip (in outline), the briefing with each chip printed as its number
  ("[3]"), and its sources with their addresses as the printed reference list, and drops the navigation, forms,
  the wait, the record panel, the sheet and the footer links. The site has no Word export.

## Checked briefings

A briefing is shown as the family shows one (`family/BRIEFINGS.md` in the charity's repository, and the kit's
`web/site/family/briefing.css`, part of `kit.css`, the one stylesheet every page links since kit 2.7.0), in the site's
cloth (`wts-cloth--countries` on the result). The parts are built by
[`web/site/briefing.js`](../web/site/briefing.js) from the answer as the server shows it, and laid out by
`styles.css`; [decision 25](DECISIONS.md#25-checked-briefings) records the choices. Screenshots taken on 21 November
2026, at phone and computer widths, light and dark, are in
[`screenshots/2026-11-checked-briefings/`](screenshots/2026-11-checked-briefings/).

- The check strip, at the top of the briefing, under the "Briefing of …, written by AI" line: "Checked against
  the UN record", with three counts in words: citations matched to the record, quotations found word for word, and
  sentences without a source. A count with a point to check says "To check" and links to the first one. A note in
  the strip says how many judgemental words in the AI's own voice are underlined, when there are any. It links to
  "How this briefing was checked" at the end, which gives the verifier's own counts and what each mark means. A
  briefing with no records found has no strip.
- Record quotations: a quotation found word for word is set in the serif on the record's highlight, with "✓ word
  for word"; one not found has a wavy underline and "Not found word for word". A quotation in a lead-in to its
  citation is the cited source's, as the verifier checked it.
- Source chips: after each cited passage, the source's number and the country or group (a statement on behalf
  of a group is the group's), the body and the date: "Italy, Security Council, 14 November 2025"; a vote's chip says
  "Recorded vote, General Assembly" and the date. Two runs from the same source side by side share one chip.
- Text with no source is always shown, with a dotted underline in the warning colour, "No source" on the first,
  and "(no source)", or "(its citation did not match the source and was removed)", for screen readers. It is never
  grey (decision 25 replaces decision 20's grey).
- The record beside the briefing, on screens 64rem wide and over: a sticky panel in the right-hand column, open
  from the start on the first source. A chip pressed, focused or hovered shows its passage, a UN document's slip
  (the symbol and date, who spoke and for which country or group, the meeting and agenda item, the passage with
  every quoted run highlighted and the chosen one outlined, and a link to the document). As the reader scrolls, the
  chip nearest the upper third of the window leads. A line in the gutter joins the chip's line of text to its
  passage. "Previous source" and "Next source" step through the sources cited.
- The bottom sheet, on narrower screens: a chip opens the same slip in a dialog from the bottom of the screen,
  with focus on its heading, kept inside it, and back on the chip when it closes (Close, Escape or a tap outside).
- Every mark has its words for screen readers, and nothing relies on colour alone.

## The wait

While a briefing is written, the page shows its real events in order (the stream's `plan`, `sources`, `text` and
`citation`, `progress` when the checks begin, then `final`), in four stages listed across the column, one "Now",
with a pulsing dot beside it so that something always moves while the site is working:

1. Reading the question: the family's five books on a shelf, each taken down and put back in turn, until the
   plan arrives, then the question as read as large chips ("Security Council", "2022 to today", "all countries")
   with the plan's own reading.
2. Searching the record: each record found arrives as a card of its UN document (the symbol, the date, the country
   or group and the speaker, the first words), into a pile down the right-hand side on wide screens or along a
   shelf on narrower ones, with a running count and then the summary ("24 statements from 19 countries and groups
   at 12 meetings").
3. Writing from these records only: "Writing from these 24 records only. The AI may use these and nothing else."
   The text appears as it is written, laid out as it will be; as each citation arrives its card is marked "Cited"
   and brought into view in the pile (the page itself does not move).
4. Checking every citation and quotation: once the model's text is complete, the server sends a `progress` event
   with `step: "checking"` before it runs the checks (`wcs.rag.pipeline`). From then until the final event, the
   checking line stands under the text, "Checking every citation and quotation against the UN record. The briefing
   is finished when this is done.", with a bar that moves while the checks run; the stage list shows "Checking" as
   Now, and "Writing from these records only" goes from above the text. On the final event the line goes, the
   finished briefing is shown at once, and the strip's counts run up passage by passage through the real results,
   each quotation taking its highlight in turn and its card's words highlighted, with sentences without a source
   "counted last". Then the stages go and the pile gives way to the record beside the briefing, open on the first
   source.

"Sources only (no AI)" shows the first two stages, then the list of sources. One `role="status"` region announces
each stage once, and the counts once, in words, at the end; the moving numbers are hidden from screen readers. With
reduced motion the stages are the same, without movement. No stage waits for an animation: each starts when its
event arrives, and the cards still being dealt are laid down at once when the next event comes. A saved briefing
(`/b/<id>`) opens finished, with no wait. On its own page it comes first, under the page's heading, which is its
title ("Briefing from UN records, [date]"), and the question box follows it, as on Where MPs Stand and Where
Councils Stand; a topic's briefing is labelled "Topic briefing, [the topic]:", linked to the topic's page, where a
reader's is labelled "A reader asked:" (decision 41).

## The home page's proof

Under the question box, a static block in the page's HTML (the kit's `wts-proof`), set apart by the spine down its
edge and seen without a script ([decision 48](DECISIONS.md#48-kit-280-and-the-owners-new-direction-the-owner-5-december-2026);
the family glossary's "The proof on a home page"): the heading "AI that shows its working" and a line, then a real
sentence from saved briefing kGfKBI3cRLw (18 November 2026) with its record quotation and chip, beside the passage
from S/PV.10043 (Resumption 1) it came from, the same words highlighted, then the kit's one line, "Every quotation is
checked word for word against the record before you see it.", with the link "How it’s checked" to the methodology's
`#checked`, and last the "How the briefings are checked" disclosure, ending with a link to the methodology's AI
briefings. The three numbered steps it had until 5 December 2026 are gone. Since kit 2.3.0 (22 November 2026) the
sentence and the passage are two cards of the same height, labelled "In a briefing written by AI" and "In the
record it cites", side by side from 48rem and one above the other on phones, joined by a rule across the gutter at
their middle; the sentence's card ends with the day the briefing was prepared.

## The latest vote

Beside the question box, the kit's `wts-live` strip in the site's cloth, "Latest vote at the UN": the newest vote in
the General Assembly's or the Security Council's voting data (the Council's when both voted on the same day), with
its body and date ("Security Council, 30 October 2026"), its symbol and what it was on, linked to its page, its
result in the record's words ("Adopted as resolution 2801 (2026): 13 votes in favour, none against and 2
abstentions"), and a link to that body's list of votes. The server writes it into the page (`latest_vote` in
`src/wcs/api/app.py`, from the same catalogues as the vote pages, at most a minute old), so it is there without a
script and for a search engine. A vote whose page is hidden while a concern is decided is passed over; with no votes
read in, there is no strip and the box takes the column. Nothing in it moves, and it holds no running count.

While a briefing is written, the tab's title follows it: "Searching the record… | Where Countries Stand", then
"Writing… | Where Countries Stand", then "✓ Briefing ready | Where Countries Stand", which gives way to the page's
own title four seconds after the reader is back on the page (`app.js`).

## Share cards

A saved briefing's link preview (`og:image` on `/b/<id>`) is its own card, `/b/<id>/card.png`, drawn once by
wts-core's `briefing_card` ([`src/wcs/cards.py`](../src/wcs/cards.py)): the band in the site's cloth with the tile
mark, "Briefing written by AI, checked against the UN record", the site's neutral title for the
briefing ("Briefing from UN records, 18 November 2026", never the reader's question: decision 7), the strip's three
counts in words, the day it was prepared and the site's address. It is set in Source Serif 4 Semibold and Source
Sans 3, from `data_static/fonts/` (SIL Open Font License). A topic's page has a card of its own, with the topic's
question as its title ([Topic briefings](#topic-briefings)). Every other page keeps the family's card.

## Measurement for Google Ad Grants

Built on 22 November 2026 and off ([decision 28](DECISIONS.md#28-measurement-for-google-ad-grants-built-and-switched-off)):
while `[ads] measurement` is false, as it ships, no page loads anything for it and `/family/measure.js` is not
served. The kit's `measure.js` and `measure-csp.json`, in `web/site/family/`, are the family's consent banner and
Google tag loader, and the hosts the front door's policy adds for it
([`src/wcs/api/measurement.py`](../src/wcs/api/measurement.py)). The banner's styles are the kit's, in `family.css`
(`.wts-measure`).

While it is on, every page loads `measure.js` last in its head, and the banner, drawn by the script, sits at the top
of the page's main content until the reader chooses: one sentence saying what is measured, by whom and why, then
"Accept" and "Reject", the same button in the same style, and "Read the privacy notice". It is not a dialog, and it
moves nothing the page's script draws (the briefing, the wait and the record beside it are all drawn inside the main
content, below it). The footer's line "Measurement choices", after the notices, opens it again. The privacy page is
the measurement version, `web/partials/privacy-measurement.html`, whose section on measurement is the kit's
(`web/partials/privacy/measurement/measurement.html`), as are the other blocks it shares with the family.

The places a conversion happens carry the kit's marks whether the switch is on or off: the check details at the end
of a finished briefing (`briefing_read`, with the briefing's id), the source chips and every link to the record
(`source_opened`), the shelf's Donate link (`donate_click`), and the corrections page's script once a report or a
statement is sent (`report_sent`). The site offers no downloads, so it has no `download`.

