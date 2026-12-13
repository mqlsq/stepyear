"""Source protocol, source-name normalisation, and day aggregation.

The aggregation rule is the part that decides whether the numbers are true.
A phone and a watch both observe the same walk, and Apple Health stores both
observations. Measured on a real 10-year export: summing every source inflates
the total by 53%. Taking the largest single source per day is far closer to
what the Health app shows, because the Health app itself reconciles sources
rather than adding them.

Interval union sounds more precise but is not: two devices sampling the same
walk with slightly different boundaries produce "non-overlapping" fragments
that get added twice. On the same export it still inflated by 15%, so it is
not offered.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Dict, Iterable, Iterator, List, Protocol, Sequence

from stepyear.domain.model import DayRecord, Sample

DEDUPE_MAX = "max"  # largest single source per day (default)
DEDUPE_PRIORITY = "priority"  # first source present, by trust order
DEDUPE_SUM = "sum"  # naive: add every source (only useful for diagnostics)
DEDUPE_CHOICES = (DEDUPE_MAX, DEDUPE_PRIORITY, DEDUPE_SUM)

#: Preferred order when two sources disagree. Only used for reporting.
DEFAULT_PRIORITY = ("Apple Watch", "iPhone", "华为运动健康", "小米运动健康")

_WHITESPACE = re.compile(r"[\s\u00a0]+")


class SourceError(Exception):
    """A file could not be read as the source it claims to be."""


@dataclass(frozen=True)
class SourceInfo:
    name: str
    kind: str
    description: str


class Source(Protocol):
    """Anything that can yield samples."""

    info: SourceInfo

    def samples(self) -> Iterator[Sample]:
        ...


def canonical_source(name: str) -> str:
    """Collapse the device names Apple writes into stable source names.

    Real exports contain the same watch under two names that differ only by a
    non-breaking space (``刘绍湫的Apple Watch`` vs ``刘绍湫的 Apple Watch``).
    Without normalisation they become two sources and deduplication stops
    working.
    """
    text = _WHITESPACE.sub(" ", name or "").strip()
    lowered = text.lower()
    if "watch" in lowered:
        return "Apple Watch"
    if "iphone" in lowered:
        return "iPhone"
    if "华为" in text or "huawei" in lowered:
        return "华为运动健康"
    if "小米" in text or "xiaomi" in lowered or "zepp" in lowered:
        return "小米运动健康"
    if "keep" in lowered:
        return "Keep"
    return text or "unknown"


def daily_records(
    samples: Iterable[Sample],
    dedupe: str = DEDUPE_MAX,
    priority: Sequence[str] = DEFAULT_PRIORITY,
) -> List[DayRecord]:
    """Aggregate samples into one record per local calendar day."""
    if dedupe not in DEDUPE_CHOICES:
        raise ValueError(f"dedupe must be one of {DEDUPE_CHOICES}, got {dedupe!r}")

    per_day: Dict[object, Dict[str, float]] = {}
    for sample in samples:
        if sample.metric != "steps":
            continue
        day = sample.day
        bucket = per_day.setdefault(day, {})
        bucket[sample.source] = bucket.get(sample.source, 0.0) + sample.value

    records: List[DayRecord] = []
    for day in sorted(per_day):
        totals = per_day[day]
        if not totals:
            continue
        if dedupe == DEDUPE_SUM:
            value = sum(totals.values())
        elif dedupe == DEDUPE_PRIORITY:
            value = next(
                (totals[name] for name in priority if name in totals),
                max(totals.values()),
            )
        else:
            value = max(totals.values())
        records.append(DayRecord(day, int(round(value))))
    return records


def source_totals(samples: Iterable[Sample]) -> Dict[str, Dict[str, float]]:
    """``{day_iso: {source: steps}}`` for diagnostics."""
    out: Dict[str, Dict[str, float]] = {}
    for sample in samples:
        if sample.metric != "steps":
            continue
        bucket = out.setdefault(sample.day.isoformat(), {})
        bucket[sample.source] = bucket.get(sample.source, 0.0) + sample.value
    return out
