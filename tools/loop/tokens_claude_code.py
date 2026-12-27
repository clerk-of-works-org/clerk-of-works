"""Count a Claude Code session from the files it keeps on its own machine.

Those files hold everything that was said and printed in the session. Only numbers, times, and the
names of models, providers and settings leave this module, and tokens.py shows a name only if it
is on its list, or on one of those below.
"""

import json
import os
import re
from collections.abc import Iterator, Mapping
from datetime import UTC, datetime
from pathlib import Path

_ID = re.compile(r"[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}")
_NUMBERS = (
    "input_tokens",
    "cache_creation_input_tokens",
    "cache_read_input_tokens",
    "output_tokens",
)
_LASTS = ("ephemeral_5m_input_tokens", "ephemeral_1h_input_tokens")
_SETTINGS = ("speed", "service_tier", "inference_geo")  # as WORDS has them
_MOST = 10**12  # no answer has this many tokens, so a larger number is not a count

# What each count includes, as a record says it. The numbers of an answer never overlap.
ABOUT = {
    "reader": "claude-code",
    "input-is": "neither read from a cache nor written to one",
    "output-is": "with the model's thinking",
    "prompt-is": "input, cache writes and cache reads of one request",
    "not-here": "web searches, which are charged apart",
}
# The only words that may be shown, as this tool writes them.
PROVIDERS = ("anthropic",)
WORDS = {
    "speed": ("standard", "fast"),
    "tier": ("standard", "priority", "batch"),
    "place": ("global", "us", "not_available"),
}


def read(environment: Mapping[str, str]) -> tuple[str, list[tuple], bool, object] | None:
    """The session's id, its answers, whether nothing was left out, and the one provider that it
    names, if it names one. None if this process is not in a Claude Code session.

    An answer is its model, its time, its four numbers, how much of its cache write lasts five
    minutes and an hour, whether it took more than one request, and a value for each of WORDS."""
    session = environment.get("CLAUDE_CODE_SESSION_ID", "")
    if not _ID.fullmatch(session):
        return None
    home = environment.get("CLAUDE_CONFIG_DIR")
    projects = (Path(home) if home else Path.home() / ".claude") / "projects"
    main, agents, gaps = [], [], []
    for project in _listed(projects, gaps):
        for entry in _listed(project, gaps) if project.is_dir() else []:
            if entry.name == f"{session}.jsonl":
                main.append(entry)
            elif entry.name == session:
                agents += _within(entry, gaps)
    if not main:
        gaps.append("no main file")
    found: dict[str, tuple] = {}
    providers: set[str] = set()
    for file in [*main, *agents]:
        for line in _lines(file, gaps):
            try:
                _add(line, found, providers)
            except (ValueError, TypeError, AttributeError, OverflowError, RecursionError):
                gaps.append(file)
    # Nothing ties a provider to an answer, so it is known only if every line names the same one.
    provider = json.loads(*providers) if len(providers) == 1 else None
    return session, list(found.values()), not gaps, provider


def _listed(folder: str | Path | os.DirEntry, gaps: list) -> list[os.DirEntry]:
    try:
        with os.scandir(folder) as entries:
            return sorted(entries, key=lambda entry: entry.name)
    except OSError as error:
        gaps.append(error)
        return []


def _within(folder: os.DirEntry, gaps: list) -> Iterator[os.DirEntry]:
    """Every session file of a sub-agent, at any depth."""
    for entry in _listed(folder, gaps):
        if entry.name.endswith(".jsonl"):
            yield entry
        elif entry.is_symlink():
            gaps.append(entry)  # it could lead round in a circle
        elif entry.is_dir():
            yield from _within(entry, gaps)


def _lines(file: os.DirEntry, gaps: list) -> list[bytes]:
    """The whole lines. What follows the last line break is still being written."""
    try:
        if not file.is_file():  # a pipe would never end
            raise OSError
        return [line for line in Path(file).read_bytes().split(b"\n")[:-1] if line.strip()]
    except OSError:
        gaps.append(file)
        return []


def _add(line: bytes, found: dict[str, tuple], providers: set[str]) -> None:
    """Add a line's answer, once for each id, with the highest of each number, or the provider it
    names. Raises if anything is left out: a line of another form fails by itself, on the way."""
    entry = json.loads(line.decode("utf-8"))
    if entry.get("type") == "system" and entry.get("subtype") == "compact_boundary":
        raise ValueError("summarised: the call that did it is not in the file")
    if entry.get("type") == "api-request-route":
        providers.add(json.dumps(entry.get("provider")))  # as written, whatever its type
    if entry.get("type") != "assistant":
        return
    message = entry.get("message")
    usage = message.get("usage")
    numbers = tuple(usage.get(name) for name in _NUMBERS)
    if not all(type(number) is int and 0 <= number < _MOST for number in numbers):
        raise ValueError("not four whole numbers")
    if any(numbers):  # all noughts is the tool's own message, not a model's answer
        name, at = message.get("id"), datetime.fromisoformat(entry.get("timestamp"))
        if not name or not isinstance(name, str) or at.tzinfo is None:
            raise ValueError("no id, or a time with no zone")
        at = at.astimezone(UTC)
        steps, lasts = usage.get("iterations"), _lasts(usage.get("cache_creation"))
        several = isinstance(steps, list) and len(steps) > 1
        said = tuple(usage.get(setting) for setting in _SETTINGS)
        new = message.get("model"), at, numbers, lasts, several, said
        model, first, highest, longest, before, said = found.get(name, new)
        highest, longest = tuple(map(max, highest, numbers)), tuple(map(max, longest, lasts))
        found[name] = model, min(first, at), highest, longest, before or several, said
    if any(step.get("type") != "message" for step in usage.get("iterations") or []):
        raise ValueError("a step that the four numbers leave out")


def _lasts(given: object) -> tuple[int, ...]:
    """How much of a cache write lasts five minutes and an hour, or noughts if that is not said."""
    numbers = [given.get(name) for name in _LASTS] if isinstance(given, dict) else [None]
    good = all(type(number) is int and number >= 0 for number in numbers)
    return tuple(numbers) if good else (0, 0)
