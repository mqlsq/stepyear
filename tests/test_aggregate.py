import unittest
from datetime import datetime, timedelta, timezone

from stepyear.domain.model import Sample
from stepyear.sources.base import (
    DEDUPE_MAX,
    DEDUPE_PRIORITY,
    DEDUPE_SUM,
    canonical_source,
    daily_records,
)

TZ = timezone(timedelta(hours=8))


def sample(day_offset, value, source, hour=8):
    start = datetime(2024, 1, 1, hour, tzinfo=TZ) + timedelta(days=day_offset)
    return Sample("steps", start, start + timedelta(hours=1), value, source)


class TestCanonicalSource(unittest.TestCase):
    def test_watch_variants_collapse(self):
        self.assertEqual(canonical_source("刘绍湫的Apple\u00a0Watch"), "Apple Watch")
        self.assertEqual(canonical_source("刘绍湫的 Apple Watch"), "Apple Watch")

    def test_iphone_variants_collapse(self):
        self.assertEqual(canonical_source("iPhone 15 Pro Max"), "iPhone")
        self.assertEqual(canonical_source("刘绍湫的iPhone"), "iPhone")

    def test_third_party_apps(self):
        self.assertEqual(canonical_source("华为运动健康"), "华为运动健康")
        self.assertEqual(canonical_source("小米运动健康"), "小米运动健康")

    def test_unknown_device_is_kept(self):
        self.assertEqual(canonical_source("刘绍湫 6sp"), "刘绍湫 6sp")
        self.assertEqual(canonical_source(""), "unknown")


class TestDailyRecords(unittest.TestCase):
    def test_max_keeps_one_source_per_day(self):
        records = daily_records(
            [sample(0, 4000, "iPhone"), sample(0, 7000, "Apple Watch")]
        )
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0].steps, 7000)

    def test_sum_adds_every_source(self):
        records = daily_records(
            [sample(0, 4000, "iPhone"), sample(0, 7000, "Apple Watch")],
            dedupe=DEDUPE_SUM,
        )
        self.assertEqual(records[0].steps, 11000)

    def test_days_are_sorted_and_separate(self):
        records = daily_records([sample(1, 100, "iPhone"), sample(0, 200, "iPhone")])
        self.assertEqual([r.steps for r in records], [200, 100])

    def test_other_metrics_are_ignored(self):
        start = datetime(2024, 1, 1, tzinfo=TZ)
        heart = Sample("heart-rate", start, start, 60, "Apple Watch")
        records = daily_records([heart, sample(0, 500, "iPhone")])
        self.assertEqual([r.steps for r in records], [500])

    def test_empty_input(self):
        self.assertEqual(daily_records([]), [])

    def test_invalid_dedupe_rejected(self):
        with self.assertRaises(ValueError):
            daily_records([], dedupe="median")

    def test_default_is_max(self):
        self.assertEqual(DEDUPE_MAX, "max")

    def test_priority_prefers_the_trusted_source(self):
        records = daily_records(
            [sample(0, 4000, "iPhone"), sample(0, 7000, "华为运动健康")],
            dedupe=DEDUPE_PRIORITY,
        )
        # iPhone is ahead of Huawei in the default trust order.
        self.assertEqual(records[0].steps, 4000)

    def test_priority_falls_back_to_max(self):
        records = daily_records(
            [sample(0, 4000, "刘绍湫 6sp"), sample(0, 7000, "华为运动健康")],
            dedupe=DEDUPE_PRIORITY,
        )
        self.assertEqual(records[0].steps, 7000)
