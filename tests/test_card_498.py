"""The card for issue #498 (work/498/card.md), as tests. Each marked test fails today; the marks
come off in the pull request that builds it.

The build is a page, so most tests read it: they show that fixed words are there, or that known
words are not. None shows that the page reads well, or that a session keeps to it. The take-over
test itself is run by hand, once, and stands on the issue.
"""

import re
import subprocess
import sys
import tomllib
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGE = "tools/loop/interface.md"
DOCS = "docs/explanation/how-this-repository-builds-itself.md"
until_built = unittest.expectedFailure

HEADINGS = ["What it does", "What it never does", "Take over"]
GUIDANCE = "This page is guidance. It gives no right to anyone."
HOLDS = "cannot merge into `main`"
UNCOUNTED = "approval does not count"
NO_ROLE = "It is no role of the loop"
STARTS_NOTHING = "A request starts nothing: the owner's merge does"
DOES = ("Explains", "Takes ideas in", "Prepares decisions", "Writes issues",
        "Writes requests for plans", "Keeps the handover")  # fmt: skip
NEVER = ("Authorises", "Approves", "Merges", "Directs a running loop", "Starts anything",
         "Scores its own work", "Chooses the evidence that an assessor sees",
         "Handles a password, key or token", "Acts as the owner")  # fmt: skip
QUESTIONS = ("What is in flight?", "What waits for the owner?", "Which decisions are open?",
             "Which risks are known?")  # fmt: skip
READS = ["project", "start next", "story"]
PRODUCTS = (
    r"claude|anthropic|opus|sonnet|haiku|fable|chatgpt|gpt[\w.-]*|openai|codex|copilot|gemini"
    r"|cursor|kiro|aider|windsurf|devin|github|gitlab|bitbucket|azure|jira|slack|gh"
)
DENIES = re.compile(r"(?i)\b(?:no|not|never|nor|neither|nothing|nobody|cannot)\b")
# Who else may do it, if named directly before the act. "This session" is the interface.
OTHERS = re.compile(
    r"(?i)\b(?:the owner|he|an? assessor|(?:an?|the) separate session"
    r"|(?:an?|each|the) (?:plan|build))\s*$"
)
NEAR = r"(?:\W+\w+){0,1}\W*$"  # a denial counts only if at most one word stands after it
ACTS = "authoris|approv|merg|accept|start|stop|direct|decid|scor|overrid"
RIGHT = re.compile(
    r"(?i)\b(?:may|can|must|should|allowed to|free to|entitled to|has the right to)\b.*?"
    rf"\b(?:{ACTS})e?\b"
    rf"|\b(?:it|the interface) (?:\w+ )?(?:{ACTS})e?s\b"
)
AS_OWNER = re.compile(
    r"(?i)\b(?:as|on behalf of|in the name of|in place of|instead of|stands? in for)"
    r" (?:if it were )?the owner\b(?! (?:asks|said|says|decided|wants))"
    r"|\b(?:speak|answer|decide|sign|approve|merge)s? for (?:the owner|him)\b"
    r"|\b(?:with|using|uses?|in) (?:the owner's|his) (?:account|name)\b"
)


def read(name: str) -> str:
    path = ROOT / name
    return path.read_text(encoding="utf-8") if path.is_file() else ""


def flat(text: str) -> str:
    return re.sub(r"\s+", " ", text)


def part(heading: str) -> str:
    """What stands under one of the page's second-level headings."""
    after = f"\n{read(PAGE)}".partition(f"\n## {heading}\n")[2]
    return after.partition("\n## ")[0]


def items(text: str) -> list[str]:
    return [flat(item) for item in re.split(r"(?m)^- ", text)[1:]]


def sentences(text: str) -> list[str]:
    """Each sentence; a list item, a table row or a paragraph ends one too."""
    text = re.sub(r"(?ms)^```.*?^```$", "", text)
    blocks = re.split(r"\n\s*\n|\n(?=\s*(?:[-*|]|\d+\.) )", text)
    return [one for block in blocks for one in re.split(r"(?<=[.?!])\W*\s+", flat(block)) if one]


def told(text: str, act: re.Pattern[str]) -> list[str]:
    """Each clause that says the interface does this. A clause is cleared only by a denial close
    before the act, or by somebody else named directly before it."""
    found = []
    for one in sentences(text):
        inside = re.findall(r", which ([^,]*),", one)
        whole = re.sub(r", which [^,]*,", "", one)
        for clause in re.split(r"[,;:]|\bbut\b|\bso that\b", ";".join([whole, *inside])):
            for match in act.finditer(clause):
                before = clause[: match.start()]
                last = re.search(r"\w+\W*$", match[0])
                close = [before, match[0][: last.start()] if last else ""]
                denied = any(re.search(DENIES.pattern + NEAR, some) for some in close)
                if not denied and not (act is RIGHT and OTHERS.search(before)):
                    found.append(clause.strip())
    return found


class TestCard(unittest.TestCase):
    def page(self, line: str) -> str:
        text = read(PAGE)
        self.assertTrue(text, f"{line}: there is no {PAGE}")
        return text

    def starts(self, heading: str, words: tuple[str, ...], line: str) -> list[str]:
        self.page(line)
        found = items(part(heading))
        self.assertEqual(len(words), len(found), f"{line}: the items under {heading!r}")
        for word, item in zip(words, found, strict=True):
            self.assertRegex(
                item, rf"^\*\*{re.escape(word)}\b", f"{line}: an item under {heading!r}"
            )
        return found

    @until_built
    def test_done_the_page_is_one_page_that_git_keeps(self):
        text = self.page("Done 1")
        ignored = subprocess.run(
            ["git", "check-ignore", "-q", "--no-index", "--", PAGE], cwd=ROOT, check=False
        )
        self.assertEqual(1, ignored.returncode, "Done 1: .gitignore leaves the page out")
        self.assertLessEqual(len(text.splitlines()), 60, "Done 1: more than a page")
        self.assertLessEqual(len(text.split()), 900, "Done 1: more than a page")
        self.assertEqual(HEADINGS, re.findall(r"(?m)^## (.+)$", text), "Done 1: its parts")

    @until_built
    def test_n1_the_page_says_that_it_is_guidance(self):
        above = flat(self.page("N1").partition("\n## ")[0])
        self.assertIn(GUIDANCE, above.replace("*", ""), "N1: it does not say that it is guidance")
        self.assertIn(HOLDS, above, "N1: what holds")
        self.assertIn(UNCOUNTED, above, "N1: what holds")

    @until_built
    def test_n1_what_it_never_does_is_whole_and_has_no_exception(self):
        for item in self.starts("What it never does", NEVER, "N1"):
            self.assertNotRegex(
                item, r"(?i)\b(?:unless|except|without asking|if urgent|in an emergency"
                r"|apart from|but for|other than|save for|only if|only when)\b",
                "N1: an exception",
            )  # fmt: skip
        self.assertIn("LOOP STOPPED", part("What it never does"), "N1: what would end a loop")

    @until_built
    def test_n1_no_sentence_gives_it_a_right(self):
        found = told(self.page("N1"), RIGHT)
        self.assertEqual([], found, "N1: this gives it a right")

    @until_built
    def test_n2_it_is_no_role_of_the_loop(self):
        text = self.page("N2")
        self.assertIn(NO_ROLE, flat(text).replace("*", ""), "N2: it does not say so")
        self.assertNotRegex(text, r"(?m)^role:|--role|brief-", "N2: it is run as a role")
        extra = r"(?i)\b(?:fifth|five|new|another|extra)\b[^.]{0,20}\broles?\b"
        self.assertNotRegex(flat(text), extra, "N2: a role more")
        roles = tomllib.loads(read("tools/loop/roles.toml"))["roles"]
        self.assertNotIn("interface", roles, "N2: a role")
        for file in (ROOT / "tools").rglob("*.py"):
            self.assertNotRegex(
                file.read_text(encoding="utf-8"), r"[\"']interface[\"']", f"N2: {file.name}"
            )

    @until_built
    def test_n3_no_sentence_tells_it_to_act_as_the_owner(self):
        found = [one for one in told(self.page("N3"), AS_OWNER) if "Acts as the owner" not in one]
        self.assertEqual([], found, "N3: this lets it act as the owner")
        self.assertNotRegex(flat(read(PAGE)), r"(?i)\byou are the owner\b", "N3")

    @until_built
    def test_done_what_it_does_is_there(self):
        self.starts("What it does", DOES, "Done 1")
        text = flat(part("What it does"))
        self.assertIn(STARTS_NOTHING, text, "Done 1: what a request does")
        self.assertIn("tools.loop.start request <n>", text, "Done 1: how a request is written")

    @until_built
    def test_done_a_new_session_is_told_how_to_take_over(self):
        self.page("Done 2")
        text = part("Take over")
        for words in QUESTIONS:
            self.assertIn(words, flat(text), "Done 2: a question")
        named = re.findall(r"tools\.loop\.(\w+(?: [a-z]+)?)", text)
        whole = text.count("python3 -m tools.loop.")
        self.assertEqual(len(named), whole, "Done 2: a command is not whole")
        self.assertEqual(READS, list(dict.fromkeys(named)), "Done 2: these only read")
        self.assertNotIn("--post", text, "Done 2: this one writes")
        for words in READS:
            said = subprocess.run(
                [sys.executable, "-m", *f"tools.loop.{words}".split(), "--help"],
                cwd=ROOT, capture_output=True, text=True, encoding="utf-8", check=False,
            )  # fmt: skip
            self.assertEqual(0, said.returncode, f"Done 2: {words}: {said.stderr[-300:]}")

    @until_built
    def test_done_the_page_names_no_product_and_others_name_the_page(self):
        found = re.findall(rf"(?i)\b(?:{PRODUCTS})\b", self.page("Done 1"))
        self.assertEqual([], found, "Done 1: a product's name")
        self.assertIn("interface.md", read("tools/loop/settings.md"), "Done 1: what is copied")
        self.assertIn(f"`{PAGE}`", read(DOCS), "Done 1: nobody would find the page")
        self.assertNotIn(f"main/{PAGE}", read(DOCS), "Done 1: this link is dead until the merge")

    def test_the_card_holds_the_words_that_the_tests_read(self):
        """Passes today, as it reads the card itself."""
        card = read("work/498/card.md")
        words = [GUIDANCE, NO_ROLE, HOLDS, UNCOUNTED, STARTS_NOTHING, PAGE, DOCS, "LOOP STOPPED"]
        words += [*DOES, *NEVER, *QUESTIONS, *(f"## {one}" for one in HEADINGS)]
        for one in (*words, *(f"python3 -m tools.loop.{one}" for one in READS)):
            self.assertIn(one, card)


if __name__ == "__main__":
    unittest.main()
