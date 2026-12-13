import tempfile
import unittest
import os
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from stepyear.domain.model import Sample
from stepyear.store import Store

TZ = timezone(timedelta(hours=8))


def sample(day: date, value: float, source: str) -> Sample:
    start = datetime(day.year, day.month, day.day, 8, tzinfo=TZ)
    return Sample("steps", start, start + timedelta(hours=1), value, source)


class TestStore(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = Store(Path(self.tmp.name) / "test.db")

    def tearDown(self):
        self.store.close()
        self.tmp.cleanup()

    def test_add_and_recompute(self):
        day = date(2024, 3, 9)
        result = self.store.add_samples(
            [sample(day, 4000, "iPhone"), sample(day, 7000, "Apple Watch")]
        )
        self.assertEqual(result.inserted, 2)
        self.assertEqual(result.first_day, day)
        self.assertEqual(self.store.recompute_daily(), 1)
        records = self.store.daily_records(day, day)
        self.assertEqual([r.steps for r in records], [7000])

    def test_add_is_idempotent(self):
        day = date(2024, 3, 9)
        first = self.store.add_samples([sample(day, 4000, "iPhone")])
        second = self.store.add_samples([sample(day, 4000, "iPhone")])
        self.assertEqual(first.inserted, 1)
        self.assertEqual(second.inserted, 0)

    def test_sum_dedupe(self):
        day = date(2024, 3, 9)
        self.store.add_samples(
            [sample(day, 4000, "iPhone"), sample(day, 7000, "Apple Watch")]
        )
        self.store.recompute_daily(dedupe="sum")
        self.assertEqual(self.store.daily_records(day, day)[0].steps, 11000)

    def test_identical_intervals_keep_the_higher_value(self):
        """Xiaomi writes the same hour twice when it revises a count."""
        day = date(2024, 3, 9)
        self.store.add_samples(
            [sample(day, 16, "小米运动健康"), sample(day, 37, "小米运动健康")]
        )
        self.store.recompute_daily()
        self.assertEqual(self.store.daily_records(day, day)[0].steps, 37)

    def test_stats_and_sources(self):
        self.store.add_samples(
            [
                sample(date(2024, 3, 9), 4000, "iPhone"),
                sample(date(2024, 3, 10), 6000, "Apple Watch"),
            ]
        )
        self.store.recompute_daily()
        stats = self.store.stats()
        self.assertEqual(stats["samples"], 2)
        self.assertEqual(stats["days"], 2)
        self.assertEqual(stats["naive_total"], 10000)
        self.assertEqual(stats["deduped_total"], 10000)
        self.assertEqual(len(self.store.source_summary()), 2)

    def test_import_record_round_trip(self):
        day = date(2024, 3, 9)
        self.store.record_import("export.zip", "abc123", 2, day, day)
        row = self.store.last_import("export.zip")
        self.assertEqual(row["sha256"], "abc123")
        self.assertEqual(row["records"], 2)
        self.assertIsNone(self.store.last_import("other.zip"))

    def test_day_breakdown(self):
        day = date(2024, 3, 9)
        self.store.add_samples(
            [sample(day, 4000, "iPhone"), sample(day, 7000, "Apple Watch")]
        )
        self.store.recompute_daily()
        self.assertEqual(
            self.store.day_breakdown(day), {"Apple Watch": 7000.0, "iPhone": 4000.0}
        )

    @unittest.skipIf(os.name == "nt", "no POSIX permissions on Windows")
    def test_database_is_private(self):
        mode = os.stat(self.store.path).st_mode & 0o777
        self.assertEqual(mode, 0o600)
