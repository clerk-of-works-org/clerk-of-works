"""The card for issue #477 (work/477/card.md), as tests. Each marked one fails today, because the
main check knows only this repository; the marks come off in the pull request that builds it.

Each makes a small project that is not Clerk, in a temporary folder, with its own settings and a
copy of tools/main_check as it stands. It runs the scripts of the draft workflow there with bash,
and the commands as their own processes, against the stand-in for GitHub from the tests of #364.
A step that `uses:` an action cannot run here, nor can the app or GitHub's merge rules."""

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import textwrap
import tomllib
import unittest
from pathlib import Path
from typing import NamedTuple

from tests import test_card_364 as first
from tests.test_card_364 import COULD_NOT, PASSES, REFUSED, ROOT, WAITING

until_built = unittest.expectedFailure
OURS = ROOT / "tools" / "main_check"

# The fixed words on the card. A test reads no others.
NO_LIST, ORDINARY = "files on no list", "ordinary"
CHECKS, JUDGE, TESTS = first.CHECKS, first.JUDGE, first.TESTS
JUDGED_BY = "Judged by main at"
SETUP = "./tools/main_check/setup"

BASIC = f"""
check = "{first.CHECK}"
app = {first.OWN_APP}
branch = "trunk"
people = ["{first.PERSON}"]
reads = ["main-clerk"]
runs = ["main-tests"]
"""
LISTS = """
defining = ["checks.sh"]
judge = ["clerk-version.txt"]
tests = ["proofs/**"]
ordinary = ["app/**"]
"""
SUITE = """
[suite]
prepare = ["cp {change}/app/a.txt prepared"]
tests = "sh {main}/checks.sh"
count = '^proofs: (\\d+)$'
"""
# The project's tests: every file in proofs/ must hold "good".
RUNNER = (
    'n=0\nfor f in proofs/*; do grep -q good "$f" || exit 1; n=$((n+1)); done\necho "proofs: $n"\n'
)
FILES = {
    "checks.sh": RUNNER,
    "clerk-version.txt": "clerk-of-works==1.0.0\n",
    "proofs/a.txt": "good\n",
    "app/a.txt": "a\n",
    "tools/main_check/setup/action.yml": "runs: {using: composite, steps: []}\n",
}


class Said(NamedTuple):
    exit: int
    lines: list[str]
    text: str


def scripts(job: str) -> list[str]:
    """The `run:` scripts of one job of the draft, in order."""
    draft = (OURS / "main-check.yml").read_text(encoding="utf-8")
    jobs = dict(re.findall(r"(?ms)^  ([\w-]+):\n(.*?)(?=^  [\w-]+:\n|\Z)", draft))
    found = re.findall(r"(?ms)^        run: (.*?)(?=^ {0,8}\S|\Z)", jobs[job])
    return [textwrap.dedent(text.removeprefix("|\n")) for text in found]


class Project:
    """`main` is a checkout of the project's main, and `origin` holds every commit."""

    def __init__(self, test: unittest.TestCase, settings: str) -> None:
        folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        test.addCleanup(folder.cleanup)
        self.top = Path(folder.name).resolve()
        self.main, self.runner = self.top / "main", self.top / "runner temp"
        keep = ("SYSTEMROOT", "TEMP", "TMP", "TMPDIR", "HOME", "USERPROFILE")
        self.env = {name: os.environ[name] for name in keep if name in os.environ}
        self.env |= {"GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull}
        for who in ("AUTHOR", "COMMITTER"):
            self.env |= {f"GIT_{who}_NAME": "T", f"GIT_{who}_EMAIL": "t@example.invalid"}
        programs = self.top / "programs"
        programs.mkdir()
        # A link would do on its own, but a Python in a virtual environment then loses its home.
        python = programs / "python3"
        python.write_text(f'#!/bin/sh\nexec "{sys.executable}" "$@"\n', encoding="utf-8")
        python.chmod(0o755)
        self.env["PATH"] = f"{programs}{os.pathsep}{os.environ['PATH']}"
        for where in (self.main, self.runner):
            where.mkdir()
        self.git("init", "-q", "-b", "trunk")
        self.git("remote", "add", "origin", str(self.main))
        made = "__pycache__/\nprepared\nnot-committed.txt\n"  # by the runs, and never committed
        (self.main / ".git/info/exclude").write_text(made, encoding="utf-8")
        for file in OURS.glob("*.py"):
            self.write(f"tools/main_check/{file.name}", file.read_text(encoding="utf-8"))
        self.write("tools/main_check/config.toml", settings)
        self.sha = self.commit(FILES)

    def git(self, *command: str) -> str:
        done = subprocess.run(
            ["git", *command], cwd=self.main, env=self.env, capture_output=True, encoding="utf-8"
        )
        if done.returncode:
            raise RuntimeError(done.stderr)
        return done.stdout.strip()

    def write(self, name: str, text: str) -> None:
        file = self.main / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(text, encoding="utf-8")

    def commit(self, files: dict[str, str | None], message: str = "x") -> str:
        for name, text in files.items():
            if text is None:
                (self.main / name).unlink()
            else:
                self.write(name, text)
        self.git("add", "-A")
        self.git("commit", "-q", "-m", message)
        return self.git("rev-parse", "HEAD")

    def change(self, files: dict[str, str | None], message: str = "x") -> str:
        """A commit on a branch of its own. The checkout goes back to main."""
        self.git("checkout", "-q", "-B", "a-branch", "trunk")
        made = self.commit(files, message)
        self.git("checkout", "-q", "trunk")
        return made

    def call(self, words: list[str], **env: str) -> Said:
        done = subprocess.run(
            words,
            cwd=self.main,
            env=self.env | env,
            capture_output=True,
            encoding="utf-8",
            timeout=120,
        )
        return Said(done.returncode, done.stdout.splitlines() or [""], done.stdout + done.stderr)

    def job(self, name: str, commit: str, **env: str) -> Said:
        """What the scripts of this job do for the commit: the first that fails, or the last."""
        env |= {"COMMIT": commit, "GITHUB_SHA": self.sha, "RUNNER_TEMP": str(self.runner)}
        env["GITHUB_WORKSPACE"] = str(self.main)
        shutil.rmtree(self.runner / "change", ignore_errors=True)
        self.git("worktree", "prune")
        for script in scripts(name):
            said = self.call(["bash", "-e", "-o", "pipefail", "-c", script], **env)
            if said.exit:
                break
        return said

    def judge(self, github: first.GitHub, commit: str, **results: str) -> Said:
        """What the draft's last job says and posts, after these results of the other two."""
        results = {"main-clerk": "success", "main-tests": "success"} | {
            name.replace("_", "-"): was for name, was in results.items()
        }
        env = {"GITHUB_API_URL": github.address, "GITHUB_REPOSITORY": first.REPOSITORY}
        env |= {"GITHUB_TOKEN": first.READ_KEY, "CHECK_TOKEN": first.CHECK_KEY}
        env |= {"GITHUB_EVENT_NAME": "workflow_run", "GITHUB_ACTOR": first.AGENT}
        env |= {"GITHUB_TRIGGERING_ACTOR": first.AGENT, "EARLIER": "false", "DECIDED": "false"}
        env["JOBS"] = json.dumps({name: {"result": was} for name, was in results.items()})
        return self.job("say", commit, **env)


@unittest.skipIf(sys.platform == "win32", "the draft's scripts need bash and sh")
class CardTests(unittest.TestCase):
    def whole(self, line: str, project: Project, files: dict[str, str | None]) -> tuple[Said, dict]:
        """Both jobs of the draft that a project can choose: the tests, then the verdict."""
        commit = project.change(files)
        ran = project.job("main-tests", commit)
        github = first.GitHub(self, commit, base="trunk")
        said = project.judge(github, commit, main_tests="failure" if ran.exit else "success")
        self.assertEqual(1, len(github.posted), f"{line}: one check: {ran.text}{said.text}")
        self.assertEqual(commit, github.posted[0]["head_sha"], f"{line}: this commit")
        return said, github.posted[0]

    # --- must never happen ---------------------------------------------------------------------

    @until_built
    def test_n1_a_change_cannot_choose_its_own_settings(self):
        weak = BASIC.replace(first.PERSON, first.AGENT) + 'ordinary = ["**"]\n'
        weak += "[suite]\ntests = \"echo 'proofs: 1'\"\ncount = 'proofs: (1)'\n"
        settings = {"tools/main_check/config.toml": weak}
        project = Project(self, BASIC + LISTS + SUITE)
        said, _ = self.whole("N1", project, settings | {"app/b.txt": "b"})
        self.assertTrue(said.lines[0].startswith(WAITING), f"N1: it waits: {said.text}")
        self.assertIn("tools/main_check/config.toml", said.text, "N1: the file is named")
        said, _ = self.whole("N1", project, settings | {"proofs/a.txt": "bad"})
        self.assertTrue(said.lines[0].startswith(REFUSED), f"N1: main's tests ran: {said.text}")

    @until_built
    def test_n2_what_a_project_did_not_write_waits(self):
        project = Project(self, BASIC + SUITE)
        said, _ = self.whole("N2", project, {"app/b.txt": "b"})
        self.assertTrue(said.lines[0].startswith(f"{WAITING} {NO_LIST}"), f"N2: {said.text}")
        self.assertIn(f"- {NO_LIST}: `app/b.txt` (added)", said.lines, "N2: it is named")
        # A new file that only looks like a test is on no list either.
        project = Project(self, BASIC + LISTS + SUITE)
        for name in ("more/tests/deploy.sh", "more/test_mode.py", "more/a.spec.ts"):
            said, _ = self.whole("N2", project, {name: "b"})
            self.assertTrue(said.lines[0].startswith(f"{WAITING} {NO_LIST}"), f"N2: {said.text}")
        # A list that opens everything still leaves these shut, wherever a project may keep them.
        project = Project(self, BASIC + 'ordinary = ["**"]\nclaims = ["Clerk-Accepted"]\n' + SUITE)
        commit = project.change({"app/b.txt": "b"}, message="x\n\nClerk-Accepted: a")
        said = project.judge(first.GitHub(self, commit, base="trunk"), commit)
        claimed = [line for line in said.lines if line.startswith(f"- {first.CLAIMS}: ")]
        self.assertEqual(1, len(claimed), f"N2: a claim waits, and is named once: {said.text}")
        shut = ".github/workflows/x.yml .clerk/config.toml .clerk/bin/hook CODEOWNERS"
        shut += " docs/CODEOWNERS tools/main_check/rule.py tools/main_check/setup/action.yml"
        shut += " app/package.json app/package-lock.json app/pyproject.toml app/conftest.py"
        shut += " app/.gitattributes app/.semgrepignore app/poetry.lock requirements-dev.txt"
        shut += " .mise/config.toml .mise.toml mise.local.toml .config/mise.toml .tool-versions"
        shut += " .python-version .agents/a .claude/a .kiro/a CLAUDE.md setup.py"
        shut += " app/ruff.toml app/.ruff.toml app/setup.cfg app/tox.ini app/pytest.ini"
        shut += " app/.pytest.ini app/.coveragerc app/.npmrc app/pnpm-lock.yaml app/tsconfig.json"
        shut += " app/vitest.config.ts app/jest.config.js app/a.config.mjs app/a.config.cjs"
        shut += " app/Makefile app/Dockerfile app/go.mod app/go.sum app/Cargo.toml app/pom.xml"
        shut += " app/build.gradle app/Gemfile app/Rakefile app/.clerk/config.toml"
        commit = project.change(dict.fromkeys(shut.split(), "changed\n"))
        said = project.judge(first.GitHub(self, commit, base="trunk"), commit)
        named = set(re.findall(rf"(?m)^- {CHECKS}: `(.+)` \(", said.text))
        self.assertEqual(set(), set(shut.split()) - named, "N2: these always wait")
        for claims in ("", 'claims = ["Other-Line"]\n'):  # Clerk's own line counts all the same
            other = Project(self, BASIC + 'ordinary = ["**"]\n' + claims + SUITE)
            commit = other.change({"app/b.txt": "b"}, message="x\n\nClerk-Accepted: a")
            said = other.judge(first.GitHub(self, commit, base="trunk"), commit)
            waits = f"{WAITING} {first.CLAIMS}"
            self.assertTrue(said.lines[0].startswith(waits), f"N2: {claims!r}: {said.text}")
        tests = "app/tests/a.txt app/test_a.py app/a_test.go app/a.test.js app/a.spec.ts"
        project.commit(dict.fromkeys(tests.split(), "good\n"))
        project.sha = project.git("rev-parse", "HEAD")
        commit = project.change(dict.fromkeys(tests.split(), "weaker\n"))
        said = project.judge(first.GitHub(self, commit, base="trunk"), commit)
        named = set(re.findall(rf"(?m)^- {TESTS}: `(.+)` \(changed\)", said.text))
        self.assertEqual(set(tests.split()), named, "N2: an edited test always waits")

    @until_built
    def test_n2_a_deleted_file_waits_as_a_changed_one_does(self):
        project = Project(self, BASIC + LISTS + SUITE)
        files = {"more/a.txt": NO_LIST, "CODEOWNERS": CHECKS, "app/conftest.py": CHECKS}
        files |= {"clerk-version.txt": JUDGE, "app/test_a.py": TESTS}
        there = [name for name in files if name not in FILES]
        project.sha = project.commit(dict.fromkeys(there, "a\n"))
        for name, kind in files.items():
            with self.subTest(name):
                said, _ = self.whole("N2", project, {name: None})
                self.assertTrue(said.lines[0].startswith(f"{WAITING} {kind}"), f"N2: {said.text}")
                self.assertIn(f"- {kind}: `{name}` (deleted)", said.lines, "N2: it is named")

    @until_built
    def test_n2_every_file_that_was_protected_here_still_is(self):
        # The lists as they stood when the card was written. The build may drop none.
        before = {
            CHECKS: r"\.github/.*|\.mise/.*|mise\.toml|pyproject\.toml|uv\.(lock|toml)|ruff\.toml"
            r"|\.clerk/(config\.toml|bin/.*)|\.(agents|claude|kiro)/.*|(AGENTS|CLAUDE)\.md"
            r"|CODEOWNERS|lychee\.toml|tools/.*|(.*/)?(\.semgrepignore|\.gitattributes)"
            r"|(.*/)?(pyproject|\.?ruff)\.toml|\.lycheeignore|zizmor\.yml",
            JUDGE: r"src/clerk_of_works/.*",
            TESTS: r"(tests|evals)/.*",
        }
        words = [sys.executable, "-m", "tools.main_check.files"]
        words += ["--settings", str(OURS / "config.toml"), "--checkout", str(ROOT)]
        done = subprocess.run(words, cwd=ROOT, capture_output=True, encoding="utf-8", timeout=120)
        self.assertEqual(0, done.returncode, f"N2: the command: {done.stderr[-300:]}")
        now = self.listed(done.stdout)
        every = {path for paths in now.values() for path in paths}
        self.assertGreater(len(every), 500, "N2: it lists the files here")
        for kind, pattern in before.items():
            then = {path for path in every if re.fullmatch(pattern, path)}
            self.assertGreater(len(then), 5, f"N2: {kind} holds something")
            self.assertEqual(set(), then - now[kind], f"N2: no longer of the kind: {kind}")

    @until_built
    def test_n3_tests_that_could_not_run_are_no_pass(self):
        good = "sh {main}/checks.sh"
        cases = {
            "good": (SUITE, True),
            "only the step before counted": (
                SUITE.replace('["cp', '["echo proofs: 3", "cp').replace(good, "true"),
                False,
            ),
            "no such program": (SUITE.replace(good, "no-such-program-477"), False),
            "ends well and ran nothing": (SUITE.replace(good, "true"), False),
            "says that none ran": (SUITE.replace(good, "echo proofs: 0"), False),
            "fails after it counted": (
                SUITE.replace(good, "sh -c 'echo proofs: 3; exit 1'"),
                False,
            ),
            "the last count is none": (
                SUITE.replace(good, r"printf 'proofs: 3\\nproofs: 0\\n'"),
                False,
            ),
            "a word that needs a shell": (SUITE.replace(good, f"{good} || true"), True),
            "cannot be split": (SUITE.replace(good, "sh '"), False),
            "the step before fails": (SUITE.replace('["cp', '["false", "cp'), False),
            "the step before is missing": (SUITE.replace('["cp', '["no-such-477", "cp'), False),
            "a count with no group": (SUITE.replace(r"(\\d+)", "1").replace(r"(\d+)", "1"), False),
            "no count": (SUITE.replace("count", "# count"), False),
            "no table": ("", False),
        }
        for name, (suite, passes) in cases.items():
            with self.subTest(name):
                project = Project(self, BASIC + LISTS + suite)
                said = project.job("main-tests", project.change({"app/b.txt": "b"}))
                self.assertEqual(passes, said.exit == 0, f"N3: {name}: {said.text[-500:]}")

    @until_built
    def test_n4_every_verdict_names_the_commit_of_main_that_gave_it(self):
        project = Project(self, BASIC + LISTS + SUITE)
        cases = {
            PASSES: ({"app/b.txt": "b"}, {}),
            WAITING: ({"checks.sh": "b"}, {}),
            REFUSED: ({"app/b.txt": "c"}, {"main_tests": "failure"}),
            COULD_NOT: ({"app/b.txt": "d"}, {"main_tests": "cancelled"}),
        }
        for kind, (files, results) in cases.items():
            with self.subTest(kind):
                commit = project.change(files)
                github = first.GitHub(self, commit, base="trunk")
                said = project.judge(github, commit, **results)
                self.assertTrue(said.lines[0].startswith(kind), f"N4: {said.text}")
                summary = [*github.posted[0]["output"]["summary"].splitlines(), ""]
                self.assertTrue(
                    summary[0].startswith(f"{JUDGED_BY} {project.sha}"),
                    f"N4: {kind} does not say which main: {summary[0]}",
                )

    # --- what is true afterwards ---------------------------------------------------------------

    @until_built
    def test_e1_a_project_that_is_not_clerk_gets_the_same_answers(self):
        project = Project(self, BASIC + LISTS + SUITE)
        cases = {
            "what defines the checks": ({"checks.sh": RUNNER + "# b\n"}, f"{WAITING} {CHECKS}"),
            "the pinned Clerk": (
                {"clerk-version.txt": "clerk-of-works==9\n"},
                f"{WAITING} {JUDGE}",
            ),
            "an existing test": ({"proofs/a.txt": "good too\n"}, f"{WAITING} {TESTS}"),
            "a test deleted": (
                {"proofs/a.txt": None, "proofs/b.txt": "good"},
                f"{WAITING} {TESTS}",
            ),
            "a new test": ({"proofs/b.txt": "good\n"}, PASSES),
            "an ordinary change": ({"app/a.txt": "b\n"}, PASSES),
            "a file on no list": ({"more/a.txt": "b\n"}, f"{WAITING} {NO_LIST}"),
            "a test that fails": ({"proofs/b.txt": "bad\n"}, f"{REFUSED} main-tests"),
        }
        for name, (files, answer) in cases.items():
            with self.subTest(name):
                said, _ = self.whole("E1", project, files)
                self.assertTrue(said.lines[0].startswith(answer), f"E1: {said.text}")
        self.assertEqual("a\n", (project.main / "app/a.txt").read_text(), "E1: main is as it was")
        self.assertTrue((project.main / "prepared").exists(), "E1: `prepare` ran in main's folder")

    @until_built
    def test_e2_a_command_lists_every_file_by_its_kind(self):
        project = Project(self, BASIC + LISTS + SUITE)
        project.commit({"more/a.txt": "a", "app/pyproject.toml": "a"})
        project.write("not-committed.txt", "a")
        words = ["python3", "-m", "tools.main_check.files", "--checkout", "."]
        words += ["--settings", "tools/main_check/config.toml"]
        said = project.call(words)
        self.assertEqual(0, said.exit, f"E2: {said.text}")
        found = self.listed(said.text)
        self.assertEqual({"more/a.txt"}, found[NO_LIST], "E2: on no list")
        self.assertEqual({"clerk-version.txt"}, found[JUDGE], "E2")
        self.assertEqual({"proofs/a.txt"}, found[TESTS], "E2")
        # On a list as ordinary, and always protected as well: it is shown under both.
        self.assertEqual({"app/a.txt", "app/pyproject.toml"}, found[ORDINARY], "E2")
        self.assertLessEqual({"checks.sh", "app/pyproject.toml"}, found[CHECKS], "E2")
        everything = {path for paths in found.values() for path in paths}
        self.assertEqual(set(project.git("ls-files").splitlines()), everything, "E2: each file")
        project.write("tools/main_check/config.toml", "check = ")
        self.assertEqual(6, project.call(words).exit, "E2: settings that cannot be read")

    @until_built
    def test_e3_the_draft_names_no_tool_of_ours_and_the_set_up_is_mains(self):
        draft = (OURS / "main-check.yml").read_text(encoding="utf-8")
        draft = re.sub(r"(?m)(^|\s)#.*$", "", draft)
        self.assertEqual([], re.findall(r"\bmise\b|\buv\b|run_tests|\bnpm\b", draft), "E3")
        for job, wanted in {"main-clerk": 1, "main-tests": 1, "say": 0}.items():
            text = draft.partition(f"\n  {job}:\n")[2]
            text = re.split(r"\n  [\w-]+:\n", text)[0]
            self.assertEqual(wanted, text.count(f"uses: {SETUP}\n"), f"E3: the set-up in {job}")
            if wanted:  # before anything of the change is there
                self.assertLess(text.index(SETUP), text.index("git fetch"), f"E3: {job}")
        ours = (OURS / "setup" / "action.yml").read_text(encoding="utf-8")
        self.assertIn("using: composite", ours, "E3: this repository's own set-up")
        # GitHub refuses a `run` in such a file that does not name its shell.
        steps = re.split(r"(?m)^    - ", ours)[1:]
        bare = [step for step in steps if "run:" in step and "shell: bash" not in step]
        self.assertEqual(([], True), (bare, bool(steps)), "E3: each `run` names its shell")
        used = re.findall(r"uses: (\S+)", ours)
        self.assertEqual([], [x for x in used if not re.search("@[0-9a-f]{40}$", x)], "E3: pinned")
        own = tomllib.loads((OURS / "config.toml").read_text(encoding="utf-8"))
        self.assertIn("tools/run_tests.py", own["suite"]["tests"], "E3: the tests here")

    @until_built
    def test_e4_the_readme_says_what_to_write_and_how_to_rehearse(self):
        text = (OURS / "README.md").read_text(encoding="utf-8")
        keys = "defining judge tests ordinary claims prepare count {main} {change}"
        missing = [key for key in keys.split() if f"`{key}`" not in text]
        self.assertEqual([], missing, "E4: each setting is explained")
        self.assertIn("tools.main_check.files", text, "E4: the command that lists the files")
        for name in ("ci", "loop-guard"):  # the draft starts from these, and cannot read a setting
            self.assertIn(f"named `{name}`", text, "E4: the workflows that a project must have")
        self.assertIn("pull_request_review", text, "E4: what starts the second one")
        part = text.partition("\n## Rehearse it\n")[2].partition("\n## ")[0]
        rows = [
            [cell.strip() for cell in line.strip("| ").split(" | ")]
            for line in part.splitlines()
            if re.match(r"\| [1-6] \|", line)
        ]
        self.assertEqual(list("123456"), [row[0] for row in rows], "E4: six things to rehearse")
        words = ["agent's approval", "imitated", "exact commit", "later push", "no other route"]
        for word, row in zip([*words, "needs reading"], rows, strict=True):
            self.assertIn(word, row[1], f"E4: what row {row[0]} shows")
            # Number, what it shows, what to try, what to expect, how to undo it.
            self.assertEqual((5, True), (len(row), all(row)), f"E4: row {row[0]}")

    def listed(self, text: str) -> dict[str, set[str]]:
        """The command's output: a line `<kind>: <how many>`, then `- <path in code marks>`."""
        found: dict[str, set[str]] = {}
        for line in text.splitlines():
            if head := re.fullmatch(r"([^-].*): (\d+)", line):
                paths, count = found.setdefault(head[1], set()), int(head[2])
            elif line.startswith("- "):
                paths.add(line.removeprefix("- ").strip("`"))
                self.assertLessEqual(len(paths), count, f"the number of {line}")
        self.assertEqual({NO_LIST, CHECKS, JUDGE, TESTS, ORDINARY}, set(found), "every kind")
        return found


if __name__ == "__main__":
    unittest.main()
