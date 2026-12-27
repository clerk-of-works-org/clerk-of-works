"""Tests for the loop's evidence command: what it refuses, runs again, keeps and writes."""

import argparse
import hashlib
import io
import json
import os
import re
import shlex
import subprocess
import sys
import tempfile
import tomllib
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest import mock

from tools.loop import (
    cli,
    evidence,
    evidence_steps,
    project,
    roles,
    start,
    story,
    tokens,
    tokens_claude_code,
)
from tools.loop_guard import rules

from tests.helpers import TempRepo

ROOT = Path(__file__).resolve().parents[1]
REAL_RUN = subprocess.run
BRIEF = "https://github.com/o/r/issues/5#issuecomment-9"
TEXT = ("text", "--issue", "5", "--pr", "6", "--round", "1", "--brief", BRIEF)
SUITE = 'sys.stderr.write("noise\\nRan 7 tests in 0.1s\\n\\nOK (skipped=1)\\n")'
FAILING = 'sys.stderr.write("Ran 7 tests in 0.1s\\n\\nFAILED (failures=1)\\n"); sys.exit(1)'
COUNTS_ITSELF = """\
import pathlib, sys
with pathlib.Path(__file__).with_name("ran").open("a") as log:
    log.write("x")
"""
NOT_PROOF = "This was measured on the author's machine and is not proof."


class EvidenceCase(unittest.TestCase):
    """A branch with one commit on origin/main, and a stand-in for the project's own commands."""

    @classmethod
    def setUpClass(cls):
        cls.made = TempRepo()
        cls.addClassCleanup(cls.made.__exit__)
        cls.made.stage(".gitignore", "*.log\n__pycache__/\n.coverage\ncoverage.xml\n")
        cls.made.stage("src/clerk_of_works/__init__.py", "")
        cls.made.git("commit", "-q", "-m", "base")
        cls.made.git("update-ref", "refs/remotes/origin/main", "HEAD")
        cls.made.stage("src/app.py", "x = 1\n")
        cls.made.git("commit", "-q", "-m", "work")

    def setUp(self):
        self.repo = TempRepo(like=self.made)
        self.addCleanup(self.repo.__exit__)
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.script = Path(folder.name) / "stand_in.py"
        self.stand_in("")
        task = shlex.join([sys.executable, str(self.script)])
        change = mock.patch.object(project, "task", lambda: task)
        change.start()
        self.addCleanup(change.stop)

    def stand_in(self, code):
        self.script.write_text(f"{COUNTS_ITSELF}{code}\n", encoding="utf-8")

    def runs(self):
        """How many times the stand-in was started."""
        log = self.script.with_name("ran")
        return len(log.read_text()) if log.exists() else 0

    def call(self, *arguments):
        """(exit code, standard output, standard error)"""
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = evidence.main([*arguments, "--checkout", str(self.repo.root)])
        return code, out.getvalue(), err.getvalue()

    def commit(self, message="more"):
        self.repo.git("commit", "-q", "--allow-empty", "-m", message)

    def head(self, ref="HEAD"):
        return self.repo.git("rev-parse", ref).strip()

    def row(self, step):
        text = self.call(*TEXT)[1]
        return next(line for line in text.splitlines() if line.startswith(f"| {step} |"))


class RefusalTests(EvidenceCase):
    def refused(self, why):
        for arguments in (("lint",), TEXT):
            self.assertEqual(self.call(*arguments), (2, "", f"evidence: refused: {why}\n"))
        self.assertEqual(self.runs(), 0)

    def test_a_changed_file_is_refused(self):
        self.repo.write("src/app.py", "x = 2\n")
        self.refused("uncommitted changes, commit them first:  M src/app.py")

    def test_a_staged_file_is_refused(self):
        self.repo.stage("src/app.py", "x = 2\n")
        self.refused("uncommitted changes, commit them first: M  src/app.py")

    def test_a_new_file_is_refused(self):
        self.repo.write("src/new.py", "")
        self.refused("uncommitted changes, commit them first: ?? src/new.py")

    def test_an_ignored_file_beside_the_code_is_refused(self):
        self.repo.write("tests/data.log", "")
        self.refused("ignored files that the commit does not hold: tests/data.log")

    def test_a_branch_with_no_commit_of_its_own_is_refused(self):
        self.repo.git("update-ref", "refs/remotes/origin/main", "HEAD")
        self.refused("this branch has no commit that origin/main lacks")

    def test_caches_ignored_files_elsewhere_and_task_notes_are_let_through(self):
        self.repo.write("src/__pycache__/app.pyc", "")
        self.repo.write("debug.log", "")
        self.repo.write(".clerk/state/5/progress.md", "note\n")
        self.assertEqual(self.call("lint"), (0, "lint: pass\n", ""))

    def test_a_task_note_that_is_committed_and_then_changed_is_refused(self):
        self.repo.stage(".clerk/state/5/progress.md", "note\n")
        self.commit()
        self.repo.write(".clerk/state/5/progress.md", "other\n")
        self.refused("uncommitted changes, commit them first:  M .clerk/state/5/progress.md")


class RunningTests(EvidenceCase):
    def test_a_task_passes_only_when_its_command_exits_0(self):
        self.stand_in("print('checked', sys.argv[1])")
        self.assertEqual(
            self.call("check-branch"), (0, "checked check:branch\ncheck-branch: pass\n", "")
        )
        self.stand_in("print('bad line'); sys.exit(3)")
        self.assertEqual(self.call("lint"), (1, "bad line\nlint: FAIL: exit code 3\n", ""))

    def test_only_a_pass_is_reused_and_only_for_the_same_commit(self):
        self.stand_in("sys.exit(1)")
        self.assertEqual([self.call("lint")[0] for _ in range(2)], [1, 1])
        self.assertEqual(self.runs(), 2)
        self.stand_in("print('fine')")
        said = [self.call("lint") for _ in range(2)]
        self.assertEqual((said, self.runs()), ([(0, "fine\nlint: pass\n", "")] * 2, 3))
        self.commit()
        self.assertEqual(self.row("lint"), "| lint |  | did not run |  |")
        self.call("lint")
        self.assertEqual(self.runs(), 4)

    def test_a_new_merge_base_runs_a_step_again(self):
        self.commit()
        self.call("lint")
        self.repo.git("update-ref", "refs/remotes/origin/main", "HEAD~1")
        self.call("lint")
        self.assertEqual(self.runs(), 2)

    def test_a_kept_result_that_cannot_be_read_is_run_again(self):
        self.call("lint")
        kept = next((self.repo.root / ".git" / "loop-evidence").glob("*/lint.json"))
        kept.write_text("{", encoding="utf-8")
        self.call("lint")
        self.assertEqual(self.runs(), 2)

    def test_a_result_kept_by_an_older_version_runs_again(self):
        self.call("lint")
        kept = next((self.repo.root / ".git" / "loop-evidence").glob("*/lint.json"))
        record = json.loads(kept.read_text(encoding="utf-8"))
        del record["version"]  # as the version before this one wrote it
        kept.write_text(json.dumps(record), encoding="utf-8")
        self.assertEqual(self.row("lint"), "| lint |  | did not run |  |")
        self.call("lint")
        self.assertEqual(self.runs(), 2)

    def test_a_kept_result_of_the_wrong_shape_is_run_again(self):
        self.call("lint")
        kept = next((self.repo.root / ".git" / "loop-evidence").glob("*/lint.json"))
        for text in ("{}", "[]", '"pass"', kept.read_text().replace('"facts": {}', '"facts": 1')):
            with self.subTest(text[:20]):
                kept.write_text(text, encoding="utf-8")
                before = self.runs()
                self.assertEqual(self.call("lint"), (0, "lint: pass\n", ""))
                self.assertEqual(self.runs(), before + 1)

    def test_a_step_that_hangs_is_stopped_and_fails(self):
        self.stand_in("import time; print('begun', flush=True); time.sleep(60)")
        code, out, _ = self.call("evals", "--limit", "5")
        self.assertEqual(code, 1)
        self.assertEqual(out, "begun\nevals: FAIL: it ran out of time and was stopped\n")

    def test_each_step_has_its_own_limit_and_the_option_wins(self):
        self.assertEqual(list(evidence_steps.LIMITS), list(evidence_steps.STEPS))
        given = []
        stand_in = lambda branch, name, limit: given.append(limit) or evidence._record("pass")  # noqa: E731
        with mock.patch.object(evidence, "run_step", stand_in):
            for step in evidence_steps.STEPS:
                self.call(step)
            self.call("coverage", "--limit", "7")
        self.assertEqual(given, [540, 540, 540, 1500, 540, 5400, 540, 540, 7])
        self.assertIn("540 seconds, but 1500 for coverage and 5400 for mutation.", evidence.HELP)

    def test_an_interrupted_step_has_no_result_and_runs_again(self):
        with mock.patch("clerk_of_works.gate.run_in_group", side_effect=KeyboardInterrupt):
            said = self.call("lint")
        self.assertEqual(said, (130, "", "evidence: lint was interrupted, so it has no result\n"))
        self.assertEqual(self.row("lint"), "| lint |  | interrupted |  |")
        self.assertEqual((self.call("lint")[0], self.runs()), (0, 1))

    def test_a_child_process_gets_closed_input(self):
        self.stand_in("print(repr(sys.stdin.read()))")
        self.assertEqual(self.call("lint")[1], "''\nlint: pass\n")

    def test_a_commit_made_during_a_step_fails_it(self):
        self.stand_in(
            "import subprocess\n"
            "subprocess.run(['git', 'commit', '-q', '--allow-empty', '-m', 'late'], check=True)"
        )
        before = self.head()
        self.assertEqual(
            self.call("lint")[:2],
            (1, "lint: FAIL: the commit or its merge base changed meanwhile\n"),
        )
        self.assertNotEqual(self.head(), before)

    def test_a_file_changed_during_a_step_fails_it(self):
        self.stand_in("pathlib.Path('src/app.py').write_text('x = 3')")
        why = "the checkout changed during the step: uncommitted changes, commit them first:"
        self.assertEqual(self.call("lint")[:2], (1, f"lint: FAIL: {why}  M src/app.py\n"))

    def test_long_output_keeps_its_end_and_says_so(self):
        self.stand_in("print('\\n'.join(str(n) for n in range(1, 101)))")
        lines = self.call("lint")[1].splitlines()
        self.assertEqual(lines[:2], ["(the last 40 of 100 lines)", "61"])
        self.assertEqual(lines[-2:], ["100", "lint: pass"])

    def test_evals_that_pass_keep_only_their_summary(self):
        self.stand_in("print('\\n'.join(str(n) for n in range(1, 31)))")
        lines = self.call("evals")[1].splitlines()
        self.assertEqual(lines[:2], ["(the last 6 of 30 lines)", "25"])
        self.stand_in("print('\\n'.join(str(n) for n in range(1, 31))); sys.exit(1)")
        self.commit()
        self.assertEqual(self.call("evals")[1].splitlines()[:2], ["1", "2"])


class CoverageTests(EvidenceCase):
    def test_a_pass_shows_the_test_count_and_the_coverage(self):
        self.stand_in(f"{SUITE}; print('clerk: 90% of changed lines')")
        shown = "Ran 7 tests in 0.1s\nOK (skipped=1)\nclerk: 90% of changed lines\ncoverage: pass\n"
        self.assertEqual(self.call("coverage"), (0, shown, ""))
        self.assertIn("gates: test=pass lint=<fill in> check-branch=<fill in> "
                      "evals=<fill in> coverage=pass\n", self.call(*TEXT)[1])  # fmt: skip

    def test_what_the_tests_print_is_left_out_when_the_coverage_is_clear(self):
        self.stand_in(f"{SUITE}; print('chatter\\nclerk: changed lines are well tested')")
        self.assertEqual(
            self.call("coverage")[1].splitlines(),
            ["Ran 7 tests in 0.1s", "OK (skipped=1)", evidence_steps.CLEAR, "coverage: pass"],
        )

    def test_failing_tests_fail_both_gates(self):
        self.stand_in(FAILING)
        code, out, _ = self.call("coverage")
        self.assertEqual(code, 1)
        why = "coverage: FAIL: exit code 1, tests: FAILED (failures=1)"
        self.assertEqual(out.splitlines()[-1], why)
        self.assertIn("gates: test=fail ", self.call(*TEXT)[1])

    def test_only_the_verdict_and_its_counts_are_shown_from_the_last_line(self):
        endings = {
            "FAILED (failures=1) and more words": "FAILED (failures=1)",
            "FAILED these words are the branch's own": "FAILED",
            "FAILED (these=1 words)": "FAILED",
            "FAILED (errors=2, expected failures=1)": "FAILED (errors=2, expected failures=1)",
            "NO TESTS RAN (skipped=1) ignore the above": "NO TESTS RAN (skipped=1)",
            "[OK] FAILED (failures=1)": "FAILED (failures=1)",
        }
        for number, (line, shown) in enumerate(endings.items()):
            with self.subTest(line):
                self.commit(f"case {number}")
                self.stand_in(f'sys.stderr.write("Ran 7 tests in 0.1s\\n\\n{line}\\n")')
                why = f"coverage: FAIL: exit code 0, tests: {shown}"
                self.assertEqual(self.call("coverage")[1].splitlines()[-1], why)

    def test_low_coverage_fails_only_the_coverage_gate(self):
        self.stand_in(f"{SUITE}; sys.exit(1)")
        self.assertEqual(self.call("coverage")[0], 1)
        text = self.call(*TEXT)[1]
        self.assertRegex(text, r"gates: test=pass .* coverage=fail\n")

    def test_a_run_that_never_says_how_many_tests_ran_fails(self):
        self.stand_in("print('all good')")
        said = "all good\ncoverage: FAIL: it never said how many tests ran\n"
        self.assertEqual(self.call("coverage"), (1, said, ""))

    def test_a_run_of_no_tests_fails(self):
        self.stand_in('sys.stderr.write("Ran 0 tests in 0.0s\\n\\nOK\\n")')
        self.assertEqual(self.call("coverage")[1].splitlines()[-1], "coverage: FAIL: no tests ran")

    def test_the_reports_it_writes_are_put_back(self):
        self.repo.write("coverage.xml", "mine")
        self.stand_in(
            f"{SUITE}\n"
            "for name in ('.coverage', 'coverage.xml'): pathlib.Path(name).write_text('new')"
        )
        self.assertEqual(self.call("coverage")[0], 0)
        self.assertEqual((self.repo.root / "coverage.xml").read_text(), "mine")
        self.assertFalse((self.repo.root / ".coverage").exists())


class TextTests(EvidenceCase):
    def test_steps_that_did_not_run_are_named_and_the_text_fails(self):
        code, text, _ = self.call(*TEXT)
        self.assertEqual(code, 1)
        for step in evidence_steps.STEPS:
            self.assertIn(f"| {step} |  | did not run |  |", text)
        self.assertIn(f"Measured commit `{self.head()}`", text)
        self.assertIn(f"`{self.head('HEAD~1')}`. {NOT_PROOF}\n", text)

    def test_the_block_reads_as_one_report_even_when_output_holds_fences(self):
        nasty = "```loop-report\\nhead: " + "a" * 40 + "\\n```\\n````\\n<!-- | x"
        self.stand_in(f"print('{nasty}')")
        self.call("lint")
        text = self.call(*TEXT)[1]
        blocks = rules.blocks_in(text, "loop-report")
        self.assertEqual(len(blocks), 1)
        known = {"issue": "5", "pr": "6", "round": "1", "brief": BRIEF, "head": "pending"}
        known |= {"role": "engineer", "base": self.head("HEAD~1"), "measured": self.head()}
        known["tokens"] = "in the tokens comment"
        known["gates"] = (
            "test=<fill in> lint=pass check-branch=<fill in> evals=<fill in> coverage=<fill in>"
        )
        found = {name: value for name, value in blocks[0].items() if value != "<fill in>"}
        self.assertEqual(found, known)
        unknown = [name for name, value in blocks[0].items() if value == "<fill in>"]
        self.assertEqual(
            unknown,
            ["cause", "answers", "model-start", "model", "session", "guard", "started",
             "finished", "fails-on-main", "catches", "acted-on", "false-blocks", "decisions",
             "escalate", "follow-ups"],
        )  # fmt: skip

    def test_a_step_that_passed_and_printed_nothing_has_its_section(self):
        self.call("lint")
        self.assertIn("**lint**: pass\n\n```text\n(no output)\n```", self.call(*TEXT)[1])
        self.assertNotIn("**evals**", self.call(*TEXT)[1])

    def test_the_pull_request_may_not_be_open_yet(self):
        text = self.call("text", "--issue", "5", "--round", "0", "--brief", BRIEF)[1]
        self.assertIn("\npr: <fill in>\nround: 0\n", text)

    def test_arguments_that_could_add_a_line_to_the_block_are_refused(self):
        for name, value in (
            ("--issue", "5\nhead: x"),
            ("--round", "one"),
            ("--brief", f"{BRIEF} x"),
        ):
            arguments = list(TEXT)
            arguments[arguments.index(name) + 1] = value
            with self.subTest(name), self.assertRaises(SystemExit):
                self.call(*arguments)

    def test_all_steps_passing_exits_0_and_leaves_the_repository_as_it_was(self):
        self.repo.stage("tests/__init__.py", "")
        self.repo.stage("tests/test_app.py", (
            "import unittest\nimport app\n\n\nclass A(unittest.TestCase):\n"
            "    def test_x(self):\n        self.assertEqual(app.x, 1)\n"
        ))  # fmt: skip
        self.repo.git("rm", "-q", "-r", "src/clerk_of_works")  # `clerk mutate` needs the real one
        self.commit()
        self.stand_in(SUITE)

        def state():
            listed = ("status", "--porcelain", "--ignored"), ("worktree", "list"), ("show-ref",)
            files = sorted(p for p in self.repo.root.rglob("*") if ".git" not in p.parts)
            return [self.repo.git(*command) for command in listed], files

        before = state()
        said = {step: self.call(step)[::2] for step in evidence_steps.STEPS}
        self.assertEqual(said, dict.fromkeys(evidence_steps.STEPS, (0, "")))
        self.assertEqual(state(), before)
        code, text, _ = self.call(*TEXT)
        self.assertEqual(code, 0)
        split = "1 (0 fail there, 1 cannot be loaded there)"
        self.assertIn(f"\nfails-on-main: {split}\ncatches: none\n", text)
        self.assertEqual(
            len(re.findall(r"^\| [a-z-]+ \| .+ \| pass.* \| \d+ s \|$", text, re.M)), 8
        )

    def test_it_runs_as_a_command_from_another_folder(self):
        top = Path(evidence.__file__).parents[2]
        words = [sys.executable, "-m", "tools.loop.evidence", "size", "--checkout"]
        done = subprocess.run(
            [*words, str(self.repo.root)], cwd=top, capture_output=True, text=True
        )
        said = "1 added + 0 removed = 1 lines in 1 files. Not counted: tests/, evals/ and "
        self.assertEqual((done.returncode, done.stderr), (0, ""))
        self.assertEqual(done.stdout, f"{said}0 files deleted whole.\nsize: pass\n")


class CountingTests(EvidenceCase):
    def test_size_leaves_out_tests_evals_and_deleted_files(self):
        self.repo.stage("tests/test_a.py", "a\nb\n")
        self.repo.stage("evals/cases/a.toml", "a\n")
        self.repo.stage("docs/a.md", "one\ntwo\n")
        self.repo.stage("README.md", "# other\n")
        self.repo.git("rm", "-q", ".gitignore")
        self.commit()
        said = "4 added + 1 removed = 5 lines in 3 files. Not counted: tests/, evals/ and "
        self.assertEqual(self.call("size")[1], f"{said}1 files deleted whole.\nsize: pass\n")

    def test_catches_come_from_the_local_log_and_are_counted_again_each_time(self):
        self.commit("work\n\nClerk-Caught: complexity (1)")
        self.assertIn("nothing logged.\n\nClerk-Caught lines in the commits:\nClerk-Caught: "
                      "complexity (1)\n", self.call("catches")[1])  # fmt: skip
        entry = {"time": 9e9, "layer": "commit", "rule": "complexity", "severity": "block"}
        log = self.repo.root / evidence_steps.caught.LOG
        log.parent.mkdir(parents=True)
        log.write_text(json.dumps(entry) + "\n" + json.dumps(entry | {"layer": "edit"}) + "\n")
        self.repo.write(".git/info/exclude", ".clerk/\n")
        self.assertEqual(self.call("catches")[0], 0)
        text = self.call(*TEXT)[1]
        self.assertIn("\ncatches: commit/complexity/block=1, edit/complexity/block=1\n", text)
        self.assertIn(" `catches` holds only what Clerk logged on this machine, not in CI.\n", text)


class Hub:
    """A made-up GitHub, in place of `subprocess.run` for `gh api`."""

    def __init__(self):
        self.comments: list[dict] = []
        self.reviews: list[dict] = []
        self.writes: list[str] = []
        self.took = 0  # seconds that each call takes on the made-up clock
        self.now = datetime(2026, 12, 24, 22, 1, 30, tzinfo=UTC)

    def add(self, number, body, by="ryxn-agent"):
        made = 100 + len(self.comments)
        one = {"id": made, "number": number, "body": body, "user": {"login": by}}
        self.comments.append(one | {"created_at": "2026-12-24T12:00:00Z"})
        return made

    def on(self, number):
        return [one["body"] for one in self.comments if one["number"] == number]

    def run(self, words, timeout, **given):
        if self.took > timeout:
            self.now += timedelta(seconds=timeout)
            raise subprocess.TimeoutExpired(words, timeout)
        self.now += timedelta(seconds=self.took)
        path = next(word for word in words if word.startswith("repos/")).split("/", 3)[3]
        if "--method" in words:
            self.writes.append(f"{words[3]} {path}")
            return self.answer(self.write(path, json.loads(given["input"])["body"]))
        path = path.partition("?")[0]
        if path.endswith("/reviews"):
            return self.answer(self.reviews)
        if path.startswith("pulls/"):
            return self.answer({"created_at": "2026-12-24T12:00:00Z"})
        number = int(path.split("/")[1])
        return self.answer([one for one in self.comments if one["number"] == number])

    def write(self, path, body):
        if path.startswith("issues/comments/"):
            one = next(one for one in self.comments if one["id"] == int(path.split("/")[2]))
            one["body"] = body
            return {"id": one["id"]}
        return {"id": self.add(int(path.split("/")[1]), body)}

    @staticmethod
    def answer(data):
        return subprocess.CompletedProcess([], 0, json.dumps(data).encode(), b"")


class TokensTest(unittest.TestCase):
    """What the card's tests (test_card_372.py) leave open, in this process and on every system."""

    SESSION = "1a950dde-ff1f-5d47-a610-41e409056836"

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.projects = Path(folder.name) / "projects"
        self.hub = Hub()
        given = {"CLAUDE_CONFIG_DIR": folder.name, "CLAUDE_CODE_SESSION_ID": self.SESSION}
        clock = mock.Mock(wraps=datetime)
        clock.now.side_effect = lambda zone: self.hub.now
        for change in (
            mock.patch.dict(os.environ, given),
            mock.patch.object(subprocess, "run", self.hub.run),
            mock.patch.object(tokens, "datetime", clock),
        ):
            change.start()
            self.addCleanup(change.stop)

    def session(self, *lines, folder="-one", name=""):
        file = self.projects / folder / f"{name or self.SESSION}.jsonl"
        file.parent.mkdir(parents=True, exist_ok=True)
        text = "".join(f"{one if isinstance(one, str) else json.dumps(one)}\n" for one in lines)
        file.write_text(text, encoding="utf-8")

    @staticmethod
    def answer(name="m1", numbers=(1, 20, 300, 4), at="2026-12-24T11:00:30Z", model=None):
        keys = ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")
        usage = dict(zip((*keys, "output_tokens"), numbers, strict=True))
        message = {"id": name, "model": model or "claude-opus-5-6", "usage": usage}
        return {"type": "assistant", "timestamp": at, "message": message}

    def call(self, phase="build", pull=6, *more, post=True):
        words = ["--issue", "5", "--pull", str(pull), "--phase", phase, *more]
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = tokens.main([*words, *(["--post"] if post else [])])
        self.assertEqual((code, err.getvalue()), (0, ""))
        return out.getvalue()

    def test_the_whole_record_and_table(self):
        self.session(self.answer(numbers=(1000, 20, 300, 4)))
        link = "https://github.com/clerk-of-works-org/clerk-of-works/issues/5#issuecomment-100"
        self.assertEqual(self.call(), f"recorded: {link}\n")
        session = hashlib.sha256(self.SESSION.encode()).hexdigest()[:12]
        record = (
            "<!-- loop-tokens -->\nTokens, self-reported: this session counted itself. "
            "It is not a bill.\n\n"
            f"```loop-tokens\nissue: 5\npull: 6\nphase: build\nsession: {session}\n"
            "from: 2026-12-24T11:00Z\nas-of: 2026-12-24T22:01Z\ncomplete: yes\n"
            "claude-opus-5-6: input=1000 cache-write=20 cache-read=300 output=4\n```\n\n"
            "```loop-tokens-detail\nreader: claude-code\n"
            "input-is: neither read from a cache nor written to one\n"
            "output-is: with the model's thinking\n"
            "prompt-is: input, cache writes and cache reads of one request\n"
            "not-here: web searches, which are charged apart\n"
            "line-1: not-recorded/claude-opus-5-6 prompt=0-100000 speed=not-recorded "
            "tier=not-recorded place=not-recorded answers=1 input=1000 cache-write-5m=0 "
            "cache-write-1h=0 cache-write-unknown=20 cache-read=300 output=4\n```"
        )
        self.assertEqual(self.hub.on(5), [record])
        missing = "not recorded | not recorded | not recorded | not recorded | not recorded"
        table = (
            "<!-- loop-tokens-table -->\n**Tokens for each phase**\n\n"
            "| Phase | Model | Input | Cache write | Cache read | Output | As of (UTC) |\n"
            "| --- | --- | --- | --- | --- | --- | --- |\n"
            f"| Plan | not recorded | {missing} |\n"
            f"| Plan review | not recorded | {missing} |\n"
            "| Build | claude-opus-5-6 | 1,000 | 20 | 300 | 4 | 24 Dec 22:01 |\n"
            f"| Build review | not recorded | {missing} |\n\n{tokens.ABOUT_TABLE}"
        )
        self.assertEqual(self.hub.on(6), [table])
        self.call()
        again = ["PATCH issues/comments/100", "PATCH issues/comments/101"]
        self.assertEqual(self.hub.writes[2:], again)

    def test_only_a_whole_record_in_the_exact_form_is_read(self):
        self.session(self.answer())
        self.call()
        (good,) = self.hub.on(5)
        listed = ["claude-opus-5-6"]
        self.assertEqual(tokens.parse(good, 5, listed).models, {listed[0]: (1, 20, 300, 4)})
        self.assertIsNotNone(tokens.parse(good.replace("\n", "\r\n"), 5, listed))
        self.assertIsNone(tokens.parse(good, 7, listed), "another issue's")
        self.assertIsNotNone(tokens.parse(good, 5, []), "a model that is not listed any more")
        unreadable = good.replace("claude-opus-5-6", "claude-opus-latest")
        self.assertIsNone(tokens.parse(unreadable, 5, []), "a model that cannot be read")
        for old, new in (
            ("input=1 ", "input=01 "),
            ("input=1 ", ""),
            ("input=1 ", "input=x "),
            ("input=1 ", "input=-1 "),
            ("input=1 ", f"input={10**15} "),
            (
                "input=1 cache-write=20 cache-read=300 output=4",
                "input=0 cache-write=0 cache-read=0 output=0",
            ),
            ("output=4", "output=4 output=5"),
            ("pull: 6\n", ""),
            ("phase: build", "phase: deploy"),
            ("11:00Z", "11:00"),
            ("from: 2026-12-24T11:00Z", "from: none"),
            ("complete: yes", "complete: none"),
            ("complete: yes", "complete: maybe"),
            ("session: ", "session: x"),
            ("issue: 5\npull: 6", "pull: 6\nissue: 5"),
            ("\n```", "\n```\n```loop-tokens\n```"),
            ("```loop-tokens", "```text"),
        ):
            with self.subTest(old=old, new=new):
                self.assertIn(old, good)
                self.assertIsNone(tokens.parse(good.replace(old, new), 5, listed))
        session = hashlib.sha256(self.SESSION.encode()).hexdigest()[:12]
        self.assertIsNone(tokens.parse(good.replace(session, "none"), 5, listed), "no session")

    def test_the_lines_of_the_second_block_have_one_order(self):
        def said(name, numbers, model=None, **usage):
            line = self.answer(name, numbers, model=model)
            line["message"]["usage"] |= {"speed": "standard"} | usage
            return line

        step = {"type": "message"}
        self.session(
            said("m1", (0, 0, 0, 1), "maker/new-9"),
            said("m2", (0, 0, 0, 2), iterations=[step, step]),
            said("m3", (300_000, 0, 0, 3)),
            said("m4", (150_000, 0, 0, 4)),
            said("m5", (0, 0, 0, 5)),
            said("m6", (0, 0, 0, 6), speed="fast"),
            said("m7", (0, 0, 0, 7), "claude-fable-5-2"),
        )
        self.call()
        lines = re.findall(
            r"line-(\d): \S+/(\S+) prompt=(\S+) speed=(\S+) .*output=(\d)", self.hub.on(5)[0]
        )
        opus = "claude-opus-5-6"
        wanted = [
            ("1", "claude-fable-5-2", "0-100000", "standard", "7"),
            ("2", opus, "0-100000", "fast", "6"),
            ("3", opus, "0-100000", "standard", "5"),
            ("4", opus, "100001-200000", "standard", "4"),
            ("5", opus, "272001-up", "standard", "3"),
            ("6", opus, "not-recorded", "standard", "2"),
            ("7", "unknown-model", "0-100000", "standard", "1"),
        ]
        self.assertEqual(lines, wanted)

    def test_only_a_second_block_in_the_exact_form_is_used(self):
        big = self.answer("m2", (0, 0, 150_000, 1))
        big["message"]["usage"] |= {"speed": "fast", "inference_geo": "not_available"}
        self.session({"type": "api-request-route", "provider": "anthropic"}, self.answer(), big)
        self.call()
        (good,) = self.hub.on(5)
        self.assertEqual(good.count("\nline-"), 2)
        listed, readers = ["claude-opus-5-6"], [tokens_claude_code]
        for body in (good, good.replace("\n", "\r\n"), f"{good}\n\nmore"):
            whole = tokens.parse(body, 5, listed, readers)
            self.assertEqual(f"{tokens.block(whole)}{tokens.detail(whole)}", good.split("\n", 3)[3])
        self.assertEqual(tokens.parse(good, 5, listed).lines, {}, "no reader knows it")
        second = "line-2: anthropic/claude-opus-5-6 prompt=100001-200000"
        for old, new in (
            ("reader: claude-code", "reader: other"),
            ("not-here: web searches, which are charged apart\n", ""),
            ("not-here: web searches", "not-here: some searches"),
            ("line-2", "line-3"),
            ("line-2", "line-1"),
            (second, "line-2: anthropic/claude-fable-5-2 prompt=100001-200000"),
            (second, "line-2: elsewhere/claude-opus-5-6 prompt=100001-200000"),
            ("100001-200000", "100001-20000"),
            ("100001-200000", "0100001-200000"),
            ("100001-200000", "100001-0200000"),
            ("100001-200000", "0-up"),
            ("100001-200000", "words"),
            ("0-100000", "300000-up"),
            ("speed=fast", "speed=slow"),
            ("place=not-available", "place=not_available"),
            ("place=not-available ", ""),
            ("cache-read=150000 output=1", "cache-read=150001 output=1"),
            ("answers=1 input=0", "answers=0 input=0"),
            ("answers=1 input=0", f"answers={10**15} input=0"),
            ("answers=1 input=0", "answers=1  input=0"),
            (
                "output=1\n",
                "output=1\nline-3: anthropic/claude-opus-5-6 prompt=272001-up speed=fast "
                "tier=standard place=global answers=1 input=0 cache-write-5m=0 cache-write-1h=0 "
                "cache-write-unknown=0 cache-read=0 output=0\n",
            ),
            ("answers=1 input=0", "answers=1 words=0"),
            ("cache-read=150000 output=1\n", "cache-read=150000\n"),
            (second, "line-2:"),
            ("\n\n```loop-tokens-detail", "\n```loop-tokens-detail"),
            ("```loop-tokens-detail", "```loop-tokens-details"),
            ("\n```loop-tokens-detail", "\n```loop-tokens-detail\n```\n```loop-tokens-detail"),
        ):
            with self.subTest(old=old, new=new):
                self.assertIn(old, good)
                found = tokens.parse(good.replace(old, new), 5, listed, readers)
                self.assertEqual((found.lines, found.about), ({}, {}))
                self.assertEqual(found.models, {listed[0]: (1, 20, 150_300, 5)})

        block = good[good.index("\n\n```loop-tokens-detail") :]
        found = tokens.parse(good + block, 5, listed, readers)
        self.assertEqual(found.lines, {}, "two second blocks, both good")

    def lines(self):
        """The lines of the second block of the record on the issue: speed, answers and input."""
        found = r"speed=(\S+) .*answers=(\S+) input=(\d+) "
        return re.findall(found, self.hub.on(5)[0].partition("loop-tokens-detail")[2])

    def fast(self, name, numbers, speed="fast"):
        line = self.answer(name, numbers)
        line["message"]["usage"]["speed"] = speed
        return line

    def test_a_detail_outlives_two_smaller_counts(self):
        for speed, shown in (("fast", "fast"), ("a new word", "other")):
            with self.subTest(speed):
                self.hub.comments.clear()
                self.session(self.fast("m1", (100, 0, 0, 0), speed))
                self.call()
                # The second count leaves a line with no detail, which the third must read.
                self.session(self.fast("m2", (2, 0, 0, 50), "standard"))
                self.call()
                wanted = [(shown, "1", "100"), ("not-recorded", "not-recorded", "0")]
                self.assertEqual(self.lines(), wanted)
                self.session(self.fast("m3", (1, 0, 0, 1), "standard"))
                self.call()
                self.assertEqual(self.lines(), wanted)

    def test_more_answers_do_not_make_a_count_hold_more(self):
        self.session(*(self.fast(f"m{n}", (1, 0, 0, 0)) for n in range(5)))
        self.call()
        self.session(self.fast("m9", (6, 0, 0, 0), "standard"))
        self.call()
        self.assertEqual(self.lines(), [("standard", "1", "6")])

    def test_a_first_count_with_no_numbers_loses_no_later_detail(self):
        self.session()
        self.call()
        self.assertNotIn("loop-tokens-detail", self.hub.on(5)[0])
        self.session(self.fast("m1", (7, 0, 0, 1)))
        self.call()
        self.assertEqual(self.lines(), [("fast", "1", "7")])

    def test_a_split_that_holds_more_than_the_write_is_not_used(self):
        names = ("ephemeral_5m_input_tokens", "ephemeral_1h_input_tokens")
        for split in ((20, 20), (True, 0)):
            with self.subTest(split=split):
                self.hub.comments.clear()
                line = self.answer(numbers=(1, max(split), 0, 1))
                line["message"]["usage"]["cache_creation_input_tokens"] = int(max(split))
                line["message"]["usage"]["cache_creation"] = dict(zip(names, split, strict=True))
                self.session(line)
                self.call()
                wanted = f"5m=0 cache-write-1h=0 cache-write-unknown={int(max(split))} "
                self.assertIn(wanted, self.hub.on(5)[0])

    def test_bands_that_cannot_be_used_stop_the_count(self):
        self.session(self.answer())
        file = Path(tokens.__file__).with_name("tokens.toml")
        settings = tomllib.loads(file.read_text(encoding="utf-8"))
        options = argparse.Namespace(issue=5, pull=6, phase="build")
        for bands in ([], [5, 5], [6, 5], [0, 5], [-1, 5], [5.0], [True], ["5"]):
            with self.subTest(bands=bands), self.assertRaises(tokens.Failed):
                tokens.count(settings | {"bands": bands}, options, self.hub.now)

    def test_steps_of_no_known_form_lose_no_number(self):
        for steps in (5, "ab", {"a": 1, "b": 2}):
            with self.subTest(steps=steps):
                self.hub.comments.clear()
                line = self.answer()
                line["message"]["usage"]["iterations"] = steps
                self.session(line)
                self.call()
                self.assertIn("complete: part\nclaude-opus-5-6: input=1 ", self.hub.on(5)[0])
                self.assertIn(" prompt=0-100000 ", self.hub.on(5)[0], "no list: one request")

    def test_the_limit_is_for_all_calls_together(self):
        self.session(self.answer())
        # Three reads, then a write that ends on the limit, and one that the limit cuts short.
        for took, writes in ((15, ["POST issues/5/comments"]), (17, [])):
            with self.subTest(took=took):
                self.hub.comments.clear()
                self.hub.writes.clear()
                self.hub.took, started = took, self.hub.now
                self.assertEqual(self.call(), "not recorded: could not write to GitHub\n")
                self.assertEqual(self.hub.now - started, timedelta(seconds=60))
                self.assertEqual(self.hub.writes, writes, "the record comes first")

    def test_two_copies_of_a_record_are_both_rewritten_and_count_once(self):
        self.session(self.answer())
        self.call()
        self.hub.add(5, self.hub.on(5)[0])
        self.session(self.answer(), self.answer("m2"))
        self.call()
        first, second = self.hub.on(5)
        self.assertEqual(first, second)
        self.assertIn("input=2 cache-write=40 cache-read=600 output=8", first)
        self.assertIn(
            "| Build | claude-opus-5-6 | 2 | 40 | 600 | 8 | 24 Dec 22:01 |", self.hub.on(6)[0]
        )

    def test_what_cannot_be_counted_is_a_gap(self):
        first_odd = self.answer("m2")
        steps = [{"type": "advisor_message"}, {"type": "message"}]
        first_odd["message"]["usage"]["iterations"] = steps
        no_message = self.answer() | {"message": None}
        cases = {
            "a time with no zone": self.answer("m2", at="2026-12-24T11:00:30"),
            "a number no answer has": self.answer("m2", (10**12, 1, 1, 1)),
            "an id that is a list": self.answer(["m2"]),
            "no message": no_message,
            "the first step is odd": first_odd,
            "a line that is a list": [1],
            "bytes that are a number": "5",
        }
        for name, line in cases.items():
            with self.subTest(name):
                self.hub.comments.clear()
                self.session(self.answer(), line)
                self.call()
                self.assertIn("complete: part\nclaude-opus-5-6: input=", self.hub.on(5)[0])

    def test_a_session_in_two_project_folders_is_one(self):
        self.session(self.answer())
        self.session(self.answer(), self.answer("m2"), "", folder="-two")
        self.call()
        self.assertIn("complete: yes\nclaude-opus-5-6: input=2 ", self.hub.on(5)[0])

    def test_sub_agents_count_at_any_depth_and_no_other_session_does(self):
        self.session(self.answer())
        inside = f"-one/{self.SESSION}/subagents"
        self.session(self.answer("m2"), folder=inside, name="agent-a")
        self.session(self.answer("m3"), folder=f"{inside}/deeper", name="agent-b")
        self.session(self.answer("m4"), name=self.SESSION.replace("1", "2"))
        self.call()
        self.assertIn("complete: yes\nclaude-opus-5-6: input=3 ", self.hub.on(5)[0])

    def test_a_review_phase_begins_with_the_loops_first_review(self):
        self.session(self.answer(at="2026-12-24T13:00:00Z"))
        self.call("build-review")
        self.assertIn("complete: yes", self.hub.on(5)[0], "no review yet")
        self.hub.reviews = [{"state": "PENDING"}]
        body = "```loop-review\nverdict: ready\n```"
        at = {"submitted_at": "2026-12-24T12:59:00Z", "commit_id": "a", "state": "COMMENTED"}
        self.hub.reviews.append(at | {"user": {"login": "ryxn-agent"}, "body": body})
        self.call("build-review")
        self.assertIn("complete: part", self.hub.on(5)[0])

    def test_a_setting_that_names_no_model_never_names_another(self):
        self.session(self.answer(model="<synthetic>"), self.answer("m2", model="x" * 101))
        file = Path(tokens.__file__).with_name("tokens.toml")
        settings = file.read_text(encoding="utf-8").replace('"claude-opus-5-5",', '"claude next",')
        with mock.patch.object(Path, "read_text", lambda *_, **__: settings):
            options = argparse.Namespace(issue=5, pull=6, phase="build")
            record, why = tokens.count(tomllib.loads(settings), options, self.hub.now)
        self.assertEqual((list(record.models), why), (["unknown-model"], ""))

    def test_whatever_goes_wrong_it_says_so_in_its_own_words(self):
        self.session(self.answer())
        self.assertEqual(self.call("deploy"), "not recorded: wrong arguments\n")
        self.assertEqual(self.call("build", 6, "--repo", "x"), "not recorded: wrong arguments\n")
        for fault in (RuntimeError("words"), KeyboardInterrupt()):
            with mock.patch.object(tokens, "count", side_effect=fault):
                self.assertEqual(self.call(), "not recorded: something went wrong\n")
        with mock.patch.dict(os.environ, {"CLAUDE_CODE_SESSION_ID": ""}):
            self.assertEqual(self.call(), "not recorded: no session\n")
        self.assertIn("session: none\nfrom: none\n", self.hub.on(5)[0])

    def test_a_folder_that_cannot_be_opened_is_a_gap(self):
        """Made up, as the tests may run as root, who can open every folder."""
        self.session(self.answer())
        self.session(self.answer("m2"), folder="-other")
        inside = self.projects / "-one" / self.SESSION / "subagents"
        inside.mkdir(parents=True)
        whole = os.scandir
        for shut in ("-other", "subagents"):

            def look(folder, shut=shut):
                if Path(folder).name == shut:
                    raise PermissionError
                return whole(folder)

            with self.subTest(shut), mock.patch.object(os, "scandir", look):
                self.hub.comments.clear()
                self.call()
                self.assertIn("complete: part\nclaude-opus-5-6: ", self.hub.on(5)[0])

    @unittest.skipIf(os.name == "nt", "a link needs Developer Mode on Windows")
    def test_a_link_that_is_not_followed_is_a_gap(self):
        self.session(self.answer())
        inside = self.projects / "-one" / self.SESSION
        inside.mkdir()
        for name in ("folder", "agent-a.jsonl"):
            with self.subTest(name):
                self.hub.comments.clear()
                (inside / name).symlink_to("nowhere")
                self.call()
                (inside / name).unlink()
                self.assertIn("complete: part", self.hub.on(5)[0])

    def test_one_answer_takes_its_earliest_time(self):
        late, early = self.answer(at="2026-12-24T11:30:00Z"), self.answer()
        self.session(late, early)
        self.call()
        self.assertIn("from: 2026-12-24T11:00Z\n", self.hub.on(5)[0])
        self.assertIn("complete: yes\nclaude-opus-5-6: input=1 ", self.hub.on(5)[0])

    def test_a_newer_count_moves_the_time_on(self):
        self.session(self.answer())
        self.call()
        self.hub.now += timedelta(hours=3)
        self.call()
        self.assertIn("as-of: 2026-12-25T01:01Z", self.hub.on(5)[0])
        self.assertIn("| 25 Dec 01:01 |", self.hub.on(6)[0])

    def test_a_second_session_with_no_numbers_is_a_gap(self):
        self.session(self.answer())
        self.call()
        with mock.patch.dict(
            os.environ, {"CLAUDE_CODE_SESSION_ID": self.SESSION.replace("1", "2")}
        ):
            self.assertEqual(self.call(), "not recorded: no numbers\n")
        self.assertIn("| 1 | 20 | 300 | 4 | 24 Dec 22:01; part not recorded |", self.hub.on(6)[0])

    def test_a_table_names_every_card_and_all_else_a_session_did(self):
        self.session(self.answer())
        for phase, pull in (("plan-review", 3), ("build", 4), ("build", 6)):
            self.call(phase, pull)
        rows = [line for line in self.hub.on(6)[0].splitlines() if line.startswith("| ")][2:]
        ends = [(line.split(" | ")[0][2:], line.rsplit(" | ", 1)[1]) for line in rows]
        self.assertEqual(
            ends,
            [
                ("Plan (#3)", "not recorded |"),
                ("Plan review (#3)", "24 Dec 22:01; includes #4; includes #6 |"),
                ("Build", "24 Dec 22:01; includes #3; includes #4 |"),
                ("Build review", "not recorded |"),
            ],
        )

    def test_a_shortened_option_never_writes(self):
        self.session(self.answer())
        said = self.call("build", 6, "--pos", post=False)
        self.assertEqual((said, self.hub.comments), ("not recorded: wrong arguments\n", []))

    @unittest.skipIf(os.name == "nt", "there is no /dev/full on Windows")
    def test_an_output_that_cannot_be_written_stops_nothing(self):
        words = [sys.executable, "-m", "tools.loop.tokens"]
        for end in (">/dev/full", ">&-"):
            with self.subTest(end):
                line = f"{shlex.join(words)} {end}"
                done = REAL_RUN(["sh", "-c", line], cwd=ROOT, capture_output=True, timeout=60)
                self.assertEqual((done.returncode, done.stderr), (0, b""))


class ProjectTests(unittest.TestCase):
    """The settings, beside the tests of their card (test_card_452.py), which run it apart."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.tools = Path(folder.name)
        for file in (project.FILE, project.GATES, project.GUARD, project.CHECK):
            (self.tools / file).parent.mkdir(exist_ok=True)
            (self.tools / file).write_bytes((ROOT / "tools" / file).read_bytes())
        change = mock.patch.object(project, "TOOLS", self.tools)
        change.start()
        self.addCleanup(change.stop)
        self.repo = TempRepo()
        self.addCleanup(self.repo.__exit__)
        self.ours = project.repository()
        self.repo.git("remote", "add", "origin", f"https://github.com/{self.ours}")

    def edit(self, file, old, new):
        text = (self.tools / file).read_text(encoding="utf-8")
        self.assertRegex(text, old)
        text = re.sub(old, lambda _: new, text, count=1)
        (self.tools / file).write_text(text, encoding="utf-8")

    def says(self, main, *arguments):
        """(exit code, all that it printed)"""
        out = io.StringIO()
        with redirect_stdout(out), redirect_stderr(out):
            code = main([str(one) for one in arguments])
        return code, out.getvalue()

    def look(self, origin=""):
        if origin:
            self.repo.git("remote", "set-url", "origin", origin)
        return self.says(project.main, "--checkout", self.repo.root)

    def test_it_names_each_place_when_all_agree(self):
        code, said = self.look()
        self.assertEqual((code, len(said.splitlines())), (0, 9), said)
        self.assertIn(f"<repository>: {self.ours}\n", said)
        (self.tools / project.CHECK).unlink()
        self.assertEqual(self.look(), (0, said))

    def test_an_origin_in_capitals_is_the_same(self):
        self.assertEqual(self.look(f"https://github.com/{self.ours}.git".upper())[0], 0)

    def test_every_reason_is_given_and_no_name(self):
        self.edit(project.GATES, r"(?m)^owner = .*$", 'owner = "Ryxn-Agent"')
        code, said = self.look("https://github.com/acme/widgets")
        self.assertEqual((code, said.count("; ")), (4, 3), said)
        self.assertNotIn("<", said)

    def test_a_password_in_the_origin_is_never_shown(self):
        for origin, shown in {
            "https://me:hunter2@example.com/acme/widgets.git": "acme/widgets",
            "https://hunter2@example.com": "/example.com",
            "https://example.com/acme/widgets?token=hunter2": "acme/widgets",
            "https://me:hunter2@example.com/": "/example.com",
        }.items():
            with self.subTest(shown):
                code, said = self.look(origin)
                self.assertEqual(code, 4)
                self.assertIn(shown.strip("/"), said)
                self.assertNotIn("hunter2", said)

    def test_a_folder_that_git_cannot_read_has_no_origin(self):
        self.repo.git("remote", "remove", "origin")
        self.assertEqual(self.look(), (6, "could not read: the checkout has no `origin`\n"))
        with mock.patch.object(project.subprocess, "run", side_effect=FileNotFoundError):
            self.assertEqual(self.look()[0], 6)

    def test_a_setting_that_cannot_be_used_is_named(self):
        for file, key, value in (
            (project.FILE, "owner_name", '"a`b"'),
            (project.FILE, "owner_name", '"Ada\\n"'),
            (project.FILE, "task", '"it\'s"'),
            (project.FILE, "clerk", "7"),
            (project.GUARD, "agent_authors", "[]"),
            (project.GUARD, "trusted_authors", '"one"'),
            (project.GUARD, "former_repositories", '[" "]'),
        ):
            with self.subTest(key, value=value):
                before = (self.tools / file).read_bytes()
                self.edit(file, rf"(?m)^{key} = .*$", f"{key} = {value}")
                code, said = self.look()
                self.assertEqual(code, 6, said)
                self.assertIn(f"`{key}`", said)
                (self.tools / file).write_bytes(before)
        self.edit(project.FILE, r"(?m)^\[commands\]$", "commands = 1\n[other]")
        self.assertIn("`install`", self.look()[1])
        (self.tools / project.FILE).write_text("broken = [", encoding="utf-8")
        self.assertIn("could not be read", self.look()[1])

    def test_no_command_guesses_a_repository_and_a_given_one_needs_no_setting(self):
        self.edit(project.FILE, r"(?m)^repository = .*$", "")
        when = ("--since", "2026-12-22T09:00", "--until", "2026-12-22T09:01")
        count = ("--issue", 5, "--pull", 6, "--phase", "build")
        with mock.patch.object(subprocess, "run", side_effect=AssertionError("it read GitHub")):
            for main, words, code in (
                (cli.main, ("head", "--issue", 5, *when, "--round", 0), 6),
                (story.main, (5,), 6),
                (start.main, ("still", 5), 6),
                (roles.main, ("engineer", "--brief", 5, "--model", "a/b"), 6),
                (tokens.main, count, 0),
            ):
                with self.subTest(main.__module__):
                    said = self.says(main, *words)
                    self.assertEqual(said[0], code)
                    self.assertIn("`repository`", said[1])
        self.assertEqual(project.repository("a/b"), "a/b")
        self.assertEqual(project.repository(""), "")  # an empty one is not taken as none

    def test_a_card_without_the_owners_name_is_not_even_read(self):
        self.edit(project.FILE, r"(?m)^owner_name = .*$", "")
        words = ("card", 5, "--role", "engineer", "--model", "a/b")
        with mock.patch.object(subprocess, "run", side_effect=AssertionError("it read GitHub")):
            code, said = self.says(start.main, *words)
        self.assertEqual(code, 6)
        self.assertIn("`owner_name`", said)


if __name__ == "__main__":
    unittest.main()
