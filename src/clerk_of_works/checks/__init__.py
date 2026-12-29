"""Check registry. Every check is deterministic code: it costs no model tokens."""

from __future__ import annotations

from collections.abc import Callable

from clerk_of_works import accept, deps, team
from clerk_of_works.checks import (
    comments,
    errors,
    files,
    hidden,
    imports,
    launcher,
    policy,
    protected,
    provenance,
    quality,
    secrets,
    shape,
    web,
)
from clerk_of_works.config import CONFIG_PATH, UNKNOWN_SETTING, Config
from clerk_of_works.findings import NOT_CHECKED, NOTICE, Finding
from clerk_of_works.git import LFS_POINTER, NO_BASE, SUBMODULE, FileChange

ChangeCheck = Callable[[list[FileChange], Config], list[Finding]]

CHANGE_CHECKS: dict[str, ChangeCheck] = {
    "secrets": secrets.check,
    "forbidden-files": files.check_forbidden,
    "change-size": quality.change_size,
    "test-weakening": quality.test_weakening,
    "todo-without-ticket": quality.todo_without_ticket,
    "debug-statements": quality.debug_statements,
    "binary-text": quality.binary_text,
    "unknown-binary": quality.unknown_binary,
    hidden.INSTRUCTIONS: hidden.in_instructions,
    hidden.TEXT: hidden.in_text,
    "commented-out-code": comments.commented_out_code,
    "untested-change": quality.untested_change,
    "swallowed-error": errors.swallowed_errors,
    "invented-import": imports.invented_imports,
    "complexity": shape.complexity,
    "long-function": shape.long_function,
    "deep-nesting": shape.deep_nesting,
    "many-parameters": shape.many_parameters,
    "duplication": shape.duplication,
    "unused-code": shape.unused_code,
    "decision-log": team.decision_log_edits,
    "dependency-unpinned": deps.unpinned,
    "dependency-source": deps.sources,
    "lockfile-drift": deps.lockfile_drift,
    "a11y-img-alt": web.img_alt,
    "a11y-html-lang": web.html_lang,
    "a11y-positive-tabindex": web.positive_tabindex,
    "tracking-consent": web.tracking_consent,
    "insecure-http": web.insecure_http,
    protected.RULE: protected.check,  # before policy-change, which says more on the same file
    launcher.RULE: launcher.check,
    "policy-change": policy.check,
    "unchecked-commit": provenance.check,
}


# Checks that only make sense for a change, not for an audit of existing code.
DIFF_ONLY = frozenset(
    {
        "change-size",
        "test-weakening",
        "untested-change",
        "decision-log",
        "lockfile-drift",
        "unknown-binary",
        protected.RULE,
    }
)


# Checks that need the whole branch: a function added in one commit is often used
# in the next, so judging each commit alone would fight "small and often".
# A branch changing its own policy matters where it is judged by its base's policy.
# A commit says in a line of its own what became of the launcher.
BRANCH_ONLY = frozenset({"unused-code", "policy-change", "unchecked-commit", launcher.RULE})


def check_plan(
    config: Config,
    audit: bool = False,
    branch: bool = False,
) -> tuple[list[str], dict[str, str]]:
    """Decide which checks will run and which will be skipped.

    Returns ``(will_run, skipped)`` where ``skipped`` maps check name
    to the reason it was skipped.
    """
    will_run: list[str] = []
    skipped: dict[str, str] = {}
    for name in CHANGE_CHECKS:
        if config.severity(name) == "off":
            skipped[name] = "off in config"
        elif audit and name in DIFF_ONLY:
            skipped[name] = "not applicable in audit mode"
        elif name in BRANCH_ONLY and not branch:
            skipped[name] = "branch mode only"
        else:
            will_run.append(name)
    if config.severity("agents-md-size") != "off":
        will_run.append("agents-md-size")
    else:
        skipped["agents-md-size"] = "off in config"
    return will_run, skipped


_DEP_CHECKS = frozenset({"dependency-unpinned", "dependency-source", "lockfile-drift"})


CHECK = "change-inventory"
_UNCHECKED_FIX = "make the change readable to git, then check again"
_NO_BASE_FIX = "run `git fetch`, or name a branch or commit that is here, then check again"


def not_checked(changes: list[FileChange]) -> list[Finding]:
    """The change inventory's own findings. A path that could not be inspected blocks:
    no config lowers that and no acceptance clears it."""
    out = []
    for change in changes:
        reason, _, detail = change.unchecked.partition(": ")
        if reason:
            message = f"not checked ({CHECK}, {reason}): {detail}"
            fix = _NO_BASE_FIX if detail.startswith(NO_BASE) else _UNCHECKED_FIX
            where = (change.path, 0, fix, "")
            out.append(Finding(NOT_CHECKED, "block", message, *where, CHECK, reason, "none"))
    return out


CONTENT = "change-content"
_NOT_HELD = {
    LFS_POINTER: "git holds a Git LFS pointer here, and the clerk read only that, not the file",
    SUBMODULE: "git holds at most the commit of this inner repository, and none of it was read",
}
_NOT_HELD_FIX = "a person checks the content where it is kept"


def not_held(changes: list[FileChange]) -> list[Finding]:
    """What git holds only a stand-in for, once for each path. A notice under every setting,
    as an ordinary project with Git LFS or submodules must be able to commit."""
    named = dict.fromkeys((c.path.rstrip("/"), c.stand_in) for c in changes if c.stand_in)
    return [
        Finding(NOT_CHECKED, NOTICE, f"not checked ({CONTENT}, {reason}): {_NOT_HELD[reason]}",
                path, 0, _NOT_HELD_FIX, "", CONTENT, reason, "none")
        for path, reason in named
    ]  # fmt: skip


def config_findings(config: Config) -> list[Finding]:
    """What the clerk could not use in ``config``, as findings no setting or acceptance
    clears. Apart from ``run_all``, which the Stop hook uses too: an agent may not edit
    the config, so it must not be kept working because of it."""
    where = CONFIG_PATH.as_posix()
    copy = f"{where} as committed at {config.ref}" if config.ref else where
    out = []
    for p in config.problems:
        fix = f"a person corrects {copy}"
        if p.reason == UNKNOWN_SETTING:
            fix = f"update the clerk, or {fix}"
        message = f"not checked (config, {p.reason}): {p.message}"
        extra = ("", "config", p.reason, p.completeness)
        out.append(Finding(NOT_CHECKED, p.severity, message, where, 0, fix, *extra))
    return out


def with_config(findings: list[Finding], config: Config) -> list[Finding]:
    """The findings with those for ``config`` first, and still every block before a warning."""
    return sorted([*config_findings(config), *findings], key=lambda f: f.severity != "block")


def run_all(
    changes: list[FileChange],
    config: Config,
    audit: bool = False,
    branch: bool = False,
) -> tuple[list[Finding], int]:
    """Run every enabled check."""
    will_run, _ = check_plan(config, audit=audit, branch=branch)
    secrets.read_moved_out(changes, config)
    findings = not_checked(changes)
    everything, changes = changes, [c for c in changes if not c.unchecked]  # one outcome each
    findings += not_held(changes)
    added = deps.added_dependencies(changes, config.root) if _DEP_CHECKS & set(will_run) else None
    for name in will_run:
        check = CHANGE_CHECKS.get(name)
        if check is not None:
            if added is not None and name in _DEP_CHECKS:
                findings.extend(check(changes, config, added=added))
            else:
                findings.extend(check(changes, config))
        elif name == "agents-md-size":
            findings.extend(quality.agents_md_size(config))
    findings = accept.label([f for f in findings if f.severity != "off"], everything)
    findings.sort(key=lambda f: (f.severity != "block", f.path, f.line))
    return findings, len(will_run)
