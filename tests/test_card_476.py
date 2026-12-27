"""The card for issue #476 (work/476/card.md), as tests. Each marked test fails today; the marks
come off in the pull request that builds it.

Every command runs as its own process, from a copy of `tools/` in a folder of its own, on one of two
small projects that are not Clerk. One is Python, tested with pytest where the machine has it and
else with a stand-in that prints pytest's own words. The other holds shell scripts and no Python.
In the copy of the tools only settings files are changed.

What none shows: a whole loop on another project, or that a session does what a file says.
"""

import importlib.util
import json
import re
import subprocess
import sys
import tomllib
import unittest
from pathlib import Path

from tests import test_card_368 as cards
from tests import test_card_452 as earlier

ROOT = Path(__file__).resolve().parents[1]
until_built = unittest.expectedFailure

# The fixed words on the card. A test reads no others.
FILE = "tools/loop/project.toml"
LEFT_OUT, NOT_JUDGED = "left out", "could not judge"
OURS = ["lint", "check-branch", "evals", "coverage", "base", "mutation", "size", "catches"]
THEIRS = ["test", "lint", "check-branch", "types", "base", "mutation", "size", "catches"]
BRIEF = ("--issue", "5", "--pr", "377", "--round", "0", "--brief", "https://example.invalid/b")

PYTHON = Path(sys.executable).as_posix()
# Runs `def test_*()` of the files it is given, or of all, and speaks as pytest does.
PYTEST_LIKE = """\
import importlib.util, pathlib, sys
sys.path.insert(0, "")
sys.dont_write_bytecode = True
good = bad = 0
for file in sys.argv[1:] or sorted(map(str, pathlib.Path("tests").rglob("test_*.py"))):
    sys.path.insert(0, str(pathlib.Path(file).parent))
    try:
        spec = importlib.util.spec_from_file_location(pathlib.Path(file).stem, file)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    except Exception:
        bad += 1
        continue
    for name in [name for name in vars(module) if name.startswith("test")]:
        try:
            getattr(module, name)()
            good += 1
        except Exception:
            bad += 1
print(f"{bad} failed, {good} passed in 0.01s" if bad else f"{good} passed in 0.01s")
sys.exit(1 if bad else 0 if good else 5)
"""
RUN_SH = """\
n=0
[ $# -gt 0 ] || set -- $(ls check/*.check.sh)
for file; do sh "$file" || { echo "bad: $file"; exit 1; }; n=$((n + 1)); done
echo "$n scripts held"
"""
# What each project holds on main, and what the branch adds: code, a test that needs it, and a test
# that passes on main's code too, but only with the helper that the branch puts beside it.
PROJECTS = {
    "pytest": {
        "main": {
            "app/__init__.py": "def one():\n    return 1\n",
            "tests/test_one.py": "from app import one\n\ndef test_one():\n    assert one() == 1\n",
        },
        "branch": {
            "app/__init__.py": "def one():\n    return 1\n\n\ndef two():\n    return 2\n",
            "tests/test_two.py": "from app import two\n\ndef test_two():\n    assert two() == 2\n",
            "tests/test_old.py": "from app import one\nfrom more import ONE\n\n"
            "def test_old():\n    assert one() == ONE\n",
            "tests/more.py": "ONE = 1\n",
        },
        "tests": {"files": ["tests/**/test_*.py"], "beside": ["tests/**"],
                  "uncounted": ["tests/**"], "code": ["app", "tests"]},
        "count": r"(\d+) passed",
        "needs": "tests/test_two.py", "holds": "tests/test_old.py",
    },
    "shell": {
        "main": {
            "lib/say.sh": "one() { echo 1; }\n",
            "check/one.check.sh": '. ./lib/say.sh\n[ "$(one)" = 1 ]\n',
            "run.sh": RUN_SH,
        },
        "branch": {
            "lib/say.sh": "one() { echo 1; }\ntwo() { echo 2; }\n",
            "check/two.check.sh": '. ./lib/say.sh\n[ "$(two)" = 2 ]\n',
            "check/old.check.sh": '. ./lib/say.sh\n. ./check/more.sh\n[ "$(one)" = "$ONE" ]\n',
            "check/more.sh": "ONE=1\n",
        },
        "tests": {"files": ["check/*.check.sh"], "beside": ["check/**"],
                  "uncounted": ["check/**"], "code": ["lib", "check"]},
        "count": r"^(\d+) scripts held$",
        "needs": "check/two.check.sh", "holds": "check/old.check.sh",
    },
}  # fmt: skip


def says(text: str, code: int = 0) -> str:
    """A command that prints this and exits so."""
    return f'"{PYTHON}" -c "print(\'{text}\'); raise SystemExit({code})"'


@earlier.posix_only
class Card476(earlier.Tools):
    def project(self, kind: str) -> tuple[Path, dict]:
        """The project's checkout, with its branch, and the settings that fit it."""
        about, folder = PROJECTS[kind], self.new_folder()
        earlier.git(folder, "init", "-q", "-b", "main")
        earlier.git(folder, "remote", "add", "origin", "https://github.com/acme/widgets")
        ignored = {".gitignore": "__pycache__/\n.pytest_cache/\n"}
        for files in (ignored | about["main"], about["branch"]):
            self.save(folder, files)
            if files is not about["branch"]:
                earlier.git(folder, "update-ref", "refs/remotes/origin/main", "HEAD")
        run = "sh run.sh"
        if kind == "pytest":
            like = self.new_folder() / "pytest_like.py"
            like.write_text(PYTEST_LIKE, encoding="utf-8")
            real = importlib.util.find_spec("pytest")
            run = f'"{PYTHON}" -m pytest -q' if real else f'"{PYTHON}" "{like.as_posix()}"'
        steps = {"lint": says("clean"), "check-branch": says("checked"), "types": says("typed"),
                 "coverage": "none"}  # fmt: skip
        tests = {"runner": "own", "all": run, "count": about["count"], "some": run}
        return folder, {"steps": steps, "tests": tests | about["tests"]}

    def save(self, folder: Path, files: dict[str, str]) -> None:
        for path, text in files.items():
            (folder / path).parent.mkdir(parents=True, exist_ok=True)
            (folder / path).write_text(text, encoding="utf-8")
        earlier.git(folder, "add", "-A")
        earlier.git(folder, "commit", "-q", "-m", "work")

    def fill_in(self, tools: Path, settings: dict) -> Path:
        """The made-up project's settings: no `task`, and these two tables in place of ours."""
        file = tools / FILE
        text = re.sub(r"(?ms)^\[(steps|tests)\]\n.*?(?=^\[|\Z)", "", file.read_text("utf-8"))
        text = re.sub(r"(?m)^task = .*$", "", text)
        for table, values in settings.items():
            text += f"\n[{table}]\n"
            text += "".join(f"{key} = {json.dumps(value)}\n" for key, value in values.items())
        file.write_text(text, encoding="utf-8")
        return tools

    def theirs(self, settings: dict) -> Path:
        return self.fill_in(self.tools(earlier.theirs), settings)

    def step(self, tools: Path, checkout: Path, *words: str, world: Path | None = None):
        return self.run_it(tools, "evidence", *words, "--checkout", str(checkout), world=world)

    def block(self, text: str) -> dict[str, str]:
        found = re.search(r"(?ms)^```loop-report\n(.*?)^```$", text)
        self.assertTrue(found, f"no block. {text[-600:]}")
        return dict(line.split(": ", 1) for line in found[1].splitlines())

    @until_built
    def test_done_each_project_runs_every_step_that_it_has(self):
        for kind in PROJECTS:
            with self.subTest(kind):
                checkout, settings = self.project(kind)
                tools = self.theirs(settings)
                said = self.run_it(tools, "evidence", "steps")
                self.assertEqual((0, THEIRS), (said.exit, said.text.split()), "Done 1: the steps")
                for name in THEIRS:
                    said = self.step(tools, checkout, name)
                    self.assertEqual(0, said.exit, f"Done 1: {name}. {said.text[-600:]}")
                said = self.step(tools, checkout, "text", *BRIEF)
                self.assertEqual(0, said.exit, f"Done 1: the text. {said.text[-600:]}")
                gates = "test=pass lint=pass check-branch=pass types=pass coverage=none"
                self.assertEqual(gates, self.block(said.text)["gates"], "Done 1: the gates")
                self.assertNotIn("mise", said.text, "Done 1: no task runner is named")
                self.assertNotIn("Coverage runs the whole suite", said.text, "Done 1: it is none")
                size = "Not counted: tests/" if kind == "pytest" else "Not counted: check/"
                self.assertIn(size, said.text, "Done 1: the project's own paths")

    @until_built
    def test_n1_a_step_that_the_project_does_not_have_is_left_out_by_name(self):
        checkout, settings = self.project("shell")
        settings["tests"]["some"] = "none"
        tools = self.theirs(settings)
        have = [name for name in THEIRS if name not in ("base", "mutation")]
        said = self.run_it(tools, "evidence", "steps")
        self.assertEqual(have, said.text.split(), "N1: the steps that it has")
        for name in ("coverage", "base", "mutation"):
            said = self.step(tools, checkout, name)
            self.assertIn(LEFT_OUT, said.text, f"N1: {name}")
            self.assertEqual(2, said.exit, f"N1: {name} did not run, so it is no success")
        for name in have:
            self.step(tools, checkout, name)
        text = self.step(tools, checkout, "text", *BRIEF)
        self.assertEqual(0, text.exit, f"N1: nothing else is missing. {text.text[-600:]}")
        for name in ("coverage", "base", "mutation"):
            row = re.search(rf"(?m)^\| {name} \|.*$", text.text)
            self.assertIn(LEFT_OUT, row[0] if row else "", f"N1: the row of {name}")
            self.assertNotRegex(row[0], r"\bpass", f"N1: the row of {name}")
        block = self.block(text.text)
        self.assertIn("coverage=none", block["gates"], "N1: the block")
        self.assertEqual("none", block["fails-on-main"], "N1: the block")
        true = {"gates": block["gates"], "fails-on-main": "none"}
        for name, change, code in (
            ("as it was measured", {}, 0),
            ("coverage passed", {"gates": block["gates"].replace("e=none", "e=pass")}, 1),
            ("lint is left out", {"gates": block["gates"].replace("lint=pass", "lint=none")}, 1),
            (
                "a step of its own is not named",
                {"gates": block["gates"].replace(" types=pass", "")},
                1,
            ),
            ("a number for the base", {"fails-on-main": "1"}, 1),
        ):
            with self.subTest(name):
                world = self.pull(checkout, block | true | change)
                said = self.step(tools, checkout, "compare", "--pull", "377", world=world)
                self.assertEqual(code, said.exit, f"N1: compare. {said.text[-900:]}")

    def pull(self, checkout: Path, block: dict[str, str]) -> Path:
        """Where the pull request is served from, with this block in it."""
        lines = [f"{key}: {value}" for key, value in block.items()]
        body = "\n".join(["```loop-report", *lines, "```"])
        head = subprocess.run(["git", "-C", str(checkout), "rev-parse", "HEAD"],
                              capture_output=True, encoding="utf-8", check=True)  # fmt: skip

        def change(text: str) -> str:
            data = json.loads(earlier.theirs(text))
            data["pulls"]["377"] |= {"body": body}
            data["pulls"]["377"]["head"]["sha"] = head.stdout.strip()
            return json.dumps(data)

        return self.world(change)

    @until_built
    def test_n1_a_test_command_that_ran_no_test_is_never_a_pass(self):
        checkout, settings = self.project("shell")
        for name, command, good in (
            ("it ran three", says("3 scripts held"), True),
            ("it says so among its errors", "sh -c 'echo 3 scripts held >&2'", True),
            ("it ran none", says("0 scripts held"), False),
            ("it does not say", says("all fine"), False),
            ("the last count is what counts", says("3 scripts held\\n0 scripts held"), False),
            ("it failed", says("3 scripts held", 1), False),
            ("it is not there", "no-such-command-here", False),
        ):
            with self.subTest(name):
                settings["tests"]["all"] = command
                tools = self.theirs(settings)
                said = self.step(tools, checkout, "test")
                self.assertEqual(0 if good else 1, said.exit, f"N1: {said.text[-600:]}")
                text = self.step(tools, checkout, "text", *BRIEF).text
                gate = "test=pass" if good else "test=fail"
                self.assertIn(gate, self.block(text)["gates"], "N1: the block")
        for name in ("types", "coverage"):
            with self.subTest(name):
                settings["steps"][name] = says("not good", 1)
                tools = self.theirs(settings)
                said = self.step(tools, checkout, name)
                self.assertEqual(1, said.exit, f"N1: it failed. {said.text[-600:]}")
                text = self.step(tools, checkout, "text", *BRIEF).text
                self.assertIn(f"{name}=fail", self.block(text)["gates"], "N1: the block")

    @until_built
    def test_n1_the_base_step_judges_by_running_or_says_that_it_could_not(self):
        for kind, about in PROJECTS.items():
            with self.subTest(kind):
                checkout, settings = self.project(kind)
                tools = self.theirs(settings)
                said = self.step(tools, checkout, "base")
                self.assertRegex(said.text, rf"(?m)^fails there: {about['needs']}$", "N1: it ran")
                self.assertRegex(said.text, rf"(?m)^passes there: {about['holds']}$", "N1: it ran")
                text = self.step(tools, checkout, "text", *BRIEF).text
                self.assertEqual("1", self.block(text)["fails-on-main"], "N1: the number")
        self.save(checkout, {"check/old.check.sh": ". ./lib/say.sh\n", "run2.sh": RUN_SH})
        earlier.git(checkout, "rm", "-q", "check/one.check.sh")
        earlier.git(checkout, "commit", "-q", "-m", "a test goes")
        said = self.step(tools, checkout, "base")
        self.assertIn("check/one.check.sh was deleted.", said.text, "N1: a lost test is named")
        there = "[ -e run2.sh ] || [ $0 = check/one.check.sh ]"
        empty = f"sh -c '{there} && exec sh run.sh $0 || echo 0 scripts held'"
        lacks = "sh -c '[ $0 = check/one.check.sh ] && exec sh run.sh $0 || exit 1'"
        for name, change in (
            ("only the branch holds the runner", {"some": "sh run2.sh"}),
            ("on main it runs nothing", {"some": empty}),
            ("the new tests cannot run in a fresh copy", {"some": lacks}),
            ("the command is not there", {"some": "no-such-command-here"}),
            ("it always fails", {"some": says("1 scripts held", 1)}),
            ("it runs nothing", {"some": says("0 scripts held")}),
        ):
            with self.subTest(name):
                tools = self.theirs(settings | {"tests": settings["tests"] | change})
                said = self.step(tools, checkout, "base")
                self.assertEqual(1, said.exit, f"N1: {said.text[-600:]}")
                self.assertIn(NOT_JUDGED, said.text, "N1: it says so")
                text = self.step(tools, checkout, "text", *BRIEF).text
                self.assertRegex(self.block(text)["fails-on-main"], r"^\D*$", "N1: no number")

    @until_built
    def test_n1_a_pass_is_not_kept_for_another_command_or_another_projects_ci(self):
        checkout, settings = self.project("shell")
        tools = self.theirs(settings)
        for name in THEIRS:
            self.step(tools, checkout, name)
        settings["steps"]["lint"] = says("dirty", 1)
        said = self.step(self.fill_in(tools, settings), checkout, "lint")
        self.assertEqual(1, said.exit, f"N1: the settings changed. {said.text[-600:]}")
        settings["steps"]["lint"] = says("clean")
        self.fill_in(tools, settings)
        source = subprocess.run(["git", "-C", str(checkout), "rev-parse", "HEAD"],
                                capture_output=True, encoding="utf-8", check=True)  # fmt: skip
        for name in THEIRS:
            said = self.step(tools, checkout, name)
            self.assertEqual(0, said.exit, f"N1: {name}, again. {said.text[-600:]}")
        # Main moves in another file and is brought in, which is when `carry` may be asked.
        earlier.git(checkout, "checkout", "-q", "--detach", "origin/main")
        self.save(checkout, {"notes.txt": "main moved\n"})
        earlier.git(checkout, "update-ref", "refs/remotes/origin/main", "HEAD")
        earlier.git(checkout, "checkout", "-q", "main")
        earlier.git(checkout, "merge", "-q", "--no-edit", "origin/main")
        carry = ("carry", "--from", source.stdout.strip())
        # carry.toml as it was copied leaves `coverage` to CI, which this project does not have.
        said = self.step(tools, checkout, *carry)
        self.assertEqual(2, said.exit, f"N1: CI shows no such step. {said.text[-600:]}")
        self.assertIn("coverage", said.text, "N1: which one")
        ci = '[ci]\ntest = ["their tests"]\n'
        self.edit(tools, "tools/loop/carry.toml", r"(?ms)^\[ci\]\n.*", ci)
        said = self.step(tools, checkout, *carry)
        self.assertEqual(0, said.exit, f"N1: CI shows the tests. {said.text[-600:]}")
        gates = self.block(self.step(tools, checkout, "text", *BRIEF).text)["gates"]
        self.assertIn("test=ci", gates, "N1: it did not run on this commit")
        # CI passed it, and here it fails: what ran here decides, as in this repository.
        settings["tests"]["all"] = says("3 scripts held", 1)
        self.fill_in(tools, settings)
        self.edit(tools, "tools/loop/carry.toml", r"(?ms)^\[ci\]\n.*", ci)
        self.assertEqual(1, self.step(tools, checkout, "test").exit, "N1: it fails here")
        gates = "test=ci lint=pass check-branch=pass types=pass coverage=none"
        world = self.pull(checkout, {"gates": gates})
        said = self.step(tools, checkout, "compare", "--pull", "377", world=world)
        self.assertRegex(said.text, r"(?m)^test: DIFFERENT", "N1: a failed run is seen")

    @until_built
    def test_n2_a_branch_does_not_choose_its_own_steps_or_paths(self):
        checkout, settings = self.project("shell")
        steps = dict.fromkeys(settings["steps"], "none")
        tests = settings["tests"] | {"some": "none", "uncounted": ["**"], "files": ["x"]}
        mine = {"steps": steps, "tests": tests | {"all": says("9 scripts held")}}
        text = (self.theirs(mine) / FILE).read_text(encoding="utf-8")
        self.save(checkout, {FILE: text})
        tools = self.theirs(settings)
        said = {name: self.step(tools, checkout, name) for name in THEIRS}
        self.assertEqual(dict.fromkeys(THEIRS, 0), {k: v.exit for k, v in said.items()}, "N2")
        self.assertIn("clean", said["lint"].text, "N2: main's command")
        self.assertIn("3 scripts held", said["test"].text, "N2: main's tests")
        self.assertIn("Not counted: check/", said["size"].text, "N2: main's paths")
        self.assertIn("fails there: ", said["base"].text, "N2: main's way to run a test")
        fake = 'print("clerk: nothing to mutate in the changed code")\n'
        for folder in ("", "src/"):
            code = {f"{folder}clerk_of_works/__init__.py": "", "lib/big.py": "big = 2 > 1\n"}
            self.save(checkout, code | {f"{folder}clerk_of_works/__main__.py": fake})
            said = self.step(tools, checkout, "mutation")
            self.assertRegex(said.text, r"(?m)^Tried: [1-9]", "N2: Clerk is never the branch's")

    @until_built
    def test_n1_a_setting_that_is_missing_or_wrong_stops_and_is_named(self):
        checkout, settings = self.project("shell")
        lone = {"runner": "unittest"}
        for key, table, change in (
            *((key, "steps", None) for key in ("lint", "check-branch", "coverage")),
            *((key, "tests", None) for key in settings["tests"]),
            ("lint", "steps", " "), ("lint", "steps", "it 's"), ("lint", "steps", 1),
            ("task", "steps", "{task} lint"), ("check-branch", "steps", "none"),
            ("size", "steps", "x"), ("text", "steps", "x"), ("a b", "steps", "x"),
            ("runner", "tests", "jest"), ("count", "tests", "[0-9]+"), ("count", "tests", "("),
            ("count", "tests", "([0-9]+)(x)"), ("files", "tests", []), ("code", "tests", "lib"),
            ("all", "tests", "none"), ("coverage", "tests", lone),
        ):  # fmt: skip
            with self.subTest(key, change=change):
                held = {name: dict(values) for name, values in settings.items()}
                where = "lint" if key == "task" else key
                if isinstance(change, dict):
                    held[table] |= change
                elif change is None:
                    del held[table][where]
                else:
                    held[table][where] = change
                tools = self.theirs({name: self.quoted(it) for name, it in held.items()})
                said = self.settings(tools, checkout)
                self.assertTrue(said.text.startswith(earlier.COULD_NOT), f"N1: {said.text[-300:]}")
                self.assertEqual(6, said.exit, "N1: the exit code")
                self.assertIn(f"`{key}`", said.text, "N1: which one")
                said = self.step(tools, checkout, "size")
                self.assertEqual(2, said.exit, f"N1: no step runs. {said.text[-300:]}")
                self.assertIn(f"`{key}`", said.text, "N1: which one")
                self.assertNotIn("Traceback", said.text, "N1: it says so in a line")

    def quoted(self, table: dict) -> dict:
        """The key that is no plain word needs quotes in the file."""
        return {json.dumps(key) if " " in key else key: value for key, value in table.items()}

    def test_n3_here_the_same_commands_run_and_the_same_text_is_written(self):
        """A control: it passes today, and has to go on passing."""
        checkout = self.checkout(f"https://github.com/{cards.REPO}")
        names = {"src/a.py": "x = 1\n", "tests/help.py": "y = 1\n", "evals/b.py": "z = 1\n"}
        self.save(checkout, {".gitignore": ".coverage\n__pycache__/\n*.log\n"} | names)
        runner = self.new_folder()
        said = "Ran 7 tests in 0.1s\\n\\nOK\\n"
        script = f'echo "task $*"\n[ "$2" != coverage ] || printf "{said}" >&2\n'
        (runner / "mise").write_text(f"#!/bin/sh\n{script}", encoding="utf-8")
        (runner / "mise").chmod(0o755)
        tools = self.tools()
        for name in OURS:
            done = self.run_it(tools, "evidence", name, "--checkout", str(checkout), world=runner)
            self.assertEqual(0, done.exit, f"N3: {name}. {done.text[-600:]}")
        text = self.step(tools, checkout, "text", *BRIEF)
        self.assertEqual(0, text.exit, "N3: the text")
        rows = re.findall(r"(?m)^\| ([a-z-]+) \| (.*?) \| (.*?) \| \d+ s \|$", text.text)
        nothing = "pass: nothing to do, because no "
        base = "BASE"
        rows = [(a, re.sub("[0-9a-f]{40}", base, b), c) for a, b, c in rows]
        self.assertEqual([
            ("lint", "mise run lint", "pass"),
            ("check-branch", "mise run check:branch", "pass"),
            ("evals", "mise run evals", "pass"),
            ("coverage", "mise run coverage", "pass"),
            ("base", "the new tests, with the merge base's copy of everything outside tests/",
             f"{nothing}test file added or changed"),
            ("mutation", "clerk mutate --base BASE",
             f"{nothing}changed line holds anything `clerk mutate` can change"),
            ("size", "lines changed since the merge base, from git", "pass"),
            ("catches", "clerk caught --since BASE", "pass"),
        ], rows, "N3: the table")  # fmt: skip
        self.assertIn("5 added + 0 removed = 5 lines in 3 files. Not counted: tests/, evals/ and",
                      text.text, "N3: the size")  # fmt: skip
        block = self.block(text.text)
        gates = "test=pass lint=pass check-branch=pass evals=pass coverage=pass"
        zero = "0 (0 fail there, 0 cannot be loaded there)"
        self.assertEqual((gates, zero), (block["gates"], block["fails-on-main"]), "N3: the block")
        for path in ("src", "tests", "tools", "evals"):
            (checkout / path).mkdir(exist_ok=True)
            (checkout / path / "x.log").write_text("", encoding="utf-8")
            done = self.step(tools, checkout, "size")
            self.assertIn(f"does not hold: {path}/x.log", done.text, "N3: an ignored file")
            (checkout / path / "x.log").unlink()
        (checkout / "x.log").write_text("", encoding="utf-8")
        self.assertEqual(0, self.step(tools, checkout, "size").exit, "N3: elsewhere it may stand")

    @until_built
    def test_n1_a_python_without_clerk_is_told_so_in_a_line(self):
        checkout, settings = self.project("shell")
        tools = self.theirs(settings)
        (tools / "clerk_of_works.py").write_text(
            "raise ModuleNotFoundError('clerk_of_works')\n", encoding="utf-8"
        )
        said = self.step(tools, checkout, "lint")
        self.assertEqual(2, said.exit, f"N1: {said.text[-600:]}")
        self.assertNotIn("Traceback", said.text, "N1: it says so in a line")
        self.assertIn("`install`", said.text, "N1: which setting puts it there")

    @until_built
    def test_done_the_files_say_what_to_fill_in_and_what_to_run(self):
        loop = ROOT / "tools/loop"
        self.assertTrue((loop / "settings.md").exists(), "Done 2: there is no settings.md")
        text = (loop / "settings.md").read_text(encoding="utf-8")
        held = tomllib.loads((ROOT / FILE).read_text(encoding="utf-8"))
        keys = [*held, *held["commands"], *held["tests"], "all", "count", "some"]
        for key in set(keys) - {"commands", "tests", "steps"} | {"[steps]", "lint", "coverage"}:
            self.assertIn(f"`{key}`", text, f"Done 2: {key}")
        for file in ("gates.toml", "roles.toml", "carry.toml", "loop_guard/config.toml",
                     "main_check/config.toml"):  # fmt: skip
            self.assertIn(file, text, "Done 2: the other files")
        for file in ("engineer.md", "reviewer.md"):
            guide = (loop / file).read_text(encoding="utf-8")
            self.assertIn("python3 -m tools.loop.evidence steps", guide, f"Done 3: {file}")
        self.assertIn("but not `mutation`, `size` or `catches`", guide, "N3: a reviewer's steps")
        self.assertTrue((loop / "self-review.md").exists(), "Done 3: there is no self-review.md")
        guide = (loop / "engineer.md").read_text(encoding="utf-8")
        self.assertIn("`<folder>/tools/loop/self-review.md`", guide, "Done 3: who reads it")


if __name__ == "__main__":
    unittest.main()
