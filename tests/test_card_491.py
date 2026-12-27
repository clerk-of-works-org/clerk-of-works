"""The card for issue #491 (work/491/card.md), as tests. Each marked test fails today; the marks
come off in the pull request that builds it.

The build is words, so most tests read pages: they show that a sentence is there or gone, and never
that a page is true or reads well. The one that runs Clerk holds what the pages say of the pipeline.
"""

import os
import re
import subprocess
import sys
import unittest
from pathlib import Path

from tests.helpers import TempRepo

ROOT = Path(__file__).resolve().parents[1]
INSTALL = "docs/how-to/install.md"
SET_UP = "docs/how-to/set-up-a-project.md"
TUTORIAL = "docs/tutorials/try-it-in-10-minutes.md"
REQUIRED = "docs/how-to/make-the-check-required.md"
EVALS = "docs/how-to/add-an-eval-case.md"
HOW = "docs/explanation/how-it-works.md"
LIMIT = "A commit is checked only where the git hooks are set up and nobody skips them."
LAUNCHER = "CI names it, and so does a commit, though not everywhere, for example"
NOT_TRIED = "Not tried: a run on GitHub, GitLab or Azure DevOps, or the install over SSH."
NOTICE = "The notice may name pip"
IGNORES = "A pipeline with the secret `CLERK_SSH_KEY` ignores `CLERK_PACKAGE`"
OLDER = "an older Clerk in CI can fail them"
ORDER = "once everyone has upgraded"
STAYS = "A required check does not stop a change that edits the pipeline file"
VERSIONS = "<your version> -> <newest version>"
UPGRADES = (
    "pipx upgrade clerk-of-works",
    "pip install --upgrade clerk-of-works",
    "uv tool upgrade clerk-of-works",
    "mise upgrade pipx:clerk-of-works",
)
PIN = 'CLERK_PACKAGE: "clerk-of-works==<version>"'
until_built = unittest.expectedFailure


def read(name: str) -> str:
    path = ROOT / name
    return path.read_text(encoding="utf-8") if path.is_file() else ""


def flat(text: str) -> str:
    return re.sub(r"\s+", " ", text)


def section(text: str, heading: str) -> str:
    """What stands under a heading, up to the next one of its level or above."""
    level = len(heading.split()[0])
    found = re.search(
        rf"^{re.escape(heading)}\n(.*?)(?=^#{{1,{level}}} |\Z)", text, re.MULTILINE | re.DOTALL
    )
    return found[1] if found else ""


class TestCard(unittest.TestCase):
    @until_built
    def test_1_the_steps_for_the_pre_commit_tool_are_one_list(self):
        text = section(read(SET_UP), "### The pre-commit framework")
        steps = re.findall(r"^(\d+)\. ", text, re.M)
        self.assertEqual(steps, ["1", "2", "3", "4"], "1: not four steps")
        inside = text[text.index("\n1. ") + 1 : text.index("\n4. ")]
        for line in inside.splitlines():
            if line.strip():
                self.assertRegex(line, r"^(\d+\. | {4})", "1: this line ends the list")
        self.assertEqual(len(re.findall(r"^ {4}```yaml$", inside, re.M)), 2, "1: two code blocks")

    @until_built
    def test_2_the_steps_after_an_upgrade_stand_in_one_place(self):
        text = section(read(INSTALL), "## Update to a newer release")
        self.assertNotIn("Add `--upgrade` to the command", text, "2: mise refuses that")
        for command in UPGRADES:
            self.assertIn(command, text, "2: how to upgrade")
        steps = re.split(r"^\d+\. ", text.partition("\n### ")[0], flags=re.M)[1:]
        where = [
            next((n for n, step in enumerate(steps) if words in step), None)
            for words in (UPGRADES[0], "`clerk init`", "`clerk doctor`")
        ]
        self.assertNotIn(None, where, "2: a step is missing")
        self.assertEqual(where, sorted(set(where)), "2: upgrade, then init, then doctor")
        self.assertIn("each clone", steps[where[1]], "2: init is for each clone")
        self.assertIn(NOTICE, flat(text), "2: the notice names pip to uv and mise users")
        self.assertNotIn("the exact command to update", text, "2: it is not always exact")
        self.assertIn("exact version", text, "2: uv and mise stay on an exact version")
        self.assertIn(ORDER, flat(text), "2: an older Clerk writes the older files back")
        team = flat(read("docs/how-to/work-in-a-team.md"))
        self.assertIn("install.md#update-to-a-newer-release", team, "2: no link")
        self.assertNotIn("until then their commits ask", team, "2: only old git hooks ask")
        self.assertIn("0.9.0 or older", team, "2: which git hooks ask")

    @until_built
    def test_3_the_pages_say_what_the_pipeline_installs(self):
        text = section(read(INSTALL), "### Your pipeline")
        self.assertTrue(text, "3: no part on the pipeline")
        for words in ("newest", PIN, "CLERK_SSH_KEY", ".git@v<version>", "same pull request"):
            self.assertIn(words, text, "3: what it installs, and how to stay on one version")
        self.assertIn(IGNORES, flat(text), "3: the key goes before the version")
        self.assertIn(OLDER, flat(text), "3: why in the same pull request")
        for name in (INSTALL, SET_UP):
            self.assertNotRegex(read(name), "(?i)clerk's own pipeline", "3: it is the reader's")
        self.assertIn(NOT_TRIED, flat(text), "3: what was not tried")
        self.assertIn("(install.md#your-pipeline)", section(read(SET_UP), "## Add the pipeline"))

    def test_3_what_the_pages_say_of_the_pipeline_is_so(self):
        """Passes today. The pages may say this of the pipelines, so it must go on being so."""
        for name in ("github-workflow", "gitlab-ci", "azure-pipelines"):
            text = read(f"src/clerk_of_works/templates/{name}.yml")
            with self.subTest(template=name):
                self.assertIn('CLERK_PACKAGE: "clerk-of-works"\n', text)
                self.assertIn('pip install --quiet "$CLERK_PACKAGE"\n', text)
                self.assertIn('@ git+ssh://git@${CLERK_REPO}.git"\n', text)
        flow = ".github/workflows/clerk.yml"
        pinned = PIN.replace("<version>", "0.8.0")
        env = {k: v for k, v in os.environ.items() if not k.startswith(("CLAUDE", "CLERK", "CI"))}
        env["PYTHONPATH"] = str(ROOT / "src")
        with TempRepo() as repo:
            for _ in range(2):
                done = subprocess.run(
                    [sys.executable, "-m", "clerk_of_works", "init", "--ci", "github"],
                    cwd=repo.root, env=env, capture_output=True, text=True, encoding="utf-8",
                )  # fmt: skip
                self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
                text = (repo.root / flow).read_text(encoding="utf-8")
                repo.write(flow, text.replace('CLERK_PACKAGE: "clerk-of-works"', pinned))
            self.assertIn(pinned, text, "a second init took the version out")

    @until_built
    def test_4_the_tutorial_says_where_a_commit_is_checked(self):
        text = flat(read(TUTORIAL))
        self.assertIn(LIMIT, text, "4: the limit is not said")
        found = re.findall(r"[^.]*\b(?:every|each|all) (?:commit|agent action)s?\b[^.]*\.", text)
        self.assertEqual(found, [], "4: this says that all of them are checked")

    @until_built
    def test_5_the_page_on_requiring_the_check_links_to_its_limits(self):
        limits = "explanation/threat-model.md"
        self.assertIn(STAYS, read(REQUIRED), "5: the limit that is there stays")
        self.assertIn(f"](../{limits}#what-the-clerk-does-not-claim)", read(REQUIRED), "5: no link")
        self.assertIn(
            "\n## What the clerk does not claim\n", read(f"docs/{limits}"), "5: no such part"
        )

    @until_built
    def test_6_the_page_on_evals_holds_no_number_that_ages(self):
        text = section(read(EVALS), "## Run the evals")
        shown = text.partition("```text\n")[2].partition("```")[0]
        self.assertNotRegex(shown, r"\d", "6: a number of cases")
        printed = read("evals/runner.py")
        for line in ("Caught ", "Stayed quiet on ", "Said what it could not check in ",
                     "Known gaps: "):  # fmt: skip
            self.assertIn(line, printed)
            self.assertRegex(shown, rf"(?m)^{line}", "6: a line that the evals print")
        for case in (ROOT / "evals/cases").glob("gap-*.toml"):
            self.assertNotIn(case.stem, read(EVALS), "6: a list of gaps that ages")

    @until_built
    def test_7_no_old_version_in_an_example(self):
        self.assertIn(VERSIONS, read(INSTALL), "7: the notice")
        self.assertIn("Release the next version", read(HOW), "7: the row")
        for name in (INSTALL, HOW):
            with self.subTest(name=name):
                self.assertEqual(re.findall(r"\b\d+\.\d+\.\d+\b", read(name)), [], "7: a version")

    @until_built
    def test_8_the_changelog_says_who_names_an_emptied_launcher(self):
        # A release moves the line into CHANGELOG.md.
        text = flat(read("changelog.d/199.changed.md") + read("CHANGELOG.md"))
        self.assertNotIn("only CI names it", text, "8: a commit names it too")
        self.assertIn(LAUNCHER, text, "8: a commit names it too, though not everywhere")

    def test_the_card_holds_the_words_that_the_tests_read(self):
        """Passes today, as it reads the card itself."""
        card = read("work/491/card.md")
        for words in (
            *UPGRADES,
            PIN,
            LIMIT,
            LAUNCHER,
            NOT_TRIED,
            IGNORES,
            OLDER,
            ORDER,
            STAYS,
            VERSIONS,
            NOTICE,
            ".git@v<version>",
            "### Your pipeline",
        ):
            self.assertIn(words, card)


if __name__ == "__main__":
    unittest.main()
