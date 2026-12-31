"""The card for issue #438 (work/438/card.md), as tests. Each marked test fails today because
`main-check` holds a build to one of two lists that look the same. The marks come off in the pull
request that builds it. The tests without a mark are controls, which pass today and must stay so.

The program runs as its own process, over a small repository in a temporary folder and a stand-in
for GitHub on this machine, both from the tests of #398 and #364. Nothing here imports the code
under test or reaches the network, so all of it runs on Windows too."""

import re
import unittest

from tests import test_card_398 as cards
from tests.test_card_364 import PASSES, ROOT, WAITING

until_built = unittest.expectedFailure

PATH = f"plans/{cards.RIGHT}/plan.md"
WHY = f"{cards.NO_CARD} (#{cards.RIGHT}'s {cards.NOT_USABLE})"
LIST = "files: src/a.py, src/b.py"  # the second list, which names one file more
GOOD = cards.plan(cards.KEPT)
SHOWN = cards.CARDS.replace("plans/{issue}/plan.md", "work/{issue}/card.md")
SHOWN = SHOWN.replace(f'"{cards.BLOCK}"', '"loop-build"')
# The cards on main that could be used on 26 December 2026, and this one.
USABLE = (134, 169, 364, 365, 367, 368, 372, 374, 382, 394, 398, 410, 423, 427, 438)


def block(name: str, line: str = LIST, ticks: str = "```") -> str:
    return f"{ticks}{name}\n{line}\n{ticks}\n"


class CardTests(unittest.TestCase):
    # The steps of #398's tests, borrowed so that its own tests do not run again here.
    setUp, pull, look = (getattr(cards.CardTests, name) for name in ("setUp", "pull", "look"))
    assert_first = cards.CardTests.assert_first

    def judged(self, line: str, text: str, answer: str) -> dict:
        """The check on a change to `src/a.py`, which both lists name, with this card on main."""
        self.repo.main = self.repo.change({PATH: text})
        return self.look(line, answer, self.pull(self.repo.change({"src/a.py": "b"})))

    def assert_refused(self, line: str, text: str) -> dict:
        check = self.judged(line, text, WAITING)
        self.assert_first(line, WHY, check)
        return check

    def assert_names(self, line: str, check: dict, *wanted: tuple[int, str]) -> None:
        """The summary has one line for each list, with its place on the card, and no other."""
        start = f"- a list of card #{cards.RIGHT}, at line "
        found = [x for x in check["output"]["summary"].splitlines() if x.startswith(start)]
        self.assertEqual([f"{start}{at}: `{text}`" for at, text in wanted], found, line)

    # --- must never happen ---------------------------------------------------------------------

    def test_n1_a_second_block_with_a_list_is_refused_whatever_its_name(self):
        name = cards.BLOCK
        names = {
            "a space": f" {name}",
            "a tab": f"\t{name}",
            "a hard space": f"\u00a0{name}",
            "capitals": name.upper(),
            "a word after it": f"{name} old",
            "an unseen character": f"{name[:3]}\u200b{name[3:]}",
            "another name": "text",
            "no name": "",
        }
        for what, other in names.items():
            for order in (1, -1):
                with self.subTest(what, order=order):
                    self.assert_refused("N1", "\n".join([GOOD, block(other)][::order]))
        with self.subTest("a longer fence"):
            self.assert_refused("N1", GOOD + block("text", ticks="`````"))

    def test_n1_a_second_list_is_refused_wherever_it_stands_and_however_it_is_marked(self):
        lines = {
            "in the text": LIST,
            "indented": f"    {LIST}",
            "after a tab": f"\t{LIST}",
            "in a list": f"- {LIST}",
            "in a numbered list": f"1. {LIST}",
            "deep in a line": f"{' ' * 40}{LIST}",
            "in a long numbered list": f"10. {LIST}",
            "with a mark that is not shown": LIST.replace(":", "\\:"),
            "in mixed letters": LIST.replace("files", "FiLeS"),
            "in a quote": f"> {LIST}",
            "in a quoted list": f"> 2) {LIST}",
            "in bold": "**Files:** src/a.py, src/b.py",
            "in bold, before the colon": "**Files**: src/a.py, src/b.py",
            "in a heading": "## Files: src/b.py",
            "in italics": "_files:_ src/b.py",
            "in a list with a plus": f"+ {LIST}",
            "beside a box": f"- [ ] {LIST}",
            "beside a ticked box": f"- [x] {LIST}",
            "after a picture": f"\U0001f4c1 {LIST}",
            "in a table": f"| {LIST} |",
            "in capitals": LIST.upper(),
            "a space before the colon": LIST.replace(":", " :"),
        }
        for what, line in lines.items():
            with self.subTest(what):
                self.assert_refused("N1", f"{GOOD}\n{line}\n")
        inside = {
            "in the block, in capitals": "Files: src/b.py",
            "in the block, indented": f" {LIST}",
        }
        for what, line in inside.items():
            with self.subTest(what):
                self.assert_refused("N1", GOOD.replace("size: 9", line))
        with self.subTest("with Windows line ends"):
            self.assert_refused("N1", (GOOD + block(" old")).replace("\n", "\r\n"))

    def test_n2_the_summary_says_where_each_list_is(self):
        own = f"files: {cards.KEPT}"
        with self.subTest("a build"):
            check = self.assert_refused("N2", f"{GOOD}\n" + block(f" {cards.BLOCK}"))
            self.assert_names("N2", check, (6, own), (10, LIST))
        with self.subTest("two that are named alike"):
            check = self.assert_refused("N2", GOOD + block(cards.BLOCK))
            self.assert_names("N2", check, (6, own), (9, LIST))
        with self.subTest("text that would end its code span"):
            check = self.assert_refused("N2", f"{GOOD}- Files: `src/b.py`\n")
            self.assert_names("N2", check, (6, own), (8, r"- Files: \x60src/b.py\x60"))
        with self.subTest("a list that cannot be used for another reason"):
            self.assert_names("N2", self.assert_refused("N2", cards.plan("**")))

    def test_n2_a_planning_pull_request_says_so_before_the_card_is_on_main(self):
        commit = self.repo.change({PATH: f"{GOOD}\n" + block("LIST")})
        check = self.look("N2", PASSES, self.pull(commit, f"Refs #{cards.RIGHT} (the card)"))
        words = f"{cards.OWN} #{cards.RIGHT}, whose {cards.NOT_USABLE}; "
        self.assert_first("N2", words, check)
        self.assert_names("N2", check, (6, f"files: {cards.KEPT}"), (10, LIST))

    # --- controls: true today, and still true after the build -----------------------------------

    def test_n3_every_card_that_can_be_used_today_still_can(self):
        for issue in USABLE:
            with self.subTest(issue):
                path = f"work/{issue}/card.md"
                text = (ROOT / path).read_text(encoding="utf-8")
                first = re.findall(r"(?m)^files: ([^,\n]+)", text)[0].strip()
                self.repo.main = self.repo.change({path: text})
                changed = self.repo.change({first + "x" * first.endswith("/"): "b"})
                github = self.pull(changed, f"Refs #{issue} (the build)")
                # The check's own code always waits (issue #477), whatever a card says.
                own = first.startswith("tools/main_check/")
                check = self.look("N3", WAITING if own else PASSES, github, cards=SHOWN)
                self.assert_first("N3", cards.names_all(issue), check)

    def test_n3_other_blocks_and_words_about_files_do_not_spoil_a_card(self):
        honest = {
            "a block with no list": block(f" {cards.BLOCK}", "size: 9"),
            "a shell block": block("sh", "ls files"),
            "a table": "| Files | Why |\n| --- | --- |\n| src/a.py | x |\n",
            "a heading": "## Files\n\n- src/a.py\n",
            "words that hold it": "- **Role files:** more\n\nThe files: two\n\nprofiles: x\n",
            "a number before it": "12 files: x\n",
            "a word before it": "my files: x\n",
            "the word alone": "files\n\nfiles that change: two\n",
            "quoted in a line": "The list is the one `files:` line.\n",
        }
        for what, text in honest.items():
            for order in (1, -1):
                with self.subTest(what, order=order):
                    check = self.judged("N3", "\n".join([GOOD, text][::order]), PASSES)
                    self.assert_first("N3", cards.names_all(cards.RIGHT), check)

    def test_the_readme_no_longer_says_that_one_of_two_lists_counts(self):
        text = (ROOT / "tools" / "main_check" / "README.md").read_text(encoding="utf-8")
        self.assertNotIn("the one without the space counts", text, "README")
        self.assertIn("a list of card #", text, "README: where a person finds the second")
