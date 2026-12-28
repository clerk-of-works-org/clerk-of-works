"""The fixed words of a statement about a commit on main, and its settings."""

import re
import tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent
KIND = "https://github.com/clerk-of-works-org/clerk-of-works/commit-statement/v1"
FRAME = "https://in-toto.io/Statement/v1"
MADE_THEN, MADE_AFTERWARDS = "after the merge", "afterwards"


def full_commit(text: str) -> str:
    if not re.fullmatch(r"[0-9a-f]{40}", text):
        raise ValueError("not a commit's full id")
    return text


def settings() -> dict:
    return tomllib.loads((HERE / "settings.toml").read_text(encoding="utf-8"))
