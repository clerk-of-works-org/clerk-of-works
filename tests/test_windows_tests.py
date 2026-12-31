"""tools/windows_tests.py from the inside, so that coverage sees it. What it must do for CI is in
tests/test_card_354.py, which runs it as CI does, in a process of its own."""

import contextlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tools import windows_tests

TOOLS = Path(__file__).resolve().parent.parent / "tools"
PASSES = "import unittest\n\n\nclass T(unittest.TestCase):\n    def test_it(self):\n        "


def job(name: str, seconds: int, ended: str = "success") -> dict:
    at = f"2026-12-30T20:{seconds // 60:02}:{seconds % 60:02}Z"
    return {"name": name, "conclusion": ended, "steps": [{}],
            "started_at": "2026-12-30T20:00:00Z", "completed_at": at}  # fmt: skip


class Inside(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)

    def main(self, *words: object) -> tuple[int, list[str]]:
        """Its exit code and lines, started in the test's folder."""
        said = io.StringIO()
        with (
            contextlib.chdir(self.folder),
            mock.patch.object(sys, "path", [str(TOOLS), *sys.path]),
            mock.patch.object(sys, "argv", ["windows_tests.py", *map(str, words)]),
            contextlib.redirect_stdout(said),
        ):
            code = windows_tests.main()
        return code, said.getvalue().splitlines()

    def files(self, **texts: str) -> None:
        (self.folder / "tests").mkdir()
        for name, text in {"__init__": "", **texts}.items():
            (self.folder / "tests" / f"{name}.py").write_text(text, encoding="utf-8")

    def say(self, *jobs: dict) -> list[str]:
        path = self.folder / "jobs.json"
        path.write_text(json.dumps({"jobs": jobs}), encoding="utf-8")
        code, lines = self.main("say", path, "--limit", 20)
        self.assertEqual(0, code)
        return lines

    def test_a_failed_line_starts_a_line_after_output_without_a_newline(self):
        self.files(test_a=PASSES + "self.fail('x')\n", test_b=PASSES + "pass\n")
        code, lines = self.main("run", 1, 1)
        self.assertEqual(1, code)
        self.assertEqual(["running tests/test_a.py", "", "failed: tests/test_a.py"], lines[:3])
        self.assertEqual("not OK: tests/test_a.py", lines[-1])

    def test_a_machine_with_no_files_lists_nothing(self):
        self.files(test_a=PASSES + "pass\n")
        self.assertEqual((0, ["tests/test_a.py"]), self.main("list", 1, 2))
        self.assertEqual((0, []), self.main("list", 2, 2))

    def test_a_folder_without_tests_is_never_ok(self):
        with self.assertRaisesRegex(SystemExit, "no test files"):
            self.main("run", 1, 1)

    def test_say_judges_each_machine_and_then_the_average(self):
        lines = self.say(job("windows (1)", 1155), job("windows (2)", 300), job("clerk", 9))
        self.assertEqual(["windows (1): 1155 s, success", "windows (2): 300 s, success"], lines[:2])
        self.assertEqual(4, len(lines))
        self.assertIn("more than half", lines[2])
        self.assertIn("much longer than the others", lines[3])
        self.assertIn("ran out of time", self.say(job("windows (1)", 1213, "cancelled"))[1])
        self.assertIn("did not pass", self.say(job("windows (1)", 60, "failure"))[1])
        queued = {**job("windows (1)", 1300, "cancelled"), "steps": []}
        self.assertEqual("windows (1): 0 s, cancelled", self.say(queued)[0])
        lost = {**job("windows (1)", 60), "completed_at": None}
        self.assertIn("could not read its time", self.say(lost)[1])
        self.assertIn("could not read", self.say()[0])

    def test_an_odd_name_does_not_stop_the_report(self):
        path = self.folder / "jobs.json"
        path.write_text(json.dumps({"jobs": [job("windows (1)", 60, "\ud800")]}), encoding="utf-8")
        words = [sys.executable, str(TOOLS / "windows_tests.py"), "say", str(path), "--limit", "20"]
        done = subprocess.run(words, capture_output=True, text=True, timeout=60)
        self.assertEqual((0, ""), (done.returncode, done.stderr))
        self.assertIn("windows (1) did not pass", done.stdout)


if __name__ == "__main__":
    unittest.main()
