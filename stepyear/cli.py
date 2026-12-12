"""Command line interface."""

from __future__ import annotations

import argparse
import sys
from datetime import date, timedelta
from pathlib import Path
from typing import List, Optional, Sequence

from stepyear import __version__
from stepyear.chart import render_svg
from stepyear.model import DayRecord, StepLog
from stepyear.pace import FILL_CHOICES, FILL_AVERAGE, Pace
from stepyear.parsers import load, parse_date
from stepyear.render import render_json, render_markdown, render_text

DEFAULT_GOAL = 10_000


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="stepyear",
        description="Track a yearly step goal: pace, projection, and what tomorrow needs.",
    )
    parser.add_argument("--version", action="version", version=f"stepyear {__version__}")
    sub = parser.add_subparsers(dest="command")

    report = sub.add_parser("report", help="show the current pace")
    _add_source_args(report)
    report.add_argument("--goal", type=int, default=DEFAULT_GOAL,
                        help=f"steps per day (default: {DEFAULT_GOAL:,})")
    report.add_argument("--year", type=int, default=None, help="default: current year")
    report.add_argument("--as-of", dest="as_of", default=None,
                        help="evaluate at this date (YYYY-MM-DD); default: today")
    report.add_argument("--format", choices=("text", "markdown", "json"), default="text")
    report.add_argument("--missing", choices=FILL_CHOICES, default=FILL_AVERAGE,
                        help="how to treat days with no record (default: average)")
    report.add_argument("--chart", metavar="PATH", default=None,
                        help="also write an SVG chart to PATH")

    imp = sub.add_parser("import", help="convert legacy logs to a single CSV")
    _add_source_args(imp)
    imp.add_argument("--out", "-o", required=True, metavar="PATH", help="CSV to write")

    demo = sub.add_parser("demo", help="run against generated sample data")
    demo.add_argument("--goal", type=int, default=DEFAULT_GOAL)
    demo.add_argument("--year", type=int, default=None)
    demo.add_argument("--format", choices=("text", "markdown", "json"), default="text")
    demo.add_argument("--missing", choices=FILL_CHOICES, default=FILL_AVERAGE)
    demo.add_argument("--chart", metavar="PATH", default=None)
    demo.add_argument("--as-of", dest="as_of", default=None,
                      help="evaluate at this date (YYYY-MM-DD)")

    return parser


def _add_source_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--data", "-d", action="extend", nargs="+", default=[], metavar="PATH",
        help="CSV (date,steps) or legacy .txt log; accepts several files",
    )
    parser.add_argument(
        "--log", "-l", action="extend", nargs="+", default=[], metavar="PATH",
        help="alias for --data, for legacy logs",
    )


def _build_log(paths: Sequence[str]) -> StepLog:
    if not paths:
        raise SystemExit(
            "error: no input. Pass --data FILE (CSV or legacy log), or try `stepyear demo`."
        )
    missing = [p for p in paths if not Path(p).exists()]
    if missing:
        raise SystemExit(f"error: file not found: {', '.join(missing)}")
    return StepLog(load(paths))


def _format(pace: Pace, fmt: str) -> str:
    if fmt == "json":
        return render_json(pace)
    if fmt == "markdown":
        return render_markdown(pace)
    return render_text(pace)


def _demo_log(year: int, as_of: date) -> StepLog:
    """Deterministic sample data: weekdays ~9k, weekends ~14k, some gaps."""
    import random

    rng = random.Random(20240101 + year)
    log = StepLog()
    day = date(year, 1, 1)
    while day <= as_of:
        if rng.random() > 0.12:  # 12% of days are missing
            base = 14_000 if day.weekday() >= 5 else 9_200
            log.add(day, max(500, int(rng.gauss(base, 2_600))))
        day += timedelta(days=1)
    return log


def _cmd_report(args: argparse.Namespace) -> int:
    year = args.year or date.today().year
    as_of = parse_date(args.as_of) if args.as_of else date.today()
    log = _build_log(list(args.data) + list(args.log))
    pace = Pace.compute(log, year, args.goal, as_of, fill=args.missing)

    print(_format(pace, args.format))

    if args.chart:
        Path(args.chart).write_text(render_svg(log, pace), encoding="utf-8")
        print(f"\nchart written to {args.chart}", file=sys.stderr)
    return 0


def _cmd_import(args: argparse.Namespace) -> int:
    log = _build_log(list(args.data) + list(args.log))
    out = Path(args.out)
    lines = ["date,steps"]
    lines += [f"{record.day.isoformat()},{record.steps}" for record in log]
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote {len(log)} days to {out}", file=sys.stderr)
    return 0


def _cmd_demo(args: argparse.Namespace) -> int:
    year = args.year or date.today().year
    if args.as_of:
        as_of = parse_date(args.as_of)
    else:
        today = date.today()
        as_of = today if today.year == year else date(year, 12, 31)
    log = _demo_log(year, as_of)
    pace = Pace.compute(log, year, args.goal, as_of, fill=args.missing)
    print(_format(pace, args.format))
    if args.chart:
        Path(args.chart).write_text(render_svg(log, pace), encoding="utf-8")
        print(f"\nchart written to {args.chart}", file=sys.stderr)
    return 0


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command is None:
        parser.print_help()
        return 2
    if args.command == "report":
        return _cmd_report(args)
    if args.command == "import":
        return _cmd_import(args)
    if args.command == "demo":
        return _cmd_demo(args)
    parser.error(f"unknown command {args.command!r}")
    return 2


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
