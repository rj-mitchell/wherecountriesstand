from datetime import date

import pyarrow as pa
import pyarrow.parquet as pq
from wts_core.checks import Segment

from wcs.engine import Filters
from wcs.rag.checks import LOADED_WORDS, VERIFIER
from wcs.rag.pipeline import AskRequest, Pipeline, answer_once
from wcs.rag.query_parse import QueryPlan, parse_offline
from wcs.rag.sources import blocks_for, build_sources, record_source, speaker_label
from wcs.reference.countries import countries
from wcs.store.parquet import VOTE_SCHEMA, votes_path
from wcs.votes import VoteFinder, terms

TODAY = date(2026, 10, 24)


def test_offline_plan():
    p = parse_offline("How have small island States spoken about climate finance since 2015?", countries(), TODAY)
    assert p.filters.groups == ["sids"] and p.filters.date_from == date(2015, 1, 1)
    assert "climate finance" in p.search_text and "small island" not in p.search_text
    p = parse_offline("What did France and Brazil say in the Security Council about Haiti?", countries(), TODAY)
    assert set(p.filters.countries) == {"FRA", "BRA"}   # Haiti is the subject, not a speaker
    assert "haiti" in p.search_text
    assert p.filters.sources == ["sc"]
    p = parse_offline("How did EU members vote on Ukraine between 2022 and 2024?", countries(), TODAY)
    assert p.filters.groups == ["eu"] and p.wants_votes
    assert p.filters.date_from == date(2022, 1, 1) and p.filters.date_to == date(2024, 12, 31)
    p = parse_offline("What have African States said about Security Council reform since 2015?", countries(), TODAY)
    assert p.filters.sources == [] and p.filters.groups == ["region:africa"]
    assert "security council reform" in p.search_text
    p = parse_offline("What has been said about peacekeeping?", countries(), TODAY)
    assert p.filters.date_from == date(2016, 1, 1)   # the last ten years by default


def test_subjects_are_not_speakers():
    """Found by the test set (eval/questions.toml): countries and groups named as the subject are search words."""
    c = countries()
    for q in ("How has the Security Council discussed the war in Sudan?",
              "How have countries voted on ending the United States embargo against Cuba?",
              "What did countries say about chemical weapons in Syria in 2013?"):
        assert parse_offline(q, c, TODAY).filters.countries == [], q
    p = parse_offline("What has China said about the South China Sea?", c, TODAY)
    assert p.filters.countries == ["CHN"]                       # once, as the speaker
    p = parse_offline("What has the Russian Federation said about NATO enlargement?", c, TODAY)
    assert p.filters.groups == [] and p.filters.countries == ["RUS"]
    assert parse_offline("What have NATO members said about Ukraine?", c, TODAY).filters.groups == ["nato"]
    p = parse_offline("How has Brazil argued for a permanent seat on the Security Council?", c, TODAY)
    assert p.filters.sources == []
    p = parse_offline("What did countries say about COVID-19 vaccine equity in 2020 and 2021?", c, TODAY)
    assert (p.filters.date_from, p.filters.date_to) == (date(2020, 1, 1), date(2021, 12, 31))
    assert parse_offline("What has been said about Quidditch?", c, TODAY).search_text == "quidditch"


def test_short_country_words_need_a_capital():
    p = parse_offline("Did any country chad about reform?", countries(), TODAY)
    assert "TCD" not in p.filters.countries
    p = parse_offline("What has Chad said about the Sahel?", countries(), TODAY)
    assert "TCD" in p.filters.countries


def test_plan_round_trip():
    p = parse_offline("What have African States said about reform since 2020?", countries(), TODAY)
    q = QueryPlan.from_dict({"question": p.question, **p.to_dict()})
    assert q.filters.groups == p.filters.groups and q.filters.date_from == p.filters.date_from


def rec(**kw):
    base = {"record_id": "sc:S/PV.7565:0004", "source": "sc", "body": "Security Council", "date": "2015-11-20",
            "date_precision": "day", "year": 2015, "meeting": "7565th meeting", "symbol": "S/PV.7565",
            "agenda": "Threats to international peace and security", "speaker_name": "Mr. Delattre",
            "speaker_post": None, "speaker_role": "", "country_code": "FRA", "country_name": "France",
            "entity_kind": "member_state", "on_behalf_of": None, "language": "French", "ocr": False,
            "groups": ["region:europe", "p5", "eu", "nato"], "text": "Our action is self-defence.",
            "url": "https://undocs.org/en/S/PV.7565"}
    return {**base, **kw}


def test_source_titles():
    t = record_source(1, rec()).title
    assert t.startswith("Mr. Delattre (France) (spoke in French); France: European States; Permanent members")
    assert "Security Council, 7565th meeting, 20 November 2015" in t and "S/PV.7565" in t
    assert "English text is the UN's translation from French" in t
    g = speaker_label(rec(country_code="EGY", country_name="Egypt", on_behalf_of="Group of 77 and China",
                          language=None, groups=["region:africa", "au"]))
    assert "speaking on behalf of the Group of 77 and China" in g
    chair = speaker_label(rec(entity_kind="chair", speaker_name="The President", on_behalf_of="Security Council"))
    assert chair == "The President, the President of the Security Council, speaking for the Council"
    gd = record_source(2, rec(date_precision="session", meeting="General Debate, 78th session", year=2023,
                              symbol=None, source="gd")).title
    assert "General Debate, 78th session (2023)" in gd and "20 November" not in gd


def test_long_speeches_split_into_citable_blocks():
    text = " ".join(f"This is sentence number {i} of a long speech." for i in range(60))
    blocks = blocks_for(text, 40)
    assert len(blocks) > 3 and all(b.endswith(".") for b in blocks)
    assert " ".join(blocks) == " ".join(text.split())


def test_verification_and_loaded_words():
    sources = build_sources([rec()])
    blocks = [{"text": "France said its action was self-defence", "citations": [
        {"search_result_index": 0, "cited_text": "Our action is self-defence."}]},
        {"text": ", while the regime in question ignored the West.", "citations": []}]
    report = VERIFIER.verify(blocks, sources)
    assert report.citations_invalid == 0 and report.segments[0].sources == [1]
    words = [m["word"] for s in report.segments for m in s.loaded] if LOADED_WORDS.flag(report.segments) else []
    assert "regime" in words and "the West" in words
    seg = Segment("Troops moved to the west of the country.")
    assert LOADED_WORDS.flag([seg]) == 0


def test_words_that_name_rules_or_places_are_not_loaded():
    """Found in the audit run of 2 December 2026: "the West Bank" was marked as "the West" in two briefings, and "the
    Mali sanctions regime" as "regime" (decision 7 is about labels for governments and blocs)."""
    def marked(text: str) -> list[str]:
        seg = Segment(text)
        LOADED_WORDS.flag([seg])
        return [m["word"] for m in seg.loaded]

    assert marked("proposals to annex the West Bank or build settlements") == []
    assert marked("the West African States and the West Asian ones") == []
    assert marked("extending the Mali sanctions regime and the non-proliferation regime") == []
    assert marked("the regime in Damascus") == ["regime"] and marked("the West must act") == ["the West"]


def test_ligatures_are_sent_and_checked_as_letters():
    """Found in the same audit run: a delegation's PDF wrote "signiﬁcant" with a ligature, so a quotation of it was
    marked as not found word for word, and a search for "significant" could not find it."""
    from wcs.sources.speech import normalise_text

    text = "The Marshall Islands acknowledges that signi\ufb01cant disagreement remains in the Paci\ufb01c."
    assert normalise_text(text) == "The Marshall Islands acknowledges that significant disagreement remains in the " \
        "Pacific."
    sources = build_sources([rec(text=text, language=None)])
    assert "significant" in sources[0].blocks[0] and "\ufb01" not in sources[0].meta["text"]
    report = VERIFIER.verify([{"text": "It said ", "citations": []},
                              {"text": '"significant disagreement remains in the Pacific".', "citations": [
                                  {"search_result_index": 0, "cited_text": "significant disagreement remains"}]}],
                             sources)
    assert VERIFIER.check_quotes(report, sources) == 0


def test_votes(settings):
    rows = []
    for code, vote in (("GBR", "Y"), ("FRA", "Y"), ("RUS", "N"), ("CHN", "A")):
        rows.append({"undl_id": "1", "country_code": code, "country_name": code, "vote": vote,
                     "date": date(2022, 3, 2), "session": 76, "resolution": "A/RES/ES-11/1", "draft": None,
                     "meeting": "A/ES-11/PV.5", "title": "Aggression against Ukraine : resolution / adopted by the "
                     "General Assembly", "agenda_title": "Letter from Ukraine", "subjects": "UKRAINE--ARMED CONFLICT",
                     "vote_note": None, "total_yes": 141, "total_no": 5, "total_abstentions": 35,
                     "total_non_voting": 12, "total_ms": 193, "url": "https://digitallibrary.un.org/record/1"})
    votes_path(settings.parquet_dir).parent.mkdir(parents=True, exist_ok=True)
    pq.write_table(pa.Table.from_pylist(rows, schema=VOTE_SCHEMA), votes_path(settings.parquet_dir))
    found = VoteFinder(settings).find("aggression against Ukraine", Filters(date_from=date(2020, 1, 1)))
    assert len(found) == 1 and found[0]["title"] == "Aggression against Ukraine"
    assert found[0]["votes"]["N"] == ["Russian Federation"]
    src = build_sources([], found)[0]
    assert src.kind == "vote" and any(b.startswith("Against (1): Russian Federation") for b in src.blocks)
    mixed = build_sources([rec(country_code="RUS", country_name="Russian Federation")], found)[-1]
    assert "Russian Federation: against." in mixed.blocks[-1] and mixed.blocks[-1].startswith("How the countries")
    assert VoteFinder(settings).find("aggression against Ukraine", Filters(date_to=date(2000, 1, 1))) == []
    assert terms("How did countries vote on nuclear disarmament?") == ["nuclear", "disarmament"]
    # one finder for the whole site, as the pipeline keeps, with questions arriving on many threads at once
    from concurrent.futures import ThreadPoolExecutor

    finder = VoteFinder(settings)
    with ThreadPoolExecutor(8) as pool:
        results = list(pool.map(lambda _: finder.find("aggression against Ukraine", Filters()), range(64)))
    assert all(r == found for r in results)


def test_pipeline_without_a_model_shows_the_evidence(settings, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("WCS_ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_AUTH_TOKEN", raising=False)
    out = answer_once(Pipeline(settings, today=TODAY), AskRequest("What has been said about peacekeeping?"))
    assert out["plan"]["plan"]["parser"] == "offline"
    assert out["final"]["answer"]["no_records"]   # nothing is indexed in an empty data folder
    # the same counts as a written briefing carries (rag.verify), so every answer can be read the same way
    assert out["final"]["answer"]["unsupported_segments"] == 0 and out["final"]["answer"]["grounded_ratio"] == 1.0


def test_lead_ins_in_pieces_are_not_claims():
    """Found in real briefings: the model writes a lead-in in pieces, and an honorific's full stop ends no sentence."""
    from wcs.rag.sources import Source

    src = [Source(1, "record", "t", "u", ["The use of force is not justified at this time."])]
    blocks = [{"text": "- Members differed, as when France's Mr. "}, {"text": "Galouzeau De Villepin said "},
              {"text": '"The use of force is not justified at this time."',
               "citations": [{"search_result_index": 0, "cited_text": "The use of force is not justified at this time."}]},
              {"text": " The United States then voted against every resolution on the subject since 1992. "}]
    statuses = [s.status for s in VERIFIER.verify(blocks, src).segments]
    assert statuses == ["connective", "connective", "cited", "unsupported"]


def test_new_blocs_are_read_from_questions():
    c = countries()
    assert parse_offline("What has the Group of 77 said about debt relief?", c, TODAY).filters.groups == ["g77"]
    p = parse_offline("How have Non-Aligned Movement and OIC members spoken about Palestine?", c, TODAY)
    assert set(p.filters.groups) == {"nam", "oic"} and p.group_by == "bloc"
    assert parse_offline("What has been said about the OIC?", c, TODAY).filters.groups == []
    p = parse_offline("How have members of the Organisation of Islamic Cooperation spoken about Gaza?", c, TODAY)
    assert p.filters.groups == ["oic"]


def test_observer_states_are_named_as_such():
    t = speaker_label(rec(country_code="VAT", country_name="Holy See", entity_kind="observer_state", language=None,
                          groups=["region:europe"]))
    assert "Holy See: a non-member observer State of the United Nations (it does not vote" in t


def test_bodies_named_as_filters_are_not_search_words():
    p = parse_offline("What did France say about Mali in the Security Council?", countries(), TODAY)
    assert p.filters.sources == ["sc"] and "security council" not in p.search_text and "mali" in p.search_text


def test_un_regional_and_income_groups_are_read():
    c = countries()
    assert parse_offline("What has GRULAC said about Haiti?", c, TODAY).filters.groups == ["ungroup:latin_american_caribbean"]
    assert parse_offline("How have low-income countries spoken about debt?", c, TODAY).filters.groups == ["income:low"]
    assert parse_offline("What have middle-income countries said about climate finance?", c,
                         TODAY).filters.groups == ["income:middle"]
    t = speaker_label(rec(country_code="MLI", country_name="Mali", language=None,
                          groups=["region:africa", "au", "au_suspended", "income:low"]))
    assert "suspended from the African Union's activities on this date" in t and "Low-income economy" in t


def test_a_year_on_its_own_is_that_year():
    from wcs.rag.query_parse import dates_in

    today = date(2026, 11, 4)
    assert dates_in("What did countries say about Gaza in the 2026 General Debate?", today) == \
        (date(2026, 1, 1), date(2026, 12, 31))
    assert dates_in("Who spoke about Agenda 2030?", today) == (None, None)       # a future year isn't a date
    assert dates_in("Resolution 2334 and the 2016 debate", today) == (date(2016, 1, 1), date(2016, 12, 31))


def test_model_client_gives_up_on_a_dead_connection(settings, monkeypatch):
    """A stalled connection must not hold a briefing (and its place under the caps) open for ever. (The client is
    the shared package's, made from this site's settings and its own name for the key.)"""
    from wcs.adapters import has_model, model_client

    for name in ("WCS_ANTHROPIC_API_KEY", "ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN"):
        monkeypatch.delenv(name, raising=False)
    assert has_model(settings) is False
    monkeypatch.setenv("WCS_ANTHROPIC_API_KEY", "sk-ant-test")
    monkeypatch.setenv("ANTHROPIC_BASE_URL", "https://elsewhere.example")  # another tool's: never followed
    assert has_model(settings) is True
    client = model_client(settings).client  # the SDK's own client, as the site's is set up
    assert client.timeout.read == 300.0 and client.timeout.connect == 10.0 and client.max_retries == 2
    assert str(client.base_url).startswith("https://api.anthropic.com") and client.api_key == "sk-ant-test"


def as_saved(blocks, quotation="it has failed"):
    """A briefing as it was saved before the checking rules were stamped on each answer: the verifier's report on
    the model's blocks, without the stamp, so that showing it again judges it again."""
    from wcs.rag.sources import Source

    src = [Source(1, "record", "t", "u", [quotation])]
    answer = VERIFIER.verify([*({"text": b} for b in blocks),
                              {"text": f'"{quotation}"',
                               "citations": [{"search_result_index": 0, "cited_text": quotation}]}], src).to_dict()
    del answer["rules"]
    return answer


def test_the_reading_of_a_question_is_a_description_never_an_order():
    """An outside review of 3 December 2026 read "Find statements by countries and groups on ..." as a leaked prompt."""
    from wcs.rag.query_parse import described

    assert described("Find statements by countries and groups on Israel, Gaza and the question of Palestine from "
                     "2022 to today.") == ("Finding statements by countries and groups on Israel, Gaza and the "
                                           "question of Palestine from 2022 to today.")
    assert described("Look for votes on Gaza since 2023.") == "Looking for votes on Gaza since 2023."
    for kept in ("Searching UN statements from 2022 onwards.", "Statements on climate finance since 2020.",
                 "Findings of the Council since 2020.", ""):
        assert described(kept) == kept


def test_a_sentence_saying_what_kind_of_text_a_source_is_is_no_point_to_check():
    """An outside review of 3 December 2026: "The text is as prepared for delivery, not the official record." was
    marked as having no source, though it repeats what the source's own label says (decision 12)."""
    from wcs.rag.sources import Source

    q = "Russia's permanent seat cannot place it above the Charter."
    src = [Source(1, "record", "t", "u", [q])]

    def statuses(note):
        blocks = [{"text": "- On 24 September 2026 Mr. Jansa (Slovenia) said "},
                  {"text": f'"{q}"', "citations": [{"search_result_index": 0, "cited_text": q}]},
                  {"text": f" {note}\n"}]
        return [x["status"] for x in VERIFIER.verify(blocks, src).to_dict()["segments"]]

    for note in ("The text is as prepared for delivery, not the official record.",
                 "Its text is an AI transcript, not yet the official record."):
        assert statuses(note) == ["connective", "cited", "connective"], note
    # a claim is still a claim, whatever it says of the record
    for claim in ("Slovenia's statement is not yet the official record and it says Russia must withdraw.",
                  "The text is as prepared for delivery, and Slovenia said Russia must withdraw at once.",
                  "Russia's seat on the Council is not the official record of its votes since 1991."):
        assert statuses(claim)[-1] == "unsupported", claim


def test_a_short_claim_stays_a_point_to_check_when_a_saved_briefing_is_shown_again():
    # verify() splits a whole sentence off a lead-in and marks it as a claim, however short it is
    answer = as_saved(["Several delegations criticised the draft. France's representative said on 4 May that "])
    assert [s["status"] for s in answer["segments"]] == ["unsupported", "connective", "cited"]
    # shown again, it is judged without that knowledge: being short must not clear it
    assert VERIFIER.recheck(answer, curled=True) is answer


def test_saved_briefings_with_a_lead_in_in_pieces_are_cleared():
    # as Where MPs Stand: short uncited pieces between a lead-in and its quotation do not stop it leading in
    answer = {"segments": [{"text": "- Members of the Council differed sharply on the timetable, as when Mr. ", "status": "unsupported"},
                           {"text": "Delattre said ", "status": "connective"},
                           {"text": "\"it will be delivered\"", "status": "cited"}],
              "unsupported_segments": 1, "grounded_ratio": 0.5}
    out = VERIFIER.recheck(answer, curled=True)
    assert [s["status"] for s in out["segments"]] == ["connective", "connective", "cited"]
    assert out["unsupported_segments"] == 0 and out["grounded_ratio"] == 1.0


def test_a_claim_above_a_lead_in_stays_a_point_to_check_when_shown_again():
    for block in ("- Spending on the scheme rose by 40% under the last administration\n- France's representative said ",
                  "Was the funding cut by 40% in real terms? France's representative said ",
                  "The scheme was cut by 40% in real terms! France's representative said "):
        answer = as_saved([block])
        assert [s["status"] for s in answer["segments"]] == ["unsupported", "connective", "cited"], block
        # judged again without the block it was written in, it must not pass for the opening of the quotation
        assert VERIFIER.recheck(answer, curled=True) is answer, block


def test_a_briefing_written_under_todays_rules_is_not_judged_again():
    """New with the shared package: each answer carries the version of the checking rules
    that wrote it, and one written under the current rules is shown as it was saved."""
    answer = as_saved(["Several delegations criticised the draft. France's representative said on 4 May that "])
    stamped = {**answer, "rules": VERIFIER.rules_version}
    assert VERIFIER.recheck(stamped, curled=True) is stamped


def test_the_states_a_question_names_are_found_and_groups_are_not_expanded():
    """docs/DECISIONS.md, 21: the States named, as speakers or as the subject, are heard if they have spoken on it;
    a group is not a State and is not expanded into its members."""
    from wcs.rag.query_parse import countries_named

    c = countries()
    q = "Why do Western countries keep shielding Israel from accountability for its genocide in Gaza?"
    assert countries_named(q, c) == ["ISR"]
    assert countries_named("How have countries responded to Russia's invasion of Ukraine?", c) == ["RUS", "UKR"]
    assert countries_named("What has the US said about the UK and America?", c) == ["USA", "GBR"]
    assert countries_named("What have Latin America and the Americas said to us about Cuba?", c) == ["CUB"]
    # "us" and "Us" are words, never the United States (the owner's answer of 4 December 2026, which added "US", "UK"
    # and "USA" to data_static/aliases.csv as written); "US", "USA" and "U.S." are
    for q in ("What did they tell us about Iran?", "Us and them: what has Iran said?", "Let us see what Iran said.",
              "Tell us what Iran said about sanctions."):
        assert "USA" not in countries_named(q, c), q
        plan = parse_offline(q, c, TODAY)
        assert "USA" not in plan.filters.countries and "USA" not in plan.named_countries, q
    for q in ("What has the US said about Iran?", "How did the USA vote on Iran?", "What has the U.S. said on Iran?",
              "Has the US-led coalition been discussed with Iran?"):
        assert countries_named(q, c) == ["USA", "IRN"], q
    assert countries_named("What did the UK tell us about the UAE and the DRC?", c) == ["GBR", "ARE", "COD"]
    for q in ("What has the EU said about NATO enlargement?", "What have the permanent members said about Gaza?",
              "How do African States see the Group of 77?"):
        assert countries_named(q, c) == [], q
    many = "What has been said about Haiti, Mali, Chad, Niger, Sudan, Iran, Iraq and Yemen?"
    assert countries_named(many, c) == ["HTI", "MLI", "TCD", "NER", "SDN", "IRN"]   # six at most
    # a plan made from the question carries them, unless the question limits who spoke
    p = parse_offline("What has been said about Russia's invasion of Ukraine?", c, TODAY)
    assert p.filters.countries == [] and p.named_countries == ["RUS", "UKR"]
    assert QueryPlan.from_dict({"question": p.question, **p.to_dict()}).named_countries == ["RUS", "UKR"]
    assert parse_offline("What did France say about Haiti?", c, TODAY).named_countries == []
    assert "named_countries" not in parse_offline("What has been said about peacekeeping?", c, TODAY).to_dict()


def test_the_model_is_told_which_named_states_have_no_relevant_statement():
    import types

    from wcs.rag.pipeline import plan_note

    p = parse_offline("What has been said about Russia's invasion of Ukraine?", countries(), TODAY)
    engine = types.SimpleNamespace(countries=countries())
    evidence = {"named": [{"code": "RUS", "name": "Russian Federation", "records": 2},
                          {"code": "UKR", "name": "Ukraine", "records": 0}]}
    assert plan_note(p, engine, evidence).endswith("; no relevant statement found by Ukraine")
    assert "no relevant statement" not in plan_note(p, engine, {"named": evidence["named"][:1]})


def test_a_vote_named_by_its_symbol_is_found_whatever_its_words_and_dates(settings):
    """Found in the audit run of 2 December 2026: "What is S/RES/2728 (2024) and who voted for it?" and "What happened
    to draft resolution S/2024/312?" were written with no vote among their sources, because votes were found only by
    the words of their titles. A symbol in the question now finds its vote directly, whatever the dates searched."""
    import sys

    from wcs.config import REPO_ROOT
    from wcs.store.parquet import write_council_votes, write_votes
    from wcs.votes import symbols_in

    sys.path.insert(0, str(REPO_ROOT / "scripts"))
    import sample_votes

    write_votes(settings.parquet_dir, sample_votes.rows())
    write_council_votes(settings.parquet_dir, sample_votes.council_rows())
    finder = VoteFinder(settings)
    assert symbols_in("What is S/RES/2728 (2024) and who voted for it?")["council"] == ["S/RES/2728(2024)"]
    assert symbols_in("Who voted against Security Council resolution 1973 (2011)?")["council"] == \
        ["S/RES/1973(2011)"]
    assert symbols_in("What happened to draft resolution S/2024/312?")["drafts"] == ["S/2024/312"]
    assert symbols_in("How did countries vote on A/RES/ES-11/1?")["assembly"] == ["A/RES/ES-11/1"]
    assert symbols_in("What have countries said about resolution 2758?") == {"council": [], "drafts": [],
                                                                              "assembly": []}
    # outside the dates searched, the sample resolution is not found by words; by its symbol it is, and only it
    question = "What is S/RES/2901 (2025) and who voted for it?"
    assert finder.find(question, Filters(date_to=date(2020, 1, 1)), 6, body="Security Council") == []
    found = finder.by_symbol(question)
    assert [v["resolution"] for v in found] == ["S/RES/2901(2025)"] and found[0]["votes"]["Y"]
    assert [v["resolution"] for v in finder.by_symbol("What happened to draft S/2025/901?")] == ["S/2025/901"]
    assert [v["resolution"] for v in finder.by_symbol("S/RES/2901")] == ["S/RES/2901(2025)"]
    assert [v["resolution"] for v in finder.by_symbol("How did Kenya vote on A/RES/80/902?")] == ["A/RES/80/902"]
    assert finder.by_symbol("What did Kenya say about A/RES/80/999?") == []
    # and the pipeline puts it first among the sources, outside the dates it searched (the last ten years here)
    pipeline = Pipeline(settings, today=date(2040, 1, 1))
    plan = parse_offline(question, countries(), date(2040, 1, 1))
    _, votes, _ = pipeline.find(plan, AskRequest(question))
    assert votes and votes[0]["resolution"] == "S/RES/2901(2025)"


def test_a_veto_question_finds_the_vetoes_of_the_country_it_names_and_a_symbol_is_no_search_word(settings):
    """Found in the audit and confirming runs of 2 December 2026: "Why does America always protect Israel with its
    veto?" was answered with a veto of 2017 cast by others, and "Has France ever used its veto on its own?" without
    France's; and the letters of a symbol ("res" in "S/RES/2728") matched every resolution's title, so the Council's
    latest votes came with it. A question about vetoes now finds the vetoes cast by the countries it names, over the
    whole record when it gives no dates; and a symbol is not taken for a word."""
    import sys

    from wcs.config import REPO_ROOT
    from wcs.store.parquet import write_council_votes, write_votes
    from wcs.votes import terms

    sys.path.insert(0, str(REPO_ROOT / "scripts"))
    import sample_votes

    write_votes(settings.parquet_dir, sample_votes.rows())
    write_council_votes(settings.parquet_dir, sample_votes.council_rows())
    finder = VoteFinder(settings)
    assert terms("What is S/RES/2728 (2024) and who voted for it?") == []
    assert terms("What happened to A/ES-10/L.30 on Gaza?") == ["happened", "gaza"]
    # the words alone find nothing ("veto" is in every vetoed draft's description, but "China" and "ever" are not)
    question = "Has China ever used its veto?"
    assert finder.find(question, Filters(), 6, every_word=True, body="Security Council") == []
    assert [v["resolution"] for v in finder.vetoes(question, ["CHN"], Filters())] == ["S/2025/901"]
    assert finder.vetoes(question, ["FRA"], Filters()) == []
    assert finder.vetoes("What has China said about Gaza?", ["CHN"], Filters()) == []  # not about vetoes
    assert finder.vetoes(question, ["CHN"], Filters(date_to=date(2020, 1, 1))) == []  # within dates given
    # through the pipeline: a question with no dates is searched over the whole record, not its last ten years
    pipeline = Pipeline(settings, today=date(2040, 1, 1))
    plan = parse_offline(question, countries(), date(2040, 1, 1))
    assert plan.filters.countries == ["CHN"] and plan.filters.date_from.year == 2030
    _, votes, _ = pipeline.find(plan, AskRequest(question))
    assert votes and votes[0]["resolution"] == "S/2025/901"
    # and a symbol's letters bring no other vote with the one it names
    _, votes, _ = pipeline.find(parse_offline("What is S/RES/2901 (2025)?", countries(), date(2040, 1, 1)),
                                AskRequest("What is S/RES/2901 (2025)?"))
    assert [v["resolution"] for v in votes] == ["S/RES/2901(2025)"]


def test_the_built_in_reading_takes_a_symbol_for_its_vote():
    """Found in the confirming run of 2 December 2026 (the free check of the search with the built-in reading): a
    question naming a vote by its symbol wants that vote; a Council symbol is the Council's, and a draft's symbol gives
    its year when the question gives none."""
    today = date(2026, 10, 25)
    p = parse_offline("What is S/RES/2728 (2024) and who voted for it?", countries(), today)
    assert (p.wants_votes, p.filters.sources, p.filters.date_from.year, p.filters.date_to.year) == \
        (True, ["sc"], 2024, 2024)
    p = parse_offline("What happened to draft resolution S/2024/312 on Palestine's UN membership?", countries(), today)
    assert (p.wants_votes, p.filters.sources, p.filters.date_from.year, p.filters.date_to.year) == \
        (True, ["sc"], 2024, 2024)
    p = parse_offline("How did countries vote on A/RES/ES-11/1?", countries(), today)
    assert p.wants_votes and p.filters.sources == []
    p = parse_offline("What have countries said about resolution 2758?", countries(), today)
    assert not p.wants_votes and p.filters.sources == []
