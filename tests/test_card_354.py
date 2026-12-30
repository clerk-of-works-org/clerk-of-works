"""The card for issue #354 (work/354/card.md), as tests. Each marked test fails today; the marks
come off in the pull request that builds it.

They run `tools/windows_tests.py` as CI would, in a project of a few small files or in this one,
and give it answers in the form GitHub has for a run's jobs. The times are those of real runs.

What none shows: that the workflow works on GitHub, that a person put it in, how even the machines
are there, or that a session does what engineer.md says.
"""

import json
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
import unittest
from datetime import datetime, timedelta
from pathlib import Path

until_built = unittest.expectedFailure

ROOT = Path(__file__).resolve().parent.parent
TOOLS = ROOT / "tools"
SCRIPT, TIMES, DRAFT = "windows_tests.py", "windows_times.toml", "windows-tests.yml"
WAIT = 60  # seconds for one call

# The fixed words on the card. A test reads no others.
OUT, FAILED, HALF, UNEVEN = (
    "ran out of time",
    "failed:",
    "more than half",
    "much longer than the others",
)
UNREAD = "could not read"

PASSES = "import unittest\n\n\nclass T(unittest.TestCase):\n    def test_it(self):\n        "


def call(folder: Path, *words: object) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, f"tools/{SCRIPT}", *map(str, words)],
        cwd=folder, capture_output=True, text=True, timeout=WAIT,
    )  # fmt: skip


def answer(*machines: tuple[int, str], waited: int = 0) -> str:
    """GitHub's answer for a run's jobs: seconds and conclusion of each Windows machine. With
    ``waited`` one more was cancelled after that time in the queue, so it has no steps."""
    start = datetime(2026, 12, 30, 20, 49, 2)
    form = "%Y-%m-%dT%H:%M:%SZ"
    others = [
        (3000, "failure", "clerk"),
        (3000, "success", "windows"),
        (1, "success", "test (3.11)"),
    ]
    named = [(*machine, f"windows ({k})") for k, machine in enumerate(machines, 1)]
    named += [(waited, "cancelled", "windows (9)")] if waited else []
    jobs = [
        {"name": name, "status": "completed", "conclusion": ended,
         "steps": [] if name == "windows (9)" else [{"name": "Test"}],
         "started_at": start.strftime(form),
         "completed_at": (start + timedelta(seconds=seconds)).strftime(form)}
        for seconds, ended, name in others + named
    ]  # fmt: skip
    return json.dumps({"total_count": len(jobs), "jobs": jobs})


class Case(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)

    def built(self, line: str) -> None:
        for name in (SCRIPT, TIMES, DRAFT):
            self.assertTrue((TOOLS / name).is_file(), f"{line}: there is no tools/{name}")

    def project(self, files: dict[str, str], times: str) -> Path:
        """A project of its own: this one's script, and these test files and times."""
        (self.folder / "tools").mkdir()
        for name in (SCRIPT, "run_tests.py"):
            shutil.copy(TOOLS / name, self.folder / "tools")
        (self.folder / "tools" / TIMES).write_text(times, encoding="utf-8")
        for name, text in {"__init__": "", **files}.items():
            path = self.folder / "tests" / f"{name}.py"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
        return self.folder

    def shares(self, folder: Path, machines: int) -> list[list[str]]:
        found = []
        for machine in range(1, machines + 1):
            done = call(folder, "list", machine, machines)
            self.assertEqual((0, ""), (done.returncode, done.stderr))
            found.append(done.stdout.split())
        return found

    def say(self, text: str | None, limit: int = 20) -> str:
        """What `say` prints. It must end well, whatever it was given."""
        jobs = self.folder / "jobs.json"
        if text is not None:
            jobs.write_text(text, encoding="utf-8")
        done = call(ROOT, "say", jobs, "--limit", limit)
        self.assertEqual((0, ""), (done.returncode, done.stderr), "N4: it judges nothing")
        return done.stdout

    def told(self, said: str, words: str) -> list[str]:
        """The machines that a notice of GitHub's with these words names."""
        lines = [x for x in said.splitlines() if x.startswith("::") and words in x.lower()]
        return [name for line in lines for name in re.findall(r"windows \(\d+\)", line)]


class Shares(Case):
    @until_built
    def test_n2_every_file_runs_on_exactly_one_machine(self):
        self.built("N2")
        want = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / "tests").rglob("test*.py"))
        for machines in (1, 5, 8):
            with self.subTest(machines=machines):
                found = self.shares(ROOT, machines)
                self.assertEqual(want, sorted(name for share in found for name in share))

    @until_built
    def test_n2_a_new_file_runs_and_a_line_for_a_lost_one_does_no_harm(self):
        self.built("N2")
        files = dict.fromkeys(("test_a", "test_b", "test_new", "deep/__init__", "deep/test_c"), "")
        times = 'other = 5\n\n[seconds]\n"tests/test_a.py" = 50\n"tests/test_gone.py" = 90\n'
        found = self.shares(self.project(files, times), 2)
        self.assertEqual(
            [["tests/test_a.py"],
             ["tests/deep/test_c.py", "tests/test_b.py", "tests/test_new.py"]],
            [sorted(share) for share in found],
        )  # fmt: skip

    @until_built
    def test_the_recorded_times_come_out_even(self):
        self.built("Evenly")
        times = tomllib.loads((TOOLS / TIMES).read_text(encoding="utf-8"))
        self.assertGreaterEqual(len(times["seconds"]), 30, "the slowest files are listed")
        found = self.shares(ROOT, 8)
        loads = [sum(times["seconds"].get(n, times["other"]) for n in share) for share in found]
        self.assertLess(max(loads), 1.1 * sum(loads) / len(loads), loads)


class Runs(Case):
    @until_built
    def test_n3_each_file_is_timed_and_a_failure_is_never_a_pass(self):
        self.built("N3")
        slow = PASSES.replace("import unittest\n", "import time\nimport unittest\n", 1)
        good = {"test_slow": slow + "time.sleep(6)\n", "test_good": PASSES + "pass\n"}
        bad = {"test_bad": PASSES + "self.fail('no')\n", "test_torn": "import nothing_here\n"}
        folder = self.project(good | bad, "other = 5\n\n[seconds]\n")
        done = call(folder, "run", 1, 1)
        self.assertEqual(1, done.returncode, done.stdout)
        for name in good | bad:
            path = f"tests/{name}.py"
            started = done.stdout.find(f"running {path}")
            took = re.search(rf"^took (\d+) s: {re.escape(path)}$", done.stdout, re.MULTILINE)
            self.assertTrue(took and 0 <= started < took.start(), f"{path}\n{done.stdout}")
            self.assertRegex(done.stdout, rf'(?m)^"{re.escape(path)}" = {took[1]}$')
            self.assertEqual(name == "test_slow", int(took[1]) >= 6, took[0])
            failed = done.stdout.find(f"{FAILED} {path}\n")
            self.assertEqual(name in bad, started < failed < took.start(), f"{path}: at once")
        last = done.stdout.strip().splitlines()[-1]
        self.assertTrue(last.startswith("not OK") and "test_bad" in last and "test_torn" in last)
        for name in bad:
            (folder / "tests" / f"{name}.py").unlink()
        self.assertEqual(0, call(folder, "run", 1, 1).returncode)

    @until_built
    def test_n2_n3_each_machine_runs_its_own_files_and_no_other(self):
        self.built("N2")
        files = {f"test_{k}": PASSES + "pass\n" for k in "abc"}
        folder = self.project(files, "other = 5\n\n[seconds]\n")
        ran = [re.findall(r"(?m)^running (\S+)$", call(folder, "run", k, 2).stdout) for k in (1, 2)]
        self.assertEqual(self.shares(folder, 2), ran)
        self.assertEqual([2, 1], [len(share) for share in ran])
        for machine, of in ((0, 5), (6, 5)):
            with self.subTest(machine=machine):
                self.assertNotEqual(0, call(ROOT, "run", machine, of).returncode)


class Says(Case):
    @until_built
    def test_n5_a_cut_off_is_told_from_a_failure_and_a_cancel(self):
        self.built("N5")
        ended = (156, "success"), (913, "cancelled"), (893, "failure"), (300, "cancelled")
        said = self.say(answer(*ended), 15)
        self.assertEqual(["windows (2)"], self.told(said, OUT), said)
        self.assertIn(f"`{FAILED}`", said, "a failure before the cut-off is not hidden")
        for name in ("windows (3)", "windows (4)"):
            self.assertIn(name, said)
        self.assertEqual([], self.told(self.say(answer(*ended), 20), OUT))
        queued = self.say(answer((156, "success"), waited=1500))
        self.assertEqual([], self.told(queued, OUT), "it never started")
        self.assertIn("windows (9)", queued)

    @until_built
    def test_more_than_half_the_limit_is_said_of_each_machine(self):
        self.built("Half")
        said = self.say(answer((1155, "success"), (601, "success"), (600, "success")))
        self.assertEqual(["windows (1)", "windows (2)"], self.told(said, HALF), said)

    @until_built
    def test_one_much_slower_machine_is_said_once(self):
        self.built("Uneven")
        slow = [(s, "success") for s in (594, 1155, 765, 577, 466)]
        even = [(s, "success") for s in (771, 703, 670, 513, 411)]
        self.assertEqual(["windows (2)"], self.told(self.say(answer(*slow)), UNEVEN))
        self.assertEqual([], self.told(self.say(answer(*even)), UNEVEN))
        broken = [(20, "failure"), *slow[1:]]  # it ended early, so an average says nothing
        self.assertEqual([], self.told(self.say(answer(*broken)), UNEVEN))

    @until_built
    def test_n4_an_answer_that_cannot_be_read_is_said_and_harms_nothing(self):
        self.built("N4")
        running = answer((9, "success")).replace(
            '"completed_at": "', '"completed_at": null, "x": "'
        )
        for text in (None, "", "not json", "[]", '{"message": "Not Found"}', answer(), running):
            with self.subTest(text=text and text[:30]):
                self.assertIn(UNREAD, self.say(text).lower())


class Texts(Case):
    @until_built
    def test_n1_the_draft_and_the_words_for_engineers(self):
        self.built("N1")
        text = (TOOLS / DRAFT).read_text(encoding="utf-8")
        machines, check = re.split(r"(?m)^  windows:\n", text.partition("  windows-tests:\n")[2])
        steps = re.split(r"(?m)^      - ", check)
        self.assertEqual(
            "name: Check every Windows shard passed\n        env:\n"
            "          RESULT: ${{ needs.windows-tests.result }}\n"
            '        run: test "$RESULT" = success',
            steps[-1].strip(),
            "N1: the last step alone decides, as today",
        )
        for step in steps[1:-1]:
            self.assertIn("\n        continue-on-error: true\n", step, "N4: it only says")
            self.assertRegex(step, r"\n        timeout-minutes: [12]\n", "N4: nor may it hang")
        self.assertEqual(4, len(steps), "a checkout, a step that says, and the one that decides")
        self.assertIn("GH_TOKEN: ${{ github.token }}", steps[2])
        self.assertRegex(
            steps[2], r"\n          gh api .*\|\| true\n", "`say` runs after a failed read"
        )
        self.assertIn("\n      actions: read", steps[0])
        self.assertIn("\n    if: always()\n", f"\n{steps[0]}")
        self.assertNotIn("continue-on-error", machines, "N3")
        self.assertRegex(machines, rf"mise exec -- python tools/{re.escape(SCRIPT)} run ")
        self.assertNotIn("write", re.sub(r"#.*", "", text), "no new right to write")
        minutes = re.search(r"(?m)^    timeout-minutes: (\d+)$", machines)[1]
        said = rf"\n          python3 tools/{re.escape(SCRIPT)} say .*--limit {minutes}\n"
        self.assertRegex(steps[2], said, "both name one limit")
        guide = (TOOLS / "loop" / "engineer.md").read_text(encoding="utf-8")
        step = re.search(r"(?ms)^9\. .*?(?=^10\. )", guide)[0]
        rule = [x for x in re.split(r"(?<=\.) ", step) if OUT in x or "runs out again" in x]
        self.assertEqual(2, len(rule), "step 9 says what to do about a check that ran out of time")
        self.assertIn(FAILED, rule[0])
        self.assertIn("With none, bring main in", step)
        self.assertIn("stop and say so", rule[1])


if __name__ == "__main__":
    unittest.main()
