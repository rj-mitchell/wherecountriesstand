"""`wcs evaluate` on a small store (no model): the questions file and the results folder are arguments, and both
are read and written as UTF-8 (as Where Councils Stand's tests/test_evaluate.py)."""

import json

from test_pipeline import TODAY, indexed  # noqa: F401  (the fixture)
from wts_core.adapters.hashing import HashingEmbedder

from wcs import evaluate as ev
from wcs.config import REPO_ROOT
from wcs.engine import Engine
from wcs.rag.pipeline import Pipeline


def test_evaluate_scores_questions_and_evidence(indexed, tmp_path):  # noqa: F811
    path = tmp_path / "q.toml"
    path.write_text('today = "2026-10-24"\n'
                    '[[q]]\nid = "kenya-finance"\nquestion = "What has Kenya said about climate finance since 2020?"\n'
                    'category = "country"\nexpect = { date_from = "2020", countries = ["KEN"] }\ninclude = ["KEN"]\n'
                    '[[q]]\nid = "côte"\nquestion = "What did Côte d’Ivoire say about climate finance in 1993?"\n'
                    'category = "dates"\nexpect = { date_from = "1993", date_to = "1993", countries = ["CIV"] }\n'
                    'no_records = true\n', encoding="utf-8")
    eng = Engine(indexed, embedder=HashingEmbedder(64), today=TODAY)
    results = ev.run(indexed, pipeline=Pipeline(indexed, eng, today=TODAY), path=path)
    assert [(r.id, r.plan_ok, r.evidence_ok) for r in results] == [("kenya-finance", True, True), ("côte", True, True)]
    s = ev.summary(results)
    assert s["plans_right"] == 2 and s["evidence_right"] == 2
    saved = ev.save(results, False, tmp_path / "runs")
    assert saved.parent == tmp_path / "runs"
    kept = json.loads(saved.read_text(encoding="utf-8"))
    assert kept["summary"]["plans_right"] == 2 and kept["results"][1]["question"].startswith("What did Côte d’Ivoire")


def test_a_file_that_says_so_is_checked_only_on_the_filters_it_lists(tmp_path, settings):
    """Found in the audit run of 2 December 2026: its file says that `expect` lists only what a question plainly asks
    for, and only that is checked, but 19 of its 96 questions failed only on filters their `expect` never named (a
    veto question read as asking for votes, a resolution's year read from the question). The test set keeps its own
    rule: a filter it leaves out must be empty."""
    from datetime import date

    from wcs.engine import Filters
    from wcs.rag.query_parse import QueryPlan

    plan = QueryPlan("Why did Russia veto the Mali sanctions resolution?", "mali sanctions veto",
                     Filters(countries=["RUS"], sources=["sc"], date_from=date(2016, 1, 1)), wants_votes=True)
    expect = {"countries": ["RUS"], "date_from": "default", "sources_any": [[], ["sc"]]}
    strict, _ = ev.compare(plan, expect, date(2026, 12, 1), 10)
    assert not strict["wants_votes"] and not all(strict.values())          # the test set's rule
    listed, _ = ev.compare(plan, expect, date(2026, 12, 1), 10, listed=True)
    assert listed == {"sources": True, "countries": True, "date_from": True}
    listed, _ = ev.compare(plan, {"countries": ["FRA"]}, date(2026, 12, 1), 10, listed=True)
    assert listed == {"countries": False}                                     # what is listed is still checked
    # the audit file says so, and the test set does not
    assert ev.only_listed(REPO_ROOT / "eval" / "audit-2026-12.toml") and not ev.only_listed()
    path = tmp_path / "q.toml"
    path.write_text('today = "2026-12-01"\nonly_listed = true\n[[q]]\nid = "a"\nquestion = "Why?"\n'
                    'expect = { countries = ["RUS"] }\n', encoding="utf-8")
    site = ev.CountriesEval(settings, path=path)
    case = site.cases()[0]
    assert site.listed and dict(site.score(case, plan.to_dict(), [])) == {"countries": True}


def test_the_test_set_is_read_from_its_own_file_by_default():
    today, questions = ev.load_questions()
    assert today.isoformat() == "2026-10-25" and len({q["id"] for q in questions}) == len(questions) > 10


# The same test set on the shared harness (wts-core, ``wts_core.eval``), with each briefing written


def test_the_free_scores_over_the_whole_test_set_are_what_they_were(indexed, monkeypatch):  # noqa: F811
    """`wcs evaluate` over the real eval/questions.toml and the two fixture speeches: every question's filters, the
    evidence found and the summary, as the code gave them before the move (tests/golden/evaluation.json)."""
    from dataclasses import asdict

    import shared

    today, _ = ev.load_questions()
    monkeypatch.delenv("WCS_ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    pipeline = Pipeline(indexed, Engine(indexed, embedder=HashingEmbedder(64), today=today), today=today)
    results = ev.run(indexed, pipeline=pipeline)
    before = shared.read("evaluation.json")
    # changed on purpose (decision 31): "the General Assembly" now reads as its General Debate and its other plenary
    # meetings, which both questions' expectations accept
    for r in before["results"]:
        if r["id"] in ("votes-ukraine-2022", "vatican-vote"):
            r["got"]["sources"] = ["ga", "gd"]
    # the questions added after the audit of 2 December 2026 came later than the record: the record is checked
    # on the questions it has, and the new ones are scored as the harness scores them (the test below)
    results = [r for r in results if r.id in {b["id"] for b in before["results"]}]
    assert json.loads(json.dumps([asdict(r) for r in results], default=str)) == before["results"]
    assert ev.summary(results) == before["summary"]


def test_the_harness_is_given_the_sites_own_scores(indexed, monkeypatch):  # noqa: F811
    """``CountriesEval.score`` is the same scoring, question by question, from what a reader would be sent (the plan
    and the source cards): each filter right or wrong as `wcs evaluate` has it, and the evidence."""
    import shared

    for name in ("WCS_ANTHROPIC_API_KEY", "ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN"):
        monkeypatch.delenv(name, raising=False)
    site = ev.CountriesEval(indexed)
    site._pipeline = Pipeline(indexed, Engine(indexed, embedder=HashingEmbedder(64), today=site.today),
                              today=site.today)
    before = {r["id"]: r for r in shared.read("evaluation.json")["results"]}
    cases = site.cases()
    assert [c.id for c in cases][:55] == list(before) and len(cases) == 67
    added = {r.id: r for r in ev.run(indexed, pipeline=site._pipeline, ids={c.id for c in cases[55:]})}
    for case in cases:
        sent = {e["type"]: e for e in site.ask(case, {})}
        met = dict(site.score(case, sent["plan"]["plan"], sent["sources"]["sources"]))
        evidence = met.pop("no_records", met.pop("include", None))
        if case.id in added:  # added after the record (the audit of 2 December 2026): the same as `wcs evaluate`
            assert met == added[case.id].fields and evidence == added[case.id].evidence_ok, case.id
            continue
        was = before[case.id]
        assert met == was["fields"], case.id
        # the old score counted votes as evidence found; a reader is sent them as source cards, so it is the same
        assert evidence == was["evidence_ok"], case.id
        assert site.group_of({"group": "African States"}) == "African States"


def test_a_run_with_each_briefing_written_and_the_checks_run_again_over_it(indexed, tmp_path):  # noqa: F811
    """`wcs eval run` on the two fixture speeches with a scripted model (no key, no call): each briefing is written
    and checked, the run is saved, held to the thresholds and noted as passed; the briefings it kept are then
    checked again from the files alone (`wcs eval replay`), and give the same reports."""
    from test_privacy import scripted_model
    from wts_core.eval import (
        assert_never_weaker,
        check_thresholds,
        has_passed,
        load_fixture,
        mark_passed,
        replay,
        run,
    )
    from wts_core.observe import config_id
    from wts_core.testing import FixedClock
    from wts_core.usage import PriceTable

    from wcs.api.app import configuration
    from wcs.rag.checks import LOADED_WORDS, VERIFIER

    path = tmp_path / "q.toml"
    path.write_text('today = "2026-10-24"\n'
                    '[[q]]\nid = "kenya-finance"\nquestion = "What has Kenya said about climate finance since 2020?"\n'
                    'category = "country"\nexpect = { date_from = "2020", countries = ["KEN"] }\ninclude = ["KEN"]\n'
                    '[[q]]\nid = "nothing"\nquestion = "What did Fiji say about climate finance in 1993?"\n'
                    'category = "dates"\nexpect = { date_from = "1993", date_to = "1993", countries = ["FJI"] }\n'
                    'no_records = true\n', encoding="utf-8")
    model = scripted_model()
    model.structured_answer = None  # it cannot read a question, so the built-in rules read each one
    pipeline = Pipeline(indexed, Engine(indexed, embedder=HashingEmbedder(64), today=TODAY), client=model, today=TODAY)
    site = ev.CountriesEval(indexed, pipeline=pipeline, path=path)
    config = configuration(indexed, None).settings
    thresholds = indexed.section("eval")["thresholds"]
    done = run(site, config, config_id=config_id(config), pricing=PriceTable.from_settings(indexed.usage),
               clock=FixedClock("2026-11-14T09:00:00+00:00"), record_fixtures=tmp_path / "fixtures", max_cost_usd=1.0)
    by_id = {r.id: r for r in done.results}
    assert by_id["kenya-finance"].outcome == "completed" and by_id["kenya-finance"].citations_invalid == 0
    assert by_id["nothing"].outcome == "no_records" and by_id["nothing"].expect_met["no_records"] is True
    assert by_id["kenya-finance"].cost_usd > 0 and by_id["kenya-finance"].spread  # the cost, and the sources by group
    assert check_thresholds(done, thresholds) == []
    runs = tmp_path / "runs"
    assert not has_passed(runs, done.config_id, thresholds)
    assert mark_passed(done, thresholds, runs).name == "passed.jsonl" and has_passed(runs, done.config_id, thresholds)
    # the briefing it kept, checked again from the file alone: the same report, so nothing weaker
    kept = sorted((tmp_path / "fixtures").glob("*.jsonl"))
    assert len(kept) == 1 and len(model.requests) == 1
    differences = replay([load_fixture(p) for p in kept], VERIFIER, LOADED_WORDS, curled=True)
    assert differences == []
    assert_never_weaker(differences)


def test_the_checks_give_the_old_codes_reports_on_replay():
    """The harness's replay over a dozen briefings as the model writes them, each with the report the site's own
    checks gave before the move (tests/golden/checks.json). Since wts-core 0.3.2 (version 2 of the checking
    rules) the short uncited claims listed in test_parity's ``RULES_2_CLAIMS`` are marked as unsupported: those
    passages, and the two counts that follow from them, are differences, each one stricter; since wts-core 0.4.2 one
    word, in ``SPELLING_0_4_2``, keeps the record's spelling. Those are the only differences, and nothing is weaker.
    With them made in the recorded reports there is no difference at all. This is the
    before-and-after of the checks that needs no model; one on the server's whole record needs `wcs eval run`."""
    import dataclasses

    import shared
    from test_parity import RULES_2_CLAIMS, SPELLING_0_4_2, as_under_0_4_2
    from wts_core.eval import Fixture, assert_never_weaker, replay
    from wts_core.events import Block, Citation
    from wts_core.ports import Document

    from wcs.rag.checks import LOADED_WORDS, VERIFIER

    documents = tuple(Document(number=s["n"], title=s["title"], source=s["url"], passages=tuple(s["blocks"]))
                      for s in shared.SOURCES)
    headings = tuple(s["meta"].get("heading", "") for s in shared.SOURCES)
    before = {c["name"]: c["answer"] for c in shared.read("checks.json")["written"]}
    fixtures = [Fixture(name=c["name"], question=shared.Q, documents=documents, headings=headings,
                        blocks=tuple(Block(b["text"], tuple(Citation(x["search_result_index"], x["cited_text"])
                                                            for x in b.get("citations", []))) for b in c["blocks"]),
                        report=before[c["name"]]) for c in shared.CHECK_CASES]
    differences = replay(fixtures, VERIFIER, LOADED_WORDS, curled=True)
    assert len(fixtures) == 12
    assert {(d.fixture, d.check, d.sentence, d.before, d.after) for d in differences if d.check == "status"} == {
        (name, "status", claim.strip(), "connective", "unsupported")
        for name, claims in RULES_2_CLAIMS.items() for claim in claims}
    assert {(d.fixture, d.check) for d in differences if d.check not in ("status", "text")} == {
        (name, check) for name in RULES_2_CLAIMS for check in ("unsupported_segments", "grounded_ratio")}
    # since wts-core 0.4.2, one word the record spells so keeps its spelling (test_parity's SPELLING_0_4_2): a
    # difference in the text, neither stricter nor weaker
    assert {(d.fixture, d.before, d.after) for d in differences if d.check == "text"} == {
        (name, old.split()[-1], new.split()[-1]) for name, (old, new) in SPELLING_0_4_2.items()}
    assert all(d.kind == ("other" if d.check == "text" else "stricter") for d in differences)
    assert_never_weaker(differences)
    # the recorded reports with these differences made: the same reports, whole
    rescored = [dataclasses.replace(f, report=as_under_0_4_2(f.name, f.report)) for f in fixtures]
    assert replay(rescored, VERIFIER, LOADED_WORDS, curled=True) == []


def test_the_eval_commands_are_there():
    from pathlib import Path

    import typer

    from wcs.cli import app

    commands = typer.main.get_command(app).commands
    assert "evaluate" in commands and set(commands["eval"].commands) == {"run", "compare", "replay"}
    assert "COPY eval ./eval" in (Path(__file__).parents[1] / "Dockerfile").read_text()  # the questions


def test_a_run_made_on_the_server_is_saved_on_the_data_volume_and_says_its_spending_is_its_own(
        indexed, tmp_path, monkeypatch):  # noqa: F811
    """The independent review found that `wcs eval run` on the server would have spent up to its limit and then
    failed to save: it wrote to eval/runs/ under the code, which is read-only in the container (and gone with the
    container if it were not). Runs, the note of a pass and `wcs evaluate`'s results are kept in the data folder,
    which on the server is the volume. A run's spending never reaches the spending record: the command says so."""
    from test_privacy import scripted_model
    from typer.testing import CliRunner

    from wcs import cli
    from wcs.spending import summary
    from wcs.state import open_state

    questions = tmp_path / "q.toml"
    questions.write_text('today = "2026-10-24"\n[[q]]\nid = "kenya-finance"\n'
                         'question = "What has Kenya said about climate finance since 2020?"\n'
                         'category = "country"\nexpect = { date_from = "2020", countries = ["KEN"] }\n'
                         'include = ["KEN"]\n', encoding="utf-8")
    model = scripted_model()
    model.structured_answer = None
    pipeline = Pipeline(indexed, Engine(indexed, embedder=HashingEmbedder(64), today=TODAY), client=model, today=TODAY)
    monkeypatch.setattr(cli, "load_settings", lambda: indexed)
    real = cli._eval_site

    def site():
        real()  # says its line; the site it gives is replaced by one over the fixture speeches and the scripted model
        return ev.CountriesEval(indexed, pipeline=pipeline, path=questions)

    monkeypatch.setattr(cli, "_eval_site", site)
    assert indexed.eval_runs_dir == indexed.data_dir / "eval" / "runs"
    result = CliRunner().invoke(cli.app, ["eval", "run", "--record-fixtures", str(indexed.data_dir / "eval-fixtures")])
    assert result.exit_code == 0, result.output
    saved = sorted(indexed.eval_runs_dir.glob("*.json"))
    assert len(saved) == 1 and f"Saved as {saved[0]}" in result.output
    assert (indexed.eval_runs_dir / "passed.jsonl").exists() and "Noted in" in result.output
    assert len(list((indexed.data_dir / "eval-fixtures").glob("*.jsonl"))) == 1
    assert not (REPO_ROOT / "eval" / "runs").exists()  # nothing is written beside the code, where it once was
    # the two runs compare from where they were saved
    assert CliRunner().invoke(cli.app, ["eval", "compare", str(saved[0]), str(saved[0])]).exit_code == 0
    # the run spent (by the site's prices), said that this is not in `wcs usage`, and the spending record has nothing
    assert "is not in `wcs usage` and counts towards neither the daily nor the monthly cap" in result.output
    run_cost = json.loads(saved[0].read_text(encoding="utf-8"))["summary"]["cost_usd"]
    assert run_cost > 0
    with open_state(indexed).connect() as con:
        assert con.execute("SELECT count(*) FROM wts_spending").fetchone()[0] == 0
    assert summary(indexed, open_state(indexed))["month"]["spent_usd"] == 0

    # `wcs evaluate` (the free scores) saves in the same folder
    scoring = ev.run
    monkeypatch.setattr(ev, "run", lambda settings, with_model, ids: scoring(settings, with_model, ids,
                                                                              pipeline=pipeline, path=questions))
    result = CliRunner().invoke(cli.app, ["evaluate"])
    assert result.exit_code == 0, result.output
    assert f"saved {indexed.eval_runs_dir}" in result.output.replace("\n", "")
