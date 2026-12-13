"""Data sources: everything that can produce :class:`~stepyear.domain.model.Sample`."""

from __future__ import annotations

from pathlib import Path
from typing import Union

from stepyear.sources.apple_health import AppleHealthSource
from stepyear.sources.base import (
    DEDUPE_CHOICES,
    DEDUPE_MAX,
    DEDUPE_PRIORITY,
    DEDUPE_SUM,
    Source,
    SourceError,
    SourceInfo,
    canonical_source,
    daily_records,
)
from stepyear.sources.shortcuts import ShortcutsSource
from stepyear.sources.tabular import TabularSource

PathLike = Union[str, Path]


def detect(path: PathLike) -> Source:
    """Pick a source for ``path`` by extension."""
    suffix = Path(path).suffix.lower()
    if suffix == ".zip":
        return AppleHealthSource(path)
    if suffix == ".xml":
        return AppleHealthSource(path)
    if suffix == ".json":
        return ShortcutsSource(path)
    if suffix in (".csv", ".tsv", ".txt", ".log"):
        return TabularSource([path])
    raise SourceError(
        f"{path}: unsupported file type {suffix or '(none)'}; "
        "expected .zip, .xml, .json, .csv, .tsv, .txt or .log"
    )


__all__ = [
    "AppleHealthSource",
    "DEDUPE_CHOICES",
    "DEDUPE_MAX",
    "DEDUPE_PRIORITY",
    "DEDUPE_SUM",
    "ShortcutsSource",
    "Source",
    "SourceError",
    "SourceInfo",
    "TabularSource",
    "canonical_source",
    "daily_records",
    "detect",
]
