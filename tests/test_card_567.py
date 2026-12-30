"""The card for issue #567 (work/567/card.md), as tests. Each marked test fails today; the marks
come off in the pull request that builds it.

The project check runs as its own process, from a copy of `tools/` as a session unpacks it. Its
cases are those of #452's tests, which run here again with both forms of the question. The texts
to copy are read from `launchers.md`, and their command runs in a shell as it stands there.

What none shows: that auto mode lets a reviewer start, or that a session does what a text says.
"""

import hashlib
import os
import re
import subprocess
import sys
import tomllib
import unittest
from pathlib import Path

from tests import test_card_368 as cards
from tests import test_card_452 as settings

ROOT = Path(__file__).resolve().parents[1]
until_built = unittest.expectedFailure
posix_only = unittest.skipIf(os.name == "nt", "the texts are for a POSIX shell")

# The fixed words on the card. A test reads no others.
SHORT, YES = "--short", "yes: the settings agree\n"

HERE = f"https://github.com/{cards.REPO}"
ASKS = "(cd <folder> && python3 -m tools.loop.project --checkout <the folder you stand in>)"
ASKS_SHORT = f"{ASKS[:-1]} {SHORT})"
ENDS = f"Then run `{ASKS}`, and end on anything but exit 0, writing nothing anywhere."
UNPACK = "git archive origin/main tools | tar -x -C <folder>"
STILL = "(cd <folder> && python3 -m tools.loop.start still <the number at the end of the link>)"
MODEL = "--model <your own model, as maker/model> --post"
START = {
    "build": f"(cd <folder> && python3 -m tools.loop.start card <pull> --role <role> {MODEL})",
    "plan": f"(cd <folder> && python3 -m tools.loop.start plan <pull> --role <role> {MODEL})",
}
# Each text to copy as it stood when the card was written, without the option. A later card that
# changes a text gives its new value here.
TEXTS = {
    "build": "ff5a8276f5eda80046c099c6f8873b1a72160a2bf2cb901dddd2e503be8d50d8",
    "plan": "8085dea8f5daf462181e142be489ca186a4ed75759a26682daefe357a9ebd29d",
    "offer": "69ce89edc8864d929e8fb1b4e66cb45e559f9b994b90120b24e2b54b4fdcab30",
}
# Settings that #452's cases do not touch: the tables `[steps]` and `[tests]`.
OWN = 'runner = "own"\nall = "x"\nsome = "x"\ncount = "x"'
TABLES = {
    "a step's line is gone": (r"(?m)^lint = .*$", ""),
    "Clerk is left out": (r"(?m)^check-branch = .*$", 'check-branch = "none"'),
    "a step's name is taken": (r"(?m)^evals = ", "size = "),
    "no such runner": (r"(?m)^runner = .*$", 'runner = "nope"'),
    "a list is no list": (r"(?m)^files = .*$", 'files = "tests"'),
    "a count with no group": (r"(?m)^runner = .*$", OWN),
}
# The tests of #452 that ask the settings.
CASES = (
    "test_n1_the_settings_that_name_the_owner_agree_or_nothing_goes_on",
    "test_n3_settings_that_were_copied_and_not_changed_are_refused",
    "test_n4_a_setting_that_is_missing_or_empty_stops_and_is_named",
    "test_n5_a_step_runs_the_settings_command_and_never_the_branchs",
    "test_done_a_session_gets_each_name_that_its_file_leaves_open",
)


def text_for(what: str) -> str:
    """The text to copy for a build, a plan or an offer."""
    text = (ROOT / "tools/loop/launchers.md").read_text(encoding="utf-8")
    under = text.partition(f"\n## The text to copy for a{'n' * (what == 'offer')} {what}\n")[2]
    return under.partition("\n```text\n")[2].partition("\n```\n")[0]


class Card567(settings.Tools):
    def ask(self, tools: Path, checkout: Path, *more: str) -> settings.Said:
        return self.run_it(tools, "project", "--checkout", str(checkout), *more)

    @until_built
    def test_n1_every_case_of_452_ends_the_same_way_in_both_forms(self):
        asked = []

        class Both(settings.Card452):
            def settings(self, tools: Path, checkout: Path) -> settings.Said:
                full = super().settings(tools, checkout)
                words = ("project", "--checkout", str(checkout), SHORT)
                asked.append((full, self.run_it(tools, *words)))
                return full

        for name in CASES:
            result = unittest.TestResult()
            Both(name).run(result)
            self.assertTrue(result.wasSuccessful(), f"#452's own {name}: {result}")
        for name, change in TABLES.items():
            tools = self.tools()
            self.edit(tools, settings.FILE, *change)
            full = Both().settings(tools, self.checkout(HERE))
            self.assertEqual(6, full.exit, f"a case of its own, {name}: {full.text[-300:]}")
        tools = self.tools()
        (tools / settings.CHECK).unlink()
        full = Both().settings(tools, self.checkout("https://github.com/acme/widgets"))
        self.assertEqual(4, full.exit, "a wrong origin, in a project without main-check")
        self.assertEqual({0, 4, 6}, {full.exit for full, _ in asked}, "every kind of answer")
        # On Windows #452 skips most of its cases of a missing setting.
        self.assertGreater(len(asked), 25 if os.name == "nt" else 60, "the cases that ran")
        for full, short in asked:
            with self.subTest(full.text[:90]):
                self.assertEqual(full.exit, short.exit, f"N1: the exit code. {short.text[-300:]}")
                said = full.text if full.exit else YES
                self.assertEqual(said, short.text, "N1: a reason in full, or the one line")

    @until_built
    def test_n2_the_yes_is_the_same_line_whatever_the_settings_hold(self):
        ours, theirs = self.tools(), self.tools(settings.theirs)
        older = f"https://github.com/{settings.OURS['other-repository']}"
        for name, tools, origin in (
            ("ours", ours, HERE),
            ("ours, under its older name", ours, older),
            ("another project's", theirs, "https://github.com/acme/widgets"),
        ):
            with self.subTest(name):
                said = self.ask(tools, self.checkout(origin), SHORT)
                self.assertEqual((0, YES), (said.exit, said.text), "N2: one line, and no setting")

    def test_n3_without_the_option_the_listing_is_what_it_was(self):
        """A control: it passes today, and has to go on passing."""
        held = tomllib.loads((ROOT / settings.FILE).read_text(encoding="utf-8"))["commands"]
        lines = [f"<{one}>: {(settings.OURS | held)[one]}\n" for one in settings.PLACES]
        said = self.ask(self.tools(), self.checkout(HERE))
        self.assertEqual((0, "".join(lines)), (said.exit, said.text), "N3: the listing")
        tools, other = self.tools(), self.checkout("https://github.com/acme/widgets")
        self.edit(tools, settings.CHECK, r'people = \["RyxnThompson"\]', 'people = ["ada"]')
        said = self.ask(tools, other)
        no = "no: main-check lets ada decide, not RyxnThompson alone; this checkout is of "
        no += f"acme/widgets, and the settings are for {cards.REPO}\n"
        self.assertEqual((4, no), (said.exit, said.text), "N3: a no, with two reasons")
        self.edit(tools, settings.FILE, r"(?m)^clerk = .*$", "")
        said = self.ask(tools, other)
        lost = "could not read: `clerk` in tools/loop/project.toml is missing, or is not one line "
        self.assertEqual((6, f"{lost}of text\n"), (said.exit, said.text), "N3: a missing key")

    def test_n3_whoever_needs_the_listing_still_asks_for_it(self):
        """A control: it passes today, and has to go on passing."""
        texts = {"the offer's text": text_for("offer")}
        for name in ("engineer.md", "reviewer.md", "interface.md"):
            texts[name] = (ROOT / "tools/loop" / name).read_text(encoding="utf-8")
        for name, text in texts.items():
            with self.subTest(name):
                self.assertIn("python3 -m tools.loop.project --checkout <", text, "N3: it asks")
                self.assertNotIn(SHORT, text, "N3: it needs every line")

    def test_n4_the_texts_run_the_same_commands_and_end_on_the_same_answers(self):
        """A control: it passes today, and has to go on passing."""
        for what, start in START.items():
            with self.subTest(what):
                text = text_for(what).replace(ASKS_SHORT, ASKS)
                ran = re.findall(r"`((?:\(cd|git|mktemp)[^`]*)`", text)
                commands = ["git fetch origin main", "mktemp -d", UNPACK, ASKS, start, STILL]
                self.assertEqual(commands, ran, "N4: the commands, in their order")
                self.assertIn(ENDS, text, "N4: what ends the session")

    def test_n3_n4_nothing_else_in_the_three_texts_changes(self):
        """A control: it passes today, and has to go on passing."""
        for what, value in TEXTS.items():
            with self.subTest(what):
                text = text_for(what)
                if what in START:
                    text = text.replace(ASKS_SHORT, ASKS)
                now = hashlib.sha256(text.encode()).hexdigest()
                self.assertEqual(value, now, "N3, N4: only the option may be added")

    @posix_only
    @until_built
    def test_done_the_texts_print_no_command_before_the_start(self):
        tools = self.tools()
        good, other = self.checkout(HERE), self.checkout("https://github.com/acme/widgets")
        for what in START:
            asks = re.search(r"\(cd <folder> && python3 -m tools\.loop\.project[^`]*\)",
                             text_for(what))  # fmt: skip
            for checkout, code in ((good, 0), (other, 4)):
                with self.subTest(what, exit=code):
                    line = asks[0].replace("<folder>", f"'{tools}'")
                    line = line.replace("<the folder you stand in>", f"'{checkout}'")
                    line = line.replace("python3", f"'{sys.executable}'")
                    done = subprocess.run(["sh", "-c", line], capture_output=True,
                                          encoding="utf-8", timeout=120)  # fmt: skip
                    said = done.stdout
                    self.assertEqual("", done.stderr, "Done: the answer goes to stdout")
                    self.assertEqual(code, done.returncode, f"Done: the exit code. {said[-300:]}")
                    if code:
                        self.assertIn("acme/widgets", said, "Done: the reason is still given")
                    else:
                        self.assertEqual(YES, said, "Done: all that is printed before the start")


if __name__ == "__main__":
    unittest.main()
