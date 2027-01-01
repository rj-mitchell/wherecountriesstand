# Evaluation

How Where Countries Stand is measured against its test set, and what the runs found. The set is
`eval/questions.toml`: 67 questions (the 55 of the first runs below, 9 from the audit of 2 December 2026 and 3 from
the overnight audit of 7 December 2026, decision 57), each with the reading a careful researcher would give it and,
for some, what the evidence must contain. How to run the commands on the server is in
[OPERATIONS.md](OPERATIONS.md#test-runs-with-briefings-written).

- `wcs evaluate` scores how each question is read and what evidence is found. It writes no briefing and costs
  nothing.
- `wcs eval run` also has each briefing written and checked, and reports what the checks found, the spread of
  sources, the time and the cost. It is held to `[eval.thresholds]` in `config/settings.toml`. A run of the whole
  set that meets every threshold is noted as a pass in `passed.jsonl`, beside the runs.

A run never starts without a limit: `[eval] max_cost_usd` in `config/settings.toml` ($10), or `--max-cost`. Once
its spending reaches the limit it stops cleanly between questions: the rest are marked as not asked, the run is
saved, and it does not pass. It says what it spent as it ends, and the run file keeps it (`cost_usd`).

## Search with the plenary record (22 November 2026)

Before the plenary record ([decision 31](DECISIONS.md#31-the-rest-of-the-general-assemblys-plenary-record-with-explanations-of-vote))
joins an index far larger than the samples here, six fixed questions were searched over a development index (the
Security Council's records of seven meetings of 2022 to 2025, by words and with the offline embedder), first alone
(295 passages) and then with ten plenary meetings of 1995 to 2025 (1,008). With the plenary record the questions
that match its debates draw on it, and the others are as they were:

| Question | Before | After |
|---|---|---|
| The war in Ukraine and sovereignty | 8 from the Council (2022, 2025) | 5 from the Council, 3 from the 11th emergency special session (2022) |
| Ceasefire in Gaza and humanitarian access | 8 from the Council (2024) | 4 from the Council, 4 from the Assembly's debate on Palestine (2024) |
| Peaceful settlement of the question of Palestine | 8 from the Council, mostly off the subject | 7 from the Assembly's debate on the question of Palestine (2024), 1 from the Council |
| Nuclear weapons in outer space | 8 from the Council's vote of May 2024 | The same |
| Human rights situation in Myanmar | 8 from the Council on Gaza, all off the subject | China's statement on Myanmar (2015) and Myanmar's own (2022) first |
| Veto of a draft resolution | 8 from the Council's two vetoes of 2024 | 6 of the same, then 2 from the 10th emergency special session |

Each of the ten topic briefings' questions (decision 27) still finds its 12 to 24 records and its votes over the
same index, with plenary statements among them. Run `uv run wcs evaluate` on the server after the backfill, and
`wcs eval run` before the next change to how evidence is found.

## The first baseline on the real archive (19 November 2026)

The owner ran the whole test set on the server on 19 November 2026, in two runs with the same configuration,
`599ae09b95da`. The first stopped at its limit after 33 questions; the second asked the other 22:

```bash
wcs eval run --max-cost 5.5 --record-fixtures /data/eval-fixtures   # the first 33
wcs eval run --only <id> --only <id> …                              # the other 22, each named
```

The runs are `/data/eval/runs/20261119-230110-eval-599ae09b95da.json` and
`/data/eval/runs/20261119-232422-eval-599ae09b95da.json` on the server's data volume. The first kept its
briefings in `/data/eval-fixtures/`, for `wcs eval replay`.

| Figure | First run | Second run | Together |
|---|---|---|---|
| Questions asked | 33 | 22 | 55 of 55 |
| Briefings written | 33 | 15 | 48 |
| Answers of "no records" | 0 | 7 | 7 |
| Errors | 0 | 0 | 0 |
| Grounded ratio (mean) | 0.918 | 0.91 | |
| Citations | 499, none not found in their source | 268, none not found | 767, none not found |
| Unsupported sentences | 49; 69.7% of briefings have at least one | 18; 73.3% of briefings | 67 |
| Quotations | 417; 4 not found word for word | 200; all word for word | 617; 4 not found word for word |
| Loaded words | 2; 6.1% of briefings | 2; 13.3% of briefings | in 4 briefings |
| Sources for a briefing (mean) | 23.06, from 3.39 groups; 58% from the largest group | 23.93, from 4.67 groups; 40.8% from the largest | |
| Time to the first word | median 4,061 ms; 95th percentile 13,082 ms | median 4,007 ms; 95th percentile 6,898 ms | |
| Time to the end | median 12,681 ms; 95th percentile 20,850 ms | median 13,238 ms; 95th percentile 15,994 ms | |
| Cost | $5.502, or $0.1667 a question | $2.895 | $8.40 |
| Tokens | 2,480,157 in and 59,569 out; 173,952 read from the cache and 5,436 written to it | 1,325,746 in and 29,865 out | |
| Met every expectation | 97% of questions | 95.5% of questions | |

No question ended in an error, and every citation was found in its source.

Neither run passes. The first stopped at its limit, and 4 of its 417 quotations were not found word for word. The
threshold for those (`max_unverified_quotations`) is 0 on purpose, so a run does not pass whenever even one
quotation is not word for word. The checks flag each such quotation to the reader, so none is shown as exact. The
second found every quotation word for word, but a run of part of the set is never noted as a pass.

The seven answers of "no records" are the six questions named `none-…`, which ask about something the record
does not hold, and `vatican-vote`. The Holy See is an observer at the UN and does not vote, which the test set accepts.

The whole set cost $8.40, about 15 cents a question: about twice a question on Where MPs Stand. The models and
prices are the same. The difference is what the model reads: about 75,000 tokens of sources a question here,
against about 42,000 there, because UN statements are long. Sending only the relevant part of each long statement
is the first candidate for the weekly improvement routine, to be judged against this baseline. The limit for a run
is now $10, so that the whole set fits in one run with a margin.

These two runs are what later runs are compared against, and so is the weekly routine of improving the site
(wts-core's [docs/IMPROVING.md](https://github.com/rj-mitchell/wts-core/blob/main/docs/IMPROVING.md)). On the
server:

```bash
wcs eval compare /data/eval/runs/20261119-230110-eval-599ae09b95da.json /data/eval/runs/<the new run>.json
```

## Trying another model

To see whether another model writes better briefings, run the test set with it in place of the briefing model
(`[answer] model`), without changing the site. The command copies the settings into the container's `/tmp`,
changes that one line in the copy, and points the run at the copy with `WCS_CONFIG`; everything else, including
the model that reads questions, stays as it is. The run is filed under its own configuration id, so `wcs eval
compare` sets it beside a run with the site as it stands. The copy is also given the model's price table
(`[usage.models."<name>"]`, the figures of Where MPs Stand's `config/settings.toml`): this file names only the
models the site calls, and a test run with a model that has no table is not refused but costed at the file's base
prices, so with a dearer model its limit would count too little.
With the larger model, `claude-opus-5-6`, a run of the whole set costs about $17, twice the briefing model's $8.40:

```bash
cd /opt/wherecountriesstand/deploy
docker compose run --rm -T app sh -c 'cp -r config /tmp/trial && sed -i "s/^model = \"claude-sonnet-5-6\"/model = \"claude-opus-5-6\"/" /tmp/trial/settings.toml && grep -q "^model = \"claude-opus-5-6\"" /tmp/trial/settings.toml && printf "\n[usage.models.\"claude-opus-5-6\"]\nprice_input_per_mtok = 4.0\nprice_output_per_mtok = 20.0\nprice_cache_read_per_mtok = 0.2\n" >> /tmp/trial/settings.toml && WCS_CONFIG=/tmp/trial/settings.toml wcs eval run --max-cost 20'
```

The copy goes when the container does. Nothing the site serves changes: moving the site to another model is a
change to `config/settings.toml`, made only after the comparison. (Opus 5.6, unlike the
Sonnet models, needs an account whose data the provider may keep for 30 days.)

## The runs of 30 November 2026: low effort

The whole set twice, back to back: as the site stands (`summary_effort` and `query_parse_effort` both "medium";
configuration `1ddd72a40c8c`), then with both "low" (configuration `b4daed082b9f`), the second made with a copy of
the settings as [Trying another model](#trying-another-model) shows. The runs are
`/data/eval/runs/20261130-201844-eval-1ddd72a40c8c.json` and `/data/eval/runs/20261130-202945-eval-b4daed082b9f.json`.

| Figure | Medium | Low |
|---|---|---|
| Questions asked | 55 of 55; 49 written, 6 "no records" | the same |
| Grounded ratio (mean) | 0.763 | 0.861 |
| Citations not found in their source | none | none |
| Quotations not found word for word | 2 | 3 |
| Sentences with no citation | 119 | 84 |
| Loaded words | 8 | 2 |
| Questions read as expected | 94.5% | 90.9% |
| Time to the first word | median 3.2 s; 95th percentile 10.9 s | median 3.2 s; 95th percentile 7.0 s |
| Time to the end | median 12.2 s; 95th percentile 19.4 s | median 11.9 s; 95th percentile 15.1 s |
| Cost | $7.44, or $0.135 a question | $7.54, or $0.137 a question |

Written at low effort, the briefings were better grounded, with fewer sentences left without a citation and fewer
loaded words, and the slowest were four seconds quicker; the cost was the same. Read at low effort, three questions
were read less well than at medium (`us-china-taiwan` lost a country, `p5-veto` the request for votes, `sc-haiti` a
group) and one better (`sc-reform`). So the next run keeps "medium" for reading the question and "low" for writing,
and is compared with the first of these, the baseline for [source excerpts](#trying-source-excerpts) too.

### The confirming runs: low effort for writing, and source excerpts

Two more runs that evening, back to back, both writing at low effort and reading at medium: as the site stands
otherwise (configuration `12ce94086998`; `/data/eval/runs/20261130-221520-eval-12ce94086998.json`), then with
[source excerpts](#trying-source-excerpts) of 900 words (configuration `4c4c12332c02`;
`/data/eval/runs/20261130-222615-eval-4c4c12332c02.json`).

| Figure | Medium (baseline) | Low for writing | Low for writing, excerpts of 900 words |
|---|---|---|---|
| Grounded ratio (mean) | 0.763 | 0.818 | 0.800 |
| Sentences with no citation | 119 | 100 | 97 |
| Loaded words | 8 | 5 | 0 |
| Quotations not found word for word | 2 of 594 | 13 of 602 (11 in one briefing, `oic-gaza`) | 6 of 620 (one or two in each of five) |
| Questions read as expected | 94.5% | 94.5% | 94.5% |
| Time to the first word | median 3.2 s; 95th percentile 10.9 s | median 3.0 s; 95th percentile 5.3 s | median 3.3 s; 95th percentile 7.1 s |
| Time to the end | median 12.2 s; 95th percentile 19.4 s | median 11.4 s; 95th percentile 14.7 s | median 11.7 s; 95th percentile 15.8 s |
| Tokens read | 3,315,404 | 3,340,934 | 2,153,097 |
| Cost | $7.44, or $0.135 a question | $7.43, or $0.135 a question | $5.08, or $0.092 a question |

Low effort for writing is better grounded than medium and quicker, as in the first pair, so the site writes at low
effort from 1 December 2026 (`[answer] summary_effort`). Excerpts read 36% fewer tokens and cost a third less a
question, with briefings as well grounded and every question read the same; they had a few more quotations not
found word for word than the baseline, each flagged to the reader as such. They stay off until the owner decides,
and until the source card and the methodology page say what an excerpt is (decision 32).

## Trying source excerpts

To see whether briefings are as good when the model is sent only the relevant part of each long statement
([decision 32](DECISIONS.md#32-source-excerpts-built-and-switched-off)), run the test set with
`[answer] source_excerpt_words` set, without changing the site. As for another model, the command copies the
settings into the container's `/tmp`, changes the copy, checks that each changed line is there, and points the run
at the copy with `WCS_CONFIG`. The copy also sets `summary_effort = "low"`, the configuration to be confirmed next,
and the command checks that `query_parse_effort` is still `"medium"`. With a limit of 900 words:

```bash
cd /opt/wherecountriesstand/deploy
docker compose run --rm -T app sh -c 'cp -r config /tmp/trial && sed -i -e "s/^source_excerpt_words = 0/source_excerpt_words = 900/" -e "s/^summary_effort = \"medium\"/summary_effort = \"low\"/" /tmp/trial/settings.toml && grep -q "^source_excerpt_words = 900" /tmp/trial/settings.toml && grep -q "^summary_effort = \"low\"" /tmp/trial/settings.toml && grep -q "^query_parse_effort = \"medium\"" /tmp/trial/settings.toml && WCS_CONFIG=/tmp/trial/settings.toml wcs eval run'
```

The run is limited to `[eval] max_cost_usd` ($10), as any run is, and should cost less than the baseline's. It is
filed under a configuration id of its own, because both changed settings are part of the configuration. Compare it
with the baseline of 30 November 2026 (configuration `1ddd72a40c8c`: 55 questions, a grounded ratio of 0.763, $0.135
a question and a median of 3.2 seconds to the first word); a run's file name ends with its configuration id:

```bash
docker compose run --rm -T --no-deps app ls /data/eval/runs
docker compose run --rm -T app wcs eval compare /data/eval/runs/<the baseline run>-eval-1ddd72a40c8c.json /data/eval/runs/<the new run>.json
```

Look first at the citations not found, the quotations not found word for word and the grounded ratio: the checks
read the excerpts the model was given, so a claim or quotation drawn from a part that was not sent shows there.
Then at the cost and the time to the first word.

What to expect of the cost: the 384 General Debate statements of the 80th and 81st sessions that come with the
repository (`data_static/gd_website/`) average 2,124 words, and 377 of them are over 900. Taking each of their 4,037
passages in turn as the one the search matched, an excerpt of at most 900 words holds 877 words on average where the
whole statement holds 2,459: 64% fewer. Security Council statements are shorter, so fewer of them are cut.

The copy goes when the container does, and nothing the site serves changes: turning excerpts on for readers is a
change to `config/settings.toml`, made only after the comparison, with what decision 32 says must come first.

## The audit run of December 2026

Once, with the owner's promotional credit: 109 realistic questions of the kinds the test set covers least (single
countries across every region, a country with no subject, pairs, groups, the Security Council and vetoes, named
resolutions and symbols, particular votes, older years, recent months, people, vague, loaded and follow-up
questions, questions in French, Spanish, Portuguese and Arabic, and questions the record holds nothing or little
on), in `eval/audit-2026-12.toml`, put to the real pipeline with every briefing kept, for review. Its `expect` lists
only what a question plainly asks for, and only that is checked; many carry a `note` of what to look at. The file is
not the test set. Where MPs Stand's `deploy/audit-2026-12.sh` runs it, mounted over `eval/questions.toml` for that
run only.

### The audit run of 2 December 2026: what it found, and what changed

The run is `/data/eval/runs/20261202-081153-eval-12ce94086998.json` (configuration `12ce94086998`), with its
briefings in `/data/eval/audit-fixtures/`. Each question was then read by hand, from the briefing, its sources and
its checks, and judged good, weak but acceptable, or faulty by the kind of fault.

| Figure | As reported | Read again |
|---|---|---|
| Questions | 109: 90 written, 6 "no records", 13 not asked | the 13 were never asked: the run reached its limit (`--max-cost 15`) after 96, and questions are asked in the file's order, so the last 13 (every `none-` and `thin-` question) were left out and nothing about them is known |
| Questions read as expected | 0.74 (71 of 96) | 0.94 (90 of 96): 19 failed only on filters their `expect` never named (`date_from` 10, `sources` 6, `wants_votes` 6, `date_to` 4, `groups` 1, `countries` 1), because the checker held the audit file to the test set's rule that a filter left out must be empty |
| Quotations not found word for word | 9 | 4 the model's (a word changed in two; two made up, in `portuguese-brazil-council-reform` and `venezuela-this-year`), 2 from ligatures in the source text (`marshall-islands-nuclear-legacy`), 1 an OCR page number inside the source text (`resolution-1973-against`), 2 the shared quotation check pairing a short scare quote ("hates", "green") with the next quotation mark |
| Loaded words | 5 | 2: three were "the West Bank" (twice) and "sanctions regime", flagged in error |
| Grounded ratio (mean) | 0.844 | five briefings near 0 (`hungary-eu-votes` 0.0, `ukraine-war-lowercase` 0.0, `us-russia-syria` 0.07, `kenya-haiti-mission` 0.08, `arab-countries-normalisation` 0.15): their citations are hung on empty blocks or on a sentence's trailing words, so nearly every claim reads as unsupported |
| Cost | $15.05: $0.157 a question, 71,000 tokens read a question | whole statements are sent (decision 32's excerpts are off); the dearest read 240,000 (`apartheid-1980s`), 211,000 (`suez-1956`) and 169,000 (`this-years-general-debate`) tokens |

Of the 96 asked: 49 good, 18 weak but acceptable, 28 faulty and 1 whose expectation was wrong (`symbol-es-11-1`:
ES-11/1 was adopted in 2022, as the plan read it). The faults by kind: the writing 9 (the five citation failures
above, two made-up quotations, two quotations with a word changed); the search 9 (a group's own statements capped at
two, 4; a vote named by its symbol not found, 2; a country's vetoes not found, 2, `us-gaza-vetoes-count` and
`france-veto-alone`; a named person's statements not searched for, 1, `person-zelensky-council` with one of his among
24); the question read wrongly 5 (`india-china-council-reform` named neither country; `council-guests-ukraine` set
neither the Council nor its guests and wrote "No records" over 24 sources; `loaded-america-protects-israel` made the
United States the only speaker, so no Israeli source; two follow-ups with nothing before them answered with
confidence on no subject); the checks 3 (ligatures in `marshall-islands-nuclear-legacy`, a scare quote in `loaded-un-hates-israel` and
`person-trump-2025`); the data 1 (the Soviet
Union); a source's text 1 (the OCR page number).

The suspicion that a cap of two passages a speaker or a country starves wide questions was **rejected** for wide
questions and for one country: a countries filter lifts the caps (`serbia-kosovo` had 24 sources from Serbia), and
questions across many countries had 13 to 25 countries among their 24 sources. It was **confirmed** for a group
asked by name: every statement made on behalf of the EU, the G77, the OIC or the NAM counted as one "country", so
each briefing had at most two of the group's own statements (`eu-gaza-line` 2 of 24, `g77-loss-and-damage` 1,
`oic-islamophobia` 2, both on counter-terrorism, `nam-palestine` 2), and said so ("no OIC-wide statement on
Islamophobia").

What changed (each with tests; nothing in the thresholds):

- **The audit file's expectations** are checked only on the filters they name (`only_listed = true` in
  `eval/audit-2026-12.toml`, read by `wcs.evaluate.only_listed`); the test set keeps its rule. Checked by rescoring
  the recorded run: 0.74 to 0.94.
- **A group's own voice** (decision 39): when a question restricts speakers to a group that speaks as itself, its
  own statements are searched for and take up to a quarter of the places. Checked by unit and engine tests; the
  search runs on the server's index, so the live run below confirms it.
- **The Soviet Union**: the General Debate corpus files it as RUS. A statement before 24 December 1991 under RUS is
  now the Soviet Union's (SUN), at import and when read, and a SUN filter finds it (`Countries.seat_holder`).
  Seen in the audit: `ussr-usa-1962` found no Soviet source, and `suez-1956` and `partition-1947-vote` labelled
  Shepilov and Vyshinsky "Russian Federation". The index's group lists for those statements change only when the
  General Debate corpus is imported again.
- **Votes named by their symbol** (S/RES/2728 (2024), S/2024/312, A/RES/ES-11/1) are looked up by the symbol, whatever
  the question's words and dates, and put first among the votes. Checked by tests on the fixture votes.
- **Ligatures** (ﬁ, ﬂ and the rest) are written as letters before a statement is sent and checked. Checked by
  replaying the recorded briefings: `marshall-islands-nuclear-legacy` 2 quotations not found to 0, nothing else
  changed.
- **Loaded words**: "the West Bank" (and the West's other places: Africa, the Balkans …) and a "sanctions regime"
  (and other regimes of rules) are no longer flagged. Checked by replay over all 90 briefings: 5 to 2, and no
  other report differs.

Not fixed: the five briefings with citations on empty blocks or trailing words, and the made-up quotations (the
writer; a prompt change needs a live run to judge); the question read wrongly in five (the reader; the same); a
country's vetoes and a named person's statements (searching by country in the votes and by speaker are larger
changes); the scare-quote pairing (in wts-core's shared quotation check). Cost: excerpts of 900 words (decision 32)
would send 44% fewer words of the audit's sources, about $0.06 a question; they are the owner's decision, and the
trial of 30 November 2026 found them as well grounded.

Eight of the worst questions are in the test set (`eval/questions.toml`, at its end). The confirming run asks only
the questions that a live run alone can settle, most useful first, from `eval/confirm-2026-12.toml`; it costs
about $3.50 at the audit's measured costs, and can be cut anywhere with `--max-cost`:

```bash
git -C /opt/wherecountriesstand fetch -q origin main && git -C /opt/wherecountriesstand show origin/main:eval/confirm-2026-12.toml > /root/confirm-countries.toml
cd /opt/wherecountriesstand/deploy && docker compose run --rm -T --name confirm-countries -v /root/confirm-countries.toml:/app/eval/questions.toml:ro app wcs eval run --max-cost <dollars> --record-fixtures /data/eval/confirm-fixtures
```

Before it, a free check of the search changes on the real index (no model: the questions are read by the offline
reader): `docker compose run --rm -T app wcs evaluate --no-save --only ussr-usa-1962 --only symbol-s-res-2728 --only
symbol-draft-s-2024-312`, where `ussr-usa-1962` should find a source from SUN, and both symbols a vote.

### The confirming run of 2 December 2026

The 28 questions of `eval/confirm-2026-12.toml`, after the changes above (`/data/eval/runs/20261202-222017-eval-12ce94086998.json`,
briefings in `/data/eval/confirm-fixtures/`): 20 written, 8 "no records", expectations met 0.857, grounded ratio
0.784, 3 of 230 quotations not found word for word, 1 loaded word, $2.82 ($0.10 a question; the six questions that
found nothing cost nothing). Each briefing was read against what the file says to look for.

| What was tested | Result |
|---|---|
| A group's own voice (decision 39) | **Confirmed.** Statements made on the group's behalf among 24 sources: EU 2 to 6, G77 1 to 4, NAM 3 to 6, OIC 2 to 3 (the index seems to hold few OIC statements on Islamophobia). Each briefing now opens its groups with the group's own statements and no longer says they are missing; `eu-gaza-line` is grounded 1.0 (was 0.65). |
| Votes named by their symbol | **Confirmed.** Both briefings give the vote's full tally, country by country. But `symbol-s-res-2728` was also sent six of the Council's latest votes (Haiti, Sudan and others): the letters "res" of the symbol matched every resolution's title. Fixed (below). |
| The 13 questions never asked | The six `none-` questions: five found nothing and said "No records" at no cost; `none-ussr-council-1995` was read as the Russian Federation, and the briefing says so ("The question refers to the USSR, but the records name the Russian Federation"), which the question's note accepts. Of the seven `thin-` questions: `human-rights-council-xinjiang` good (it says no record is a Human Rights Council meeting); `secretary-general-gaza` "no records" over 24 countries' statements, right, as the record holds no statement by the Secretary-General; `ai-resolution-vote` weak but acceptable (four votes on resolutions about artificial intelligence, and resolution 79/325 noted as adopted by consensus); `nauru-deep-sea-mining` right in substance but grounded 0.0 (below); `west-papua` weak (each quotation written twice, and a source fault below); `falklands-1982-council` wrong: "no records" with nothing found, though the Council's votes of 1982 are held (the vote search's words, "falklands war", are not in "Falkland Islands (Malvinas)"; not fixed); `zionism-1975-reasons` doubtful: "no records" over four votes and no statement, and a briefing that finds nothing is not kept, so its text cannot be read. So of the 8 "no records", 6 are right, 1 wrong and 1 doubtful. |
| The nine faults not fixed | The question read wrongly: `india-china-council-reform` read right this time (India 12 sources, China 9); `council-guests-ukraine` still not read as the Council's guests, but written well from them; `loaded-america-protects-israel` again kept to the United States, and its only vote was a draft of 2017 vetoed by China and Russia (the vote part is fixed below). Citations on empty blocks or trailing words: gone from `hungary-eu-votes` (0.0 to 0.76), `ukraine-war-lowercase` (0.0 to 0.96) and `us-russia-syria` (0.07 to 0.65), back in `kenya-haiti-mission` (0.03) and new in `thin-nauru-deep-sea-mining` (0.0): 2 of 20 briefings here, 5 of 90 in the audit, so a habit of the model's at about one briefing in ten, not of particular questions. Quotations: no made-up quotation this time; `venezuela-this-year` changed a word ("perpetrated" for the record's "perpetuated"), as did `nam-palestine` ("does not constitute" for "not constituting"). |

The three quotations not found: two are the model's (above); the third (`council-guests-ukraine`) is quoted rightly,
but the record's text has words broken by spaces ("again st Ukraine"), as the document's text layer gives them. The
loaded word is "a regime" in a heading of `thin-nauru-deep-sea-mining`, meaning the seabed's rules; arguable, and left.
A source fault: in `thin-west-papua`, India's right of reply of 25 September 2017 (A/72/PV.23) runs on into the next
speaker's, Indonesia's on Papua, so Indonesia's words are given as India's; the reply was read from the record
without the line naming the next speaker, and needs looking at in that record. No regression was found.

Changed after the confirming run (each with tests):

- **A symbol is no search word**: a document symbol in a question ("S/RES/2728 (2024)") is taken out of the words
  votes are found by, and "res" is a stop word, so a vote named by its symbol comes without the Council's latest votes.
- **Vetoes by who cast them** (decision 40): a question about vetoes that names a country finds the drafts that country
  vetoed, those on its subject first, over the whole record when the question gives no dates.
- **The built-in reading** (used when the model's reading fails, and by the free `wcs evaluate`) takes a symbol as a
  question about that vote: it wants votes, a Council symbol is the Council's, and a draft's symbol gives its year.
  The free check had read `symbol-s-res-2728` with no Council filter and `symbol-draft-s-2024-312` as the last ten
  years with no votes.
- `france-veto-alone` joins the test set, so that `wcs evaluate --only france-veto-alone` shows, at no cost, whether
  France's vetoes are found on the real record.

A further paid run would teach little now. The three changes above are checked free on the server, after they are
deployed: `docker compose run --rm -T app wcs evaluate --no-save --only france-veto-alone --only symbol-s-res-2728
--only symbol-draft-s-2024-312` should read all three right, find France's vetoes, and find one vote for each symbol.
The citation habit comes in about one briefing in ten, so a run of $2 (about 15 questions) could not tell a change
from chance; it is worth a run only with a change to the writer's instructions, judged over the whole test set.
