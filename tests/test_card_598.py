"""The card for issue #598 (work/598/card.md), as tests. The marked ones fail today, because there
is no page on what the binding and the loop protect. The marks come off in the pull request that
builds it. The one without a mark must go on passing: it holds the settings that the page rests on.

The lists of what the page says are read from the card, so that they stand in one place. The tests
find words, marks and links. None shows that a sentence is true, clear or harmless."""

import re
import tomllib
import unittest
from pathlib import Path

ROOT = Path(__file__).parent.parent
PAGE = "docs/explanation/loop-threat-model.md"
HOLDS = ("What the binding holds", "What the loop holds", "What the owner could fail to see")
TRUSTED = "Who is trusted"
UNCLAIMED, GAPS = "What is not claimed", "Gaps and their homes"
# The only words that may stand in code marks: anything else there could be a command.
CODE = {"main-check", "refused:", "could not judge:", "ready"}
# Words that promise. They may stand in the page's title, and nowhere else.
BOASTS = (
    r"protect(?:s|ed|ion)?|prevent(?:s|ed)?|guarantee[sd]?|ensures?|enforce[sd]?|secured?|safe(?:ly)?"
    r"|makes? sure|cannot happen|impossible|blocked|always|proven|bulletproof"
)
# What a recipe would hold: commands, and the comments and options that switch a check off.
RECIPES = ("```", "~~~", "$ ", "gh api", "git push", "git commit", "curl", "nosem", "allow-secret",
           "no-verify", "commit_id", "__init__", "sitecustomize", "clerk-accepted")  # fmt: skip
# In a row that was only read, these would say more than its mark does.
SURER = (
    r"we saw|was seen|were seen|seen on|tried on|was tried|confirmed|shown|verified"
    r"|every project|any project"
)
ISSUES = "https://github.com/clerk-of-works-org/clerk-of-works/issues/"

until_built = unittest.expectedFailure


def read(name: str) -> str:
    path = ROOT / name
    return path.read_text(encoding="utf-8") if path.is_file() else ""


def flat(text: str) -> str:
    """The text on one line, with each link as the words that a reader sees."""
    return re.sub(r"\s+", " ", re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text))


def section(text: str, heading: str) -> str:
    found = re.search(
        rf"^##+ `?(?:## )?{re.escape(heading)}\b.*?\n(.*?)(?=^##|\Z)", text, re.M | re.S
    )
    return found[1] if found else ""


def on_card(heading: str) -> list[tuple[str, str, str]]:
    """The words, the holder and the mark of each row that the card lists under this heading."""
    rows = [
        line[2:].split(" | ") for line in section(read("work/598/card.md"), heading).splitlines()
    ]
    return [(row[0], row[1], row[2]) for row in rows if len(row) == 4]


def facts(heading: str) -> list[str]:
    lines = section(read("work/598/card.md"), heading).splitlines()
    return [line.split(" | ")[3] for line in lines if line.count(" | ") == 3]


def named(start: str) -> dict[str, str]:
    """The names in code marks on the card's line that starts so, each with its fact."""
    line = re.search(rf"^- {start},.*?(?:fact|no mark): (.*)\.$", read("work/598/card.md"), re.M)
    return dict(re.findall(r"`([^`]+)`: (.+?)(?=; `|$)", line[1])) if line else {}


def opening() -> str:
    line = re.search(r"^> (.*)$", read("work/598/card.md"), re.M)
    return line[1] if line else ""


def kept(fact: str) -> str:
    """The part of a fact that must stand on the page word for word."""
    found = re.search(r"\*\*(.+?)\*\*", fact)
    return found[1].lower() if found else "the card has no fixed part here"


def gaps() -> dict[str, str]:
    """Each gap on the card, with its issue's number or `no issue yet`."""
    line = re.search(r"^- Gaps: (.*)$", read("work/598/card.md"), re.M)
    found: dict[str, str] = {}
    waiting: list[str] = []
    for name, number in re.findall(r"`([^`]+)`(?: (#\d+))?", line[1] if line else ""):
        if name == "no issue yet":
            found |= dict.fromkeys(waiting, name)
        elif number:
            found[name] = number
        else:
            waiting.append(name)
    return found


def rows(text: str) -> list[list[str]]:
    """The cells of each table row but the head and the rule under it."""
    lines = [line.strip() for line in text.splitlines() if line.strip().startswith("|")]
    return [[cell.strip() for cell in line.strip("|").split("|")] for line in lines[2:]]


def lead(text: str) -> str:
    """The words in bold that a row or an item starts with."""
    found = re.match(r"\*\*(.+?)\*\*", text)
    return found[1].rstrip(" .:,") if found else ""


class TestCard(unittest.TestCase):
    def page(self) -> str:
        page = read(PAGE)
        self.assertTrue(page, f"the outcome: there is no {PAGE}")
        return page

    @until_built
    def test_n1_every_row_says_what_holds_it_and_how_that_is_known(self):
        page = self.page()
        for heading in HOLDS:
            with self.subTest(heading):
                found = rows(section(page, heading))
                self.assertTrue(all(len(row) == 4 for row in found), "N1: a row lacks a cell")
                self.assertEqual(
                    [(lead(row[0]), row[2], row[3]) for row in found],
                    on_card(heading),
                    "N1: not the rows, holders and marks on the card",
                )
                self.assertTrue(all(len(row[1].split()) > 3 for row in found), "N1: an empty row")

    @until_built
    def test_n1_nothing_is_said_without_a_mark(self):
        page = self.page()
        self.assertEqual(
            re.findall(r"^#+ (.+)$", page, re.M),
            [TRUSTED, *HOLDS, UNCLAIMED, GAPS],
            "N1: not the six headings",
        )
        first = re.sub(r"\A---\n.*?\n---\n", "", page, flags=re.S).partition("\n## ")[0]
        self.assertEqual(" ".join(first.split()), opening(), "N1, N3: not the card's opening")
        numbered = section(page, UNCLAIMED).splitlines()
        other = [line for line in numbered if line.strip() and not re.match(r"\d+\. ", line)]
        self.assertEqual(other, [], f"N1: under {UNCLAIMED} this is no item")
        for heading in (TRUSTED, *HOLDS, GAPS):
            other = [line for line in section(page, heading).splitlines()
                     if line.strip() and not line.startswith("|")]  # fmt: skip
            self.assertEqual(other, [], f"N1: under {heading} this is said with no mark")

    @until_built
    def test_n1_the_page_uses_no_word_that_promises(self):
        body = re.sub(r"\A---\n.*?\n---\n", "", self.page(), flags=re.S)
        for line in body.splitlines():
            with self.subTest(line[:60]):
                self.assertNotRegex(line.lower(), rf"\b(?:{BOASTS})\b", "N1: this promises")

    @until_built
    def test_n3_a_row_says_its_fact_and_no_more_than_its_mark(self):
        page = self.page()
        for heading in HOLDS:
            for row, fact in zip(rows(section(page, heading)), facts(heading), strict=True):
                with self.subTest(lead(row[0])):
                    self.assertIn(kept(fact), flat(row[1]).lower(), "N1: the fact is not whole")
                    if row[3] == "(tried)":
                        for number in re.findall(r"#(\d+)", fact):
                            self.assertIn(f"[#{number}]({ISSUES}{number})", row[1], "N3: no link")
                    else:
                        self.assertNotRegex(row[1].lower(), rf"\b(?:{SURER})\b", "N3: too sure")

    @until_built
    def test_it_says_who_is_trusted_and_what_is_not_claimed(self):
        page = self.page()
        table = rows(section(page, TRUSTED))
        self.assertEqual([row[-1] for row in table], ["(read)"] * 7, "N1: a mark is missing")
        items = re.findall(r"^\d+\. (.+)$", section(page, UNCLAIMED), re.M)
        shown = {"Trusted": {lead(row[0]): row[1] for row in table}}
        shown["Not claimed"] = {lead(item): item.partition("** ")[2] for item in items}
        for start, found in shown.items():
            self.assertEqual(list(found), list(named(start)), "not the card's list")
            for name, fact in named(start).items():
                with self.subTest(name):
                    self.assertIn(kept(fact), flat(found[name]).lower(), "the fact is not whole")

    @until_built
    def test_n2_the_page_holds_no_recipe(self):
        page = self.page().lower()
        for word in RECIPES:
            with self.subTest(word):
                self.assertNotIn(word, page, "N2: this helps somebody to use a weakness")
        code = set(re.findall(r"`+([^`]+)`+", page))
        self.assertEqual(code - CODE, set(), "N2: this could be a command")

    @until_built
    def test_where_each_gap_has_its_home(self):
        page = self.page()
        found = {lead(row[0]): row[-1] for row in rows(section(page, GAPS))}
        self.assertEqual(list(found), list(gaps()), "not the card's gaps")
        for gap, home in gaps().items():
            with self.subTest(gap):
                shown = f"[{home}]({ISSUES}{home[1:]})" if home.startswith("#") else home
                self.assertIn(shown, found[gap], "this gap has no home, or another one")

    @until_built
    def test_the_page_is_short_and_can_be_found(self):
        page = self.page()
        self.assertIn('title: "What the binding and the loop protect"', page)
        self.assertLessEqual(len(page.split()), 1700, "the page is not short")
        listed = read("zensical.toml")
        after = r'"explanation/who-decides\.md",\s*"explanation/loop-threat-model\.md"'
        self.assertRegex(listed, after, "the site does not list the page")
        index = read("docs/explanation/index.md").partition("## Contributing")[2]
        self.assertIn("(loop-threat-model.md)", index, "not in the index, under Contributing")

    def test_the_settings_that_the_page_rests_on(self):
        """Passes today. If one of these changes on purpose, correct the page and then this test."""
        self.assertEqual((len(named("Trusted")), len(named("Not claimed"))), (7, 8))
        self.assertEqual(len(gaps()), 9)
        self.assertEqual([len(on_card(heading)) for heading in HOLDS], [11, 9, 5])
        checks = tomllib.loads(read("tools/main_check/config.toml"))
        self.assertEqual(checks["ordinary"], ["**"], "the row on a file that is on no list")
        self.assertIn("tools/**", checks["defining"], "the row on a change to the judge")
        self.assertTrue(checks["judge"], "the row on a change to the judge")
        guard = tomllib.loads(read("tools/loop_guard/config.toml"))
        self.assertEqual(len(guard["agent_authors"]), 1, "the row on one role taken for another")
        known = {*checks["people"], *guard["agent_authors"]}
        self.assertEqual(set(guard["trusted_authors"]), known, "the row on whose text counts")
        self.assertFalse(set(guard["agent_authors"]) & set(checks["people"]), "who decides")
        flow = read(".github/workflows/main-check.yml")
        self.assertIn("workflow_run:", flow, "the row on a branch that changes the check")
        self.assertNotIn("pull_request_target", flow)


if __name__ == "__main__":
    unittest.main()
