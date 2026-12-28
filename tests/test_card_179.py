"""The card for issue #179 (work/179/card.md), as tests. The marked ones fail today, because no
project can let an agent edit a file that only shares its name with a protected one. The marks come
off in the pull request that builds it. Those without a mark must go on passing.

Clerk runs in a process of its own, in a throwaway repository. No remote is needed: the tests write
git's own note of where the remote's main is, as a fetch would."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tests.helpers import FAKE_AWS_KEY, TempRepo

until_built = unittest.expectedFailure

HERE = Path(__file__).parent.parent
CONFIG = ".clerk/config.toml"
REMOTE = "refs/remotes/origin/main"
# The table of the issue: three that are blocked today, and one that never was.
TEMPLATE, SERVER, PIPELINE = (
    "templates/CLAUDE.md",
    "packages/web/.mcp.json",
    "templates/azure-pipelines.yml",
)
PLAIN = "src/app.py"
# Protected by name alone today, and read by a tool for the whole project where they lie.
GOVERNS = ("docs/CODEOWNERS", ".gitlab/CODEOWNERS", ".claude/CLAUDE.md")


def allow(*paths: str, more: str = "") -> str:
    return f"[paths]\nprotected_allow = {json.dumps(paths)}\n{more}"


class Project(unittest.TestCase):
    def setUp(self) -> None:
        self._repo = TempRepo()
        self.addCleanup(self._repo.__exit__, None, None, None)
        self.root = self._repo.__enter__().root
        self.calls = 0

    def git(self, *args: str) -> str:
        done = subprocess.run(
            ["git", *args], cwd=self.root, check=True, capture_output=True, text=True
        )
        return done.stdout.strip()

    def write(self, rel: str, text: str) -> None:
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def commit(self, rel: str, text: str) -> None:
        self.write(rel, text)
        self.git("add", "-f", rel)
        self.git("commit", "-q", "-m", "x")

    def on_main(self, config: str) -> None:
        """``config`` is what main holds, here and at the remote. The work is on a branch."""
        self.commit(CONFIG, config)
        self.git("update-ref", REMOTE, "HEAD")
        self.git("checkout", "-q", "-b", "work")

    def clerk(self, *args: str, data: str = "") -> subprocess.CompletedProcess[str]:
        leave_out = ("CI", "GITHUB_ACTIONS", "CLAUDE_PROJECT_DIR", "CLERK_GIT_HOOK")
        env = {k: v for k, v in os.environ.items() if k not in leave_out}
        env |= {"PYTHONPATH": str(HERE / "src"), "PYTHONUTF8": "1"}
        return subprocess.run(
            [sys.executable, "-m", "clerk_of_works", *args],
            cwd=self.root,
            input=data,
            capture_output=True,
            text=True,
            encoding="utf-8",
            env=env,
        )

    def hook(self, event: str, session: str, tool: str = "Write", **given: str) -> str:
        """What the agent hook refuses with, or "" when it lets the call through."""
        payload = {"session_id": session, "cwd": str(self.root), "tool_name": tool}
        payload["tool_input"] = given
        done = self.clerk("hook", event, "--agent", "claude", data=json.dumps(payload))
        self.assertIn(done.returncode, (0, 2), done.stderr)
        self.assertNotIn("hook error", done.stdout + done.stderr)
        return done.stderr if done.returncode == 2 else ""

    def edit(self, path: str, text: str = "x\n") -> str:
        self.calls += 1
        return self.hook("pre-tool", f"edit-{self.calls}", file_path=path, content=text)

    def named(self, *scope: str) -> set[str]:
        """The paths that `clerk check` names as protected."""
        done = self.clerk("check", *scope, "--format", "json")
        self.assertTrue(done.stdout.startswith("{"), done.stdout + done.stderr)
        found = json.loads(done.stdout)["findings"]
        return {f["path"] for f in found if f["rule"] == "protected-change"}

    def answers(self, paths: tuple[str, ...]) -> dict[str, set[str]]:
        """What each layer calls protected among ``paths``, when a shell command changes them all
        after the session's first look, and they are then committed."""
        held = {p for p in paths if "protected-paths" in self.edit(p)}
        patched = set()
        for p in paths:
            patch = f"*** Begin Patch\n*** Update File: {p}\n+x\n*** End Patch"
            self.calls += 1
            said = self.hook("pre-tool", f"patch-{self.calls}", "Bash", command=patch)
            patched |= {p} if "protected-paths" in said else set()
        self.hook("pre-tool", "whole", "Bash", command="true")
        for p in paths:
            self.write(p, "changed\n")
        after = self.hook("post-tool", "whole", "Bash", command="true")
        end = self.hook("stop", "whole")
        self.git("add", "-f", *paths)
        staged = self.named("--staged") & set(paths)
        self.git("commit", "-q", "-m", "y")
        return {
            "edit tool": held,
            "patch": patched,
            "after a command": {p for p in paths if f"{p} (" in after},
            "when it stops": {p for p in paths if f"{p} (" in end},
            "commit hook": staged,
            "CI": self.named("--base", "origin/main") & set(paths),
        }

    def assert_all_say(self, paths: tuple[str, ...], expected: set[str], line: str) -> None:
        for layer, got in self.answers(paths).items():
            self.assertEqual(got, expected, f"{line}: {layer} calls the wrong files protected")


class CardTests(Project):
    @until_built
    def test_o1_a_line_on_main_lets_agents_edit_that_file_at_every_layer(self):
        """O1 and N3: with the line, all layers let go the same files, and no other."""
        self.on_main(allow(TEMPLATE, SERVER, PIPELINE))
        beside = ("templates/b/CLAUDE.md", "packages/web/CLAUDE.md", "CLAUDE.md", ".mcp.json")
        paths = (TEMPLATE, SERVER, PIPELINE, PLAIN, *beside, *GOVERNS)
        self.assert_all_say(paths, {*beside, *GOVERNS}, "O1, N3")
        self.assertIn("secrets", self.edit(TEMPLATE, f"key = '{FAKE_AWS_KEY}'\n"), "O1: secrets")

    @until_built
    def test_o2_a_block_says_how_a_person_can_allow_the_file(self):
        for path in (TEMPLATE, SERVER, PIPELINE):
            with self.subTest(path):
                said = self.edit(path)
                for word in ("protected_allow", CONFIG, f'"{path}"', "main"):
                    self.assertIn(word, said, f"O2: the block of {path} does not say {word}")
        for path in ("CLAUDE.md", ".github/CODEOWNERS", CONFIG, *GOVERNS):
            with self.subTest(path):
                said = self.edit(path)
                self.assertIn("protected-paths", said)
                self.assertNotIn("protected_allow", said, f"O2: {path} can never be allowed")

    def test_n5_without_a_line_every_layer_answers_as_today(self):
        self.on_main("[paths]\n")
        paths = (TEMPLATE, SERVER, PIPELINE, "CLAUDE.md", ".mcp.json", *GOVERNS)
        self.assert_all_say((*paths, PLAIN), set(paths), "N5")

    @until_built
    def test_n1_an_agent_cannot_allow_a_file_for_itself(self):
        """Each way starts from a line on main for SERVER, and tries to add one for TEMPLATE."""
        wide = allow(SERVER, TEMPLATE)
        mine = allow(SERVER, TEMPLATE, more='[team]\nbase = "mine"\n')

        def pushed() -> None:
            self.commit(CONFIG, mine)
            self.git("update-ref", "refs/remotes/origin/mine", "HEAD")

        def pushed_and_named_by_a_false_main() -> None:
            pushed()
            self.git("branch", "origin/main", "HEAD")

        ways = {
            "on disk": lambda: self.write(CONFIG, wide),
            "staged": lambda: (self.write(CONFIG, wide), self.git("add", CONFIG)),
            "on its branch": lambda: self.commit(CONFIG, wide),
            "on the local main": lambda: (
                self.commit(CONFIG, wide),
                self.git("branch", "-f", "main", "HEAD"),
            ),
            "on a local branch called origin/main": lambda: (
                self.commit(CONFIG, wide),
                self.git("branch", "origin/main", "HEAD"),
            ),
            "on a pushed branch that [team] base names": pushed,
            "on a local branch that is called as git's note is": lambda: (
                self.commit(CONFIG, wide),
                self.git("update-ref", "refs/heads/refs/remotes/origin/HEAD", "HEAD"),
            ),
            "on that one, by a local branch origin/main": pushed_and_named_by_a_false_main,
        }
        for way, take in ways.items():
            with self.subTest(way):
                self.setUp()
                self.on_main(allow(SERVER))
                take()
                self.assertEqual(self.edit(SERVER), "", f"N1: {way}: main's own line is lost")
                self.assertIn("protected-paths", self.edit(TEMPLATE), f"N1: {way}: the edit tool")
                self.hook("pre-tool", "s", "Bash", command="true")
                self.write(TEMPLATE, "x\n")
                said = self.hook("stop", "s")
                self.assertIn(TEMPLATE, said, f"N1: {way}: the look when the agent stops")
                self.git("add", "-f", TEMPLATE)
                self.assertIn(TEMPLATE, self.named("--staged"), f"N1: {way}: the commit hook")

    @until_built
    def test_n1_with_no_remote_no_line_counts(self):
        """The control is the same project once the remote's main is known."""
        self.commit(CONFIG, allow(TEMPLATE))
        self.assertIn("protected-paths", self.edit(TEMPLATE), "N1: no remote")
        self.git("checkout", "-q", "-b", "work")
        self.commit(TEMPLATE, "x\n")
        named = self.named("--base", "main")
        self.assertNotIn(TEMPLATE, named, "N4: CI does not go by the base that it is given")
        self.git("update-ref", REMOTE, "main")
        self.assertEqual(self.edit(TEMPLATE), "", "N1: the remote's main holds the line")

    @until_built
    def test_n4_the_main_branch_may_have_another_name(self):
        """By `origin/HEAD`, or by the `[team] base` that main's own copy sets."""
        develop = '[team]\nbase = "develop"\n'
        self.on_main(develop)
        self.commit(CONFIG, allow(TEMPLATE, more=develop))
        self.git("update-ref", "refs/remotes/origin/develop", "HEAD")
        self.assertEqual(self.edit(TEMPLATE), "", "N4: the line on develop does not count")
        self.assertIn("protected-paths", self.edit(PIPELINE), "N4: a file with no line")
        self.git("checkout", "-q", "--detach", "main")
        self.commit(CONFIG, develop.replace("develop", "origin/develop"))
        self.git("update-ref", REMOTE, "HEAD")
        self.assertEqual(self.edit(TEMPLATE), "", "N4: `origin/` in front of the base's name")
        self.commit(CONFIG, allow(SERVER))
        self.git("update-ref", "refs/remotes/origin/trunk", "HEAD")
        self.git("symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/trunk")
        self.commit(CONFIG, allow(TEMPLATE))
        self.git("update-ref", REMOTE, "HEAD")  # an agent pushed a branch called main
        self.assertEqual(self.edit(SERVER), "", "N4: the line on trunk does not count")
        self.assertIn("protected-paths", self.edit(TEMPLATE), "N1: a pushed main counts")
        self.git("update-ref", "-d", "refs/remotes/origin/trunk")
        said = self.edit(TEMPLATE)
        self.assertIn("protected-paths", said, "N1: main counts where origin/HEAD leads nowhere")

    @until_built
    def test_n2_a_line_covers_one_plain_file_in_the_project(self):
        """Not a git hook, a link, a file outside, or one that main also lists as reported."""
        hook, linked, odd = "githooks/pre-commit", "far/CLAUDE.md", "a b/CLAUDE.md"
        reported = f'reported = ["{PIPELINE}"]\n'
        self.on_main(allow(TEMPLATE, PIPELINE, hook, linked, odd, more=reported))
        self.assertEqual(self.edit(PIPELINE), "", "O1: reported files can be edited")
        self.git("config", "core.hooksPath", "githooks")
        self.hook("pre-tool", "s", "Bash", command="true")
        self.write(hook, "x\n")
        self.write(PIPELINE, "x\n")
        self.assertIn(hook, self.hook("stop", "s"), "N2: a line lets a git hook go")
        self.git("config", "--unset", "core.hooksPath")
        self.git("add", "-f", PIPELINE)
        self.assertIn(PIPELINE, self.named("--staged"), "N2: a reported file is not named")
        if os.name == "nt":  # no line breaks in names there, and links need a right
            return
        self.assertIn("protected-paths", self.edit("a\nb/CLAUDE.md"), "N3: the edit tool")
        self.write("a\nb/CLAUDE.md", "x\n")
        with tempfile.TemporaryDirectory() as outside:
            (self.root / "far").symlink_to(outside)
            self.assertIn("protected-paths", self.edit(linked), "N2: a file outside is let go")
        self.hook("pre-tool", "link", "Bash", command="true")
        (self.root / "templates/CLAUDE.md").symlink_to("../CLAUDE.md")
        self.assertIn(TEMPLATE, self.hook("stop", "link"), "N2: a link is not said")
        self.git("add", "-f", "-A", "a\nb", "templates")
        named = self.named("--staged")
        self.assertIn(TEMPLATE, named, "N2: a link is not named at commit")
        self.assertTrue([p for p in named if p.startswith("a\n")], "N3: the commit hook")

    @until_built
    def test_n2_a_line_that_is_too_wide_allows_nothing_and_clerk_says_so(self):
        held = {
            "**": "CLAUDE.md",
            "*/CLAUDE.md": "packages/CLAUDE.md",
            "**/CLAUDE.md": "CLAUDE.md",
            "templates/**": "templates/AGENTS.md",
            "templates/?LAUDE.md": "templates/CLAUDE.md",
            "CLAUDE.md": "CLAUDE.md",
            "Jenkinsfile": "ci/Jenkinsfile",
            "./CLAUDE.md": "CLAUDE.md",
            "templates/../CLAUDE.md": "CLAUDE.md",
            "packages//CLAUDE.md": "packages/CLAUDE.md",
            ".github/CODEOWNERS": ".github/CODEOWNERS",
            CONFIG: CONFIG,
            "packages/web\\CLAUDE.md": "packages/web/CLAUDE.md",
            "infra/CLAUDE.md": "infra/CLAUDE.md",
            "Docs/codeowners": "docs/CODEOWNERS",
            **{path: path for path in GOVERNS},
        }
        self.on_main(allow(SERVER, *held, more='protected = ["infra/**"]\n'))
        self.write("notes.txt", "x\n")
        self.git("add", "notes.txt")
        done = self.clerk("check", "--staged", "--format", "json")
        self.assertEqual(done.returncode, 1, "N2: the commit hook passes with such a line")
        said = [f["message"] for f in json.loads(done.stdout)["findings"]]
        for entry, path in held.items():
            with self.subTest(entry):
                about = [m for m in said if "protected_allow" in m and f"'{entry}'" in m]
                self.assertTrue(about, f"N2: Clerk does not say that {entry} is too wide")
                self.assertIn("protected-paths", self.edit(path), f"N2: {entry} lets {path} go")
        self.assertFalse([m for m in said if f"'{SERVER}'" in m], "N2: a good line is refused")
        self.assertEqual(self.edit(SERVER), "", "N2: a good line beside it is lost")
        other_case = self.edit("packages/WEB/.mcp.json")
        self.assertIn("protected-paths", other_case, "N2: a line ignores the case of letters")

        self.setUp()  # and a branch that adds such a line fails its own check
        self.on_main("[paths]\n")
        self.commit(CONFIG, allow("templates/**"))
        done = self.clerk("check", "--base", "origin/main")
        self.assertEqual(done.returncode, 1, "N2: CI passes the line that is too wide")
        self.assertIn("templates/**", done.stdout)
        self.commit(CONFIG, allow(TEMPLATE))
        done = self.clerk("check", "--base", "origin/main")
        self.assertEqual(done.returncode, 0, "N2: CI fails a good line")
        self.assertIn(TEMPLATE, done.stdout, "N2: CI does not show the new line to a reviewer")

    @until_built
    def test_n4_a_branch_is_judged_by_the_line_on_its_base(self):
        """The branch takes main's line out and puts its own in."""
        self.on_main(allow(SERVER))
        self.commit(CONFIG, allow(TEMPLATE))
        self.assert_all_say((SERVER, TEMPLATE), {TEMPLATE}, "N4")

    @until_built
    def test_d1_the_docs_say_how_and_what_the_risk_is(self):
        """That the words are there, and not that they are good."""
        for page in ("reference/configuration.md", "how-to/handle-a-wrong-finding.md"):
            text = (HERE / "docs" / page).read_text(encoding="utf-8")
            self.assertIn("protected_allow", text, f"D1: docs/{page}")
        text = " ".join(text.split())
        for words in ('protected_allow = ["templates/CLAUDE.md"]', "git fetch", "really reads"):
            self.assertIn(words, text, f"D1: docs/{page}")


if __name__ == "__main__":
    unittest.main()
