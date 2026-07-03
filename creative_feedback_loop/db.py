from __future__ import annotations

import sqlite3
from pathlib import Path
from types import TracebackType

from .paths import ensure_parent


SCHEMA = """
CREATE TABLE IF NOT EXISTS batches (
  id TEXT PRIMARY KEY,
  input_path TEXT NOT NULL,
  created_at TEXT NOT NULL,
  operator TEXT,
  notes TEXT
);

CREATE TABLE IF NOT EXISTS assets (
  id TEXT PRIMARY KEY,
  batch_id TEXT NOT NULL REFERENCES batches(id),
  external_asset_id TEXT NOT NULL,
  source_competitor TEXT,
  source_video TEXT,
  generated_video_path TEXT,
  prompt_path TEXT,
  storyboard_path TEXT,
  content_hash TEXT,
  created_at TEXT NOT NULL,
  scan_status TEXT NOT NULL,
  scan_warnings_json TEXT NOT NULL DEFAULT '[]',
  UNIQUE(batch_id, external_asset_id)
);

CREATE TABLE IF NOT EXISTS strategy_extractions (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  asset_id TEXT NOT NULL REFERENCES assets(id),
  extractor_version TEXT NOT NULL,
  input_hash TEXT NOT NULL,
  draft_tags_json TEXT NOT NULL,
  evidence_text TEXT,
  confidence REAL NOT NULL,
  created_at TEXT NOT NULL,
  UNIQUE(asset_id, extractor_version, input_hash)
);

CREATE TABLE IF NOT EXISTS human_reviews (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  asset_id TEXT NOT NULL REFERENCES assets(id),
  reviewer TEXT,
  confirmed_tags_json TEXT NOT NULL,
  notes TEXT,
  reviewed_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS score_runs (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  rules_version TEXT NOT NULL,
  rules_path TEXT NOT NULL,
  created_at TEXT NOT NULL,
  notes TEXT
);

CREATE TABLE IF NOT EXISTS asset_scores (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  asset_id TEXT NOT NULL REFERENCES assets(id),
  score_run_id INTEGER NOT NULL REFERENCES score_runs(id),
  hook_score REAL NOT NULL,
  clarity_score REAL NOT NULL,
  predicted_ctr_score REAL NOT NULL,
  predicted_cvr_score REAL NOT NULL,
  novelty_score REAL NOT NULL,
  risk_score REAL NOT NULL,
  final_prelaunch_score REAL NOT NULL,
  confidence REAL NOT NULL,
  score_inputs_json TEXT NOT NULL,
  score_breakdown_json TEXT NOT NULL,
  scored_at TEXT NOT NULL,
  UNIQUE(asset_id, score_run_id)
);

CREATE TABLE IF NOT EXISTS performance_imports (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  file_path TEXT NOT NULL,
  mapping_name TEXT NOT NULL,
  imported_at TEXT NOT NULL,
  row_count INTEGER NOT NULL,
  warnings_json TEXT NOT NULL DEFAULT '[]'
);

CREATE TABLE IF NOT EXISTS asset_performance (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  asset_id TEXT NOT NULL REFERENCES assets(id),
  import_id INTEGER NOT NULL REFERENCES performance_imports(id),
  platform TEXT,
  country TEXT,
  audience TEXT,
  campaign_id TEXT,
  adset_id TEXT,
  date_start TEXT,
  date_end TEXT,
  spend REAL,
  impressions INTEGER,
  clicks INTEGER,
  installs INTEGER,
  ctr REAL,
  cvr REAL,
  cpi REAL,
  roi REAL,
  roas REAL,
  delivery_status TEXT,
  raw_row_json TEXT NOT NULL,
  UNIQUE(asset_id, platform, country, audience, campaign_id, adset_id, date_start, date_end)
);
"""


class ManagedConnection:
    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn

    def __enter__(self) -> sqlite3.Connection:
        self._conn.__enter__()
        return self._conn

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        try:
            self._conn.__exit__(exc_type, exc, traceback)
        finally:
            self._conn.close()


def connect(db_path: str | Path) -> ManagedConnection:
    path = ensure_parent(db_path)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return ManagedConnection(conn)


def init_db(db_path: str | Path) -> None:
    with connect(db_path) as conn:
        conn.executescript(SCHEMA)
        _migrate(conn)


def _migrate(conn: sqlite3.Connection) -> None:
    asset_columns = {row["name"] for row in conn.execute("PRAGMA table_info(assets)").fetchall()}
    if "external_asset_id" not in asset_columns:
        conn.execute("ALTER TABLE assets ADD COLUMN external_asset_id TEXT")
        conn.execute("UPDATE assets SET external_asset_id = id WHERE external_asset_id IS NULL")
