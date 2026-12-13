"""Backwards-compatible import path for :mod:`stepyear.domain.model`.

The model moved under ``stepyear.domain`` in 0.2; this shim keeps old imports
(``from stepyear.model import StepLog``) working.
"""

from stepyear.domain.model import DayRecord, Sample, StepLog

__all__ = ["DayRecord", "Sample", "StepLog"]
