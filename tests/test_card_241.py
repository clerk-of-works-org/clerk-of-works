"""The card for issue #241 (work/241/card.md), as tests. The marked ones fail today, because a
merge brings a task's notes to main for good; the marks come off in the pull request that builds
it. Each runs `clerk` as its own program, in clones of a shared repository."""

import json
import os
import re
import subprocess
import sys
import unittest
from pathlib import Path

from clerk_of_works import people
from tests.helpers import SH, TeamRepos, TempRepo

ROOT = Path(__file__).resolve().parents[1]
OURS = ("CLAUDE", "CLERK", "GIT_", *people.MARKERS)  # what an agent's shell or a hook adds
FILES = ["feature-list.json", "open-questions.md", "progress.md", "scope.json"]
WAY = r"(?m)241: notes put away; `git (checkout \w+ -- \S+)` brings them back$"
until_built = unittest.expectedFailure


def clerk(repo: TempRepo, *args: str, given: str = "") -> tuple[int, str]:
    """What `clerk` answers in a person's shell: its exit code, and all that it prints."""
    env = {k: v for k, v in os.environ.items() if not k.startswith(OURS)}
    env |= {"PYTHONPATH": str(ROOT / "src"), "PYTHONUTF8": "1"}
    done = subprocess.run(
        [sys.executable, "-m", "clerk_of_works", *args],
        cwd=repo.root, env=env, input=given, capture_output=True, encoding="utf-8",
    )  # fmt: skip
    return done.returncode, (done.stdout + done.stderr).strip()


def notes(repo: TempRepo, task: str) -> dict[str, bytes]:
    folder = repo.root / ".clerk" / "state" / task
    return {p.name: p.read_bytes() for p in sorted(folder.glob("*"))}


def save(repo: TempRepo, message: str = "work") -> str:
    repo.git("add", "-A")
    repo.git("commit", "-q", "-m", message)
    return repo.git("rev-parse", "HEAD").strip()


class CardTests(unittest.TestCase):
    maxDiff = None

    def setUp(self) -> None:
        self.team = TeamRepos()
        self.addCleanup(self.team.__exit__)
        self.repo = self.team.alice
        for repo in (self.team.alice, self.team.bob):
            repo.write(".git/info/exclude", ".clerk/local/\n")

    def ok(self, *args: str, repo: TempRepo | None = None) -> str:
        code, said = clerk(repo or self.repo, *args)
        self.assertEqual(code, 0, f"`clerk {' '.join(args)}`: {said}")
        return said

    def land(self, *tasks: str) -> None:
        """Bring notes to main, as every merge does today."""
        for task in tasks:
            self.ok("task", "start", task, f"Old {task}")
            self.ok("task", "log", task, "done")
            self.ok("task", "finish", task)
        save(self.repo, "old tasks")
        self.repo.git("push", "-q", "origin", "main")

    def begin(self, task: str = "241", *more: str) -> str:
        """A finished task on a branch of its own. Returns the commit that holds its notes."""
        self.repo.git("checkout", "-q", "-b", f"work-{task}")
        if not notes(self.repo, task):
            self.ok("task", "start", task, "Tidy notes", *more)
        self.ok("task", "feature", task, "add", "it is tidy")
        self.ok("task", "feature", task, "done", "1")
        self.ok("task", "log", task, "all is built")
        self.repo.write("work.py", "x = 1\n")
        return save(self.repo)

    def clear(self, task: str = "241") -> str:
        said = self.ok("task", "clear-notes", task)
        self.assertEqual(self.repo.git("status", "--porcelain"), "")
        return said

    def brought(self) -> list[str]:
        """The files that merging the branch changes on main."""
        return self.repo.git("diff", "--name-only", "origin/main...HEAD").split()

    # What is true afterwards

    @until_built
    def test_t1_a_merged_task_leaves_no_notes_on_main(self):
        self.begin()
        path = self.repo.root / ".clerk/state/241/open-questions.md"
        path.write_text("# Open questions\n\nWho tidies the rest?\n", encoding="utf-8")
        held = save(self.repo)
        said = self.clear()
        for wanted in ("Tidy notes", "it is tidy", "Who tidies the rest?", "all is built", held):
            self.assertIn(wanted, said)
        self.assertEqual(self.brought(), ["work.py"])
        self.assertEqual(self.repo.git("rev-parse", "HEAD~1").strip(), held)
        self.repo.git("checkout", "-q", "main")
        self.repo.git("merge", "-q", "--squash", "work-241")
        save(self.repo, "squashed")
        self.assertFalse((self.repo.root / ".clerk/state/241").exists())

    @until_built
    def test_t2_status_shows_open_work_only(self):
        self.land("7", "8")
        self.assertEqual(self.ok("task", "status"), "clerk: no open tasks\n" + self.more(2))
        self.assertIn("7: Old 7 (0/0 features passing)", self.ok("task", "status", "--all"))
        self.repo.git("checkout", "-q", "-b", "other")
        self.ok("task", "start", "9", "New")
        self.ok("task", "finish", "9")  # so that only its files say that it is open
        shown = "9: New (0/0 features passing)\n" + self.more(2)
        with self.subTest("not committed"):
            self.assertEqual(self.ok("task", "status"), shown)
        save(self.repo)
        with self.subTest("committed"):
            self.assertEqual(self.ok("task", "status"), shown)
        with self.subTest("ignored by git"):
            self.repo.write(".git/info/exclude", ".clerk/local/\n.clerk/state/10/\n")
            self.ok("task", "start", "10", "Unseen")
            self.ok("task", "finish", "10")
            self.assertIn("10: Unseen (0/0 features passing)", self.ok("task", "status"))

    def more(self, count: int) -> str:
        return (
            f"clerk: {count} more came from origin/main and are not open here;"
            " `clerk task status --all` lists them"
        )

    @until_built
    def test_t3_a_session_that_takes_over_finds_the_notes(self):
        self.begin()
        before = notes(self.repo, "241")
        self.repo.git("push", "-q", "origin", "work-241")
        bob = self.team.bob
        bob.git("fetch", "-q")
        bob.git("checkout", "-q", "work-241")
        with self.subTest("before they are put away"):
            self.assertIn("241: Tidy notes", self.ok("task", "status", repo=bob))
        self.clear()
        self.repo.git("push", "-q", "origin", "work-241")
        bob.git("pull", "-q")
        self.writes_nothing(bob)
        self.bring_back(bob)
        self.assertEqual(notes(bob, "241"), before)
        self.assertIn("241: Tidy notes", self.ok("task", "status", repo=bob))
        self.ok("task", "log", "241", "it goes on", repo=bob)

    def writes_nothing(self, repo: TempRepo) -> None:
        """No command writes new notes over those that were put away."""
        before = notes(repo, "241")
        for args in (("log", "241", "x"), ("start", "241", "Again"), ("scope", "241", "a/**"),
                     ("feature", "241", "add", "x")):  # fmt: skip
            with self.subTest(args[0]):
                code, said = clerk(repo, "task", *args)
                self.assertEqual((code, bool(re.search(WAY, said))), (2, True), said)
                self.assertEqual(notes(repo, "241"), before)

    def bring_back(self, repo: TempRepo) -> None:
        said = self.ok("task", "status", repo=repo)
        found = re.search(WAY, said)
        self.assertIsNotNone(found, said)
        repo.git(*found[1].split())

    # Must never happen

    @until_built
    def test_n1_notes_of_unfinished_work_stay(self):
        self.begin()
        progress = self.repo.root / ".clerk/state/241/progress.md"
        features = self.repo.root / ".clerk/state/241/feature-list.json"

        def untracked(ignored: str = "") -> None:
            self.repo.git("rm", "-q", "--cached", ".clerk/state/241/open-questions.md")
            self.repo.git("commit", "-q", "-m", "one file is on this machine only")
            self.repo.write(".git/info/exclude", f".clerk/local/\n{ignored}\n")

        cases = {
            "not committed": (lambda: progress.write_text("more", encoding="utf-8"), False,
                              "has uncommitted notes"),
            "not tracked": (untracked, False, "has uncommitted notes"),
            "ignored": (lambda: untracked("open-questions.md"), False, "has uncommitted notes"),
            "a feature is left": (lambda: clerk(self.repo, "task", "feature", "241", "undo", "1"),
                                  True, "is not finished (it is tidy)"),
            "cannot be read": (lambda: features.write_text("{", encoding="utf-8"), True,
                               "cannot read feature-list.json"),
        }  # fmt: skip
        good = self.repo.git("rev-parse", "HEAD").strip()

        for name, (change, commit, why) in cases.items():
            with self.subTest(name):
                self.repo.git("reset", "-q", "--hard", good)
                change()
                if commit:
                    save(self.repo)
                head, before = self.repo.git("rev-parse", "HEAD"), notes(self.repo, "241")
                code, said = clerk(self.repo, "task", "clear-notes", "241")
                self.assertEqual(code, 2, said)
                self.assertIn(why, said)
                self.assertEqual(self.repo.git("rev-parse", "HEAD"), head)
                self.assertEqual(notes(self.repo, "241"), before)

        with self.subTest("a colleague's late note, whose merge keeps them away"):
            self.repo.git("reset", "-q", "--hard", good)
            self.repo.git("branch", "-q", "late")
            self.clear()
            self.repo.git("checkout", "-q", "late")
            self.ok("task", "log", "241", "a late note")
            save(self.repo)
            self.repo.git("checkout", "-q", "work-241")
            self.repo.git("merge", "-q", "--no-ff", "-s", "ours", "-m", "merged", "late")
            self.bring_back(self.repo)
            self.assertIn("a late note", progress.read_text(encoding="utf-8"))

    @until_built
    def test_n1_status_never_hides_work_that_may_be_open(self):
        self.land("5", "6", "7", "8")
        self.ok("task", "feature", "7", "add", "left for later")
        self.repo.write(".clerk/state/8/feature-list.json", "{")
        save(self.repo)
        self.repo.git("push", "-q", "origin", "main")
        marker = {"task": "6", "scope": []}
        self.repo.write(".clerk/local/active-task.json", json.dumps(marker))
        said = self.ok("task", "status")
        self.assertIn(self.more(1), said)
        for task in "678":  # at work on this machine; a feature left; not readable
            self.assertRegex(said, rf"(?m)^{task}: ")
        with self.subTest("no base to compare with"):
            self.repo.git("remote", "remove", "origin")
            self.repo.git("branch", "-q", "-m", "main", "trunk")
            self.assertRegex(self.ok("task", "status"), r"(?m)^5: Old 5")

    @until_built
    def test_n2_only_the_tasks_own_new_notes_go(self):
        self.land("7", "241")
        landed = notes(self.repo, "241")
        self.begin()
        self.team.bob.git("pull", "-q", "origin", "main")
        self.ok("task", "log", "241", "newer on main", repo=self.team.bob)
        save(self.team.bob)
        self.team.bob.git("push", "-q", "origin", "main")
        self.repo.git("fetch", "-q")
        ours = self.repo.write(".clerk/state/241/design.md", "ours\n").read_bytes()
        save(self.repo)
        self.repo.stage("staged.py", "y = 2\n")
        said = self.ok("task", "clear-notes", "241")
        self.assertIn("kept, as clerk did not write it: .clerk/state/241/design.md", said)
        self.assertEqual(notes(self.repo, "241"), landed | {"design.md": ours})
        self.assertEqual(self.brought(), [".clerk/state/241/design.md", "work.py"])
        self.assertEqual(self.repo.git("status", "--porcelain").split(), ["A", "staged.py"])
        self.writes_nothing(self.repo)
        with self.subTest("the kept file does not hide that they are away"):
            self.assertRegex(self.ok("task", "status"), WAY)
            said = self.ok("task", "summary")
            self.assertIn("- 1/1 features passing", said)
            self.assertNotIn("merging brings", said)
        with self.subTest("on main, and for a task of main's"):
            for task in ("7", "241"):
                self.repo.git("checkout", "-q", "main")
                code, said = clerk(self.repo, "task", "clear-notes", task)
                self.assertEqual(code, 2, said)
                self.assertIn(f"this branch brings no notes of task {task} to origin/main", said)
            self.assertEqual(sorted(notes(self.repo, "7")), FILES)

    @until_built
    @unittest.skipIf(SH is None, "a git hook needs a shell")
    def test_n2_a_refused_commit_changes_nothing(self):
        self.begin()
        before = notes(self.repo, "241")
        hook = self.repo.write(".git/hooks/pre-commit", "#!/bin/sh\nexit 1\n")
        hook.chmod(0o755)
        code, said = clerk(self.repo, "task", "clear-notes", "241")
        self.assertEqual(code, 2, said)
        self.assertIn("the notes are back where they were", said)
        self.assertEqual(notes(self.repo, "241"), before)
        self.assertEqual(self.repo.git("status", "--porcelain"), "")

    @until_built
    def test_n3_ci_still_knows_the_task_and_says_when_notes_come_along(self):
        self.land("241")  # an earlier part of the same issue, whose title must not be shown
        (self.repo.root / ".clerk/state/241/progress.md").write_text(
            "# 241: Part two\n\n- x\n", encoding="utf-8"
        )
        self.begin()
        line = (
            "- merging brings `.clerk/state/241/` along; when the work is ready for review,"
            " run `clerk task clear-notes 241`"
        )
        self.assertIn(line, self.summary().splitlines())
        self.clear()
        lines = self.summary().splitlines()
        self.assertEqual(lines[0], "## Clerk: task 241 -- 241: Part two")
        self.assertIn("- 1/1 features passing", lines)
        self.assertNotIn(line, lines)
        with self.subTest("a second task, built on top of the first"):
            self.begin("242")
            self.clear("242")
            self.assertIn("## Clerk: task 242 -- 242: Tidy notes", self.summary("work-242"))

    def summary(self, branch: str = "work-241") -> str:
        """`clerk task summary` where CI runs it: on a merge commit, on no branch."""
        self.repo.git("checkout", "-q", "--detach", "origin/main")
        self.repo.git("merge", "-q", "--no-ff", "-m", "ci", branch)
        said = self.ok("task", "summary", "--base", "origin/main")
        self.repo.git("checkout", "-q", branch)
        return said

    @until_built
    def test_n3_others_are_still_warned_and_nobody_is_told_to_log(self):
        self.land("7")  # without a task folder there is no reminder at all
        self.repo.write("src/pay/a.py", "a = 1\n")
        save(self.repo)
        self.repo.git("push", "-q", "origin", "main")
        self.begin("241", "--scope", "src/pay/**")
        ask = json.dumps({"session_id": "s", "hook_event_name": "Stop", "cwd": str(self.repo.root)})
        start = ask.replace('"Stop"', '"PostToolUse", "tool_name": "Read", "tool_input": {}')
        clerk(self.repo, "hook", "post-tool", "--agent", "claude", given=start)
        fence = self.repo.root / ".clerk/local/active-task.json"
        before = fence.read_text(encoding="utf-8")
        self.clear()
        self.assertEqual(fence.read_text(encoding="utf-8"), before)  # only a person lifts it
        said = clerk(self.repo, "hook", "stop", "--agent", "claude", given=ask)[1]
        self.assertNotIn("clerk task log 241", said)
        self.repo.git("push", "-q", "origin", "work-241")
        bob = self.team.bob
        bob.git("fetch", "-q")
        bob.git("merge", "-q", "origin/main")
        said = self.ok("task", "start", "9", "Mine", "--scope", "src/pay/a.py", repo=bob)
        self.assertIn('branch "origin/work-241" also declared scope covering', said)

    @until_built
    def test_the_documents_name_the_command(self):
        texts = {
            "docs/reference/commands.md": (
                "clerk task clear-notes <id>",
                "clerk task status --all",
            ),
            "docs/how-to/work-in-a-team.md": ("clerk task clear-notes PAY-12",),
            "tools/loop/engineer.md": ("clerk task clear-notes <n>",),
        }
        for name, wanted in texts.items():
            for words in wanted:
                with self.subTest(name):
                    self.assertIn(words, (ROOT / name).read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
