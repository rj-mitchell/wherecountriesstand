"""`wcs update`'s printed summary (the run of 8 December 2026 stopped with KeyError: 'statements' once its work was
done): an older General Debate session whose records were only stored again has no count, as `wcs.update.health`
already allows, and the summary says so instead of failing."""
from typer.testing import CliRunner

from wcs import cli
from wcs.update import Report


def test_a_session_only_stored_again_is_named_without_a_count(monkeypatch):
    report = Report(started="2026-12-08T22:25:56+00:00")
    report.gd = {79: {"corpus": 0, "website": 0},
                 80: {"meetings": 6, "statements": 97, "replies": 0, "concluded": False, "awaiting": 19}}
    monkeypatch.setattr("wcs.update.run", lambda *a, **k: report)
    monkeypatch.setattr(cli, "load_settings", lambda: None)
    result = CliRunner().invoke(cli.app, ["update"])
    assert result.exit_code == 0, result.output
    assert "General Debate, session 79: records stored again" in result.output
    assert "General Debate, session 80: 97 statements and 0 rights of reply from 6 meetings; 19 meetings" in result.output
