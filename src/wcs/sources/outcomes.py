"""How the General Assembly adopted each of its resolutions, from the UN Dag Hammarskjöld Library (non-commercial
use, with attribution; decision 57, N4).

UN Digital Library record 4060945, "United Nations General Assembly resolutions": one row per resolution (and
decision) the Assembly adopted, from resolution 1 (1946), with how it was adopted (its "modality": by recorded vote,
by a vote that was not recorded, or without a vote), its date, title, draft, meeting record and agenda item, and the
totals of a recorded vote. It is a bulk file of about 8 MB, published with the voting data (record 4060887,
``wcs.sources.votes``) and updated with it, so it is found and fetched the same way: the current CSV's address from
the record's MARC export, downloaded once, and again only when a new version is published.

The resolutions adopted by recorded vote are already in the voting data, with how each Member State voted; this file
adds the ones adopted without one, which are most of them. A resolution adopted without a vote has no country's vote
to show: only that it was adopted, and when.
"""

from __future__ import annotations

from pathlib import Path

import duckdb

from wcs.config import Settings
from wcs.sources import votes as vote_files
from wcs.store.parquet import outcomes_path

FOLDER = "outcomes"                     # data/raw/outcomes/
RECORD_KEY = "outcomes_record"
DEFAULT_RECORD = "https://digitallibrary.un.org/record/4060945"
WITHOUT_A_VOTE = "Without a vote"       # the file's own word for it, in the column "modality"


def _with_record(settings: Settings) -> Settings:
    if RECORD_KEY not in settings.sources:
        settings.sources[RECORD_KEY] = DEFAULT_RECORD
    return settings


def file_url(settings: Settings) -> str:
    return vote_files.file_url(_with_record(settings), RECORD_KEY)


def fetch(settings: Settings, force: bool = False) -> Path:
    """Download the current CSV (about 8 MB), and delete the ones it supersedes."""
    return vote_files.fetch(_with_record(settings), force, RECORD_KEY, FOLDER)


def latest_csv(settings: Settings) -> Path | None:
    return vote_files.latest_csv(settings, FOLDER)


def ingest(settings: Settings, csv_path: Path | None = None) -> int:
    """Convert the CSV to data/parquet/outcomes.parquet; returns the number of resolutions adopted without a vote."""
    csv_path = csv_path or latest_csv(settings)
    if csv_path is None:
        raise FileNotFoundError(f"no resolutions file in {vote_files.raw_dir(settings, FOLDER)}: run "
                                "`wcs fetch-outcomes`")
    out = outcomes_path(settings.parquet_dir)
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(".tmp")
    con = duckdb.connect()
    con.execute(f"""
        COPY (
          SELECT undl_id, resolution, TRY_CAST(TRY_CAST(session AS DOUBLE) AS INTEGER) AS session,
                 TRY_CAST(date AS DATE) AS date, title, modality, draft, committee_report, meeting, agenda_title,
                 subjects, vote_note, undl_link AS url
          FROM read_csv(?, header = true, all_varchar = true)
          ORDER BY date, resolution
        ) TO '{tmp}' (FORMAT parquet, COMPRESSION zstd)""", [str(csv_path)])
    tmp.replace(out)
    return con.execute(f"SELECT count(*) FROM read_parquet('{out}') WHERE modality = ?",
                       [WITHOUT_A_VOTE]).fetchone()[0]
