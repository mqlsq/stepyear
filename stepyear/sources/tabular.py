"""CSV and legacy text logs, kept as the universal fallback."""

from __future__ import annotations

from datetime import datetime, time, timedelta
from pathlib import Path
from typing import Iterable, Iterator, List, Union

from stepyear.domain.model import Sample
from stepyear.parsers import load
from stepyear.sources.base import SourceInfo

PathLike = Union[str, Path]


class TabularSource:
    """``date,steps`` CSV or the legacy ``====`` text log."""

    info = SourceInfo(
        name="tabular",
        kind="tabular",
        description="CSV（date,steps）或旧版文本日志",
    )

    def __init__(self, paths: Iterable[PathLike], source: str = "csv") -> None:
        self.paths: List[Path] = [Path(p) for p in paths]
        self.source = source

    def samples(self) -> Iterator[Sample]:
        tz = datetime.now().astimezone().tzinfo
        for path in self.paths:
            for record in load([path]):
                start = datetime.combine(record.day, time.min, tzinfo=tz)
                yield Sample(
                    metric="steps",
                    start=start,
                    end=start + timedelta(days=1),
                    value=record.steps,
                    source=self.source,
                    origin=str(path),
                )
