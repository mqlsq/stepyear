"""A dependency-free SVG chart: cumulative steps against the target line."""

from __future__ import annotations

from datetime import date
from math import floor, log10
from typing import List, Tuple

from stepyear.model import StepLog
from stepyear.pace import Pace
from stepyear.render import compact, human_int

WIDTH = 760
HEIGHT = 300
PAD_LEFT = 64
PAD_RIGHT = 28
PAD_TOP = 54
PAD_BOTTOM = 38

MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
          "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

STYLE = """
.bg{fill:#ffffff}
.title{font:600 14px -apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;fill:#111827}
.sub{font:12px -apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;fill:#6b7280}
.axis{font:11px -apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;fill:#9ca3af}
.grid{stroke:#e5e7eb;stroke-width:1}
.target{fill:none;stroke:#9ca3af;stroke-width:1.5;stroke-dasharray:5 4}
.actual{fill:none;stroke:#2563eb;stroke-width:2.25;stroke-linejoin:round;stroke-linecap:round}
.area{fill:#2563eb;opacity:0.08}
.today{stroke:#f59e0b;stroke-width:1.5;stroke-dasharray:3 3}
.legend{font:11px -apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;fill:#4b5563}
"""


def _nice_ticks(max_y: float, count: int = 4) -> List[float]:
    """Round tick values (1/2/2.5/5 x 10^k) so labels read 1M, 2M, not 912.5k."""
    raw = max_y / count
    magnitude = 10 ** floor(log10(raw)) if raw > 0 else 1
    for multiplier in (1, 2, 2.5, 5, 10):
        step = multiplier * magnitude
        if step >= raw:
            break
    ticks: List[float] = []
    value = 0.0
    while value <= max_y:
        ticks.append(value)
        value += step
    return ticks


def _x(index: int, days: int) -> float:
    plot_w = WIDTH - PAD_LEFT - PAD_RIGHT
    return PAD_LEFT + (index / max(days - 1, 1)) * plot_w


def _y(value: float, max_y: float) -> float:
    plot_h = HEIGHT - PAD_TOP - PAD_BOTTOM
    return PAD_TOP + plot_h - (value / max_y) * plot_h


def _cumulative(log: StepLog, pace: Pace) -> List[Tuple[int, int]]:
    """(day_index, cumulative_steps) for every recorded day up to ``as_of``."""
    points: List[Tuple[int, int]] = []
    running = 0
    for record in log.between(pace.start, pace.as_of):
        running += record.steps
        points.append(((record.day - pace.start).days, running))
    return points


def render_svg(log: StepLog, pace: Pace) -> str:
    """Render the year as an SVG string. No external assets, no fonts to load."""
    days = pace.days_in_year
    max_y = max(pace.goal_total, pace.total) * 1.08
    max_y = max(max_y, 1.0)

    parts: List[str] = []
    parts.append(
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{HEIGHT}" '
        f'viewBox="0 0 {WIDTH} {HEIGHT}" role="img" '
        f'aria-label="{pace.year} step progress: {human_int(pace.recorded_total)} recorded of '
        f'{human_int(pace.goal_total)} steps">'
    )
    parts.append(f"<style>{STYLE}</style>")
    parts.append(f'<rect class="bg" width="{WIDTH}" height="{HEIGHT}" rx="10"/>')

    parts.append(f'<text class="title" x="{PAD_LEFT}" y="26">{pace.year} · '
                 f'{human_int(pace.goal_per_day)} steps/day</text>')
    parts.append(
        f'<text class="sub" x="{PAD_LEFT}" y="44">{human_int(pace.recorded_total)} recorded '
        f'· {pace.recorded_days}/{pace.elapsed_days} days logged · '
        f'target {human_int(pace.goal_total)}</text>'
    )

    # Horizontal grid + y labels on round values
    for value in _nice_ticks(max_y):
        y = _y(value, max_y)
        parts.append(
            f'<line class="grid" x1="{PAD_LEFT}" y1="{y:.1f}" '
            f'x2="{WIDTH - PAD_RIGHT}" y2="{y:.1f}"/>'
        )
        parts.append(
            f'<text class="axis" x="{PAD_LEFT - 8}" y="{y + 4:.1f}" '
            f'text-anchor="end">{compact(value)}</text>'
        )

    # Month ticks
    for month in range(1, 13):
        index = (date(pace.year, month, 1) - pace.start).days
        x = _x(index, days)
        parts.append(
            f'<text class="axis" x="{x:.1f}" y="{HEIGHT - PAD_BOTTOM + 16}" '
            f'text-anchor="middle">{MONTHS[month - 1]}</text>'
        )

    # Target line: linear from 0 to goal_total
    parts.append(
        f'<line class="target" x1="{_x(0, days):.1f}" y1="{_y(0, max_y):.1f}" '
        f'x2="{_x(days - 1, days):.1f}" y2="{_y(pace.goal_total, max_y):.1f}"/>'
    )

    # Actual cumulative line
    points = _cumulative(log, pace)
    if points:
        coords = [(_x(0, days), _y(0, max_y))]
        coords += [(_x(i, days), _y(v, max_y)) for i, v in points]
        path = "M " + " L ".join(f"{x:.1f} {y:.1f}" for x, y in coords)
        area = path + f" L {coords[-1][0]:.1f} {_y(0, max_y):.1f} Z"
        parts.append(f'<path class="area" d="{area}"/>')
        parts.append(f'<path class="actual" d="{path}"/>')

    # Today marker
    today_x = _x(pace.elapsed_days - 1, days)
    parts.append(
        f'<line class="today" x1="{today_x:.1f}" y1="{PAD_TOP}" '
        f'x2="{today_x:.1f}" y2="{HEIGHT - PAD_BOTTOM}"/>'
    )
    parts.append(
        f'<text class="axis" x="{today_x + 5:.1f}" y="{PAD_TOP + 10}">'
        f'{pace.as_of.strftime("%b %d")}</text>'
    )

    # Legend
    legend_y = PAD_TOP + 4
    parts.append(
        f'<line class="actual" x1="{WIDTH - PAD_RIGHT - 190}" y1="{legend_y}" '
        f'x2="{WIDTH - PAD_RIGHT - 168}" y2="{legend_y}"/>'
    )
    parts.append(
        f'<text class="legend" x="{WIDTH - PAD_RIGHT - 162}" y="{legend_y + 4}">actual</text>'
    )
    parts.append(
        f'<line class="target" x1="{WIDTH - PAD_RIGHT - 100}" y1="{legend_y}" '
        f'x2="{WIDTH - PAD_RIGHT - 78}" y2="{legend_y}"/>'
    )
    parts.append(
        f'<text class="legend" x="{WIDTH - PAD_RIGHT - 72}" y="{legend_y + 4}">target</text>'
    )

    parts.append("</svg>")
    return "\n".join(parts)
