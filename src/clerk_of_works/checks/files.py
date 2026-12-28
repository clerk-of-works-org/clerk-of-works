"""Red lines for files: forbidden files and protected paths."""

from __future__ import annotations

import json
from pathlib import Path

from clerk_of_works.config import CONFIG_PATH, Config, never_let_go
from clerk_of_works.findings import Finding
from clerk_of_works.git import FileChange
from clerk_of_works.paths import matches_any


def is_forbidden(path: str, config: Config) -> bool:
    paths = config.section("paths")
    # Case-insensitive: these are red lines, and most Windows and macOS disks ignore case.
    return matches_any(path, paths["forbidden"], ignore_case=True) and not matches_any(
        path, paths["forbidden_allow"], ignore_case=True
    )


def is_protected(path: str, config: Config, plain: bool = True) -> bool:
    """The one answer for every layer. ``plain`` is false for a link, a submodule or a path
    outside the project: no line in ``protected_allow`` covers those."""
    # A pattern's `**` stops at a line break, which a file name may hold.
    named = path.replace("\n", " ")
    if not matches_any(named, config.section("paths")["protected"], ignore_case=True):
        return False
    return not (plain and config.let_go(path))


def forbidden_finding(path: str) -> Finding:
    return Finding(
        rule="forbidden-files",
        severity="block",
        message="file type that holds secrets or state must not be committed",
        path=path,
        fix="remove it from the commit, add it to .gitignore, commit a .example version instead",
    )


def protected_finding(path: str, config: Config, plain: bool = True) -> Finding:
    fix = "ask a human to make this change through review"
    if plain and not never_let_go(path, config.section("paths")["protected"]):
        fix += (
            f"; if no tool reads this file, a person can let agents edit it: add"
            f" {json.dumps(path, ensure_ascii=False)} to protected_allow under [paths] in"
            f" {CONFIG_PATH.as_posix()}, which counts once it is on the remote's main branch"
        )
    return Finding(
        rule="protected-paths",
        severity="block",
        message="agents may not edit clerk rules, hooks, CI or AGENTS.md",
        path=path,
        fix=fix,
    )


def check_forbidden(changes: list[FileChange], config: Config) -> list[Finding]:
    return [
        forbidden_finding(c.path) for c in changes if not c.deleted and is_forbidden(c.path, config)
    ]


# --- shared core and lockfiles (team mode) -------------------------------------

APPROVALS = Path(".clerk") / "local" / "approvals.json"


def approvals(root: Path) -> list[str]:
    try:
        data = json.loads((root / APPROVALS).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    return [str(p) for p in data] if isinstance(data, list) else []


def set_approval(root: Path, path: str, approved: bool = True) -> list[str]:
    """Record a person's approval for agents to edit a shared-core path (glob allowed)."""
    current = [p for p in approvals(root) if p != path]
    if approved:
        current.append(path)
    target = root / APPROVALS
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(sorted(current), indent=2) + "\n", encoding="utf-8")
    return current


def guard_team_files(path: str, config: Config) -> list[Finding]:
    """Agent-time guard for shared-core files and lockfiles."""
    paths = config.section("paths")
    if matches_any(path, paths["lockfiles"]) and config.severity("lockfile-edit") != "off":
        return [
            Finding(
                "lockfile-edit",
                config.severity("lockfile-edit"),
                "lockfiles are generated; hand edits and hand merges break installs",
                path=path,
                fix="change the manifest and run the package manager to regenerate it",
            )
        ]
    severity = config.severity("shared-core")
    if severity == "off" or not matches_any(path, paths["shared_core"]):
        return []
    if matches_any(path, approvals(config.root)):
        return []
    return [
        Finding(
            "shared-core",
            severity,
            "shared file other branches depend on; a person must approve agent edits",
            path=path,
            fix=f"ask a person to run `clerk approve {path}`, or make the change yourself",
        )
    ]
