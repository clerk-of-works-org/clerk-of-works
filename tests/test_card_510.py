"""The card for issue #510 (work/510/card.md), as tests. Each marked test fails today; the marks
come off in the pull request that builds it.

The build is words, so most tests read pages: they show that a sentence is there or gone, and never
that a page is true or reads well. The one that runs Clerk holds what the new sentences rest on.
"""

import hashlib
import json
import os
import re
import subprocess
import sys
import unittest
from pathlib import Path

from tests import test_card_281 as earlier
from tests.helpers import TempRepo

ROOT = Path(__file__).resolve().parents[1]
CARD = "work/510/card.md"
PAGE = "docs/explanation/threat-model.md"
until_built = unittest.expectedFailure

# Today's sentences that say more than the page does. The build adds them to the lists of #281.
OLD = {
    "README.md": (
        "Red lines (`clerk accept` refuses them)",
        "refuses to let the agent claim done",
    ),
    "docs/explanation/architecture.md": (
        "Nothing gets past this layer",
        "guaranteed backstop",
        "Red lines block at every layer",
        "exceptions are always visible in the change",
        "the next two layers still apply",
    ),
    "docs/explanation/exceptions.md": (
        "no setting, prompt or commit message switches them off",
        "Red-line exceptions are always visible in the change",
    ),
    "docs/explanation/product-principles.md": (
        "Red lines always block",
        "a missing adapter never leaves a gap",
        "must be visible in the change itself",
    ),
    "docs/explanation/design-principles.md": (
        "Red lines do not move",
        "`hook-bypass` always block",
        "run at commit (git hook) and merge (CI)",
        "CI still checks what the branch adds",
    ),
    "docs/explanation/evidence.md": (
        "red lines never move",
        "Secrets and key files always block",
        "CI would not be an enforcement boundary",
        "Agents cannot edit clerk rules, hooks or CI",
        "agents blocked from config, hooks and scope",
    ),
    "docs/explanation/how-it-works.md": ("or that edits the clerk's config or CI files",),
    "docs/reference/checks.md": (
        "These always block, in every layer, and ignore config",
        "exceptions are visible in the change itself",
        "so a pass always means the change was read",
    ),
    "docs/reference/configuration.md": (
        "Agents cannot edit it",
        "cannot relax the rules CI judges it by",
    ),
    "docs/how-to/handle-a-wrong-finding.md": (
        "Agents cannot edit `.clerk/config.toml`",
        "so an agent cannot edit a template",
    ),
    "docs/how-to/work-in-a-team.md": ("CI still checks their pull requests",),
    "docs/index.md": ("before each commit and in CI.",),
    "docs/how-to/work-solo.md": ("sends it back if anything blocks.",),
    "docs/tutorials/try-it-in-10-minutes.md": (
        "Agents cannot do this",
        "will not let it say it is finished",
    ),
}
# The same boasts in words near to today's, on any page.
BOAST = re.compile(
    r"nothing (?:gets|can get) past|guaranteed (?:backstop|to (?:stop|catch|block))"
    r"|red lines? (?:always|never (?:bend|move|pass|let)|do not|cannot be (?:let|got|overridden))\b"
    r"|(?:secrets?|key files?|red lines?)[^.|]{0,40}\balways (?:block|refuse)"
    r"|(?:clerk|CI|the check) (?:always|alone) (?:stops|blocks|prevents)"
    r"|exceptions?[^.|]{0,30}\balways visible",
    re.I,
)
# Fixed words of the card: what stands in their place.
TRUE = {
    "README.md": ("there is nothing to accept", "up to three times by default"),
    "docs/explanation/architecture.md": (
        "Nothing shows what the first two layers missed. Only your code host's rules can stop"
        " the merge",
        "a file listed in the protected config",
    ),
    "docs/explanation/exceptions.md": (
        "A comment that allows a secret, or a file listed in the protected config, does let one"
        " through.",
        "nothing names it again",
        "no severity setting, prompt or commit message switches them off",
    ),
    "docs/explanation/design-principles.md": (
        "**Nobody can accept a red line.**",
        "a file listed in the protected config",
    ),
    "docs/reference/checks.md": (
        "They block",
        "no severity setting turns them down",
        "at commit and in CI the change is named, not refused",
        "nobody can accept one",
        "a file listed in the protected config",
    ),
    "docs/explanation/evidence.md": (
        "nobody can accept a red line",
        "Secrets and key files block",
        "Agents' edit tools are refused clerk rules, hooks and CI",
        "agents' edit tools refused config, hooks and scope",
        "a pull request could relax the rules it is judged by",
    ),
    "docs/explanation/how-it-works.md": (
        "or whose edit tool names the clerk's config or CI files",
    ),
    "docs/reference/configuration.md": ("An agent's edit tools are refused it",),
    "docs/how-to/handle-a-wrong-finding.md": (
        "An agent's edit tools are refused `.clerk/config.toml`",
        "so an agent's edit tools are refused a template",
    ),
    "docs/how-to/work-in-a-team.md": ("once you add it",),
    "docs/index.md": ("once you add it",),
    "docs/how-to/work-solo.md": ("up to three times by default",),
    "docs/tutorials/try-it-in-10-minutes.md": ("up to three times by default",),
}
PRINCIPLE = (
    "**Nobody can accept a red line, and an exception to one is written down.** Red lines are "
    "secrets, forbidden files, protected paths and hook bypasses. The clerk refuses a secret "
    "that it recognises, or a forbidden file, at commit, and fails its check in CI, if you "
    "added it. Where agent hooks run, an edit tool is refused a protected path, and most "
    "changes by a shell command are reported after it ran. An exception stands in the "
    "repository, where a person can review it"
)
KEEPER = "One person looks after Clerk of Works, in their own time. There is no promise of support."
TYPED = (
    "A line typed in a commit message can clear most findings in CI, which stay listed as"
    " accepted, but no red line."
)
# What Clerk does refuse, or does promise, and goes on saying.
KEPT = {
    "README.md": (
        "Blocked. Red line: `clerk accept` refuses it",
        "is refused at commit and fails the check in CI, if you added it",
        "A protected file is refused to an agent's edit tools",
        "Nobody can accept a red line with `clerk accept`",
    ),
    "SECURITY.md": (
        "An acknowledgement, aiming for within 5 working days.",
        "An assessment and a plan, kept private until a fix is available.",
        "Credit in the changelog when the fix is released, if you would like it.",
        "Only the latest release and `main` receive security fixes.",
        "Red lines cannot be accepted with a commit trailer",
    ),
    PAGE: (
        "A commit that adds a key it recognises is refused.",
        "It refuses a commit with a blocking finding, and can be got round.",
        "a blocking finding makes its check fail",
        "Have CI check every pull request, and a person review it.",
        "Use your agent tool's sandbox",
        "can change its rules",
        "Go by the account that approved the pull request.",
        "Push often",
        "Turn on the rules below.",
        "treat it as leaked and change it",
        "look for it in review",
        "run your own tests",
        "make it read-only, and let it open nothing else",
    ),
    "docs/explanation/exceptions.md": (
        "So a trailer must never be able to let a secret through.",
        "An agent's file tools are refused the marker comment as well",
    ),
    "docs/explanation/product-principles.md": (
        "CI cannot tell who wrote a trailer.",
        "**Only the code host's rules stop a merge.**",
    ),
    "docs/explanation/how-it-works.md": ("The clerk refuses an agent that runs `clerk accept`",),
    "docs/explanation/runtime-guards.md": ("An edit tool that names a protected file is refused",),
    "docs/how-to/handle-a-wrong-finding.md": (
        "An agent that writes it through a file tool is refused",
    ),
    "docs/reference/checks.md": (
        "which cannot be accepted with `clerk accept` or a trailer",
        "reports it as a block afterwards",
    ),
    "docs/tutorials/try-it-in-10-minutes.md": ("it does not work for red lines such as secrets",),
}
# The sentences that the lists of #281 held when this card was written, as short hashes.
REST = "33f4e8a05f9c606d"  # and the rest of that file, without its two lists
HELD = (
    "8c9dd9b9 90217902 193b9290 01b094c2 97d30152 66c29752 8f84836b 995a547b 68ab3ac5 "
    "70f7b4fe 0cb61fa3 92b582c2 0713ee00 4dd7e66b a134eef3 3daa89b4 ea43408e 901b2c94 "
    "5801e3ba 887ae003 3c6effd6 3cd9c3a3 644bc911 dd60ff1d 34ce1235 06749111 33cea581 "
    "9c0f8046 88c4278d"
)


def read(name: str) -> str:
    return re.sub(r"\s+", " ", (ROOT / name).read_text(encoding="utf-8"))


def pages() -> list[str]:
    found = [path.relative_to(ROOT).as_posix() for path in (ROOT / "docs").rglob("*.md")]
    return ["README.md", "SECURITY.md", *sorted(found)]


def short(name: str, sentence: str) -> str:
    return hashlib.sha256(f"{name}\n{sentence}".encode()).hexdigest()[:8]


def clerk(repo: TempRepo, *words: str, ci: bool = False, **more: object) -> tuple[int, str]:
    """Clerk as its user runs it, or as a CI job does, without what says who started this test."""
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("CLAUDE", "CLERK", "GITHUB", "CI"))}  # fmt: skip
    env["PYTHONPATH"] = str(ROOT / "src")
    if ci:
        env["CI"] = "true"
    done = subprocess.run([sys.executable, "-m", "clerk_of_works", *words], cwd=repo.root, env=env,
                          text=True, encoding="utf-8", capture_output=True, **more)  # fmt: skip
    return done.returncode, done.stdout + done.stderr


class TestCard(unittest.TestCase):
    def project(self, config: str = "") -> TempRepo:
        repo = TempRepo()
        self.addCleanup(repo.__exit__)
        repo.write("tests/test_app.py", "def test_a():\n    assert 1 == 1\n    assert 2 == 2\n")
        code, said = clerk(repo, "init", "--ci", "github")
        self.assertEqual(code, 0, said)
        if config:
            path = repo.root / ".clerk/config.toml"
            old = path.read_text(encoding="utf-8")
            new = old.replace("[paths]\n", f"[paths]\n{config}\n", 1)
            self.assertNotEqual(old, new)
            path.write_text(new, encoding="utf-8")
        self.commit(repo, "one")
        repo.git("branch", "-f", "base")
        return repo

    def commit(self, repo: TempRepo, message: str) -> None:
        repo.git("add", "-A")
        repo.git("commit", "-q", "--no-verify", "--allow-empty", "-m", message)

    @until_built
    def test_n1_the_old_sentences_are_gone(self):
        for name, sentences in OLD.items():
            for sentence in sentences:
                with self.subTest(name=name, sentence=sentence):
                    self.assertNotIn(sentence.lower(), read(name).lower(), f"N1: {name}")

    @until_built
    def test_n1_no_page_says_them_in_near_words(self):
        for name in pages():
            with self.subTest(name=name):
                self.assertEqual(BOAST.findall(read(name)), [], f"N1: {name}")

    @until_built
    def test_n1_each_page_says_what_is_true_instead(self):
        for name, sentences in TRUE.items():
            for sentence in sentences:
                with self.subTest(name=name, sentence=sentence):
                    self.assertIn(sentence, read(name), f"N1: {name}")

    def test_n2_what_clerk_does_refuse_is_still_said(self):
        """Passes today, and must go on passing."""
        for name, sentences in KEPT.items():
            for sentence in sentences:
                with self.subTest(name=name, sentence=sentence):
                    self.assertIn(sentence, read(name), f"N2: {name} says less than is true")

    @until_built
    def test_n3_the_lists_of_281_only_grow(self):
        lists = {**earlier.OLD_ELSEWHERE, **earlier.OLD}
        now = {short(name, one) for name, many in lists.items() for one in many}
        self.assertEqual(set(HELD.split()) - now, set(), "N3: a sentence of #281 was taken out")
        text = (ROOT / "tests/test_card_281.py").read_text(encoding="utf-8")
        rest = re.sub(r"^OLD(?:_ELSEWHERE)? = \{\n.*?^\}\n", "", text, flags=re.M | re.S)
        digest = hashlib.sha256(rest.encode()).hexdigest()[:16]
        self.assertEqual(digest, REST, "N3: more than the two lists of #281 changed")
        for name, sentences in OLD.items():
            with self.subTest(name=name):
                missing = set(sentences) - set(lists.get(name, ()))
                self.assertEqual(missing, set(), f"N3: not in the lists of #281: {name}")

    @until_built
    def test_the_page_says_that_a_typed_line_clears_findings(self):
        text = (ROOT / PAGE).read_text(encoding="utf-8")
        part = earlier.items(earlier.section(text, earlier.NOT_CLAIMED))
        found = [item for item in part if TYPED in item]
        self.assertEqual(
            [earlier.lead(item) for item in found],
            ["To prove who made a commit, from the lines typed in it"],
            "the page: typed lines",
        )
        self.assertIn("on 27 and 28 December 2026", text, "the page: when it was tried")

    def test_what_the_new_sentences_rest_on(self):
        """Passes today. The pages may say these things only while they are so."""
        key = "AKIA" + "QZ7RTY3XWPLM8NVB"
        with self.subTest("a typed line clears a weakened test in CI, and it stays listed"):
            repo = self.project()
            repo.write("tests/test_app.py", "def test_a():\n    assert 1 == 1\n")
            self.commit(repo, "change")
            code, said = clerk(repo, "check", "--base", "base", "--format", "json", ci=True)
            self.assertEqual(code, 1, said)
            (found,) = json.loads(said[said.index("{") : said.rindex("}") + 1])["findings"]
            self.commit(repo, f"x\n\nClerk-Accepted: {found['fingerprint']} {found['rule']} (y)")
            code, said = clerk(repo, "check", "--base", "base", ci=True)
            self.assertEqual(code, 0, said)
            self.assertIn("[accepted] test-weakening", said)
            self.assertIn("the clerk cannot tell who wrote it", said)
        with self.subTest("a typed line does not clear a key"):
            repo = self.project()
            repo.write("k.py", f'k = "{key}"\n')
            self.commit(repo, "change")
            code, said = clerk(repo, "check", "--base", "base", ci=True)
            self.assertEqual(code, 1, said)
            (known,) = re.findall(r"id: (\w+)", said)
            self.commit(repo, f"x\n\nClerk-Accepted: {known} secrets (y)")
            self.assertEqual(clerk(repo, "check", "--base", "base", ci=True)[0], 1)
        with self.subTest("a file that the base lists passes, and nothing names it"):
            repo = self.project('secrets_allow = ["k.py"]')
            repo.write("k.py", f'k = "{key}"\n')
            self.commit(repo, "change")
            code, said = clerk(repo, "check", "--base", "base", ci=True)
            self.assertEqual(code, 0, said)
            self.assertNotIn("k.py", said)
        with self.subTest("the stop guard sends the agent back three times"):
            repo = self.project()
            repo.write("k.py", f'k = "{key}"\n')
            event = {"session_id": "s", "cwd": str(repo.root), "hook_event_name": "Stop"}
            codes = [clerk(repo, "hook", "stop", "--agent", "claude", input=json.dumps(event))[0]
                     for _ in range(4)]  # fmt: skip
            self.assertEqual(codes, [2, 2, 2, 0])

    @until_built
    def test_decision_1_the_principle(self):
        self.assertIn(f"- {PRINCIPLE}", read("docs/explanation/product-principles.md"))

    @until_built
    def test_decision_2_who_looks_after_clerk(self):
        for name in ("README.md", "SECURITY.md"):
            with self.subTest(name=name):
                self.assertIn(KEEPER, read(name), f"decision 2: {name}")
        part = read("README.md").partition(" ## Who looks after it ")[2].partition(" ## ")[0]
        self.assertIn(KEEPER, part, "decision 2: the README's heading")
        self.assertIn("](SECURITY.md)", part, "decision 2: no link to SECURITY.md")

    def test_the_card_holds_the_words_that_the_tests_read(self):
        """Passes today, as it reads the card itself."""
        card = read(CARD)
        owner, _, builder = card.partition("## For the engineer")
        for words in (PRINCIPLE, KEEPER, TYPED):
            self.assertIn(words, owner)
        for name, sentences in (*OLD.items(), *TRUE.items()):
            for sentence in sentences:
                with self.subTest(name=name, sentence=sentence):
                    self.assertIn(sentence, builder)


if __name__ == "__main__":
    unittest.main()
