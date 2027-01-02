# Decisions

The product decisions behind Where Countries Stand, each with its reason. They are the owner's, and they take
precedence over anything else in this repository. Code and other documents refer to them by number ("decision 7").
A new decision is added at the end with the next number.

## 1. Name and address

Where Countries Stand is a website of its own, at wherecountriesstand.com, and a project of Where They Stand. It sits
on the family's International shelf with Where Lives Stand.

## 2. Code

The site has its own repository. What it shares with the other Where They Stand sites comes from their common
package, wts-core (decision 18), so it is written and fixed once.

## 3. Coverage

The site covers the Security Council's debates, the General Assembly's General Debate and the Assembly's recorded
votes, with countries' group memberships, from 1992. From 1992 the Russian Federation holds the Soviet seat and most
of today's members are present. The General Debate and the votes go back to 1946 as an archive, searched when a
question asks for earlier years. Briefings cover the last 10 years unless the question gives dates, with an obvious
control to widen the range.

## 4. Keeping current

The academic corpora supply the back catalogue. The site's own loader reads the UN's verbatim records from 2024, and
is checked against the corpora on the years both cover ([VALIDATION.md](VALIDATION.md)). The Security Council
corpus ends in 2023, and the General Debate corpus's texts from 2024 are prepared texts and AI transcripts
rather than the record.

## 5. Groups

Countries are grouped by their memberships on the date of each statement (blocs, regions, income groups, place on
the Security Council), as Where MPs Stand uses an MP's party and role on the date. To 25 October 1971, "China" is
the Republic of China, which held the seat until then. That day is the Republic of China's: its delegation was in the
hall for the day's earlier votes and left before the vote on resolution 2758 (XXVI), where "China" is recorded as not
voting, and the People's Republic's delegation first took the seat on 15 November 1971 (corrected 22 November 2026:
the site counted 25 October itself as the People's Republic's).

## 6. Country names

The site uses the UN's own names and status throughout (Member State, observer State, non-member), and says so on
the site. This keeps the site neutral on disputed names.

## 7. Neutral wording

The charity's impartiality policy and Where MPs Stand's wording rules apply. The site's own voice also avoids
"regime" (it says "government"), "rogue state", "the West" and similar labels. "Condemned" is allowed when it
describes a formal statement. A statement made on behalf of a group is attributed to the group, never to each of its
members.

A reader's question is never presented in the site's voice. A briefing's page title and link preview say "Briefing
from UN records" and the date it was written, and the page shows the question as one a reader asked. The ask API
takes no search plan and no earlier answers from the browser, so the site always reads the question itself and the
model never sees text presented as a briefing that the site did not write.

## 8. Licence

The code is licensed under AGPL-3.0, as Where MPs Stand's is. Briefing text is licensed under CC BY-NC 4.0, because
the UN's terms for its documents are non-commercial.

Replaced on 5 December 2026 by [decision 49](#49-briefings-under-cc-by-40-the-owner-5-december-2026): briefings are
under CC BY 4.0.

## 9. Hosting and budget

The site runs on the charity's shared server, beside Where MPs Stand, which had room for it. Its AI spending has caps
of its own: $3 a day and $50 a month to start, and $25 a day and $100 a month from 19 November 2026, the owner's decision
([DEPLOY.md](DEPLOY.md#spending)).

## 10. Testing

A test set of about 50 questions (`eval/questions.toml`), including sparse ones where "No records found" is the
right answer, measures how questions are read and what evidence is found.

## 11. Look

The site uses the Where They Stand family design (family kit 2.0), and never the UN's name, emblem or wordmark as a
mark ([DESIGN.md](DESIGN.md)). The UN's name and emblem are protected and reserved for the UN's own use.

## 12. The General Debate website

Until a session's official records are published (about a year after the debate), its statements come from the
UN's General Debate website, gadebate.un.org. They are labelled as not yet the official record, and are replaced by
it when it is published. Without this the most recent debate would be missing for a year. The website's browser
check turns away automated clients, so the update presents itself as a browser and reads only what robots.txt
allows, one request at a time ([OPERATIONS.md](OPERATIONS.md#the-general-debate)).

## 13. Rights of reply

Rights of reply in the General Debate are records of their own ("General debate: right of reply"), never mixed with
the statements, so a reply is never mistaken for a country's statement. Points of order are left out. They come from
the UN's records from 1993: the corpus has none, and earlier records are scans that cannot be read reliably.

## 14. Briefing length

There are two kinds of briefing, as on Where MPs Stand. Summary is the default: 24 sources and about 300 to 450
words. Comprehensive has 40 sources and about 700 to 1,300 words, and adds how positions changed over time and the
main points of agreement and contention. The choice is shown under the question box, as "Executive summary" and
"Detailed briefing" since 1 December 2026 ([decision 33](#33-the-question-box-as-on-where-mps-stand)).

## 15. China and the Group of 77

China is not counted as a member of the Group of 77. China says it is only a supporter of the Group, although the
Group lists it. The site describes a country's memberships as the country itself states them. The Group's joint
statements, made "on behalf of the Group of 77 and China", are attributed to the Group (decision 7).

## 16. Corrections and the right of reply

The charity's corrections and right-of-reply policy (its impartiality policy, section 7) is built into the site, in
the family's wording. The "If you're named" page (`/named.html`, linked from the About, corrections, privacy and
terms pages) is for countries' delegations, missions and governments, people named in the UN's records, and anyone
acting for them. It sets out three routes, each starting on the corrections page's form: "Something is wrong",
"You've been characterised unfairly" and "Add a statement in your own words". The site replies within 5 working days
and decides within 20.

Corrections cover everything the site adds to the record: briefings, the groups a country is counted in on a date,
country names and status, speaker labels, the "not yet the official record" and scanned-record labels, and links to
sister sites.

A statement is up to 150 words, with its author's name and role, about one saved briefing. It is published as
written once the maintainer has confirmed who sent it, or declined with a reason, and its author can update or
withdraw it at any time. It is shown after the briefing, marked as the author's own words and not checked or
endorsed by the site. Statements are never given to the AI model, never indexed and never part of a briefing, so
the record stays the UN's alone (`tests/test_statements.py`). How the maintainer handles reports and statements is
in [OPERATIONS.md](OPERATIONS.md#problems-corrections-and-withdrawn-briefings).

## 17. Explaining the AI briefings

The site says plainly why its briefings can be relied on when the same question could be put to a general AI
chatbot, using the family's shared wording where it is true here. The home page has one line under the question box
and a disclosure, "How the briefings are checked", with five short points (both in the panel that shows the checking
since 1 December 2026, [decision 33](#33-the-question-box-as-on-where-mps-stand)). The About page has a section, "AI
briefings", with the same points at more length.

Three of the family's phrases are changed because they would not be true here. The site says "the UN's records"
where the family says "the official record", because the newest General Debate speeches come from the UN's website
(decision 12). It says evidence is drawn "from across groups of countries (by region, by bloc or by place at the
Security Council)", because a briefing uses one grouping at a time. It claims document symbols only for statements
taken from the UN's verbatim records, because the General Debate corpus has none.

Each claim rests on the code: what the model is given (`wcs.rag.answer`, and rule 1 of `wcs.rag.prompts`), the
checks (`wcs.rag.checks`), "No records found" (`wcs.rag.pipeline`), the balance across groups (`wcs.rank.evidence`),
the twice-daily update (`deploy/wcs-update.timer`) and coverage (`config/settings.toml`, [DATA.md](DATA.md)). Check
the claims against these before changing either.

## 18. The shared engine

The site is built on wts-core, the Where They Stand sites' shared package (public, AGPL-3.0), installed as the
wheel of a release at a fixed version, with CI's shared workflows at the same tag. The package provides what the
sites do alike: settings, the state database, limits and spending caps, the checks on briefings, the flow of a
question, the model client, the embedder and the index's tables, readers' reports and the right of reply, backups,
the record of each briefing with its weekly report and alerts, and the evaluation harness. This repository keeps what
is particular to the UN's record (loaders, attribution, groups, the index's columns, reading a question, retrieval and
ranking, the instructions to the model and the pages) and every word a reader is shown.

Readers see the site behave as it did on its own code, apart from the differences listed in wts-core's design
documents. `tests/test_parity.py` checks this against recorded outputs in `tests/golden/`. The rule for flagging a
"note about the evidence" stays the wider of the family's two forms; narrowing it would be a change of its own, to
be measured first.

## 19. The move onto wts-core

The site moves onto wts-core 0.3.0 in a single deploy. The first time it starts on the shared package it copies its
old tables in the state database into the package's tables. The old tables are kept, and held to the privacy notice,
until 1 February 2027, so that the move can be undone until then. How the move works, and how to go back, is in
[OPERATIONS.md](OPERATIONS.md#the-move-onto-wts-core).

## 20. Every point to check is marked

A sentence whose citations all failed the check against their sources loses those citations and is set in grey,
as a sentence with no source is. The note under the briefing says so: "One sentence in grey gave a source that did
not bear it out when checked, so the citation was removed: check the record before relying on it." The About page's
"Method" section says the same. A reader should be able to see every point that needs checking. The accessibility
check (`scripts/a11y.mjs`) opens a made-up briefing with each kind of point to check, light and dark, and fails if
one is not marked.

Changed by [decision 25](#25-checked-briefings) (21 November 2026): such a sentence is marked as one with no source
is, with a dotted underline and words, never grey, and the note under the briefing moves into the check strip and
"How this briefing was checked".

## 21. Countries named in a question are heard

On 19 November 2026 the owner decided that a briefing includes the countries its question names, if they have spoken
on the subject. An audit found briefings on contested subjects that left out the very countries the question was
about: a question about Western countries shielding Israel drew 24 sources and none from Israel, and a question
about Russia and Ukraine had no statement by the Russian Federation. Evidence followed the question's wording and
was balanced only across groups, so a country whose statements were worded differently could go unheard.

- A country counts as named when the question names a State the site's country names resolve ("Russia's" is read
  as "Russia"), or writes "US", "UK" or "America" (not "Latin America"). A group ("the EU", "NATO", "Western
  countries") is not a State and is not expanded into its members. At most six are taken, in the order the question
  names them.
- Each is searched for on its own, with the same search words, dates, bodies and groups as the question. Its
  statements must clear the same tests as any other source: found by words, or close enough in meaning, and at
  least a quarter as relevant as the best source found (`min_relevance_ratio`).
- Its best statements are taken first, within the same number of sources: two each, as for any country, while the
  named countries together hold no more than a quarter of the places, and one each otherwise. The other places are
  filled by turns across groups as before, so the turns that would have come last make way. A statement made on
  behalf of a group is not the country's own.
- A country that has said nothing relevant is not brought in. The summary of the evidence lists each named country
  with the number of its statements, or says no relevant statement by it was found, and the model is told the same.
- A question that asks what particular countries said (they are filters) is unchanged: only they are searched.

## 22. The home page's dates need no script

On 21 November 2026 an outside review, and the charity's review plan (A1), found that search engines saw "The latest
dates in the record could not be loaded just now." on the home page. The page loaded its dates from `/api/meta`,
which robots.txt closed to crawlers, and Google's renderer obeys robots.txt for the fetches a page makes. Readers saw
the dates. The fix follows Where MPs Stand's decision 40 (19 November 2026):

- The server writes what the record covers into the home page ("1992 to 20 November 2026"), so no fetch is needed.
  With nothing read in, or if the record can't be read, the page keeps its own words ("from 1946").
- robots.txt allows the free, read-only answers the pages are drawn from (`/api/meta`, `/api/countries`,
  `/api/groups`, and the public log of corrections and the status the corrections and status pages show).
  Everything else under `/api/` stays closed: briefings, statements, reports and the check token's address.
- The page's script still refreshes the dates. If that fails, the server's text stays and no error is shown.

## 23. A methodology page, and the family's footer

On 21 November 2026 the charity's review plan (C4, "Same names for the same pages") asked for the same page names
across the family: Where Councils Stand, Where Landlords Stand, Where Lives Stand and Where MPs Stand each have a
methodology page, and this site kept its method inside About.

- The method moves to its own page, `/methodology.html` ("Methodology | Where Countries Stand"), linked in the menu
  (Ask, About, Methodology, Glossary) and in every footer. It holds the "AI briefings" section in full, with all
  seven of the family's points (the glossary, "AI briefings"), "The record", "From question to briefing" (the
  "Method" section, renamed so that it does not repeat the page's name) and "Impartiality". Decision 20's note on
  sentences whose citations failed is now on this page.
- About keeps a short "AI briefings" section, with its two short parts, as the glossary asks of About pages, and a
  "Methodology" section linking to each part of the new page. The anchors people may have linked to
  (`/about.html#ai-briefings`, `#given`, `#checked`, `#how`, `#record` and `#impartiality`) all still land on About,
  beside a link to the same part of the methodology page. About keeps its licences, its "More about the site" list
  and its "In the family" paragraph. The home page's "How the briefings are checked" now links to the methodology
  page, as the glossary says.
- The footer follows the glossary: About, Methodology, Corrections, Accessibility, Privacy, Source code, and no
  more. "If you're named" is reached from Corrections and About, not from the footer, as the plan's decisions record.
- The menu gained "Topics" after Ask on 21 November 2026 ([decision 27](#27-topic-briefings)).
- The page is found by the sitemap as every other page is. The charity's nightly check should add
  `/methodology.html` to this site's `crawlerPages` once the page is live.

## 24. The same question on Where MPs Stand

On 21 November 2026 the charity's review plan (C1, "Briefings to sister sites") asked each briefing site to offer
the same question on a sister site where it makes sense, naming the sister site and showing its spine. For this site
that is Where MPs Stand, which takes a question as `?q=`.

- Every briefing, as it is written and when it is opened at `/b/<id>`, ends with "Ask the same question on Where
  MPs Stand", linking to `https://wherempsstand.com/?q=` and the question, URL-encoded. It sits after the briefing,
  with the briefing's address and the link to report a problem, and before any statements under the right of reply.
- The spine beside it is the family kit's own drawing of Where MPs Stand's spine, copied from the shelf in the same
  page's footer, so it changes when the kit does and is never drawn by hand here.
- It is offered only once a briefing has been written: not for "No records found", not when the briefing failed,
  and not for sources shown without a briefing. The links to Where Lives Stand for the countries a question is
  about follow the same rule, so a page offers nothing it has not answered itself.
- `scripts/a11y.mjs` opens a saved briefing, a saved "No records found" and a saved failure in a browser, and fails
  if the link is missing, wrongly addressed, worded or without its spine, or offered where it should not be.

## 25. Checked briefings

On 21 November 2026 the charity's review plan (Part B, "make the checking the design") asked the three briefing sites
to show their checking as design rather than prose, in one family design chosen from a prototype (direction B,
"ledger"; the charity's `family/BRIEFINGS.md` and kit 2.1.0). On this site:

- B1 and B3, the briefing: The check strip ("Checked against the UN record") replaces the note under the
  briefing and the legend in `#marks`; record quotations, source chips and the record beside the briefing (a bottom
  sheet on phones) follow the family's markup ([DESIGN.md](DESIGN.md#checked-briefings)). Text with no source is
  always shown and marked with a dotted underline and words, never grey, as the owner decided (answer 9): grey read
  as "secondary", and colour alone fails WCAG 1.4.1. A sentence whose citation failed is marked the same way, which
  changes decision 20.
- The display rule: Every answer shown passes through wts-core's `quotes_beside` on the server: a new
  briefing's final event (after it is saved and cached as the verifier wrote it), a cached answer and a saved one.
  It was found in saved briefing kGfKBI3cRLw, where Italy's quotation, found word for word in its source, was shown
  grey because the model attached the citation to "in November 2025". The page also counts a quotation in a lead-in
  as the source cited straight after it, as the verifier checks it: version 2 of the checks reads such a lead-in as
  a join, not a claim, so in new briefings the case no longer comes as text with no source, but its quotation still
  needs its source named. The checks and their counts are unchanged; the strip counts sentences without a source on
  the segments as shown (wts-core's `check_counts`), and "How this briefing was checked" keeps the verifier's own.
- Chip wording: The country or group, the body and the date in full ("Italy, Security Council, 14 November
  2025"). A statement on behalf of a group names the group (decision 7). A General Assembly vote's chip says
  "Recorded vote, General Assembly" and its date. A General Debate statement whose record gives only the session
  shows the year. A chip's accessible name is its own words, "Source 1 Italy, Security Council, 14 November 2025.
  Show the passage", and not the kit's `aria-label` ("Source 1: …"), which axe fails under WCAG 2.5.3 (label in
  name) because the visible "1Italy, …" is not part of it. The charity's kit should take the same markup.
- Judgemental words in the AI's own voice are underlined in the warning colour on a light tint, word by word
  (they were dotted, a whole sentence at a time, which the mark for no source now uses), with their words for
  screen readers; the strip says how many there are.
- B6, the wait: The stages follow the stream's real events ([DESIGN.md](DESIGN.md#the-wait)); cards are marked
  "Cited" when the model's citation event arrives, and the counts run up through the final event's real results.
  The streaming text is laid out as it will be (headings, lists, bold) rather than as raw text.
- "Sources only (no AI)" is a second button beside "Prepare briefing", an equal choice, in place of a checkbox
  under the box ("Sources only (no written briefing)"). Addresses with `?sources=1` work as before. With no model
  configured the first button says "Find sources" and the second is not shown. (Since 1 December 2026 it is the
  third of three choices under the box, [decision 33](#33-the-question-box-as-on-where-mps-stand).)
- B4, the home page: The grey side box gives way to the family's line and disclosure under the question box,
  and the static proof, built from a real sentence of kGfKBI3cRLw ("Italy said it does not support expanding the
  category of permanent members, which “would inevitably generate additional vetoes”", source 1, S/PV.10043
  (Resumption 1), 14 November 2025): the cleanest sentence in it, fully cited, with no mark for text with no source.
  A fixed copy of that briefing, as `/api/briefings/kGfKBI3cRLw` gave it on 21 November 2026, is kept in
  `tests/fixtures/`, and the tests check that the proof's words are its own. The first step says "Searches only the
  UN's records", as decision 17 has the site say "the UN's records" for "the official record".
- B5, share cards: A saved briefing's link preview is its own card ([DESIGN.md](DESIGN.md#share-cards)), with the
  site's neutral title, never the reader's question (decision 7). The site has no topic briefings yet; when it has,
  each topic's card will carry the topic's own question.
- The instructions: The model is told to attach each citation to the claim and its quotation, not to a date or
  other words beside them (instructions version 4). Answers cached under version 3 are not served again.
- Printing keeps the numbers ("[3]") and the sources as the printed reference list. The site has no Word export.

The prototype the design was chosen from is published at https://claude.ai/artifact/MrYFRm3pmhdi7n1uhZ2pKR and kept
in the charity's repository (`family/prototypes/checked-briefings/`).

## 26. A page for each recorded vote in the General Assembly

On 21 November 2026 the owner agreed (answer 6 of the charity's review plan, C3) that the site gives a page to each
General Assembly recorded vote, so that a first-time visitor or a search engine finds the record itself to read,
not only a question box. All of them, from 1946: 5,730 votes in the UN's voting data of 15 October 2026, in 99
sessions.

- Addresses: the index is `/votes.html` ("Recorded votes in the General Assembly"), each session's list is
  `/votes/session-80.html` (`session-es-11` for an emergency special session, `session-s-8` for a special session),
  and each vote is `/votes/<symbol>.html`, the resolution's symbol in lower case with every run of other characters
  made one hyphen: `A/RES/ES-11/1` is `/votes/a-res-es-11-1.html`. The symbol is what people cite, and no two votes
  in the data share one. Should two ever do, the earliest keeps the address and the other adds its UN Digital
  Library number. As for every page (decisions 22 and 23), the canonical link gives the one address, and the other
  forms are sent there for good (301): any case, no `.html`, a trailing slash, the symbol with its slashes
  (`/votes/A/RES/ES-11/1`) and the UN Digital Library number (`/votes/4126622`). An address that is no vote's is a
  404.
- Titles: every page's title and heading are its own (the lesson of Where Councils Stand's decision 28). A vote's
  is its symbol and its title as the record gives it ("A/RES/ES-11/1: Aggression against Ukraine | Where Countries
  Stand"), without the catalogue's "resolution / adopted by the General Assembly", with the title cut at a word
  after 70 characters in the page's title only. If two votes ever share a symbol, each adds its date, and then its
  UN Digital Library number. Titles that the record gives in capitals are left as they are: changing their case
  would get names wrong. A test checks that no two pages of the site share a title.
- Content: written on the server from the votes file, with no AI and no script. Each vote's page gives the date in
  full, the session (from the symbol for special and emergency special sessions, which the data leaves without
  one), the meeting record, the draft and the agenda item, the result in the UN's words ("adopted by 141 votes to
  5, with 35 abstentions"), the totals as a table, and every Member State listed under "In favour", "Against",
  "Abstaining" or "Not voting", in the UN's short names as everywhere on the site (decision 6), alphabetically.
  It links to the resolution, the meeting record and the draft through undocs.org, and to the vote's record in the
  UN Digital Library. Votes are counts in words, never coloured. A vote the record gives no table for gets no page.
- Index: the index lists the 20 latest votes, then every regular session (newest first), every emergency special
  session and every special session, each with its number of votes and dates. Each session's page lists its votes,
  newest first. The home page links to the index from "The record", and the methodology page from "The record".
  The menu is unchanged: it stays the family's Ask, About, Methodology and Glossary (decision 23).
- Structured data: only `BreadcrumbList` (Where Countries Stand, Recorded votes in the General Assembly, the vote or
  session), matching the link above each heading.
- Sitemap: `/sitemap.xml` is now a sitemap index of `/sitemap-pages.xml` (the pages, as before) and
  `/sitemap-votes.xml` (the index, every session and every vote). A vote's page is dated by the vote's own date,
  a session's and the index's by their newest vote: dates from the record, never made up. A hidden vote is left
  out. robots.txt is unchanged.
- Right of reply: a vote's page names countries, so it carries the family's "If you're named" panel beside the
  vote, linking "If you're named on this site", the report form and "Add a statement". A vote's page is an item the
  right of reply covers as a saved briefing is (decision 16): a statement can sit beside it (shown after the table,
  in the same box, with `data-nosnippet` so a search engine never quotes it as the site's words), and the
  maintainer can hide it while a concern is decided (`wcs hide /votes/<symbol>.html`), which shows only its symbol
  and the note, marked noindex and out of the sitemap. A session's list and the index are not items, as they
  name no country's vote; they link "If you're named on this site" all the same. The "If you're named" page,
  the corrections form and the messages a sender is shown say "briefing or vote page".
- Speed: the list of votes is read in one query (under a fifth of a second over the whole file) and kept, and each
  vote's page is put together the first time it is asked for (a few milliseconds) and kept, the latest 1,000.
  Both are read again only when the votes file changes (its time and size), which happens only when the update reads
  in a new file from the UN. The update does no more work than before.
- Accessibility: CI starts the site with two made-up votes (`scripts/sample_votes.py`), as it has no data, and
  `scripts/a11y.mjs` checks the index, the first session and the first vote it links to, and that the vote's page
  has its table, one heading of the first rank, the "If you're named" link and only breadcrumbs as structured data.

## 27. Topic briefings

On 21 November 2026 the owner agreed (answer 10 of the charity's review plan, C3) that the site has topic briefings,
as Where MPs Stand has: standing questions on subjects the UN keeps returning to, each with a briefing written afresh
every week at a fixed address, so that a first-time visitor or a search engine finds real, checked briefings to read
without asking anything. The plan left the choice of topics to the session carrying it out.

- The topics: ten, in `config/topics.toml`, chosen across what the record holds (the Security Council's debates, the
  General Debate and the General Assembly's recorded votes) and from every side. Under "Countries and conflicts": the
  war in Ukraine; Israel, Gaza and the question of Palestine; Sudan; Afghanistan; Haiti. Under "Themes": reform of
  the Security Council and the veto; climate change and climate finance; nuclear weapons and non-proliferation;
  women, peace and security; unilateral sanctions. Each has been on the Security Council's or the General Assembly's
  agenda throughout the years since 2022; together they cover conflicts in Europe, the Middle East, Africa, Asia and
  the Americas, and themes that divide groups of countries rather than parties to one conflict (Security Council
  reform, climate finance, nuclear weapons, unilateral sanctions).
  "The question of Palestine" is the UN's own name for its agenda item; unilateral sanctions are named under both
  names in use, "also called unilateral coercive measures", so that neither side's word is the site's alone.
- The questions: each asks "What have countries and groups said about … at the United Nations since 2022?", and
  adds "and how have they voted?" only where the General Assembly's recorded votes bear on it (Ukraine, Palestine,
  nuclear weapons, unilateral sanctions). Each names no side and presumes no answer (decision 7), and the record can
  answer it. 2022 gives each topic close to four years, long enough to cover the war in Ukraine from its start and
  short enough for 24 sources to say something of each year. Each topic's dates (`date_from`, and optionally
  `date_to` and the bodies, `sources`) are laid over the model's reading of its question, so every week's briefing
  covers the same ground whatever the reading.
- The briefing: written by `wcs topics refresh` through the site's own pipeline, with every check a reader's
  briefing has, in summary length (decision 14), and saved as any other briefing (it also has an address of its own,
  `/b/<id>`, which stays out of search engines). A run that fails, finds no records or is stopped at a cap leaves
  the last good version in place. A version that is withdrawn, or hidden while a concern is decided, gives way to the
  one before it. Earlier versions are linked from the page.
- The pages: `/topics.html`, the index by area, and `/topics/<slug>.html`, each written on the server whole (the
  question, the day it was prepared and the latest record it could use, the filters, the check strip, the text
  with record quotations, chips and every mark, the check details and the sources), in the family's design
  (decision 25), so a reader without scripts and a search engine see all of it. The page's script then shows the same
  briefing again with the record beside it, or a sheet on a phone. The server's markup and the script's are the
  same, and a test checks it. A topic's page is titled with the topic's name ("The war in Ukraine: briefing from UN
  records | Where Countries Stand") and carries only `BreadcrumbList` as structured data, as the vote pages do.
- Indexing: the topics' pages are open to search engines, and in the sitemap (`/sitemap-topics.xml`, dated by when
  each briefing was prepared), while every reader's briefing stays out (decision 7, and the owner's answer 1 of the
  review plan: only the record's own pages and curated topics are indexed). Their words are the site's own: the
  topic's title and its neutral question, which no reader wrote. A topic with no briefing standing has a page that
  says so, kept out of search engines and the sitemap.
- Share cards: a topic's link preview is its own card, `/topics/<slug>/card.png`, with the topic's own question as
  its title and the strip's counts (the review plan's B5, and the charity's `family/BRIEFINGS.md`). The same
  briefing at `/b/<id>` keeps the site's neutral card.
- Where it is linked: "Topics" joins the menu after Ask (Ask, Topics, About, Methodology, Glossary), as Where MPs
  Stand's menu has Topics; the glossary sets no limit on menus, only on footers. The home page lists the topics
  with a briefing, written by the server. A topic's page does not offer the same question on Where MPs Stand
  (decision 24): its question is about the United Nations.
- The cost: a briefing cost $0.1667 on average in the first full evaluation run (19 November 2026,
  [EVALUATION.md](EVALUATION.md)), and readers' briefings cost $0.11 to $0.21. Ten topics a week cost about $1.70
  (£1.34 at £1 = $1.27), and at most $2.10 (£1.65): about $7 to $9 a month, within the review plan's £1 to £2 a week
  and under a tenth of the monthly cap. Each rewrite is counted against the site's caps as kind `topic`; the run
  stops before a topic that would reach a cap, counting it at the estimate a briefing is reserved at ($0.25), and at
  its own limit of $3 (`[topics] max_cost_usd`). A topic written in the last six days is not written again unless
  asked (`--force`), so a run after the server was down, or one by hand the day before, does not pay twice.
- When: every Sunday at 11:23 UTC (`deploy/wcs-topics.timer`, installed by `deploy/update.sh`), between the morning
  and evening updates and clear of the other sites' jobs on the server. It takes no update lock: it reads the index as
  the site does and writes only to the state database.

Each topic's versions are kept in the state database's key-value table (`topic:<slug>`), so they are backed up with
the briefings. Where MPs Stand rewrites a topic only when its sources have changed; here each is written afresh
every week, as the review plan asks, which the cost allows.

## 28. Measurement for Google Ad Grants, built and switched off

The charity will apply for Google Ad Grants once it is registered, which needs the Google tag on the sites to count
conversions (the owner's answers 3 and 8 of the charity's review plan, Part D; its `family/MEASUREMENT.md` and
[Ad Grants checklist](https://github.com/rj-mitchell/wheretheystand-charity/blob/main/plans/2026-11-21-ad-grants-checklist.md)).
It is built now, with the family kit 2.2.0, and off, so the site is what it was until the owner turns it on
(21 November 2026; built here 22 November 2026, following Where Landlords Stand's decision 20):

- The switch is `[ads] measurement` and `tag` in `config/settings.toml`, false and empty; on the server
  `WCS_ADS_MEASUREMENT` and `WCS_ADS_TAG` in `deploy/.env`. A tag that isn't a Google tag's ID (`AW-`, `G-` or
  `GT-` and letters and digits) leaves it off. Off, the pages carry nothing of it but the kit's inert
  `data-wts-conversion` marks, and `/family/measure.js` is not served (the sync copies it into `web/site/family/`
  with the rest of the kit). The kit's `measure-csp.json` is never served: it is the list of hosts the front door's
  policy adds.
- On, every page (the site's own pages, the vote pages, the topic pages, a saved briefing's and the 404 page) loads
  the kit's `measure.js` last in its head, with the content's hash in its address like the site's other scripts. It
  shows the family's consent banner at the top of the page's main content and loads the Google tag only if the
  reader accepts. The footer gains "Measurement choices" on a line of its own after the notices: it is a control,
  not a page, so the footer keeps the family's six links. Nothing is added to `styles.css`, so that, off, no page's
  stylesheet address changes.
- The privacy page while measuring is `web/partials/privacy-measurement.html`, served at `/privacy.html` and never
  at an address of its own: a draft beside the current notice, in the glossary's "Who runs it, once registered"
  words. The site refuses to start with measurement on while it still says `NNNNNNN` for the charity number or
  "(draft" in its date.
- What is measured, and nothing else (no page views, never a question's words, nothing typed in a form):
  - `briefing_read`: the end of a finished briefing comes into view. The end is "How this briefing was checked"
    (`#check-details`), which a briefing has only once it is written and checked, never for "No records found" or
    sources alone. It carries the briefing's id (`data-wts-briefing`), so a topic's briefing, which the server writes
    and the page's script draws again, is counted once.
  - `source_opened`: a source chip in a briefing, or a link to the record: "Read S/PV.…" in the record beside the
    briefing, its sheet on a phone and the list of sources, the home page's proof, and a vote page's links to the
    resolution, the meeting, the drafts, the Digital Library record and the voting data.
  - `donate_click`: the Donate link in the kit's footer shelf.
  - `report_sent`: the corrections page's form (a report, or a statement under the right of reply) calls
    `window.wtsMeasure?.conversion("report_sent")` once the site has taken it. The form works only with its script,
    so there is no thank-you page to mark.
  - Not `download`: the site offers no downloads of its own (no Word, PDF or CSV; the UN's documents it links are
    the record, counted as a source opened, and the press page's logo files are not counted). So the banner never
    says it counts one (`data-measures="briefing_read source_opened donate_click report_sent"`).
- The site sets no content security policy of its own: the shared front door (Where MPs Stand's Caddy) sets every
  header, and would block the Google tag. So before the switch is turned on, this site's domain goes into the front
  door's `MEASURED_SITES` (docs/DEPLOY.md, "Measurement").
- A question never reaches Google: the address of the page a question was just asked on holds the question
  (`/?q=…`, until a written briefing takes its own address, `/b/<id>`; a search for sources alone keeps it), so the
  kit's `measure.js` (2.2.0) sends Google each page's address and the referrer cut to their path, without the query
  or fragment (the charity's `family/MEASUREMENT.md`, "What Google is sent"). The draft notice says so.

## 29. A page for each country in the record

On 22 November 2026 the owner decided that the site gives a page to each country in the UN's record, so that a
reader, or a search engine, can start from a country as well as from a question, a vote or a topic. The pages are
written on the server from the site's data, with no AI, no model call and no script needed to read them, and there is
no AI briefing for each country.

- Which places have a page: every current Member State (193); the two non-member observer States (the State of
  Palestine and the Holy See); the eight former Member States in `data_static/states.csv`, as an archive; and Kosovo,
  under a heading of its own, "Others named in the records", because it speaks in the Security Council's record.
  Kosovo's status line is "Not a member of the United Nations", as `states.csv` words it. Places the UN's record does
  not treat as speakers have no page: Taiwan, Hong Kong, Macao and Western Sahara. This follows the UN's own lists and
  record, as everything else on the site does (decisions 5 and 6), and implies no view on any place's status. It
  differs on purpose from Where Lives Stand, which gives pages to places the statistics publishers report separately.
- The index lists those four under "Places with no page of their own", each with one sentence of its UN status and a
  search of the records about it, sources only (no AI), and says the same as above (the owner's addition of
  22 November 2026). The sentences are the owner's: for Taiwan, "China's seat at the United Nations was held by the
  Republic of China until 25 October 1971 (General Assembly resolution 2758 (XXVI)). Taiwan has not spoken or voted
  in the United Nations' records since."; for Hong Kong and Macao, "A Special Administrative Region of China. It does
  not speak or vote separately in the United Nations' records."; for Western Sahara, "A Non-Self-Governing Territory
  on the United Nations' list. It is discussed in the records but does not speak or vote in them." The resolution is
  cited as the site already cites it (`wcs.reference.countries`), with its session, "2758 (XXVI)".
- Where the site names the Republic of China for a reader (the Taiwan entry, China's 1945 to 1971 section and status
  line, the glossary), it adds "whose government has been based in Taiwan since 1949", so that a reader who does not
  know the name sees what it refers to. It is a fact of where the government sits, and does not say that the two are
  the same thing or take a view on Taiwan's status (owner, 22 November 2026).
- China: as decision 5 has it, China's record to 25 October 1971 is the Republic of China's, labelled
  "China (Republic of China)". On China's page it is a section of its own, "China's seat, 1945 to 1971: the Republic
  of China", with that period's statements and recorded votes, newest first, in the same form as the rest of the
  page; the page's other lists begin on 26 October 1971. The counts of the last 10 years are unaffected, and the full
  list of China's votes marks each vote to that day. There is no page for Taiwan or the Republic of China, and
  nothing calls either a former Member State.
- Names and status are the UN's throughout (decision 6), and the wording is neutral (decision 7).
- No comparative voting statistics: no "voted with another country n% of the time", no agreement or alignment
  scores. A country's votes are counted and listed, and nothing more.
- Addresses: the index is `/countries.html` ("Countries in the record"), and each page is `/countries/<code>.html`,
  the ISO 3166 alpha-3 code in lower case (`/countries/ita.html`); a former Member State's page uses its code from
  `states.csv` (`/countries/sun.html`). As for the vote pages (decision 26), the canonical link gives that one
  address and the other forms are sent there for good (301): any case, no `.html`, a trailing slash. An unknown code
  is a 404.
- Each page holds, in this order: the UN's name as its title and heading ("Italy | Where Countries Stand"); its status
  in the UN's words (a Member State's date of admission only where the data holds one, which for today's members it
  does not yet, so none is given; "Non-member observer State of the United Nations since 29 November 2012";
  "Former Member State, 1945 to 1991." with the note and the successor from `states.csv`, linked; "Not a member of
  the United Nations."); its groups on today's date (a former State's on its last day), from `Countries.groups_on`
  and its labels, with the Security Council's elected terms as its meeting records since 1992 show them; a question
  about it, a plain form to the home page with the country named in the question, so that its statements are heard
  (decision 21), with "Sources only (no AI)" beside it; its 10 latest statements of its own in the Security Council
  and the General Debate (never one made on behalf of a group, decision 7); its recorded votes in the General
  Assembly (the counts over the last 10 years, its 20 latest votes, and a link to the full list), or the sentence
  that says it has no vote; the topic briefings whose current version cites a statement of its own; the statements
  published under the right of reply that speak for it; and "This country on Where Lives Stand", linked to
  `https://wherelivesstand.com/country/<ISO3>`, for the Member States, the State of Palestine and Kosovo only (not
  the Holy See, for which Where Lives Stand has no figures, nor the former States).
- The full list of a country's votes is a page of its own, `/countries/<code>/votes.html`, by session, rather than a
  filter on `/votes.html`: the votes index has no filters, a filter's query string would give one page many
  addresses for crawlers, and a page has one canonical address and a place in the sitemap. A State listed in every
  vote since 1946 has over 5,000 lines, about 1 MB, so each line is short: the vote, its date and how it voted.
- The names in a vote page's lists link to the country pages.
- Where linked: "Countries" joins the menu after Topics (Ask, Topics, Countries, About, Methodology, Glossary). The
  footer keeps the family glossary's six links, which leave no room; the home page's "The record" and the
  methodology page's "The record" link the index instead.
- Sitemap: `/sitemap-countries.xml`, in the sitemap index: the index, each country's page and each list of votes,
  dated by the newest statement or vote in it, and undated when there is none. The pages read the same files as the
  vote pages and follow them when the update writes new ones (their times and sizes), so there is nothing to build
  on the server.
- The charity's nightly check should add `/countries.html` and `/countries/ita.html` to this site's `crawlerPages`.


## 30. Votes in the Security Council, including vetoes

On 22 November 2026 the owner approved a new source: the Security Council's votes, with the drafts it did not adopt,
so that a reader can see how each member voted on a resolution, and which drafts were not adopted and why.

- The data: every resolution adopted, with each member's vote, from the UN Dag Hammarskjöld Library's Security
  Council voting data (UN Digital Library record 4055387; © United Nations, non-commercial use with attribution, as
  for the Assembly's). Its file is found from the record's MARC export, as the Assembly's is, and read again when the
  Library publishes a new version (version 7, 16 October 2026: resolution 1 to resolution 2829, 41,559 rows).
- Drafts not adopted are not in that data, so they are read from the Council's meeting records the site already holds
  (from 1992: the corpus to 2023, the UN's records since; `wcs.sources.vote_result`): what was put to the vote, each
  member's vote ("In favour: … Against: … Abstaining: …") and the President's announcement of the result, in the
  record's words. A draft that failed because a permanent member voted against and one that did not get nine votes
  are told apart by those words alone ("owing to the negative vote of a permanent member of the Council"; "having
  failed to obtain the required number of votes"). Amendments with a document of their own count as drafts.
  Procedural votes (to adjourn) and oral amendments have no document, so no page; an oral amendment the list of
  vetoes names is still checked.
- The check: each veto on the Library's list of vetoes (https://research.un.org/en/docs/sc/quick/veto) since the
  site's Council records begin must be found in them with the same permanent members against. The update job reports
  any that is not, beside the parser's checks. A listed veto whose vote a stored record does not give in full (a line
  lost from a PDF, a record recognised from a scan, a vote taken by letter in 2020) is read from the UN's PDF of the
  record, a few a run, each kept. Vetoes from before 1992 are given as the list gives them (the date, the draft, the
  meeting record, the agenda item and the permanent members voting against), and no member's vote is made up. A
  private meeting's veto, which the list attributes from no record, is shown with the list's own note.
- Storage: `data/parquet/council_votes.parquet`, beside the Assembly's votes, with a `body` field and one row per
  member per vote; a veto known only from the list has one row with no member.
- Addresses: each vote is `/votes/<symbol>.html` by decision 26's rule: a resolution by its symbol
  (`S/RES/2728(2024)` is `/votes/s-res-2728-2024.html`), a draft not adopted by its draft symbol (`S/2024/239` is
  `/votes/s-2024-239.html`). Every Assembly symbol begins "A/" and every Council one "S/", so no address can be both
  (a test checks it). Where the list of vetoes gives a meeting rather than a draft (proposals made orally in 1946),
  the meeting's symbol is used, and where it lists one draft more than once (votes on its parts), the second and
  later add "-2", "-3" to the address and "vote 2 of 3" to the name. The index is `/security-council-votes.html`
  ("Votes in the Security Council"), and each year's votes `/security-council-votes/2024.html`. Other forms of an
  address are sent to it for good (301), and unknown ones are 404s, as for the Assembly's votes. The pages are in the
  sitemap index as `/sitemap-council-votes.xml`.
- Each vote's page, written on the server with no AI: the date, the meeting record, the draft, the agenda item and the
  subjects; the result in the record's words where the site reads it from the record (for a resolution, from the
  voting data: "Adopted as resolution 2728 (2024): 14 votes in favour, none against and 1 abstention"), and the
  totals; each member under "In favour", "Against", "Abstaining" or "Did not participate in the voting" (the
  records' own words, and the voting data's notes, such as "USSR was not represented", shown as written), the
  permanent members marked "(permanent member)" in words, each linked to its country page. For a vetoed draft, the
  permanent members voting against, and one plain paragraph on Article 27 of the Charter, which ends "This is
  commonly called a veto." The site's own voice never says a draft was blocked or killed.
- Where linked: the menu already takes two lines on a phone, so it is unchanged. The home page's and the methodology
  page's "The record", the Assembly's votes index (whose title and heading stay its own) and the country pages link
  the index.
- Country pages (decision 29): for each country that has sat on the Council, a section "Votes in the Security
  Council": its terms (from the voting data, which replaces the terms worked out from the meeting records since 1992
  wherever it is loaded), the counts over its last 10 years on the Council, its 20 most recent Council votes, the
  drafts not adopted that it voted against (for a permanent member, "Drafts not adopted owing to its negative vote",
  from 1946), and a full list, `/countries/<code>/security-council-votes.html`, by year. Counts and lists only, as
  decision 29 has it.
- Briefings: a Council vote is a source as an Assembly vote is (`wcs.votes`, `wcs.rag.sources`), found by its
  description, agenda item and subjects (a veto also by "veto" and "vetoed"), when a question's bodies include the
  Security Council (half as many as the Assembly's when both are searched). Its chip says "Vote, Security Council"
  and the date: the Council's records do not call its votes recorded votes.

- **Only a trusted reading names members** (22 November 2026, after the first run on the server put three wrong
  permanent members on live pages: S/2018/156, S/2003/980, S/2016/1026). The printed lists are read as whole names
  from the site's list of names, longest first, so "United Kingdom of Great Britain and Northern Ireland" and "Saint
  Vincent and the Grenadines" are one member each, a page number is dropped and the list ends where the President
  speaks on. How each member voted is stored only when every name matched a country, each list holds as many as the
  result announced, and for a draft on the list of vetoes the permanent members against are the list's. Otherwise
  the page gives the totals the record announces and says the meeting record has each member's vote. The permanent
  members whose negative vote defeated a draft are always the list of vetoes' when it names the draft.

## 31. The rest of the General Assembly's plenary record, with explanations of vote

On 22 November 2026 the owner approved a second new source: every plenary meeting record of the General Assembly
(`A/<session>/PV.<n>`), not only the General Debate's, including the emergency special sessions (`A/ES-10/PV.<n>`,
`A/ES-11/PV.<n>`) and the special sessions (`A/S-<n>/PV.<n>`), so that the Assembly's debates on its agenda items, and
what delegations say in explanation of their votes, can be read and cited.

- From the 49th session (September 1994). The parser reads that era's records well: on samples from 1994, 1995,
  1997, 2005, 2015 and 2024, an emergency special session of each kind and the first meeting of the 80th session (2025),
  it found the speakers in order with all the text (between 0.96 and 1.02 of the words). The 48th session's records
  (1993) print speakers' names and headings in capitals ("The PRESIDENT"), which the parser reads as speeches, and the
  47th's (1992) are scans from which it finds no speeches at all; earlier sessions are scans too
  ([VALIDATION.md](VALIDATION.md#the-general-assemblys-plenary-record)). Going earlier would need the parser taught
  those layouts, and would be the owner's choice (`[live] plenary_from_session`).
- Discovery and download through the same client as the Security Council's and the General Debate's records
  (`wcs.sources.undocs`): the Digital Library's catalogue, then the UN's document system for numbers the catalogue
  skipped and those after the last one known; the same cache, manifest (`manifest-ga.json`, shared with the General
  Debate), provisional records fetched again, missing numbers looked for again, and parser checks. The update looks at
  the session open now, the one before (records appear about a year late) and the emergency special sessions on
  every run; `wcs backfill-plenary` reads the rest, newest first, and can be stopped and started. It takes no update
  lock and leaves the index to the update; the two jobs can share one manifest, each saving only what it changed,
  under a lock.
- Storage: a source of its own, "ga", beside "gd", so that briefings, filters and labels tell a plenary statement
  from a General Debate one. Every speaker but the President is kept (the President's words are procedure, read for
  the votes and the calls for explanations); a statement on behalf of a group is the group's (decision 7). Each is
  labelled "General Assembly, 80th session, 45th plenary meeting", with its agenda item as the record prints it
  ("Agenda item 69: Promotion and protection of human rights"). The question box reads "the General Assembly" as both
  its General Debate and its other plenary meetings, and "the General Debate" as that alone; the filters call the new
  body "General Assembly plenary meetings".
- Explanations of vote: a statement is one when the President has called for explanations of vote before or after
  the voting. It is linked to the recorded votes it explains only where that is certain: at the same meeting and
  agenda item, the resolution or draft it names, or, if it names none, the one vote taken in its round of voting
  (the President's announcement of the result names the resolution, "(resolution 79/81)"). Otherwise it is not
  linked, and the update and backfill count how many were placed and how many were not. An explanation of position,
  on a decision taken without a vote, is kept as such and linked to nothing. A vote's page (decision 26) lists the
  explanations linked to it, "Explanations of vote": each speaking country or group, before or after the vote, its
  first words, the whole explanation behind a "The whole explanation" disclosure, and a link to the record. The link
  is by the resolution's symbol, because the voting data sometimes gives the meeting before the one where the vote
  was taken (A/RES/79/81: "A/79/PV.45", voted at A/79/PV.46).
- Country pages (decision 29): plenary statements join the latest statements with their label, and a section "Its
  explanations of vote" lists the 10 most recent linked to a vote with a page, each linked to it; a statement made on
  behalf of a group is not listed as its speaker's country's.

## 32. Source excerpts, built and switched off

Most of a briefing's cost is what the model reads: about 75,000 tokens of sources a question, because each of its 24
statements is sent whole, while the search matched one passage of about 250 words in each
([EVALUATION.md](EVALUATION.md#the-first-baseline-on-the-real-archive-19-november-2026), which names sending only
the relevant part of each long statement as the first improvement to try). It is built (30 November 2026) and off,
so the site is what it was until a test run shows that briefings written from excerpts are as good:

- The switch is `[answer] source_excerpt_words` in `config/settings.toml`, 0: every statement is sent whole. With a
  number of words (900 is the first to be tried), a statement longer than that is sent as an excerpt of at most that
  many words, and a statement at or under it is sent whole. Votes are always sent whole. It applies wherever a
  briefing is written: a reader's question, a topic briefing and a test run.
- An excerpt is the passage the search matched and the text before and after it in the same statement, as one
  unbroken run in the statement's own order. It starts as the citable blocks the matched passage lies in (a block is
  a paragraph, or a few sentences of a long one), and grows by one block at a time, the next after and the next
  before in turn, until the next would take it over the limit or the statement ends. It is never less than the
  matched passage.
- Why neighbours, and not the two or three best passages: the search keeps one best passage for each statement and
  does not reliably give a second (search by meaning notes only the nearest, and search by words keeps no score for
  the others). One unbroken run also needs no mark where text was left out, and reads as the speaker said it.
- The text is the record's, word for word: the excerpt's blocks are the very blocks the whole statement would have
  been sent as, with nothing added and no ellipsis. If the matched passage cannot be found in the statement's text
  (the index is behind the store), the statement is sent whole, never a guess at which part.
- An excerpt says it is one. Its title, which the model reads, ends "an excerpt of a longer statement: the passage
  the search matched and the text around it, 880 of the statement's 3,412 words; the rest is not given here". Its
  address is still the whole statement's. The source's card keeps the whole text for the reader, and gains
  `excerpted` (the words sent, and the statement's).
- The checks read what the model was given, as they always have: a citation is looked up, and a quotation looked for
  word for word, in the blocks sent (and the title). Words from a part of the statement that was not sent are marked
  as not found, though the statement has them.
- Off, nothing is different: the same sources, the same documents sent to the model and the same cards, byte for
  byte, and the configuration's id is the one it was (`1ddd72a40c8c`). The setting is part of the configuration only
  while it is on, so a test run with excerpts is filed under an id of its own.
- It stays off until a run of the test set with excerpts on
  ([EVALUATION.md](EVALUATION.md#trying-source-excerpts)) has been compared with the baseline of 30 November 2026:
  configuration `1ddd72a40c8c`, 55 questions, a grounded ratio of 0.763, $0.135 a question and a median of 3.2
  seconds to the first word. The owner turns it on only if the briefings are as good or better.
- Before it is turned on for readers, the methodology page's "What the model is given" is to say that a long
  statement is given in part, and the pages are to say so beside such a source (from `excerpted`). Neither is done
  yet: the pages and their scripts are untouched, so that, off, nothing a reader loads has changed. A briefing in
  the answer cache from before the switch is served until the data changes, or for a week.

## 33. The question box, as on Where MPs Stand

The three briefing sites share everything after a question is asked (the wait, the checking line, the briefing, its
chips and the record beside it: the family kit), but each had built its question box differently. On 1 December 2026
the owner approved bringing this site's, and Where Councils Stand's, into line with Where MPs Stand's. On the home
page, and above a briefing:

- The box is one wide line across the page, with no panel around it and no visible label (its label, "Your
  question", is for screen readers). It grows with the question, to four lines, as before. Its placeholder is "Ask a
  question about what countries have said or how they have voted at the UN", in the form of Where MPs Stand's ("Ask
  a question about what Parliament has said or done"); "how they have voted" because statements and votes are all
  the record holds. On a phone the placeholder runs to three lines, and the box is that tall until something is
  typed.
- One button, "Ask", beside the box. Enter asks, and Shift+Enter starts a new line, as before. (Superseded on
  6 December 2026: the owner added "Clear" beside "Ask", decision 54.)
- What to show is three choices under the box, in a fieldset whose legend is "What to show": "Executive summary
  (AI)", the default; "Detailed briefing (AI, longer)"; and "Sources only (no AI)". They replace the two buttons
  ("Prepare briefing" and "Sources only (no AI)") and the two radio buttons ("Summary" and "Comprehensive").
  Sources only is still an equal choice beside the box (decision 25, and the family's `BRIEFINGS.md`). With it chosen
  the button says "Find". On a phone the bracketed notes are not shown, as on Where MPs Stand, so that the choices
  sit two to a row; a screen reader still reads them.
- The second choice is "Detailed briefing", not Where MPs Stand's "Chronological briefing". A Comprehensive briefing
  here is not in date order: it gives the positions group by group, as a Summary does, with more examples, and adds
  one short section on how positions changed over time, the votes, and the main points of agreement and contention
  (decision 14; `MODE_INSTRUCTIONS` in `wcs.rag.prompts`, which itself calls it "a detailed briefing"). "Summary" is
  "Executive summary", as on Where MPs Stand, and as the briefing's own opening is described to the model.
- Nothing the server is sent has changed. "Executive summary" sends `mode: "summary"`, "Detailed briefing" sends
  `mode: "comprehensive"`, and "Sources only" sends `sources_only: true` with `mode: "summary"`, which is what the
  "Sources only (no AI)" button sent beside "Summary". Addresses are as they were: `?q=`, `&mode=comprehensive` and
  `&sources=1`, and an old address with both `mode=comprehensive` and `sources=1` still sends both. Two things follow
  from the choice now being one of three: Enter asks for whichever is chosen (it could only ask for a briefing), and
  the sources for a Comprehensive briefing (40, not 24) can no longer be asked for without the briefing, except by
  such an address.
- Asked with nothing typed, the box says "Type a question first." under itself, in a status line a screen reader
  announces, and focus goes to the box. Readers without scripts get the browser's own message.
- The choice is not kept between visits. Where MPs Stand keeps it in the reader's browser; here that would be
  something new kept there, which the privacy notice would have to say, and it was not asked for. The site has no
  reader's settings, so it has no "Settings" link.
- With no model configured there is nothing to choose between: the choices are not shown and the button says "Find
  sources", as it did.
- The panel that shows the checking (decision 25, B4) now comes straight after the box, on the grey of a panel as on
  Where MPs Stand, with the family's line ("Briefings are written by AI from the UN's records only, and every
  citation is checked.") under its heading. The disclosure "How the briefings are checked" (decision 17) is at the
  panel's foot, above the link to the methodology page, where Where MPs Stand has it. Its five points are all on the
  methodology page ("AI briefings"), but the family's glossary asks each home page for the disclosure as well as the
  line, so it stays. One link to the methodology page follows it, where there were two (the disclosure's own, and
  the panel's to "How it is checked"): the panel's words, "How every briefing is checked, on the methodology page",
  to the whole of that page's "AI briefings", which holds all five points. The panel's heading and everything after
  the panel are unchanged.
- Without scripts the page shows the same box, button, choices and panel, and the same sentence saying that
  briefings need JavaScript, in the same place under the box.
- A country's page keeps its own question box as it was (decision 29): a plain form to the home page that works
  without a script, with the two buttons "Prepare briefing" and "Sources only (no AI)". Three choices there would
  need a script or a new kind of address, which is for the owner to decide. (On 4 December 2026 the owner decided
  that it has the three choices too: decision 41.)
- `scripts/a11y.mjs` checks the box with the choices shown, at 1280, 390 and 360 pixels, light and dark: axe, the
  size of each control (at least 24 by 24 pixels; each choice is 44 pixels tall), that nothing overlaps or runs off
  the side, the hint, and that each choice sends the request above.

## 34. The family's header, and a menu of four

On 1 December 2026 the owner asked for the menu bars of the six Where They Stand sites to be standardised: the same
style, names in line without forcing them, one line on a standard phone (390 pixels wide) where possible, and
Methodology no longer in the header. The owner approved this site's menu: Ask, Topics, Countries, About. The shared
style is in the family kit from 2.4.0 (`wts-masthead`, `wts-nav`, `wts-phase`), and the rule is the family
glossary's "Header links": at most five, the site's main tasks first and About last, with Methodology, Glossary and
Corrections in the footer or on the About page.

- The menu is Ask, Topics, Countries, About, on every page, including those the server writes (the vote, topic and
  country pages) and the "page not found" page: the header is written once, in `web/partials/header.html`. This
  replaces the menus of decisions 23, 27 and 29 (Ask, Topics, Countries, About, Methodology, Glossary).
- Methodology stays where decision 23 put it besides the menu: second in every page's footer, and linked from
  About's "Methodology" section. The home page's panel on checking links it too.
- Glossary is linked from About ("More about the site"), as the glossary's "Footer links" asks of pages the footer
  has no room for, and from "If you're named". The footer keeps the family's six links, unchanged.
- The header takes the kit's classes, and the site's own rules for the band, the name, the menu, the phone layout
  and the alpha notice are removed from `styles.css`, so the kit decides them: the name at 28px (24px on a phone),
  the menu at 17px (16px on a phone) with the current page in bold with a thicker underline, and the alpha notice
  as a grey strip under the band. The site keeps its mark on its white tile, its cloth (`--wts-band`), the edge
  round the endorsement's spine, and one rule of its own: no link in the menu is narrower than 24 pixels ("Ask" is
  23.7 pixels wide at the phone's size).
- On a phone the menu is one line under the name, at 390 and at 360 pixels wide; it took two lines before. On a
  computer it is on the right of the band. `scripts/a11y.mjs` checks, at 1280, 390 and 360 pixels, light and dark,
  that the menu is these four links on one line, each at least 24 by 24 pixels, none off the side.
- The site's name in the header is now the link itself, not a paragraph holding a link; the mark beside it is
  still decoration, not a link.
- **Votes in the menu** (the owner, 4 December 2026, answering the UX audit of decision 41): "add it if it fits on
  one line at 360px". It fits, so the menu is Ask, Topics, Countries, Votes, About, the owner's own change to the
  menu approved above. Measured with Playwright in Chromium, light and dark, at the kit's sizes (16px on a phone): at
  360 pixels the five links end 72 pixels short of the column's right edge (the menu's last link ends at 257 of 329
  pixels, with the browser's 15-pixel scroll bar taken), and at 390 pixels 86 short; each link is at least 24 by 44
  pixels. The rest of the choices here are the maintainer's: "Votes" links `/votes.html`, the General Assembly's
  index, which keeps its address and title, so that no address changes; that index and the Security Council's
  (`/security-council-votes.html`) each open with a line of two links between them, the page's own marked; and every
  vote page of either body marks "Votes" in the menu, as a country's page marks "Countries". `scripts/a11y.mjs` now
  expects the five links on one line at 1280, 390 and 360 pixels.

## 35. The family's words

On 1 December 2026 the owner reviewed where the wording of the six Where They Stand sites had drifted apart and
agreed to bring them into line with the family glossary as revised that day (`family/GLOSSARY.md` in the charity's
repository). Where this site's text and the glossary disagreed, the site changed. Nothing the site does has changed,
and its address, phase (Alpha) and promises are as they were, except the reply time on the Accessibility page.

- The alpha notice is the tag, a space, "This site is new and still being tested." and the link "Report a problem"
  to the report form (`/corrections.html#report`). It said "This is a new service and is still being tested. Please
  report anything wrong.", with no space after the tag.
- The skip link is "Skip to main content"; the menu is labelled "Main" and the footer's links "About this site" for
  screen readers.
- The footer carries the short form, "Independent. Not affiliated with the United Nations.", then the sentence on
  translations (this site's own), then "The code is under AGPL-3.0 and the briefings under CC BY-NC 4.0. Quotations
  from the UN's records are © United Nations." Briefings stay CC BY-NC 4.0, not the family's CC BY 4.0, because the
  UN's terms for its documents are non-commercial. The full independence line ("... not affiliated with or endorsed
  by the United Nations, and it does not use the UN's name or emblem.") is on the About page, which did not have it,
  and stays on the Press and Terms pages.
- Pages reached from the footer are named for their link: "Corrections" (was "Corrections and problems"), "About"
  (the heading was "About Where Countries Stand") and "Privacy" (the heading was "Privacy notice").
- The report form has the glossary's words: the legend "What is wrong?", the choices "An error", "An unfair
  description", "A statement in your own words", "Remove a private person's details" and "Something else", the
  buttons "Send report" and "Send statement", "Sending…", and the thank-you "Thank you. We have your report." A
  report that cannot be sent says "The report could not be sent. Please try again, or email
  admin@wherecountriesstand.com.", without the server's status number. What each choice sends (`error`, `unfair`,
  `statement`, `takedown`, `other`) is unchanged.
- The log is headed "Corrections log" (was "Withdrawn briefings"), with a sentence saying what it lists: briefings
  that have been withdrawn, and corrections made after a report, which `/api/corrections` has given since decision
  16. Empty, it says "None so far."
- The Corrections page and "If you're named" say, after the response times, "Anything that may be unlawful or
  harmful is dealt with sooner, and requests to remove a private person's details come first."
- The Accessibility page gives the family's response times, "We reply within 5 working days, and decide within 20
  working days.", where it said "We aim to reply within 10 working days."
- About has a section "Running the site" with the glossary's paragraph, which adds "once it is registered, the
  charity will run it"; the Terms and Press pages add the same clause. "In the family" keeps the sister sites.
- The privacy notice opens "This site uses no cookies, advertising or tracking, and needs no account.", and its
  section on statements is headed "Statements in your own words", not "Statements under the right of reply". The
  version kept for when measurement is turned on (decision 28) takes the two headings and keeps its own opening,
  which says what would be true then.
- The "page not found" page says "There is no page at this address. It may have been mistyped, or the page may have
  moved.", links the three main tasks (ask, topics, countries), then "If a link on this site brought you here,
  please tell us."
- "Briefings are written by AI", not "by an AI model", on the Corrections and Methodology pages.
- Pages that need a script say "... needs JavaScript, which is off or blocked in this browser."
- The Status page's "Spending limits" says "The sites are paid for by the founder and by donations", with a link to
  the charity's Donate page. The site has never had a donations policy.

Left for the owner, as the glossary does not decide them: who is "not liable" in the Terms ("Where Countries Stand
is not liable ...": a site is not a legal person); the home page's title and description, which differ in form from
the other sites' and from the hub's sentence for this site; and the About page's link "Press and contact", which is
that page's name here and "Press" on other sites.

## 36. The family kit 2.5.0

On 1 December 2026 the owner agreed to bring the six Where They Stand sites into line wherever they had drifted apart.
The family kit 2.5.0 holds the parts each site had built for itself, and this site now uses them and has deleted its
own: about 240 lines of `styles.css` (640 lines before, 401 after) and the hand-written markup they styled.
Where the kit's value differed from the site's, the kit's is used; the site keeps its cloth, its content, and the
parts only it has (the home page's layout, the briefing's named areas, the record pages, the report form's layout).

- Every page, including those the server writes (vote, topic and country pages, the "page not found" page and the
  measurement version of the privacy notice), has `<body class="wts-base wts-headings wts-cloth--countries">`. The
  kit's base sets the page as a column with the footer at its foot, the text, the headings, the lists, the links and
  the focus ring, and reserves the scrollbar's space (`scrollbar-gutter: stable`), which the site did not.
- The column is the kit's (`wts-wrap`, 72rem). The gutter is the kit's: 16px on a phone and 48px on a computer, where
  it was 35px at 1280 pixels. Running text is held to the kit's 46rem (`--wts-reading`, which replaces `--column`
  and `--measure`). Body text is 17px on a phone and 18px on a computer (it was 18px on both); a page's first
  paragraph is the kit's `wts-lede`.
- Links, buttons, the radio accent and the focus ring take the cloth's text colour from `wts-cloth--countries`; the
  site's own `--link`, `--cloth` and `--warning` are gone, and warnings use the kit's `--wts-warn`.
- The skip link is the kit's `wts-skip` and hidden text `wts-visually-hidden`.
- The header's mark is the kit's new tile for this site (cream seats and a gilt table on the site's blue, in a gilt
  frame), in its dark version on the dark band, in place of the horseshoe on a white tile; `web/site/icon.svg` is
  the tile, which the Press page offers as the logo. The mark is now a link home, as on the other sites (hidden from
  screen readers and the keyboard, since the name beside it is the same link). This replaces the last point of
  decision 34. A saved briefing's share card draws the kit's icon, so it now shows the
  tile too; `CARD_VERSION` is raised so that cards already drawn are drawn again.
- The footer is the kit's: the shelf, then `footer.html`, with the links labelled "About this site" at 15px (they
  were 16px to 18px), no longer marking the current page in bold, and the kit's line on independence ("Independent.
  Not affiliated with the United Nations, and does not use the UN's name or emblem.") followed by the site's own
  notices on translations and licences, kept in `web/partials/notices.html` and put into the kit's slot as the page
  is served. This replaces decision 35's footer line.
- Buttons are the kit's `wts-button`: 44px tall, filled with the link colour, so in dark mode a light button with
  dark words. Fields are `wts-field` (44px, edged in muted ink), with `wts-label`, `wts-hint` and `wts-choice` on the
  report form; notes and panels are `wts-note` and `wts-panel`.
- The question box on the home page and on a country's page is the kit's `wts-ask` (the kit's is this site's design
  from decision 33, which it keeps); the briefing's columns are `wts-briefing`, with the site's named areas kept for
  the question, the filters and the wait; the sources are the kit's `wts-source` cards; a judgemental word is
  `wts-loaded`, as before in look.
- The head takes the kit's web manifest, two font preloads, `og:site_name`, `og:locale`, `twitter:card` and its
  publisher block (`publisher.html`, on every page), which replaces the home page's hand-written JSON-LD.
- Two faults in the kit are worked round in `styles.css`, each marked, to be deleted when the kit is fixed: the base
  puts a margin above every list item after the first, even in a list with a class that lays out its own items,
  which put the proof's second and third steps and the filters' chips out of line; and in forced colours the
  kit's source cards lose their grey with no edge in its place.
- On 2 December 2026 the site moved to kit 2.5.1, which keeps the list rule to plain lists, and both work-rounds are
  deleted (the source cards' edge was in the kit's `briefing.css` already); only the record's link and "How it was
  checked", now at least 24px tall, move on screen.

## 37. The owner's decisions on the family's words

On 2 December 2026 the owner settled the points the family's glossary had left open (the charity's
`family/GLOSSARY.md`, the rows named below; the owner, 2 December 2026), including the three this site had left for
the owner at the end of decision 35. The site moved to kit 2.5.2 in the same change.

- "Home page title": the home page's title was already the glossary's line, "Where Countries Stand: what countries
  have said and how they have voted at the UN"; its link preview's title (`og:title`) now says the same, where it
  was the name alone. A shared question's or saved briefing's page still replaces it with its own title.
- "Liability, in the Terms": the Terms say "To the extent the law allows, Where They Stand is not liable for any
  loss arising from use of, or reliance on, the site or its briefings.", where they named Where Countries Stand.
- "The press page": the page, its title and the About page's link to it are "Press", where they were "Press and
  contact". Its address is unchanged.
- "The legal basis, on the privacy page": both versions of the privacy notice now name what the site keeps to run
  itself on the basis of legitimate interests (saved questions and briefings, the notes on each briefing, problem
  reports, statements and the email addresses given with them, visitor codes, backups and server error logs); the
  measurement version already said that measurement is on the basis of consent, and is unchanged there.
- Already as the glossary has it, and unchanged: "Impartiality" (the Methodology page's heading, `#impartiality`),
  "The About page's opening" (a `wts-lede` paragraph before the first section), "The mark in the header" (a link
  home since decision 36), "Menu groups" (the menu has no groups) and "The kinds of briefing" (the question box's
  three choices).

## 38. The privacy notices after the owner's privacy audit

The owner had the family's privacy notices audited and asked for the changes to be made now (the owner,
2 December 2026). Both versions of the notice (`web/site/privacy.html`, and `web/partials/privacy-measurement.html`
for when measurement is on) changed alike, and are dated 2 December 2026.

- "Your rights" names the right to ask for information to be restricted, and gives the right to object to what rests
  on legitimate interests a paragraph of its own; the measurement version adds that withdrawing consent does not
  affect measurement made before. A new section, "Complaints", follows it: complain to us first at the site's
  address, acknowledged within 30 days, and then to the Information Commission (the ICO), named once, where the
  notice named the Information Commissioner's Office.
- A new section, "Outside the UK", after "Other organisations", names the safeguards for what Cloudflare and
  Anthropic handle in the United States, for the off-site backups at Backblaze in Amsterdam, and for email kept by
  Google, and says a copy can be asked for.
- "Other organisations" names the host (a virtual server rented from Hostkey, in a London data centre) where it said
  "the hosting provider", and says the site's email passes through Cloudflare's email routing to the charity's
  account at Google (Gmail). "Backups" says a copy of each nightly backup is kept off site by Backblaze, in
  Amsterdam, for up to two months.
- "Legal basis and how long it is kept" says that the UN publishes its statements and votes and the site shows them
  on the basis of legitimate interests, that statements are made in public by government representatives in their
  official role, and that a political opinion one reveals is one they made public themselves (UK GDPR Article
  9(2)(e)). "Information about people in the record" no longer says the records are "processed in the public
  interest".
- A statement's confirming address is deleted three months after the statement is withdrawn, declined or removed
  (wts-core's `forget_old_emails`). "Legal basis and how long it is kept" said "withdrawn or declined"; it now says
  the same as "Statements in your own words" and the "If you're named" page. The comment in `src/wcs/update.py`
  said the same and was corrected.
- Server error logs were "kept briefly". The notice now says what the server does: requests are not logged (the
  access log is off), and the error logs are limited in size, at most three files of 10 MB for each part of the site
  (`deploy/docker-compose.yml`) and 500 MB for the server's own log, with old entries overwritten as new ones come in.
- The corrections page listed every withdrawn briefing's question as asked. A question can itself hold someone's
  personal details, and listing it would repeat the harm. `wcs withdraw --hide-question` now keeps such a question
  off the page: the briefing is listed as "Question not shown", with its dates and the reason, and
  `/api/corrections` gives `null` for its question. The flag is kept in the site's first table of its own,
  `withdrawn_questions_hidden` (`src/wcs/state.py`, migration 1000, numbered clear of the package's as Where Councils
  Stand numbers its own); the question stays with the briefing, as every saved briefing's does. The notice says the
  question is left out in that case. docs/OPERATIONS.md says how.
- Tests: `tests/test_privacy.py` holds both versions to these words and to the code and compose file they describe;
  `tests/test_hide.py` covers the flag, and `tests/test_statements.py` that a removed statement's address goes too. Changed deliberately: no page but the privacy notice names Google while
  measurement is off, and it only for the site's email (`tests/test_measure.py`); no page carries a Gmail address,
  where no page could say "Gmail" (`tests/test_api.py`); and the import and deploy tests leave the site's new, empty
  table out where they compare the old tables.

## 39. A group's own voice, and the Soviet Union's seat (awaiting the owner's confirmation)

Made in the triage of the audit run of 2 December 2026 ([EVALUATION.md](EVALUATION.md#the-audit-run-of-2-december-2026-what-it-found-and-what-changed));
the owner is to confirm or change both.

- **A group's own voice.** Asked "What is the EU's line on Gaza?", the site sent 24 statements, of which two were
  made on behalf of the European Union and the rest were its members' own: a statement on a group's behalf counted
  as one country, held to the cap of two (the G77, the OIC and the NAM fared the same). Now, when a question
  restricts the speakers to a group that speaks as itself (the EU, the AU, the NAM, the OIC, the G77, the small
  island, least developed and landlocked developing States, and the UN regional groups), the group's own statements
  are searched for and take up to a quarter of the places (6 of 24), its best first, ahead of the turn-taking; the
  rest go to its members as before. A statement is the group's when it was made on the group's behalf (a statement
  for "the African Union Commission" is not); it is still attributed to the group, never to its speaker's country
  (decision 7). `GROUP_VOICES` and `select_evidence` in `src/wcs/rank/evidence.py`, and `Engine.search`.
- **The Soviet Union's seat.** The General Debate corpus files the Soviet Union's statements under the Russian
  Federation (RUS). A statement under RUS made before 24 December 1991, when the Russian Federation took up the
  seat, is the Soviet Union's (SUN): so it is named, grouped and found by a SUN filter, both when the corpus is
  imported and when a statement already in the index is read (`Countries.seat_holder`). The index's group lists for
  those statements are corrected only when the General Debate corpus is imported again.

## 40. Vetoes found by who cast them (awaiting the owner's confirmation)

Made after the confirming run of 2 December 2026 ([EVALUATION.md](EVALUATION.md#the-confirming-run-of-2-december-2026)).
"Why does America always protect Israel with its veto?" was answered with a draft of 2017 vetoed by China and
Russia, and "Has France ever used its veto on its own?" without France's vetoes, because a Council vote was found
only by the words of its agenda item and subjects. Now a question about vetoes ("veto", "vetoes", "vetoed") that
names a country also finds the drafts that country vetoed (`vetoed_by`, decision 30), up to six, those on the
question's subject first and then the latest, over the whole record when the question gives no dates (the list of
vetoes is short and goes back to 1946; "ever" and "always" ask for all of it), and within its dates when it gives
them. They come first among the votes, after a vote the question names by its symbol. `VoteFinder.vetoes` in
`src/wcs/votes.py`, and `Pipeline.find`.

## 41. After the UX audit of December 2026

Made 3 December 2026, after an outside review of the site's pages (a UX audit of the six sites of the family, read
against the family's glossary). Each change is what a reader sees; the record itself is not changed, and quotations
stay as the UN's records have them. The changes in this first list were the maintainer's, and await the owner's
confirmation. The owner answered the questions the audit left open on 4 December 2026 ("The owner's answers", below).

- **Reading the UN's PDFs** (`sources/pdftext.py`, `sources/verbatim.py`, parser version 4): pieces of two lines
  that the PDF interleaves are read top to bottom; a hyphen at a line's end is kept or dropped by what the same
  record writes elsewhere; no space is put inside a word whose letters are set a little apart, or before a closing
  bracket ("S/2026/431 )"). Records read by the site's own parser are read again at the next update (VALIDATION.md,
  "Words and lines").
- **A group's statement** is the group the speaker speaks for, not one whose statement they align with (the Baltic
  States, not the European Union) (`sources/speech.py`). The Security Council corpus's statements need
  `wcs ingest-sc` again for this.
- **Security Council drafts**: a symbol the record breaks across a line or misreads ("S/2014/9l6") is mended; a
  draft not adopted says what it was about, on the lists and the country pages; two permanent members voting
  against are "China and the Russian Federation".
- **The checks**: a sentence saying what kind of text a source is ("The text is as prepared for delivery, not the
  official record.") is not marked as having no source.
- **The reading of a question** is never shown as an order ("Finding statements ..."), and a topic's page does not
  show it.
- **A saved briefing's page** (`/b/<id>`) shows the briefing first, under its title as the page's heading, then
  the question box, as Where MPs Stand and Where Councils Stand do; a topic's briefing is labelled with its topic
  and offers no question to Where MPs Stand, as on the topic's page (decision 27); its description is the site's
  own words with the date, never the question (decision 7).
- **Explanations of vote** give each country's own vote beside its name ("China (abstained)"); a group's
  explanation has none.
- **A speaker's country** follows a comma where the country's name has its own brackets ("Mr. Schoof, for
  Netherlands (Kingdom of the)").
- **Smaller changes**: no full stop after the banner's "Report a problem"; the If you're named page says country
  pages show statements, and links the charity's corrections page; the General Debate corpus's byte order mark is
  dropped (`wcs ingest-gd` again for texts already read); China's seat note sits with the latest votes it is about;
  the home page's example asks about the 2025 General Debate, and says why the General Assembly's debates end about a
  year earlier; the press page lists the same five sources as the home page and says "Mark (SVG)"; the privacy
  notice's heading is "Legal basis", as the glossary has it; the accessibility statement claims 400% zoom, which
  `scripts/a11y.mjs` now checks at 320 pixels; the corrections log shows the owner's notes with curly apostrophes;
  the countries' index has a box to find a country, which also knows the other names in `data_static/aliases.csv`
  ("Turkey", "North Korea"), shown by its script (`countries.js`) and hidden without one.

Not changed, as the owner's decisions say otherwise or it was the owner's to decide (the items the owner answered on
4 December 2026 are under "The owner's answers", below):

- The examples and topics above the checking panel on the home page (decision 33: the panel "now comes straight
  after the box").
- The chip's hidden words ". Show the passage" (decision 25: an `aria-label` fails WCAG 2.5.3).
- A question in a saved briefing's title or description (decision 7).
- "4.20am UTC": the family's own documents write times this way (OPERATIONS.md).
- "and the and the" in the title of A/RES/79/135 is the UN Digital Library's voting record's own; the resolution's
  catalogue record is right.

### The owner's answers (4 December 2026)

What the owner decided is set down here as the owner said it. Where the brief for the work added conditions, they
are given as the brief's, and how each was carried out is the maintainer's choice, and says so.

- **A country's full lists of votes made easier to use.** The owner: a country's full vote lists should be made easier
  to use. The brief: China's `/countries/chn/votes.html` and each `/countries/<code>/security-council-votes.html` keep
  one canonical address (decision 29's reasons for one address still hold), with the newest few sessions or years
  open, the earlier ones in native `<details>` disclosures that work without scripts, and a list of sessions or
  decades at the top; paging by decade only if clearly better. The maintainer's choices: the newest three are open;
  the earlier ones are grouped under a heading for each decade, by the year of their newest vote; the list at the top
  gives every session (or year) by decade and links each disclosure, which carries the anchor the old headings had
  (`#session-80`, `#year-2024`), so links made before still work; a list of three or fewer has no list at the top; and
  each line no longer carries a class of its own, the list styling them. Measured on China's lists rebuilt from the
  live pages of 4 December 2026 (the live pages were 1,076,819 and 561,924 bytes, served gzipped as about 101 and 61
  KB): the Assembly's went from 1,068,255 bytes (100,738 gzipped) to 927,031 (97,298), and the Council's from 555,271
  (60,649) to 485,914 (59,976). Paging by decade would make each page smaller still, but it would give each list about
  nine addresses, each to be titled, put in the sitemap and kept, and a reader could no longer search the whole list
  on one page; what a reader waits for is the gzipped size, under 100 KB, and a browser lays out only the open part.
  So the disclosures were used. `src/wcs/api/country_pages.py` (`disclosed`), DESIGN.md, "Country pages".
- **The three choices in a country's question box.** The owner: country pages get the three-choice question box,
  "Executive summary (AI)", "Detailed briefing (AI, longer)" and "Sources only (no AI)", as the home page has it (the
  family glossary's words). This answers decision 33's open point ("Three choices there would need a script or a new
  kind of address"). The maintainer's choice of how: the form stays a plain GET form to `/` with no script, as before,
  the choices being the home page's radio buttons (`kind`); the server sends such a request on at once (303) to the
  address the home page's own box gives the same question (`?q=…`, with `&mode=comprehensive` or `&sources=1`), so
  that a briefing still has one address however it was asked for, and the home page's script reads it as it reads a
  shared address. The home page itself needs its script to show a briefing, as it always has. The button says "Ask"
  whichever is chosen, having no script to change it; with no model configured the form keeps its one "Find sources"
  button, as the home page shows no choices then. `asked_address` in `src/wcs/api/app.py`.
- **"UK", "USA" and "US" as other names.** The owner: add "UK", "USA" and "US" as aliases. The brief: in
  `data_static/aliases.csv`, with other everyday names the filter misses that are obviously safe, and with care that
  "US" never matches "us" in a reader's question, as the question reader uses the same list. The maintainer's choices:
  the file has a third column, `match`, and an abbreviation marked `as written` ("UK", "USA", "US", and also "UAE" and
  "DRC") is found only as written, in capitals, as a word of its own: never "us" or "Us", whatever else the question
  says. It is never among the labels matched in lower case, which is how every other name is matched, so the parsers
  of the records cannot take "us" for the United States either. "DR Congo", "Bosnia" and "East Timor" are added as
  ordinary names. "United States", "Britain" and "Great Britain" were there already. "America" stays the question
  reader's own rule (not "Latin America" or "the Americas") and is not in the filter. Tests show "us" in a question
  picks out no country and "US" the United States. `Countries.written_in` in `src/wcs/reference/countries.py`.
- **The test briefings in the corrections log.** The owner: remove the two pre-launch test entries from the
  corrections log (`Oui21_f1K64` and `LyXDCGtb-9Y`, withdrawn on 18 November 2026 with the reason "Written as a test
  during a pre-launch check; not a reader's question."). The brief: in a way that takes effect on deploy, with no step
  on the server, their addresses still saying they were withdrawn. The maintainer's choice: a list of withdrawn
  briefings left off the log, each with its reason, in `config/corrections.toml`, which `/api/corrections` (from which
  the corrections page writes its log) reads when the site starts. `wcs withdraw --hide-question`
  (`withdrawn_questions_hidden`) was not used: it hides only a briefing's question, not its entry, and is set on the
  server.
- **Not done, as the owner declined them:** colons in place of dashes in the AI briefings' section labels, and a
  separate label "Briefing written by AI" above the check strip.
- **Votes in the menu.** The owner chose "add it if it fits on one line at 360px". It fits, and the menu is Ask,
  Topics, Countries, Votes, About; the measurements and the maintainer's choices are in decision 34.
- **Addresses keep `.html`.** The owner decided, after the advantages and drawbacks were put to them, that there is no
  move to addresses without `.html`: the `.html` addresses stay the canonical ones, and the other forms are still sent
  to them. The `.html` addresses of decisions 26, 29 and 30 had followed the site's original layout, and were not the
  owner's choice until now.
  (The owner reversed this on 5 December 2026: decision 46.)
- **No question to Where MPs Stand from a topic.** The owner decided, after the advantages and drawbacks were put to
  them, that topic pages and topic briefings carry no "Ask the same question on Where MPs Stand" link, as decision 27
  has it.

## 42. Family kit 2.6.0

Kit 2.6.0 (3 December 2026) gives the footer's shelf a third group, "Games", holding Understudy: Lumaya, which the
shelf had drawn under "International"; the family glossary names three shelves (United Kingdom; International;
Games). CI's kit job names 2.6.0.

## 43. Family kit 2.6.1 (the owner, 4 December 2026)

After a check of how soon each family site shows its first words on a slow phone connection, the owner asked for
the fixes. Kit 2.6.1 makes Source Serif 4 its 20pt cut, the font at one optical size, so the file every page preloads
is 49 KB, not 122 KB, and headings no longer wait for it. CI's kit job names 2.6.1.

## 44. Family kit 2.7.0 (the owner, 4 December 2026)

After Google's PageSpeed Insights found the home page's Speed Index late (3.6 seconds, when its first words showed at
0.9), the owner asked for the fix. The page first showed in the reader's own sans-serif, which sets text wider than
the kit's Source Sans 3, so when the kit's font arrived the opening paragraph went from four lines to three and
everything under it moved up 28 pixels. Kit 2.7.0 gives each font stand-ins sized to it, so the page keeps its lines
when the fonts arrive. It also puts the kit's three stylesheets into one, `/family/kit.css`, which every page links
(the kit's head does), so the home page and the record pages no longer link `briefing.css` themselves. CI's kit job
names 2.7.0.

## 45. Beta, not Alpha (the owner, 5 December 2026)

The owner: every Where They Stand site goes to Beta, with the same banner. The phase banner is what Where MPs Stand
shows: the tag "Beta", a space, "This site is still being improved." and the link "Report a problem" to this site's
report form (`/corrections#report`). Every place the site said it was in alpha now says beta: the banner and its
label for screen readers ("Beta notice"), the README, `docs/DESIGN.md` and the test that pins the banner, which now
also checks that no page says "Alpha". This replaces the alpha notice's words in decision 35. The site's About,
Press and Glossary pages and its meta descriptions did not name the phase, so they had nothing to change; the
family glossary and the charity's `projects.json` (`"status": "alpha"` for this site) are in the charity's
repository, and change there.

## 46. Addresses without `.html` (the owner, 5 December 2026)

The owner reversed the choice recorded in decision 41 ("Addresses keep `.html`"): the address without `.html` is the
canonical one and is served with a 200 (`/about`, `/countries/afg`, `/topics/war-in-ukraine`,
`/countries/chn/votes`), and every `.html` address is sent to its form without it with one permanent redirect (301),
keeping the query; the browser keeps the part after `#`, so `/about.html#ai-briefings` lands on
`/about#ai-briefings`. The home page stays `/`. Every internal link, canonical link, `og:url`, breadcrumb, sitemap
entry, share card, API answer that gives a page's address (`topic.path` from `/api/briefings/<id>`, `page` from
`/api/statements`), the page scripts and the accessibility check use the new addresses. The press page's citation
form for a briefing, `https://wherecountriesstand.com/b/[code]`, had no `.html` and is unchanged. `docs/URLS.md`
lists every address.

The maintainer's choices:

- **Where.** The app serves every page and makes every redirect itself, so the change is in `src/wcs/api/app.py`
  (the site's own pages, and the indexes) and in each kind of record page's `path` and `moved`
  (`src/wcs/api/votes.py`, `council_votes.py`, `topic_pages.py`, `country_pages.py`, and `src/wcs/topics.py`). The
  front door (Caddy, in Where MPs Stand's repository) only passes requests on, and Cloudflare has no rule for
  addresses, so neither changes. `moved` already took a page's address in any case, without `.html` or with a
  trailing slash; it now gives the address without `.html`, so an old address, in whatever form, reaches its page in
  one step, never two. An address with `.html` that was never a page's is not found (404), and a page's file in
  `web/site/` is never served as it is.
- **Index pages.** `/votes`, `/topics`, `/countries` and `/security-council-votes` are the canonical forms, without a
  trailing slash, like every other address; `/topics/` and the others are sent to them, as before.
- **The family kit's footer.** The kit's `footer.html` is synced from the charity's `projects.json`, which still gives
  this site's footer links with `.html`, and is not edited here. The server writes any link to one of the site's own
  pages without `.html` as it puts the kit's pieces into a page (`OWN_HTML_LINK` in `app.py`), so no link on a page is
  redirected. Once `projects.json` gives the new addresses (its `pages`, `checkPage` and `crawlerPages` for this site)
  and the kit is synced again, the rewrite has nothing left to do.
- **The state database.** Statements beside a vote's page, and a vote's page hidden while a concern is decided, are
  filed under the page's address before this change, `/votes/<symbol>.html` (`vote_item` in `src/wcs/replies.py`),
  so that nothing filed before it is lost and no migration is needed. It is a name there, never shown as a link: the
  pages and the API give `/votes/<symbol>`. The report form, `/api/statements` and `wcs hide` take either form.
- **Tests.** `tests/test_addresses.py` builds a site with every kind of page and checks that each page in the
  sitemaps is served with a 200 at an address without `.html`, that its canonical link and `og:url` give that
  address, that the address with `.html` is sent there in one 301 with its query kept (and the address it is sent
  to answers 200), and that no link on any page has `.html`, is redirected or is not found. The tests of each kind
  of page check their own other forms.
- **After deploying.** Search engines learn the new addresses from the redirects and the sitemaps; resubmitting
  `/sitemap.xml` in Google Search Console (and Bing Webmaster Tools, if used) speeds that up. Links from the sister
  sites (Where Lives Stand links `/countries/<code>.html`) still work through the redirect, and can be changed there.

## 47. Make it obvious people can use and quote it (the owner, 5 December 2026)

The owner: "make it obvious that people can use and quote this, that's the point of the site." The licence stays as
it is (decision 8: briefings under CC BY-NC 4.0, because the UN's terms for its documents are non-commercial; the
owner may revisit that separately).

- The footer's licence sentence starts with "Quote it, share it, use it in your reporting: just say where it came
  from.", before "The code is under …" (`web/partials/notices.html`).
- The Press page opens, straight after its heading, with the owner's paragraph: "Use it. Quote it, cite it,
  screenshot it and share it, in print, on air or online, commercial newsroom or not. That's what it's for. Just say
  where it came from: credit Where Countries Stand and link to the page. The one thing the licence doesn't allow is
  selling the briefings, or republishing them whole for profit."
- The maintainer's changes elsewhere, to lead with the permission and stay accurate: the About page's "Licences"
  section is "Using and quoting the site" (its anchor, `#licences`, is kept for old links), opening with the
  permission and a link to how to cite; the Terms' short version and their section on reuse ("Using and quoting
  briefings", `#reuse`) open with the permission, then give the licence, and say that what it does not allow is
  selling the briefings, or republishing them, or large parts of them, for profit (quoting with credit being
  allowed wherever it is published); the Press page's note on the licence under "Citing the site", and the Press and
  Terms pages' descriptions, lead with quoting and sharing. Methodology mentions the licences only for the code, and
  is unchanged.

## 48. Kit 2.8.0 and the owner's new direction (the owner, 5 December 2026)

The owner's direction for the whole family: it should feel like a talented developer doing good work in their own
way, not like a government department, a think tank or a charity's template site. Playfulness is welcome, but the
accuracy of the data and the checking of sources never give way to it, and nothing makes fun of anyone named on the
site. The owner approved each of the following for every site; the family kit 2.8.0 (2.8.1 since, which changes
nothing here) and the family glossary have the shared parts.

- **Kit 2.8.1**, synced into `web/site/family/`; CI's kit job names 2.8.1.
- **The phase tag.** "Beta", small, beside the site's name in the header (the kit's `phase.html`), linking to the
  report form; a screen reader hears "Beta. This site is still being improved. Report a problem". The grey strip under
  the header is gone (it replaces the strip of decision 45). The report form's introduction starts "This site is
  still being improved."
- **Fewer grey boxes, bigger type.** The kit's panels have a book's spine down their edge instead of a grey ground,
  notes a rule above them, and headings are larger. The site's own grey box, the citation templates on Use it, is a
  rule and the record's serif instead.
- **The home page.** One display heading, the proof without its three numbered steps (the pair, then "Every
  quotation is checked word for word against the record before you see it." and "How it’s checked"), and beside the
  question box something live from the site's own data: the latest vote at the UN.
- **Use it.** The Press page is "Use it", at `/use-it`, opening with the owner's paragraph of decision 47; `/press`
  is sent there with a 301.
- **The small print.** Terms and Accessibility are one page, "The small print", at `/small-print`, with `#terms`
  (and `#reuse`, which old links name) and `#accessibility`, and a link to Status; `/terms` and `/accessibility` are
  sent to its sections with a 301. Nothing legally or factually needed was dropped: the licence and reuse terms, the
  liability line, the accessibility statement's known limitations and its record of testing.
- **The footer** is the kit's: About, Methodology, Use it, Corrections, Privacy, The small print, Status, Source
  code, then "Made by Rob Mitchell", linking to his note on the hub's About page.
- **About** is the site's own, with no shared headings: what it is for, what is particular to it, who makes it (with
  a link to Rob Mitchell's note), the charity, the sister sites and how the sites are paid for, on the hub.
- **The voice.** Warmer, plainer and more direct, on the pages a first-time visitor sees: the home page, About, Use
  it, the small print, the 404 page, the report form and the empty corrections log. The messages of the briefing flow itself
  (`src/wcs/messages.py`) are unchanged: the parity tests compare them with the goldens recorded before the move to
  wts-core, so rewording them is a change of its own. Figures,
  findings, the method's meaning, quotations and anything about real people are unchanged, and so are the exact
  sentences the family keeps the same on every site (independence, the charity's status, the response times, the
  liability line, the points on AI briefings).
- **The README** says what the site is, how it works, how to run and test it, and its licences, with a credit line.
- **The owner's lighter touches**, added the same day: the 404 page's own line, "This page
  is not on the agenda." (after the family's words until 6 December 2026, then in their place; the owner); the report form's thank-you, "Thank you. We have your report. Every report is read by a
  person, and spotting mistakes is how the record stays right." (true: reports are kept in the state database, the
  server's alert emails the maintainer when one arrives, and the maintainer reads each with `wcs reports show`;
  docs/OPERATIONS.md); a hello in every page's source (`web/partials/head.html`) and `/humans.txt`; and the tab's
  title while a briefing is written: "Searching the record…", "Writing…", then "✓ Briefing ready", each with
  "| Where Countries Stand", then the page's own title again.

The implementer's choices:

- **The display heading** is "Every country, on the record." The page's one `<h1>`, so a saved briefing's page
  still names the briefing there for screen readers (`app.js`), hidden from the eye once a briefing is shown.
  (Replaced on 6 December 2026: the question is the `<h1>` once a briefing is shown, decision 54.)
- **The latest vote** is the newest in the General Assembly's or the Security Council's voting data, the Council's
  when both voted on the same day, written into the page by the server (`latest_vote` in `src/wcs/api/app.py`,
  remembered for a minute), so it works without JavaScript: the body and date, the symbol and what it was on, linked
  to the vote's page, the result in the record's words, and a link to that body's list. A vote whose page is hidden
  while a concern is decided is passed over; with no votes read in, there is no strip. It uses the site's own words
  for results ("adopted by 157 votes to 8, with 7 abstentions"), not a tally such as "13–0–2", as the vote pages do.
- **Redirects.** Every form of an old address (`/press`, `/press.html`, `/press/`, `/press.html/`) goes to the new
  address in one 301, keeping the query; the Accessibility redirect names its section (`/small-print#accessibility`).
  A link that named its own section keeps it only where the redirect names none, which is how browsers work, so
  `/terms` goes to `/small-print` itself, whose first section is the terms, and `/terms#reuse` lands on `#reuse`
  (6 December 2026; at first it went to `#terms`, and an old link's section was lost).
- **The kit's footer** gives this site's addresses without `.html` since kit 2.8.0, so the server's rewrite of
  such links (`OWN_HTML_LINK`, decision 46) has nothing left to do. It is kept as a harmless guard; a test checks the
  kit's footer needs none.
- **Measurement choices**, while measurement is on, go after the footer's notices and before the maker's credit,
  which stays last.
- **About's anchors.** `#licences` and `#ai-briefings` (named by the methodology page and by `docs/URLS.md`), and
  `#given`, `#checked`, `#record`, `#how`, `#impartiality`, `#running` and `#pages` are all kept, on the nearest new
  paragraph or heading.
- **The proof's link** "How it’s checked" goes to the methodology's `#checked`, the section of that name; the
  disclosure under it ends with a link to the methodology's AI briefings.

## 49. Briefings under CC BY 4.0 (the owner, 5 December 2026)

The owner: briefings move from CC BY-NC 4.0 to CC BY 4.0, like the other sites' own text. This reverses
[decision 8](#8-licence)'s licence for briefings, which was an implementer's reading of the UN's terms: those terms
cover the UN's documents, not the site's own words about them.

- Every briefing is under CC BY 4.0, including those written before 5 December 2026: the site is the sole author of
  its own text, so it can offer the earlier ones under the new licence too, and the small print says so.
- The words a briefing quotes from the UN's records are not the site's to license. They stay © United Nations,
  under the UN's terms (non-commercial use, with attribution), as does the UN Digital Library's voting data, and every
  page that talks about the licence says so without implying otherwise. The vote pages' source lines ("© United
  Nations, used for non-commercial purposes with attribution") are about the UN's data, and are unchanged.
- The footer's licence line is the family's standard one, "Quote it, share it, use it: just say where it came from.",
  without this site's "in your reporting" variant (decision 47), then "The code is under AGPL-3.0 and the briefings
  under CC BY 4.0. Quotations from the UN’s records are © United Nations."
- The Use it page drops "The one thing the licence doesn't allow is selling the briefings, or republishing them whole
  for profit." and keeps "commercial newsroom or not"; the small print, About, `docs/DATA.md`, the README and the
  citation example on Use it say CC BY 4.0. No page, share card, API answer or structured data carried the licence
  otherwise.

## 50. A withdrawn briefing's question hidden on its own

Left over from the privacy audit (decision 38). `wcs withdraw --hide-question` on a briefing already withdrawn
replaced its reason and its date of withdrawal with that run's. `wcs hide-question <id>` (5 December 2026) sets the
flag alone: the corrections page then lists the briefing as "Question not shown", and its reason and date stay as
they were. It is refused for a briefing that is not withdrawn, where `wcs withdraw --hide-question` is the command,
and for an id there is no briefing with. `tests/test_hide.py` covers it; docs/OPERATIONS.md says how.

## 51. Complaints, security.txt, the secret scan, restores and the measurement test

The charity's privacy plan of December 2026, Part C, items 4 to 9 (5 December 2026), as Where MPs Stand's
decision 71 did them there.

Complaints. The report form on the corrections page gains the family glossary's choice "A complaint about how we
handle your information", after "Remove a private person's details" and before "Something else", with its hint
shown under the choices as every choice's is. The law asks for an electronic way to complain (Data Protection Act
2018, section 164A). It is stored as the kind `data-protection`: `unfair` is this site's word for an unfair
description and `takedown` for a removal, and the family keeps `complaint` and `privacy` for those on older links.
The site's answer to the family's check counts the open ones (`waiting.complaints`, a number and never a word of
one), and the owner's alert names a new one as a complaint. `wcs reports` says under each open one that it is to be
acknowledged within 30 days. A kind there is not is refused, as before.

Headers. This site sends no content security policy, `Permissions-Policy` or other security header of its own, so
nothing here was changed: on the shared server the front door sets the family's set for every site, in place of
whatever a site sent (Where MPs Stand's `deploy/Caddyfile`, which its decision 71 brought to the family's set, and
its `tests/test_security.py` holds). `tests/test_security.py` here checks that the site still sends none, so that
there is never a second policy to fall out of step. Run without the front door (on a maintainer's computer), the
site has no such headers.

security.txt. The site serves `/.well-known/security.txt` (RFC 9116) from `web/site/.well-known/`, with Contact,
Expires a year ahead (5 December 2027), Preferred-Languages, Canonical and a link to `SECURITY.md`, which says how
to report a problem privately and what happens next. A test reads it from the running site, and fails once it has
expired; the charity's nightly check warns 60 days before.

Secrets and fixtures. CI's "secrets" job runs gitleaks 8.21.2, pinned by its checksum, over the repository and its
history, and `scripts/check_fixtures.py`, which fails on an email address in the tests that is not at example.org,
under `.example` or one of the sites' own. It found none here. The same check runs with the tests.

Restores. A restore from a backup would bring back what was erased after the backup was made. `src/wcs/erased.py`,
Where MPs Stand's module with its logic unchanged, keeps a record of erasures beside the database
(`data/erased.jsonl`: numbers and times, never a name, an address or a question) for 70 days, longer than any backup
lasts: a closed report's contact address, a statement that ended, a withdrawn briefing, and, this site's own, a
question kept off the corrections page (`wcs withdraw --hide-question`, `wcs hide-question`; decision 45), which a
backup made before it was hidden would list again. `wcs backup` and `wcs restore` bring the record up to date
first; the site erases again whatever it names when it starts, each night in `wcs tidy`, and on
`wcs reapply-erased`. A row is matched by its number and its time of arrival together, and a question's flag is put
back with the time it was first hidden. Not covered, and said so in docs/DEPLOY.md, "Restoring a backup": what was
hidden (not erased) after the backup, and the loss of the server with its data folder, where the charity's
complaints and requests log is the record. Until 1 February 2027 a restore also brings a deleted address back in
the old tables, which the night's `wcs tidy` puts right, so the instructions say to run it straight after a
restore.

Measurement. `scripts/measure-check.mjs` is the family's browser test, copied from the charity's `family/tools/`.
`scripts/measure-ci.sh` runs it on a test build with the switch on (CI's "measurement" job), against the privacy
notice and the home page: no request to a Google host before "Accept", the two buttons the same, "Reject" stores
only the choice, withdrawing deletes the `_gcl_` cookies. The draft notice is finished in a copy of the partials,
never in the repository. All 19 checks pass on both pages, and nothing in the site had to change for them.

Tests: `tests/test_security.py`, `tests/test_erased.py`, `tests/test_observe.py` (the complaint), and
`tests/test_statements.py`, `tests/test_parity.py` and `tests/test_import.py` where they name the kinds or the
tidy's lines.

## 52. The operations mailbox's address, and how long a closed report is kept

The owner, 6 December 2026, after reading the report on the privacy plan (decision 51), as Where MPs Stand's
decision 72 did there.

The address. The charity's operations mailbox is at Gmail, and its address is no longer in this repository, which
is public. Here it was in one kind of place only: the records of the two letters of November 2026 under
`outreach/`, which now give it as "[the charity's email address]", and `outreach/README.md` says why. No setting,
script or other document held it. It is in the server's mail settings and in the charity's own operations notes. A
test holds that no tracked file has a Gmail address, the UN's own records in `data_static/` aside, where a mission
gives its own, and that the charity's is in no tracked file at all. The address is still in this repository's
history. The privacy notices still say that email goes to the charity's email account at Google (Gmail): that
names the service, not the address.

Closed reports. A report's contact address has always gone when the report is closed, but what the reader wrote
stayed with no limit. `wcs tidy` now blanks, six years after a report is closed, what was written, the owner's
private note and the page or briefing it was about (`src/wcs/old_reports.py`, the same module on each site on the
server, with its logic unchanged). Six years is the period the charity keeps its complaints log for. The day, the
kind and any public note stay, since the corrections log is made of them, and a report still open is never
touched. The step runs after the right of reply's housekeeping and before the record of erasures. Both privacy
notices say so, where they describe reports and where they list how long things are kept, and are dated
6 December 2026.

Tests: `tests/test_old_reports.py`, `tests/test_security.py` (the address), and `tests/test_import.py` and
`tests/test_erased.py` where they hold the tidy's lines.

## 53. The privacy notice's shared blocks come from the family kit

The charity's privacy plan of December 2026, Part C, item 10, with the owner's choices of 6 December 2026: every
notice gives one contact address, the site's own, and the paragraph about Cloudflare is the same on every site.

The six sites' privacy notices share six blocks of wording: "Data controller", the paragraph about Cloudflare,
"Outside the UK", "Your rights", "Complaints" and, in the version used while measurement is on, "Measuring visits
for Google's advertising grant". They are now worded once, in the family kit (kit 2.9.0, `family/kit/privacy.mjs`,
with what differs for this site in its `privacy` record in `family/projects.json`), and neither version of this
site's notice holds a copy of its own, so a change is made once for the whole family.

- **Where they are.** The kit's sync (`--privacy web/partials/privacy`) writes the blocks for this site into
  `web/partials/privacy/`: `VERSION`, `privacy.json`, five HTML files for the notice as it is today, and
  `measurement/` with six for the measurement version. `web/site/privacy.html` and
  `web/partials/privacy-measurement.html` include them where the blocks were
  (`<!--#include privacy/rights-->`, `<!--#include privacy/measurement/rights-->`), as the site starts and never
  in the reader's browser: the include step takes a name in a folder of the partials. The site's own sections
  between the blocks, their order and the headings' level are as they were, and the paragraph about Cloudflare is
  still the second item of the list under "Other organisations".
- **Why the folder is not served.** The measurement version is a draft until the charity is registered and says
  "charity number NNNNNNN", so it must not be at a public address. `web/partials/` is read by the server as it puts
  the pages together and is never served: only `web/site/` is, and a page's address is made only for a file there
  (decision 46). A request for any file of the folder, at any address it might be thought to have, with `.html` or
  without, is answered "not found".
- **The draft is still refused.** The charity number is now in the kit's block and the "(draft" still in the
  notice's own date, so the site refuses the measurement version as it is put together, includes and all: either
  one left unfinished stops it starting with measurement on. The number will come with a sync of the kit that has
  it (docs/DEPLOY.md, "Measurement"). The tests and `scripts/measure-ci.sh` finish a copy of the partials, never
  the kit's folder.
- **What changed for readers, today's notice.** Only the paragraph about Cloudflare: it now says Cloudflare
  carries visits to the server "as our processor", "Its analytics and visitor tracking are turned off." (it said
  "for this site"), and "If it has to check that a visitor isn't an automated program, it may set a short-lived
  security cookie for that purpose only." (it said "If Cloudflare ever has to check that a visitor is not an
  automated program (during an attack, say), it may set a short-lived security cookie of its own for that purpose
  only."). Every sentence the paragraph had is covered by the kit's, so none is kept beside it. "Data controller"
  (which already opened "Where Countries Stand is a Where They Stand project." and ended with the one contact
  address), "Outside the UK", "Your rights" and "Complaints" read word for word as they did.
- **What changed in the measurement version**, which no reader gets while the switch is off: the same paragraph
  about Cloudflare; in the section on measurement, this site's sentence about a question in a page's address (the
  kit's `addressNote`) now ends the second paragraph, after "Google uses them to count how many visits from its ads
  led to that action." (it stood one sentence earlier, before "Google uses these details to count ..."), "Google
  LLC, in the United States, receives this information ..." (it said "Google receives ..."), and the fifth
  paragraph ends "Withdrawing your consent does not affect measurement made before you withdrew it."; and "Outside
  the UK" gains "If you accept measurement, what the Google tag sends goes to Google LLC in the United States,
  under the same certification." What the site tells Google about, and what it never does, read as before.
- Both notices were already dated 6 December 2026 (decision 52), the day of this change. When a later sync changes
  a block's words, the notice's date changes with it.

CI's kit job names 2.9.0. Tests: `tests/test_privacy_blocks.py` (the folder is the kit's and untouched, by its
`VERSION` and hash; each notice as served holds each block's words from `privacy.json` once, where it was; no file
of the folder is served; the include step), `tests/test_measure.py` (the refusal, with the number or the date left
unfinished) and `tests/test_privacy.py`, which reads the notices as the site puts them together.

## 54. After the live UI/UX audit of 6 December 2026

On 6 December 2026 an outside tool inspected the family's live sites, and every finding was checked against the code
(the charity's `plans/2026-12-06-audit-plan.md`). What follows is this site's part: the owner's answers to the
plan's questions 5, 6, 7 and 8 (the owner, 6 December 2026), and the fixes that needed no question, which are the
implementer's.

- **A briefing's heading** (question 7; the owner, 6 December 2026). Once a briefing is shown, at `/?q=…` or a saved
  briefing's `/b/<id>`, the reader's question is the page's one visible `<h1>`, under "A reader asked:" (or a topic
  briefing's label), and the home page's display heading is not shown at all, where it was hidden from the eye and
  left for screen readers (decision 48). A saved briefing that can't be shown has its title there instead ("Briefing
  withdrawn", "Briefing hidden for now", "Briefing not found"), and while it is being opened, "Briefing from UN
  records", so no heading a reader can see or hear is ever empty. The implementer's choice: in the page as served the
  question's heading stays an empty `<h2>` inside the hidden result, so the page a crawler reads has one `<h1>`, the
  display heading, and no empty one; the script makes it an `<h1>` the first time a briefing is shown
  (`questionHeading` in `app.js`). The page's title is unchanged: the site's words and the date, never the question
  (decision 7).
- **Clear** (question 6; the owner, 6 December 2026, replacing decision 33's "one button"). A small "Clear", set as
  underlined text rather than a second button, follows "Ask" while the box has text; it empties the box and puts the
  cursor back in it, and is hidden again. It is as tall as "Ask", at least 24 pixels wide and 44 on a touch screen.
  So that it never pushes "Ask" onto a line of its own on a phone, the box's starting width on the home page is
  smaller than the kit's (7rem, not 12rem); it still grows to fill the line. "Clear" needs the script, so without it
  there is none. "No records found", from a briefing or when only the sources were asked for and none were found, is
  followed by "Try another question", which does the same. A country's page keeps its question box as it was: its
  box is prefilled with the start of a question, and "Clear" there was not asked for.
- **Counts only on country pages** (question 5; the owner, 6 December 2026): as decision 29, no percentages or
  shares in a country's vote totals. A country's page gains "On this page" under its status line, the index's
  `country-jump` links, to each of its main sections that it has: "Statements", "General Assembly votes" (where it
  has votes to list), "Explanations of vote", "Security Council votes", "Vetoes" for a permanent member's drafts not
  adopted owing to its negative vote, or "Drafts it voted against" for an elected member's, "China’s seat, 1945 to
  1971", "Topic briefings" and "In their own words". Names only, no counts. A page with fewer than two of them has
  none (the Holy See's, which has only its statements). The implementer's choices: the labels, and leaving out the
  groups and the question box, which come straight after it.
- **Data and API** (question 8; the owner, 6 December 2026). A short page at `/data`, "Data and API", on the public,
  read-only JSON the pages use: `/api/meta`, `/api/countries`, `/api/groups`, `/api/corrections` and
  `/api/status` (the five `robots.txt` opens to crawlers), and a saved briefing (`/api/briefings/<id>`) and the
  published statements (`/api/statements`), each with what it returns; an example with `curl`; the licence as the
  small print and Use it put it (the site's own words, the briefings included, CC BY 4.0; what comes from the UN's
  records and voting data © United Nations, under the UN's terms); "Please be gentle" (one request at a time, keep
  what you get, no more than hourly; the question box's own addresses are not for scripts); and where to get the
  whole record (the two corpora, the UN Digital Library's voting data, the source code). It is linked from About and
  Use it, not the footer (the family glossary, "Footer links"), and is in `/sitemap-pages.xml` as every page in
  `web/site/` is. `/developers`, Where MPs Stand's address for its API page, is sent to `/data` with a 301 in every
  form of its address (`MOVED_PAGES`). The implementer's choices: listing the briefing and statements addresses as
  well as the five, which are public and read-only, and the page's words.
- **The countries' index filters the regions too** (the implementer's, from the audit's WCO-05). Typing in "Find a
  country" narrows the lists by region as it narrows the A to Z list, hides a region with no match (and its link at
  the top), and hides "By region" whole when nothing matches, so the page never shows a place under a line that says
  "No place with a page matches". A place is counted once in "n places match", though it is listed under its region
  too (the regions' lists are marked `data-filtered="region"`).
- **Targets** (the implementer's, from WCO-03): the example questions, the topic briefings listed on the home page
  and the "more" links under the record's facts (`.examples a`, `.topic-list a`, `.record-more a`) take the padding
  the site's other lists use, so each is at least 24 pixels tall, and 44 on a touch screen. The kit's space between
  the items of a plain list no longer drops all but the first link of a row in the index's links, the small print's
  contents and the votes' choice of body.

Nothing here sets a `style` attribute in the HTML the server sends or adds a `<style>` element, so the front door's
policy can drop `'unsafe-inline'` (the plan's batch 5). Tests: `tests/test_api.py` (the home page as served, a saved
briefing's heading, the Data and API page), `tests/test_checked_briefings.py` (Clear and "Try another question"),
`tests/test_council_votes.py` and `tests/test_country_pages.py` (the contents, and the index's regions),
`tests/test_addresses.py` (`/developers`); `scripts/a11y.mjs` checks in a browser that a saved briefing's question is
its page's one `<h1>` and no shown heading is empty, "Try another question" under "No records found", and Clear beside
Ask at 1280, 390 and 360 pixels, and adds `/data` to the pages it checks.

## 55. After the overnight audit of 7 December 2026

On the night of 6 December 2026 an outside tool audited the family's live sites, and every finding was checked against
the code (the charity's `plans/2026-12-07-overnight-audit-plan.md`). What follows is this site's part. Where it says
"the owner, 7 December 2026" it is one of the owner's numbered answers in that plan; the rest is the implementer's.

### What the pages say about the record (the plan's batch 1)

- **No link to Where Lives Stand for Tuvalu** (answer 13; the owner, 7 December 2026). Where Lives Stand has no page
  for Tuvalu, so, as for the Holy See, its country page here has no link to it. The links now follow that site's own
  list of pages: `data_static/lives_pages.txt` is a committed copy of it (the places in Where Lives Stand's
  `src/data/countries.json` that are not dependencies, 199 on 7 December 2026), and a place is linked only if decision
  29's rule covers it and its code is on the list (`wcs.reference.lives`). `tests/test_lives_pages.py` fails if a
  place the rule covers is missing from the list without being named, with its reason, in `NO_PAGE` (Tuvalu, today),
  so a change on that site is noticed before a link can lead nowhere; `scripts/lives_pages.py` copies the list again.
  The implementer's choices: a committed copy and a test, not a fetch, so the build never depends on another site
  being up; and the same rule for the links offered after a briefing, which linked any Member State or observer State
  (the Holy See and Tuvalu included): `/api/countries` now says for each place whether it has a page there
  (`"lives"`), and `app.js` links only those.
- **A country's counts end at the newest vote** (the implementer's, from the audit's A-14). A country's page counted
  its recorded votes "from … to" today, though the voting data ends at its newest vote (3 December 2024 in the tests'
  data; usually some months before today). The ten years counted now end at the newest vote in the data, and the
  line before the counts says "Over the last 10 years of the voting data:". A former Member State's still end on its
  last day as one.
- **What the counts cover** (the implementer's, from A-14). The country pages' votes section, and a country's full
  list of votes, say "Adopted resolutions only: not votes on separate paragraphs, nor drafts that failed.", as
  /methodology already did.
- **"Not voting"** (the implementer's, from A-14). In a country's counts, "Not voting" links to its definition, now in
  the glossary (`/glossary#not-voting`): a Member State with no vote in favour, against or abstaining was present but
  did not vote, or was absent, and the voting data does not say which. /methodology says the same where it describes
  the voting data.
- **Letters claiming legal liability** (answer 4; the owner, 7 December 2026). "If you’re named" says: "Until trustees
  are appointed, letters claiming legal liability, such as defamation, go to the founder at admin@wheretheystand.uk;
  once they are appointed, to the trustees." No personal name and no postal address. The trustees review the log of
  concerns once they are appointed. This follows section 7 of the charity's impartiality policy, changed the same day.
- **No entry in /corrections.** None of these changes corrects something the site said about a named person or body:
  the counts were right for the days they covered, and Tuvalu's link was a link, not a statement. The corrections log
  here is written from the owner's notes on closing a report, so there is no entry to add from the code.

### Briefings (the plan's batch 2)

- **Every piece of an unsupported passage says so to a screen reader** (the implementer's, from the audit's A-02).
  When a passage with no source ran across two bullets, only its last piece had "(no source)" for a screen reader
  and the visible "No source", while "Show the first" went to its first piece. Now every piece has the screen-reader
  words, and the visible tag is on the first piece only, where "Show the first" lands. The same in the page's script
  (`briefing.js`) and the server's copy for topic pages (`briefing_html.py`); the parity fixture has a case for it.
- **Citations after the whole clause** (answer 1; the owner, 7 December 2026, and the implementer's wording). The
  instructions say a citation goes after the whole clause it supports, including the names, dates and vote figures in
  that clause that come from the same source, never in the middle of it, so a name or a tally from a source is not
  left outside its citation and marked as having none.
- **A group's stance is one of five words** (answer 14; the owner, 7 December 2026). The instructions give the
  stances as a fixed list, not examples: supportive, supportive with reservations, sceptical, opposed or divided
  (`STANCES` in `rag/prompts.py`), and a group's label is the group and its stance and nothing else ("Israel –
  opposed", never "Israel – rejecting criticism"). `INSTRUCTIONS_VERSION` is 5, so cached briefings are written again
  under the new instructions; the topic briefings are regenerated on the server.
- **A topic's new version is held back** (answer 1; the owner, 7 December 2026). Topic briefings go live with no
  review, so if a passage that no source supports (or whose citation did not match) names a person, by an honorific
  (Mr, Mrs, Ms, Mme, Dr, Sir, Lord, Baroness, Dame, Ambassador, Councillor, Cllr, before a capitalised word) or a
  speaker's surname from its sources, or gives a vote tally (a number, not a year, beside for, against, in favour,
  abstained, abstentions, voted, votes or members), the new version is not published and the previous one stays
  (`held_back` in `wcs/topics.py`). The briefing is not saved where a reader could open it; its cost is recorded. The
  run's log says "held: not published, kept the previous version: …" with the passage, and the run counts as failed,
  so the weekly run's alert email carries that line from the journal (this site has no other weekly email for topics).
  (Since 27 December 2026 the topic is written once more in the same run first: decision 60.)
  A reader's own briefing is unchanged: every passage is shown, and one with no source is marked (answer 9 of 21
  November). /methodology says so in a sentence. The implementer's choices: Ambassador, Dame and Mme among the
  honorifics, as the UN's records use them; years left out of tallies; and holding back when there is no previous
  version too, so a topic's page then stays as it was.

### The General Debate's texts (the plan's batch 4)

- **Stray paragraph numbers** (the implementer's, from the audit's A-17). Tuvalu's 81st-session statement read
  "…delegates.\n\n1.\n\n2.\n\nIt is an honour…": its PDF set the paragraph numbers apart from their text. In every
  delegation's text (not the AI transcripts), a paragraph that is only paragraph numbers ("1.", "1. 2. 3. 4.", "(5)")
  is dropped, and where a text has one, the numbers that start its paragraphs go too, since they are the PDF's layout;
  a list the delegation numbered itself, with no number set apart, keeps its numbers. Runs of spaces a justified PDF
  leaves inside a line are written as one (`without_stray_numbers` in `wcs/sources/gadebate.py`). The cleaner's
  version is 4, so cached PDFs are read again, and every delegation's text already held, this server's own and the
  ones imported from `data_static/gd_website/`, is cleaned at the next `wcs update` and stored again. The committed
  files in `data_static/gd_website/` are left as they were read.

### Family kit 2.11.0 (the plan's batch 3)

- **The kit's 2.11.0** is synced into `web/site/family/` and the privacy notice's blocks into `web/partials/privacy/`
  (CI's kit check is raised to 2.11.0). Its touch-screen footer links and its print rules come with it: on paper the
  search forms, the question box and the kit's buttons are left off, a link in `main` to another site prints its
  address after its words, sources, slips and table rows stay on one page where they fit, and a closed `<details>`
  prints open.
- **This site's part** (the implementer's, following the kit's README, "Printing"). The pages that already load a
  script (the home page, Corrections, Status and Use it) load the kit's `print.js` too, which opens every closed
  `<details>` before printing where CSS cannot; the pages the server writes (votes, countries, topics) have no script
  and add none (decisions 26 and 29), so there the kit's CSS does what the browser allows. `print.js` carries its
  content's hash in its address, as the site's other scripts do. The two links whose words are their address
  (wheretheystand.uk on About, digitallibrary.un.org on Data and API) are marked `wts-print-bare`. The site's own
  print rule that printed external addresses after links in sources and prose is dropped, as the kit's now does it
  for all of `main` (it would have printed them twice). "Try another question" and "Clear" are left off paper, and a
  vote's line in a list, a vote's facts and its totals stay on one page where they fit.

### wts-core 0.4.1

- The site installs wts-core 0.4.1 (its wheel's address in `pyproject.toml`, the lock file, and the shared workflows
  and actions at `@v0.4.1`): version 3 of the checks on briefings, where the full stop after a person's initial ends
  no sentence (the plan's batch 2, item 1). Reports are stamped `"rules": 3`; the tests say so. There are no recorded
  briefings in `eval/` to replay, so the free replay was not run; the parity tests, which run the checks over every
  recorded case, pass unchanged but for the version.

## 56. After the research plan of 8 December 2026

On 8 December 2026 the owner approved a plan (the charity's `plans/2026-12-08-research-plan.md`) drawn from outside
research on what people search for and from an overnight audit that played partisan readers, asking loaded
questions and making "receipts" of the pages. The owner reads that audit as a test of how the sites cope with such
readers, not as a call for the sites to be more partisan (answer 8). What follows is this site's part. Where it says
"the owner, 8 December 2026" it is one of the owner's numbered answers in that plan; the rest is the implementer's.

### Nauru's name (the plan's B6)

- **"Nauru", not "Naoero"** (the implementer's). The UN Statistics Division's M49 page, from which
  `data_static/m49.csv` takes the site's names, gives Nauru as "Naoero", its name in Nauruan; the UN's list of
  Member States and its records say "Nauru", and decision 6 takes names from those. The row now says "Nauru", and
  `scripts/fetch_m49.py` writes that name whatever the page gives (`NAMES`), so fetching the page again does not
  bring "Naoero" back. "Naoero" stays in `data_static/aliases.csv`, so a record that uses it still finds Nauru. The
  General Debate files committed in `data_static/gd_website/` keep the label they were read with; the site names a
  statement's country from its code. The keyword index takes the new name when it is next built (`wcs index`).
  No entry in /corrections: "Naoero" is one of the country’s own names, not something said about it, and the
  corrections log here is written from the owner's withdrawals and notes on closing reports (decision 55).

### Pages in the words people search with (the plan's batch 1)

- **A country's votes page** (N1; the owner's plan, 8 December 2026). A country's full list of votes
  (`/countries/<code>/votes`) is titled and headed "How {name} has voted at the UN: General Assembly voting record"
  ("… voted at the UN …" for a former Member State), where it was "{name}: recorded votes in the General Assembly".
  Its address is unchanged. On the country's page, straight after the heading "Recorded votes in the General
  Assembly", a line links to it as "{name}’s voting record", and the link after the latest votes ("Every recorded
  vote of {name}, by session") stays. Decision 29 stands: votes are counted and listed, never compared. The implementer's
  choices: the name as the UN writes it in a sentence ("The United Kingdom of Great Britain and Northern Ireland’s
  voting record"); a name ending in "s" takes an apostrophe alone ("The Philippines’ voting record"); and a name the
  UN writes with a part in brackets takes no possessive ("Voting record of Iran (Islamic Republic of)"), since "Iran
  (Islamic Republic of)’s" reads badly.
- **What a General Assembly vote does** (N3a; answer 13, the owner, 8 December 2026). Every General Assembly vote's
  page has one fixed line straight after its result: "General Assembly resolutions are recommendations. They don’t
  bind member states, except on the UN’s own budget and workings." (`BINDING` in `wcs/api/votes.py`). A screenshot
  of how a country voted then carries what the vote meant. The words are the owner's, "member states" in lower case
  included, though the site elsewhere writes "Member States". The implementer's choice: under the result, before the
  facts, in the body text; and on a recorded decision's page too, as the plan asks for every vote page, though the
  line speaks of resolutions.
- **Find a vote by its title** (N2; the owner's plan, 8 December 2026). `/votes` has a search box, "Find a vote by
  its title", that searches the titles of every recorded vote of the General Assembly. It is a plain GET form to
  `/votes` (`?q=`), so it works with no script, as the rest of the vote pages do (decision 26). The implementer's
  choices: a vote is found when every word typed is in its title or its symbol, in any case and with or without
  accents; a word of letters may be the start of a word there ("palestin" finds "Palestinian"), and a number must be
  a whole word ("79" finds A/RES/79/123, not a vote of 1979). The votes found take the place of the latest votes,
  newest first, at most 200 (the line above them says how many there are and asks for another word when there are
  more); the sessions stay below. A search's page has `/votes` as its canonical address and is kept out of search
  engines (`noindex`), as decision 29 keeps query strings from giving one page many addresses; its title starts with
  the words searched for. Decision 29's reason for a country's own list of votes, rather than a filter on `/votes`,
  stands: this searches titles, not countries. Security Council votes are not searched; their index lists every year.
- **A home page example about votes** (N3; the owner's plan, 8 December 2026). "How has the United Kingdom voted on
  resolutions about Gaza since 2023?" is one of the home page's example questions. The implementer's choice: it
  takes the place of "How has the humanitarian situation in Gaza been described in the Security Council since
  2023?", so that the five examples are not two about Gaza. The records hold such votes: on the live site on
  8 December 2026 the United Kingdom abstained on A/RES/ES-10/21 (27 October 2023) and A/RES/ES-10/22 (12 December
  2023) and voted in favour of A/RES/ES-10/26, "Demand for ceasefire in Gaza" (11 December 2024), and A/RES/ES-10/27
  (12 June 2025). The question was not put to the live site's Ask box; whether a briefing finds them depends on the
  vote search's words (`wcs.votes`), which match a resolution's title, agenda item and subjects.

### Briefings and loaded questions (the plan's B1, B5 and N9)

- **A premise the records don't show is said first** (B5; the owner's plan, 8 December 2026). When a question takes
  for granted something the records supplied do not show (that a country voted a certain way, said something, or
  acted from a motive), the first bullet of "In brief" says so, beginning "The records supplied do not show", and,
  where a record shows something different, says what it shows, cited, in the same sentence. Before, the
  instructions put every remark about the records in the closing "About the evidence:" paragraph, so a loaded
  premise was answered first and corrected last, where a screenshot leaves it out. This is now the one remark about
  the records that may come first, and the one bullet of "In brief" that may go uncited (the checks already take a
  sentence about what the records supplied do or do not show as a note, not a claim: wts-core's
  `EVIDENCE_NOTES_WIDE`). /methodology says so under "Impartiality".
- **A group's label fits every quotation under it** (B5). A group's label and stance must fit every quotation and
  example under it; one that does not goes under another group, or is given as a dissenting voice, with the stance
  that fits them all ("divided" if none does).
- **The stance words stay, with their object only where a heading names it** (answer 11; the owner, 8 December
  2026). Decision 55's five stance words stay. A label may add what the stance is towards ("European Union –
  supportive of Ukraine's position") only when a heading of the briefing already names that, in the heading's words
  (`STANCE_OBJECT` in `rag/prompts.py`). The implementer's reading of "where the model's heading already names it":
  a heading the briefing itself writes, so the object is never a new characterisation of the group's own.
- **A quotation keeps its subject, and resolutions are named by their titles** (N9; the plan's audit item CTY-05,
  brought forward to go with B5's version). Two grounding rules: a speaker's words about others ("nuclear-weapon
  States should …") are never written as being about the speaker's own country ("China should …"), nor a statement
  about a group as one about a single country, or the reverse; and a resolution or draft is named by its symbol and
  title as the records give them, never by a description of the model's own.
- **`INSTRUCTIONS_VERSION` is 6**, so cached briefings are written again under the new instructions; the topic
  briefings are regenerated on the server at their next weekly run (or at once with `wcs topics refresh --force`).
  The parity tests apply the changes to the recorded requests (`BRIEFING_RULES` and `MODE_RULES` in
  `tests/test_parity.py`). The instructions were not tried against the live model here: no question was put to the
  live site, and `wcs evaluate` needs the data and a key this environment does not have.
- **A quotation not found word for word, in "In brief"** (answer 10; the owner, 8 December 2026). In "In brief" it
  is shown without its quotation marks, as the briefing's own words, and still marked "Not found word for word" with
  the wavy underline; for a screen reader, "(not found word for word in source n)". Everywhere else it is shown as
  before, in its quotation marks. Where Where MPs Stand's decision 45 set the marks, this changes it for this site
  too. The page's script (`briefing.js`) and the server's copy for topic pages (`briefing_html.py`) do the same, and
  the parity fixture has a case for it (`misquote-in-brief`). "In brief" is the part of a briefing from a heading
  that reads "In brief" to the next heading. /methodology says so.
- **The briefing that wrote "China should …"** (B1; answer 12, the owner, 8 December 2026). Saved briefing
  `/b/IEnr5xal5wM` ("What have countries said at the UN about nuclear disarmament?", written on 8 December 2026)
  said "Mr. Zhang Jun said China should “negotiate and conclude a treaty on no first use of nuclear weapons against
  each other”", where the record has China saying that the nuclear-weapon States should; and its quotation of the
  Holy See printed "modernisation" where the record has "modernization". It is withdrawn with a correction note.
  The corrections log here is written from the site's database (withdrawn briefings with their reasons, and the
  owner's public notes on closing reports), not from a file, so the entry is made by the withdrawal itself, on the
  server, with the reason as its note; there is nothing to add to `config/corrections.toml`, which lists only
  briefings left off the log. The owner's command, after this change is deployed (docs/OPERATIONS.md, "Problems,
  corrections and withdrawn briefings"):

  ```bash
  cd /opt/wherecountriesstand/deploy
  docker compose run --rm -T app wcs withdraw IEnr5xal5wM --reason "It said China should negotiate a treaty on no first use of nuclear weapons, where China's statement said that the nuclear-weapon States should; and it changed the spelling of \"modernization\" in a quotation from the Holy See. The same question is now answered afresh."
  ```

  The reason names no one who reported it. Withdrawing drops the cached copies, and the new instructions (version 6)
  would in any case write the question afresh. The spelling change was made by the shared British-spelling check,
  which wts-core 0.4.2 is to fix; until this site installs it, a quotation can still be changed so.

## 57. After the research plan of 8 December 2026: batch 2

The research plan's batch 2 (the charity's `plans/2026-12-08-research-plan.md`, items N4 to N8), for the week after
the first. As in decision 56, "the owner's plan" marks what the plan itself says; the rest is the implementer's.

### Explanations of vote for the 80th session (N6)

- **Why none showed.** None of the 80th session's 193 vote pages listed an explanation of vote. Mostly, the records
  are not there to read: on 8 December 2026 the UN had issued 19 of the session's plenary records, none found after its
  meetings of 12 November 2025, and the meetings at which all but two of its recorded votes were taken had no record in
  the Digital Library or on the document system (docs/DATA.md). The UN's Controller wrote on 24 February 2025 that
  under the liquidity crisis the issuance of the General Assembly's and the Security Council's verbatim records "will
  incur significant delays" (DMSPC-2025-00477). The UN's automatic transcripts (transcripts.un.org) say they are "not
  official records", so the site does not use them: it reads the UN's verbatim records (decision 4).
- **The two votes whose records were issued** showed none either, for three faults in reading them, now mended: the
  vote at A/80/PV.2 is a decision taken by a recorded vote, "(decision 80/506)", and its explanations were linked to
  "A/RES/80/506" where its page is A/DEC/80/506's (a fault for every decision so taken, in any session); A/80/PV.3
  announces "adopted by 145 to 5", without "votes", so no vote was found at it; and it prints "The meeting was called
  order", so its first page, with the United States' explanation before the vote, was lost. A/RES/80/1 now has 4
  explanations (the United States before the vote; the Russian Federation, Iran and China after) and A/DEC/80/506 16.
  `PLENARY_VERSION` is 2 and the parser's version 5, so cached records are read again with no download: the update
  reads the latest sessions again at its next run, and `wcs backfill-plenary` the rest (the owner's step).
- **Finding late records** (the implementer's). The update now keeps three sessions current, not two, and looks each
  week for the record of every meeting at which the voting data says a recorded vote was taken, and of the meeting
  after it (the data sometimes names the one before), whether or not the catalogue lists it, so a record the UN issues
  late and out of order is found and its explanations linked. The backfill's default last session is three before the
  one open now.
- **Saying so on the page** (the implementer's). A vote whose meeting's record is not in the site's data (no plenary
  statement on its day, in a year the plenary record covers) has, under "Explanations of vote", the line "The record of
  the meeting, A/80/PV.40, is not yet in this site’s data, so what delegations said in explanation of this vote can’t
  be listed here yet.", and for a vote since 2025 "The UN has issued many of the General Assembly’s meeting records
  since 2025 long after the meeting; this site reads each one in once it is issued." A page with no explanations then
  no longer looks as if no delegation explained its vote. Votes before the plenary record held (before the 49th
  session) have no such line.

### Earlier versions of a recurring resolution (N7)

- **Other votes with the same title** (N7; the owner's plan, 8 December 2026). A vote's page lists, under "Other votes
  with the same title", every other recorded vote of the General Assembly with its title, newest first, each with its
  date and result in the UN's words, and this vote among them, unlinked and marked "(this vote)". The line above them
  says that a resolution the Assembly adopts every year usually keeps its title, so these are often its earlier and
  later versions; that some titles cover several different resolutions, even in one session; and that a year with no
  recorded vote is not listed, since the resolution may have been adopted without a vote, or not at all (the voting
  data holds recorded votes only; N4). A page with no other vote of its title has no such section.
- **What "the same title" is** (the implementer's). The voting data spells a title differently from year to year:
  "Unites States" (A/RES/59/11), "nulear", "resolultion / adopted by the General Assemly" left in the title, capitals,
  "behaviour" and "behavior". So titles are compared word for word without case, accents, punctuation, the small words
  "a", "an", "and", "the", "of", "on", "in", "to" and "for", and a catalogue suffix left in; and two titles with as many
  words are the same if at most two words differ, each by one letter (two in a word of seven letters or more), and
  neither has a digit. "Admission of Ghana" and "Admission of Oman", or the "2015 Review Conference" and the "2020
  Review Conference", are not the same title. On the voting data of 15 October 2026 this puts 4,540 of 5,730 votes in
  627 groups, the largest 89 votes ("Report of the Special Committee to Investigate Israeli Practices …", several a
  year). A listed vote whose title the record spells differently shows its own title beside its symbol. Nothing is
  compared: no "voted the same way each year" (decision 29), only each vote's result.
- The groups are worked out once each time the votes file changes, in under a fifth of a second. (Since N4, below, the list
  takes in the resolutions adopted without a vote, and is headed "Others with the same title".)

### Retrieval that hears the parties (N8)

- **What the audit found, checked** (the overnight audit's CTY-04 and CTY-06). On the live site on 8 December 2026,
  the free search behind a briefing (`/api/search`) gave, for "What have countries said about the war in Ukraine?",
  24 sources and none from the Russian Federation or China; and for "Why did countries vote against A/RES/ES-11/1?",
  one statement by a State that voted against (Eritrea's, at another meeting), none from the vote's own explanations.
  The records hold them: A/RES/ES-11/1's page lists 24 explanations of vote, the Russian Federation's and the Syrian
  Arab Republic's before the vote among them; A/RES/ES-10/21's lists 33, Israel's after the vote among them; and the
  Security Council's record holds many statements on Ukraine by every permanent member. Evidence was balanced across
  regions, and the explanations of the vote asked about had no place of their own.
- **The permanent members** (N8; the owner's plan, 8 December 2026). Unless the question chooses whose statements to
  hear (countries, groups or kinds of speaker), each of the five permanent members of the Security Council is searched
  for on its own, as a named State is (decision 21), and its best statement is given one place if it clears the same
  relevance floor; one that has said nothing relevant is not brought in. The places are within the same number of
  sources, and the Russian Federation's seat includes the Soviet Union's statements. A permanent member the question
  names is heard by decision 21's rule instead, and only those are "named in the question" in the summary above the
  sources. The implementer's choices: one place each, not two, so the five together hold at most 5 of a summary's 24
  places; and none where the question chooses its speakers, as decision 21 brings no one in then.
- **The explanations of the vote asked about, from each side** (N8; the owner's plan, and the implementer's rule for
  it). For a question about a General Assembly vote, named by its symbol (two at most), or, for a question about
  votes, the first one found, up to two of the statements the record ties to that vote as explanations of it (decision
  31) are taken from each way of voting: in favour, against and abstaining, whichever countries are on each side, in
  the record's order. They take places within the same number of sources, ahead of the search. A statement on behalf
  of a group is on no side (decision 7) and not taken by this rule. A question that chooses its countries hears only
  theirs. Where the record of the vote's meeting is not yet held (the 80th session's, N6), there are none to take.
- **Same rules for every country.** Both rules name no country but the Charter's permanent members, and treat every
  side of every vote alike.
- **An explanation says so** (the implementer's). A source that the record ties to a vote as an explanation of it has
  "an explanation of vote, before the vote on A/RES/ES-11/1" (or "after") in its title, so the model knows what it is;
  a new instruction says to give each side's reasons in its own words, cited, in the same way for every side, and never
  present one country's explanation as the reason of the others that voted the same way. /methodology describes both
  rules.
- **`INSTRUCTIONS_VERSION` is 7**, so cached briefings are written afresh with the new evidence and instruction; the
  topic briefings are regenerated at their next weekly run. The parity tests apply the new instruction to the recorded
  requests (`BRIEFING_RULES`). The test set gains the audit's three questions (`against-es-11-1`,
  `explained-es-10-21`, `ukraine-permanent-members`), each with the countries its evidence must include; `wcs
  evaluate` was not run over the live index here (it needs the server's data), and no question was put to the model.

### Resolutions adopted without a vote (N4)

- **What the data offers, checked first** (the owner's plan: only if the UN Digital Library offers them as a bulk
  file, and no crawling of its catalogue). It does. Beside the voting data (record 4060887), the Dag Hammarskjöld
  Library publishes "United Nations General Assembly resolutions" (UN Digital Library record 4060945, version 6 of
  15 October 2026): one CSV of 7.5 MB, a row for each of the 20,834 resolutions the Assembly adopted from resolution 1
  (1946) to 81/1 (17 September 2026), with its "modality" (13,433 "Without a vote", 5,730 "Vote, recorded" and 1,671
  "Vote, non-recorded", all of these before 1994), date, title, draft, meeting record, agenda item and, for a recorded
  vote, its totals. Its terms are the voting data's: "Copyright, United Nations; Non commercial use, with attribution"
  (the record's note 546, and its own description file). Its decisions are not in it: only resolutions. Reading it is
  two requests (the record's MARC export, then the file), as for the voting data, so nothing waits on a reply from
  the Library. The November letter to it (`outreach/2026-11/un-library.txt`) was never sent (the owner, 8 December
  2026; this entry first said it had been): a letter of December replaces it, asking what it asked and naming this
  file too, kept in the charity's repository (`outreach/2026-12/un-library.txt`) and to be sent after this batch is
  deployed.
- **Read in like the voting data** (the implementer's). `wcs.sources.outcomes` finds the current CSV from the
  record's MARC export, downloads it once and again only when a new version is published, and converts it to
  `data/parquet/outcomes.parquet`; `wcs update` does this after the voting data, and `wcs fetch-outcomes` by hand. The
  requests for both files now name the program, as the letter says every request does (they had sent httpx's own;
  the December letter says so).
- **A page for each resolution adopted without a vote** (the owner's plan: the record should not look thinner than it
  is). At `/votes/<symbol>`, as a recorded vote's page is (decision 46), so `/votes/A/RES/80/310` and the UN Digital
  Library's number lead to it: its symbol and title, date, session, meeting record, draft, agenda item and "Result:
  Adopted without a vote", the links to the resolution, its Library record and the meeting record, and the right of
  reply panel, as on every vote page. It says that no vote was taken, so the record lists no country's vote and the
  page gives none, and that adopted without a vote does not by itself mean every Member State agreed with all of it: a
  delegation may say where it disagrees, in explanation of its position, in the meeting's record, which this site does
  not yet tie to the resolution (the plenary parser links explanations of position only where a recorded vote
  follows, decision 31). No country page or briefing changes: there is no country's vote to show.
- **Where they are listed.** Each session's page lists them under "Adopted without a vote", after its recorded votes;
  a session with none of the latter (23 of 122, mostly special sessions) gets a page of its own, titled "Resolutions
  adopted without a vote, …". The index says how many there are and lists each session's count; its latest votes are
  still recorded votes. A search of titles lists them below the recorded votes found. They are in the sitemap.
- **N7's list now includes them.** The section on a vote's or resolution's page is "Others with the same title", with
  how many of each kind ("1 other recorded vote and 13 resolutions adopted without a vote"), each with its date and
  "adopted without a vote" or the vote's result. On the data of 15 October 2026, A/RES/80/310 (Multilingualism) lists
  its versions every other year back to 1995, the earliest the only one put to a recorded vote. Grouping all 19,163
  titles takes about 1.8 seconds, once each time either file changes.
- The glossary gains "Adopted without a vote", and /methodology and /data name the file. CI's sample data has one such
  resolution, so the accessibility check covers its page.

### Human Rights Council votes (N5): not done

- **What was found** (8 December 2026). The UN Digital Library's datasets (its collection "Datasets") hold the
  General Assembly's and the Security Council's voting data and resolutions, and no Human Rights Council file. The
  Council's votes are kept by the OHCHR Library, in the "Voting" collection of its catalogue
  (searchlibrary.ohchr.org): one record for each resolution and decision, with how it was adopted, its totals and, for
  a recorded vote, each member's vote. It offers no bulk file: the records can be read only through the catalogue's
  search, a page at a time, which is the crawling of a library's catalogue that N4's rule rules out. The collection
  states no terms of its own, and OHCHR's terms of use page refused an automated request, so the plan's
  "non-commercial licence" could not be confirmed. N5 waits for a bulk file or the OHCHR Library's permission and
  terms; a letter like the one to the Dag Hammarskjöld Library would ask for both. One was written on 8 December
  2026, kept in the charity's repository (`outreach/2026-12/ohchr-library.txt`): OHCHR gives no address for its
  Library, so it goes to OHCHR's general inquiries address, asking that it be passed on (the owner, 8 December 2026).

### wts-core 0.4.2

- The site installs wts-core 0.4.2 (its wheel's address in `pyproject.toml`, the lock file, and the shared workflows
  and actions at `@v0.4.2`): version 4 of the checks on briefings (the plan's Batch 0, item B6, and Batch 2, item
  M8). Reports are stamped `"rules": 4`; the tests say so. There are no recorded briefings in `eval/` to replay, so
  the free replay was not run.
- **What a reader sees change.** A briefing saved under version 3 or older is judged again when shown, as before, now
  by version 4: a citation the model sent on a block with no words of its own, straight after an uncited passage,
  counts for that passage's last sentence, which is then shown as cited (by wts-core's changelog, two saved briefings
  here showed "16 without a source" for it); the venue and date of words just cited, closing their sentence ("… [Source 1] in the
  General Assembly on 14 October 2025."), is no longer a point to check; and a "No records found" answer has no
  quotation checked, so its strip counts none. Nothing is newly flagged.
- **Spelling.** The British-spelling pass never changes a quotation: it reads single curly marks (‘…’) as one too,
  and in a cited passage it keeps every word the cited record spells as it is. So the site's own words in that
  passage keep the record's spelling of such a word: in the parity tests, "Fiji criticised the organization of the
  work, saying “The organization of this work has been slow.”", where it was "organisation" in the site's words
  (`SPELLING_0_4_2` in `tests/test_parity.py`, the one difference from the recorded reports beside version 2's
  claims). This is wts-core's rule for every site, chosen so that a quotation whose marks the model left off keeps
  the record's spelling, as the Holy See's "modernization" in `/b/IEnr5xal5wM` did not (decision 56). "Belize" at
  the start of a sentence is no longer printed "Belise".

## 58. The President is not a person's name (9 December 2026)

The first run of `wcs topics refresh --force` after the plenary backfill held three new topic briefings back under
decision 55's rule (a passage with no source that names a person). Two were held rightly: an unverified quotation
given to a named representative (China's Mr. Fu Cong; Mauritania's Mr. Laghdaf). The third, women, peace and
security, was held for a passage that names no one ("The Russian Federation said ..."): the rule takes the surnames
of the briefing's speakers from their names in the record, and the presiding officer speaks there as "The
President", so "The" and "President" counted as names and any unsourced passage starting with "The" was held.
Words of an office (`ROLES` in `wcs/topics.py`: The, President, Acting, Vice-President, Chair, Co-Chair,
Chairperson, Secretary-General, Rapporteur) are no longer taken as names; an honorific or a speaker's own surname
still holds a passage back, as before. Test: `test_a_new_version_that_names_a_person_or_gives_a_tally_without_a_source_is_not_published`.
The held topics keep their previous version until the next weekly run, or `wcs topics refresh --only <slug> --force`.

## 59. A busy site is not restarted (23 December 2026)

Decided 23 December 2026 by the owner. On 22 December the watchdog restarted Where MPs Stand, which had stopped
answering its health check while requests were still in progress (its decision 98). This site's check had the same
weakness: it shared the server's 40 threads with every page, so enough slow pages at once would fail it, and the
watchdog would restart a site that was only busy. No such restart has been seen here.

- **At once.** At most 24 requests are worked on at a time and the rest wait their turn (`src/wcs/api/crowd.py`),
  which leaves threads for the briefings being written, which have their own limit. One that has waited 30 seconds is
  told the site is busy (503, with `Retry-After`).
- **The health check** needs no thread, so a busy site is a healthy one. It fails when every place is taken and none
  has come free for 60 seconds, and the watchdog then restarts the site as before. The log then says what each thread
  was doing, by function and line, with no address, question or name.

Tests: `tests/test_crowd.py`.

## 60. A topic briefing that is held back is written once more (27 December 2026)

Decision 55's rule held back two of the ten topics on 27 December 2026 (Israel, Gaza and Palestine, for a vote tally
with no source; climate, for a named representative with no source), and the run sent the alert email. Where Councils
Stand met the same thing and, by the owner's decision of 23 December, writes such a topic a second time (its decision
88). This site now does the same. The rule itself is unchanged.

- **Once more, in the same run, judged by the same rule.** The topic is written again from the same reading of the
  question, through every check. If the second version passes it is published and the topic has not failed; the log
  says it was the second attempt and what held the first back. If not, the previous version stays, the run exits 1
  and the alert is sent, with both reasons in the log. There is never a third attempt in a run.
- **Only a version held back.** A briefing that fails and a search that finds no records are not tried again. A
  second attempt that fails stops the run, as a first does.
- **Within the same limits.** The site's caps and the run's own limit are asked before the second attempt, at the
  estimate a briefing is reserved at. Both attempts are recorded and counted.
- **Cost.** About 15 cents for each topic written again, on top of about $1.50 a week.

/methodology says so. Tests: `tests/test_topics.py`.

## 61. A topic's briefing is told what must be cited, and what held it back

31 December 2026. Israel, Gaza and the question of Palestine was held back on 27 December and, with decision 60's
second attempt, twice more on 31 December: each time a bullet quoted a speaker by name with no citation. The second
attempt asked the same thing in the same words, so it could make the same slip (as at Where Councils Stand, its
decision 90).

- **The rule is unchanged** (decision 55), and the second version is judged by it as the first is.
- **Every topic briefing is told the rule** after its question: cite the search result for those very words, in "In
  brief" as elsewhere, or leave the point out (`rag/prompts.topic_note`).
- **The second attempt is given the passages that held the first back**, all of them (at most eight, 300 characters
  each), to cite where they are made or leave out.
- **Readers' briefings are asked nothing new.**

Not tried with the live model before release. Tests: `tests/test_topics.py`.

## 62. Briefings are written by Claude Sonnet 5.6

The owner asked on 1 January 2027 for the sites to use the newest models where they fit. Briefings are written by
Claude Sonnet 5.6, which succeeds Sonnet 5.5 at the same published prices ($2 a million tokens read, $10 written);
questions are still read by Claude Haiku 5.5, the newest Haiku. Efforts, instructions and the number of sources are
as they were, and nothing in how the site calls the model had to change: it already sets its efforts, never turns
thinking off and sends no earlier thinking back.

- **Sonnet 5.5 keeps its prices in the settings.** When Sonnet 5.6 declines a question, the provider's fallback has
  Sonnet 5.5 write the briefing, and it must be costed.
- **Cached reading costs $0.10 a million tokens on both, not the $0.20 entered here**, so the spending record has been
  slightly too high, never too low. Put right from now on; past days stay as they were recorded.
- **Briefings already written stay as they are**; the record of each keeps the model that wrote it.
- **No test run came before this**, which is the usual order (docs/EVALUATION.md, "Trying another model"): the owner
  asked for the move itself. The test set is to be run on both models afterwards. Going back is one line,
  `[answer] model`.

Tests: the recordings of November 2026 stay as they were made (`tests/test_parity.py`, `models_then`);
`tests/test_prices.py` holds both tables.

## 63. Briefings go back to Claude Sonnet 5.5

The owner asked for this on 2 January 2027, the day after the move to Sonnet 5.6 (decision 62). Where MPs Stand ran its
test set with each model that day, on the same code (its `docs/EVALUATION.md`, "Sonnet 5.6 against Sonnet 5.5"): with
5.6 a reader waited 12.4 seconds for the first words, at the median, against 4.4 with 5.5; it left 99 sentences without
a citation against 67, and cost a sixth more. Citations and quotations were as good on both.

- **This site's own test set was not run with 5.6.** It calls the model in the same way, at the same low effort for
  writing, so the same wait is expected here; the three sites stay on one model.
- **One line in `config/settings.toml`** (`[answer] model`). The price of cached reading put right with decision 62
  stays, and 5.6 keeps its price table so that a test run with it is costed.
- **Briefings written by 5.6 meanwhile stay as they are**, and the record of each keeps the model that wrote it.
- **A later model is tried on the test set before it writes for readers** (docs/EVALUATION.md, "Trying another model").

## 64. A summary of what each country has said, written by AI

On 2 January 2027 the owner asked for a short, sourced summary for each country's page, written once with API credit
about to lapse, as Where MPs Stand has for its members (its decision 51). This changes decision 29, which had "no AI
briefing for each country": the rest of a country's page is still written from the record with no AI.

- **One question for every country**, in the site's words: "What has Kenya said at the United Nations since 2022? Start
  with what matters most in its record." No model reads the question, so nothing in it can be steered.
- **Who has one**: the 193 Member States and the two observer States, where the record holds at least two statements of
  their own since 2022. The former Member States and Kosovo have none.
- **The evidence is chosen without AI, by one rule** (`wcs.profiles.chosen`): the two newest General Debate statements,
  the newest two on each of the six agenda items it spoke on, on the most separate days (since 2022 and in the last
  twelve months in turn), then the newest others, to 16 statements and 10,000 words. A country the Council hears weekly
  and one that speaks twice a year are read within the same bounds. Statements on behalf of groups are the group's
  (decision 7) and are left out, as are rights of reply.
- **The Council's agenda is not a country's own.** Members of the Council speak on most items, so the model is told to
  let the General Debate statements decide what comes first, and never to treat the number of statements as interest.
- **By subject, with no stance labels and no comparison with another country** (decisions 7 and 29).
- **Stricter than a reader's briefing.** Nobody asks for one and nobody reads it first, so besides the topic briefings'
  rule (decision 55) one is not kept with a passage with no source that says something of the country, a quotation not
  word for word, a judgemental word in the site's own voice, markup in the text, or more than two passages with no
  source. It is written once more, told what was wrong; if that fails too the country has none.
- **Written by hand** (`wcs profiles write --max-cost <dollars>`, docs/OPERATIONS.md). What a run spends counts towards
  neither cap, so it cannot pause readers' briefings; the run has its own limit.
- **Not shown until the owner has read some**: `[profiles] shown` in `config/settings.toml`, false as it ships. Then a
  country's page gives the opening points under "What it has said since 2022", labelled as written by AI, with a link
  to the whole summary and its sources at `/b/<id>`; the page's and the index's "no AI" lines say so too.
- **They go out of date.** Each says when it was prepared. There is no schedule: another run with `--force` writes them
  again.

Not tried with the live model before release: a sample of ten is to be written and read first. Tests:
`tests/test_profiles.py`.
