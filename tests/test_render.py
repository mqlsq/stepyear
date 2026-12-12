import json
import unittest
from datetime import date, timedelta

from stepyear.chart import render_svg
from stepyear.model import DayRecord, StepLog
from stepyear.pace import Pace
from stepyear.render import (
    compact,
    human_int,
    progress_bar,
    render_json,
    render_markdown,
    render_text,
    to_dict,
)


def sample():
    log = StepLog(DayRecord(date(2024, 1, 1) + timedelta(days=i), 9_000) for i in range(30))
    pace = Pace.compute(log, 2024, 10_000, date(2024, 1, 30))
    return log, pace


class TestFormatting(unittest.TestCase):
    def test_human_int(self):
        self.assertEqual(human_int(1234567), "1,234,567")
        self.assertEqual(human_int(999.6), "1,000")

    def test_compact(self):
        self.assertEqual(compact(1_234_567), "1.2M")
        self.assertEqual(compact(840_000), "840k")
        self.assertEqual(compact(512), "512")

    def test_progress_bar_bounds(self):
        self.assertEqual(progress_bar(0.0, 5), "░░░░░")
        self.assertEqual(progress_bar(1.0, 5), "█████")
        self.assertEqual(progress_bar(0.4, 5), "██░░░")
        self.assertEqual(progress_bar(-0.5, 5), "░░░░░")
        self.assertEqual(progress_bar(1.5, 5), "█████")


class TestRender(unittest.TestCase):
    def test_text_contains_key_facts(self):
        _, pace = sample()
        text = render_text(pace)
        self.assertIn("2024", text)
        self.assertIn("goal 10,000/day", text)
        self.assertIn("progress", text)
        self.assertIn("coverage", text)

    def test_text_warns_on_low_coverage(self):
        log = StepLog([DayRecord(date(2024, 1, 1), 5000)])
        pace = Pace.compute(log, 2024, 10_000, date(2024, 1, 30))
        self.assertIn("have no record", render_text(pace))

    def test_markdown_table(self):
        _, pace = sample()
        md = render_markdown(pace)
        self.assertIn("| Metric | Value |", md)
        self.assertIn("| Progress |", md)

    def test_json_round_trip(self):
        _, pace = sample()
        payload = json.loads(render_json(pace))
        self.assertEqual(payload["year"], 2024)
        self.assertEqual(payload["as_of"], "2024-01-30")
        self.assertEqual(payload["status"], "behind")

    def test_to_dict_serialises_infinities(self):
        log = StepLog(DayRecord(date(2024, 1, 1) + timedelta(days=i), 100) for i in range(366))
        pace = Pace.compute(log, 2024, 10_000, date(2024, 12, 31))
        payload = to_dict(pace)
        self.assertIsNone(payload["required_per_day"])
        json.dumps(payload)  # must not raise


class TestChart(unittest.TestCase):
    def test_svg_is_wellformed(self):
        log, pace = sample()
        svg = render_svg(log, pace)
        self.assertTrue(svg.startswith("<svg"))
        self.assertTrue(svg.endswith("</svg>"))
        self.assertIn("</text>", svg)
        self.assertNotIn("None", svg)

    def test_svg_with_empty_log(self):
        pace = Pace.compute(StepLog(), 2024, 10_000, date(2024, 1, 30))
        svg = render_svg(StepLog(), pace)
        self.assertIn("<svg", svg)
        self.assertNotIn("nan", svg.lower())


if __name__ == "__main__":
    unittest.main()
