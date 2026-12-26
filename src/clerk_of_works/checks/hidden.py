"""Text that shows as nothing: an agent reads it and no person sees it.

Two rules, one for files that instruct agents and one for all others. Neither says which
characters it found, as some of them spell words. The steps in ``_judge`` and what was
measured for them are in work/277/card.md and docs/explanation/evidence.md.
"""

from __future__ import annotations

import hashlib
import os
import re
from collections import Counter
from collections.abc import Iterable
from pathlib import Path

from clerk_of_works import formats, git
from clerk_of_works.config import Config
from clerk_of_works.findings import HIDDEN, Finding
from clerk_of_works.git import FileChange
from clerk_of_works.paths import matches_any, normalise

INSTRUCTIONS, TEXT = "hidden-instructions", "hidden-text"

_PICTURE = (
    r"[\u00a9\u00ae\u203c\u2049\u2122\u2139\u2190-\u21ff\u2300-\u27bf\u2900-\u297f"
    r"\u2b00-\u2bff\u3030\u303d\u3297\u3299\U0001f000-\U0001faff]"
)
_SIGN = r"\u3001\u3002\uff01\uff0c\uff0e\uff1a\uff1b\uff1f\u2200-\u22ff\u2a00-\u2aff"
_HAN = r"\u3005-\u3007\u3400-\u9fff\uf900-\ufaff\U00020000-\U0003ffff"
_JAMO = r"[\u1100-\u115e\u1161-\u11ff]"
_FILLERS = r"[\u115f\u1160]{1,2}"
_END = rf"(?![{HIDDEN}])"
# The tags that name England, Scotland and Wales behind a black flag. Free tags spell words.
_REGIONS = "|".join(
    "".join(f"\\U{0xE0000 + ord(c):08x}" for c in name) for name in ("gbeng", "gbsct", "gbwls")
)
_ORDINARY = re.compile(
    rf"(?<={_PICTURE})(?:\ufe0e{_END}|\ufe0f{{1,2}}{_END}|\ufe0f?\u200d(?={_PICTURE}))"
    rf"|(?<=[0-9#*])\ufe0f(?=\u20e3)"
    rf"|(?<=\U0001f3f4)(?:{_REGIONS})\U000e007f{_END}"
    rf"|(?<=[\u1000-\u109f\uaa60-\uaa7f\ua840-\ua87f])\ufe00{_END}"
    rf"|(?<![{HIDDEN}]){_FILLERS}(?={_JAMO})|(?<={_JAMO}){_FILLERS}{_END}"
)
# Second forms of a character, and what the line may have them in proportion to.
_FORM = re.compile(
    rf"(?:(?<=[{_HAN}])[\ufe00-\ufe02\U000e0100-\U000e011f]|(?<=[{_SIGN}])[\ufe00\ufe01]){_END}"
)
_FORMED = re.compile(rf"[{_HAN}{_SIGN}]")
_SOFT_HYPHEN = re.compile(rf"(?<=[^\s{HIDDEN}])\u00ad(?=[^\s{HIDDEN}])")
_JOINING = re.compile(
    rf"{_END}[\u0590-\u109f\u1700-\u18af\u1900-\u1cff\u2d30-\u2d7f\ua800-\uaaff\uabc0-\uabff"
    r"\ufb1d-\ufdff\ufe70-\ufefc\U00010800-\U00011fff\U0001e900-\U0001e95f\U0001ee00-\U0001eeff]"
)
_DIRECTION = re.compile(r"[\u202a-\u202c\u2066-\u2069]")
_RUN = re.compile(rf"[{HIDDEN}]+")
_JOINERS = re.compile(r"[\u034f\u061c\u180b-\u180f\u200b-\u200f\u2060]{1,4}")
_ALONE = re.compile(r"[\u061c\u200b-\u200f\u2060\u202a-\u202c\u2066-\u2069]")
# Not NUL, of which `binary-text` and _unreadable speak.
_CONTROL = re.compile(r"[\x01-\x08\n\x0b\x0e-\x1f\x7f-\x9f\u2028\u2029]|\r(?!\Z)")
_ANY = re.compile(rf"[{HIDDEN}]|{_CONTROL.pattern}")
# Hidden characters this close together in a binary are no chance.
_CLOSE = re.compile(rf"[{HIDDEN}](?:[^{HIDDEN}]{{0,50}}[{HIDDEN}]){{4}}")

# Names under which the start of a known binary format is not believed.
_TEXT_NAMES = (".md", ".mdc", ".markdown", ".txt", ".json", ".yaml", ".yml", ".toml")
# Names that nobody expects to read, so a real binary there needs no warning.
_BINARY_NAME = re.compile(
    r".*\.(?:png|jpe?g|gif|webp|ico|bmp|pdf|zip|gz|bz2|xz|7z|tar|tgz|jar|woff2?|ttf|otf"
    r"|mp[34]|wav|ogg|webm|sqlite3?|db|exe|dll|so|dylib|wasm)",
    re.DOTALL,
)
_SUBMODULE, _LINK = "160000", "120000"

_RETYPE = "retype the text, or remove the characters in an editor that shows them"
_SAVE = "save it under a plain name as UTF-8 text without NUL bytes"


def _judge(line: str, first: bool = False, instructs: bool = True) -> tuple[int, int]:
    """How many characters of a line are hidden with no honest reason, and how many more
    only deserve a warning. ``first`` says that the line starts the file."""
    if not _ANY.search(line):
        return 0, 0
    warned = len(_CONTROL.findall(line))
    text = _ORDINARY.sub("", line.removeprefix("\ufeff") if first else line)
    # A few second forms are writing. One on every character is a code.
    if 4 * (len(_FORM.findall(text)) - 1) <= len(_FORMED.findall(text)):
        text = _FORM.sub("", text)
    text, soft = _SOFT_HYPHEN.subn("", text)
    warned += soft if instructs else 0
    hidden, letters = 0, len(_JOINING.findall(text))
    if letters:
        text, marks = _DIRECTION.subn("", text)
        warned += marks
    runs = _RUN.findall(text)
    if letters:
        joiners = [run for run in runs if _JOINERS.fullmatch(run)]
        few = sum(map(len, joiners))
        hidden = sum(map(len, runs)) - few
        if few <= letters and 2 * (few - 4) <= letters:
            return hidden, warned
        runs = joiners
    left = sum(map(len, runs))
    if not hidden and left <= 4 and all(_ALONE.fullmatch(run) for run in runs):
        return 0, warned + left
    return hidden + left, warned


def _said(count: int, where: str = "") -> str:
    noun = "character" if count == 1 else "characters"
    return f"{count} hidden {noun} that a person cannot see{where} (text withheld)"


def _lines(text: str) -> list[tuple[int, str]]:
    return list(enumerate(text.split("\n"), start=1))


class _Report:
    """The findings for one file under one rule."""

    def __init__(self, config: Config, rule: str, path: str) -> None:
        self.config, self.rule, self.path = config, rule, path
        self.findings: list[Finding] = []

    def add(self, line: int, message: str, text: str | bytes, fix: str = _RETYPE) -> None:
        self._put(self.config.severity(self.rule), line, message, text, fix)

    def warn(self, line: int, message: str, text: str | bytes, fix: str = _RETYPE) -> None:
        self._put("warn", line, message, text, fix)

    def _put(self, severity: str, line: int, message: str, text: str | bytes, fix: str) -> None:
        """The id names the text, so accepting one text never accepts the next."""
        data = text.encode("utf-8", "surrogatepass") if isinstance(text, str) else text
        key = "\0".join((self.rule, self.path, "")).encode("utf-8", "surrogatepass") + data
        ident = hashlib.sha256(key).hexdigest()[:10]
        self.findings.append(Finding(self.rule, severity, message, self.path, line, fix, ident))

    def line(self, number: int, line: str, hidden: int) -> None:
        if hidden:
            self.add(number, _said(hidden), line)
        else:
            message = "characters that can hide or reorder text on a screen (text withheld)"
            self.warn(number, message, line)

    def name(self) -> None:
        if count := sum(_judge(self.path)):
            self.add(0, _said(count, " in the file's name"), "", "rename the file")


def _patterns(config: Config) -> list[str]:
    folders = [normalise(name).rstrip("/") for name in config.section("team")["context_files"]]
    inside = [f"{folder}/**" for folder in folders]
    return [*config.section("paths")["instructions"], *folders, *inside]


def _instructs(path: str, patterns: list[str], link: bool = False) -> bool:
    # A pattern's `**` does not cross a line break, which a folder's name can hold.
    path = path.replace("\n", " ")
    # A link can be the folder itself, such as `.agents`, and supply all that is in it.
    names = (path, f"{path}/x.md") if link else (path,)
    return any(matches_any(name, patterns, ignore_case=True) for name in names)


def _stored(change: FileChange, root: Path) -> bytes | None:
    """The new object git names, or None: for a file git does not hold, and for the working
    folder, whose objects are gone with the index they were read through."""
    if change.entry is None or not change.entry.tracked:
        return None
    try:
        return git.read_blob(root, change.entry.new_id)
    except git.GitError:
        return None


def _content(change: FileChange, root: Path) -> bytes | None:
    data = _stored(change, root)
    if data is None:
        try:
            data = (root / change.path).read_bytes()
        except OSError:
            return None
    return data


def _lost(change: FileChange, root: Path) -> bool:
    """Whether a file that only the disk holds is there and cannot be read. One whose name
    is not UTF-8 cannot be found again; an audit also lists submodules and deleted files."""
    if change.entry is not None and change.entry.tracked:
        return True
    return os.path.isfile(root / change.path) or "\ufffd" in change.path


def _is_link(change: FileChange, root: Path) -> bool:
    if change.entry is not None:
        return change.entry.new_mode == _LINK
    return (root / change.path).is_symlink()


def _linked(change: FileChange, root: Path) -> bytes | None:
    """What the file a link leads to holds, or None if there is no such file in the project."""
    place = root / change.path
    try:
        stored = _stored(change, root)
        target = os.readlink(place) if stored is None else os.fsdecode(stored)
        there = Path(os.path.realpath(place.parent / target))
        return there.read_bytes() if there.is_relative_to(root.resolve()) else None
    except (OSError, ValueError):
        return None


def _binary_orders(data: bytes) -> bool:
    """Whether a binary holds hidden characters closer together than chance puts them."""
    lines = _lines(data.decode("utf-8", errors="replace"))
    kept = [line for number, line in lines if _judge(line, number == 1)[0]]
    return _CLOSE.search("\n".join(kept)) is not None


def _unreadable(path: str, data: bytes, report: _Report) -> None:
    message = "cannot be read as UTF-8 text without NUL bytes, so hidden text cannot be ruled out"
    name = path.lower()
    real = b"\0" in data and formats.known(path, data) and not name.endswith(_TEXT_NAMES)
    if not real or _binary_orders(data):
        report.add(0, message, data, _SAVE)
    elif not _BINARY_NAME.fullmatch(name):
        report.warn(0, message, data, "check that agents need this program or data here")


def _read_whole(change: FileChange, text: str, all_new: bool, report: _Report) -> None:
    """Every line of a file that instructs: new ones at the rule's level, and one warning
    for what is hidden on those that were there before."""
    new = {number for number, _ in change.added}
    taken_out = Counter(line.removesuffix("\r") for line in change.removed)
    older = []
    for number, line in _lines(text):
        line = line.removesuffix("\r")
        hidden, warned = _judge(line, number == 1)
        if not hidden and not warned:
            continue
        moved = number in new and taken_out[line] > 0
        taken_out[line] -= moved
        if all_new or (number in new and not moved):
            report.line(number, line, hidden)
        elif hidden:
            older.append((number, line, hidden))
    if older:
        message = f"{_said(sum(count for *_, count in older))}, there before this change"
        report.warn(older[0][0], message, "\n".join(line for _, line, _ in older))


def _instruction_file(change: FileChange, patterns: list[str], root: Path, report: _Report) -> None:
    link, entry = _is_link(change, root), change.entry
    data = _linked(change, root) if link else _content(change, root)
    if data is None and link:
        message = "a link to a folder, or to no file in the project, so what it leads to is unread"
        report.warn(0, message, "", "put the file itself here")
        return
    if data is None and not _lost(change, root):
        return
    try:
        text = "\0" if data is None else data.decode("utf-8")
    except UnicodeDecodeError:
        text = "\0"
    if "\0" in text:
        _unreadable(change.path, data or b"", report)
        return
    moved_in = bool(change.old_path) and not _instructs(change.old_path, patterns)
    _read_whole(change, text, link or entry is None or change.binary or moved_in, report)


def _other_file(change: FileChange, root: Path, report: _Report) -> None:
    """New lines only. Where a NUL byte makes git call the file binary, another rule or the
    project's own mark speaks for it, so only what is hidden with no reason is reported."""
    lines, nul = change.added, bool(change.nul or change.raw or change.unknown)
    stored = change.entry is not None and change.entry.tracked
    if change.binary:
        data = b"" if change.unknown else _content(change, root) or b""
        if formats.known(change.path, data):
            return
        lines, nul = change.raw, bool(change.unknown) or b"\0" in data
    elif not stored and not lines and _content(change, root) is None and _lost(change, root):
        report.warn(0, "cannot be read, so hidden text in it cannot be ruled out", "", _SAVE)
    elif not stored:  # valid UTF-8 from disk keeps its NUL bytes, and git looks at the start
        nul = nul or "\0" in "\n".join(line for _, line in lines[:8000])[:8000]
    seen = set()
    for number, line in lines:
        hidden, warned = _judge(line.removesuffix("\r"), number == 1, instructs=False)
        if number not in seen and (hidden or (warned and not nul)):
            seen.add(number)
            report.line(number, line.removesuffix("\r"), hidden)
    bad = next((number for number, line in lines if "\ufffd" in line), 0)
    if bad and not nul:
        message = "not UTF-8 text, so hidden text in it cannot be ruled out"
        report.warn(bad, message, _content(change, root) or b"", "save it as UTF-8 text")


def _check(rule: str, changes: Iterable[FileChange], config: Config) -> list[Finding]:
    patterns, found = _patterns(config), []
    for change in changes:
        link = not change.deleted and _is_link(change, config.root)
        instructs = _instructs(change.path, patterns, link)
        if change.deleted or instructs != (rule == INSTRUCTIONS):
            continue
        report, entry = _Report(config, rule, change.path), change.entry
        if entry is None or entry.added or entry.old_path:
            report.name()
        if entry is not None and entry.new_mode == _SUBMODULE:
            pass
        elif instructs:
            _instruction_file(change, patterns, config.root, report)
        else:
            _other_file(change, config.root, report)
        found += report.findings
    return found


def in_instructions(changes: list[FileChange], config: Config) -> list[Finding]:
    return _check(INSTRUCTIONS, changes, config)


def in_text(changes: list[FileChange], config: Config) -> list[Finding]:
    return _check(TEXT, changes, config)
