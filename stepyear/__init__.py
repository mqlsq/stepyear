"""stepyear — track a yearly step goal.

The core idea: a yearly goal is not a total, it is a pace. Knowing that you
have walked 1,234,567 steps tells you nothing; knowing that you are 12 days
behind and need 11,240 steps a day for the rest of the year tells you what to
do tomorrow.
"""

from stepyear.model import DayRecord, StepLog
from stepyear.pace import Pace

__version__ = "0.2.0"
__all__ = ["DayRecord", "StepLog", "Pace", "__version__"]
