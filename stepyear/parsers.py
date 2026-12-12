"""Readers for the formats stepyear understands.

Two formats are supported:

* CSV -- ``date,steps`` per line, header optional. The lingua franca; anything
  can be exported to it.
* The legacy log -- a plain-text file written by an earlier personal script,
  with one ``====`` delimited block per day::

      日期:2024年01月30日 22时40分
       [日步数统计]
        今日步行 10901 步

  Only blocks that carry a daily count are read; the older cumulative-only
  variant is skipped.
"""

from __future__ import annotations

import csv
import re
from datetime import date, datetime
from pathlib import Path
from typing import Iterable, Iterator, List, Union

from stepyear.model import DayRecord

PathLike = Union[str, Path]

_DATE_FORMATS = ("%Y-%m-%d", "%Y/%m/%d", "%Y.%m.%d")

_BLOCK_SEPARATOR = re.compile(r"^\s*={3,}\s*$", re.MULTILINE)
_LEGACY_DATE = re.compile(r"日期[:：]\s*(\d{4})\s*年\s*(\d{1,2})\s*月\s*(\d{1,2})\s*日")
_LEGACY_DAILY = re.compile(r"今日步行\s*([\d,]+)\s*步")


def parse_date(value: str) -> date:
    """Parse the date formats stepyear accepts."""
    text = value.strip()
    for fmt in _DATE_FORMATS:
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    raise ValueError(
        f"unsupported date {value!r}; expected YYYY-MM-DD, YYYY/MM/DD or YYYY.MM.DD"
    )


def read_csv(path: PathLike) -> List[DayRecord]:
    """Read ``date,steps`` rows. A header row is optional and ignored."""
    records: List[DayRecord] = []
    with open(path, newline="", encoding="utf-8-sig") as handle:
        for lineno, row in enumerate(csv.reader(handle), start=1):
            if not row or not row[0].strip() or row[0].lstrip().startswith("#"):
                continue
            if len(row) < 2:
                raise ValueError(f"{path}:{lineno}: expected 'date,steps'")
            raw_date, raw_steps = row[0].strip(), row[1].strip()
            try:
                day = parse_date(raw_date)
            except ValueError:
                if lineno == 1:
                    continue  # header row
                raise ValueError(f"{path}:{lineno}: bad date {raw_date!r}") from None
            try:
                steps = int(float(raw_steps.replace(",", "")))
            except ValueError:
                raise ValueError(f"{path}:{lineno}: bad step count {raw_steps!r}") from None
            records.append(DayRecord(day, steps))
    return records


def iter_legacy_blocks(text: str) -> Iterator[str]:
    """Yield the ``====``-delimited blocks of a legacy log."""
    for block in _BLOCK_SEPARATOR.split(text):
        if block.strip():
            yield block


def read_legacy_log(path: PathLike) -> List[DayRecord]:
    """Read the legacy text log produced by the original personal script."""
    text = Path(path).read_text(encoding="utf-8", errors="replace")
    records: List[DayRecord] = []
    for block in iter_legacy_blocks(text):
        date_match = _LEGACY_DATE.search(block)
        steps_match = _LEGACY_DAILY.search(block)
        if not date_match or not steps_match:
            continue
        year, month, day = (int(part) for part in date_match.groups())
        steps = int(steps_match.group(1).replace(",", ""))
        records.append(DayRecord(date(year, month, day), steps))
    return records


def load(paths: Iterable[PathLike]) -> List[DayRecord]:
    """Load records from any mix of CSV and legacy logs, by file extension."""
    records: List[DayRecord] = []
    for path in paths:
        suffix = Path(path).suffix.lower()
        if suffix in (".csv", ".tsv"):
            records.extend(read_csv(path))
        elif suffix in (".txt", ".log"):
            records.extend(read_legacy_log(path))
        else:
            raise ValueError(
                f"{path}: unsupported extension {suffix!r}; use .csv or .txt"
            )
    return records
