"""Tests that no longer run, though no assertion was touched: part of `test-weakening`.

A short list, not every way: a file renamed out of its runner's sight, settings that leave
tests out, and the usual skips. It reads the change and the repository, and runs nothing.
What it does not see is listed in docs/reference/checks.md.
"""

from __future__ import annotations

import ast
import configparser
import posixpath
import re
import shlex
import tomllib
import warnings
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field, replace
from fnmatch import fnmatchcase
from functools import cached_property
from typing import Any

from clerk_of_works import code, git, team
from clerk_of_works.config import Config
from clerk_of_works.findings import Finding
from clerk_of_works.git import FileChange

_KEEP = "keep the tests running, or say in the commit why they are obsolete"

# --- the repository before and after the change -------------------------------------

# In the order pytest looks for them: the first that holds its section is the one it uses.
_PYTEST_FILES = {
    "pytest.toml": "pytest",
    ".pytest.toml": "pytest",
    "pytest.ini": "pytest",
    ".pytest.ini": "pytest",
    "pyproject.toml": "tool.pytest",
    "tox.ini": "pytest",
    "setup.cfg": "tool:pytest",
}
_JEST_FILE = re.compile(r"package\.json|jest\.config\.\w+")
_JS_FILE = re.compile(r"package\.json|(jest|playwright|vitest|vite)\.config\.\w+")
_JS = (".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx", ".mts", ".cts")
# A line that starts a test, by the file's suffix, for `git grep` and for Python alike.
_PY_TEST = r"^[[:blank:]]*def test|^class Test"
_JS_TEST = r"(^|[^.$_[:alnum:]])(it|test|describe)\("
_GO_TEST = r"^func (Test|Fuzz|Example|Benchmark)"


def branch_start(config: Config) -> str:
    """The commit where the branch left its base, or "" when there is none to compare with."""
    try:
        base = config.ref or team.resolve_base(config.root, None, config)
        return git.merge_base(config.root, base, "HEAD")
    except git.GitError:
        return ""


def _text(data: bytes) -> str:
    text = data.decode("utf-8", errors="replace").removeprefix("\ufeff")
    return text.replace("\r\n", "\n").replace("\0", "")


def _new_text(config: Config, change: FileChange) -> str | None:
    """What the change leaves in the file: as staged or committed, and from disk only when
    git does not hold it, since the lines on disk may have moved."""
    if change.deleted or (change.entry and change.entry.is_link):
        return None
    if change.entry and change.entry.added and change.added:  # every line is here already
        lines = dict(change.added)
        found = "\n".join(lines.get(number, "") for number in range(1, max(lines) + 1))
        return _text(found.encode("utf-8", "replace"))
    if change.entry and change.entry.new_id:
        try:
            return _text(git.read_blob(config.root, change.entry.new_id))
        except git.GitError:
            pass  # not staged: git named it in a store that is gone by now
    try:
        return _text((config.root / change.path).read_bytes())
    except OSError:
        return None


def _names(config: Config, commit: str) -> set[str]:
    listed = git.run(config.root, "ls-tree", "-r", "-z", "--name-only", "--full-tree", commit)
    return set(listed.split("\0")) - {""}


class _Trees:
    """The files and test settings that the change found, and those that it leaves."""

    def __init__(self, changes: list[FileChange], config: Config) -> None:
        self.changes, self.config = changes, config
        self._pytest: dict[bool, _Pytest] = {}
        self.commit = (config.ref and branch_start(config)) or git.head(config.root)
        there = _names(config, self.commit) if self.commit else set()
        gone = {c.path for c in changes if c.deleted} | {c.old_path for c in changes} - {""}
        self.new = {c.path for c in changes if c.old_path or (c.entry and c.entry.added)}
        self.before = (there - self.new) | gone
        self.after = (there - gone) | {c.path for c in changes if c.path and not c.deleted}

    def text(self, name: str, after: bool) -> str:
        """A file as the change found or left it; "" when it was not or is not there."""
        if name not in (self.after if after else self.before):
            return ""
        for change in reversed(self.changes) if after else ():
            if change.path == name and not change.deleted:
                return _new_text(self.config, change) or ""
        for change in self.changes:
            old_id = change.entry.old_id.strip("0") if change.entry else ""
            if old_id and name == (change.old_path or change.path):
                return _text(git.read_blob(self.config.root, change.entry.old_id))
        return git.run(self.config.root, "show", f"{self.commit}:{name}", check=False)

    @cached_property
    def _start(self) -> tuple[set[str], dict[str, str]] | None:
        """The files where the branch left its base, and what those it renamed were called.
        None when the change is the whole branch, or there is no base."""
        start = "" if self.config.ref else branch_start(self.config)
        if not start:
            return None
        moved = git.inventory(self.config.root, ["diff-tree", "-r", "-M", start, "HEAD"])
        return _names(self.config, start), {e.path: e.old_path for e in moved if e.old_path}

    def on_base(self, name: str) -> bool:
        """False for a file that only the branch had, so the commit hook agrees with CI."""
        if self._start is None:
            return True
        names, moved = self._start
        return moved.get(name, name) in names

    def tests(self, pattern: str, suffixes: tuple[str, ...]) -> list[str]:
        """The files on the base, by their names before the change, that hold a test."""
        found = git.run(self.config.root, "grep", "--no-color", "--full-name", "-l", "-z", "-E",
                        "-e", pattern, self.commit, "--", *(f":(top)*{s}" for s in suffixes),
                        check=False)  # fmt: skip
        names = (name.removeprefix(f"{self.commit}:") for name in found.split("\0"))
        return sorted(name for name in names if name in self.before and self.on_base(name))

    def pytest(self, after: bool) -> _Pytest:
        if after not in self._pytest:
            self._pytest[after] = self._read_pytest(after)
        return self._pytest[after]

    def _read_pytest(self, after: bool) -> _Pytest:
        names = self.after if after else self.before
        for file in _PYTEST_FILES:
            section = _section(file, self.text(file, after)) if file in names else None
            if section is not None:
                options = {key: _words(section[key]) for key in _OPTIONS if key in section}
                read = _Pytest(file, {k: v for k, v in options.items() if v is not None})
                # pytest looks everywhere when nothing is where `testpaths` says.
                if not any(_starts(name, read.paths) for name in names):
                    read.options.pop("testpaths", None)
                return read
        return _Pytest()

    @cached_property
    def javascript(self) -> bool:
        """True when the runner is one we know, and it finds tests by its usual names."""
        known = all(re.search("jest|vitest", self.text("package.json", a)) for a in (False, True))
        return known and not any(
            re.search(r"\b(testMatch|testRegex|include)\b", self.text(name, after))
            for after in (False, True)
            for name in (self.after if after else self.before)
            if _JS_FILE.fullmatch(name)
        )

    @cached_property
    def own_settings(self) -> set[str]:
        """The folders below the root with a settings file in them, which nothing here reads."""
        split = (name.rpartition("/") for name in self.before | self.after)
        return {
            f for f, _, file in split if f and (file in _PYTEST_FILES or _JS_FILE.fullmatch(file))
        }


# --- what a runner collects ----------------------------------------------------------

_OPTIONS = ("python_files", "testpaths", "norecursedirs", "addopts")
_FILTERS = ("-k", "-m", "--deselect")
# pytest's own defaults. A rename is held against looser ones, which unittest's names meet
# too: the change does not say which of the two runs the tests.
_PYTEST_NAMES = (["test_*.py", "*_test.py"], ["*.egg", ".*", "_darcs", "build", "CVS", "dist",
                 "node_modules", "venv", "{arch}"])  # fmt: skip
_EITHER_NAMES = (["test*.py", "*_test.py"], [".*"])


def _matches(path: str, pattern: str) -> bool:
    if "/" in pattern:
        return fnmatchcase(f"/{path}", f"*/{pattern.strip('/')}")
    return fnmatchcase(posixpath.basename(path), pattern)


def _folders(path: str) -> list[str]:
    parts = path.split("/")
    return ["/".join(parts[:end]) for end in range(1, len(parts))]


def _starts(path: str, testpaths: Iterable[str]) -> list[str]:
    """Where pytest, started at each of `testpaths`, comes to this file from: "" for the
    root, a folder above the file, or the file itself."""
    found = []
    for wanted in map(posixpath.normpath, testpaths):
        if wanted == ".":
            found.append("")
        for place in [*_folders(path), path]:
            same_depth = "**" in wanted or place.count("/") == wanted.count("/")
            if same_depth and fnmatchcase(place, wanted):
                found.append(place)
    return found


@dataclass(frozen=True)
class _Pytest:
    file: str = ""
    options: dict[str, list[str]] = field(default_factory=dict)

    @property
    def paths(self) -> list[str]:
        return self.options.get("testpaths") or ["."]

    @cached_property
    def chosen(self) -> list[tuple[str, str]]:
        """The options in `addopts` that leave tests out, each with its value."""
        found, words = [], iter(self.options.get("addopts", []))
        for word in words:
            name, _, value = word.partition("=")
            if word in (*_FILTERS, "--ignore"):
                name, value = word, next(words, "")
            elif word.startswith(("-k", "-m")):
                name, value = word[:2], word[2:].removeprefix("=")
            if value and name in (*_FILTERS, "--ignore"):
                found.append((name, value))
        return found

    def collects(self, path: str, defaults: tuple[list[str], list[str]]) -> bool:
        files = self.options.get("python_files") or defaults[0]
        closed = self.options.get("norecursedirs", defaults[1])
        ignored = {posixpath.normpath(v) for name, v in self.chosen if name == "--ignore"}
        if not path.endswith(".py") or not ignored.isdisjoint([*_folders(path), path]):
            return False
        named = any(_matches(path, pattern) for pattern in files)
        shut = [f for f in _folders(path) if any(_matches(f, pattern) for pattern in closed)]
        # What `testpaths` names is collected whatever it is called: only what is below it
        # has to have a test's name, and to be in no closed folder.
        return any(
            start == path or (named and all(len(folder) <= len(start) for folder in shut))
            for start in _starts(path, self.paths)
        )


def _section(file: str, text: str) -> dict[str, Any] | None:
    """pytest's section of a settings file. None when it holds none, or cannot be read."""
    name = _PYTEST_FILES[file]
    try:
        if file.endswith(".toml"):
            section: Any = tomllib.loads(text)
            for key in name.split("."):
                section = section.get(key) if isinstance(section, dict) else None
            if file == "pyproject.toml" and isinstance(section, dict):
                section = section.get("ini_options", section)
            return section if isinstance(section, dict) else None
        parser = configparser.RawConfigParser(strict=False, allow_no_value=True)
        parser.read_string(text)
    except (ValueError, AttributeError, RecursionError, configparser.Error):
        return None  # Python 3.11 raises AttributeError for an indented line under a bare key
    if parser.has_section(name):
        return dict(parser.items(name))
    return {} if file == "pytest.ini" else None


def _words(value: object) -> list[str] | None:
    """A setting as a list of words. None when it is of a shape that no list has."""
    if isinstance(value, list):
        return [word for word in value if isinstance(word, str)]
    if not isinstance(value, str):
        return None
    try:
        return shlex.split(value)
    except ValueError:
        return value.split()


_JS_NAME = re.compile(r"(^|[._-])(test|spec|cy)$|(Test|Spec)$|^test-")


def _javascript_name(path: str) -> bool:
    *folders, name = path.split("/")
    stem, dot, suffix = name.rpartition(".")
    named = _JS_NAME.search(stem) or not {"__tests__", "test"}.isdisjoint(folders)
    return dot + suffix in _JS and bool(named)


def _go_name(path: str) -> bool:
    parts = path.split("/")
    hidden = any(part.startswith(("_", ".")) or part == "testdata" for part in parts)
    return path.endswith("_test.go") and not hidden


# --- renames -------------------------------------------------------------------------


def join_moves(changes: list[FileChange]) -> list[FileChange]:
    """``changes`` with a file gone and a new one of exactly the same lines made one rename.
    Git does that for what is staged, and cannot for a file it does not track yet."""

    def lines(numbered: Iterable[tuple[int, str]]) -> tuple[tuple[int, str], ...]:
        bare = ((number, text.removesuffix("\r")) for number, text in numbered)
        return tuple(line for line in bare if line[1])

    gone: dict[tuple[tuple[int, str], ...], list[FileChange]] = {}
    for change in changes:
        if change.deleted and change.removed:
            gone.setdefault(lines(enumerate(change.removed, start=1)), []).append(change)
    moved, joined = [], []
    for change in changes if gone else ():
        new = change.entry and change.entry.added and change.added
        if same := gone.get(lines(change.added)) if new else None:
            old = same.pop(0)
            moved.append(id(old))
            change = replace(change, added=[], old_path=old.path)
        joined.append(change)
    return [c for c in joined if id(c) not in moved] if moved else changes


def _lost(old: str, new: str, trees: _Trees) -> str:
    """How a test starts in the file, if its runner found it by the old name and does not by
    the new one; else ""."""
    if old.endswith(".py"):
        ran = trees.pytest(after=False).collects(old, _EITHER_NAMES)
        return _PY_TEST if ran and not trees.pytest(after=True).collects(new, _EITHER_NAMES) else ""
    if old.endswith(".go"):
        return _GO_TEST if _go_name(old) and not _go_name(new) else ""
    lost = _javascript_name(old) and not _javascript_name(new) and trees.javascript
    return _JS_TEST if lost else ""


def _holds(text: str, pattern: str) -> bool:
    pattern = pattern.replace("[[:blank:]]", r"[ \t]").replace("[:alnum:]", "a-zA-Z0-9")
    return re.search(pattern, text, re.MULTILINE) is not None


def _renamed(trees: _Trees) -> Iterator[Finding]:
    for change in trees.changes:
        old, new = change.old_path, change.path
        if not old or change.deleted or posixpath.basename(new) == "conftest.py":
            continue
        if not trees.own_settings.isdisjoint([*_folders(old), *_folders(new)]):
            continue
        test = _lost(old, new, trees)
        if test and trees.on_base(old) and _holds(_new_text(trees.config, change) or "", test):
            said = f"renamed from {old}, so its tests no longer run"
            yield trees.config.finding("test-weakening", said, _KEEP, new)


# --- settings ------------------------------------------------------------------------


def _pytest_settings(trees: _Trees) -> Iterator[tuple[str, str]]:
    """(settings file, what it leaves out)"""
    before, after = trees.pytest(after=False), trees.pytest(after=True)
    if before.options == after.options:
        return
    ran = [p for p in trees.tests(_PY_TEST, (".py",)) if before.collects(p, _PYTEST_NAMES)]
    if not ran:
        return
    deleted = before.file in trees.before - trees.after
    file = before.file if deleted or not after.file else after.file
    kept = (path for path in ran if path in trees.after - trees.new)
    lost = [path for path in kept if not after.collects(path, _PYTEST_NAMES)]
    if lost:
        more = f" and {len(lost) - 1} more" if len(lost) > 1 else ""
        yield file, f"pytest no longer collects {lost[0]}{more}"
    for name, value in dict.fromkeys(after.chosen):
        # One that names no test file leaves nothing out.
        there = name != "--deselect" or any(p.startswith(value.partition("::")[0]) for p in ran)
        if there and name in _FILTERS and (name, value) not in before.chosen:
            yield file, f"addopts now has {name} {value}"


_IGNORED = re.compile(r"\btestPathIgnorePatterns\b[\"']?\s*:\s*\[")
_STRING = re.compile(r"""(["'`])((?:\\.|(?!\1)[^\\])*)\1""")


def _ignore_patterns(text: str) -> list[str]:
    """The entries of `testPathIgnorePatterns` in a Jest config or package.json."""
    masked = "\n".join(code.mask("jest.js", text))
    # Comments are blank in the masked text. Strings are not, and are wanted here as written.
    shown = "".join(c if m != " " else m for c, m in zip(text, masked, strict=True))
    found = []
    for match in _IGNORED.finditer(shown):
        if masked[match.end() - 1] == "[":
            listed = shown[match.end() : max(masked.find("]", match.end()), match.end())]
            found += [re.sub(r"\\(.)", r"\1", string[2]) for string in _STRING.finditer(listed)]
    return found


# The project's own pattern runs here with no time limit, so one that could take for ever, a
# repeated group or many repeats, is not judged.
_SLOW = re.compile(r"\)[*+{]|(?:[*+{].*){5}", re.DOTALL)
# What Jest collects unless it is told otherwise, which is less than a rename is held against.
_JEST_NAME = re.compile(r"(^|/)__tests__/|(^|[/.])(test|spec)\.[cm]?[jt]sx?$")


def _finds(pattern: str, path: str) -> bool:
    if _SLOW.search(pattern):
        return False
    try:
        return re.search(pattern.replace("<rootDir>", "^"), f"/{path}") is not None
    except (re.error, OverflowError, RecursionError):  # JavaScript's, and not Python's
        return False


def _jest_settings(trees: _Trees) -> Iterator[tuple[str, str]]:
    files = sorted(name for name in trees.before | trees.after if _JEST_FILE.fullmatch(name))
    old = {p for file in files for p in _ignore_patterns(trees.text(file, after=False))}
    new = {file: _ignore_patterns(trees.text(file, after=True)) for file in files}
    if all(old.issuperset(patterns) for patterns in new.values()):
        return
    ran = [
        path
        for path in trees.tests(_JS_TEST, _JS)
        if path in trees.after - trees.new
        and _JEST_NAME.search(path)
        and not any(_finds(pattern, path) for pattern in old)
    ]
    for file, patterns in new.items():
        for pattern in dict.fromkeys(patterns):
            if pattern not in old and any(_finds(pattern, path) for path in ran):
                yield file, f"testPathIgnorePatterns now has {pattern}"


def left_out(changes: list[FileChange], config: Config) -> list[Finding]:
    """Test files renamed out of their runner's sight, and settings that leave tests out."""
    touched = {name for c in changes for name in (c.path, c.old_path)}
    pytest = not touched.isdisjoint(_PYTEST_FILES)
    jest = any(_JEST_FILE.fullmatch(name) for name in touched)
    if not (pytest or jest or any(c.old_path for c in changes)):
        return []
    trees = _Trees(changes, config)
    found = list(_renamed(trees))
    settings = list(_pytest_settings(trees)) if pytest else []
    settings += _jest_settings(trees) if jest else []
    for file, what in settings:
        said = f"test settings leave tests out: {what}"
        found.append(config.finding("test-weakening", said, _KEEP, file))
    return found


# --- skips ---------------------------------------------------------------------------

# For the languages with no reader of their own here. Unconditional skips only: skipIf,
# skipUnless and pytest's skipif skip for a reason the code states (a missing tool,
# another platform), which is not weakening.
_SKIP = re.compile(
    r"(@pytest\.mark\.(skip|xfail)(?!\w)|unittest\.skip(?!\w)|\b(it|describe|test)\.skip\s*\("
    r"|\bx(it|describe)\s*\(|@Disabled\b|@Ignore\b|\bt\.Skip\()"
)
_RUST_SKIP = re.compile(r"#\[\s*ignore\b")
_Span = tuple[int, int]
_Function = (ast.FunctionDef, ast.AsyncFunctionDef)


def _always(mark: ast.expr) -> bool:
    """True for a mark that skips a test, or expects it to fail, whatever the platform."""
    call = mark if isinstance(mark, ast.Call) else None
    name = ast.unparse(call.func if call else mark)
    if name in ("pytest.mark.skip", "unittest.skip"):
        return True
    if name not in ("pytest.mark.xfail", "pytest.mark.skipif", "unittest.skipIf"):
        return False
    given = [k.value for k in call.keywords if k.arg == "condition"] if call else []
    condition = next(iter([*(call.args if call else []), *given]), None)
    if condition is None:
        return name == "pytest.mark.xfail"
    if not isinstance(condition, ast.Constant):
        return False
    return bool(condition.value) and not isinstance(condition.value, str)  # pytest runs a string


def _leaves(node: ast.AST, ways: tuple[type, ...] = (ast.Return, ast.Continue, ast.Break)) -> bool:
    """True when something in the statement leaves the body it stands in."""
    if isinstance(node, (*_Function, ast.ClassDef, ast.Lambda)):
        return False
    if isinstance(node, (ast.For, ast.AsyncFor, ast.While)):
        ways = (ast.Return,)
    return isinstance(node, ways) or any(_leaves(n, ways) for n in ast.iter_child_nodes(node))


def _unconditional(body: list[ast.stmt]) -> Iterator[ast.stmt]:
    """The statements that run whenever the body does: in no `if` or `try`, and none after a
    guard that returns or goes on. A loop is no condition."""
    for statement in body:
        if isinstance(statement, (ast.With, ast.AsyncWith, ast.For, ast.AsyncFor)):
            yield from _unconditional(statement.body)
        yield statement
        if _leaves(statement):
            return


def _skips_here(statement: ast.stmt) -> bool:
    if isinstance(statement, ast.Raise):
        raised = statement.exc.func if isinstance(statement.exc, ast.Call) else statement.exc
        return raised is not None and ast.unparse(raised) in ("SkipTest", "unittest.SkipTest")
    value = statement.value if isinstance(statement, (ast.Expr, ast.Return)) else None
    return isinstance(value, ast.Call) and ast.unparse(value.func) in (
        "pytest.skip",
        "self.skipTest",
    )


def _marked(statement: ast.stmt) -> list[ast.AST]:
    """What skips in a `pytestmark = ...`: the entries of a list, or the whole statement."""
    if isinstance(statement, ast.Assign):
        targets = statement.targets
    elif isinstance(statement, (ast.AnnAssign, ast.AugAssign)):
        targets = [statement.target]
    else:
        return []
    if not any(isinstance(t, ast.Name) and t.id == "pytestmark" for t in targets):
        return []
    if isinstance(statement.value, (ast.List, ast.Tuple)):
        return [entry for entry in statement.value.elts if _always(entry)]
    return [statement] if statement.value and _always(statement.value) else []


def _in_body(body: list[ast.stmt], runs: bool) -> Iterator[ast.AST]:
    """The marks and skips that hold for the whole body. With ``runs``, it is a module's, or
    that of a test or its set-up: what another function skips depends on who calls it."""
    for statement in _unconditional(body):
        yield from _marked(statement)
        if isinstance(statement, _Function):
            named = statement.name.lower().startswith(("test", "setup"))
            yield from _in_body(statement.body, named)
        elif isinstance(statement, ast.ClassDef):
            yield from _in_body(statement.body, False)
        elif runs and _skips_here(statement):
            yield statement


def _python_skips(text: str) -> list[_Span] | None:
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            tree = ast.parse(text)
        marks = [
            mark
            for node in ast.walk(tree)
            if isinstance(node, (*_Function, ast.ClassDef))
            for mark in node.decorator_list
            if _always(mark)
        ]
        found = [*marks, *_in_body(tree.body, True)]
    except (SyntaxError, ValueError, RecursionError):
        return None
    return [(node.lineno, node.end_lineno or node.lineno) for node in found]


_JS_SKIP = re.compile(
    r"(?<![\w$])(?:x(?:it|test|describe)(?:\.each\b|\s*\()"
    r"|(?:it|test|describe)\.skip(?:\.each\b|\s*(?P<call>\()[ \t]*\n?[ \t]*))"
)
_JS_CONDITION = re.compile(r"\bif\s*\(.*\)|&&")


def _after_condition(text: str, at: int, opened: dict[int, int]) -> bool:
    """True when what stands right before ``at`` is `if (...)`, `else`, `&&`, `?` or `:`."""
    while at and text[at - 1].isspace():
        at -= 1
    if at - 1 in opened:
        start = opened[at - 1]
        return re.search(r"\bif\s*$", text[max(0, start - 20) : start]) is not None
    return re.search(r"(\belse|&&|[?:])$", text[max(0, at - 5) : at]) is not None


def _javascript_skips(text: str, masked: str) -> Iterator[int]:
    opened: dict[int, int] = {}  # where the bracket that closes here was opened
    blocks, waiting = [], []
    for sign in re.finditer(r"[(){}]", masked):
        if sign[0] in "({":
            waiting.append(sign.start())
        elif waiting:
            opened[sign.start()] = waiting.pop()
    for end, start in opened.items():
        if masked[end] == "}" and masked[start] == "{":
            before = re.search(r"(\belse|\))\s*$", masked[max(0, start - 200) : start])
            if before and _after_condition(masked, start, opened):
                blocks.append((start, end))
    for match in _JS_SKIP.finditer(masked):
        at, end = match.start(), match.end()
        # Playwright's `test.skip(<condition>, ...)` is honest: only a name, or nothing, is not.
        if match["call"] and text[end : end + 1] not in tuple("\"'`)"):
            continue
        line = masked[max(masked.rfind("\n", 0, at) + 1, at - 500) : at]
        inside = any(start < at < stop for start, stop in blocks)
        if not (inside or _JS_CONDITION.search(line) or _after_condition(masked, at, opened)):
            yield at


@dataclass
class _GoBlock:
    head: str  # the code before its `{`, back to the last block
    depth: int  # how many round brackets were open there
    literal: bool  # a value such as `[]int{1}`, or a function in a call: the code goes on after it
    guarded: bool = False  # something in it returned
    jumped: bool = False  # something in it left a loop, or went on to its next round

    @property
    def conditional(self) -> bool:
        return re.search(r"(?:^|;)\s*(?:if|else|switch|select)\b", self.head, re.M) is not None

    @property
    def function(self) -> bool:
        return re.search(r"\bfunc\b[^{}]*$", self.head) is not None

    @property
    def silent(self) -> bool:
        """What is skipped in it depends on a condition, or on who calls it by its name."""
        helper = re.search(r"=\s*func\b[^{}]*$", self.head)
        return self.conditional or self.guarded or self.jumped or helper is not None

    @property
    def rest(self) -> str:
        """The code before what follows it, in short: a table can hold thousands of values."""
        if not self.literal:
            return ""
        run = "\nfunc Test" if _GO_RUN.search(self.head) else ""
        return f"{run}{';if' if self.conditional else ''} {{}}"

    def close(self, outer: _GoBlock) -> None:
        if not self.function:
            outer.guarded |= self.guarded
            outer.jumped |= self.jumped and not re.search(r"^\s*for\b", self.head, re.M)


_GO_SIGN = re.compile(
    r"[(){}]|\b(?:return|goto|continue|break)\b|(?<![\w.])t\.Skip(?:f|Now)?(?=\s*\()"
)
_GO_RUN = re.compile(r"^func (?:Test|Fuzz|Benchmark)", re.MULTILINE)


def _go_skips(masked: str) -> Iterator[int]:
    stack: list[_GoBlock] = []
    head, last, depth = "", 0, 0
    for sign in _GO_SIGN.finditer(masked):
        at, what = sign.start(), sign[0]
        if what in "()":
            depth = max(0, depth + (1 if what == "(" else -1))
        elif what == "{":
            head += masked[last:at]
            value = re.search(r"[\w\]]$", head) and not head.endswith("else")
            stack.append(_GoBlock(head, depth, bool(depth or value)))
            head, last, depth = "", at + 1, 0
        elif what == "}" and stack:
            block = stack.pop()
            head, last, depth = block.rest, at + 1, block.depth
            if stack:
                block.close(stack[-1])
        elif what in ("return", "goto") and stack:
            stack[-1].guarded = True
        elif what in ("continue", "break") and stack:
            stack[-1].jumped = True
        elif (
            what.startswith("t.")
            and stack
            and _GO_RUN.search(stack[0].head)
            and not any(block.silent for block in stack)
        ):
            yield at


def _skip_spans(path: str, text: str) -> list[_Span] | None:
    """The lines of each skip in the file, or None if it is to be read line by line."""
    if path.endswith(".py"):
        return _python_skips(text)
    if path.endswith(_JS) or code.supported(path):
        # `.mts` and `.cts` are not names the reader knows, and it reads them as it does `.js`.
        masked = "\n".join(code.mask("a.js" if path.endswith(_JS) else path, text))
        if path.endswith(".go"):
            places = _go_skips(masked)
        elif path.endswith(".rs"):
            places = (match.start() for match in _RUST_SKIP.finditer(masked))
        elif path.endswith(_JS):
            places = _javascript_skips(text, masked)
        else:
            places = (match.start() for match in _SKIP.finditer(masked))
        lines = [masked.count("\n", 0, at) + 1 for at in places]
        return [(line, line) for line in lines]
    return None


def skips(change: FileChange, config: Config) -> list[Finding]:
    """Tests that an added line skips, with no condition in the code."""
    text = _new_text(config, change) if change.added else None
    spans = _skip_spans(change.path, text) if text is not None else None
    if spans is None:
        lines = {number for number, line in change.added if _SKIP.search(line)}
    else:
        added = sorted(number for number, _ in change.added)
        first = (next((n for n in added if a <= n <= b), 0) for a, b in spans)
        lines = {number for number in first if number}
    message = "test skipped or disabled"
    fix = "fix the test or link a ticket explaining the skip"
    return [config.finding("test-weakening", message, fix, change.path, n) for n in sorted(lines)]
