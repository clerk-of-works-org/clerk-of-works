"""The card for issue #490 (work/490/card.md), as tests. The marked ones fail today, because a
second `clerk init` adds to the AGENTS.md that Clerk wrote, or says less than the card asks. The
marks come off in the pull request that builds it. Those without a mark must go on passing.

Clerk runs in a process of its own, in a throwaway repository. What it wrote in 0.9.0 and in 0.6.0
stands here in full, so that a build cannot change what it is judged by."""

import os
import subprocess
import sys
import unittest
from pathlib import Path

from tests.helpers import TempRepo

SRC = Path(__file__).parent.parent / "src"
KEYS = "Never commit secrets, `.env` files or keys."
STATE = (
    "Do commit `.clerk/state/` on the task branch. `.clerk/local/` is per-machine and gitignored."
)
EDIT = (
    "Never edit `AGENTS.md`, `.clerk/config.toml`, agent hook settings or CI config. Ask a human."
)
SKIP = "Never skip hooks (`--no-verify`) or weaken tests to make code pass."
CHECK = "Run `clerk check --worktree` before saying you are done."
RULES = (KEYS, STATE, EDIT, SKIP, CHECK)
INTRO = "Keep this file short. Only add what an agent cannot work out from the code."
FIRST = "Write the failing test first, then the smallest change that passes it."
# What 0.7.0 to 0.9.0 wrote, and main does today.
WROTE = f"""# Agent instructions

{INTRO}

## Red lines

- {KEYS}
- {STATE}
- {EDIT}
- {SKIP}

## How to work

1. Agree a short spec and acceptance tests before writing code.
2. {FIRST}
3. Keep each change small (under 400 changed lines) and on its own branch.
4. {CHECK}
5. Record progress with `clerk task log <id> "<note>"` so the next session can resume.

## Commands

<!-- Fill in: how to install, run, test and lint this project. -->

- Test: (add your test command)
- Lint: (add your lint command)
- In a team, `clerk team status` shows other branches and conflicts

## Detail on demand

Workflow and standards live in skills (`.agents/skills/`). Load one only when the task needs it.
"""
# What 0.4.0 to 0.5.0 wrote; 0.6.0 had the line on teams as well.
OLD_KEYS = "- Never commit secrets, `.env` files, keys or state files.\n"
WROTE_OLD = WROTE.replace(f"- {KEYS}\n- {STATE}\n", OLD_KEYS).replace(
    "- In a team, `clerk team status` shows other branches and conflicts\n", ""
)
START, END = "<!-- clerk-of-works:start -->", "<!-- clerk-of-works:end -->"
SKILL = "`.agents/skills/engineering-workflow/SKILL.md` (load when starting or resuming a task)"
SECTION = f"""
{START}
## Clerk of Works

- {KEYS}
- {STATE}
- {EDIT}
- {SKIP}
- {CHECK}
- Workflow skill: {SKILL}.
{END}
"""
PACK = "uk-public-sector"
POINTER = f"- Standards pack: `.agents/skills/{PACK}/SKILL.md` (load when it applies to the task)."
CLERKS, LACKS = "leave   AGENTS.md (clerk wrote it", "not in it word for word"
OURS = "# Ours\n\n- Be kind.\n"


def _cut(rule: str, instead: str = "") -> str:
    """Clerk's file with one rule gone, or with other words in its place."""
    line = next(x for x in WROTE.splitlines(keepends=True) if rule in x)
    return WROTE.replace(line, instead)


class Card490(unittest.TestCase):
    def setUp(self):
        self.repo = TempRepo()
        self.addCleanup(self.repo._tmp.cleanup)
        self.file = self.repo.root / "AGENTS.md"

    def init(self, *more: str) -> str:
        """What `clerk init` says."""
        env = {k: v for k, v in os.environ.items() if not k.startswith(("CLAUDE", "CLERK", "GIT_"))}
        done = subprocess.run(
            [sys.executable, "-m", "clerk_of_works", "init", "--agents", "claude", *more],
            cwd=self.repo.root,
            env=env | {"PYTHONPATH": str(SRC), "PYTHONUTF8": "1", "CLERK_NO_UPDATE_CHECK": "1"},
            stdin=subprocess.DEVNULL,
            capture_output=True,
            encoding="utf-8",
            timeout=60,
        )
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        return done.stdout

    def with_file(self, text: str | bytes, *more: str) -> tuple[str, bytes, bytes]:
        """What `init` says of a project with this file, and its bytes before and after."""
        before = text if isinstance(text, bytes) else text.encode()
        self.file.write_bytes(before)
        return self.init(*more), before, self.file.read_bytes()

    def named(self, said: str) -> list[str]:
        """The rules that `init` says the file lacks."""
        self.assertEqual(LACKS in said, any(f"- {rule}\n" in said for rule in RULES), said)
        return [rule for rule in RULES if f"- {rule}\n" in said]

    @unittest.expectedFailure
    def test_a_file_that_clerk_wrote_stays_as_it_is(self):
        filled = WROTE.replace("(add your test command)", "`make test`").replace(
            "(add your lint command)", "`make lint`"
        )
        edited = {
            "as 0.9.0 wrote it": WROTE,
            "with commands": filled,
            "with a title and text of its own": filled.replace("# Agent instructions", "# Shop")
            .replace(INTRO, "This is the shop's website.")
            .replace("## How to work", "## How we work"),
            "with a section of its own": filled + "\n## Style\n\n- Tabs, not spaces.\n",
            "with other list marks": filled.replace("\n- ", "\n* ").replace("\n4. ", "\n9) "),
            "with lines wrapped": filled.replace(" or weaken", "\n  or weaken").replace(
                " Load one", "\nLoad one"
            ),
            "with Windows line endings": filled.replace("\n", "\r\n"),
            "with a comment sign in code": filled.replace("# Agent", "Use `<!--` here.\n\n# Agent"),
        }
        for name, text in edited.items():
            with self.subTest(name):
                said, before, after = self.with_file(text)
                self.assertEqual(after, before, f"card, After, line 1: {name}")
                self.assertIn(CLERKS, said, "card: what init says")
                self.assertEqual(self.named(said), [], "card: every rule is there")

    @unittest.expectedFailure
    def test_a_rule_that_clerks_file_lacks_is_named(self):
        cases = {
            "from 0.5.0": (WROTE_OLD, [KEYS, STATE]),
            "one cut": (_cut(SKIP), [SKIP]),
            "one reworded": (_cut(EDIT, "- Never edit `AGENTS.md`.\n"), [EDIT]),
            "one with an exception": (_cut(SKIP, f"- {SKIP} Unless in a hurry.\n"), [SKIP]),
            "one with a second paragraph": (_cut(SKIP, f"- {SKIP}\n\n  Or not.\n"), [SKIP]),
            "one struck out": (_cut(SKIP, f"- ~~{SKIP}~~\n"), [SKIP]),
            "one in a comment": (_cut(KEYS, f"<!--\n- {KEYS}\n- Old.\n-->\n"), [KEYS]),
            "one in a code sample": (_cut(CHECK, f"\n```text\n- {CHECK}\n- Old.\n```\n"), [CHECK]),
            "one in another code sample": (_cut(SKIP, f"\n~~~\n\n- {SKIP}\n\n~~~\n"), [SKIP]),
            "one in a sample with a sample": (
                _cut(SKIP, f"\n````\n```\n\n- {SKIP}\n\n```\n~~~\n\n- {SKIP}\n\n````\n"),
                [SKIP],
            ),
            "one in an open comment": (_cut(SKIP) + f"\n<!--\n\n- {SKIP}\n", [SKIP]),
            "one in an open code sample": (_cut(SKIP) + f"\n```\n\n- {SKIP}\n", [SKIP]),
            "two lines left": (f"# Shop\n\n{INTRO}\n\n1. {FIRST}\n", RULES),
            "all cut": (WROTE[: WROTE.index("## Red")] + WROTE[WROTE.index("5. ") :], RULES),
        }
        for name, (text, lacks) in cases.items():
            for more in ((), ("--dry-run",)):
                with self.subTest(name, more=more):
                    said, before, after = self.with_file(text, *more)
                    self.assertEqual(after, before, f"card, After: {name}")
                    self.assertIn(CLERKS, said, "card: what init says")
                    self.assertEqual(self.named(said), list(lacks), f"card, N2: {name}")

    @unittest.expectedFailure
    def test_a_pack_is_still_listed_in_clerks_file(self):
        for name, text in {
            "its own end": WROTE,
            "a person's end": WROTE + "\n## Us\n\nHi",
            "blank lines": WROTE + "\n\n\n",
            "Windows line endings": (WROTE + "\n\n").replace("\n", "\r\n"),
            "Clerk's end mark in a sentence": f"{WROTE}\nWe use `{END}` elsewhere.\n",
        }.items():
            with self.subTest(name):
                _, before, after = self.with_file(text, "--pack", PACK)
                self.assertTrue(after.startswith(before), "card, N1")
                self.assertEqual(after[len(before) :].decode().strip(), POINTER, "card: the pack")
                self.init("--pack", PACK)
                self.assertEqual(self.file.read_bytes(), after, "card: the pack, once")

    @unittest.expectedFailure
    def test_a_marked_section_without_its_rules_is_named(self):
        for text, lacks in (
            (OURS + SECTION, []),
            (OURS + SECTION.replace(f"- {SKIP}\n", ""), [SKIP]),
            (OURS + SECTION.replace(SKIP, f"{SKIP} Unless in a hurry."), [SKIP]),
            (OURS + SECTION.replace(f"- {KEYS}\n", f"<!--\n- {KEYS}\n- Old.\n-->\n"), [KEYS]),
            (OURS + f"\n{START}\n{END}\n", list(RULES)),
        ):
            with self.subTest(lacks=lacks):
                said, before, after = self.with_file(text)
                self.assertEqual(after, before, "card, N1")
                self.assertIn("clerk section already present", said)
                self.assertEqual(self.named(said), lacks, "card, N2: a marked section")

    @unittest.expectedFailure
    def test_a_projects_own_text_keeps_every_byte(self):
        windows = OURS.replace("\n", "\r\n")
        for name, text in {
            "as it is on Linux": OURS.encode(),
            "Windows line endings": windows.encode(),
            "not UTF-8": OURS.replace("kind", "caf\xe9").encode("latin-1"),
            "no line end": OURS.rstrip("\n").encode(),
            "blank lines at the end": (OURS + "\n\n").encode(),
        }.items():
            with self.subTest(name):
                _, before, after = self.with_file(text)
                self.assertTrue(after.startswith(before), f"card, N1: {name}")
                added = after[len(before) :].decode()
                self.assertEqual(added.replace("\r\n", "\n").strip(), SECTION.strip())
                if b"\r\n" in before:
                    self.assertEqual(added.count("\n"), added.count("\r\n"), "card: line endings")

    @unittest.expectedFailure
    def test_a_file_in_utf_16_is_left_and_not_called_safe(self):
        for more in ((), ("--pack", PACK)):
            with self.subTest(more=more):
                said, before, after = self.with_file(OURS.encode("utf-16"), *more)
                self.assertEqual(after, before, "card, N1: UTF-16")
                self.assertIn("rules are NOT in it", said, "card, N2: UTF-16")

    def test_a_projects_own_file_gets_the_section_once(self):
        for name, text in {
            "its own": OURS,
            "empty": "",
            "names Clerk": OURS + "\nWe use Clerk of Works. Run `clerk check --worktree`.\n",
            "with Clerk's headings": "# Agent instructions\n\n## Red lines\n\n## Commands\n",
            "with all of Clerk's rules": OURS + "".join(f"- {rule}\n" for rule in RULES),
            "with one line of Clerk's own": f"{OURS}\n{INTRO}\n",
            "with one such line twice": f"{OURS}\n{INTRO}\n\n{INTRO}\n",
            "with Clerk's file as a sample": f"{OURS}\n```\n{WROTE}```\n",
        }.items():
            with self.subTest(name):
                said, before, after = self.with_file(text)
                self.assertIn("clerk section added at the end", said)
                # On Windows `init` changes the line endings today: a marked test reads the bytes.
                now, old = after.decode().replace("\r\n", "\n"), before.decode()
                self.assertTrue(now.startswith(old), "card, N1")
                self.assertEqual(now[len(old) :].strip(), SECTION.strip())
                self.init()
                self.assertEqual(self.file.read_bytes(), after, "card: once")

    def test_what_clerk_writes_in_a_new_project_stays_the_same(self):
        self.init()
        self.assertEqual(self.file.read_text(encoding="utf-8"), WROTE, "card: the rules")

    def test_a_pack_goes_into_a_marked_section(self):
        for text in (OURS, OURS + SECTION):
            with self.subTest(text=text):
                _, _, after = self.with_file(text, "--pack", PACK)
                want = OURS + SECTION.replace(END, f"{POINTER}\n{END}")
                self.assertEqual(after.decode().replace("\r\n", "\n"), want)

    @unittest.expectedFailure
    def test_a_pack_changes_nothing_else_in_a_projects_file(self):
        quoted = f"{OURS}\nWe end sections with `{END}` here.\n"
        for name, text in {
            "Windows line endings": (OURS + SECTION).replace("\n", "\r\n").encode(),
            "not UTF-8": (OURS.replace("kind", "caf\xe9") + SECTION).encode("latin-1"),
            "the end mark in a sentence": quoted.encode(),
            "the same, with the section": (quoted + SECTION).encode(),
        }.items():
            with self.subTest(name):
                _, before, after = self.with_file(text, "--pack", PACK)
                line = b"\r\n" if b"\r\n" in before else b"\n"
                pointer, end = POINTER.encode() + line, END.encode() + line
                self.assertTrue(after.endswith(pointer + end), f"card, N1, the pack: {name}")
                rest = after.replace(pointer, b"")
                self.assertTrue(rest.startswith(before), f"card, N1, the pack: {name}")
