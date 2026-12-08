"""The site's settings: config/settings.toml, read by the Where They Stand sites' shared loader (wts-core,
``wts_core.settings``), and the facts about this site that are fixed in its code.

The loader reads config/settings.toml (or the file named by ``WCS_CONFIG``), then ``settings.local.toml`` in the
data folder if there is one (laid over it two levels deep, so a table there such as
``[usage.models."<a model>"]`` adds to the repository's and replaces none of them), then the measurement switch the
server keeps in deploy/.env (``WCS_ADS_MEASUREMENT`` and ``WCS_ADS_TAG``), then any overrides given by name
(``**{"usage.daily_spend_cap_usd": 1.0}``). The data folder is ``WCS_DATA_DIR``, else ``[paths] data_dir``.
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import date
from importlib import metadata
from pathlib import Path
from typing import Any

from wts_core import settings as core

REPO_ROOT = Path(__file__).resolve().parents[2]
STATIC_DIR = REPO_ROOT / "data_static"
# Raise when the briefing instructions (rag/prompts.py) change: it is part of the answer cache's key, so a briefing
# written under the old instructions is written again, never served as if written under the new.
# 5: fixed stance words, citations after the whole clause (decision 55); 6: a question's unshown premise said first,
# a label that fits every quotation, a quotation keeps its subject, resolutions by their titles (decision 56);
# 7: a place for each permanent member, the explanations of a vote asked about from each side, and each side's reasons
# in its own words (decision 57)
INSTRUCTIONS_VERSION = 7


def _version() -> str:
    try:
        return metadata.version("wcs")
    except metadata.PackageNotFoundError:  # run from the source without being installed
        return "0"


SITE = core.Site(
    name="Where Countries Stand",
    package="wcs",
    env_prefix="WCS",  # WCS_DATA_DIR, WCS_CONFIG, WCS_ANTHROPIC_API_KEY, WCS_B2_BUCKET, WCS_CHECK_TOKEN…
    root=REPO_ROOT,
    hosts=("wherecountriesstand.com", "www.wherecountriesstand.com"),
    state_file="state.db",
    version=_version(),
    instructions_version=str(INSTRUCTIONS_VERSION),
    # The measurement switch (docs/DECISIONS.md, 28) can be set in deploy/.env, without changing the repository:
    # WCS_ADS_MEASUREMENT ("1", "true" or "yes") sets [ads] measurement, and WCS_ADS_TAG [ads] tag.
    env_settings=(
        core.EnvSetting("ADS_MEASUREMENT", "ads", "measurement", "flag"),
        core.EnvSetting("ADS_TAG", "ads", "tag"),
    ),
)


class Settings(core.Settings):
    """The shared package's settings (``raw``, ``data_dir``, ``config_path``, ``section``, ``answer``, ``usage``,
    ``state_db``), with this site's own accessors."""

    @property
    def archive(self) -> dict[str, Any]:
        return self.section("archive")

    @property
    def start_date(self) -> date:
        """Start of the main collection (1992)."""
        return date.fromisoformat(self.archive.get("start_date", "1992-01-01"))

    @property
    def archive_start(self) -> date:
        """Start of the archive (1946): the General Debate and General Assembly votes."""
        return date.fromisoformat(self.archive.get("archive_start_date", "1946-01-01"))

    @property
    def born_digital_from(self) -> int:
        return int(self.archive.get("born_digital_from", 1994))

    @property
    def ranking(self) -> dict[str, Any]:
        return self.section("ranking")

    @property
    def embedding(self) -> dict[str, Any]:
        return self.section("embedding")

    @property
    def sources(self) -> dict[str, Any]:
        return self.section("sources")

    # Data layout -------------------------------------------------------------
    @property
    def raw_dir(self) -> Path:
        return self.data_dir / "raw"

    @property
    def parquet_dir(self) -> Path:
        return self.data_dir / "parquet"

    @property
    def index_dir(self) -> Path:
        return self.data_dir / "index"

    @property
    def models_dir(self) -> Path:
        return self.data_dir / "models"

    @property
    def logs_dir(self) -> Path:
        """Each update's report (``update-*.json``) and the structured log of briefings (``briefings.jsonl``: the
        stages each reached and how it ended; never a reader's words)."""
        return self.data_dir / "logs"

    @property
    def reports_dir(self) -> Path:
        """The weekly reports, written by ``wcs weekly-report``."""
        return self.data_dir / "reports"

    @property
    def eval_runs_dir(self) -> Path:
        """Where evaluation runs are saved (``wcs eval run``, ``wcs evaluate``), and the note of each run that
        passed (``passed.jsonl``). In the data folder, because on the server that is the only place a command can
        write and have it kept: the code's own folder is read-only in the container, which is removed when the
        command ends."""
        return self.data_dir / "eval" / "runs"


def load_settings(config_path: str | Path | None = None, env: Mapping[str, str] | None = None,
                  **overrides: Any) -> Settings:
    return core.load_settings(Settings, SITE, config_path, env, **overrides)
