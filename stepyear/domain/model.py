"""Domain model: raw samples and a sparse log of daily step counts."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from typing import Dict, Iterable, Iterator, List, Optional


@dataclass(frozen=True)
class Sample:
    """One measurement written by one source.

    ``start`` and ``end`` are timezone-aware. Apple Health stamps every record
    with the UTC offset in force where the phone was, and the calendar day must
    be taken from that wall clock rather than from the machine's timezone.
    """

    metric: str
    start: datetime
    end: datetime
    value: float
    source: str
    device: str = ""
    origin: str = ""

    def __post_init__(self) -> None:
        if self.value < 0:
            raise ValueError(f"sample value must be >= 0, got {self.value}")
        if self.end < self.start:
            raise ValueError("sample end is before start")

    @property
    def day(self) -> date:
        """The local calendar day the sample starts on."""
        return self.start.date()


@dataclass(frozen=True)
class DayRecord:
    """One day's step count."""

    day: date
    steps: int

    def __post_init__(self) -> None:
        if self.steps < 0:
            raise ValueError(f"steps must be >= 0, got {self.steps}")


class StepLog:
    """A sparse collection of daily step counts.

    Days without a record are *missing*, not zero. The distinction matters:
    treating a forgotten day as 0 steps would silently ruin every average.
    """

    def __init__(self, records: Iterable[DayRecord] = ()) -> None:
        self._days: Dict[date, int] = {}
        self.duplicates = 0
        for record in records:
            self.add(record.day, record.steps)

    def add(self, day: date, steps: int) -> None:
        """Add a record. A repeated day keeps the higher value.

        Step counters are read repeatedly during the day, so a later record for
        the same day is usually a more complete count.
        """
        if steps < 0:
            raise ValueError(f"steps must be >= 0, got {steps}")
        if day in self._days:
            self.duplicates += 1
            self._days[day] = max(self._days[day], steps)
        else:
            self._days[day] = steps

    def extend(self, records: Iterable[DayRecord]) -> None:
        for record in records:
            self.add(record.day, record.steps)

    def __len__(self) -> int:
        return len(self._days)

    def __contains__(self, day: object) -> bool:
        return day in self._days

    def __iter__(self) -> Iterator[DayRecord]:
        for day in sorted(self._days):
            yield DayRecord(day, self._days[day])

    def get(self, day: date, default: Optional[int] = None) -> Optional[int]:
        return self._days.get(day, default)

    def between(self, start: date, end: date) -> List[DayRecord]:
        """Records in ``[start, end]``, ascending."""
        return [r for r in self if start <= r.day <= end]

    def total(self, start: date, end: date) -> int:
        return sum(r.steps for r in self.between(start, end))

    def recorded_days(self, start: date, end: date) -> int:
        return len(self.between(start, end))

    @property
    def first_day(self) -> Optional[date]:
        return min(self._days) if self._days else None

    @property
    def last_day(self) -> Optional[date]:
        return max(self._days) if self._days else None
