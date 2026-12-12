"""Human-readable renderers: plain text, Markdown and JSON."""

from __future__ import annotations

import json
from typing import Any, Dict, List, Tuple

from stepyear.pace import FILL_AVERAGE, Pace

BAR_FULL = "█"
BAR_EMPTY = "░"


def human_int(value: float) -> str:
    """Format a number with thousands separators, rounding to an int."""
    return f"{int(round(value)):,}"


def compact(value: float) -> str:
    """Short form for chart labels: 1.2M, 840k, 512."""
    value = float(value)
    for limit, suffix in ((1_000_000, "M"), (1_000, "k")):
        if abs(value) >= limit:
            scaled = value / limit
            text = f"{scaled:.1f}".rstrip("0").rstrip(".")
            return f"{text}{suffix}"
    return f"{int(round(value))}"


def progress_bar(progress: float, width: int = 22) -> str:
    """A text progress bar. Values outside 0..1 are clamped."""
    progress = min(max(progress, 0.0), 1.0)
    filled = int(round(progress * width))
    return BAR_FULL * filled + BAR_EMPTY * (width - filled)


def _needed_text(pace: Pace) -> str:
    if pace.is_complete:
        return "goal met" if pace.total >= pace.goal_total else "goal missed"
    if pace.required_per_day == float("inf"):
        return "unreachable"
    return f"{human_int(pace.required_per_day)} / day"


def _status_text(pace: Pace) -> str:
    sign = "+" if pace.delta >= 0 else "-"
    label = {"ahead": "ahead", "behind": "behind", "on_pace": "on pace"}[pace.status]
    return f"{sign}{human_int(abs(pace.delta))}  ({label})"


def _footnote(pace: Pace) -> str:
    if pace.missing_days == 0:
        return ""
    if pace.fill == FILL_AVERAGE:
        return (
            f"note: {pace.missing_days} of {pace.elapsed_days} days have no record; "
            f"they are counted at your recorded average of "
            f"{human_int(pace.average)} steps."
        )
    return (
        f"note: {pace.missing_days} of {pace.elapsed_days} days have no record and "
        "are counted as zero (--missing zero)."
    )


def render_text(pace: Pace) -> str:
    """The default terminal report."""
    rows: List[Tuple[str, str]] = [
        ("as of", f"{pace.as_of.isoformat()}  (day {pace.elapsed_days} of {pace.days_in_year})"),
        ("steps", f"{human_int(pace.recorded_total)} recorded"),
    ]
    if pace.imputed_steps:
        rows.append(
            ("est. total", f"{human_int(pace.total)}  "
             f"({human_int(pace.imputed_steps)} for {pace.missing_days} unlogged days)")
        )
    rows += [
        ("target", human_int(pace.expected)),
        ("pace", _status_text(pace)),
        ("average", f"{human_int(pace.average)} / day"),
        ("remaining", f"{pace.remaining_days} days"),
        ("needed", _needed_text(pace)),
        ("projected", f"{human_int(pace.projected_total)} by {pace.end.strftime('%b %d')}"),
        ("progress", f"[{progress_bar(pace.progress)}] {pace.progress * 100:.1f}%"),
        ("coverage", f"{pace.recorded_days} / {pace.elapsed_days} days recorded"),
    ]

    width = max(len(label) for label, _ in rows)
    lines = [f"stepyear · {pace.year} · goal {human_int(pace.goal_per_day)}/day", ""]
    lines += [f"  {label.ljust(width)}   {value}" for label, value in rows]

    footnote = _footnote(pace)
    if footnote:
        lines += ["", f"  {footnote}"]
    return "\n".join(lines)


def render_markdown(pace: Pace) -> str:
    """A table suitable for a README or a CI comment."""
    status = {"ahead": "ahead", "behind": "behind", "on_pace": "on pace"}[pace.status]
    rows = [
        f"| As of | {pace.as_of.isoformat()} (day {pace.elapsed_days}/{pace.days_in_year}) |",
        f"| Steps | {human_int(pace.recorded_total)} recorded |",
    ]
    if pace.imputed_steps:
        rows.append(f"| Estimated total | {human_int(pace.total)} |")
    rows += [
        f"| Target | {human_int(pace.expected)} |",
        f"| Pace | {pace.delta:+,} ({status}) |",
        f"| Average | {human_int(pace.average)} / day |",
        f"| Remaining | {pace.remaining_days} days |",
        f"| Needed | {_needed_text(pace)} |",
        f"| Projected | {human_int(pace.projected_total)} |",
        f"| Progress | {pace.progress * 100:.1f}% |",
        f"| Coverage | {pace.recorded_days}/{pace.elapsed_days} days |",
    ]
    lines = [f"### {pace.year} · {human_int(pace.goal_per_day)} steps/day", "", "| Metric | Value |", "| --- | --- |"]
    lines += rows
    footnote = _footnote(pace)
    if footnote:
        lines += ["", f"> {footnote}"]
    return "\n".join(lines)


def to_dict(pace: Pace) -> Dict[str, Any]:
    """A JSON-serialisable snapshot."""
    return {
        "year": pace.year,
        "goal_per_day": pace.goal_per_day,
        "goal_total": pace.goal_total,
        "start": pace.start.isoformat(),
        "end": pace.end.isoformat(),
        "as_of": pace.as_of.isoformat(),
        "fill": pace.fill,
        "recorded_total": pace.recorded_total,
        "recorded_days": pace.recorded_days,
        "missing_days": pace.missing_days,
        "imputed_steps": pace.imputed_steps,
        "total": pace.total,
        "expected": pace.expected,
        "delta": pace.delta,
        "status": pace.status,
        "average": round(pace.average, 2),
        "required_per_day": (
            None if pace.required_per_day == float("inf") else round(pace.required_per_day, 2)
        ),
        "remaining_days": pace.remaining_days,
        "elapsed_days": pace.elapsed_days,
        "progress": round(pace.progress, 6),
        "coverage": round(pace.coverage, 6),
        "projected_total": round(pace.projected_total, 2),
        "will_meet_goal": pace.will_meet_goal,
        "estimated": pace.is_estimated,
    }


def render_json(pace: Pace, indent: int = 2) -> str:
    return json.dumps(to_dict(pace), indent=indent, ensure_ascii=False)
