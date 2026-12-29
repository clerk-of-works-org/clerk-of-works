"""Mutation testing on changed lines: would the tests notice if this code were wrong?

Coverage shows tests ran a line, not that they checked it. A mutant is a
small deliberate bug, such as `<` turned into `>=`. If the tests still pass,
the mutant "survived" and the line is not really tested. Following Google's
practice, the clerk only mutates changed lines, caps the number of
mutants, and shows survivors to the developer rather than demanding a score
(Petrovic and Ivankovic, 2018; Petrovic et al., 2021).

A survivor says something of the tests only if they ran the changed file. So
the first survivor in a file is followed by one run with that file broken: if
the tests pass even then, they never used it, and it is not judged.

Mutants are made in a throwaway worktree, never in the developer's files.
"""

from __future__ import annotations

import os
import re
import subprocess
import time
from dataclasses import dataclass, field
from pathlib import Path

from clerk_of_works import coverage as coverage_mod
from clerk_of_works import gate, git, stacks
from clerk_of_works.checks.quality import CODE_SUFFIXES
from clerk_of_works.code import mask
from clerk_of_works.config import Config
from clerk_of_works.findings import Finding
from clerk_of_works.paths import matches_any

TIMEOUT_FLOOR = 10.0
TIMEOUT_PADDING = 5.0
# No language that is mutated can load this. PHP prints whatever stands before `<?php`.
NO_CODE = b"<?php )]}\n"
NOT_JUDGED = "not judged"

# Fail-fast flags for known test runners, keyed by a marker in the command.
# Applied only to auto-detected commands, never to a custom test_command.
_FAILFAST: tuple[tuple[str, str], ...] = (
    ("pytest", " -x"),
    ("unittest", " --failfast"),
    ("go test", " -failfast"),
    ("gradlew test", " --fail-fast"),
    ("gradle test", " --fail-fast"),
)

# (pattern, replacement). Comparisons need spaces either side, which skips
# generics such as List<String> and arrows such as -> and =>.
OPERATORS: list[tuple[str, str]] = [
    (r" == ", " != "),
    (r" != ", " == "),
    (r" === ", " !== "),
    (r" !== ", " === "),
    (r" <= ", " > "),
    (r" >= ", " < "),
    (r" < ", " >= "),
    (r" > ", " <= "),
    (r" and ", " or "),
    (r" or ", " and "),
    (r" && ", " || "),
    (r" \|\| ", " && "),
    (r" \+ ", " - "),
    (r" - ", " + "),
    (r" \* ", " / "),
    (r"\bTrue\b", "False"),
    (r"\bFalse\b", "True"),
    (r"\btrue\b", "false"),
    (r"\bfalse\b", "true"),
]
_STRING = re.compile(r"(\"(?:\\.|[^\"\\])*\"|'(?:\\.|[^'\\])*'|`(?:\\.|[^`\\])*`)")
_COMMENT = re.compile(r"^\s*(#|//|/\*|\*|--)")


@dataclass
class TestRun:
    command: str
    work: Path
    env: dict[str, str]
    timeout: float
    times: dict[Path, int] = field(default_factory=dict)  # the last that each file was given

    def write(self, path: Path, content: bytes) -> None:
        """Write a file and give it a time, in whole seconds, that no build has seen.

        Python reuses bytecode when a file's size and whole second are unchanged, and
        `cargo` builds again only if the file is newer than its last build.
        """
        before = max(int(path.stat().st_mtime), self.times.get(path, 0))
        path.write_bytes(content)
        self.times[path] = max(int(time.time()) + 2, before + 1)
        os.utime(path, (self.times[path], self.times[path]))

    def with_content(self, path: Path, content: bytes) -> tuple[bool, bool]:
        """Run the tests with this in the file, and put it back: (passed, timed out)."""
        original = path.read_bytes()
        self.write(path, content)
        passed, _, timed_out = _run(self.command, self.work, self.env, self.timeout)
        self.write(path, original)
        return passed, timed_out


@dataclass
class Mutant:
    path: str
    line: int
    original: str
    mutated: str
    change: str  # e.g. "`<` to `>=`"


def code_view(path: str, text: str) -> list[str]:
    """The file with strings, docstrings and comments blanked, line for line."""
    return mask(path, text)


def mutants_for_line(path: str, number: int, text: str, masked: str | None = None) -> list[Mutant]:
    if _COMMENT.match(text):
        return []
    # Blank out strings with same-length filler so positions stay right.
    masked = _STRING.sub(lambda m: "_" * len(m.group(0)), text if masked is None else masked)
    for marker in (" #", " //"):
        if marker in masked:
            masked = masked[: masked.index(marker)]
    found = []
    for pattern, replacement in OPERATORS:
        for match in re.finditer(pattern, masked):
            start, end = match.span()
            mutated = text[:start] + replacement + text[end:]
            change = f"`{match.group(0).strip()}` to `{replacement.strip()}`"
            found.append(Mutant(path, number, text, mutated, change))
    return found


def select(root: Path, changes: list, config: Config, limit: int) -> list[Mutant]:
    """Spread mutants across files and lines, deterministically."""
    tests = config.section("paths")["tests"]
    per_file: list[list[Mutant]] = []
    for change in changes:
        # Terraform has no tests a mutant could fail in the usual sense: skip it.
        if (
            change.deleted
            or not change.path.endswith(CODE_SUFFIXES)
            or change.path.endswith((".tf", ".hcl"))
        ):
            continue
        if matches_any(change.path, tests):
            continue
        source = git.run(root, "show", f"HEAD:{change.path}", check=False)
        view = code_view(change.path, source) if source else []
        options: list[Mutant] = []
        for number, text in change.added:
            masked = view[number - 1] if number <= len(view) else None
            line_mutants = mutants_for_line(change.path, number, text, masked)
            options.extend(line_mutants[:1])  # one per line first, for breadth
        if options:
            per_file.append(options)
    chosen: list[Mutant] = []
    for i in range(max((len(f) for f in per_file), default=0)):
        for options in per_file:
            if i < len(options) and len(chosen) < limit:
                chosen.append(options[i])
    return chosen


def _failfast_command(command: str) -> str:
    """Append a fail-fast flag when the test runner is recognised."""
    for marker, flag in _FAILFAST:
        idx = command.find(marker)
        if idx < 0 or flag.strip() in command:
            continue
        if idx > 0 and command[idx - 1].isalnum():
            continue
        return command + flag
    return command


def _test_command(root: Path, config: Config) -> str:
    configured = config.section("mutation")["test_command"]
    if configured:
        return configured
    found = stacks.detect(root)
    return found.test if found and found.test else ""


def _run(command: str, work: Path, env: dict[str, str], timeout: float) -> tuple[bool, float, bool]:
    """Run a command and return (passed, elapsed, timed_out)."""
    started = time.monotonic()
    timed_out = False
    try:
        proc = gate.run_in_group(command, work, env, timeout)
        passed = proc.returncode == 0
    except subprocess.TimeoutExpired:
        passed = False
        timed_out = True
    return passed, time.monotonic() - started, timed_out


def _with_line(source: bytes, number: int, new: str) -> bytes:
    lines = source.decode("utf-8").split("\n")
    lines[number - 1] = new
    return "\n".join(lines).encode("utf-8")


def _finding(message: str, fix: str, severity: str, path: str = "", line: int = 0) -> Finding:
    return Finding("mutation", severity, message, path=path, line=line, fix=fix)


@dataclass
class Result:
    findings: list[Finding]
    selected: int = 0
    caught: int = 0
    killed: int = 0
    timed_out: int = 0
    survived: int = 0
    uncovered: int = 0
    not_judged: int = 0

    def summary(self) -> str:
        if not self.selected:
            return ""
        tested = self.killed + self.timed_out + self.survived
        parts = [f"{self.selected} selected"]
        if tested:
            pieces = [f"{tested} tested"]
            if self.killed:
                pieces.append(f"{self.killed} killed")
            if self.survived:
                pieces.append(f"{self.survived} survived")
            if self.timed_out:
                pieces.append(f"{self.timed_out} timed out")
            parts.append(f"{pieces[0]} ({', '.join(pieces[1:])})" if len(pieces) > 1 else pieces[0])
        if self.uncovered:
            parts.append(f"{self.uncovered} on untested lines")
        if self.not_judged:
            parts.append(f"{self.not_judged} {NOT_JUDGED}")
        return ", ".join(parts)


def _load_coverage(root: Path, config: Config) -> coverage_mod.Report:
    try:
        path = coverage_mod.find_report(root, config)
        return coverage_mod.load_report(path)
    except (coverage_mod.ReportError, OSError):
        return {}


def _line_covered(report: coverage_mod.Report, path: str, line: int) -> bool | None:
    """True/False when the report has data for this line, None when absent."""
    if not report:
        return None
    lines = coverage_mod.lookup(report, path)
    if lines is None:
        return None
    hit = lines.get(line)
    return None if hit is None else hit


def _not_judged_finding(mutant: Mutant, severity: str) -> Finding:
    return _finding(
        "could not judge the tests of this file: they pass even when it is broken",
        "add a test that uses this file, or, if one does, make the tests import "
        "this checkout's code and not an installed copy",
        severity,
        mutant.path,
        mutant.line,
    )


def _outcome(mutant: Mutant, run_cfg: TestRun, used: dict[str, bool]) -> str:
    """What the tests made of it. `used` holds whether they use a file, once that is known."""
    if used.get(mutant.path) is False:
        return NOT_JUDGED
    target = run_cfg.work / mutant.path
    mutated = _with_line(target.read_bytes(), mutant.line, mutant.mutated)
    passed, was_timeout = run_cfg.with_content(target, mutated)
    if not passed:
        used[mutant.path] = True
        return "timed out" if was_timeout else "killed"
    if mutant.path not in used:
        used[mutant.path] = not run_cfg.with_content(target, NO_CODE)[0]
    return "survived" if used[mutant.path] else NOT_JUDGED


def _try_mutants(
    mutants: list[Mutant],
    report: coverage_mod.Report,
    run_cfg: TestRun,
    severity: str,
) -> Result:
    findings: list[Finding] = []
    killed = timed_out = survived_count = uncovered = not_judged = 0
    used: dict[str, bool] = {}
    uncovered_locations: list[str] = []
    for mutant in mutants:
        cov = _line_covered(report, mutant.path, mutant.line)
        if cov is False:
            uncovered += 1
            uncovered_locations.append(f"{mutant.path}:{mutant.line}")
            continue
        first = mutant.path not in used
        outcome = _outcome(mutant, run_cfg, used)
        if outcome == "timed out":
            timed_out += 1
        elif outcome == "killed":
            killed += 1
        elif outcome == NOT_JUDGED:
            not_judged += 1
            if first:
                findings.append(_not_judged_finding(mutant, severity))
        else:
            survived_count += 1
            findings.append(
                _finding(
                    f"tests still pass when {mutant.change} here",
                    "add a test that fails if this line changes",
                    severity,
                    mutant.path,
                    mutant.line,
                )
            )
    caught = killed + timed_out
    if uncovered:
        sample = ", ".join(uncovered_locations[:5])
        suffix = f" (and {uncovered - 5} more)" if uncovered > 5 else ""
        path = uncovered_locations[0].rsplit(":", 1)[0] if uncovered_locations else ""
        line = int(uncovered_locations[0].rsplit(":", 1)[1]) if uncovered_locations else 0
        findings.append(
            _finding(
                f"{uncovered} mutations were on lines no test covers: {sample}{suffix}",
                "add tests that run these lines, then re-run clerk mutate",
                "warn",
                path=path,
                line=line,
            )
        )
    return Result(
        findings,
        selected=killed + timed_out + survived_count + uncovered + not_judged,
        caught=caught,
        killed=killed,
        timed_out=timed_out,
        survived=survived_count,
        uncovered=uncovered,
        not_judged=not_judged,
    )


def run(root: Path, config: Config, changes: list, limit: int | None = None) -> Result:
    settings = config.section("mutation")
    severity = config.severity("mutation")
    command = _test_command(root, config)
    if not command:
        return Result([_finding("no test command found", "set [mutation] test_command", "warn")])
    if not settings["test_command"]:
        command = _failfast_command(command)
    mutants = select(root, changes, config, limit or settings["max_mutants"])
    if not mutants:
        return Result([])
    report = _load_coverage(root, config)
    with git.temp_worktree(root, "HEAD", "clerk-mutate-") as work:
        env = gate.environment(work, root)
        # A build step may give its copy of the code a time of its own: keep no bytecode either.
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        passed, took, _ = _run(command, work, env, config.section("team")["gate_timeout"])
        if not passed:
            return Result(
                [_finding("tests fail before any mutation", "fix the tests first", "block")]
            )
        timeout = max(TIMEOUT_FLOOR, took * 3 + TIMEOUT_PADDING)
        run_cfg = TestRun(command, work, env, timeout)
        return _try_mutants(mutants, report, run_cfg, severity)
