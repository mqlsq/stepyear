"""Pace math: where you are, and what the rest of the year demands.

A log is almost never complete. Someone forgets to sync for a week, or the
phone stays home. Treating those days as zero steps produces absurd advice
("walk 18,788 steps a day for the rest of the year"), so missing days are
filled explicitly and the fill is reported alongside the numbers.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from math import inf
from typing import Optional

from stepyear.domain.model import StepLog

#: Within this fraction of the expected total you are considered on pace.
ON_PACE_TOLERANCE = 0.01

#: How to treat days with no record.
FILL_AVERAGE = "average"  # assume the day looked like your recorded average
FILL_ZERO = "zero"  # assume zero steps (strict; usually wrong)
FILL_CHOICES = (FILL_AVERAGE, FILL_ZERO)


@dataclass(frozen=True)
class Pace:
    """A snapshot of progress toward a yearly goal.

    ``recorded_total`` is a fact. ``total`` is an estimate: it adds an
    imputation for unrecorded days, and ``imputed_steps`` says how much.
    """

    year: int
    goal_per_day: int
    start: date
    end: date
    as_of: date
    fill: str
    recorded_total: int
    recorded_days: int
    missing_days: int
    imputed_steps: int
    total: int
    elapsed_days: int
    remaining_days: int
    goal_total: int
    expected: int
    delta: int
    average: float
    required_per_day: float
    progress: float
    coverage: float
    projected_total: float

    @classmethod
    def compute(
        cls,
        log: StepLog,
        year: int,
        goal_per_day: int,
        as_of: Optional[date] = None,
        fill: str = FILL_AVERAGE,
    ) -> "Pace":
        if goal_per_day <= 0:
            raise ValueError(f"goal_per_day must be > 0, got {goal_per_day}")
        if fill not in FILL_CHOICES:
            raise ValueError(f"fill must be one of {FILL_CHOICES}, got {fill!r}")

        start = date(year, 1, 1)
        end = date(year, 12, 31)
        days_in_year = (end - start).days + 1

        as_of = as_of or date.today()
        if as_of < start:
            raise ValueError(
                f"as_of {as_of.isoformat()} is before the start of {year}"
            )
        if as_of > end:
            as_of = end

        elapsed_days = (as_of - start).days + 1
        remaining_days = days_in_year - elapsed_days

        recorded_total = log.total(start, as_of)
        recorded_days = log.recorded_days(start, as_of)
        missing_days = elapsed_days - recorded_days
        average = recorded_total / recorded_days if recorded_days else 0.0

        if fill == FILL_AVERAGE:
            imputed_steps = int(round(missing_days * average))
        else:
            imputed_steps = 0
        total = recorded_total + imputed_steps

        goal_total = days_in_year * goal_per_day
        expected = elapsed_days * goal_per_day
        delta = total - expected

        if remaining_days == 0:
            required_per_day = 0.0 if total >= goal_total else inf
        else:
            required_per_day = max(0.0, (goal_total - total) / remaining_days)

        # Project from the same total the rest of the report uses. Dividing by
        # the recorded-day count instead would contradict ``--missing zero``:
        # the projection would ignore the zeros the user asked for.
        projected_total = (total / elapsed_days) * days_in_year if elapsed_days else 0.0

        return cls(
            year=year,
            goal_per_day=goal_per_day,
            start=start,
            end=end,
            as_of=as_of,
            fill=fill,
            recorded_total=recorded_total,
            recorded_days=recorded_days,
            missing_days=missing_days,
            imputed_steps=imputed_steps,
            total=total,
            elapsed_days=elapsed_days,
            remaining_days=remaining_days,
            goal_total=goal_total,
            expected=expected,
            delta=delta,
            average=average,
            required_per_day=required_per_day,
            progress=total / goal_total,
            coverage=recorded_days / elapsed_days,
            projected_total=projected_total,
        )

    @property
    def days_in_year(self) -> int:
        return (self.end - self.start).days + 1

    @property
    def status(self) -> str:
        """``ahead``, ``behind`` or ``on_pace``."""
        if self.expected == 0:
            return "on_pace"
        if abs(self.delta) <= self.expected * ON_PACE_TOLERANCE:
            return "on_pace"
        return "ahead" if self.delta > 0 else "behind"

    @property
    def will_meet_goal(self) -> bool:
        """Whether the current average, sustained, reaches the goal."""
        return self.projected_total >= self.goal_total

    @property
    def is_complete(self) -> bool:
        return self.remaining_days == 0

    @property
    def is_estimated(self) -> bool:
        """True when the numbers depend on filled-in days."""
        return self.imputed_steps > 0
