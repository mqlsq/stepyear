import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from stepyear.cli import main

FIXTURES = Path(__file__).parent / "fixtures"


def run(argv):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = main(argv)
    return code, out.getvalue(), err.getvalue()


class TestCli(unittest.TestCase):
    def test_demo(self):
        code, out, _ = run(["demo", "--year", "2024"])
        self.assertEqual(code, 0)
        self.assertIn("2024", out)
        self.assertIn("progress", out)

    def test_report_from_csv(self):
        code, out, _ = run(
            ["report", "--data", str(FIXTURES / "steps.csv"),
             "--year", "2024", "--as-of", "2024-01-10", "--goal", "10000"]
        )
        self.assertEqual(code, 0)
        self.assertIn("110,920", out)  # sum of the fixture

    def test_report_json(self):
        code, out, _ = run(
            ["report", "-d", str(FIXTURES / "steps.csv"),
             "--year", "2024", "--as-of", "2024-01-10", "--format", "json"]
        )
        self.assertEqual(code, 0)
        payload = json.loads(out)
        self.assertEqual(payload["year"], 2024)
        self.assertEqual(payload["recorded_days"], 10)

    def test_report_markdown(self):
        code, out, _ = run(
            ["report", "-d", str(FIXTURES / "steps.csv"),
             "--year", "2024", "--as-of", "2024-01-10", "--format", "markdown"]
        )
        self.assertEqual(code, 0)
        self.assertIn("| Metric | Value |", out)

    def test_legacy_log_and_chart(self):
        with tempfile.TemporaryDirectory() as tmp:
            chart = Path(tmp) / "chart.svg"
            code, out, err = run(
                ["report", "-l", str(FIXTURES / "legacy_sample.txt"),
                 "--year", "2024", "--as-of", "2024-01-30", "--chart", str(chart)]
            )
            self.assertEqual(code, 0)
            self.assertTrue(chart.exists())
            self.assertIn("<svg", chart.read_text(encoding="utf-8"))
            self.assertIn("chart written", err)

    def test_import_writes_csv(self):
        with tempfile.TemporaryDirectory() as tmp:
            out_csv = Path(tmp) / "out.csv"
            code, _, err = run(
                ["import", "-l", str(FIXTURES / "legacy_sample.txt"), "--out", str(out_csv)]
            )
            self.assertEqual(code, 0)
            text = out_csv.read_text(encoding="utf-8")
            self.assertTrue(text.startswith("date,steps\n"))
            self.assertEqual(len(text.strip().splitlines()), 3)
            self.assertIn("wrote 2 days", err)

    def test_no_input_fails_clearly(self):
        with self.assertRaises(SystemExit) as ctx:
            run(["report"])
        self.assertIn("no input", str(ctx.exception))

    def test_missing_file_fails_clearly(self):
        with self.assertRaises(SystemExit) as ctx:
            run(["report", "-d", "/nope/missing.csv"])
        self.assertIn("file not found", str(ctx.exception))

    def test_no_command_prints_help(self):
        code, out, _ = run([])
        self.assertEqual(code, 2)
        self.assertIn("usage", out.lower())


if __name__ == "__main__":
    unittest.main()
