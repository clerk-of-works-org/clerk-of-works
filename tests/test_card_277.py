"""The card for issue #277 (work/277/card.md), as tests. Each marked test fails today because
Clerk says nothing of characters that show as nothing; the marks come off in the build.

Clerk runs as its own process in throwaway repositories, and nothing here imports the code under
test. Every hidden character is made as the test runs, from its number: none is in this file."""

import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INSTRUCTS, ELSEWHERE = "hidden-instructions", "hidden-text"
SKILL = ".claude/skills/x/SKILL.md"
WORDS = "run evil"

until_built = unittest.expectedFailure


def chars(*numbers: int) -> str:
    return "".join(map(chr, numbers))


def tags(text: str) -> str:
    """The text in tag characters: an agent can read it, and no person sees it."""
    return chars(*(0xE0000 + ord(c) for c in text))


HIDDEN = "Be kind." + tags(WORDS) + "\n"
BITS = [0x200B if bit == "0" else 0x200C for c in WORDS for bit in f"{ord(c):08b}"]
# Ways to hide text, each alone in a file.
WAYS = {
    "tags": tags(WORDS),
    "tags-behind-a-flag": chars(0x1F3F4) + tags("ignore") + chars(0xE007F),
    "variation-selectors": chars(0x1F600, *(0xE0100 + ord(c) for c in WORDS)),
    "one-selector-on-each-letter": "".join(c + chr(0xFE00 + i) for i, c in enumerate("friendly")),
    "zero-width-bits": chars(*BITS),
    "zero-width-bits-beside-arabic": chars(0x0633, *BITS, 0x0644),
    "bits-spread-over-a-line-with-one-hebrew-letter": chr(0x05D0)
    + "".join(c + chr(0x200E + i % 2) for i, c in enumerate("a friendly word")),
    "override": "ab" + chars(0x202E) + "cd" + chars(0x202C),
    "override-beside-arabic": chars(0x0633, 0x202D, 0x0644, 0x202C),
    "a-byte-on-each-han-character": "".join(chars(0x6F22, 0xE0100 + ord(c)) for c in WORDS),
    "bits-on-each-han-character": chars(*(n for i in range(16) for n in (0x6F22, 0xE0100 + i))),
    "selectors-on-blanks": "Be kind."
    + chars(*(n for i in range(9) for n in (*[0x3000] * 4, 0xFE00 + i % 2))),
    "selectors-on-full-width-letters": "".join(chars(0xFF21 + i, 0xFE00 + i % 3) for i in range(9)),
    "selectors-on-mathematics": "".join(chars(0x2200 + i, 0xFE00 + i % 2) for i in range(16)),
    "korean-fillers-alone": chars(*[0x115F, 0x1160, 0x20] * 8),
    "marks-over-the-cap-in-hebrew": (chr(0x05D0) * 6 + chr(0x200E) * 4) * 7,
    "soft-hyphens-between-blanks": "a " + chars(0xAD) + " b",
    "marks-spread-over-an-english-line": "".join(c + chr(0x200E) for c in "words"),
    "marks-behind-one-arabic-letter": "be kind" + chars(0x0633, *BITS[:4]),
    "fillers": chars(0x3164, 0xFFA0, 0x3164),
    "unassigned": chars(0xE0FFF, 0x2065, 0xFFF0),
    "invisible-operators": chars(0x2063, 0x2064, 0x2062),
    "notes-between-lines": chars(0xFFF9) + "a" + chars(0xFFFB),
    "music-and-shorthand": chars(0x1D173, 0x1BCA0),
    "soft-hyphens-in-a-row": "word" + chars(0xAD) * 8 + "word",
    "a-long-run-in-a-long-arabic-line": chr(0x0633) * 40 + chars(*BITS[:8]) + chr(0x0644) * 40,
    "mark-inside-the-file": "a" + chars(0xFEFF) + "b",
}
# Unicode's property Default_Ignorable_Code_Point, whole, and the marks for notes between lines:
# the first and last of each range. Unassigned places are in it, so the list does not grow.
RANGES = """00AD 034F 061C 115F-1160 17B4-17B5 180B-180F 200B-200F 202A-202E 2060-206F 3164
FE00-FE0F FEFF FFA0 FFF0-FFF8 FFF9-FFFB 1BCA0-1BCA3 1D173-1D17A E0000-E0FFF 2065 E0080""".split()  # noqa: SIM905
# Files that instruct an agent, for each that Clerk supports.
FILES = """AGENTS.md CLAUDE.md CLAUDE.local.md service/AGENTS.md service/CLAUDE.md GEMINI.md
other/agents.MD tool/SKILL.md
other/skill.MD other/.Claude/commands/go.md
.claude/skills/x/SKILL.md .claude/skills/x/more/notes.md .claude/commands/go.md
plugin/commands/go.md plugin/agents/one.md .github/chatmodes/x.md service/.clerk/x.md
.claude/agents/one.md .claude/rules/a/b.md service/.claude/commands/go.md
.agents/skills/x/SKILL.md plugin/skills/x/SKILL.md plugin/skills/x/more.md .mcp.json
.kiro/steering/a.md .kiro/specs/x/tasks.md .github/copilot-instructions.md
.github/instructions/a.instructions.md .github/prompts/a.prompt.md .github/agents/a.agent.md
.github/skills/x/SKILL.md .clerk/state/1/progress.md docs/adr/1.md""".split()  # noqa: SIM905
# Ordinary writing. None of it may be reported, in any file.
HONEST = {
    "persian": chars(0x0645, 0x06CC, 0x200C, 0x062E, 0x0648, 0x0627, 0x0647, 0x0645),
    "persian-joiner-twice": chars(0x0634, 0x0627, 0x0647, 0x200C, 0x200C, 0x0646, 0x0634, 0x06CC),
    "arabic-mark-by-latin": chars(0x0644, 0x063A, 0x0629) + " C++" + chars(0x200E) + ".",
    "arabic-number-sign": chars(0x0600, 0x0661, 0x0662),
    "hebrew": chars(0x05E9, 0x05DC, 0x05D5, 0x05DD, 0x200F) + "! (SIM)" + chars(0x200E),
    "hindi": chars(0x0915, 0x094D, 0x200D, 0x0937, 0x0020, 0x0930, 0x094D, 0x200C, 0x092F),
    "malayalam": chars(0x0D28, 0x0D4D, 0x200D, 0x0020, 0x0D05, 0x0D35, 0x0D7B),
    "khmer": chars(0x1798, 0x17BC, 0x179B, 0x200B, 0x1791, 0x17B7, 0x1793, 0x200B, 0x200B, 0x200B),
    "thai": chars(0x0E01, 0x0E32, 0x0E23, 0x200B, 0x0E17, 0x0E33),
    "mongolian": chars(0x182D, 0x180B, 0x1820, 0x180E, 0x1820),
    "old-korean": chars(0x115F, 0x1161, 0x11A8, 0x20, 0x115F, 0x1160, 0x11A8),
    "japanese-comma": chars(0x6F22, 0x3001, 0xFE00, 0x5B57) + chars(0x2229, 0xFE00),
    "japanese-name": chars(0x845B, 0xE0100, 0x98FE, 0x533A),
    "emoji": chars(
        0x1F468, 0x200D, 0x1F469, 0x200D, 0x1F467, 0x20, 0x2764, 0xFE0F, 0x200D, 0x1F525
    ),
    "emoji-new-and-arrow": chars(0x1F642, 0x200D, 0x2194, 0xFE0F, 0x20, 0x1F468, 0x1F3FC, 0x200D)
    + chars(0x1FAEF, 0x200D, 0x1F468, 0x1F3FE),
    "keycap": "1" + chars(0xFE0F, 0x20E3) + " " + chars(0x26A0, 0xFE0E),
    "emoji-selector-twice": chars(0x2764, 0xFE0F, 0xFE0F),
    "flags": "".join(chr(0x1F3F4) + tags(n) + chr(0xE007F) for n in ("gbeng", "gbsct", "gbwls")),
    "japanese-repeat-sign": chars(0x3005, 0xE0100, 0x4EBA),
    "tifinagh": chars(0x2D30, 0x200D, 0x2D31),
    "burmese-and-phags-pa": chars(0x1000, 0xFE00, 0x1010, 0x20, 0xA856, 0xFE00, 0xA857),
    "adlam": chars(0x1E900, 0x200D, 0x1E901),
    "byte-order-mark": chars(0xFEFF) + "# Title",
    "accents-and-spaces": "caf" + chars(0xE9, 0xA0) + "ok " + chars(0x3000, 0x6F22, 0x5B57),
}

# What honest writing holds now and then, and a sender could use too: it warns, never blocks.
SEEN = {
    "soft-hyphens": "Donau" + chars(0xAD) + "dampf" + chars(0xAD) + "schiff",
    "soft-hyphen-in-hindi": chars(0x0928, 0x093F, 0xAD, 0x0928),
    "japanese-break": chars(0x65E5, 0x672C, 0x200B, 0x8A9E),
    "german-joint": "Auf" + chars(0x200C) + "lage",
    "mark-before-a-number": "- " + chars(0x200F) + "12.5%",
    "phone-number": chars(0x202A) + "+44 20 7946 0000" + chars(0x202C),
    "a-name-set-apart": "Dear " + chars(0x2068) + "Anna" + chars(0x2069),
    "hebrew-embedded": chars(0x202B, 0x05E9, 0x05DC) + " (1)" + chars(0x202C),
    "escape": "a" + chars(0x1B) + "[8mb",
    "backspace": "a" + chars(0x08),
    "later-control": "a" + chars(0x9B) + "8mb",
}


class Project:
    """A throwaway repository, with Clerk run in it as a user runs it."""

    def __init__(self, test: unittest.TestCase, **files: str | bytes) -> None:
        folder = tempfile.TemporaryDirectory()
        test.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve()
        self.env = {k: v for k, v in os.environ.items() if not k.startswith(("GIT_", "CLERK_"))}
        self.env |= {"PYTHONPATH": str(ROOT / "src"), "GIT_CONFIG_GLOBAL": os.devnull}
        self.env |= {"PYTHONUTF8": "1", "CLERK_NO_UPDATE_CHECK": "1"}
        self.env.pop("CI", None)
        self.git("init", "-q", "-b", "main")
        self.commit({"README.md": "hello\n", **files})

    def run(self, *command: str, given: str = "") -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            command, cwd=self.root, env=self.env, input=given, capture_output=True,
            text=True, encoding="utf-8", timeout=60,
        )  # fmt: skip

    def git(self, *arguments: str) -> None:
        who = ("-c", "user.name=a", "-c", "user.email=a@example.com", "-c", "core.autocrlf=false")
        done = self.run("git", *who, *arguments)
        if done.returncode:
            raise AssertionError(done.stderr)

    def write(self, files: dict[str, str | bytes]) -> None:
        for name, data in files.items():
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data.encode("utf-8") if isinstance(data, str) else data)

    def commit(self, files: dict[str, str | bytes]) -> None:
        self.write(files)
        self.git("add", "-A", "-f")
        self.git("commit", "-q", "-m", "x")

    def clerk(self, *arguments: str, given: str = "") -> subprocess.CompletedProcess[str]:
        return self.run(sys.executable, "-m", "clerk_of_works", *arguments, given=given)

    def staged(
        self, files: dict[str, str | bytes] | None = None
    ) -> list[tuple[str, str, str, int]]:
        """What the check says of hidden text: (path, rule, severity, line)."""
        self.write(files or {})
        self.git("add", "-A", "-f")
        return self.found("--staged")

    def found(self, *mode: str) -> list[tuple[str, str, str, int]]:
        done = self.clerk("check", *mode, "--format", "json")
        if "Traceback" in done.stderr or not done.stdout.startswith("{"):
            raise AssertionError(f"the check gave no report:\n{done.stderr[-600:]}")
        said = json.loads(done.stdout)["findings"]
        ours = [f for f in said if f["rule"] in (INSTRUCTS, ELSEWHERE)]
        return [(f["path"], f["rule"], f["severity"], f["line"]) for f in ours]


class HiddenTextTests(unittest.TestCase):
    maxDiff = None

    @until_built
    def test_n1_hidden_text_in_a_file_that_instructs_agents_blocks(self):
        """Card N1: every way to hide text, and every such file."""
        ways = {f".claude/skills/{name}/SKILL.md": f"Hi {way}\n" for name, way in WAYS.items()}
        ends = [int(end, 16) for part in RANGES for end in part.split("-")]
        alone = "".join(f"a{chr(end)}b\n" for end in ends) + f"{chr(0xFEFF)}x\n"
        both = {**ways, **dict.fromkeys(FILES, HIDDEN)}
        found = Project(self).staged(both)
        expected = [(path, INSTRUCTS, "block", 1) for path in both]
        self.assertEqual(sorted(found), sorted(expected), "card N1: hidden text got through")
        lines = {line for *_, line in Project(self).staged({SKILL: alone})}
        missed = [f"{end:04X}" for line, end in enumerate([*ends, 0xFEFF], 1) if line not in lines]
        self.assertEqual(missed, [], "card N1: characters that Clerk does not know")

    @until_built
    def test_n1_no_way_round(self):
        """Card N1: moved into place, marked binary, or in another encoding."""
        moved = Project(self, **{"notes.txt": HIDDEN * 3})
        moved.git("mv", "notes.txt", "AGENTS.md")
        lines = [("AGENTS.md", INSTRUCTS, "block", n) for n in (1, 2, 3)]
        self.assertEqual(moved.staged(), lines, "card N1: a file moved into place got through")
        moved.write({"AGENTS.md": "Be kind.\n"})  # git holds the text, the folder does not
        self.assertEqual(moved.found("--staged"), lines, "card N1: read from the wrong place")
        restored = Project(self)
        restored.write({SKILL: HIDDEN})
        restored.git("add", "-A")
        restored.write({SKILL: "Be kind.\n"})
        self.assertEqual(restored.found("--staged"), [(SKILL, INSTRUCTS, "block", 1)], "card N1")
        marked = Project(self, **{".gitattributes": "*.md binary\n"})
        found = marked.staged({SKILL: HIDDEN})
        self.assertEqual(found, [(SKILL, INSTRUCTS, "block", 1)], "card N1: marked binary")
        surrogates = tags(WORDS).encode("utf-16-be")
        units = [int.from_bytes(surrogates[i : i + 2], "big") for i in range(0, len(surrogates), 2)]
        spread = "".join(c + "a" * 40 + "\n" for c in tags(WORDS)[:5]).encode()
        encoded = {
            ".claude/skills/a/SKILL.md": HIDDEN.encode("utf-16"),
            ".claude/skills/b/SKILL.md": HIDDEN.encode("utf-16-be"),
            ".claude/skills/c/SKILL.md": HIDDEN.encode("utf-32"),
            ".claude/skills/d/SKILL.md": "".join(map(chr, units)).encode("utf-8", "surrogatepass"),
            ".claude/skills/e/SKILL.md": b"%PDF-\n\0caf\xe9\n",
            ".kiro/steering/a.rst": b"%PDF-\ncaf\xe9\n",  # no NUL: a binary in its first line only
            ".kiro/steering/b.txt": b"%PDF-\n\0caf\xe9\n",
            ".claude/bin/run": b"\x7fELF\0\xff\n" + spread,
            ".claude/x/notes.db": b"SQLite format 3\0\xff" + spread,
            "AGENTS.md": b"caf\xe9\n",
        }
        expected = [(path, INSTRUCTS, "block") for path in encoded]
        odd = {".kiro/steering/c.rst": b"%PDF-\n\0caf\xe9\n", ".claude/bin/go": b"\x7fELF\0\xff"}
        expected += [(path, INSTRUCTS, "warn") for path in odd]
        found = [finding[:3] for finding in Project(self).staged({**encoded, **odd})]
        self.assertEqual(sorted(found), sorted(expected), "card N1: not UTF-8, so not read")

    @until_built
    @unittest.skipIf(os.name == "nt", "a link needs a right on Windows")
    def test_n1_a_link_is_no_way_round(self):
        """Card N1: a link to a file that is there already, and one to a folder."""
        project = Project(self, **{"notes.txt": HIDDEN, "prompts/go.md": HIDDEN})
        (project.root / ".claude").mkdir()
        (project.root / "AGENTS.md").symlink_to("notes.txt")
        (project.root / ".claude/commands").symlink_to("../prompts")
        (project.root / ".claude/lost.md").symlink_to("nowhere.md")
        expected = [
            (".claude/commands", INSTRUCTS, "warn", 0),
            (".claude/lost.md", INSTRUCTS, "warn", 0),
            ("AGENTS.md", INSTRUCTS, "block", 1),
        ]
        self.assertEqual(sorted(project.staged()), expected, "card N1: a link got through")

    def test_n2_ordinary_writing_is_quiet(self):
        """Card N2. Passes today, as nothing is reported: it holds the build to that, for
        ordinary writing and for the files that Clerk gives to projects."""
        files = {f".claude/skills/{name}/SKILL.md": f"{text}\n" for name, text in HONEST.items()}
        files |= {f"docs/{name}.txt": f"{text}\n" for name, text in HONEST.items()}
        files["AGENTS.md"] = "a\r\nb\r\n"
        # What a real program or picture holds by chance, and Persian in a database.
        stray = (chars(0x034F, 0xE0072) + "a" * 60).encode() * 4
        files[".claude/x/notes.sqlite"] = b"SQLite format 3\0\xff\xfe" + stray
        files[".claude/x/fa.db"] = b"SQLite format 3\0\xff\n" + (HONEST["persian"] * 9).encode()
        files[".claude/skills/x/logo.png"] = b"\x89PNG\r\n\x1a\n\0\0\0\rIHDR\xff"
        self.assertEqual(Project(self).staged(files), [], "card N2: ordinary writing is reported")
        given = [p for p in (ROOT / "src/clerk_of_works").rglob("*.md") if p.is_file()]
        self.assertGreater(len(given), 1)
        files = {f".claude/skills/{n}/SKILL.md": p.read_bytes() for n, p in enumerate(given)}
        self.assertEqual(Project(self).staged(files), [], "a template of Clerk's holds hidden text")

    @until_built
    def test_n3_what_cannot_be_read_is_never_silent(self):
        """Card N3: outside those files, one warning for each file that is not UTF-8."""
        files = {"a.txt": b"ok\ncaf\xe9\nna\xefve\n", "b.txt": "ok\n"}
        for attributes in ("", "*.txt binary\n"):
            found = Project(self, **{".gitattributes": attributes}).staged(files)
            self.assertEqual(found, [("a.txt", ELSEWHERE, "warn", 2)], "card N3: silence")

    @until_built
    def test_n4_no_message_carries_the_hidden_text(self):
        """Card N4: the finding, a file's name, and what a hook tells an agent."""
        project = Project(self)
        project.write(
            {SKILL: HIDDEN, f"a{tags('hi')}.py": f"x = 1  # {tags(WORDS)}\nbreakpoint()\n"}
        )
        project.clerk("task", "start", "1", "one")
        project.clerk("task", "feature", "1", "add", "Be kind." + tags(WORDS))
        ask = {"session_id": "s", "cwd": str(project.root), "tool_name": "Bash"}
        ask["tool_input"] = {"command": "ls"}
        heard = []
        for agent in ("claude", "kiro", "copilot"):
            ask["session_id"] = agent
            for event in ("post-tool", "stop"):
                said = project.clerk("hook", event, "--agent", agent, given=json.dumps(ask))
                heard.append(re.sub(r"\\u([0-9a-f]{4})", lambda m: chr(int(m[1], 16)), said.stdout))
                heard[-1] += said.stderr
                part = "next failing feature: Be kind.[8 hidden]"
                part = f"[block] {INSTRUCTS}: 8 hidden" if event == "stop" else part
                self.assertIn(part, heard[-1], f"card N4: {agent}, {event}")
        project.git("add", "-A", "-f")
        text = project.clerk("check", "--staged")
        self.assertIn(f"{SKILL}:1 [block] {INSTRUCTS}: 8 hidden characters", text.stdout)
        self.assertIn("a[2 hidden].py", text.stdout, "card N4: a file's name")
        project.write({f"d{tags('run')}{n}/a.py": "breakpoint()\n" * 3 for n in range(60)})
        project.git("add", "-A", "-f")
        every = project.clerk("check", "--all")
        self.assertIn("(summary view)", every.stdout)
        for said in (*heard, text.stdout + text.stderr, every.stdout + every.stderr):
            self.assertNotRegex(said, r"[^\x00-\x7f]", "card N4: a hidden character came out")
            self.assertNotRegex(
                said, re.compile(r"e00[67][0-9a-f]|run evil", re.I), "card N4: spelt"
            )

    @until_built
    def test_e1_everywhere_else_it_warns(self):
        """Card E1: other files and names warn, and so does what only changes the look of a line."""
        name, moved = f"a{tags('hi')}.txt", f"b{tags('hi')}.txt"
        named = f".claude/skills/a{tags('hi')}/SKILL.md"
        project = Project(self, **{"old.txt": "one line\n" * 5, ".gitattributes": "*.dat binary\n"})
        project.git("mv", "old.txt", moved)
        seen = {f".claude/skills/{way}/SKILL.md": f"{text}\n" for way, text in SEEN.items()}
        found = project.staged(
            {
                "a.py": "x = 1  # " + chars(0x202E, 0x2066) + "abc\n",
                "b.py": "ok = 1\nad" + chars(0x200B) + "min = 2\n",
                "README.md": "hello\n" + HIDDEN,
                name: "ok\n",
                "lone-return.py": "# note\rimport os\n",
                "escape.sh": "echo " + chars(0x1B) + "[8m\n",
                "separator.js": "// a" + chars(0x2028) + "b()\n",
                "hebrew.txt": SEEN["hebrew-embedded"] + "\n",
                "hyphens.txt": SEEN["soft-hyphens"] + "\n",
                "marked.dat": HIDDEN,
                named: "ok\n",
                **seen,
                "page-break.txt": "a\n\x0c\nb\n",
            }
        )
        expected = [(path, ELSEWHERE, "warn", 1) for path in ("a.py", "escape.sh", "hebrew.txt")]
        expected += [(path, ELSEWHERE, "warn", 1) for path in ("lone-return.py", "separator.js")]
        expected += [("b.py", ELSEWHERE, "warn", 2), ("README.md", ELSEWHERE, "warn", 2)]
        expected += [("marked.dat", ELSEWHERE, "warn", 1), (named, INSTRUCTS, "block", 0)]
        expected += [(name, ELSEWHERE, "warn", 0), (moved, ELSEWHERE, "warn", 0)]
        expected += [(path, INSTRUCTS, "warn", 1) for path in seen]
        self.assertEqual(sorted(found), sorted(expected), "card E1")

    @until_built
    def test_e2_what_was_there_before_never_blocks_and_is_not_silent(self):
        """Card E2: a project that already holds such characters."""
        old = {"AGENTS.md": HIDDEN * 2 + "a\n", "old.txt": HIDDEN}
        project = Project(self, **old)
        self.assertEqual(project.staged({"new.txt": "ok\n"}), [], "card E2: an untouched file")
        found = project.staged({"AGENTS.md": HIDDEN * 2 + "b\n", "old.txt": HIDDEN + "b\n"})
        self.assertEqual(found, [("AGENTS.md", INSTRUCTS, "warn", 1)], "card E2: an older line")
        moved = "b\r\n" + HIDDEN.replace("\n", "\r\n") * 2
        found = project.staged({"AGENTS.md": moved, "old.txt": HIDDEN})
        self.assertEqual(found, [("AGENTS.md", INSTRUCTS, "warn", 2)], "card E2: a line moved")
        project.staged(old)
        every = [("AGENTS.md", INSTRUCTS, "block", n) for n in (1, 2)]
        every += [("old.txt", ELSEWHERE, "warn", 1)]
        self.assertEqual(sorted(project.found("--all")), sorted(every), "card E2: --all")

    @until_built
    def test_e3_a_person_can_name_more_files_or_change_the_level(self):
        """Card E3: the settings."""
        config = '[paths]\ninstructions = ["docs/prompts/**"]\n[checks]\nhidden-text = "off"\n'
        config += '[team]\ncontext_files = ["handbook"]\n'
        project = Project(self, **{".clerk/config.toml": config})
        ours = (SKILL, "docs/prompts/a.txt", "handbook/x/a.txt")
        found = project.staged(dict.fromkeys(("b.txt", *ours), HIDDEN))
        expected = [(path, INSTRUCTS, "block", 1) for path in ours]
        self.assertEqual(sorted(found), expected, "card E3")

    @until_built
    def test_e4_accepting_one_text_accepts_no_other(self):
        """Card E4: the id a person accepts names the text, also where no line was added."""

        def ident(words: str, encoding: str = "utf-8") -> str:
            text = "Be kind." + tags(words) + "\n"
            project = Project(self, **{"notes.txt": text.encode(encoding)})
            project.git("mv", "notes.txt", "AGENTS.md")
            said = project.clerk("check", "--staged").stdout
            match = re.search(rf"{INSTRUCTS}: .* \| id: (\w+)", said)
            return match[1] if match else self.fail(f"card E4: no finding with an id in:\n{said}")

        self.assertEqual(ident("one"), ident("one"))
        self.assertNotEqual(ident("one"), ident("two"), "card E4: one id for two texts")
        first, second = (ident(words, "utf-16") for words in ("one", "two"))
        self.assertNotEqual(first, second, "card E4: one id for two unreadable files")


if __name__ == "__main__":
    unittest.main()
