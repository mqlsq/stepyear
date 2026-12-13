"""The JSON written by the free Apple Shortcuts automation.

Two shapes are accepted so the shortcut can stay simple:

* raw samples -- what the shortcut writes when it iterates Health samples::

      {"schema": 1, "samples": [
          {"start": "2026-12-12T08:00:00+08:00",
           "end":   "2026-12-12T09:00:00+08:00",
           "value": 4123, "source": "Apple Watch"}
      ]}

* daily totals -- easy to write by hand or with a single "Calculate
  Statistics" action::

      {"days": [{"date": "2026-12-12", "steps": 8412}]}
"""

from __future__ import annotations

import json
from datetime import datetime, time, timedelta
from pathlib import Path
from typing import Any, Iterator

from stepyear.domain.model import Sample
from stepyear.parsers import parse_date
from stepyear.sources.base import SourceError, SourceInfo, canonical_source


class ShortcutsSource:
    info = SourceInfo(
        name="shortcuts",
        kind="shortcuts",
        description="快捷指令导出的 JSON（原始样本或每日合计）",
    )

    def __init__(self, path: "str | Path", source: str = "shortcuts") -> None:
        self.path = Path(path)
        self.source = source
        if not self.path.exists():
            raise SourceError(f"file not found: {self.path}")

    def samples(self) -> Iterator[Sample]:
        try:
            payload: Any = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise SourceError(f"{self.path}: invalid JSON ({exc})") from None
        if not isinstance(payload, dict):
            raise SourceError(f"{self.path}: expected a JSON object")

        if "samples" in payload:
            yield from self._from_samples(payload["samples"])
        elif "days" in payload:
            yield from self._from_days(payload["days"])
        elif "date" in payload and "steps" in payload:
            yield from self._from_days([payload])
        else:
            raise SourceError(
                f"{self.path}: expected 'samples', 'days' or a single 'date'+'steps'"
            )

    def _from_samples(self, items: Any) -> Iterator[Sample]:
        if not isinstance(items, list):
            raise SourceError(f"{self.path}: 'samples' must be a list")
        for item in items:
            if not isinstance(item, dict):
                continue
            try:
                start = datetime.fromisoformat(str(item["start"]))
                end = datetime.fromisoformat(str(item["end"]))
                value = float(item["value"])
            except (KeyError, TypeError, ValueError):
                continue
            if value <= 0 or end < start:
                continue
            yield Sample(
                metric="steps",
                start=start,
                end=end,
                value=value,
                source=canonical_source(str(item.get("source", self.source))),
                origin=str(self.path),
            )

    def _from_days(self, items: Any) -> Iterator[Sample]:
        if not isinstance(items, list):
            raise SourceError(f"{self.path}: 'days' must be a list")
        tz = datetime.now().astimezone().tzinfo
        for item in items:
            if not isinstance(item, dict):
                continue
            try:
                day = parse_date(str(item["date"]))
                steps = int(float(item["steps"]))
            except (KeyError, TypeError, ValueError):
                continue
            if steps < 0:
                continue
            start = datetime.combine(day, time.min, tzinfo=tz)
            yield Sample(
                metric="steps",
                start=start,
                end=start + timedelta(days=1),
                value=steps,
                source=self.source,
                origin=str(self.path),
            )
