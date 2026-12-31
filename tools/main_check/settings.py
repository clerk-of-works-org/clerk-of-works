"""The settings, read from main's copy of config.toml, and the path patterns in them."""

import re
import shlex
import tomllib
from dataclasses import MISSING, dataclass, fields
from pathlib import Path

ISSUE = "{issue}"  # stands for an issue's number, in the settings of cards
# Lists that a project may leave out or empty: whatever they would have named then waits.
FREE = ("defining", "judge", "tests", "claims", "ordinary")
# Always counted, whatever a project lists. Added to its lists and not only their default, or a
# project that writes one name would lose the rest.
KNOWN = {
    "defining": [
        # Pipelines, the tools they install, agents' rules and this check
        *(".github/**", ".mise/**", "mise.toml", ".mise.toml", "mise.*.toml", ".mise.*.toml"),
        *("mise/**", ".config/mise/**", ".config/mise.toml", ".tool-versions", ".python-version"),
        *(".clerk/bin/**", ".agents/**", ".claude/**", ".kiro/**", "AGENTS.md", "CLAUDE.md"),
        *("setup.py", "tools/main_check/**"),
        # In any folder: who decides, and what hides a file or a finding
        *("**/.clerk/config.toml", "**/CODEOWNERS", "**/.gitattributes", "**/.semgrepignore"),
        # In any folder: how tests and linters run, and what is installed
        *("**/pyproject.toml", "**/ruff.toml", "**/.ruff.toml", "**/setup.cfg", "**/tox.ini"),
        *("**/pytest.ini", "**/.pytest.ini", "**/conftest.py", "**/.coveragerc"),
        *("**/requirements*.txt", "**/*.lock", "**/package.json", "**/package-lock.json"),
        *("**/pnpm-lock.yaml", "**/.npmrc", "**/*.config.js", "**/*.config.cjs"),
        *("**/*.config.mjs", "**/*.config.ts", "**/tsconfig*.json", "**/Makefile"),
        *("**/Dockerfile", "**/go.mod", "**/go.sum", "**/Cargo.toml", "**/pom.xml"),
        *("**/build.gradle*", "**/Gemfile", "**/Rakefile"),
    ],
    "claims": ["Clerk-Accepted"],
    # Usual names of tests. They make an edit or a deletion wait, and put no file on a list.
    "tests": [
        *("**/test/**", "**/tests/**", "**/__tests__/**"),
        *("**/test_*", "**/*_test.*", "**/*.test.*", "**/*.spec.*"),
    ],
}


class Trouble(Exception):
    """Something could not be read or trusted. The reason is in our own words."""


@dataclass(frozen=True)
class Cards:
    """Only for a project whose builds are held to cards."""

    card: str  # where the card of an issue is
    own: list[str]  # path patterns: all that a pull request which plans may hold
    block: str  # the name of the fenced block with the card's list
    # The line in a card that is approved, and then built, in one pull request. Empty: there is
    # no such card, and all are read from main.
    in_place: str = ""


@dataclass(frozen=True)
class Suite:
    """How the project's tests run. suite.py reads it."""

    prepare: list[str]  # commands that run first, in main's folder
    tests: str  # the command that runs the change's tests, in the change's folder
    count: str  # a pattern whose one group is the number of tests that ran


@dataclass(frozen=True)
class Settings:
    check: str  # the name of the check
    app: int  # the number of the app that reports it
    branch: str
    people: list[str]  # who decides
    reads: list[str]  # jobs that only read the change
    runs: list[str]  # jobs that run the change's own code
    defining: list[str]  # path patterns: what defines the checks
    judge: list[str]  # the code that judges
    tests: list[str]
    claims: list[str]  # commit trailers that clear a finding
    ordinary: list[str]  # what needs no person. A file on none of these lists waits
    cards: Cards | None = None
    suite: Suite | None = None


def load(path: Path) -> Settings:
    try:
        found = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise Trouble(f"the settings could not be read ({type(error).__name__})") from None
    cards, suite = found.pop("cards", None), found.pop("suite", None)
    _check(Settings, found, "the settings lack", FREE)
    for name in ("defining", "claims"):
        found[name] = list(dict.fromkeys([*found[name], *KNOWN[name]]))
    if cards is not None:
        if not isinstance(cards, dict):
            raise Trouble("the setting `cards` is empty or of the wrong kind")
        in_place = cards.pop("in_place", None)
        _check(Cards, cards, "the settings of `cards` lack")
        if in_place is not None:
            if not isinstance(in_place, str) or in_place.strip().splitlines() != [in_place]:
                raise Trouble("the setting `in_place` is not one line of text")
            cards["in_place"] = in_place
        if ISSUE not in cards["card"]:
            raise Trouble(f"the setting `card` does not hold `{ISSUE}`")
        cards = Cards(**cards)
    settings = Settings(**found, cards=cards, suite=None if suite is None else _suite(suite))
    if not all(re.fullmatch(r"[A-Za-z0-9-]+", name) for name in settings.claims):
        raise Trouble("a name in `claims` is no trailer's name")
    return settings


def _suite(found: object) -> Suite:
    if not isinstance(found, dict):
        raise Trouble("the setting `suite` is empty or of the wrong kind")
    _check(Suite, found, "the settings of `suite` lack", ("prepare",))
    for command in (*found["prepare"], found["tests"]):
        try:
            words = shlex.split(command)
        except ValueError:
            words = []
        if not words:
            raise Trouble("a command in `suite` cannot be split into words")
    try:
        groups = re.compile(found["count"]).groups
    except re.error:
        groups = 0
    if groups != 1:
        raise Trouble("the setting `count` is no pattern with exactly one group")
    return Suite(**found)


def _check(kind: type, found: dict, lack: str, free: tuple[str, ...] = ()) -> None:
    """That a table holds every name of its kind that has no default, no other, and none empty.
    A list whose name is in `free` may be left out or empty, and is then put in as empty."""
    for name in free:
        found.setdefault(name, [])
    known = [field for field in fields(kind) if field.default is MISSING]
    if set(found) != {field.name for field in known}:
        raise Trouble(f"{lack} a name, or hold one that is not known")
    for field in known:
        value = found[field.name]
        good = type(value) is field.type  # so that `true` is no number
        if field.type == list[str]:
            good = isinstance(value, list) and all(isinstance(x, str) and x for x in value)
        if not good or (value in ("", []) and field.name not in free):
            raise Trouble(f"the setting `{field.name}` is empty or of the wrong kind")


def matches(path: str, patterns: list[str]) -> bool:
    """Whether a path fits a pattern: `**` is any depth, `*` and `?` stay in one folder."""
    return any(_pattern(pattern).fullmatch(path) for pattern in patterns)


def _pattern(pattern: str) -> re.Pattern:
    parts = {"**/": "(?:.*/)?", "**": ".*", "*": "[^/]*", "?": "[^/]"}
    split = re.split(r"(\*\*/|\*\*|\*|\?)", pattern)
    # DOTALL, because a file's name may hold a line break.
    return re.compile("".join(parts.get(part, re.escape(part)) for part in split), re.DOTALL)
