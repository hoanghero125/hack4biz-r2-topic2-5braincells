"""Reads the repository's `.env` file into the process environment.

A variable that is already set wins over the file, and a line whose value is empty or only
whitespace (after trimming and removing one pair of quotes) leaves its variable unset. Nothing is
printed or logged: the file can hold secrets, and a line that cannot be read is skipped without
being echoed.
"""

import os
from pathlib import Path


def env_file_path() -> Path:
    """The `.env` file in the folder that holds `backend/`."""
    return Path(__file__).resolve().parents[3] / ".env"


def _unquote(value: str) -> str:
    """Removes one pair of matching quotes around the value."""
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
        return value[1:-1]
    return value


def load_env_file(path: Path | None = None) -> None:
    """Sets each `KEY=value` line of the file that is not set in the environment yet."""
    file = env_file_path() if path is None else path
    try:
        text = file.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        key, separator, value = stripped.partition("=")
        key = key.strip()
        value = _unquote(value.strip())
        if not separator or not key or not value.strip():
            continue
        os.environ.setdefault(key, value)
