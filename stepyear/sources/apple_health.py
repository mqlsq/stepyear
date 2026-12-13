"""Apple Health export parser (``Export.zip`` or a bare XML).

A real export is large: the probe used for this project was a 945 MB XML with
2.5 million records. The tree cannot be loaded in memory, so ``iterparse``
streams it and releases each element as soon as it has been read.

Two real-world quirks are handled here:

* The XML is not always called ``export.xml``. When the device name is Chinese
  the archive entry is ``导出.xml``, and Python decodes it as mojibake when the
  ZIP lacks the UTF-8 flag. The member is therefore chosen by size, skipping
  ``export_cda.xml`` (the 576 MB clinical document, which has no step data).
* The same watch can appear under two names that differ only by a non-breaking
  space; ``canonical_source`` collapses them.
"""

from __future__ import annotations

import zipfile
from datetime import datetime
from pathlib import Path
from typing import Callable, Iterator, List, Optional
import xml.etree.ElementTree as ET

from stepyear.domain.model import Sample
from stepyear.sources.base import SourceError, SourceInfo, canonical_source

STEP_TYPE = "HKQuantityTypeIdentifierStepCount"
SUPPORTED_METRICS = {"steps": STEP_TYPE}

_DATE_FORMATS = ("%Y-%m-%d %H:%M:%S %z", "%Y-%m-%d %H:%M:%S")


def _parse_datetime(value: str) -> datetime:
    text = (value or "").strip()
    for fmt in _DATE_FORMATS:
        try:
            parsed = datetime.strptime(text, fmt)
        except ValueError:
            continue
        if parsed.tzinfo is None:
            # Apple always writes an offset; fall back to local time so the
            # calendar day still matches what the user saw on the phone.
            parsed = parsed.replace(tzinfo=datetime.now().astimezone().tzinfo)
        return parsed
    raise ValueError(f"unsupported Apple Health timestamp {value!r}")


def _display_name(member: str) -> str:
    """Recover a readable name for archives without the UTF-8 flag."""
    try:
        return member.encode("cp437").decode("utf-8")
    except (UnicodeEncodeError, UnicodeDecodeError):
        return member


class AppleHealthSource:
    """Streams step-count records out of an Apple Health export."""

    info = SourceInfo(
        name="apple-health",
        kind="apple_health",
        description="Apple 健康导出（Export.zip 或 export.xml）",
    )

    def __init__(
        self,
        path: "str | Path",
        metric: str = "steps",
        progress: Optional[Callable[[int], None]] = None,
    ) -> None:
        if metric not in SUPPORTED_METRICS:
            raise SourceError(
                f"unsupported metric {metric!r}; Apple Health currently provides "
                f"{', '.join(sorted(SUPPORTED_METRICS))}"
            )
        self.path = Path(path)
        self.metric = metric
        self.record_type = SUPPORTED_METRICS[metric]
        self.progress = progress
        if not self.path.exists():
            raise SourceError(f"file not found: {self.path}")

    def samples(self) -> Iterator[Sample]:
        try:
            if self.path.suffix.lower() == ".zip":
                yield from self._from_zip()
            else:
                with open(self.path, "rb") as handle:
                    yield from self._parse(handle, self.path.name)
        except ET.ParseError as exc:
            raise SourceError(f"{self.path}: not a valid Apple Health XML ({exc})") from None
        except zipfile.BadZipFile as exc:
            raise SourceError(f"{self.path}: not a valid zip archive ({exc})") from None

    def _from_zip(self) -> Iterator[Sample]:
        with zipfile.ZipFile(self.path) as archive:
            member = self._pick_member(archive)
            with archive.open(member) as handle:
                yield from self._parse(handle, _display_name(member))

    @staticmethod
    def _pick_member(archive: zipfile.ZipFile) -> str:
        candidates: List[str] = [
            name
            for name in archive.namelist()
            if name.lower().endswith(".xml") and "cda" not in name.lower()
        ]
        if not candidates:
            raise SourceError("archive contains no export XML")
        return max(candidates, key=lambda name: archive.getinfo(name).file_size)

    def _parse(self, handle, origin: str) -> Iterator[Sample]:
        count = 0
        for _, elem in ET.iterparse(handle, events=("end",)):
            if elem.tag != "Record":
                elem.clear()
                continue
            if elem.get("type") != self.record_type:
                elem.clear()
                continue
            raw_value = elem.get("value")
            raw_start = elem.get("startDate")
            raw_end = elem.get("endDate")
            if raw_value is None or raw_start is None or raw_end is None:
                elem.clear()
                continue
            try:
                value = float(raw_value)
                start = _parse_datetime(raw_start)
                end = _parse_datetime(raw_end)
            except ValueError:
                elem.clear()
                continue
            if value <= 0 or end < start:
                elem.clear()
                continue

            count += 1
            if self.progress and count % 50_000 == 0:
                self.progress(count)
            yield Sample(
                metric=self.metric,
                start=start,
                end=end,
                value=value,
                source=canonical_source(elem.get("sourceName", "")),
                device=elem.get("sourceVersion", "") or "",
                origin=origin,
            )
            elem.clear()
