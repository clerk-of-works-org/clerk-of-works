"""The hook launcher, `.clerk/bin/hook`: is it one that a clerk wrote (#446)?

The agent's hooks run through that file, so whoever empties it switches them off in silence. It is
compared as a whole with every launcher a clerk has written, and never run to find out: a mark or
a version inside it would prove nothing, because whoever edits the file keeps them.
"""

from __future__ import annotations

import hashlib
import stat
from pathlib import Path

from clerk_of_works import git
from clerk_of_works.adapters import LAUNCHER_PATH
from clerk_of_works.checks.protected import whole_change
from clerk_of_works.config import Config
from clerk_of_works.findings import Finding
from clerk_of_works.git import FileChange

RULE = "hook-launcher"
# SHA-256 of every launcher a clerk has written, with \n line endings. Only ever add to it: a
# colleague may still have an older one, which is ordinary.
KNOWN = frozenset(
    {
        "dc31b62e36558bfc79513b025f6a85501f5d2bf169136494801af536f8ac2dc1",  # 0.4.0, 0.5.0
        "52cd6c6b6655aa105d404785bc711e3feb14ceab51d01044d3bc474c76a35c94",  # main, 16 Dec 2026
        "12506233599a27e35441d1745106992f5e8dbe25c9ce267c536f08f30b551dda",  # 0.6.0
        "a9eeb122af987f47788fd373f4977f8c24ba5771355da840e5998c50cde0c4ea",  # 0.7.0 to 0.7.2
        "49efe863dd4b0d9057cd316f66eb6af68fe0eb7b4a9bbc504532275516cbbc78",  # 0.8.0
        "f2b1d17e0f2b156c1e1d0d6812229991d0dd29e23ba744e9d1abc787a8edf962",  # 0.9.0
    }
)
_AGENTS = "Agents' hooks run through it, so they may be off. If you are an agent, tell the user."
_UNKNOWN = (
    f"{LAUNCHER_PATH} is not one that this clerk knows: it was edited or emptied, or a newer clerk"
    f" wrote it. {_AGENTS} If a newer clerk wrote it, upgrade the clerk here; if not, remove"
    " any link or folder in its place and run `clerk init` to write it again."
)
_GONE = f"{LAUNCHER_PATH} is gone. {_AGENTS} Run `clerk init` to write it again."
_FIX = (
    "remove any link or folder in its place and run `clerk init` to write it again; if a newer"
    " clerk wrote it, upgrade the clerk that runs this check; if the clerk is being"
    " removed, a person accepts this"
)


def known(text: bytes) -> bool:
    return hashlib.sha256(text.replace(b"\r\n", b"\n")).hexdigest() in KNOWN


def at_commit(root: Path, git_hook: bool) -> str:
    """What a commit says of the launcher on disk, staged or not; empty if a clerk wrote it. That
    it is gone is said only when git's hook asks: a project may never have been set up."""
    path = root / LAUNCHER_PATH
    try:
        # A link is not followed, and nothing but a file is opened: reading a pipe would hang.
        ours = stat.S_ISREG(path.lstat().st_mode) and known(path.read_bytes())
    except (FileNotFoundError, NotADirectoryError):
        return _GONE if git_hook else ""
    except OSError:
        ours = False
    return "" if ours else _UNKNOWN


def check(changes: list[FileChange], config: Config) -> list[Finding]:
    """The launcher as the branch commits it, if the branch changes it."""
    for change in changes:
        entry = change.entry
        if entry is None or LAUNCHER_PATH not in (entry.path, entry.old_path):
            continue
        if change.deleted or entry.path != LAUNCHER_PATH:
            what = "this branch takes the hook launcher away"
        elif not entry.is_link and known(git.read_blob(config.root, entry.new_id)):
            continue
        else:
            what = "this hook launcher is not one that this clerk knows"
        message = f"{what}, so agents that run their hooks through it may run unchecked"
        ident = whole_change(RULE, change)
        severity = config.severity(RULE)
        return [Finding(RULE, severity, message, LAUNCHER_PATH, fix=_FIX, fingerprint=ident)]
    return []
