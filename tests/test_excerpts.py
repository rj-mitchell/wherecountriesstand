"""Source excerpts (decision 32): with ``[answer] source_excerpt_words`` set, a long statement is sent to the model
as the passage the search matched and the text around it, word for word, and says so in its title; the checks read
what was sent. With the setting at 0, as it ships, every statement is sent whole and nothing is different."""

import json
from dataclasses import asdict
from datetime import date

import pytest
from conftest import model_of, speech
from test_pipeline import TODAY, FakeClient
from test_rag import rec
from wts_core.adapters.hashing import HashingEmbedder

from wcs.api.app import configuration
from wcs.config import load_settings
from wcs.engine import Engine
from wcs.index.build import Indexer, chunk_text, embed_pending
from wcs.rag.checks import VERIFIER, checked
from wcs.rag.pipeline import AskRequest, Pipeline, answer_once
from wcs.rag.sources import blocks_for, build_sources, excerpt_span, record_source
from wcs.reference.countries import countries
from wcs.store.parquet import write_by_year

SUBJECTS = ("peacekeeping", "disarmament", "trade", "migration", "health", "education", "climate finance", "oceans",
            "terrorism", "reform of the Council", "debt", "technology")


def paragraph(subject: str) -> str:
    """About 100 words on one subject, in six sentences that each say which they are."""
    return " ".join(f"On {subject}, Kenya makes point number {i} to the members of the Council in its statement today."
                    for i in range(1, 7))


# a statement of about 1,250 words in twelve paragraphs, each on a subject of its own
LONG = "\n\n".join(paragraph(s) for s in SUBJECTS)
WHOLE = blocks_for(LONG)
PASSAGES = chunk_text(LONG, 250)  # as the index holds it: six passages of two paragraphs each
CLIMATE = PASSAGES[3]             # the paragraphs on climate finance and on oceans


def words(blocks: list[str]) -> int:
    return sum(len(b.split()) for b in blocks)


def place(blocks: list[str]) -> int:
    """Where a run of blocks begins among the whole statement's, or -1 if it is not a run of them."""
    return next((i for i in range(len(WHOLE)) if WHOLE[i:i + len(blocks)] == blocks), -1)


def long_record(passage: str | None = CLIMATE, **kw) -> dict:
    return rec(**{"text": LONG, "language": None, **({} if passage is None else {"excerpt": passage}), **kw})


def test_an_excerpt_is_the_matched_passage_and_its_neighbours_within_the_limit():
    assert len(PASSAGES) == 6 and "climate finance" in CLIMATE and words(WHOLE) == len(LONG.split()) > 1200
    source = record_source(1, long_record(), excerpt_words=450)
    first = place(source.blocks)
    end = first + len(source.blocks)
    assert first > 0 and end < len(WHOLE)  # one run of the statement's own blocks, in order, cut at both ends
    sent = " ".join(source.blocks)
    assert " ".join(CLIMATE.split()) in sent  # all of the matched passage
    assert "On education, Kenya makes point number 1 " in sent  # with the paragraph before it
    assert "On terrorism, Kenya makes point number 1 " in sent  # and the paragraph after it
    assert "peacekeeping" not in sent and "technology" not in sent
    # as much as the limit allows: the next block on either side would take it over
    assert words(source.blocks) <= 450
    assert words(WHOLE[first - 1:end]) > 450 and words(WHOLE[first:end + 1]) > 450


@pytest.mark.parametrize("passage, starts, ends", [(0, True, False), (5, False, True)])
def test_an_excerpt_at_either_end_of_a_statement_takes_its_neighbours_from_the_other_side(passage, starts, ends):
    source = record_source(1, long_record(PASSAGES[passage]), excerpt_words=450)
    first = place(source.blocks)
    assert first >= 0 and (first == 0) is starts and (first + len(source.blocks) == len(WHOLE)) is ends
    assert " ".join(PASSAGES[passage].split()) in " ".join(source.blocks)
    assert 350 < words(source.blocks) <= 450  # the room the missing side leaves is used on the other


def test_an_excerpt_is_never_less_than_the_matched_passage():
    source = record_source(1, long_record(), excerpt_words=100)  # a limit below the passage's 200 words
    assert " ".join(source.blocks) == " ".join(CLIMATE.split())


def test_a_statement_at_or_under_the_limit_is_sent_whole():
    for limit in (len(LONG.split()), 5000):
        source = record_source(1, long_record(), excerpt_words=limit)
        assert source.blocks == WHOLE and "excerpt" not in source.title and "excerpted" not in source.card()
    one_under = record_source(1, long_record(), excerpt_words=len(LONG.split()) - 1)
    assert one_under.blocks != WHOLE and "an excerpt of a longer statement" in one_under.title
    short = record_source(1, rec(excerpt="Our action is self-defence."), excerpt_words=900)
    assert short.blocks == ["Our action is self-defence."] and "excerpt" not in short.title


def test_a_statement_whose_matched_passage_cannot_be_found_is_sent_whole():
    """No passage with the record, or one that is not in its text (the index behind the store): never a guess at
    which part to send."""
    for passage in (None, "", "Words that are not in this statement at all."):
        source = record_source(1, long_record(passage), excerpt_words=450)
        assert source.blocks == WHOLE and "excerpt" not in source.title and "excerpted" not in source.card()
    assert excerpt_span(WHOLE, CLIMATE, 0) is None and excerpt_span(WHOLE, CLIMATE, 450) is not None


def test_an_excerpt_says_it_is_one_and_points_at_the_whole_statement():
    source = record_source(1, long_record(language="French"), excerpt_words=450)
    sent, whole = words(source.blocks), len(LONG.split())
    note = ("an excerpt of a longer statement: the passage the search matched and the text around it, "
            f"{sent} of the statement's {whole:,} words; the rest is not given here")
    # after the other notes, in the title the model reads and the card carries
    assert source.title.endswith(f"English text is the UN's translation from French; {note}")
    document, card = source.document(), source.card()
    assert document.title == card["title"] == source.title
    assert document.source == card["url"] == "https://undocs.org/en/S/PV.7565"  # the whole statement's address
    assert document.passages == tuple(source.blocks)
    assert card["excerpted"] == {"words": sent, "of": whole}
    assert card["text"] == LONG  # the reader's card keeps the whole statement


def test_citations_and_quotations_are_checked_against_the_excerpt_that_was_sent():
    sources = build_sources([long_record()], excerpt_words=450)
    inside = next(b for b in sources[0].blocks if "On climate finance, Kenya makes point number 1 " in b)
    outside = WHOLE[0]  # in the statement, but not in what the model was given
    assert outside not in sources[0].blocks and outside.startswith("On peacekeeping")
    cited = [{"text": 'On climate finance Kenya said it "makes point number 2 to the members of the Council".',
              "citations": [{"search_result_index": 0, "cited_text": inside}]}]
    report = VERIFIER.verify(cited, sources)
    assert report.citations_total == 1 and report.citations_invalid == 0 and report.segments[0].sources == [1]
    answer = checked(cited, sources)
    assert answer["quotes_total"] == 1 and answer["quotes_unverified"] == 0
    # words from the part that was not sent are not there to be cited or quoted, though the statement has them
    beyond = [{"text": 'On peacekeeping Kenya said it "makes point number 1 to the members of the Council".',
               "citations": [{"search_result_index": 0, "cited_text": outside}]}]
    answer = checked(beyond, sources)
    assert answer["citations_invalid"] == 1 and answer["quotes_unverified"] == 0  # the same words are in the excerpt
    only_there = [{"text": 'Kenya said "On peacekeeping, Kenya makes point number 1".',
                   "citations": [{"search_result_index": 0, "cited_text": inside}]}]
    assert checked(only_there, sources)["quotes_unverified"] == 1
    # sent whole, the same citation and quotation are found
    whole = build_sources([long_record()])
    assert checked(beyond, whole)["citations_invalid"] == 0
    assert checked(only_there, whole)["quotes_unverified"] == 0


def as_sent(sources) -> str:
    """Everything the model is given and a reader's page is sent for these sources, as text."""
    return json.dumps([[asdict(s.document()), s.card()] for s in sources], sort_keys=True, default=str)


def test_with_excerpts_off_every_source_is_what_it_was():
    records = [long_record(), long_record(None), rec(excerpt="Our action is self-defence."),
               long_record(language="French", ocr=True, text_source="delegation")]
    off = build_sources(records, excerpt_words=0)
    assert as_sent(off) == as_sent(build_sources(records))
    for record, source in zip(records, off, strict=True):
        # as record_source made a source before there were excerpts: every block of the whole text, no note, and a
        # card with no new field
        assert source.blocks == blocks_for(record["text"]) and source.meta["text"] == record["text"]
        assert "excerpt" not in source.title and "excerpted" not in source.card()
    assert set(off[0].card()) == {
        "n", "kind", "title", "url", "record_id", "date", "date_precision", "body", "meeting", "symbol", "agenda",
        "heading", "speaker_name", "country_code", "country_name", "entity_kind", "on_behalf_of", "language", "ocr",
        "text_source", "group", "text", "ranking"}
    assert as_sent(build_sources(records, excerpt_words=450)) != as_sent(off)


# Through the index, the search and the pipeline

D = date(2023, 3, 1)
QUESTION = "What has been said about climate finance since 2020?"


@pytest.fixture
def archive(tmp_path, monkeypatch):
    """A long statement by Kenya and a short one by Fiji, indexed, in a data folder of their own."""
    monkeypatch.setenv("WCS_DATA_DIR", str(tmp_path / "data"))
    settings = load_settings(**{"embedding.backend": "hashing", "embedding.dim": 64, "live.gd_bundled": ""})
    write_by_year(settings.parquet_dir, "sc", [
        speech("sc:S/PV.9000:0005", D, "KEN", LONG, n=5),
        speech("sc:S/PV.9000:0006", D, "FJI", "Fiji warns climate finance must reach small islands.",
               participant="guest", n=6)])
    idx = Indexer(settings, countries())
    idx.index_all()
    embed_pending(settings, idx.index, idx.state, HashingEmbedder(64))
    return settings


def asked(settings, **answer):
    """The question asked with these ``[answer]`` settings laid over the file's: what the model was sent, and the
    events' plan, sources and final answer."""
    settings = load_settings(**{"embedding.backend": "hashing", "embedding.dim": 64, "live.gd_bundled": "",
                                **{f"answer.{k}": v for k, v in answer.items()}})
    client = FakeClient()
    eng = Engine(settings, embedder=HashingEmbedder(64), today=TODAY)
    out = answer_once(Pipeline(settings, eng, client=model_of(client), today=TODAY), AskRequest(QUESTION))
    return client.calls[0], out


def documents(call) -> dict[str, dict]:
    """The search results the model was sent, by the country that spoke."""
    results = [b for b in call["messages"][0]["content"] if b["type"] == "search_result"]
    return {("Kenya" if "(Kenya)" in b["title"] else "Fiji"): b for b in results}


def test_the_setting_ships_off(settings):
    assert settings.answer["source_excerpt_words"] == 0


def test_the_pipeline_sends_whole_statements_with_excerpts_off(archive):
    call, out = asked(archive)
    kenya = documents(call)["Kenya"]
    assert [c["text"] for c in kenya["content"]] == WHOLE and "excerpt" not in kenya["title"]
    assert all("excerpted" not in card for card in out["sources"]["sources"])
    # and exactly as with no such setting at all, as the file was before it had one
    before = load_settings(**{"embedding.backend": "hashing", "embedding.dim": 64, "live.gd_bundled": ""})
    del before.raw["answer"]["source_excerpt_words"]
    client = FakeClient()
    eng = Engine(before, embedder=HashingEmbedder(64), today=TODAY)
    was = answer_once(Pipeline(before, eng, client=model_of(client), today=TODAY), AskRequest(QUESTION))
    assert json.dumps(client.calls[0], sort_keys=True, default=str) == json.dumps(call, sort_keys=True, default=str)
    for kind in ("plan", "sources", "final"):
        assert json.dumps(was[kind], sort_keys=True, default=str) == json.dumps(out[kind], sort_keys=True, default=str)


def test_the_pipeline_sends_the_part_of_a_long_statement_the_search_matched(archive):
    whole, _ = asked(archive)
    call, out = asked(archive, source_excerpt_words=450)
    sent = documents(call)
    kenya = [c["text"] for c in sent["Kenya"]["content"]]
    first = place(kenya)
    assert first > 0 and first + len(kenya) < len(WHOLE) and words(kenya) <= 450
    assert any(b.startswith("On climate finance, Kenya makes point number 1 ") for b in kenya)
    assert "an excerpt of a longer statement" in sent["Kenya"]["title"]
    assert sent["Kenya"]["source"] == documents(whole)["Kenya"]["source"]  # the whole statement's address
    assert sent["Fiji"] == documents(whole)["Fiji"]  # a short statement is sent whole, as it was
    cards = {c["country_name"]: c for c in out["sources"]["sources"]}
    assert cards["Kenya"]["excerpted"] == {"words": words(kenya), "of": len(LONG.split())}
    assert cards["Kenya"]["text"] == LONG and "excerpted" not in cards["Fiji"]
    # the model's citation of the first block it was given is found in what it was given
    final = out["final"]["answer"]
    assert final["citations_total"] == 1 and final["citations_invalid"] == 0


def test_the_configuration_names_excerpts_only_while_they_are_on(archive):
    """A test run with excerpts is filed under its own configuration id, and the site's own id, with them off, is
    the one it was before the setting was there."""
    off = configuration(archive, None)
    assert "source_excerpt_words" not in off.settings["answer"]
    before = load_settings(**{"embedding.backend": "hashing", "embedding.dim": 64, "live.gd_bundled": ""})
    del before.raw["answer"]["source_excerpt_words"]
    assert configuration(before, None).config_id == off.config_id
    archive.raw["answer"]["source_excerpt_words"] = 900
    on = configuration(archive, None)
    assert on.settings["answer"]["source_excerpt_words"] == 900 and on.config_id != off.config_id
