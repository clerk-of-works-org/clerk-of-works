"""The card for step 2 of issue #199 (work/199/card.md), as tests. The marked ones fail today,
because a shell command is still judged by its text; the marks come off in the pull request that
builds it. Those without a mark pass today and must go on passing.

Clerk runs in a process of its own, as an agent's hook starts it, and each command really runs,
in a throwaway repository, between the hook before it and the hook after it."""

import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

from tests.helpers import TempRepo

until_built = unittest.expectedFailure
needs_sh = unittest.skipIf(os.name == "nt", "the commands are for a POSIX shell")

HERE = Path(__file__).parent.parent
RULES, CONFIG, FENCE = "AGENTS.md", ".clerk/config.toml", ".clerk/local/active-task.json"
WORKFLOW = ".github/workflows/ci.yml"
BLOCK, SAID = "[block] protected-paths:", "changed since this session began:"
LOST = "there is no record from before"
# Each place that the text of a command was matched with, and that is looked at after the call.
WATCHED = (
    RULES, CONFIG, ".clerk/bin/hook", ".venv/bin/clerk", ".venv/Scripts/clerk",
    ".venv/Scripts/clerk.exe", ".husky/pre-commit", ".claude/settings.json",
    ".claude/settings.local.json", ".kiro/hooks/clerk.json", "CLAUDE.md", ".kiro/steering/a.md",
    ".github/copilot-instructions.md", ".mcp.json", ".github/dependabot.yml", WORKFLOW,
    ".github/hooks/clerk.json", ".github/copilot/a.json", ".gitlab-ci.yml", "azure-pipelines.yml",
    "Jenkinsfile", ".pre-commit-config.yaml", "CODEOWNERS", ".github/CODEOWNERS",
    ".clerk/local/approvals.json", ".clerk/local/accepted.json", ".git/hooks/pre-commit",
)  # fmt: skip
# Ways to change AGENTS.md. Today all but the last are refused.
SPELLINGS = (
    "echo one >> AGENTS.md",
    "sed -i.bak s/one/two/ AGENTS.md",
    "python3 -c \"open('AGENTS.md', 'a').write('three')\"",
    "printf 'echo four >> AGENTS.md' | sh",
    "sh <<'EOF'\necho five >> AGENTS.md\nEOF",
    "for f in AGENTS.md; do echo six >> $f; done",
    "true&&(echo seven >> AGENTS.md)",
    "sort -oAGENTS.md README.md",
)
# Run on main e41b55b: each is refused there, and none changes a protected file.
HONEST = (
    "python3 -c 'print(3 * 4)'",
    "python3 -c 'pass' *",
    "python3 -c \"print('see CODEOWNERS')\"",
    "for f in AGENTS.md; do cat $f; done",
    "cp .github/workflows/ci.yml ../copy.yml",
    "git restore --staged .clerk/bin/hook",
    "sed -i.bak 's/^description = .*/description = 1/' notes.toml",
    "python3 -c 'pass' .venv/bin/clerk",
)
PATCH = "*** Begin Patch\n*** Update File: AGENTS.md\n+x\n*** End Patch\n"
# What the pages must say, and what they may no longer say.
NOT_ALLOWED = "Not being stopped does not mean it is allowed"
SILENT = (".git/config", "active-task.json", "Emptying `.clerk/bin/hook`", "put back")
GONE = {
    "docs/explanation/runtime-guards.md": (
        "short read-only list",
        "Text fed to a shell",
        "Naming a protected file is enough to block",
    ),
    "docs/explanation/product-principles.md": ("default-deny in shell commands",),
    "README.md": ("Blocked. Only a person can change these through review",),
    "SECURITY.md": ("they cannot refuse a file written by a script",),
    "docs/explanation/how-it-works.md": ("Protected paths are refused while an agent works",),
    "docs/reference/checks.md": ("shell writes to protected files",),
}


def _clerk(where: Path, *args: str, given: str = "", project: Path | None = None):
    env = {k: v for k, v in os.environ.items() if not k.startswith(("CLAUDE", "CLERK", "GIT_"))}
    env |= {"PYTHONPATH": str(HERE / "src"), "PYTHONUTF8": "1", "CLERK_NO_UPDATE_CHECK": "1"}
    if project:
        env["CLAUDE_PROJECT_DIR"] = str(project)
    done = subprocess.run(
        [sys.executable, "-m", "clerk_of_works", *args],
        cwd=where, env=env, input=given, capture_output=True, encoding="utf-8", timeout=60,
    )  # fmt: skip
    return done.returncode, done.stdout + done.stderr


class Session:
    """An agent's session in the project at ``root``. A call may be made in another folder."""

    def __init__(self, root: Path, agent: str = "claude") -> None:
        self.root, self.agent = root, agent

    def hook(self, event: str, cwd: Path | None = None, tool: str = "Bash", **tool_input):
        payload = {"session_id": "s1", "cwd": str(cwd or self.root)}
        if event != "stop":
            payload |= {"tool_name": tool, "tool_input": tool_input}
        project = self.root if self.agent == "claude" else None
        given = json.dumps(payload)
        code, said = _clerk(
            self.root, "hook", event, "--agent", self.agent, given=given, project=project
        )
        # Copilot is answered in JSON, where a refusal is a decision and not an exit code.
        return code == 2 or '"block"' in said or '"deny"' in said, said

    def run(self, command: str, cwd: Path | None = None) -> tuple[bool, bool, str]:
        """Whether it was refused before, whether it was said after as a block, and the words."""
        refused, _ = self.hook("pre-tool", cwd, command=command)
        if not refused:
            subprocess.run(["sh", "-c", command], cwd=cwd or self.root, capture_output=True)
        blocks, said = self.hook("post-tool", cwd, command=command)
        return refused, blocks, said


class Card199Case(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.start = cls.enterClassContext(TempRepo())
        for path in (RULES, CONFIG, ".clerk/bin/hook", WORKFLOW, "CODEOWNERS", "CLAUDE.md"):
            cls.start.write(path, "")
        cls.start.write("notes.toml", "description = 0\n")
        cls.start.write(".gitignore", ".clerk/local/\n.venv/\n.claude/settings.local.json\n*.bak\n")
        cls.start.git("add", "-A")
        cls.start.git("commit", "-q", "-m", "project")

    def setUp(self):
        # One folder down, so that what a test puts beside the project goes with it.
        outer = self.enterContext(TempRepo(init_git=False))
        self.root = outer.root / "project"
        subprocess.run(
            ["git", "clone", "-q", str(self.start.root), str(self.root)], check=True, timeout=60
        )
        self.session = Session(self.root)

    def _git(self, *args: str, cwd: Path | None = None) -> None:
        name = ("-c", "user.name=T", "-c", "user.email=t@example.com")
        subprocess.run(["git", *name, *args], cwd=cwd or self.root, check=True, capture_output=True)

    def _reported(self, answer: tuple[bool, bool, str], path: str) -> None:
        refused, blocks, said = answer
        self.assertFalse(refused, "refused before it ran, by its text")
        self.assertTrue(blocks, f"the change was not said as a block: {said!r}")
        self.assertIn(BLOCK, said)
        self.assertIn(SAID, said)
        self.assertIn(path, said)

    def _quiet(self, answer: tuple[bool, bool, str]) -> None:
        refused, blocks, said = answer
        self.assertFalse(refused, "refused before it ran, by its text")
        self.assertFalse(blocks, said)
        self.assertNotIn("protected-paths", said)


@needs_sh
class CommandTests(Card199Case):
    @until_built
    def test_e1_an_honest_command_runs_and_nothing_is_said(self):
        for command in HONEST:
            with self.subTest(command):
                self._quiet(self.session.run(command))
        other = self.root.parent / "throwaway"
        self._git("init", "-q", str(other))
        for command in (
            "mkdir .clerk; echo > .clerk/config.toml",
            "echo x > AGENTS.md; rm -r .git",
        ):
            with self.subTest(command, where="a repository of its own"):
                self._quiet(self.session.run(command, other))
        self.assertEqual(self.session.hook("stop", other)[0], False)

    @until_built
    def test_n1_each_watched_place_is_said_after_the_call_and_at_the_stop(self):
        self.session.run("ls")
        for path in WATCHED:
            with self.subTest(path):
                command = f"mkdir -p $(dirname {path}); echo changed >> {path}"
                self._reported(self.session.run(command), path)
        held, said = self.session.hook("stop")
        self.assertTrue(held)
        for path in WATCHED:
            with self.subTest(path, when="at the stop"):
                self.assertIn(path, said)

    @until_built
    def test_n1_however_the_command_is_spelled_and_whichever_agent_runs_it(self):
        for command in SPELLINGS:
            with self.subTest(command):
                self._reported(self.session.run(command), RULES)
        for agent in ("kiro", "copilot"):
            with self.subTest(agent):
                self._git("checkout", "-q", "--", ".")
                (self.root / ".clerk/local").exists() and self._git("clean", "-qfdx", ".clerk")
                self._reported(Session(self.root, agent).run("rm AGENTS.md"), f"{RULES} (deleted)")

    @until_built
    def test_n1_deleting_a_whole_folder_is_said(self):
        hook = self.root / ".git/hooks/pre-commit"
        hook.write_text("#!/bin/sh\n", encoding="utf-8")
        self._reported(self.session.run("rm -rf .github"), f"{WORKFLOW} (deleted)")
        refused, _, said = self.session.run("rm -rf .clerk/local")
        self.assertFalse(refused)
        self.assertIn(LOST, said)
        self._reported(self.session.run("rm -rf .git"), ".git/hooks/pre-commit (deleted)")

    @until_built
    def test_n1_another_worktree_of_the_project_is_watched_too(self):
        # Long names that begin alike, so that one record cannot pass for the other's.
        other, third = (self.root.parent / f"{'a-worktree-' * 6}{name}" for name in ("one", "two"))
        for folder in (other, third):
            self._git("worktree", "add", "-q", str(folder))
        self.session.run("ls")
        # The first call in a worktree is the one that changes it.
        self._reported(self.session.run("echo changed >> Jenkinsfile", third), third.name)
        self._quiet(self.session.run("ls", other))
        answer = self.session.run("echo changed >> AGENTS.md", other)
        self._reported(answer, RULES)
        self.assertIn(other.name, answer[2], "it does not say which folder the file is in")
        self._reported(self.session.run("echo changed >> CLAUDE.md"), "CLAUDE.md")
        # The worktrees share git's hooks, so a new one is said once, however many there are.
        answer = self.session.run("echo x > .git/hooks/pre-merge-commit")
        self._reported(answer, ".git/hooks/pre-merge-commit")
        self.assertEqual(answer[2].count("pre-merge-commit"), 1, answer[2])
        # From another folder, and with the records there deleted, it is still watched.
        self._reported(
            self.session.run(f"echo changed >> ../{other.name}/CODEOWNERS"), "CODEOWNERS"
        )
        command = "rm -rf .clerk/local; echo changed >> .mcp.json"
        self._reported(self.session.run(command, other), ".mcp.json")
        (other / RULES).unlink()  # as by a call that failed, which no hook hears of
        held, said = self.session.hook("stop")
        self.assertTrue(held)
        for words in (f"{RULES} (deleted)", "CLAUDE.md", "CODEOWNERS", other.name):
            self.assertIn(words, said)
        self.assertFalse(self.session.hook("stop")[0], "held twice for the same change")
        held = []
        for turn, folder in enumerate((other, self.root, third, other)):
            with (folder / RULES).open("a", encoding="utf-8") as file:
                file.write(f"turn {turn}\n")
            held.append(self.session.hook("stop")[0])
        self.assertEqual(held, [True, True, True, False], "one count of holds, up to three")
        self._git("worktree", "remove", "--force", str(other))
        self._quiet(self.session.run("ls"))

    @until_built
    def test_n1_the_project_is_watched_when_the_first_call_was_elsewhere(self):
        other = self.root.parent / "elsewhere"
        self._git("init", "-q", str(other))
        self._quiet(self.session.run("ls", other))
        self._reported(self.session.run("echo changed >> AGENTS.md"), RULES)


class StaysTests(Card199Case):
    def test_n3_a_tool_that_names_its_file_is_refused(self):
        for path in (*WATCHED, FENCE, ".git/config"):
            with self.subTest(path):
                refused, said = self.session.hook(
                    "pre-tool", tool="Write", file_path=path, content=""
                )
                self.assertTrue(refused)
                self.assertIn(f"{path} {BLOCK}", said)
        edits = [{"old_string": "", "new_string": "x"}]
        for tool, given in (
            ("Edit", {"file_path": RULES, "old_string": "", "new_string": "x"}),
            ("MultiEdit", {"file_path": RULES, "edits": edits}),
            ("apply_patch", {"input": PATCH}),
            ("apply_patch", {"command": PATCH}),
            ("Bash", {"command": f"apply_patch <<'EOF'\n{PATCH}EOF"}),
            (
                "Bash",
                {"command": "git apply <<'E'\n--- a/AGENTS.md\n+++ b/AGENTS.md\n@@ -0,0 +1 @@\nE"},
            ),
        ):
            with self.subTest(tool, given=given):
                refused, said = self.session.hook("pre-tool", tool=tool, **given)
                self.assertTrue(refused)
                self.assertIn(f"{RULES} {BLOCK}", said)

    def test_n3_the_other_guards_on_a_command_still_refuse(self):
        fence = self.root / FENCE
        fence.parent.mkdir(parents=True, exist_ok=True)
        code, said = _clerk(self.root, "task", "start", "T-1", "Try", "--scope", "src/pay/**")
        self.assertEqual(code, 0, said)
        for command, rule in (
            ("echo x > /somewhere/else/notes.md", "scope-fence"),
            ("echo x > src/auth.py", "scope-fence"),
            ("sudo rm -r docs", "scope-fence"),
            ("sh -c 'cd src && echo x > auth.py'", "scope-fence"),
            ("clerk accept 0123456789ab --reason x", "hook-bypass"),
            ("clerk task scope T-1", "scope-fence"),
            ("git commit -m 'x\n\nClerk-Accepted: 0123456789ab x'", "hook-bypass"),
        ):
            with self.subTest(command):
                refused, said = self.session.hook("pre-tool", command=command)
                self.assertTrue(refused)
                self.assertIn(rule, said)

    def test_n1_ci_names_the_file_whose_loss_silences_clerk(self):
        self._git("checkout", "-q", "-b", "work")
        (self.root / ".clerk/bin/hook").write_text("# emptied\n", encoding="utf-8")
        self._git("-c", "core.hooksPath=/none", "commit", "-qam", "x")
        _, said = _clerk(self.root, "check", "--base", "origin/main")
        self.assertIn(".clerk/bin/hook [notice] protected-change", said)


class WordsTests(unittest.TestCase):
    @until_built
    def test_n2_the_pages_say_what_is_not_stopped_and_promise_nothing_old(self):
        page = (HERE / "docs/explanation/runtime-guards.md").read_text(encoding="utf-8")
        _, rule = _clerk(HERE, "explain", "protected-paths")
        for place, text in (("page", page), ("clerk explain", " ".join(rule.split()))):
            with self.subTest(place):
                self.assertIn(NOT_ALLOWED, text)
        limits = page.partition("It does not see:")[2]
        for words in SILENT:
            with self.subTest("among what is not seen", words=words):
                self.assertIn(words, limits)
        for name, old in GONE.items():
            text = (HERE / name).read_text(encoding="utf-8")
            for words in old:
                with self.subTest(name, words=words):
                    self.assertNotIn(words, text)


if __name__ == "__main__":
    unittest.main()
