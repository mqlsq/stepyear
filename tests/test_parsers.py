import tempfile
import unittest
from datetime import date
from pathlib import Path

from stepyear.parsers import (
    load,
    parse_date,
    read_csv,
    read_legacy_log,
)

FIXTURES = Path(__file__).parent / "fixtures"


class TestParseDate(unittest.TestCase):
    def test_iso(self):
        self.assertEqual(parse_date("2024-01-30"), date(2024, 1, 30))

    def test_slashes(self):
        self.assertEqual(parse_date("2024/01/30"), date(2024, 1, 30))

    def test_dots(self):
        self.assertEqual(parse_date("2024.01.30"), date(2024, 1, 30))

    def test_invalid(self):
        with self.assertRaises(ValueError):
            parse_date("30/01/2024")


class TestCsv(unittest.TestCase):
    def test_reads_fixture_with_header(self):
        records = read_csv(FIXTURES / "steps.csv")
        self.assertEqual(len(records), 10)
        self.assertEqual(records[0].day, date(2024, 1, 1))
        self.assertEqual(records[0].steps, 10234)

    def test_headerless(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "a.csv"
            path.write_text("2024-01-01,100\n2024-01-02,200\n", encoding="utf-8")
            records = read_csv(path)
        self.assertEqual([r.steps for r in records], [100, 200])

    def test_blank_lines_and_comments(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "a.csv"
            path.write_text("\n# comment\n2024-01-01,100\n\n", encoding="utf-8")
            records = read_csv(path)
        self.assertEqual(len(records), 1)

    def test_bad_row_reports_line(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "a.csv"
            path.write_text("date,steps\n2024-01-01,100\nnot-a-date,5\n", encoding="utf-8")
            with self.assertRaises(ValueError) as ctx:
                read_csv(path)
        self.assertIn(":3:", str(ctx.exception))


class TestLegacyLog(unittest.TestCase):
    def test_parses_daily_blocks_only(self):
        records = read_legacy_log(FIXTURES / "legacy_sample.txt")
        # The 2022 block has no daily count and must be skipped.
        self.assertEqual([r.day for r in records], [date(2024, 1, 29), date(2024, 1, 30)])
        self.assertEqual([r.steps for r in records], [10749, 10901])

    def test_tolerates_garbage(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "a.txt"
            path.write_text("hello\n====\nworld\n", encoding="utf-8")
            self.assertEqual(read_legacy_log(path), [])


class TestLoadDispatch(unittest.TestCase):
    def test_mixed_sources(self):
        records = load([FIXTURES / "steps.csv", FIXTURES / "legacy_sample.txt"])
        self.assertEqual(len(records), 12)

    def test_unknown_extension(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "a.json"
            path.write_text("{}", encoding="utf-8")
            with self.assertRaises(ValueError):
                load([path])


if __name__ == "__main__":
    unittest.main()
