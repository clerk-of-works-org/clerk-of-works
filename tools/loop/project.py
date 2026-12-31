"""Who runs this loop, where, and with which commands. It reads files and git, never GitHub.

A session asks this before anything else, and stops unless the settings agree with each other and
with the repository it stands in. They are read from the copy beside this file, never from the
checkout. The card says what each answer means: work/452/card.md. Run it with:
python3 -m tools.loop.project --checkout <path>

With `--short` a yes is one fixed line that holds no setting, for a session that has not started
yet and needs only yes or no. Every check is still made, and any other answer stays the same.
"""

import argparse
import json
import re
import shlex
import subprocess
import sys
import tomllib
from dataclasses import dataclass
from pathlib import Path

from tools.loop import wait

TOOLS = Path(__file__).resolve().parents[1]
FILE = "loop/project.toml"
GATES, GUARD, CHECK = "loop/gates.toml", "loop_guard/config.toml", "main_check/config.toml"
COMMANDS = ("install", "clerk", "set-up", "review-set-up")  # those a session is told
NO = 4
YES = "yes: the settings agree"  # fixed words: with `--short`, no setting is ever in them
NONE = "none"  # what the settings say of a step that the project does not have
UNITTEST, OWN = "unittest", "own"
# A project's own step may have neither the name of a step of the loop's nor of a call.
TAKEN = ("test", "base", "mutation", "size", "catches", "steps", "text", "carry", "compare")


class Missing(wait.ReadError):
    """A setting is not there or cannot be used. Nothing is ever put in its place."""


def _load(file: str) -> dict:
    try:
        return tomllib.loads((TOOLS / file).read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise Missing(f"tools/{file} could not be read ({type(error).__name__})") from None


def _is_text(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip()) and value.splitlines() == [value]


def _text(file: str, key: str, table: str = "") -> str:
    found = _load(file)
    held = found.get(table) if table else found
    value = held.get(key) if isinstance(held, dict) else None
    if not _is_text(value):
        raise Missing(f"`{key}` in tools/{file} is missing, or is not one line of text")
    return value


def _names(file: str, key: str, may_be_empty: bool = False, table: str = "") -> list[str]:
    value = (_load(file)[table] if table else _load(file)).get(key)
    if not isinstance(value, list) or not all(map(_is_text, value)) or not (value or may_be_empty):
        raise Missing(f"`{key}` in tools/{file} is missing, or is not a list of names")
    return value


def _command(key: str, words: str) -> str:
    """The same words, if a shell could split them."""
    try:
        if any(shlex.split(words)):
            return words
    except ValueError:
        pass
    raise Missing(f"`{key}` in tools/{FILE} cannot be split into words")


def repository(given: str | None = None) -> str:
    """The one that `--repo` gave, or else the setting's."""
    return _text(FILE, "repository") if given is None else given


def owner_name() -> str:
    """What cards and records call the owner. Who the owner is, is judged by the account."""
    name = _text(FILE, "owner_name")
    if "`" in name:
        raise Missing(f"`owner_name` in tools/{FILE} holds a backtick, which would break a record")
    return name


def task() -> str:
    """The words that `{task}` stands for in a step, as a shell would split them."""
    return _command("task", _text(FILE, "task", "commands"))


@dataclass(frozen=True)
class Checks:
    """How the project is checked: the tables `[steps]` and `[tests]`."""

    steps: dict[str, str]  # the command of each, with `{task}` filled in, or NONE
    own: bool  # the project's own test runner, which the loop does not know
    files: list[str]  # path patterns, as the next two: the test files
    beside: list[str]  # what goes with them to the merge base
    uncounted: list[str]
    code: list[str]  # folders in which no ignored file may stand
    measured_with: str  # all that these tables say: a result kept under other words is void
    all: str = ""  # this and the next two only with a runner of its own
    count: str = ""
    some: str = ""

    def names(self) -> list[str]:
        """Every step that the settings speak of, in the order they run, left out or not."""
        first = ["test"] if self.own else []
        return [*first, *self.steps, "base", "mutation", "size", "catches"]

    def leaves_out(self, name: str) -> bool:
        if name in ("base", "mutation"):
            return self.some == NONE
        return self.steps.get(name) == NONE


def checks() -> Checks:
    """The two tables, or the first key in them that cannot be used."""
    held = _load(FILE).get("commands")
    if isinstance(held, dict) and "task" in held:
        task()  # it may be missing if no step uses it, but not broken
    steps = _steps()
    runner = _text(FILE, "runner", "tests")
    if runner not in (UNITTEST, OWN):
        raise Missing(f"`runner` in tools/{FILE} is neither `{UNITTEST}` nor `{OWN}`")
    if runner == UNITTEST and steps["coverage"] == NONE:
        raise Missing(
            f"`coverage` in tools/{FILE} is `{NONE}`, but with `{UNITTEST}` it runs the tests"
        )
    keys = ("files", "beside", "uncounted", "code")
    paths = {key: _names(FILE, key, table="tests") for key in keys}
    said = json.dumps([list(steps.items()), _load(FILE)["tests"]], default=str)
    own = _own_runner() if runner == OWN else {}
    return Checks(steps=steps, own=runner == OWN, measured_with=said, **paths, **own)


def _steps() -> dict[str, str]:
    held = _load(FILE).get("steps")
    steps = {}
    # Those that must stand there go first: a forgotten line is never read as a choice.
    for name in ("lint", "check-branch", "coverage", *(held if isinstance(held, dict) else ())):
        words = _text(FILE, name, "steps")
        if name in TAKEN or not re.fullmatch(r"[a-z0-9][a-z0-9-]*", name):
            raise Missing(f"`{name}` in tools/{FILE} is no name for a step of the project's own")
        steps[name] = _command(
            name, words.replace("{task}", task()) if "{task}" in words else words
        )
    if steps["check-branch"] == NONE:
        raise Missing(
            f"`check-branch` in tools/{FILE} is `{NONE}`, but Clerk runs in every project"
        )
    return {name: steps[name] for name in held}


def _own_runner() -> dict[str, str]:
    found = {key: _text(FILE, key, "tests") for key in ("all", "count", "some")}
    for key in ("all", "some"):
        _command(key, found[key])
    if found["all"] == NONE:
        raise Missing(f"`all` in tools/{FILE} is `{NONE}`, but every project has tests to run")
    try:
        groups = re.compile(found["count"], re.MULTILINE).groups
    except (re.error, OverflowError, RecursionError):
        groups = 0
    if groups != 1:
        raise Missing(f"`count` in tools/{FILE} is not a pattern with exactly one group")
    return found


def _origin(checkout: Path) -> str:
    """The last two parts of the origin's address. The rest may hold a password, so it is cut."""
    words = ["git", "-C", str(checkout), "remote", "get-url", "origin"]
    try:
        done = subprocess.run(words, capture_output=True, encoding="utf-8", timeout=wait.CALL)
    except (OSError, ValueError, subprocess.TimeoutExpired):
        raise Missing("git could not say what the checkout's `origin` is") from None
    address = re.split("[?#]", done.stdout.strip().rpartition("@")[2])[0].rstrip("/")
    if done.returncode or not address:
        raise Missing("the checkout has no `origin`")
    return re.sub(r"(?i)\.git$", "", "/".join(re.split("[/:]+", address)[-2:]))


def look(checkout: Path) -> tuple[dict[str, str], list[str]]:
    """What each place in the standing files stands for, and every reason not to go on."""
    owner, name, ours = _text(GATES, "owner"), owner_name(), repository()
    commands = {key: _text(FILE, key, "commands") for key in COMMANDS}
    checks()
    agents, trusted = _names(GUARD, "agent_authors"), _names(GUARD, "trusted_authors")
    former = _names(GUARD, "former_repositories", may_be_empty=True)
    # A project may run without main-check.
    people = _names(CHECK, "people") if (TOOLS / CHECK).exists() else [owner]
    origin = _origin(checkout)
    persons = set(trusted) - set(agents)
    reasons = {
        f"the owner, {owner}, is an account that agents use": owner.lower()
        in [one.lower() for one in agents],
        f"the guard trusts {_listed(persons)} beside the agents, not {owner} alone": persons
        != {owner},
        f"main-check lets {_listed(people)} decide, not {owner} alone": set(people) != {owner},
        f"this checkout is of {origin}, and the settings are for {ours}": origin.lower()
        not in [one.lower() for one in (ours, *former)],
    }
    places = {"owner": owner, "owner-name": name, "agent": ", ".join(agents), "repository": ours}
    places |= {"other-repository": ", ".join(former) or "none"} | commands
    return places, [reason for reason, holds in reasons.items() if holds]


def _listed(names: set[str] | list[str]) -> str:
    return ", ".join(sorted(names)) or "nobody"


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python3 -m tools.loop.project",
        description="What the names in the standing files stand for, if the settings agree.",
        epilog="Exit codes: 0 yes, 4 no, 6 could not read.",
    )
    parser.add_argument("--checkout", type=Path, required=True, help="the repository's folder")
    parser.add_argument(
        "--short",
        action="store_true",
        help="print a yes as one fixed line with no setting: for who needs only yes or no",
    )
    given = parser.parse_args(arguments)
    try:
        places, reasons = look(given.checkout)
        code, lines = 0, [f"<{place}>: {value}" for place, value in places.items()]
        if reasons:
            code, lines = NO, [f"no: {'; '.join(reasons)}"]
        elif given.short:
            lines = [YES]
    except Missing as error:
        code, lines = wait.COULD_NOT_READ, [f"could not read: {error}"]
    sys.stdout.write("\n".join(lines) + "\n")
    return code


if __name__ == "__main__":
    sys.stdout.reconfigure(errors="replace")
    sys.exit(main())
