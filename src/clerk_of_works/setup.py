"""`clerk init`, `uninstall` and `doctor`.

`init` first builds a plan of file actions, so `--dry-run` can show exactly
what would change. It never overwrites a file the user wrote: it adds a
clearly marked section or explains what to add by hand. Nothing here writes or
deletes outside the repository: `_checked` decides that over the whole plan.
"""

from __future__ import annotations

import errno
import json
import os
import re
import shlex
import shutil
import subprocess
import textwrap
import tomllib
from collections.abc import Callable
from dataclasses import dataclass
from importlib import resources
from pathlib import Path

from clerk_of_works import __version__, adapters, git, main_branch, stacks, team, update
from clerk_of_works.config import CONFIG_PATH, UNREADABLE, Config, available_packs, load
from clerk_of_works.findings import shown

START, END = "<!-- clerk-of-works:start -->", "<!-- clerk-of-works:end -->"
AGENTS_SECTION = f"""
{START}
## Clerk of Works

- Never commit secrets, `.env` files or keys.
- Do commit `.clerk/state/` on the task branch. `.clerk/local/` is per-machine and gitignored.
- Never edit `AGENTS.md`, `.clerk/config.toml`, agent hook settings or CI config. Ask a human.
- Never skip hooks (`--no-verify`) or weaken tests to make code pass.
- Run `clerk check --worktree` before saying you are done.
- Workflow skill: `{adapters.SKILL_PATH}` (load when starting or resuming a task).
{END}
"""
GITIGNORE_MARKER = "# clerk-of-works"
GITIGNORE_BLOCK = f"""
{GITIGNORE_MARKER}
.clerk/local/
.env
.env.*
!.env.example
*.pem
*.key
.venv
"""
# Where that block is not written: never its marker, which would keep the block out for good.
VENV_COMMENT = "# added by `clerk init`"
# Paths each pattern in the block ignores, at the root and in a folder: if git ignores
# them all already (a default-deny .gitignore does), the block would change only the file.
GITIGNORE_PROBES = (
    ".clerk/local/probe", ".env", ".env.probe", "probe.pem", "probe.key",
    "clerk-probe/.env", "clerk-probe/.env.probe", "clerk-probe/probe.pem", "clerk-probe/probe.key",
)  # fmt: skip
FRAMEWORK = ".pre-commit-config.yaml"
PAGES = "https://clerk-of-works-org.github.io/clerk-of-works/how-to/"
PRE_COMMIT_LINE = f"sh {adapters.LAUNCHER_PATH} pre-commit"
PRE_COMMIT_INSTALL_HINT = (
    "add `default_install_hook_types:"
    " [pre-commit, pre-push, prepare-commit-msg, commit-msg]`"
    " at the top level and run `pre-commit install`"
    " (requires pre-commit 3.2+)"
)
# Every git hook the clerk installs: why, and the line that starts the launcher. A hook that is
# not a shell script is told to use that line; up to 0.9.0 the clerk's own hooks held it.
GIT_HOOKS = {
    "pre-commit": (PRE_COMMIT_LINE, "runs checks before each commit"),
    "pre-push": (
        f"sh {adapters.LAUNCHER_PATH} pre-push",
        "checks for conflicts and shared-core changes before push",
    ),
    "prepare-commit-msg": (
        f'sh {adapters.LAUNCHER_PATH} prepare-commit-msg "$1" "$2"',
        "labels AI-assisted commits",
    ),
    "commit-msg": (
        f'sh {adapters.LAUNCHER_PATH} prepare-commit-msg "$1" commit-msg',
        "counts what the clerk caught, once the message is final",
    ),
}


# What `init` puts at the top of a git hook. It comes before the person's commands, so an
# early `exit` or `exec` cannot skip it.
BLOCK_START = "# clerk-of-works:start (keep this first, so nothing can skip it)"
BLOCK_END = "# clerk-of-works:end"
# Git sends a pre-push hook the pushed refs on standard input. Save them, show them to the
# clerk, then put them back for the rest of the hook. No temporary file, so none is left behind.
READ_REFS = """clerk_refs=$([ -t 0 ] || cat)
printf '%s' "${clerk_refs:+$clerk_refs
}" | """
RESTORE_REFS = """if [ -z "$clerk_refs" ]; then exec </dev/null; else exec <<CLERK_REFS
$clerk_refs
CLERK_REFS
fi
"""
# What each hook runs. `run` searches for the clerk, and comes back only if there is none.
HOOK_RUNS = {
    "pre-commit": "export CLERK_GIT_HOOK=pre-commit CLERK_NO_UPDATE_CHECK=1\n"
    f'run check --staged\necho "{adapters.NOT_CHECKED}"',
    "pre-push": "run pre-push\ncat >/dev/null",  # read the refs, or git's side of the pipe fails
    "prepare-commit-msg": 'run trailers "$1" "$2"',
    "commit-msg": 'run trailers "$1" commit-msg',
}
# Lines that earlier versions wrote in a hook, beside the command itself.
OLD_HOOK_LINES = (
    "# clerk-of-works: deterministic checks on staged changes",
    "# clerk-of-works: warns about overlapping branches",
    *(f"# clerk-of-works: {purpose}" for _, purpose in GIT_HOOKS.values()),
    "# Installed by clerk-of-works.",
    "exec clerk check --staged",
)


def _block(name: str, old: bool = False) -> str:
    """What the clerk puts in a hook, or what 0.9.0 did (``old``). The search replaces the shell it
    runs in, and must not stop at an unset variable, so it has a shell and options of its own."""
    command = f"(\nset +eu\n{adapters.SEARCH}{HOOK_RUNS[name]}\nexit 0\n) || exit 1\n"
    if old:
        command = f"{GIT_HOOKS[name][0]} || exit 1\n"
    if name == "pre-push":
        command = f"{READ_REFS}{command}{RESTORE_REFS}"
    return f"{BLOCK_START}\n{command}{BLOCK_END}\n"


def hook_script(name: str, old: bool = False) -> str:
    """The whole hook, for a repository that has none."""
    return f"#!/bin/sh\n# clerk-of-works: {GIT_HOOKS[name][1]}\n{_block(name, old)}"


# The launcher does not know `commit-msg`. The tool starts no shell, and puts the file last.
COMMIT_MSG_ENTRY = f"sh -c 'sh {adapters.LAUNCHER_PATH} prepare-commit-msg \"$0\" commit-msg'"
OLD_COMMIT_MSG_ENTRY = f"sh {adapters.LAUNCHER_PATH} commit-msg"  # up to 0.9.0


def pre_commit_yaml_block() -> str:
    """The ``repo: local`` YAML block for ``.pre-commit-config.yaml``."""
    lines = ["- repo: local", "  hooks:"]
    for name, (_, purpose) in GIT_HOOKS.items():
        entry = COMMIT_MSG_ENTRY if name == "commit-msg" else f"sh {adapters.LAUNCHER_PATH} {name}"
        lines.append(f"    - id: clerk-{name}")
        lines.append(f"      name: clerk {name} ({purpose})")
        lines.append(f"      entry: {entry}")
        lines.append("      language: system")
        lines.append("      always_run: true")
        if name not in ("prepare-commit-msg", "commit-msg"):
            lines.append("      pass_filenames: false")
        lines.append(f"      stages: [{name}]")
    return "\n".join(lines)


CI_FILES = {
    "GitHub Actions": ".github/workflows",
    "GitLab CI": ".gitlab-ci.yml",
    "Azure Pipelines": "azure-pipelines.yml",
    "Jenkins": "Jenkinsfile",
}
OPTIONAL_TOOLS = {
    "gitleaks": "deeper secret scanning in CI",
    "semgrep": "static analysis for security issues",
}


@dataclass
class Action:
    path: str
    kind: str  # create, update, append, skip, run
    note: str = ""
    content: str = ""
    executable: bool = False
    exact: bool = False  # a git hook or AGENTS.md: keep every byte, line endings included

    def describe(self) -> str:
        verbs = {
            "create": "create",
            "update": "update",
            "append": "add to",
            "skip": "leave",
            "run": "run",
        }
        first, newline, rest = self.note.partition("\n")  # a block to paste ends as it is
        note = f" ({first}){newline}{rest}" if self.note else ""
        return f"{verbs[self.kind]:<7} {self.path}{note}"


def template(name: str) -> str:
    return (resources.files("clerk_of_works") / "templates" / name).read_text(encoding="utf-8")


def detect_profile(root: Path) -> tuple[str, str]:
    if not git.is_repo(root):
        return "C", "no git repository yet"
    found = [name for name, rel in CI_FILES.items() if (root / rel).exists()]
    if found:
        return "A", f"uses {', '.join(found)}; your own pipeline files are not changed"
    return "B", "no CI found"


def detect_agents(root: Path) -> list[str]:
    found = []
    if (root / ".claude").exists() or (root / "CLAUDE.md").exists() or shutil.which("claude"):
        found.append("claude")
    if (root / ".kiro").exists() or shutil.which("kiro") or shutil.which("kiro-cli"):
        found.append("kiro")
    copilot_markers = (".github/copilot-instructions.md", ".github/hooks", ".github/copilot")
    if any((root / m).exists() for m in copilot_markers) or shutil.which("copilot"):
        found.append("copilot")
    return found or ["claude", "kiro", "copilot"]


# --- staying inside the repository ------------------------------------------


def _tops(root: Path) -> list[str]:
    """The folders the clerk may write in: the work tree and git's own folder."""
    return [os.path.realpath(top) for top in (root, _common_dir(root))]


def _inside(tops: list[str], path: Path) -> bool:
    """Whether ``path``, with every link followed, is in one of ``tops``."""
    real = Path(os.path.realpath(path))
    if real.is_symlink():  # a loop of links leads nowhere
        return False
    return any(real.is_relative_to(top) for top in tops)


def _common_dir(root: Path) -> Path:
    """Git's own folder, which linked worktrees share. Absolute."""
    if not git.is_repo(root):
        return root / ".git"
    return root / git.run(root, "rev-parse", "--git-common-dir").rstrip("\r\n")


def _hook_path(root: Path, name: str) -> Path:
    if git.is_repo(root):
        return root / git.run(root, "rev-parse", "--git-path", f"hooks/{name}").rstrip("\r\n")
    # Before `git init`, a machine-wide setting already says where hooks will be.
    folder = git.run(root, "config", "--type=path", "--get", "core.hooksPath", check=False)
    return root / (folder.rstrip("\r\n") or ".git/hooks") / name


def _hooks_outside(root: Path) -> str:
    """Why the clerk will not use git's hooks folder, and what to run; empty when it will."""
    folder, tops = _hook_path(root, "pre-commit").parent, _tops(root)
    if _inside(tops, folder):
        return ""
    own = _common_dir(root) / "hooks"
    if not _inside(tops, own):  # that folder is itself a link to somewhere else
        own = own.with_name("repo-hooks")
    path = Path(os.path.abspath(own)).as_posix()
    quoted = f'"{path}"' if os.name == "nt" else shlex.quote(path)
    first = "" if git.is_repo(root) else "  git init\n"
    source = git.run(root, "config", "--show-scope", "--get", "core.hooksPath", check=False)
    scope = "--worktree " if source.startswith("worktree") else ""  # it beats a plain setting
    return (
        f"git runs hooks from {folder}, which is outside this repository."
        " To give this repository its own hooks folder, run:\n"
        f"{first}  git config {scope}core.hooksPath {quoted}\n"
        "This stops machine-wide hooks running in this repository. Then run `clerk init` again."
    )


def _file_key(path: Path) -> object:
    """Equal for two paths to one file, whether through a symlink or a hard link."""
    real = os.path.realpath(path)
    if not os.path.exists(real):
        return os.path.normcase(real)
    info = os.stat(real)
    return info.st_dev, info.st_ino


def _checked(root: Path, actions: list[Action]) -> list[Action]:
    """The plan, or an error before anything is written if any of it would leave the repository.

    Two actions on one real file become one write.
    """
    if reason := _hooks_outside(root):
        raise git.GitError(f"nothing was written: {reason}")
    writes = [a for a in actions if a.kind != "skip"]
    tops = _tops(root)
    escapes = [a.path for a in writes if not _inside(tops, root / a.path)]
    if escapes:
        raise git.GitError(
            f"nothing was written: {', '.join(escapes)} would be written outside this repository,"
            " through a link. Replace the link with a real file or folder, then run"
            " `clerk init` again."
        )
    planned: dict[object, Action] = {}
    for action in writes:
        first = planned.setdefault(_file_key(root / action.path), action)
        if first.content != action.content:
            raise git.GitError(
                f"nothing was written: {first.path} and {action.path} are the same file, and the"
                " clerk needs different content in each. Make them separate files, then run"
                " `clerk init` again."
            )
        if first is not action:
            action.kind, action.note = "skip", f"same file as {first.path}"
    return actions


# --- planning ---------------------------------------------------------------


def _read(root: Path, rel: str) -> str | None:
    path = root / rel
    return path.read_text(encoding="utf-8", errors="replace") if path.exists() else None


def _owned(root: Path, rel: str, content: str, executable: bool = False) -> Action:
    """A file the clerk owns outright: create it or refresh it."""
    current = _read(root, rel)
    if current is None:
        return Action(rel, "create", content=content, executable=executable)
    if current == content:
        return Action(rel, "skip", "already up to date")
    return Action(rel, "update", "clerk file refreshed", content, executable)


_IGNORE_MATCH = re.compile(r"^(.*):\d+:(.*)\t(.*)$")


def _secrets_ignored(root: Path) -> bool:
    """Whether committed .gitignore rules already ignore every probe.

    A global excludes file or .git/info/exclude would not reach a teammate's clone.
    """
    if not git.is_repo(root):
        return False
    _, out = git.run_with_code(root, "check-ignore", "-v", "--no-index", "--", *GITIGNORE_PROBES)
    ignored = set()
    for line in out.splitlines():
        match = _IGNORE_MATCH.match(line)
        if not match:
            continue
        source, pattern, path = match.groups()
        committed = Path(source).name == ".gitignore" and not Path(source).is_absolute()
        if committed and not pattern.startswith("!"):
            ignored.add(path)
    return ignored == set(GITIGNORE_PROBES)


def _venv_would_be_added(root: Path) -> bool:
    """Whether `git add -A` would take in a virtual environment that nobody has committed.
    Python 3.13 and newer make one that ignores itself: git then shows nothing of it."""
    if not git.is_repo(root) or git.run(root, "ls-files", "--", ".venv", check=False):
        return False
    new = ("status", "--porcelain", "--untracked-files=normal", "--", ".venv")
    return bool(git.run(root, *new, check=False))


def _gitignore(root: Path) -> list[Action]:
    text = _read(root, ".gitignore") or ""
    covered = GITIGNORE_MARKER not in text and _secrets_ignored(root)
    if GITIGNORE_MARKER not in text and not covered:
        kind, note = "append" if text else "create", "keeps secrets and local state out of git"
        return [Action(".gitignore", kind, note, text.rstrip("\n") + "\n" + GITIGNORE_BLOCK)]
    if _venv_would_be_added(root):
        kept = _with_added(_read_hook(root / ".gitignore") or "", f"{VENV_COMMENT}\n.venv\n")
        note = "keeps your virtual environment out of git"
        return [Action(".gitignore", "append", note, kept, exact=True)]
    note = "its own rules already ignore the paths clerk adds"
    return [Action(".gitignore", "skip", note)] if covered else []


# How Markdown is read, to tell which of Clerk's rules an AGENTS.md holds. Code between backticks
# may run on to the next line of its paragraph, and a comment to the end of the file.
_CODE = r"(?<!`)(`+)(?!`)(?:.|\n(?! *(?:\n|```|~~~|<!--|#|>|[-*+] |\d+[.)] )))*?(?<!`)\1(?!`)"
_CODE_OR_COMMENT = rf"\\.|{_CODE}|<!--[\s\S]*?(?:-->|\Z)"
_LINE = re.compile(rf"(?:{_CODE_OR_COMMENT}|.)*")
_HIDDEN = re.compile(_CODE_OR_COMMENT)
_FENCE = re.compile(r"`{3,}(?=[^`\n]*(?:\n|\Z))|~{3,}")
_HEADING = re.compile(r"#{1,6}(?=\s|\Z)|([-*_])(?: *\1){2,} *(?=\n|\Z)")  # or a line across
_MARK = re.compile(r"(?:[-*+]|\d{1,9}[.)])(?: {1,4}(?! )| |(?=\n|\Z))")


def _items(text: str) -> list[str]:
    """Each paragraph, list entry and heading as one line, without its list mark. What stands in a
    comment or a fenced code sample is left out."""
    text = text.removeprefix("\ufeff").replace("\r\n", "\n").replace("\r", "\n")
    text = text.expandtabs(4) + "\n"
    items: list[list[str]] = []
    entries: list[tuple[int, int, list[str]]] = []  # the columns of the mark and of the text
    current: list[str] | None = None  # what the next line goes on with, if it is not blank
    fence, base, start = "", 0, 0
    while start < len(text):
        end = text.index("\n", start)
        at = start + len(text[start:end]) - len(text[start:end].lstrip(" "))
        if fence:
            line = text[at:end].rstrip()
            if line.startswith(fence) and not line.strip(fence[0]) and at - start - base < 4:
                fence = ""
            start = end + 1
            continue
        base = max((column for _, column, _ in entries if column <= at - start), default=0)
        block = at - start - base < 4  # deeper than that, a sign opens nothing
        while block and not _HEADING.match(text, at) and (mark := _MARK.match(text, at)):
            current = []
            items.append(current)
            entries = [entry for entry in entries if entry[1] <= at - start]
            base = mark.end() - start
            entries.append((at - start, base, current))
            at = mark.end()
        if block and (sign := _FENCE.match(text, at)):
            fence, current, start = sign[0], None, end + 1
            continue
        line = _LINE.match(text, at)[0]
        words = _HIDDEN.sub(lambda m: "" if m[0].startswith("<!--") else m[0], line).split()
        if not words:
            current = None
        elif block and _HEADING.match(text, at):
            items.append(words)
            entries, current = [entry for entry in entries if entry[1] <= at - start], None
        else:
            if current is None:  # an indented paragraph belongs to the entry above it
                entries = [entry for entry in entries if entry[0] < at - start]
                current = entries[-1][2] if entries else []
                if not entries:
                    items.append(current)
            current += words
        start = at + len(line) + 1
    return [" ".join(item) for item in items]


def _missing_rules(items: list[str]) -> str:
    """What to say of Clerk's rules that are not among ``items``; empty if all are."""
    section = _items(AGENTS_SECTION)
    rules = [item for item in _items(template("AGENTS.md")) if item in section]
    lines = "".join(f"\n    - {rule}" for rule in rules if rule not in items)
    said = "; what follows is not in it word for word, so add the rules you want"
    return said + lines if lines else ""


def _clerk_wrote(items: list[str]) -> bool:
    """Whether two different lines are there that only the file Clerk writes has."""
    section = _items(AGENTS_SECTION)
    own = {i for i in _items(template("AGENTS.md")) if i not in section and not i.startswith("#")}
    return len(own.intersection(items)) > 1


def _with_added(text: str, added: str) -> str:
    """``text`` as it is, then ``added`` on a line of its own, with the line endings of ``text``."""
    line_end = "\r\n" if "\r\n" in text else "\n"
    first = "" if not text or text.endswith(("\n", "\r")) else "\n"
    return text + (first + added).replace("\n", line_end)


_FILL_IN = "<!-- Fill in: how to install, run, test and lint this project. -->"
_CHECK_THESE = (
    "<!-- Check these two, and add what else this project has: how to install and run it,"
    " a type check, a format check. -->"
)


def _agents_md(root: Path) -> Action:
    """What to do with AGENTS.md. One to leave brings its text, if a pack may be listed in it."""
    current = _read_hook(root / "AGENTS.md")
    if current is None:
        text = template("AGENTS.md")
        commands = stacks.detect(root)
        note = "commands left for you to fill in"
        if commands:
            if commands.test:
                text = text.replace("(add your test command)", f"`{commands.test}`")
            if commands.lint:
                text = text.replace("(add your lint command)", f"`{commands.lint}`")
            if commands.test and commands.lint:
                text = text.replace(_FILL_IN, _CHECK_THESE)
            note = f"{commands.stack} commands filled in; check they are right"
        return Action("AGENTS.md", "create", note, text)
    items = _items(current)
    missing = _missing_rules(items)
    if START in current:
        return Action("AGENTS.md", "skip", f"clerk section already present{missing}", current)
    if _clerk_wrote(items):
        note = f"clerk wrote it{missing or ', and its rules are in it'}"
        return Action("AGENTS.md", "skip", note, current)
    if "\0" in current:
        note = "it looks like UTF-16, so clerk's rules are NOT in it"
        return Action("AGENTS.md", "skip", f"{note}: save it as UTF-8, then run `clerk init` again")
    added = _with_added(current, AGENTS_SECTION)
    missing = _missing_rules(_items(added))  # below a code sample that never ends
    note = f"your content kept; clerk section added at the end{missing}"
    return Action("AGENTS.md", "append", note, added, exact=True)


def _claude(root: Path) -> list[Action]:
    actions = []
    current = _read(root, ".claude/settings.json")
    try:
        existing = json.loads(current) if current else None
    except json.JSONDecodeError:
        actions.append(
            Action(".claude/settings.json", "skip", "not valid JSON; fix it, then run init again")
        )
        existing = False
    if existing is not False:
        merged = json.dumps(adapters.claude_settings(existing), indent=2) + "\n"
        if current == merged:
            actions.append(Action(".claude/settings.json", "skip", "already up to date"))
        else:
            kind = "update" if current else "create"
            note = "your settings kept; clerk hooks added" if current else ""
            actions.append(Action(".claude/settings.json", kind, note, merged))
    claude_md = _read(root, "CLAUDE.md")
    if _file_key(root / "CLAUDE.md") == _file_key(root / "AGENTS.md"):
        actions.append(Action("CLAUDE.md", "skip", "same file as AGENTS.md"))
    elif claude_md is None:
        actions.append(Action("CLAUDE.md", "create", "imports AGENTS.md", adapters.CLAUDE_MD))
    elif "AGENTS.md" not in claude_md:
        actions.append(
            Action(
                "CLAUDE.md",
                "append",
                "adds an import of AGENTS.md",
                claude_md.rstrip("\n") + "\n\n" + adapters.CLAUDE_MD,
            )
        )
    skill = template("skills/engineering-workflow/SKILL.md")
    actions.append(_owned(root, ".claude/skills/engineering-workflow/SKILL.md", skill))
    return actions


def _kiro(root: Path) -> list[Action]:
    return [
        _owned(root, ".kiro/hooks/clerk.json", json.dumps(adapters.kiro_hooks(), indent=2) + "\n"),
        _owned(root, ".kiro/steering/engineering-workflow.md", adapters.KIRO_STEERING),
    ]


def _copilot(root: Path, also_claude: bool) -> list[Action]:
    hooks = json.dumps(adapters.copilot_hooks(), indent=2) + "\n"
    actions = [_owned(root, adapters.COPILOT_HOOKS_PATH, hooks)]
    if not also_claude:
        # Copilot reads .claude/skills already; only add its own copy when needed.
        skill = template("skills/engineering-workflow/SKILL.md")
        actions.append(_owned(root, ".github/skills/engineering-workflow/SKILL.md", skill))
    return actions


# The first line of a hook that a POSIX-style shell runs.
_SHELL = re.compile(
    r"#!\s*(\S*/)?(env\s+(-\S+\s+)*)?(\S*/)?(sh|bash|dash|ksh|zsh)(\.exe)?([ \t][^\r]*)?"
)


def _read_hook(path: Path) -> str | None:
    """A file's text with every byte kept, or None if there is no file."""
    return path.read_bytes().decode("utf-8", "surrogateescape") if path.exists() else None


def _write_exact(path: Path, text: str) -> None:
    path.write_bytes(text.encode("utf-8", "surrogateescape"))


def _without_clerk(name: str, text: str) -> str:
    """``text`` without the lines any version of the clerk wrote in it."""
    for written in (_block(name), _block(name, old=True)):
        block = r"\r?\n".join(re.escape(line) for line in written.splitlines())
        text = re.sub(rf"{block}\r?\n|\r?\n{block}\Z", "", text)
    command = GIT_HOOKS[name][0]
    old = {command, f"{command} || exit 1", *OLD_HOOK_LINES}
    return "".join(ln for ln in text.splitlines(keepends=True) if ln.rstrip("\r\n") not in old)


def _with_clerk(name: str, text: str) -> str:
    """``text`` with the clerk's block once, before any command."""
    text, block = _without_clerk(name, text), _block(name)
    if not text.startswith("#!"):
        return block + text
    first, newline, rest = text.partition("\n")
    return f"{first}\n{block}{rest}" if newline else f"{first}\n{block[:-1]}"


def _wrote_whole(name: str, text: str) -> bool:
    """Whether a version of the clerk wrote the whole hook, so no one's commands are in it."""
    if text.split() in (hook_script(name).split(), hook_script(name, old=True).split()):
        return True
    left = _without_clerk(name, text)
    return left != text and BLOCK_START not in text and left.strip() in ("", "#!/bin/sh")


def _not_shell(text: str) -> bool:
    first = text.split("\n", 1)[0]
    if os.name == "nt":  # Git for Windows accepts a Windows line ending here; others do not
        first = first.rstrip("\r")
    return "\0" in text or (first.startswith("#!") and not _SHELL.fullmatch(first))


def _ignored_by_git(path: Path) -> bool:
    return os.name != "nt" and not os.access(path, os.X_OK)


def _cannot_add(path: Path, rel: str, name: str, text: str) -> str:
    """Why the clerk cannot add its block to a hook, and what to do; empty when it can."""
    others = [path.with_name(other) for other in GIT_HOOKS if other != name]
    if any(other.exists() and other.samefile(path) for other in others):
        return "one file serves several hooks; make them separate files, then run init again"
    if _not_shell(text):
        return (
            f"not a shell script; make it run `{GIT_HOOKS[name][0]}` first and stop if that fails"
        )
    if not rel.startswith(".husky/") and _ignored_by_git(path):
        return f"not executable, so git ignores it; run `chmod +x {rel}`, then init again"
    return ""


NOT_THERE = "Clerk is not installed there: "


def _git_hook(root: Path, name: str = "pre-commit", husky: bool | None = None) -> Action:
    purpose = GIT_HOOKS[name][1]
    husky = (root / ".husky").is_dir() if husky is None else husky
    path = root / ".husky" / name if husky else _hook_path(root, name)
    rel = f".husky/{name}" if husky else os.path.relpath(path, root)
    current = _read_hook(path)
    if current is None:
        return Action(rel, "create", purpose, hook_script(name), executable=True, exact=True)
    if _wrote_whole(name, current):
        if current == hook_script(name) and (husky or not _ignored_by_git(path)):
            return Action(rel, "skip", "already runs the clerk")
        note = "older clerk hook upgraded"
        return Action(rel, "update", note, hook_script(name), executable=True, exact=True)
    if reason := _cannot_add(path, rel, name, current):
        return Action(rel, "skip", f"{NOT_THERE}{reason}")
    text = _with_clerk(name, current)
    if text == current:
        return Action(rel, "skip", "already runs the clerk")
    return Action(rel, "append", f"your hook kept; clerk runs first ({purpose})", text, exact=True)


def _runs_launcher(action: Action, root: Path) -> bool:
    """Whether a hook that `clerk init` would change still runs the launcher."""
    current = "" if action.kind in ("create", "skip") else _read_hook(root / action.path) or ""
    return any(adapters.LAUNCHER_PATH in command for command in _commands(current))


def _beside_husky(root: Path) -> list[Action]:
    """Git's own hooks that still run the launcher though there is a `.husky` folder. Git runs
    them, not Husky's, until Husky is installed in this clone."""
    if not (root / ".husky").is_dir():
        return []
    found = [_git_hook(root, name, husky=False) for name in GIT_HOOKS]
    ours = {_file_key(root / ".husky" / name) for name in GIT_HOOKS}
    return [a for a in found if _runs_launcher(a, root) and _file_key(root / a.path) not in ours]


def old_git_hook(root: Path) -> str:
    """What a commit says when `clerk init` would replace a hook that still runs the launcher."""
    if (root / ".pre-commit-config.yaml").exists():
        return ""
    if not any(_runs_launcher(a, root) for a in (_git_hook(root), *_beside_husky(root))):
        return ""
    return (
        "this clone's git hooks are from an older clerk: they stop checking, in silence, if"
        f" {adapters.LAUNCHER_PATH} is emptied. Run `clerk init` once in this clone."
    )


_ENTRY = re.compile(r"\s*(?:-\s+)?entry:\s+(.+)")


def _has_entry(config: str, command: str) -> bool:
    """Whether a line `entry:` of the pre-commit tool's config, no comment, ends in ``command``."""
    entries = [m[1] for line in config.splitlines() if (m := _ENTRY.match(line))]
    return any(re.sub(r"\s+#.*", "", e).strip(" \t'\"").endswith(command) for e in entries)


def _block_for(config: str) -> str:
    """The clerk's block, indented as the first `- repo:` of the project's own config."""
    first = re.search(r"^([ \t]*)-[ \t]+repo:", config, re.M)
    return textwrap.indent(pre_commit_yaml_block(), first[1] if first else "")


def _git_hooks(root: Path) -> list[Action]:
    if (root / FRAMEWORK).exists():
        try:
            config = (root / FRAMEWORK).read_text(encoding="utf-8", errors="replace")
        except OSError:  # `commit_gap` says so
            config = ""
        if _has_entry(config, PRE_COMMIT_LINE):
            return [Action(FRAMEWORK, "skip", "it has the clerk's entry already")]
        instructions = (
            f"you use pre-commit; add the block below under `repos:` in your config,"
            f" then {PRE_COMMIT_INSTALL_HINT}\n{_block_for(config)}"
        )
        return [Action(FRAMEWORK, "skip", instructions)]
    return [_git_hook(root, name) for name in GIT_HOOKS] + _beside_husky(root)


def _agent_actions(root: Path, agents: list[str]) -> list[Action]:
    actions: list[Action] = []
    if "claude" in agents:
        actions.extend(_claude(root))
    if "kiro" in agents:
        actions.extend(_kiro(root))
    if "copilot" in agents:
        actions.extend(_copilot(root, also_claude="claude" in agents))
    return actions


def _pack_skill(name: str) -> str:
    return (resources.files("clerk_of_works") / "packs" / name / "SKILL.md").read_text(
        encoding="utf-8"
    )


def _pack_pointer(name: str) -> str:
    return f"- Standards pack: `.agents/skills/{name}/SKILL.md` (load when it applies to the task)."


def _with_pointer(text: str, line: str) -> str:
    if line in text:
        return text
    ends = list(re.finditer(rf"^[ \t]*{END}[ \t]*\r?$", text, re.M)) if START in text else []
    if ends:  # the last one: a person may have written about the mark
        at = ends[-1].start()
        return _with_added(text[:at], f"{line}\n") + text[at:]
    return _with_added(text, f"{line}\n")  # a new AGENTS.md ends with "Detail on demand"


def _pack_skills(root: Path, name: str, agents: list[str]) -> list[Action]:
    skill = _pack_skill(name)
    actions = [_owned(root, f".agents/skills/{name}/SKILL.md", skill)]
    if "claude" in agents:
        actions.append(_owned(root, f".claude/skills/{name}/SKILL.md", skill))
    elif "copilot" in agents:
        actions.append(_owned(root, f".github/skills/{name}/SKILL.md", skill))
    return actions


def _pack_actions(root: Path, packs: list[str], agents: list[str], actions: list[Action]):
    """Skill files, the config line and an AGENTS.md pointer for each standards pack."""
    extra = [a for name in packs for a in _pack_skills(root, name, agents)]
    pointers = [_pack_pointer(name) for name in packs]
    listed = "packs = [" + ", ".join(f'"{p}"' for p in packs) + "]"
    for action in actions:  # files this run is about to create
        if action.path == str(CONFIG_PATH) and action.kind == "create":
            action.content = f"{listed}\n\n{action.content}"
        elif action.path == "AGENTS.md" and action.content:
            updated = action.content
            for line in pointers:
                updated = _with_pointer(updated, line)
            if action.kind != "skip":
                action.content = updated
            elif updated != action.content:
                note = "standards pack listed"
                extra.append(Action("AGENTS.md", "update", note, updated, exact=True))
    current_config = _read(root, str(CONFIG_PATH))
    try:  # read the setting itself: the template mentions packs in a comment
        enabled = tomllib.loads(current_config or "").get("packs", [])
    except tomllib.TOMLDecodeError:
        enabled = []
    if current_config is not None and not set(packs) <= set(enabled):
        extra.append(Action(str(CONFIG_PATH), "skip", f"add `{listed}` at the top to turn it on"))
    return extra


def plan(
    root: Path, agents: list[str], ci: str | None, init_git: bool, packs: list[str] | None = None
) -> list[Action]:
    actions: list[Action] = []
    if not git.is_repo(root):
        if not init_git:
            return []
        actions.append(Action(".git", "run", "git init: so every agent change can be undone"))
    actions.append(_agents_md(root))
    if _read(root, str(CONFIG_PATH)) is None:
        actions.append(
            Action(
                str(CONFIG_PATH),
                "create",
                "settings with sensible defaults",
                template("config.toml"),
            )
        )
    actions.append(_owned(root, adapters.LAUNCHER_PATH, adapters.LAUNCHER, executable=True))
    actions.append(
        _owned(root, adapters.SKILL_PATH, template("skills/engineering-workflow/SKILL.md"))
    )
    attributes = _read(root, ".gitattributes") or ""
    if team.UNION_MERGE not in attributes:
        actions.append(
            Action(
                ".gitattributes",
                "append" if attributes else "create",
                "lets people add team decisions at the same time without conflicts",
                (attributes.rstrip("\n") + "\n" if attributes else "") + team.UNION_MERGE + "\n",
            )
        )
    actions.extend(_gitignore(root))
    actions.extend(_agent_actions(root, agents))
    actions.extend(_git_hooks(root))
    if ci:
        actions.extend(_ci(root, ci))
    if packs:
        actions.extend(_pack_actions(root, packs, agents, actions))
    return _checked(root, actions)


# (template, file to create, separate file when the main one already exists, how to wire it)
CI_TEMPLATES = {
    "github": ("github-workflow.yml", ".github/workflows/clerk.yml", None, ""),
    "gitlab": (
        "gitlab-ci.yml",
        ".gitlab-ci.yml",
        ".gitlab/clerk.gitlab-ci.yml",
        "add `include: [{local: .gitlab/clerk.gitlab-ci.yml}]` to .gitlab-ci.yml",
    ),
    "azure": (
        "azure-pipelines.yml",
        "azure-pipelines.yml",
        ".azure/clerk-pipeline.yml",
        "create a pipeline from .azure/clerk-pipeline.yml in Azure DevOps",
    ),
}


def _with_lint(root: Path, text: str) -> str:
    found = stacks.detect(root)
    return text.replace(
        "__PROJECT_LINT__", found.lint if found and found.lint else "your lint command"
    )


# Lint and type-check tools a pipeline might run, in any common language.
_LINTERS = re.compile(
    r"\b(lint|eslint|biome|ruff|flake8|pylint|mypy|pyright|tsc|golangci-lint|go vet|"
    r"staticcheck|clippy|rubocop|standardrb|checkstyle|spotbugs|pmd|detekt|ktlint|"
    r"dotnet format|phpstan|psalm|phpcs|swiftlint|dart analyze|tflint|terraform fmt|"
    r"terraform validate|checkov|tfsec|trivy|terrascan)\b"
)
_CI_FILES = (".github/workflows/*.y*ml", ".gitlab-ci.yml", "azure-pipelines*.yml", "Jenkinsfile",
             ".circleci/config.yml", "bitbucket-pipelines.yml")  # fmt: skip


def _pipelines(root: Path, patterns: tuple[str, ...] = _CI_FILES) -> list[Path]:
    return [p for pattern in patterns for p in root.glob(pattern) if p.is_file()]


def lint_in_ci(root: Path) -> bool | None:
    """Whether the project's pipelines run a linter or type checker; None without any."""
    files = _pipelines(root)
    own = root / ".github" / "workflows" / "clerk.yml"
    texts = [p.read_text(errors="replace") for p in files if p != own]
    if not texts:
        return None
    uncommented = (
        "\n".join(line for line in text.splitlines() if not line.lstrip().startswith("#"))
        for text in texts
    )
    return any(_LINTERS.search(t) for t in uncommented)


# Clerk's own pipelines that name the main branch, and the line that does as Clerk writes it.
AZURE_OWN, GITLAB_OWN = ".azure/clerk-pipeline.yml", ".gitlab/clerk.gitlab-ci.yml"
_NAMING = (".github/workflows/clerk.yml", "azure-pipelines.yml", AZURE_OWN)
_NAMED = re.compile(
    r"^(  push:\n    branches: |  branches:\n    include: )\[([\"']?)([A-Za-z0-9._/-]+)\2\]$", re.M
)
_UNSET_BASE = '# base = "main"'  # how the config template shows the default


def _written_base(root: Path, remotes: list[str]) -> str:
    """The branch that `[team] base` names in the project's own config; "" if it names none."""
    try:
        base = tomllib.loads(_read(root, str(CONFIG_PATH)) or "")["team"]["base"]
    except (KeyError, TypeError, OSError, tomllib.TOMLDecodeError):
        return ""
    if not isinstance(base, str):
        return ""
    base = base.removeprefix("refs/heads/").removeprefix("refs/remotes/")
    before = [f"{r}/" for r in ("origin", *remotes) if base.startswith(f"{r}/")]
    base = base.removeprefix(max(before, key=len, default=""))
    return "" if base == "HEAD" or re.fullmatch(r"[0-9a-f]{40,64}", base) else base


def _main_branch(root: Path) -> str:
    """The project's main branch, or "" if nothing here says which it is."""
    remotes = main_branch.remotes(root)
    if base := _written_base(root, remotes):
        return base
    return main_branch.from_git(root, team.upstream_remote(root), remotes)


def _with_branch(root: Path, action: Action) -> str:
    """What to write for ``action``: a new pipeline names the project's main branch,
    and so does a new config, unless the default works: git's note may be out of date."""
    config = action.path == str(CONFIG_PATH)
    if not (config or action.path in _NAMING) or action.kind != "create":
        return action.content
    branch = _main_branch(root)
    if branch == "main" or not main_branch.PLAIN.fullmatch(branch):
        return action.content
    if config:
        if main_branch.find(root, "main", team.upstream_remote(root)):
            return action.content
        return action.content.replace(_UNSET_BASE, f'base = "{branch}"')
    return _NAMED.sub(lambda line: f'{line[1]}["{branch}"]', action.content)


def _ci(root: Path, ci: str) -> list[Action]:
    """Add a pipeline. Never edits an existing pipeline: writes a separate file instead."""
    name, main, separate, wiring = CI_TEMPLATES[ci]
    purpose = "runs the same checks on every pull or merge request"
    content = _with_lint(root, template(name)).replace("__CLERK_VERSION__", __version__)
    if _read(root, main) is None:
        return [Action(main, "create", purpose, content)]
    if separate is None:
        return [Action(main, "skip", "already exists")]
    actions = []
    if _read(root, separate) is None:
        actions.append(Action(separate, "create", purpose, content))
    actions.append(Action(main, "skip", f"your pipeline is unchanged: {wiring}"))
    return actions


def apply(root: Path, actions: list[Action]) -> None:
    if any(a.kind == "run" for a in actions):
        planned = {a.path for a in _git_hooks(root)}
        subprocess.run(git.command("init", "-q"), cwd=root, check=True)
        # A git template or a setting for this folder may have brought hooks of its own.
        kept = [a for a in actions if a.kind != "run" and a.path not in planned]
        actions = kept + _git_hooks(root)
        if not any(a.path == ".gitignore" for a in actions):
            actions += _gitignore(root)  # only now can git say what of `.venv` is new
    for action in _checked(root, actions):
        if action.kind == "skip":
            continue
        path = Path(os.path.realpath(root / action.path))  # a link's target may not exist yet
        path.parent.mkdir(parents=True, exist_ok=True)
        if action.exact:
            _write_exact(path, action.content)
        else:
            path.write_text(_with_branch(root, action), encoding="utf-8")
        if action.executable:
            path.chmod(path.stat().st_mode | 0o111)


# --- uninstall ----------------------------------------------------------------


GENERATED = (
    ".kiro/hooks/clerk.json", ".kiro/steering/engineering-workflow.md", adapters.COPILOT_HOOKS_PATH
)  # fmt: skip
UNREAD = "could not be read, so look there yourself"


def _skills() -> list[str]:
    names = ["engineering-workflow", *available_packs()]
    return [
        f"{at}/{n}" for at in (".claude/skills", ".github/skills", ".agents/skills") for n in names
    ]


class _Remains:
    """What `uninstall` leaves: a line for each place. One that cannot be read never ends it."""

    def __init__(self, root: Path) -> None:
        self.root, self.places = root, dict[str, str]()
        self.keep_launcher = False

    def add(self, where: str, what: str) -> None:
        before = self.places.get(where, "")
        if what not in before:
            self.places[where] = f"{before}. It also {what}" if before else what

    def unread(self, where: str) -> None:
        self.add(where, UNREAD)
        self.keep_launcher = True  # it may start it

    def read(self, where: str) -> str:
        try:
            return _read_hook(self.root / where) or ""
        except OSError:
            self.unread(where)
            return ""

    def there(self, where: str) -> bool:
        """Whether something is there. A place that cannot be looked at is, and is listed."""
        try:
            os.stat(self.root / where)
        except (FileNotFoundError, NotADirectoryError):
            return False
        except OSError as exc:
            if exc.errno == errno.ELOOP:  # a loop of links leads nowhere
                return False
            self.unread(where)
        return True

    def names_launcher(self, where: str, text: str) -> None:
        """Lists ``where`` if a line of ``text`` that is no comment names the launcher."""
        if any(adapters.LAUNCHER_PATH in line for line in _commands(text)):
            so = "so that file stays"
            if not self.there(adapters.LAUNCHER_PATH):
                so = "which is not there"
            again = "take that line out, then run `clerk uninstall` again"
            self.add(where, f"names {adapters.LAUNCHER_PATH}, {so}: {again}")
            self.keep_launcher = True


def uninstall(root: Path) -> list[str]:
    report = [*_remove_settings(root), *_remove_files(root)]
    if git.is_repo(root):
        report += _remove_git_hook(root)
    left = _Remains(root)
    _list_pipelines(left)
    _list_launcher_users(left)
    _list_kept(left)
    report += _remove_launcher(root, left)  # last: without it, what names it may refuse commits
    if left.places:
        report.append("\nStill there. Take out by hand what you do not want:")
        report += [f"  - {where}: {what}" for where, what in left.places.items()]
    return [
        *report,
        "\nClerk looked only in the places it knows.",
        "The package is still installed. Remove it with the tool you installed it with, such as"
        f" `pipx uninstall clerk-of-works`: {PAGES}set-up-a-project/#remove-it",
    ]


def _remove_settings(root: Path) -> list[str]:
    """Takes Clerk's hooks out of Claude Code's settings, and writes only if there were some."""
    rel = ".claude/settings.json"
    try:
        text = _read(root, rel)
        if text and not _inside(_tops(root), root / rel):
            return [_left(rel)]
        settings = json.loads(text) if text else {}
        cleaned = adapters.remove_claude_hooks(settings)
        if not adapters.is_clerk_command(json.dumps(settings.get("hooks"))):
            return []
        (root / rel).write_text(json.dumps(cleaned, indent=2) + "\n")
    except json.JSONDecodeError:
        return [f"left {rel}: not valid JSON"]
    except (AttributeError, TypeError, RecursionError):
        return [f"left {rel}: its hooks are not in a form that Clerk knows"]
    except OSError as exc:
        return [f"left {rel}: {exc.strerror}"]
    return [f"removed clerk hooks from {rel}"]


def _remove_files(root: Path) -> list[str]:
    report, tops = [], _tops(root)
    for rel in (*GENERATED, *_skills()):
        path = root / rel
        try:
            if not path.exists():
                continue
            if not _inside(tops, path):
                report.append(_left(rel))
            elif path.is_symlink() or not path.is_dir():
                path.unlink()
                report.append(f"removed {rel}")
            else:
                report += [f"removed {rel}{what}" for what in _remove_skill(path)]
        except OSError as exc:
            report.append(f"left {rel}: {exc.strerror}")
    return report


def _remove_skill(folder: Path) -> list[str]:
    """Removes Clerk's skill, and its folder only if nothing of a person's is in it. Returns what
    went: "" for the whole folder."""
    skill = folder / "SKILL.md"
    went = ["/SKILL.md"] if os.path.lexists(skill) else []
    skill.unlink(missing_ok=True)
    if any(folder.iterdir()):
        return went
    folder.rmdir()
    return [""]


def _remove_launcher(root: Path, left: _Remains) -> list[str]:
    rel, path = adapters.LAUNCHER_PATH, root / adapters.LAUNCHER_PATH
    try:
        if not path.exists():
            return []
        if not _inside(_tops(root), path):
            return [_left(rel)]
        if left.keep_launcher:
            return [f"left {rel}: a place below names it, or could not be read"]
        path.unlink()
    except OSError as exc:
        return [f"left {rel}: {exc.strerror}"]
    older = "git hooks from Clerk 0.9.0 or older refuse commits without it"
    return [
        f"removed {rel}",
        f"run `clerk uninstall` in each clone before it gets this change: {older}",
    ]


def _list_pipelines(left: _Remains) -> None:
    runs = (
        "still runs Clerk on your code host. If the check is required there, lift that first, or no"
        " change can merge. Then take Clerk out, or delete the file if it holds nothing else"
    )
    for pattern in (*_CI_FILES, AZURE_OWN):
        try:
            found = _pipelines(left.root, (pattern,))
        except OSError:
            left.unread(pattern)
            continue
        for rel in sorted(path.relative_to(left.root).as_posix() for path in found):
            if _runs_clerk(left.read(rel)):
                left.add(rel, runs)
    if os.path.lexists(left.root / GITLAB_OWN):
        left.add(GITLAB_OWN, "holds Clerk's jobs, which run only if your pipeline includes it")


def _files_in(left: _Remains, folder: Path) -> list[Path]:
    """The files in a folder of hooks, and in its folders: a hook may run each file of one."""
    if not left.there(str(folder)) or not folder.is_dir():  # /dev/null switches hooks off
        return []
    found = []
    for at, folders, names in os.walk(folder, onerror=lambda exc: left.unread(str(exc.filename))):
        if left.root.is_relative_to(folder):  # the project itself, which git has searched
            folders.clear()
        found += [Path(at, name) for name in names if os.path.isfile(Path(at, name))]
    return sorted(found)


def _list_launcher_users(left: _Remains) -> None:
    """Every place that names the launcher, in a line that is no comment. It may be prose."""
    root = left.root
    folders = [root / ".husky"]
    if git.is_repo(root):
        folders.insert(0, _hook_path(root, "pre-commit").parent)
        places = (".", ":!.clerk", ":!*.md")
        found, complete = git.lines_with(root, adapters.LAUNCHER_PATH, *places)
        for rel, line in found:
            left.names_launcher(rel, line)
        if not complete:
            left.unread("a file that git knows")
    for folder in folders:
        for path in _files_in(left, folder):
            shown = os.path.relpath(path, root)
            shown = str(path) if shown.startswith("..") else Path(shown).as_posix()
            left.names_launcher(shown, left.read(shown))
    for rel in (".claude/settings.json", ".claude/settings.local.json"):
        left.names_launcher(rel, left.read(rel))


def _list_kept(left: _Remains) -> None:
    by_hand = "take it out, or delete the file if it holds nothing else"
    agents, claude = left.read("AGENTS.md"), left.read("CLAUDE.md")
    pointers = [_pack_pointer(name) for name in available_packs()]
    if START in agents or any(p in agents for p in pointers) or _clerk_wrote(_items(agents)):
        left.add("AGENTS.md", f"has Clerk's text in it: {by_hand}")
    if START in claude or adapters.CLAUDE_MD.strip() in claude.split():
        left.add("CLAUDE.md", "imports AGENTS.md: delete that line, if you want neither")
    ignore, attributes = left.read(".gitignore"), left.read(".gitattributes")
    if GITIGNORE_MARKER in ignore or VENV_COMMENT in ignore:
        left.add(".gitignore", "has Clerk's lines in it, which keep secrets or `.venv` out of git")
    if team.UNION_MERGE in attributes:
        left.add(".gitattributes", f"has Clerk's line in it: {by_hand}")
    if left.read(".claude/settings.json").split() == ["{}"]:
        left.add(".claude/settings.json", "is empty now, so you can delete it")
    _list_skills(left)
    if left.there(".clerk"):
        what = "holds your settings, decisions and task notes: delete it if unwanted"
        if left.keep_launcher and left.there(adapters.LAUNCHER_PATH):
            what = "holds the hook file that must stay for now, your settings and task notes"
        left.add(".clerk", what)


def _list_skills(left: _Remains) -> None:
    for rel in _skills():
        folder = left.root / rel
        try:
            if not left.there(rel) or not _inside(_tops(left.root), folder):
                continue
            mine = set(os.listdir(folder)) - {"SKILL.md"}
        except OSError:
            left.unread(rel)
            continue
        why = "as it holds files that Clerk did not write" if mine else "as it could not be removed"
        left.add(rel, f"stays, {why}")


def _left(where: str) -> str:
    return f"left {where}: it is outside this repository; remove the clerk from it by hand"


def _remove_git_hook(root: Path) -> list[str]:
    report = []
    for name in GIT_HOOKS:
        for hook in (_hook_path(root, name), root / ".husky" / name):
            try:
                report += _clean_hook(root, name, hook)
            except OSError as exc:
                report.append(f"left {os.path.relpath(hook, root)}: {exc.strerror}")
    return report


def _clean_hook(root: Path, name: str, hook: Path) -> list[str]:
    text = _read_hook(hook)
    if text is None:
        return []
    kept = _without_clerk(name, text)
    if kept == text and adapters.LAUNCHER_PATH not in text and BLOCK_START not in text:
        return []
    if not _inside(_tops(root), hook):
        return [_left(str(hook))]
    report, shown = [], os.path.relpath(hook, root)
    if _wrote_whole(name, text):
        hook.unlink()
    elif kept != text:
        _write_exact(hook, kept)
    if kept != text:
        report.append(f"removed clerk from {shown}")
    called = any(adapters.LAUNCHER_PATH in command for command in _commands(kept))
    if called or BLOCK_START in kept:  # a block that someone has edited
        report.append(f"left a line in {shown} that calls the clerk: remove it by hand")
    return report


# --- doctor -------------------------------------------------------------------


def _status(ok: bool, label: str, missing: str = "info", hint: str = "") -> str:
    if ok:
        return f"ok   {label}"
    return f"{missing:<4} {label}" + (f": {hint}" if hint else "")


def _windows_status(platform: str = os.name) -> list[str]:
    """Claude Code runs hooks with Git Bash on Windows, falling back to cmd.exe."""
    if platform != "nt":
        return []
    bash = shutil.which("bash") or os.environ.get("CLAUDE_CODE_GIT_BASH_PATH")
    return [
        _status(
            bool(bash),
            "Git Bash (Claude Code runs hooks with it on Windows)",
            "warn",
            "install Git for Windows; Kiro, Copilot and the git hooks work without it",
        )
    ]


def _commands(text: str) -> list[str]:
    """The lines of a shell script that are not blank or a comment."""
    lines = [line.strip() for line in text.splitlines()]
    return [line for line in lines if line and not line.startswith("#")]


def _starts_clerk(hook: Path, name: str) -> bool:
    """Whether the clerk's block is the first thing a hook runs. One that runs the launcher does
    not count: whoever empties that file switches the hook off.

    Reads the hook and never runs it: a person's own hook can have side effects.
    """
    text = _read_hook(hook)
    if text is None or _not_shell(text):
        return False
    block = _commands(_block(name))
    return _commands(text)[: len(block)] == block


def _git_starts_clerk(root: Path, name: str) -> bool:
    hook = _hook_path(root, name)
    return _starts_clerk(hook, name) and not _ignored_by_git(hook)


def _reaches_clerk(root: Path, name: str) -> bool:
    return _git_starts_clerk(root, name) or _starts_clerk(root / ".husky" / name, name)


# --- what is not protected yet -------------------------------------------------


@dataclass(frozen=True)
class Gap:
    """Something that is not protected yet. `init` and `doctor` ask the same functions for it."""

    what: str  # as `init` names it
    label: str  # as `doctor` names it
    why: str
    then: str  # the one thing to do next
    hint: str = ""  # what `doctor` says, if not `why` and `then`

    def point(self) -> str:
        return f"  - {self.what}: {self.why}. Next: {self.then}"

    def status(self, level: str = "fix") -> str:
        return _status(False, self.label, level, self.hint or f"{self.why}; {self.then}")


COMMITS, MERGES = "Commits may go unchecked", "Merges are not checked"
PUSHES, ON_PUSH = "Pushes may not be checked", "the pipeline names your main branch"
SKIPPED, BEFORE_PUSH = "Checks before a push are skipped", "checks before a push"
HOOKS = "Agent hooks may not find Clerk"
BEFORE_COMMIT, IN_FRAMEWORK = "checks run before each commit", f"clerk hooks in {FRAMEWORK}"
PIPELINE, CAN_FIND = "a pipeline runs clerk", "hooks can find clerk"
# Always open, as no check can see it. Neither command may say or hint that a secret is safe.
SECRETS = Gap(
    "Secrets may be read by a branch",
    "secrets that a branch can read",
    "Clerk cannot see how your code host stores them",
    f"read where to keep them: {PAGES}keep-secrets-from-branches/",
)


def _look(root: Path, ask: Callable[[Path], Gap | None], what: str, label: str) -> Gap | None:
    """What ``ask`` finds. An error while looking is a gap too, and never ends the command."""
    try:
        return ask(root)
    except Exception as exc:
        why = f"Clerk could not look ({type(exc).__name__})"
        return Gap(what, label, why, "mend that, then run `clerk doctor`")


def commit_gap(root: Path) -> Gap | None:
    """Why a commit may go unchecked; None when git's hook reaches the clerk."""
    if os.path.exists(root / FRAMEWORK):
        return _look(root, _framework_gap, COMMITS, IN_FRAMEWORK)
    return _look(root, _hook_gap, COMMITS, BEFORE_COMMIT)


def merge_gap(root: Path, asked: str | None = None) -> Gap | None:
    """Why no pipeline checks a merge; None when one of the files runs the clerk. ``asked`` is
    the host that a person gave to `init --ci`."""
    return _look(root, lambda root: _pipeline_gap(root, asked), MERGES, PIPELINE)


def find_gap(root: Path) -> Gap | None:
    """Why the agent's hooks may not find the clerk; None when they do."""
    return _look(root, _find_gap, HOOKS, CAN_FIND)


def push_gap(root: Path) -> Gap | None:
    """Why Clerk's pipeline may not check a direct push to the main branch."""
    return _look(root, _push_gap, PUSHES, ON_PUSH)


def base_gap(root: Path) -> Gap | None:
    """Why the checks before a push are skipped; None when the base branch is here."""
    return _look(root, _base_gap, SKIPPED, BEFORE_PUSH)


def gaps(root: Path, ci: str | None) -> list[Gap]:
    """What `clerk init` ends with: the first fault in commits, merges, pushes and hooks. With
    ``ci`` also what Clerk cannot see of the secrets."""
    merges = merge_gap(root, ci) or _not_required(root)
    unseen = SECRETS if ci else None
    found = (commit_gap(root), merges, push_gap(root), base_gap(root), find_gap(root), unseen)
    return [g for g in found if g]


# The tool at the start of a command, for all its hooks: `run fmt` runs only one of them.
_RUNS_TOOL = re.compile(
    r"\s*((?!echo|printf)([\w./+-]+|!|\w+=[^\s\"']*)\s+)*[\"']?([^\s\"']*/)?"
    r"(pre-commit|pre_commit|prek)(\.exe)?[\"']?\s+(-\S+\s+)*run(?=\s*$|\s+[-\"$>\d])"
)
_OTHER_CONFIG = re.compile(rf"--config[= ](?![\"']?{re.escape(FRAMEWORK)})|\|\|\s*(true|:|exit 0)")


def _runs_tool(text: str) -> bool:
    """Whether a git hook runs pre-commit or prek, and stops when that fails. Naming the tool is
    not running it."""
    lines = [re.sub(r"\s#.*", "", line) for line in _commands(text)]
    lines = [line for line in lines if not _OTHER_CONFIG.search(line)]
    if any("hook-impl" in ln and not re.match(r"(echo|printf)\b", ln) for ln in lines):
        return True
    return any(_RUNS_TOOL.match(part) for ln in lines for part in re.split(r"[;&|]+", ln))


def _install_step(root: Path) -> str:
    """The tool refuses to install its hooks while git is told to look for them elsewhere."""
    elsewhere = git.run(root, "config", "--get", "core.hooksPath", check=False).strip()
    first = "`git config --unset-all core.hooksPath`, then " if elsewhere else ""
    return f"run {first}`pre-commit install`"


def _not_installed(root: Path, name: str) -> bool:
    hook = _hook_path(root, name)
    return not hook.exists() or (name == "pre-commit" and _ignored_by_git(hook))


def _framework_gap(root: Path) -> Gap | None:
    """Why a commit may go unchecked in a project that uses the pre-commit tool."""
    config = (root / FRAMEWORK).read_text(encoding="utf-8", errors="replace")
    page = f"{PAGES}set-up-a-project/#the-pre-commit-framework"
    if _has_entry(config, OLD_COMMIT_MSG_ENTRY):
        why = f"`entry: {OLD_COMMIT_MSG_ENTRY}` refuses every commit once its hook is installed"
        then = f"in {FRAMEWORK}, put this line in its place: `entry: {COMMIT_MSG_ENTRY}`"
        return Gap(COMMITS, IN_FRAMEWORK, why, then)
    if not _has_entry(config, PRE_COMMIT_LINE):
        hint = f"add this under `repos:` in {FRAMEWORK}, then {PRE_COMMIT_INSTALL_HINT}"
        why = f"{FRAMEWORK} does not run Clerk"
        then = f"paste the block above into it and run `pre-commit install`, as in {page}"
        return Gap(COMMITS, IN_FRAMEWORK, why, then, f"{hint}:\n{_block_for(config)}")
    if _not_installed(root, "pre-commit"):
        label = "pre-commit hook not installed"
        why = "git's pre-commit hook is not installed, or not executable"
        return Gap(COMMITS, label, why, f"{_install_step(root)}, as in {page}")
    if not _runs_tool(_read_hook(_hook_path(root, "pre-commit")) or ""):
        why = f"git's pre-commit hook does not run the tool that {FRAMEWORK} is for"
        return Gap(COMMITS, why, why, _install_step(root), _install_step(root))
    return None


def _hook_gap(root: Path) -> Gap | None:
    """Why a commit may go unchecked where git's or Husky's own hook runs the clerk."""

    def gap(why: str, then: str, hint: str = "") -> Gap:
        return Gap(COMMITS, BEFORE_COMMIT, why, then, hint)

    again = "run `clerk init`"
    if reason := _hooks_outside(root):
        return gap("git runs hooks from outside this repository", "run `clerk doctor`", reason)
    if old_git_hook(root):
        return gap("git's hooks are from an older clerk", again, again)
    if _git_starts_clerk(root, "pre-commit"):
        return None
    if not _reaches_clerk(root, "pre-commit"):
        action = _git_hook(root)
        if not action.note.startswith(NOT_THERE):
            return gap("git's pre-commit hook does not start Clerk", again, again)
        why, _, then = action.note.removeprefix(NOT_THERE).partition("; ")
        return gap(f"{action.path} does not start Clerk: {why}", then)
    # Only Husky's file has the clerk's block: git must run Husky.
    hook = _hook_path(root, "pre-commit")
    if not (hook.is_file() and _inside([os.path.realpath(root / ".husky")], hook)):
        then = "install your packages, so that Husky sets itself up"
        return gap("Husky is not set up in this clone, so git does not run its hooks", then)
    if _ignored_by_git(hook):
        rel = os.path.relpath(hook, root)
        return gap(f"{rel} is not executable, so git ignores it", f"run `chmod +x {rel}`")
    return None


_RUNS_CLERK = re.compile(
    r"(?<![\w-])clerk(_of_works|\.exe)?(\s+--root[ =]\S+)?\s+check(?![\w-])|clerk\.gitlab-ci\.yml"
)
_RUNS_NOTHING = re.compile(r"\s*(#|//|(-\s+)?[\"']?(name|displayName|description)[\"']?:)")
_SAYS = re.compile(r"\s#.*|\bstage\s*\([^)]*\)|\b(echo|printf)\s[^;&|]*")


def _runs_clerk(text: str) -> bool:
    lines = (_SAYS.sub("", ln) for ln in text.splitlines() if not _RUNS_NOTHING.match(ln))
    return any(_RUNS_CLERK.search(line) for line in lines)


def _pipeline_gap(root: Path, asked: str | None) -> Gap | None:
    files = _pipelines(root)
    own = [root / AZURE_OWN] if (root / AZURE_OWN).is_file() else []
    if any(_runs_clerk(p.read_text(encoding="utf-8", errors="replace")) for p in files + own):
        return None
    first = files[0].relative_to(root).as_posix() if files else ""
    hosts = {".gitlab-ci.yml": "gitlab", "azure": "azure", ".github": "github"}
    ci = asked or next((ci for start, ci in hosts.items() if first.startswith(start)), None)
    if ci is None and not first:
        ci = "gitlab" if (root / GITLAB_OWN).exists() else "github"
    # `init --ci` never changes a file that is there, so it would not help with one of these.
    there = {"github": CI_TEMPLATES["github"][1], "azure": AZURE_OWN}.get(ci or "", "")
    if ci == "gitlab" and (root / GITLAB_OWN).exists():
        then = CI_TEMPLATES["gitlab"][3]
    elif ci is None or (there and (root / there).exists()):
        then = f"add `clerk check --base <your main branch>` to {there or first}"
    else:
        then = f"run `clerk init --ci {ci}`"
    then += f", then make the check required: {PAGES}make-the-check-required/"
    return Gap(MERGES, PIPELINE, "no pipeline here runs `clerk check`", then)


def _not_required(root: Path) -> Gap:
    """What stays open once a pipeline runs the clerk, as it cannot see the code host."""
    first = f"{CI_TEMPLATES['azure'][3]}, then " if (root / AZURE_OWN).exists() else ""
    then = f"{first}make the check required: {PAGES}make-the-check-required/"
    why = "Clerk cannot see whether your code host requires the check"
    return Gap("Merges may not be stopped", PIPELINE, why, then)


def _push_gap(root: Path) -> Gap | None:
    """Judges only a line as Clerk writes it, in a pipeline that Clerk wrote."""
    for rel in _NAMING:
        text = _read(root, rel) or ""
        line = _NAMED.search(text) if "Generated by `clerk init" in text else None
        branch = _main_branch(root) if line else ""
        if line is None or branch == line[3]:
            continue
        why = f"{rel} names `{line[3]}`, and Clerk could not tell your main branch"
        if branch:
            why = f"{rel} names `{line[3]}`, and your main branch is `{branch}`"
        if branch and not main_branch.PLAIN.fullmatch(branch):
            why += ", which Clerk does not write there, as your code host may read it as a pattern"
        setting = f"under `[team]` in {CONFIG_PATH.as_posix()}"
        then = f'if that is wrong, change the file; if it is right, set `base = "{line[3]}"`'
        then += f" {setting}"
        if (remote := team.upstream_remote(root)) in git.run(root, "remote", check=False).split():
            command = f"`git remote set-head {remote} --auto` (fails if the remote is empty)"
            then += f", or run {command}"
            if not branch:  # first what an agent may run, as it may not edit either file
                then = (
                    f"run {command}, then `clerk doctor`. If it still says this, a person changes"
                    f' the file if `{line[3]}` is wrong, or sets `base = "{line[3]}"` {setting}'
                    " if it is right"
                )
        return Gap(PUSHES, ON_PUSH, why, then)
    return None


def _base_gap(root: Path) -> Gap | None:
    settings = load(root).section("team")
    name, remote = settings["base"], team.upstream_remote(root)
    if not settings["pre_push"] or main_branch.find(root, name, remote):
        return None
    if not (then := main_branch.fix(root, name, remote)):  # no branch has a commit yet
        return None
    why = f"Clerk cannot find the base branch {shown(name)}"
    return Gap(SKIPPED, BEFORE_PUSH, why, then, f"skipped, as {why}; {then}")


def _find_gap(root: Path) -> Gap | None:
    # Only the current launcher has the probe; the launcher line of `doctor` covers the rest.
    if _launcher_is_old(root) or _hook_can_find_clerk(root):
        return None
    why = "hooks started without your shell's PATH can't find clerk"
    then = "install with pipx, uv tool or mise, or into .venv"
    return Gap(HOOKS, CAN_FIND, why, f"{then}: {PAGES}install/", f"{why}: {then}")


def _launcher_is_old(root: Path) -> bool:
    return _owned(root, adapters.LAUNCHER_PATH, adapters.LAUNCHER).kind != "skip"


def _framework_status(root: Path) -> list[str]:
    gap = commit_gap(root)
    if gap and gap.label == IN_FRAMEWORK:
        return [gap.status()]
    lines = [_status(True, IN_FRAMEWORK)]
    names = ("pre-commit", "pre-push", "prepare-commit-msg")
    if missing := " and ".join(n for n in names if _not_installed(root, n)):
        label = f"{missing} hook not installed"
        elsewhere = f"; {_install_step(root)}" if "--unset" in _install_step(root) else ""
        lines.append(_status(False, label, "fix", PRE_COMMIT_INSTALL_HINT + elsewhere))
    if gap and not _not_installed(root, "pre-commit"):
        lines.append(gap.status())
    return lines


def _git_hook_status(root: Path) -> list[str]:
    if not git.is_repo(root):
        return []
    skipped = base_gap(root)
    if (root / FRAMEWORK).exists():
        lines = _framework_status(root)
    else:
        lines = _own_hook_status(root, pushes=skipped is None)
    return [*lines, skipped.status()] if skipped else lines


def _own_hook_status(root: Path, pushes: bool) -> list[str]:
    """The lines on the hooks that Clerk wrote; ``pushes``: whether a push is checked."""
    gap = commit_gap(root)
    lines = [gap.status() if gap else _status(True, BEFORE_COMMIT)]
    try:
        if _hooks_outside(root):
            return lines
        extra = [n for n in ("pre-push", "prepare-commit-msg") if _reaches_clerk(root, n)]
    except OSError:  # `commit_gap` says so
        return lines
    there = len(extra) == 2
    label = "overlap warning before push and AI commit labels"
    if there and not pushes:
        label = "AI commit labels"
    return [*lines, _status(there, label, hint="run `clerk init` again to add them")]


def _pipeline_status(root: Path) -> list[str]:
    if not git.is_repo(root):
        return []
    pushes = [gap.status("warn")] if (gap := push_gap(root)) else []
    if gap := merge_gap(root):
        return [gap.status("warn"), *pushes]
    hint = f"Clerk cannot see that; look on your code host: {PAGES}make-the-check-required/"
    unseen = _status(False, "a failing check stops a merge", hint=hint)
    return [_status(True, PIPELINE), unseen, *pushes]


def something_to_commit(root: Path) -> bool:
    """Whether git shows something new or changed where `init` writes, in this run or before."""
    places = (
        "AGENTS.md", "CLAUDE.md", ".gitignore", ".gitattributes", ".claude/settings.json",
        str(CONFIG_PATH), adapters.LAUNCHER_PATH, *GENERATED, *(f"{d}/SKILL.md" for d in _skills()),
        *(f".husky/{name}" for name in GIT_HOOKS), *_NAMING, ".gitlab-ci.yml", GITLAB_OWN,
    )  # fmt: skip
    hooks = [os.path.relpath(_hook_path(root, name), root) for name in GIT_HOOKS]
    places += tuple(hook for hook in hooks if not hook.startswith(".."))
    look = ("status", "--porcelain", "--untracked-files=all", "--", *places)
    code, out = git.run_with_code(root, *look)
    return code != 0 or bool(out)


# Only the plain package, with no version or `==` and one. Any other requirement is the
# project's own, and may hold a login, so it is never shown.
_INSTALLS = re.compile(
    r"""^[ \t]*CLERK_PACKAGE:[ \t]*(["']?)clerk-of-works(?:[ \t]*==[ \t]*v?(\d[\w.!+-]{0,40}))?\1"""
    r"""[ \t]*(?:[ \t]\#.*)?$""",
    re.MULTILINE,
)
_HAS_REF = re.compile(r"^[ \t]*CLERK_REF:", re.MULTILINE)


def _same_version(one: str, other: str) -> bool:
    """Whether pip takes both for one version, as it does 0.10 and 0.10.0."""
    return re.sub(r"(\.0)+$", "", one) == re.sub(r"(\.0)+$", "", other)


def _installs_other(path: Path) -> str:
    """What a pipeline file installs, if that is not this version, and the lines that would."""
    text = path.read_text(encoding="utf-8", errors="replace")
    named = [match[2] for match in _INSTALLS.finditer(text)]
    others = [v for v in named if not v or not _same_version(v, __version__)]
    if not others:
        return ""
    lines = f'`CLERK_PACKAGE: "clerk-of-works=={__version__}"`'
    if _HAS_REF.search(text):
        lines += f' and `CLERK_REF: "v{__version__}"`'
    installs = f"clerk {shown(others[0])}" if others[0] else "the newest clerk"
    return f"installs {installs}, and this one is {__version__}: to install the same, write {lines}"


def _version_status(root: Path) -> list[str]:
    lines = []
    try:
        files = _pipelines(root)
    except OSError:  # `_pipeline_status` says so
        files = []
    for path in [*files, root / AZURE_OWN, root / GITLAB_OWN]:
        try:
            other = _installs_other(path)
        except OSError:  # not there, or cannot be read: the other files still count
            continue
        if other:
            lines.append(f"info {shown(path.relative_to(root).as_posix())} {other}")
    return lines


def _lint_status(root: Path) -> list[str]:
    try:
        linted = lint_in_ci(root)
    except OSError:  # `_pipeline_status` says so
        return []
    if linted is None:
        return []
    found = stacks.detect(root)
    if found and found.lint:
        command = f" (detected: `{found.lint}`)"
    else:
        command = "; no lint command was detected, so fill in your own in the clerk's pipeline"
    hint = f"the clerk does not replace them; add a lint step to your pipeline{command}"
    return [_status(linted, "pipeline runs a linter or type checker", "warn", hint)]


def _hook_can_find_clerk(root: Path) -> bool:
    """Run the launcher's probe in a minimal environment."""
    launcher = root / adapters.LAUNCHER_PATH
    if not launcher.exists():
        return False
    home = os.environ.get("HOME") or str(Path.home())
    env: dict[str, str] = {"HOME": home, "PATH": os.defpath}
    if "MISE_DATA_DIR" in os.environ:
        env["MISE_DATA_DIR"] = os.environ["MISE_DATA_DIR"]
    try:
        result = subprocess.run(
            ["sh", str(launcher), "probe"],
            cwd=root,
            capture_output=True,
            text=True,
            timeout=10,
            env=env,
        )
        # The probe prints `clerk <version>`; a launcher sh cannot run prints neither.
        return result.stdout.startswith("clerk ")
    except (OSError, subprocess.TimeoutExpired):
        return False


def _setup_status(root: Path, config: Config, setup_hint: str) -> list[str]:
    lines: list[str] = []
    if gap := find_gap(root):
        lines.append(gap.status())
    elif not _launcher_is_old(root):
        lines.append(_status(True, CAN_FIND))
    lines.extend(f"warn {shown(w)}" for w in config.warnings)
    packs = config.data.get("packs", [])
    lines.append(
        f"ok   standards packs: {', '.join(packs)}"
        if packs
        else "info standards packs: none (optional, e.g. `clerk init --pack uk-public-sector`)"
    )
    expected = {
        "AGENTS.md": (root / "AGENTS.md", setup_hint),
        "Claude Code hooks": (root / ".claude/settings.json", "clerk init --agents claude"),
        "Kiro hooks (not yet tested in a live Kiro session)": (
            root / ".kiro/hooks/clerk.json",
            "clerk init --agents kiro",
        ),
        "GitHub Copilot hooks (not yet tested in a live Copilot session)": (
            root / adapters.COPILOT_HOOKS_PATH,
            "clerk init --agents copilot",
        ),
        "shared workflow skill": (root / adapters.SKILL_PATH, setup_hint),
    }
    lines.extend(
        _status(path.exists(), label, hint=f"not set up ({hint})")
        for label, (path, hint) in expected.items()
    )
    lines.extend(_git_hook_status(root))
    lines.extend(_pipeline_status(root))
    lines.extend([SECRETS.status("info")] if git.is_repo(root) else [])
    lines.extend(_version_status(root))
    lines.extend(_unchecked_status(root, config))
    return lines


def _unchecked_status(root: Path, config: Config) -> list[str]:
    """That nothing names a commit made without the hooks (#575). Information, as it may be
    off on purpose. Without a config that can be read, other lines say what to do."""
    unread = any(p.reason == UNREADABLE and p.completeness == "none" for p in config.problems)
    if unread or not (root / CONFIG_PATH).exists() or config.severity("unchecked-commit") != "off":
        return []
    return [
        "info commits made without Clerk's hooks: nothing names them. To have them named in CI, "
        'and at a push that runs the `ci` step, a person sets `require_checked = "notice"` under '
        "`[provenance]` in .clerk/config.toml, after everyone and the pipeline upgrade: an older "
        "Clerk refuses it"
    ]


def _environment_status(root: Path) -> list[str]:
    lines: list[str] = []
    has_remote = bool(git.run(root, "remote", check=False).strip())
    if has_remote:
        remote_name = team.upstream_remote(root)
        remote_prune = (
            git.run(
                root,
                "config",
                "--type=bool",
                "--get",
                f"remote.{remote_name}.prune",
                check=False,
            ).strip()
            == "true"
        )
        global_prune = (
            git.run(
                root,
                "config",
                "--type=bool",
                "--get",
                "fetch.prune",
                check=False,
            ).strip()
            == "true"
        )
        lines.append(
            _status(
                remote_prune or global_prune,
                "fetch.prune",
                hint="merged branches stay visible until pruned; run `git config fetch.prune true`",
            )
        )
    lines.extend(_task_state_status(root))
    lines.extend(_lint_status(root))
    lines.extend(_windows_status())
    for tool, purpose in OPTIONAL_TOOLS.items():
        lines.append(_status(shutil.which(tool) is not None, tool, hint=f"optional, {purpose}"))
    return lines


def _task_state_status(root: Path) -> list[str]:
    """Warn when git ignores .clerk/state/: a deny-by-default .gitignore loses handoffs (#226)."""
    if not git.is_repo(root):
        return []
    # Probe both kinds of file in a task folder, as state lives in .clerk/state/<id>/.
    # Exit 0 means at least one is ignored; 1 means neither; anything else is an error
    # and stays quiet. `-q` would refuse two paths, so the listing is discarded instead.
    code, _ = git.run_with_code(
        root,
        "check-ignore",
        "--no-index",
        "--",
        ".clerk/state/probe/progress.md",
        ".clerk/state/probe/scope.json",
    )
    if code not in (0, 1):
        return []
    return [
        _status(
            code == 1,
            ".clerk/state/ can be committed",
            "warn",
            "git ignores it, so task progress and handoff notes are lost with the machine;"
            " un-ignore .clerk/state/ (usually in .gitignore) and keep .clerk/local/ ignored",
        )
    ]


def _launcher_status(root: Path, setup_hint: str) -> str:
    """Ok only when `clerk init` would leave the launcher as it is."""
    kind = _owned(root, adapters.LAUNCHER_PATH, adapters.LAUNCHER).kind
    if (root / adapters.LAUNCHER_PATH).is_symlink():
        kind, setup_hint = "link", f"a link is in its place; remove it, then {setup_hint}"
    if kind == "update":
        setup_hint = f"not the one this clerk writes (from an older clerk, or edited); {setup_hint}"
    return _status(kind == "skip", "hook launcher", "fix", setup_hint)


def doctor(root: Path) -> list[str]:
    config = load(root)
    _, reason = detect_profile(root)
    setup_hint = "run `clerk init`"
    lines = [
        f"info set-up: {reason}",
        update.status(),
        _status(
            shutil.which("clerk") is not None,
            "clerk command",
            "fix",
            "install it, then open a new terminal",
        ),
        _status((root / CONFIG_PATH).exists(), str(CONFIG_PATH), "fix", setup_hint),
        _launcher_status(root, setup_hint),
    ]
    lines.extend(_setup_status(root, config, setup_hint))
    lines.extend(_environment_status(root))
    return lines
