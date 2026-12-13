"""SQLite store for raw samples and their per-day aggregate.

Raw samples are kept so a re-import is idempotent and so ``doctor`` can show
which device contributed what. The ``daily`` table is derived: it is what
``report`` reads, and it is rebuilt from the samples whenever the dedupe rule
changes.
"""

from __future__ import annotations

import json
import os
import sqlite3
from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence

from stepyear.domain.model import DayRecord, Sample
from stepyear.sources.base import (
    DEDUPE_CHOICES,
    DEDUPE_MAX,
    DEDUPE_PRIORITY,
    DEDUPE_SUM,
    DEFAULT_PRIORITY,
)

SCHEMA = """
CREATE TABLE IF NOT EXISTS samples (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    metric   TEXT NOT NULL,
    start_ts TEXT NOT NULL,
    end_ts   TEXT NOT NULL,
    value    REAL NOT NULL,
    source   TEXT NOT NULL,
    device   TEXT NOT NULL DEFAULT '',
    origin   TEXT NOT NULL DEFAULT '',
    UNIQUE (metric, start_ts, end_ts, source, value)
);
CREATE INDEX IF NOT EXISTS idx_samples_day ON samples (substr(start_ts, 1, 10));

CREATE TABLE IF NOT EXISTS imports (
    origin      TEXT PRIMARY KEY,
    sha256      TEXT NOT NULL,
    imported_at TEXT NOT NULL,
    records     INTEGER NOT NULL,
    first_day   TEXT,
    last_day    TEXT
);

CREATE TABLE IF NOT EXISTS daily (
    day     TEXT PRIMARY KEY,
    value   INTEGER NOT NULL,
    sources TEXT NOT NULL
);
"""

SCHEMA_VERSION = 2


class StoreError(Exception):
    """The database cannot be used as-is."""


def _restrict(path: Path, mode: int) -> None:
    """Health data should not be world-readable, whatever the umask says."""
    try:
        os.chmod(path, mode)
    except OSError:
        pass


INSERT_SAMPLE = (
    "INSERT OR IGNORE INTO samples"
    " (metric, start_ts, end_ts, value, source, device, origin)"
    " VALUES (?, ?, ?, ?, ?, ?, ?)"
)


@dataclass(frozen=True)
class AddResult:
    inserted: int
    first_day: Optional[date]
    last_day: Optional[date]


class Store:
    """A local SQLite database of samples and daily totals."""

    def __init__(self, path: "str | Path") -> None:
        self.path = Path(path)
        if str(self.path) != ":memory:":
            self.path.parent.mkdir(parents=True, exist_ok=True)
            _restrict(self.path.parent, 0o700)
        self._conn = sqlite3.connect(str(self.path), timeout=30)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.execute("PRAGMA foreign_keys=ON")

        version = self._conn.execute("PRAGMA user_version").fetchone()[0]
        existing = self._conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='samples'"
        ).fetchone()
        if existing and version < SCHEMA_VERSION:
            self._conn.close()
            raise StoreError(
                f"{self.path}: database schema v{version} is outdated; "
                "delete the file and import the export again"
            )

        self._conn.executescript(SCHEMA)
        self._conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
        self._conn.commit()
        if str(self.path) != ":memory:":
            _restrict(self.path, 0o600)
            _restrict(Path(f"{self.path}-wal"), 0o600)
            _restrict(Path(f"{self.path}-shm"), 0o600)

    # -- lifecycle ---------------------------------------------------------

    def close(self) -> None:
        self._conn.close()

    def __enter__(self) -> "Store":
        return self

    def __exit__(self, *exc_info) -> None:
        self.close()

    # -- writing -----------------------------------------------------------

    def add_samples(self, samples: Iterable[Sample], chunk: int = 4000) -> AddResult:
        before = self._conn.total_changes
        buffer: List[Sequence[object]] = []
        first: Optional[date] = None
        last: Optional[date] = None
        for sample in samples:
            if sample.metric != "steps":
                continue
            buffer.append(
                (
                    sample.metric,
                    sample.start.isoformat(),
                    sample.end.isoformat(),
                    sample.value,
                    sample.source,
                    sample.device,
                    sample.origin,
                )
            )
            day = sample.day
            first = day if first is None or day < first else first
            last = day if last is None or day > last else last
            if len(buffer) >= chunk:
                self._conn.executemany(INSERT_SAMPLE, buffer)
                buffer.clear()
        if buffer:
            self._conn.executemany(INSERT_SAMPLE, buffer)
        self._conn.commit()
        return AddResult(self._conn.total_changes - before, first, last)

    def record_import(
        self,
        origin: str,
        sha256: str,
        records: int,
        first_day: Optional[date],
        last_day: Optional[date],
    ) -> None:
        from datetime import datetime, timezone

        self._conn.execute(
            "INSERT OR REPLACE INTO imports"
            " (origin, sha256, imported_at, records, first_day, last_day)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            (
                origin,
                sha256,
                datetime.now(timezone.utc).isoformat(timespec="seconds"),
                records,
                first_day.isoformat() if first_day else None,
                last_day.isoformat() if last_day else None,
            ),
        )
        self._conn.commit()

    def last_import(self, origin: str) -> Optional[sqlite3.Row]:
        return self._conn.execute(
            "SELECT * FROM imports WHERE origin = ?", (origin,)
        ).fetchone()

    def recompute_daily(self, dedupe: str = DEDUPE_MAX) -> int:
        if dedupe not in DEDUPE_CHOICES:
            raise ValueError(f"dedupe must be one of {DEDUPE_CHOICES}, got {dedupe!r}")
        # A source can write the same interval twice (Xiaomi does): those are
        # revisions of one observation, not two walks, so the higher value
        # wins before the day is summed.
        rows = self._conn.execute(
            "SELECT day, source, SUM(value) AS value FROM ("
            "  SELECT substr(start_ts, 1, 10) AS day, source,"
            "         MAX(value) AS value"
            "  FROM samples"
            "  GROUP BY substr(start_ts, 1, 10), source, start_ts, end_ts"
            ") GROUP BY day, source"
        ).fetchall()
        per_day: Dict[str, Dict[str, float]] = defaultdict(dict)
        for row in rows:
            per_day[row["day"]][row["source"]] = row["value"]

        payload = []
        for day in sorted(per_day):
            totals = per_day[day]
            if dedupe == DEDUPE_SUM:
                value = sum(totals.values())
            elif dedupe == DEDUPE_PRIORITY:
                value = next(
                    (totals[name] for name in DEFAULT_PRIORITY if name in totals),
                    max(totals.values()),
                )
            else:
                value = max(totals.values())
            payload.append(
                (
                    day,
                    int(round(value)),
                    json.dumps(totals, ensure_ascii=False, sort_keys=True),
                )
            )
        with self._conn:
            self._conn.execute("DELETE FROM daily")
            self._conn.executemany(
                "INSERT INTO daily (day, value, sources) VALUES (?, ?, ?)", payload
            )
        return len(payload)

    # -- reading -----------------------------------------------------------

    def daily_records(self, start: date, end: date) -> List[DayRecord]:
        rows = self._conn.execute(
            "SELECT day, value FROM daily WHERE day BETWEEN ? AND ? ORDER BY day",
            (start.isoformat(), end.isoformat()),
        ).fetchall()
        return [DayRecord(date.fromisoformat(row["day"]), row["value"]) for row in rows]

    def day_breakdown(self, day: date) -> Dict[str, float]:
        row = self._conn.execute(
            "SELECT sources FROM daily WHERE day = ?", (day.isoformat(),)
        ).fetchone()
        return json.loads(row["sources"]) if row else {}

    def source_summary(self) -> List[sqlite3.Row]:
        return self._conn.execute(
            "SELECT source, COUNT(*) AS records, SUM(value) AS steps,"
            " MIN(substr(start_ts, 1, 10)) AS first_day,"
            " MAX(substr(start_ts, 1, 10)) AS last_day"
            " FROM samples GROUP BY source ORDER BY steps DESC"
        ).fetchall()

    def stats(self) -> Dict[str, object]:
        samples = self._conn.execute(
            "SELECT COUNT(*) AS n, SUM(value) AS total,"
            " MIN(substr(start_ts, 1, 10)) AS first_day,"
            " MAX(substr(start_ts, 1, 10)) AS last_day FROM samples"
        ).fetchone()
        daily = self._conn.execute(
            "SELECT COUNT(*) AS n, SUM(value) AS total FROM daily"
        ).fetchone()
        return {
            "samples": samples["n"] or 0,
            "naive_total": int(samples["total"] or 0),
            "first_day": samples["first_day"],
            "last_day": samples["last_day"],
            "days": daily["n"] or 0,
            "deduped_total": int(daily["total"] or 0),
        }
