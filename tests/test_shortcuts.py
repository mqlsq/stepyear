import json
import tempfile
import unittest
from datetime import date
from pathlib import Path

from stepyear.sources import ShortcutsSource, detect
from stepyear.sources.base import SourceError, daily_records


class TestShortcutsSource(unittest.TestCase):
    def write(self, tmp: str, payload) -> Path:
        path = Path(tmp) / "day.json"
        path.write_text(json.dumps(payload), encoding="utf-8")
        return path

    def test_days_payload(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self.write(tmp, {"days": [{"date": "2024-03-09", "steps": 8412}]})
            records = daily_records(ShortcutsSource(path).samples())
        self.assertEqual(records[0].steps, 8412)
        self.assertEqual(records[0].day, date(2024, 3, 9))

    def test_samples_payload(self):
        payload = {
            "schema": 1,
            "samples": [
                {
                    "start": "2024-03-09T08:00:00+08:00",
                    "end": "2024-03-09T09:00:00+08:00",
                    "value": 4000,
                    "source": "Apple Watch",
                }
            ],
        }
        with tempfile.TemporaryDirectory() as tmp:
            path = self.write(tmp, payload)
            records = daily_records(ShortcutsSource(path).samples())
        self.assertEqual(records[0].steps, 4000)

    def test_single_day_payload(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self.write(tmp, {"date": "2024-03-09", "steps": 500})
            records = daily_records(ShortcutsSource(path).samples())
        self.assertEqual(records[0].steps, 500)

    def test_detect_by_extension(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self.write(tmp, {"days": []})
            self.assertIsInstance(detect(path), ShortcutsSource)

    def test_invalid_payload(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self.write(tmp, {"nope": 1})
            with self.assertRaises(SourceError):
                list(ShortcutsSource(path).samples())

    def test_invalid_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bad.json"
            path.write_text("{", encoding="utf-8")
            with self.assertRaises(SourceError):
                list(ShortcutsSource(path).samples())
