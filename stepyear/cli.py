"""Command line interface."""

from __future__ import annotations

import argparse
import hashlib
import shutil
import sys
import time
import unicodedata
from datetime import date, timedelta
from pathlib import Path
from typing import List, Optional, Sequence

from stepyear import __version__
from stepyear.chart import render_svg
from stepyear.config import default_inbox, resolve_db
from stepyear.domain.model import StepLog
from stepyear.domain.pace import FILL_AVERAGE, FILL_CHOICES, Pace
from stepyear.parsers import load, parse_date
from stepyear.render import render_json, render_markdown, render_text
from stepyear.sources import DEDUPE_CHOICES, DEDUPE_MAX, SourceError, detect
from stepyear.store import Store, StoreError

DEFAULT_GOAL = 10_000


class CliError(Exception):
    """A user-facing problem: printed as ``error: ...`` without a traceback."""


# -- parser ---------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="stepyear",
        description="Track a yearly step goal: pace, projection, and what tomorrow needs.",
    )
    parser.add_argument("--version", action="version", version=f"stepyear {__version__}")
    sub = parser.add_subparsers(dest="command")

    report = sub.add_parser("report", help="show the current pace")
    _add_source_args(report)
    _add_db_arg(report)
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

    imp = sub.add_parser("import", help="read health data into the local database")
    imp.add_argument("paths", nargs="*", metavar="PATH",
                     help="Export.zip, export.xml, shortcut JSON, CSV or legacy log")
    _add_source_args(imp)
    _add_db_arg(imp)
    imp.add_argument("--dedupe", choices=DEDUPE_CHOICES, default=DEDUPE_MAX,
                     help="how to combine sources within a day (default: max)")
    imp.add_argument("--dry-run", action="store_true",
                     help="count samples without writing anything")
    imp.add_argument("--out", "-o", metavar="PATH", default=None,
                     help="legacy mode: convert the inputs to a single CSV")

    sync = sub.add_parser("sync", help="import new JSON files from the inbox")
    sync.add_argument("--inbox", default=None, metavar="DIR",
                      help=f"directory to scan (default: {default_inbox()})")
    sync.add_argument("--from", dest="sources", action="append", default=[],
                      metavar="PATH", help="also import this file")
    _add_db_arg(sync)
    sync.add_argument("--dedupe", choices=DEDUPE_CHOICES, default=DEDUPE_MAX)

    doctor = sub.add_parser("doctor", help="inspect coverage, sources and duplicates")
    _add_db_arg(doctor)
    doctor.add_argument("--days", type=int, default=30,
                        help="how many recent days to check for gaps (default: 30)")

    sub.add_parser("sources", help="list the supported data sources")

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


def _add_db_arg(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--db", default=None, metavar="PATH",
        help="SQLite database (default: $STEPYEAR_DB or the app data directory)",
    )


# -- helpers --------------------------------------------------------------


def _format(pace: Pace, fmt: str) -> str:
    if fmt == "json":
        return render_json(pace)
    if fmt == "markdown":
        return render_markdown(pace)
    return render_text(pace)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _pad(text: str, width: int) -> str:
    """Pad to ``width`` terminal columns, counting CJK as two."""
    used = sum(2 if unicodedata.east_asian_width(ch) in "WF" else 1 for ch in text)
    return text + " " * max(0, width - used)


def _log_from_files(paths: Sequence[str]) -> StepLog:
    if not paths:
        raise CliError(
            "no input. Pass --data FILE (CSV or legacy log), "
            "or run `stepyear import <export.zip>` first."
        )
    missing = [p for p in paths if not Path(p).exists()]
    if missing:
        raise CliError(f"file not found: {', '.join(missing)}")
    try:
        return StepLog(load(paths))
    except ValueError as exc:
        raise CliError(str(exc)) from None


def _log_from_store(db: Optional[str], year: int) -> StepLog:
    path = resolve_db(db)
    if not path.exists():
        raise CliError(
            f"no data: {path} does not exist. "
            "Run `stepyear import <export.zip>` first."
        )
    with Store(path) as store:
        records = store.daily_records(date(year, 1, 1), date(year, 12, 31))
    if not records:
        raise CliError(
            f"no data for {year} in {path}. "
            "Run `stepyear import <export.zip>` or pass --year."
        )
    return StepLog(records)


def _ingest(store: Store, path: str, dedupe: str) -> int:
    file_path = Path(path)
    source = detect(file_path)
    digest = _sha256(file_path)
    previous = store.last_import(str(file_path))
    if previous and previous["sha256"] == digest:
        print(f"skip {file_path.name}: unchanged since {previous['imported_at']}",
              file=sys.stderr)
        return 0
    started = time.time()
    result = store.add_samples(source.samples())
    store.record_import(
        str(file_path), digest, result.inserted, result.first_day, result.last_day
    )
    print(
        f"imported {result.inserted:,} samples from {file_path.name} "
        f"in {time.time() - started:.1f}s",
        file=sys.stderr,
    )
    return result.inserted


# -- commands -------------------------------------------------------------


def _cmd_report(args: argparse.Namespace) -> int:
    year = args.year or date.today().year
    as_of = parse_date(args.as_of) if args.as_of else date.today()
    paths = list(args.data) + list(args.log)
    log = _log_from_files(paths) if paths else _log_from_store(args.db, year)
    pace = Pace.compute(log, year, args.goal, as_of, fill=args.missing)

    print(_format(pace, args.format))

    if args.chart:
        Path(args.chart).write_text(render_svg(log, pace), encoding="utf-8")
        print(f"\nchart written to {args.chart}", file=sys.stderr)
    return 0


def _cmd_import(args: argparse.Namespace) -> int:
    paths = list(args.paths) + list(args.data) + list(args.log)
    if not paths:
        raise CliError("no input. Pass an Export.zip, export.xml, JSON or CSV.")

    if args.out:
        log = _log_from_files(paths)
        out = Path(args.out)
        lines = ["date,steps"]
        lines += [f"{record.day.isoformat()},{record.steps}" for record in log]
        out.write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(f"wrote {len(log)} days to {out}", file=sys.stderr)
        return 0

    if args.dry_run:
        for path in paths:
            count = sum(1 for _ in detect(path).samples())
            print(f"{Path(path).name}: {count:,} samples (dry run)")
        return 0

    db_path = resolve_db(args.db)
    with Store(db_path) as store:
        total = sum(_ingest(store, path, args.dedupe) for path in paths)
        days = store.recompute_daily(args.dedupe)
        stats = store.stats()

    print(
        f"{stats['days']:,} days · {stats['deduped_total']:,} steps · "
        f"{total:,} new samples · {db_path}"
    )
    return 0


def _cmd_sync(args: argparse.Namespace) -> int:
    inbox = Path(args.inbox).expanduser() if args.inbox else default_inbox()
    db_path = resolve_db(args.db)
    files: List[Path] = []
    if inbox.exists():
        files = sorted(p for p in inbox.glob("*.json") if p.is_file())
    elif not args.sources:
        raise CliError(f"inbox not found: {inbox}")

    explicit = [Path(p) for p in args.sources]
    missing = [str(p) for p in explicit if not p.exists()]
    if missing:
        raise CliError(f"file not found: {', '.join(missing)}")

    targets = [str(p) for p in files] + [str(p) for p in explicit]
    if not targets:
        print("nothing to sync")
        return 0

    processed = inbox / "processed"
    with Store(db_path) as store:
        for path in targets:
            _ingest(store, path, args.dedupe)
            if inbox.exists() and Path(path).parent == inbox:
                processed.mkdir(parents=True, exist_ok=True)
                shutil.move(str(path), str(processed / Path(path).name))
        store.recompute_daily(args.dedupe)
        stats = store.stats()

    print(f"{stats['days']:,} days · {stats['deduped_total']:,} steps · {db_path}")
    return 0


def _cmd_doctor(args: argparse.Namespace) -> int:
    db_path = resolve_db(args.db)
    if not db_path.exists():
        raise CliError(f"no database at {db_path}; run `stepyear import <export.zip>`")

    with Store(db_path) as store:
        stats = store.stats()
        if not stats["samples"]:
            raise CliError(f"{db_path} is empty; run `stepyear import <export.zip>`")
        sources = store.source_summary()
        today = date.today()
        start = today - timedelta(days=max(args.days, 1) - 1)
        present = {record.day for record in store.daily_records(start, today)}
        gaps = [
            start + timedelta(days=offset)
            for offset in range((today - start).days + 1)
            if start + timedelta(days=offset) not in present
        ]

    naive = int(stats["naive_total"])
    kept = int(stats["deduped_total"])
    removed = (1 - kept / naive) * 100 if naive else 0.0

    print("stepyear doctor")
    print(f"  database     {db_path}")
    print(f"  samples      {stats['samples']:,}")
    print(f"  days         {stats['days']:,}  ({stats['first_day']} .. {stats['last_day']})")
    print(f"  naive total  {naive:,}")
    print(f"  kept total   {kept:,}  ({removed:.1f}% removed as duplicates)")
    print()
    print(f"  {_pad('source', 22)}{'records':>10}{'steps':>14}   {'first':<12}{'last'}")
    for row in sources:
        print(
            f"  {_pad(row['source'], 22)}{row['records']:>10,}{int(row['steps']):>14,}   "
            f"{row['first_day']:<12}{row['last_day']}"
        )
    print()
    if gaps:
        shown = ", ".join(day.isoformat() for day in gaps[:5])
        suffix = "" if len(gaps) <= 5 else f" and {len(gaps) - 5} more"
        print(f"  last {args.days} days: {len(gaps)} missing ({shown}{suffix})")
    else:
        print(f"  last {args.days} days: complete")
    return 0


def _cmd_sources(_args: argparse.Namespace) -> int:
    rows = [
        ("apple-health", "Export.zip / export.xml", "Apple 健康全量导出（含华为、小米同步过来的步数）"),
        ("shortcuts", "*.json", "快捷指令每天写入的样本或每日合计"),
        ("tabular", "*.csv / *.tsv / *.txt", "通用 CSV 或旧版文本日志"),
    ]
    print(f"  {'kind':<14}{'input':<28}description")
    for kind, accepts, description in rows:
        print(f"  {kind:<14}{accepts:<28}{description}")
    return 0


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


# -- entry point ----------------------------------------------------------


COMMANDS = {
    "report": _cmd_report,
    "import": _cmd_import,
    "sync": _cmd_sync,
    "doctor": _cmd_doctor,
    "sources": _cmd_sources,
    "demo": _cmd_demo,
}


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command is None:
        parser.print_help()
        return 2

    handler = COMMANDS.get(args.command)
    if handler is None:
        parser.error(f"unknown command {args.command!r}")
        return 2
    try:
        return handler(args)
    except (CliError, SourceError, StoreError, ValueError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
