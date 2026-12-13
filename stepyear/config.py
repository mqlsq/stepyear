"""Where stepyear keeps its database and inbox."""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Optional, Union


def home_dir() -> Path:
    override = os.environ.get("STEPYEAR_HOME")
    if override:
        return Path(override).expanduser()
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "stepyear"
    if os.name == "nt":
        return Path(os.environ.get("APPDATA", str(Path.home()))) / "stepyear"
    base = os.environ.get("XDG_DATA_HOME")
    return (Path(base) if base else Path.home() / ".local" / "share") / "stepyear"


def default_db_path() -> Path:
    return home_dir() / "stepyear.db"


def default_inbox() -> Path:
    return home_dir() / "inbox"


def resolve_db(value: Optional[Union[str, Path]] = None) -> Path:
    if value:
        return Path(value).expanduser()
    env = os.environ.get("STEPYEAR_DB")
    if env:
        return Path(env).expanduser()
    return default_db_path()
