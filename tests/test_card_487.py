"""The card for issue #487 (work/487/card.md), as tests. Each marked test fails today; the marks
come off in the pull request that builds it.

`clerk mutate` and the loop's tools run as their own process, on small Python projects that are not
Clerk. Their tests are run by a script that stands in for pytest. The three tests without a mark
pass today: they hold what #476 built and no test held.

What none shows: real pytest, or a real editable install. The card says how those were tried.
"""

import contextlib
import json
import os
import re
import subprocess
import sys
import time
import unittest
from dataclasses import replace
from pathlib import Path
from unittest import mock

from tools.loop import evidence, evidence_compare, evidence_steps, project

from tests import test_card_452 as earlier
from tests import test_card_476 as before

ROOT = Path(__file__).resolve().parents[1]
PYTHON = Path(sys.executable).as_posix()

# The fixed words on the card. A test reads no others.
NOT_JUDGED, COULD_NOT = "not judged", "could not judge"
CODE_LINE = 'code = ["src/<package>", "tests"]'

DOUBLE = "def double(n):\n    return n * 2\n"
HALF = "def half(n):\n    return n / 2 + 0\n"
STRONG = "from widgets import double\n\ndef test_double():\n    assert double(3) == 6\n"
WEAK = "from widgets import double\n\ndef test_double():\n    assert double(3)\n"
# Runs `def test_*()` of the files it is given, or of all, and speaks as pytest does. `FIRST`
# stands for the folder that an editable install puts in the way of the copy's own code.
RUNNER = """\
import importlib.util, pathlib, sys
sys.path[:0] = FIRST
good = 0
for file in sys.argv[1:] or sorted(map(str, pathlib.Path("tests").rglob("test_*.py"))):
    spec = importlib.util.spec_from_file_location(pathlib.Path(file).stem, file)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    for name in [name for name in vars(module) if name.startswith("test")]:
        getattr(module, name)()
        good += 1
print(good, "passed")
"""
# A quick suite, on any machine: its first run ends in the same second as the time of the file
# that it compiled, so that the next change to that file falls into this second as well.
QUICK = """\
import os, pathlib, sys, time
mark, file = pathlib.Path(MARK), "src/widgets/__init__.py"
soon = int(time.time()) + 2
if not mark.exists():
    os.utime(file, (soon, soon))
"""
QUICK_END = """\
if not mark.exists():
    mark.write_text("ran")
    time.sleep(max(0, soon + 0.05 - time.time()))
"""
# A build step that copies the code and gives each file the same time, as some do so that two builds
# are alike. The time of the file that was changed then never reaches Python.
COPIED = """\
import os, pathlib, shutil
shutil.copytree("src", "build", dirs_exist_ok=True)
for file in pathlib.Path("build").rglob("*.py"):
    os.utime(file, (10**9, 10**9))
"""


@earlier.posix_only
class Card487(earlier.Tools):
    save = before.Card476.save
    fill_in = before.Card476.fill_in
    theirs = before.Card476.theirs
    step = before.Card476.step
    pull = before.Card476.pull

    def branch(self, files: dict[str, str]) -> Path:
        """A checkout whose branch adds these files. Main holds a package and a test for it."""
        folder = self.new_folder()
        earlier.git(folder, "init", "-q", "-b", "main")
        earlier.git(folder, "remote", "add", "origin", "https://github.com/acme/widgets")
        self.save(folder, {
            ".gitignore": "__pycache__/\n*.egg-info/\n",
            "src/widgets/__init__.py": "",
            "tests/test_main.py": "import widgets\n\ndef test_main():\n    assert widgets\n",
        })  # fmt: skip
        earlier.git(folder, "update-ref", "refs/remotes/origin/main", "HEAD")
        self.save(folder, files)
        return folder

    def runner(self, first: str = "", quick: bool = False, copied: bool = False) -> str:
        """The command that runs the project's tests."""
        folder = self.new_folder()
        text = RUNNER.replace("FIRST", repr([first] if first else []))
        if copied:
            text = COPIED + text
        if quick:
            text = QUICK.replace("MARK", repr(str(folder / "ran"))) + text + QUICK_END
        (folder / "run.py").write_text(text, encoding="utf-8")
        # A test may start a Python that keeps bytecode, whatever Clerk set for its own run.
        clean = "env -u PYTHONDONTWRITEBYTECODE "
        return f'{clean if quick else ""}"{PYTHON}" "{(folder / "run.py").as_posix()}"'

    def mutate(self, checkout: Path, command: str, severity: str = "warn") -> tuple[int, str]:
        """`clerk mutate` by itself, with this test command."""
        config = f"[mutation]\ntest_command = {json.dumps(command)}\n"
        config += f'[checks]\nmutation = "{severity}"\n'
        (checkout / ".clerk").mkdir(exist_ok=True)
        (checkout / ".clerk/config.toml").write_text(config, encoding="utf-8")
        words = [sys.executable, "-m", "clerk_of_works", "mutate", "--base", "origin/main"]
        env = {k: v for k, v in os.environ.items() if k != "PYTHONDONTWRITEBYTECODE"}
        done = subprocess.run(words, cwd=checkout, env=env, capture_output=True,
                              encoding="utf-8", timeout=120)  # fmt: skip
        return done.returncode, done.stdout + done.stderr

    def loop(self, command: str) -> Path:
        """The loop's tools, with the settings of a project that has a `src` folder."""
        steps = {"lint": before.says("clean"), "check-branch": before.says("ok"),
                 "coverage": "none"}  # fmt: skip
        tests = {"runner": "own", "all": command, "some": command, "count": r"(\d+) passed",
                 "files": ["tests/**/test_*.py"], "beside": ["tests/**"],
                 "uncounted": ["tests/**"], "code": ["src/widgets", "tests"]}  # fmt: skip
        return self.theirs({"steps": steps, "tests": tests})

    @unittest.expectedFailure
    def test_n1_a_quick_suite_runs_the_changed_code_and_not_kept_bytecode(self):
        files = {"src/widgets/__init__.py": DOUBLE, "tests/test_two.py": STRONG}
        checkout = self.branch(files)
        _, said = self.mutate(checkout, self.runner(quick=True))
        self.assertIn("1 selected, 1 tested (1 killed)", said, "N1: `* 2` to `/ 2` fails the test")
        _, said = self.mutate(checkout, self.runner(first="build", copied=True))
        self.assertIn("1 selected, 1 tested (1 killed)", said, "N1: nor when a build copies it")

    @unittest.expectedFailure
    def test_n2_a_weak_test_is_named_after_a_strong_one_in_the_same_file(self):
        """Both changes leave the file the same size, and the tests pass if it cannot load."""
        code = "def one(n):\n    return n + 1\n\n\ndef two(n):\n    return n + 2\n"
        tests = "try:\n    import widgets\nexcept Exception:\n    widgets = None\n\n"
        tests += "def test_one():\n    assert not widgets or widgets.one(1) == 2\n\n"
        tests += "def test_two():\n    assert not widgets or widgets.two(1) is not None\n"
        files = {"src/widgets/__init__.py": code, "tests/test_two.py": tests}
        files["tests/test_main.py"] = "def test_main():\n    pass\n"
        checkout = self.branch(files)
        _, said = self.mutate(checkout, self.runner(quick=True))
        self.assertIn("2 selected, 2 tested (1 killed, 1 survived)", said, "N2: one of each")
        self.assertRegex(said, r"src/widgets/__init__\.py:6 .*tests still pass when", "N2: which")

    @unittest.expectedFailure
    def test_n1_tests_that_run_an_installed_copy_judge_nothing(self):
        files = {"src/widgets/__init__.py": DOUBLE, "tests/test_two.py": STRONG}
        checkout = self.branch(files)
        code, said = self.mutate(checkout, self.runner(first=str(checkout / "src")))
        self.assertIn(f"1 {NOT_JUDGED}", said, "N1: the count")
        self.assertIn(COULD_NOT, said, "N1: the finding")
        self.assertIn("src/widgets/__init__.py", said, "N1: which file")
        self.assertNotIn("survived", said, "N1: no test saw it")
        self.assertNotIn("tests still pass when", said, "N1: no test saw it")
        self.assertNotIn("every mutant was caught", said, "N1: nor is it a pass")
        self.assertEqual(0, code, "N1: a warning, as a mutant that is not noticed")
        code, said = self.mutate(checkout, self.runner(first=str(checkout / "src")), "block")
        self.assertEqual(1, code, f"N2: it blocks where such a mutant does. {said}")

    @unittest.expectedFailure
    def test_n1_each_file_is_judged_by_itself_and_a_weak_test_is_still_named(self):
        two = "def one(n):\n    return n + 1\n\n\ndef two(n):\n    return n + 2\n"
        checkout = self.branch({
            "src/widgets/__init__.py": DOUBLE,
            "src/widgets/alone.py": two,
            "tests/test_two.py": WEAK,
        })  # fmt: skip
        _, said = self.mutate(checkout, self.runner())
        self.assertIn("3 selected, 1 tested (1 survived)", said, "N2: the weak test")
        self.assertRegex(said, r"src/widgets/__init__\.py:2 .*tests still pass when", "N2: named")
        self.assertIn(f"2 {NOT_JUDGED}", said, "N1: no test uses the other file")
        self.assertNotRegex(said, r"alone\.py.*tests still pass when", "N1: the other file")
        self.assertEqual(two, (checkout / "src/widgets/alone.py").read_text("utf-8"), "N3")
        strong = {"tests/test_two.py": STRONG, "src/widgets/alone.py": two}
        killed = self.branch({"src/widgets/__init__.py": DOUBLE} | strong)
        _, said = self.mutate(killed, self.runner())
        self.assertIn("3 selected, 1 tested (1 killed)", said, "N1: a kill speaks for one file")
        self.assertIn(f"2 {NOT_JUDGED}", said, "N1: and not for the other")
        self.assertNotIn("tests still pass when", said, "N1: the other file")
        status = subprocess.run(["git", "-C", str(checkout), "worktree", "list"],
                                capture_output=True, encoding="utf-8", check=True)  # fmt: skip
        self.assertEqual(1, len(status.stdout.splitlines()), "N3: nothing is left behind")

    @unittest.expectedFailure
    def test_n1_the_loops_step_says_what_it_could_not_judge(self):
        files = {"src/widgets/__init__.py": DOUBLE, "tests/test_two.py": STRONG}
        checkout = self.branch(files)
        tools = self.loop(self.runner(first=str(checkout / "src")))
        said = self.step(tools, checkout, "mutation")
        last = said.text.splitlines()[-1]
        self.assertIn(f"{COULD_NOT} 1", last, "N1: the result")
        self.assertIn("0 of 1 not noticed", last, "N1: none is called not noticed")
        self.assertNotIn("Not noticed by the changed test files", said.text, "N1: nor above it")
        self.assertEqual(0, said.exit, "Decision 1: it does not stop the loop")
        text = self.step(tools, checkout, "text", *before.BRIEF).text
        row = re.search(r"(?m)^\| mutation \|.*$", text)
        self.assertIn(COULD_NOT, row[0] if row else "", "N1: the pull request says so too")

    @unittest.expectedFailure
    def test_done_the_pages_say_what_to_put_in_code_and_what_not_judged_means(self):
        text = (ROOT / "tools/loop/settings.md").read_text(encoding="utf-8")
        for words in (CODE_LINE, "egg-info", COULD_NOT):
            self.assertIn(words, " ".join(text.split()), "Done 2: settings.md")
        text = (ROOT / "docs/reference/commands.md").read_text(encoding="utf-8")
        row = re.search(r"(?m)^\| `clerk mutate`.*$", text)
        self.assertIn(NOT_JUDGED, row[0], "Done 1: commands.md")

    @unittest.expectedFailure
    def test_done_a_task_that_cannot_be_split_is_refused_by_both_commands(self):
        checkout = self.branch({"src/widgets/__init__.py": DOUBLE, "tests/test_two.py": STRONG})
        tools = self.loop(self.runner())
        self.edit(tools, before.FILE, r"(?m)^\[commands\]$", '[commands]\ntask = "it \'s"')
        said = self.settings(tools, checkout)
        self.assertEqual(6, said.exit, "Done 5: project refuses it today")
        for words in (("steps",), ("size", "--checkout", str(checkout))):
            said = self.run_it(tools, "evidence", *words)
            self.assertEqual(2, said.exit, f"Done 5: evidence {words[0]}")
            self.assertIn("`task`", said.text, "Done 5: which one")

    def test_done_compare_reads_no_gate_that_the_project_does_not_have(self):
        """A control: it passes today, and no test held it."""
        gates = {"lint": "pass", "coverage": project.NONE}
        said = {"lint": "pass", "coverage": evidence.LEFT_OUT, "base": "pass"}
        here = evidence_compare.Measured(ROOT, "a" * 40, "b" * 40, gates, "0", "", said)
        true = "lint=pass coverage=none"
        for line, good in ((true, True), (f"{true} typo=pass", False), (f"{true} typo", False)):
            verdicts = evidence_compare._gates(line, here, None)
            self.assertEqual([good] * 2, [passed for _, passed in verdicts.values()], line)

    def held(self, settings: dict) -> project.Checks:
        """The settings as this process reads them, so that a coverage run sees it."""
        tools = self.fill_in(self.tools(earlier.theirs), settings)
        with mock.patch.object(project, "TOOLS", tools / "tools"):
            return project.checks()

    def soon(self) -> float:
        return time.monotonic() + 60

    def own(self, some: str = "") -> dict:
        run = self.runner(first="src")
        some = some or run
        tests = {"runner": "own", "all": run if some == "none" else some, "some": some,
                 "count": r"(\d+) passed",
                 "files": ["tests/**/test_*.py"], "beside": ["tests/**"],
                 "uncounted": ["tests/**"], "code": ["src/widgets", "tests"]}  # fmt: skip
        steps = {"lint": "true", "check-branch": "true", "coverage": "true"}
        return {"steps": steps, "tests": tests}

    def test_done_the_settings_are_read_here_as_they_are_apart(self):
        """A control, in this process: #476's tests ran these lines where coverage cannot see."""
        checks = self.held(self.own())
        first = ["test", "lint", "check-branch", "coverage", "base", "mutation"]
        self.assertEqual([*first, "size", "catches"], checks.names())
        self.assertFalse(checks.leaves_out("base"))
        self.assertTrue(self.held(self.own("none")).leaves_out("mutation"))
        for table, key, value, named in (
            ("tests", "runner", "jest", "runner"), ("tests", "all", "none", "all"),
            ("tests", "count", "(", "count"), ("tests", "count", "[0-9]", "count"),
            ("tests", "some", "it 's", "some"), ("tests", "runner", "unittest", "coverage"),
            ("steps", "check-branch", "none", "check-branch"), ("steps", "size", "x", "size"),
        ):  # fmt: skip
            settings = self.own()
            settings["steps"]["coverage"] = "none"
            settings[table][key] = value
            with self.subTest(key, value=value), self.assertRaises(project.Missing) as caught:
                self.held(settings)
            self.assertIn(f"`{named}`", str(caught.exception))

    def test_done_the_base_step_judges_each_file_by_running_it(self):
        """A control, in this process: #476's tests ran these lines where coverage cannot see."""
        old = "import widgets\nfrom more import ONE\n\ndef test_old():\n    assert ONE\n"
        path = "import sys\nsys.path.insert(0, 'tests')\n"
        files = {"src/widgets/__init__.py": DOUBLE, "tests/test_two.py": STRONG}
        checkout = self.branch(files | {"tests/test_old.py": path + old,
                                         "tests/more.py": "ONE = 1\n"})  # fmt: skip
        nothing = before.says("0 passed")
        for some, passed, words in (
            ("", True, "fails there: tests/test_two.py"),
            (nothing, False, COULD_NOT),
            (before.says("1 passed", 1), False, "does not pass in a fresh copy of the branch"),
        ):
            with self.subTest(words), contextlib.chdir(checkout):
                checks = self.held(self.own(some))
                with mock.patch.object(project, "checks", return_value=checks):
                    branch = replace(evidence.find_branch(checkout), deadline=self.soon())
                    done = evidence_steps.find("base")(branch)
                    ran = evidence_steps.find("test")(branch)
                self.assertEqual(passed, done.passed, done.output)
                self.assertIn(words, f"{done.why}\n{done.output}")
                self.assertNotIn("fails there: tests/test_old.py", done.output)
                self.assertEqual({"fails-on-main": "1"} if passed else {}, done.facts)
                self.assertEqual(passed, ran.passed, ran.output)


if __name__ == "__main__":
    unittest.main()
