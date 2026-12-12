import unittest
from datetime import date, timedelta

from stepyear.model import DayRecord, StepLog
from stepyear.pace import Pace


def make_log(start: date, days: int, steps: int) -> StepLog:
    return StepLog(DayRecord(start + timedelta(days=i), steps) for i in range(days))


class TestStepLog(unittest.TestCase):
    def test_len_and_total(self):
        log = make_log(date(2024, 1, 1), 10, 1000)
        self.assertEqual(len(log), 10)
        self.assertEqual(log.total(date(2024, 1, 1), date(2024, 1, 10)), 10_000)

    def test_total_respects_range(self):
        log = make_log(date(2024, 1, 1), 10, 1000)
        self.assertEqual(log.total(date(2024, 1, 3), date(2024, 1, 5)), 3_000)

    def test_duplicate_day_keeps_higher_value(self):
        log = StepLog([DayRecord(date(2024, 1, 1), 500)])
        log.add(date(2024, 1, 1), 900)
        log.add(date(2024, 1, 1), 700)
        self.assertEqual(log.get(date(2024, 1, 1)), 900)
        self.assertEqual(log.duplicates, 2)
        self.assertEqual(len(log), 1)

    def test_negative_steps_rejected(self):
        with self.assertRaises(ValueError):
            DayRecord(date(2024, 1, 1), -1)
        with self.assertRaises(ValueError):
            StepLog().add(date(2024, 1, 1), -1)

    def test_missing_days_are_not_zero(self):
        log = StepLog([DayRecord(date(2024, 1, 1), 1000)])
        self.assertEqual(log.total(date(2024, 1, 1), date(2024, 1, 10)), 1000)
        self.assertEqual(log.recorded_days(date(2024, 1, 1), date(2024, 1, 10)), 1)


class TestPace(unittest.TestCase):
    def test_leap_year_length(self):
        pace = Pace.compute(StepLog(), 2024, 10_000, date(2024, 6, 1))
        self.assertEqual(pace.days_in_year, 366)
        self.assertEqual(pace.goal_total, 3_660_000)

    def test_common_year_length(self):
        pace = Pace.compute(StepLog(), 2023, 10_000, date(2023, 6, 1))
        self.assertEqual(pace.days_in_year, 365)
        self.assertEqual(pace.goal_total, 3_650_000)

    def test_exactly_on_pace(self):
        log = make_log(date(2024, 1, 1), 10, 10_000)
        pace = Pace.compute(log, 2024, 10_000, date(2024, 1, 10))
        self.assertEqual(pace.total, 100_000)
        self.assertEqual(pace.expected, 100_000)
        self.assertEqual(pace.delta, 0)
        self.assertEqual(pace.status, "on_pace")
        self.assertAlmostEqual(pace.progress, 100_000 / 3_660_000)

    def test_behind_and_required_rate(self):
        log = make_log(date(2024, 1, 1), 10, 8_000)
        pace = Pace.compute(log, 2024, 10_000, date(2024, 1, 10))
        self.assertEqual(pace.delta, -20_000)
        self.assertEqual(pace.status, "behind")
        # 3,660,000 - 80,000 = 3,580,000 over 356 remaining days
        self.assertAlmostEqual(pace.required_per_day, 3_580_000 / 356)

    def test_ahead_status(self):
        log = make_log(date(2024, 1, 1), 10, 12_000)
        pace = Pace.compute(log, 2024, 10_000, date(2024, 1, 10))
        self.assertEqual(pace.status, "ahead")
        self.assertGreater(pace.delta, 0)

    def test_required_never_negative(self):
        log = make_log(date(2024, 1, 1), 200, 20_000)
        pace = Pace.compute(log, 2024, 10_000, date(2024, 7, 18))
        self.assertGreaterEqual(pace.required_per_day, 0.0)

    def test_year_end_goal_met(self):
        log = make_log(date(2024, 1, 1), 366, 10_000)
        pace = Pace.compute(log, 2024, 10_000, date(2024, 12, 31))
        self.assertEqual(pace.remaining_days, 0)
        self.assertTrue(pace.is_complete)
        self.assertEqual(pace.required_per_day, 0.0)
        self.assertTrue(pace.will_meet_goal)

    def test_year_end_goal_missed(self):
        log = make_log(date(2024, 1, 1), 366, 5_000)
        pace = Pace.compute(log, 2024, 10_000, date(2024, 12, 31))
        self.assertEqual(pace.required_per_day, float("inf"))
        self.assertFalse(pace.will_meet_goal)

    def test_as_of_clamped_to_year_end(self):
        pace = Pace.compute(StepLog(), 2024, 10_000, date(2025, 3, 1))
        self.assertEqual(pace.as_of, date(2024, 12, 31))

    def test_as_of_before_year_rejected(self):
        with self.assertRaises(ValueError):
            Pace.compute(StepLog(), 2024, 10_000, date(2023, 12, 31))

    def test_invalid_goal_rejected(self):
        with self.assertRaises(ValueError):
            Pace.compute(StepLog(), 2024, 0, date(2024, 1, 1))

    def test_empty_log_coverage_zero(self):
        pace = Pace.compute(StepLog(), 2024, 10_000, date(2024, 1, 10))
        self.assertEqual(pace.coverage, 0.0)
        self.assertEqual(pace.total, 0)

    def test_coverage_counts_recorded_days_only(self):
        log = StepLog(
            [DayRecord(date(2024, 1, 1), 1000), DayRecord(date(2024, 1, 3), 1000)]
        )
        pace = Pace.compute(log, 2024, 10_000, date(2024, 1, 4))
        self.assertAlmostEqual(pace.coverage, 2 / 4)


if __name__ == "__main__":
    unittest.main()
