"""What a change does, asked of git, which reads commits and never runs or checks out the change."""

import os
import re
import subprocess
from pathlib import Path
from typing import NamedTuple

from tools.main_check.settings import KNOWN, Settings, Trouble, matches

SECONDS = 120
# The kinds of change that a person decides on, in the order they are shown.
CHECKS, JUDGE = "what defines the checks", "the judge's own code"
TESTS, CLAIMS = "existing tests", "accepted findings"
HIDES = "comments that can hide a finding"
NO_LIST = "files on no list"
ORDINARY = "ordinary"  # no kind that a person decides on
# What such a comment holds: the scanner's in any letter case, Clerk's own exactly. In parts, so
# that this file holds neither.
SCANNERS, CLERKS = "no" + "sem", "clerk:" + "allow-secret"


class File(NamedTuple):
    how: str
    path: str
    old: str  # the blob on main to compare with, or nothing
    new: str  # the blob in the change, or nothing to read


class Change:
    def __init__(self, checkout: Path, main: str, commit: str) -> None:
        self._checkout = checkout
        self.main = main
        self.commit = commit

    def _git(self, *command: str, fine: tuple[int, ...] = (0,)) -> tuple[int, str]:
        env = os.environ | {"GIT_NO_REPLACE_OBJECTS": "1", "GIT_OPTIONAL_LOCKS": "0"}
        try:
            done = subprocess.run(
                ["git", "--no-pager", *command],
                cwd=self._checkout,
                env=env,
                capture_output=True,
                timeout=SECONDS,
            )
        except (OSError, subprocess.TimeoutExpired):
            raise Trouble(f"git {command[0]} did not run or finish") from None
        if done.returncode not in fine:
            raise Trouble(f"git {command[0]} failed: is the commit in the checkout?")
        return done.returncode, done.stdout.decode("utf-8", "backslashreplace")

    def holds_main(self) -> bool:
        return self.holds(self.commit, self.main)

    def holds(self, commit: str, part: str) -> bool:
        """Whether one commit has the other in its history."""
        code, _ = self._git("merge-base", "--is-ancestor", part, commit, fine=(0, 1))
        return code == 0

    def to_decide(self, settings: Settings) -> dict[str, list[str]]:
        """Each kind of change that needs a person, with its files or lines, quoted."""
        order = (CHECKS, JUDGE, TESTS, CLAIMS, HIDES, NO_LIST)
        found: dict[str, list[str]] = {kind: [] for kind in order}
        for file in self.files():
            how, path, *_ = file
            for kind in kinds(path, settings):
                if kind != ORDINARY and (kind, how) != (TESTS, "added"):
                    found[kind].append(f"{quoted(path)} ({how})")
            found[HIDES] += [f"{quoted(path)} {where}" for where in self._hiding(file)]
        for name in settings.claims:
            found[CLAIMS] += [f"{quoted(name)}: {quoted(line)}" for line in self._trailers(name)]
        return {kind: items for kind, items in found.items() if items}

    def base(self, commit: str) -> str:
        """The newest commit of main that this one holds."""
        return self._git("merge-base", self.main, commit)[1].strip()

    def files(self, old: str = "", new: str = "") -> list[File]:
        """What differs between main and the change, or between two other commits."""
        # No renames: a file that moves is one deleted and one added. The last option is against
        # a .gitmodules file, which can hide a submodule's change.
        options = ("-r", "-z", "--raw", "--no-abbrev", "--no-renames", "--ignore-submodules=none")
        _, out = self._git("diff-tree", *options, old or self.main, new or self.commit)
        words = out.split("\0")[:-1]
        files = []
        for facts, path in zip(words[::2], words[1::2], strict=True):
            was, now, old, new, letter = facts.removeprefix(":").split(" ")
            how = {"A": "added", "D": "deleted"}.get(letter, "changed")
            # A deleted file and a submodule hold no text. A file that was a link, or the other
            # way round, is all new, as git's own diff has it.
            text = now[:3] in ("100", "120")
            same = was[:3] == now[:3]
            files.append(File(how, path, old if same else "", new if text else ""))
        return files

    def paths(self) -> list[str]:
        """Every file of the commit."""
        _, out = self._git("ls-tree", "-r", "-z", "--name-only", "--full-tree", self.commit)
        return out.split("\0")[:-1]

    def text(self, commit: str, path: str) -> str | None:
        """The text of a card in a commit, or None when no such file is there."""
        _, out = self._git("ls-tree", "-z", "--full-tree", commit, "--", path)
        if not out:
            return None
        mode, _, blob = out.partition("\t")[0].split(" ")
        if not mode.startswith("100"):
            raise Trouble("a card is no ordinary file")
        return self._git("cat-file", "blob", blob)[1]

    def _hiding(self, file: File) -> list[str]:
        """Each comment that can hide a finding on a new line of this file: its line, and whose."""
        if not file.new or file.new == file.old:
            return []
        _, text = self._git("cat-file", "blob", file.new)
        lines = ["", *text.replace("\0", "").split("\n")]  # so that line 1 is lines[1]
        every = range(1, len(lines))
        new = self._new_lines(file) if file.old else set(every)
        whole = "\0" in text  # Clerk looks for secrets in all of such a file
        found = []
        for at in every:
            if SCANNERS in lines[at].casefold():
                if at in new:
                    found.append(f"line {at}, the scanner's")
                elif at + 1 in new and _counts_below(lines[at]):
                    found.append(f"line {at}, the scanner's, new code under it")
            if CLERKS in lines[at] and (whole or at in new):
                found.append(f"line {at}, Clerk's own")
        return found

    def _new_lines(self, file: File) -> set[int]:
        """The numbers of the lines that git calls new, asked with the options Clerk uses."""
        options = ("--no-color", "-U0", "--inter-hunk-context=0", "--text")
        options += ("--no-ext-diff", "--no-textconv")
        _, out = self._git("diff", *options, file.old, file.new, "--")
        # Only a hunk's header can start with @@: git puts a sign before each line of text.
        hunks = re.findall(r"(?m)^@@ -\S+ \+(\d+)(?:,(\d+))? @@", out)
        return {int(at) + n for at, count in hunks for n in range(int(count or 1))}

    def _trailers(self, name: str) -> list[str]:
        """The values of this trailer in the change's commits, as git and so Clerk reads them."""
        form = f"--format=%(trailers:key={name},valueonly,separator=%x0a)"
        _, out = self._git("log", "-z", form, f"{self.main}..{self.commit}")
        return [line for line in re.split(r"[\0\n]", out) if line.strip()]


def kinds(path: str, settings: Settings) -> list[str]:
    """Each kind that a file of this name is of, whatever a change does to it."""
    # A link or a submodule in the place of a protected folder has the folder's name alone.
    folder = f"{path}/"
    guarded = {CHECKS: settings.defining, JUDGE: settings.judge}
    found = [k for k, names in guarded.items() if matches(path, names) or matches(folder, names)]
    lists = {TESTS: settings.tests, ORDINARY: settings.ordinary}
    found += [kind for kind, names in lists.items() if matches(path, names)]
    if not found:
        found = [NO_LIST]
    usual = KNOWN["tests"]
    if TESTS not in found and (matches(path, usual) or matches(folder, usual)):
        found.append(TESTS)  # by its name alone, so it may be on no list as well
    return found


def _counts_below(line: str) -> bool:
    """Whether the scanner obeys its comment in this line for the next line too. It looks for
    letters in the line as written: folding would turn some signs into letters."""
    before = re.split(SCANNERS, line, maxsplit=1, flags=re.IGNORECASE)[0]
    return re.search("[A-Za-z0-9]", before) is None


def quoted(text: str) -> str:
    """Text from the change as one line of plain characters, in a code span it cannot end."""
    return "`" + text.encode("unicode_escape").decode("ascii").replace("`", "\\x60") + "`"
