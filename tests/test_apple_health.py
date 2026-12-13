import tempfile
import unittest
import zipfile
from datetime import date
from pathlib import Path

from stepyear.sources import detect
from stepyear.sources.apple_health import AppleHealthSource
from stepyear.sources.base import SourceError, daily_records

EXPORT = """<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE HealthData>
<HealthData locale="zh_CN">
 <Record type="HKQuantityTypeIdentifierStepCount" sourceName="iPhone 15 Pro Max"
         startDate="2024-03-09 08:00:00 +0800" endDate="2024-03-09 09:00:00 +0800"
         value="4000"/>
 <Record type="HKQuantityTypeIdentifierStepCount" sourceName="刘绍湫的Apple\u00a0Watch"
         startDate="2024-03-09 08:00:00 +0800" endDate="2024-03-09 09:00:00 +0800"
         value="4000"/>
 <Record type="HKQuantityTypeIdentifierStepCount" sourceName="刘绍湫的 Apple Watch"
         startDate="2024-03-09 18:00:00 +0800" endDate="2024-03-09 19:00:00 +0800"
         value="3000"/>
 <Record type="HKQuantityTypeIdentifierHeartRate" sourceName="Apple Watch"
         startDate="2024-03-09 08:00:00 +0800" endDate="2024-03-09 08:00:00 +0800"
         value="72"/>
 <Record type="HKQuantityTypeIdentifierStepCount" sourceName="华为运动健康"
         startDate="2024-03-09 23:30:00 +0800" endDate="2024-03-09 23:59:00 +0800"
         value="500"/>
 <Record type="HKQuantityTypeIdentifierStepCount" sourceName="小米运动健康"
         startDate="2024-03-09 10:00:00 -0500" endDate="2024-03-09 11:00:00 -0500"
         value="600"/>
 <Record type="HKQuantityTypeIdentifierStepCount" sourceName="iPhone"
         startDate="2024-03-10 08:00:00 +0800" endDate="2024-03-10 09:00:00 +0800"
         value="not-a-number"/>
</HealthData>
"""


def make_zip(tmp: Path, xml: str = EXPORT) -> Path:
    path = tmp / "导出.zip"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("apple_health_export/导出.xml", xml)
        # The clinical document is bigger but must be ignored.
        archive.writestr("apple_health_export/export_cda.xml", "<ClinicalDocument/>" + " " * 5000)
    return path


class TestAppleHealthSource(unittest.TestCase):
    def test_reads_zip_and_skips_cda(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = make_zip(Path(tmp))
            samples = list(AppleHealthSource(path).samples())
        # five step records; the heart-rate record and the malformed value are skipped
        self.assertEqual(len(samples), 5)
        self.assertTrue(all(s.metric == "steps" for s in samples))

    def test_source_names_are_canonical(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = make_zip(Path(tmp))
            sources = {s.source for s in AppleHealthSource(path).samples()}
        self.assertEqual(
            sources, {"iPhone", "Apple Watch", "华为运动健康", "小米运动健康"}
        )

    def test_day_comes_from_the_record_offset(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = make_zip(Path(tmp))
            samples = list(AppleHealthSource(path).samples())
        # the 23:30 +0800 and the 10:00 -0500 records are both on March 9 local
        self.assertEqual({s.day for s in samples}, {date(2024, 3, 9)})

    def test_daily_max_dedupes_overlapping_devices(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = make_zip(Path(tmp))
            records = daily_records(AppleHealthSource(path).samples())
        self.assertEqual(len(records), 1)
        # Apple Watch: 4000 + 3000; iPhone: 4000; Huawei: 500; Xiaomi: 600
        self.assertEqual(records[0].steps, 7000)

    def test_reads_bare_xml(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "export.xml"
            path.write_text(EXPORT, encoding="utf-8")
            samples = list(AppleHealthSource(path).samples())
        self.assertEqual(len(samples), 5)

    def test_detect_by_extension(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = make_zip(Path(tmp))
            self.assertIsInstance(detect(path), AppleHealthSource)

    def test_missing_file(self):
        with self.assertRaises(SourceError):
            AppleHealthSource("/nope/export.zip")

    def test_bad_zip(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bad.zip"
            path.write_text("not a zip", encoding="utf-8")
            with self.assertRaises(SourceError):
                list(AppleHealthSource(path).samples())
