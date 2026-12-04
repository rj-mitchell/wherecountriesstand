# Parser validation

How well the site's parser for the UN's verbatim records (`wcs.sources.undocs`, used for Security Council
meetings after the corpus ends and for the General Debate) reproduces the corpora, and what a review of real
briefings found. The parser is checked against the Security Council corpus on meetings both cover
([decision 4](DECISIONS.md#4-keeping-current)). Each run fetches the UN's English PDF for a sample of meetings spread
through a year, parses it, and compares it speech by speech with the corpus. To run it again (it prints a Markdown
report):

    uv run python scripts/validate_undocs.py --year 2023 --sample 25

The results below are from 4 December 2026, parser version 4 (the first run, on 24 October 2026, was of parser
version 2). The same 50 meetings were also read with parser version 3, the one before: version 4 scored the same or
better on every meeting and worse on none. It now finds the speaker version 3 missed in S/PV.9384 (order 0.97 to
1.00), reads S/PV.9451's briefer as the corpus does (0.97 to 1.00), and matches the corpus's wording more closely
in 13 meetings (text up by 0.01 or 0.02), from the line and hyphen changes below ("Words and lines").

## Summary

 Every sampled meeting parsed. The parser recovers all the text (median word count 1.00 of the
corpus's) and the same speakers in the same order (median 1.00), with near-identical wording (median 0.98 for 2023,
0.96 for 2016). The remaining differences are by design or minor:

* The presiding chair. The corpus files everything the President says under the President's country. This
  parser keeps the chair's remarks apart from the President's statement "in my capacity as the representative of"
  their country, so the comparison counts all of the President's words as one speaker on both sides.
* Briefers. Speakers without a bracketed label (most briefers) are classed from the President's rule 39
  invitation ("Ms. Rosemary DiCarlo, Under-Secretary-General for Political and Peacebuilding Affairs"). A few the
  corpus calls UN officials come out as organisations, and the reverse.
* Order. Where two speakers are swapped, the corpus and the printed record sometimes differ; the parser follows
  the printed record.

## 2023

The UN-record parser (`wcs.sources.undocs`, parser version 4) compared with the Security Council corpus on 25 meetings of 2023, chosen evenly through the year.

* Speakers: speeches after merging consecutive speeches by the same speaker, ours / the corpus's.
* Order: how closely the sequence of speakers matches (1.00 = identical).
* Text: average word-for-word similarity of the first 400 words of each matched speech.
* Words: total words, ours as a share of the corpus's.

Parsed: 25 of 25. Median order 1.00, median text 0.98, median words 1.00.

| Meeting | Speakers | Order | Text | Words | Notes |
|---|---|---|---|---|---|
| S/PV.9235 | 21 / 21 | 1.00 | 0.90 | 0.99 |  |
| S/PV.9247 | 22 / 22 | 1.00 | 0.92 | 1.00 |  |
| S/PV.9260 | 37 / 38 | 0.93 | 0.95 | 1.00 | first differences: organisation≠un, organisation≠un, KOR≠chair, chair≠KOR |
| S/PV.9271 | 4 / 4 | 0.75 | 0.99 | 0.98 | first differences: organisation≠un |
| S/PV.9283 | 14 / 14 | 1.00 | 1.00 | 1.00 |  |
| S/PV.9296 | 24 / 24 | 0.92 | 0.98 | 1.00 | first differences: organisation≠CHE, organisation≠GHA |
| S/PV.9306 | 19 / 19 | 0.95 | 0.97 | 1.00 | first differences: JPN≠un |
| S/PV.9315 | 36 / 33 | 0.96 | 0.98 | 1.00 | labels that look like countries but matched none: Vice-President |
| S/PV.9325 | 19 / 19 | 0.95 | 0.95 | 1.00 | first differences: GAB≠JPN, JPN≠GAB |
| S/PV.9338 | 19 / 20 | 0.97 | 0.93 | 1.00 | first differences: USA≠ALB, MLT≠USA, CHN≠MLT, BRA≠CHN |
| S/PV.9350 | 17 / 17 | 1.00 | 0.99 | 1.00 |  |
| S/PV.9361 | 24 / 24 | 1.00 | 0.92 | 1.00 |  |
| S/PV.9373 | 21 / 21 | 1.00 | 1.00 | 1.00 |  |
| S/PV.9384 | 18 / 18 | 1.00 | 0.98 | 1.00 |  |
| S/PV.9393 | 21 / 21 | 1.00 | 0.98 | 1.00 |  |
| S/PV.9406 | 31 / 31 | 1.00 | 0.99 | 1.00 |  |
| S/PV.9417 | 20 / 20 | 1.00 | 0.98 | 1.00 |  |
| S/PV.9425 | 18 / 18 | 1.00 | 0.99 | 1.00 |  |
| S/PV.9438 | 20 / 20 | 0.95 | 0.99 | 1.00 | 13 members listed (expected 14 besides the President) |
| S/PV.9451 | 32 / 32 | 1.00 | 0.98 | 1.12 |  |
| S/PV.9462 | 35 / 35 | 0.91 | 0.99 | 1.00 | 13 members listed (expected 14 besides the President) |
| S/PV.9475 | 36 / 36 | 1.00 | 0.95 | 1.00 |  |
| S/PV.9485 | 30 / 30 | 1.00 | 0.96 | 1.00 |  |
| S/PV.9499 | 20 / 20 | 1.00 | 0.99 | 1.05 |  |
| S/PV.9509 (Resumption 1) | 79 / 79 | 1.00 | 0.99 | 1.02 |  |

## 2016

The UN-record parser (`wcs.sources.undocs`, parser version 4) compared with the Security Council corpus on 25 meetings of 2016, chosen evenly through the year.

* Speakers: speeches after merging consecutive speeches by the same speaker, ours / the corpus's.
* Order: how closely the sequence of speakers matches (1.00 = identical).
* Text: average word-for-word similarity of the first 400 words of each matched speech.
* Words: total words, ours as a share of the corpus's.

Parsed: 25 of 25. Median order 1.00, median text 0.96, median words 1.00.

| Meeting | Speakers | Order | Text | Words | Notes |
|---|---|---|---|---|---|
| S/PV.7600 | 5 / 5 | 1.00 | 0.92 | 0.99 |  |
| S/PV.7610 | 86 / 87 | 0.99 | 0.96 | 1.00 | first differences: un≠chair, chair≠un, PSE≠chair, chair≠PSE |
| S/PV.7620 | 30 / 31 | 0.98 | 0.94 | 1.00 | first differences: SDN≠chair, chair≠SDN, ERI≠chair, chair≠ERI |
| S/PV.7629 | 105 / 103 | 0.95 | 0.98 | 1.00 | first differences: organisation≠un, organisation≠un, organisation≠un, VAT≠CHE |
| S/PV.7638 | 17 / 17 | 1.00 | 0.97 | 1.00 |  |
| S/PV.7649 | 9 / 9 | 1.00 | 0.98 | 1.00 |  |
| S/PV.7664 | 12 / 12 | 1.00 | 0.98 | 1.00 |  |
| S/PV.7672 | 6 / 6 | 1.00 | 1.00 | 1.00 |  |
| S/PV.7683 | 47 / 48 | 0.99 | 0.97 | 1.00 | no meeting date on the first page |
| S/PV.7690 | 146 / 145 | 0.98 | 0.93 | 1.00 | first differences: un≠organisation, VAT≠IRQ, IRQ≠ISR, ISR≠COL |
| S/PV.7701 | 11 / 11 | 1.00 | 0.96 | 1.00 |  |
| S/PV.7708 | 5 / 5 | 1.00 | 0.96 | 1.00 |  |
| S/PV.7719 | 5 / 5 | 1.00 | 0.97 | 1.00 |  |
| S/PV.7732 | 5 / 5 | 1.00 | 0.96 | 1.00 |  |
| S/PV.7743 | 8 / 7 | 0.80 | 0.77 | 1.00 | first differences: EGY≠GBR, chair≠EGY, GBR≠RUS, RUS≠USA |
| S/PV.7753 | 131 / 131 | 0.98 | 0.95 | 1.00 | first differences: LUX≠AGO, un≠organisation |
| S/PV.7765 | 5 / 5 | 1.00 | 0.97 | 1.00 |  |
| S/PV.7774 | 38 / 38 | 0.95 | 0.97 | 1.00 | first differences: organisation≠UKR, organisation≠SEN |
| S/PV.7781 | 7 / 7 | 1.00 | 0.96 | 0.99 |  |
| S/PV.7791 | 5 / 5 | 1.00 | 0.90 | 1.00 |  |
| S/PV.7800 | 5 / 5 | 1.00 | 0.95 | 1.00 |  |
| S/PV.7810 | 4 / 4 | 1.00 | 0.97 | 0.99 |  |
| S/PV.7818 | 125 / 125 | 0.98 | 0.99 | 1.00 | first differences: organisation≠un, organisation≠VAT, un≠organisation |
| S/PV.7826 | 22 / 22 | 1.00 | 0.90 | 1.00 |  |
| S/PV.7834 | 21 / 21 | 1.00 | 0.95 | 1.00 |  |

## The General Debate (General Assembly records)

The same parser reads the General Assembly's records for the General Debate (`wcs.sources.unga`). There is no corpus
of its rights of reply to compare against, and the corpus's statements are the delegations' texts rather than the
records, so these are checks of coverage and of samples:

* Statements, 79th session (2024). All 11 debate meetings found through the catalogue and parsed: 192
  statements, one for every Member State that spoke, plus the State of Palestine, the Holy See and the European
  Union. The four Member States without one (Afghanistan, Brunei Darussalam, Myanmar, and the Democratic People's
  Republic of Korea, which spoke only in reply) are introduced nowhere in the records. 116 statements by heads of
  State or Government, 68 by ministers, 6 by heads of delegation.
* Rights of reply, 2000-2024 (sessions 55-79). 466 replies from 355 debate meetings, 8 to 29 a session. Twelve
  drawn at random were all replies, each opening by saying so or answering a named delegation. Points of order and
  one-line exchanges with the chair are left out.
* Rights of reply, 1993-1999 (sessions 48-54). The records of these years are printed in two columns, which
  come out of the PDF in the wrong order and with bold names spaced out ("M r . S m i t h"); the parser puts the
  columns back in order. 235 replies: 2 in 1993, then 17 to 71 a session. Fifty modern records read the same as
  before, but for one character. Samples from 1998 were all replies, with the right speaker and country.
* Older records. The records of 1991-1993 (sessions 46-48) are scans whose recognised text is too poor to read
  ("Af46lW.4", "?orty-sixth sassion"): none of 1991's or 1992's debate meetings parse. About 25 meetings of 1994-1999
  don't parse either, and are listed by the backfill.
* Virtual sessions. In 2020 (and partly 2021) statements were shown as recorded videos: the record holds a
  delegate's few words introducing each one, and prints the statement itself in an annex after the meeting
  ("Annex I" or "Annex 1", a heading such as "Address by His Holiness Pope Francis", a note of the original language
  and who translated it, then the text). The annexes are read (`verbatim.read_annexes`): each becomes the country's
  statement, its country taken from the heading's post (or the Pope's name, for the Holy See), labelled as the
  delegation's text. Checked on 2020: 187 statements, one per country (154 from annexes). The pages of some of these
  records come out of order, which can put a heading on the wrong speech (India's right of reply under Tonga's Prime
  Minister's heading), so a heading that names another country than the speaker who follows is not trusted (19 in
  2020, one in 2021, none since). The corpus supplies the statements for 2020 and 2021; this matters if a future
  session is held virtually.

## The General Assembly's plenary record

The same parser reads the Assembly's other plenary meetings ([decision 31](DECISIONS.md#31-the-rest-of-the-general-assemblys-plenary-record-with-explanations-of-vote)).
There is no corpus of them to compare against, so on 22 November 2026 the records below were parsed and the share of
each record's words that went into speeches measured, the speakers checked against the record by eye, and the
explanations of vote counted:

| Record | Year | Speeches | Speakers matched to a country | Share of words | Notes |
|---|---|---|---|---|---|
| A/47/PV.72 | 1992 | 0 | 0 | 0 | A scan: no speeches found |
| A/48/PV.85 | 1993 | 240 | 53 | | Speakers' names and headings in capitals ("The PRESIDENT"), read as speeches: not usable |
| A/49/PV.85 | 1994 | 14 | 13 of 13 | 1.00 | Two columns, put back in order |
| A/50/PV.60 | 1995 | 28 | 21 of 21 | 1.02 | |
| A/52/PV.60 | 1997 | 21 | 19 of 19 | 1.00 | |
| A/60/PV.69 | 2005 | 112 | 20 of 24 | 0.97 | Three list headings read as speakers; taken as the President's words |
| A/70/PV.82 | 2015 | 104 | 23 of 26 | 0.96 | The others the European Union and the Secretariat |
| A/79/PV.46 | 2024 | 37 | 20 of 22 | 1.00 | |
| A/ES-10/PV.41 | 2023 | 48 | 39 of 40 | | |
| A/ES-11/PV.5 | 2022 | 53 | 38 of 42 | | The others the European Union, the Sovereign Order of Malta and the Secretariat |
| A/80/PV.1 | 2025 | 10 | | | The opening meeting: the President, the Secretary-General and one other |

The explanations of vote placed on these records are in [DATA.md](DATA.md#the-general-assemblys-plenary-record). The
tests read real record text of A/79/PV.46 and A/ES-11/PV.5 (`tests/fixtures/plenary/`).

## Words and lines (parser version 4, 3 December 2026)

An outside review of the live site on 3 December 2026 found sentences put out of order and words broken in
statements read from the UN's records ("sovereignty, territorial integrity and political / Eritrea firmly believes
that respect for the / independence of States", "attenti on", "UnderSecretary-General", "NordicBaltic"). Fourteen
records were read again with the changes (A/49/PV.10, A/52/PV.20, A/76/PV.102, A/79/PV.12, A/ES-11/PV.5, S/PV.9018,
S/PV.9546, S/PV.9578, S/PV.9660, S/PV.9767, S/PV.9816, S/PV.10110, S/PV.10162 and S/PV.10187), with the same speakers
in the same order and 394 passages changed, all of them read:

* Two justified lines whose pieces the PDF interleaves are read top to bottom. This had put the second line of a
  paragraph before its first, in most statements of some records (a speech's opening paragraph most often).
* A hyphen at the end of a line is kept. The records break lines at a hyphen far more than inside a word: of the
  line-end hyphens before a small letter, 90 were words found with their hyphen elsewhere in the same record and 2
  were found without it. The parser had dropped every one ("seventyseventh", "selfdefence", "longoverdue",
  "SecretaryGeneral" where the next line began with a capital). A hyphen is dropped only where the record has the word
  without it and never with it, or where neither piece is a word of its own in the record and the second is a word's
  ending ("oppres-sion", "demon-strations"), the only two such words in the fourteen.
* In records that print a space character between words (every record since about 2000), a space is added between
  two letters only where the gap is a quarter of the font size or more. A letter set a point apart at the end of a
  justified line had split its word ("attenti on", "t he", "conflict -related").

The records keep their own errors: A/79/PV.12 prints a stray "f" before "From" with no space, and it reads "fFrom".
The cached PDFs are parsed again on the next update ([OPERATIONS.md](OPERATIONS.md)), so the stored statements and
the index follow. The Security Council corpus's text (1992 to 2023) is not this parser's and is unchanged.
`tests/test_undocs.py` holds a case of each.

## Security Council votes and the list of vetoes

The reading of votes from the Council's records (`wcs.sources.vote_result`,
[decision 30](DECISIONS.md#30-votes-in-the-security-council-including-vetoes)) is checked against the UN Dag
Hammarskjöld Library's list of vetoes on every update: each veto on the list since the site's Council records begin
must be found in them, with the same permanent members against, and the report says which are not. On 22 November
2026 it was run here on the UN's PDFs of every meeting the list names from 25 February 2022 to 30 October 2026 (23
lines, 24 vetoes including an oral amendment): all found, with the same members against. The tests read real record
text of 2001, 2011, 2020 (a vote by letter), 2023, 2024, 2025 and 2026 (`tests/fixtures/council/`), including a draft
two permanent members voted against (S/2024/239) and one that failed for want of nine votes although three permanent
members voted against it (S/2024/383). The records of 1992 to 2023 on the server are the corpus's text, not read
here; the first build on the server reports how many of the 69 vetoes the list gives since 1992 it finds.

## Real briefings (October 2026)

Twenty-six briefings written by the model on the real record (eight in a first round, eighteen in a second), across
the test set's categories (topics, countries, groups, the General Debate, votes, Comprehensive length), cost about
$3.70 in all, from $0.04 to $0.33 each. None had an invalid citation or an unverified quotation that mattered; the
grey "unsupported" sentences were mostly paraphrase running on past a citation. What they found, and what was
changed:

| Found | Changed |
|---|---|
| Questions about votes got no voting data: resolution titles were matched on the model's search words, ten of them ("territorial integrity, sovereignty ...") needing five hits, so "Aggression against Ukraine" never qualified | Titles are matched on the question's own subject words first, as whole words (substrings let "rise" match "enterprises"); up to six resolutions when votes are asked about, and a vote shown unasked must contain every subject word |
| A country's vote misread from a list of 140 names (Nigeria said not to support ES-11/2; it voted in favour) | Each vote source also lists how the countries quoted in the briefing voted |
| "How has the Holy See voted?" answered only "No records found" | Source titles give an observer State's UN status, and that it does not vote ([decision 6](DECISIONS.md#6-country-names)) |
| Recorded-video introductions from 2020 stored as statements, one under the wrong country | The introductions are left out, and the statements read from the annexes (above) |
| Source titles now name the Group of 77, the Non-Aligned Movement and the OIC, but the instructions forbade groupings beyond the original list | The instructions list them, and say that membership of the G77 or the NAM shows no view: only a statement on the group's behalf does |
| "No recorded-vote data were supplied" and "No statements from permanent members are supplied" greyed as claims | Read as notes about the evidence |
| A Comprehensive briefing ran to about 1,550 words against a target of 700-1,300 | Not changed: it used its length well; watch it |
