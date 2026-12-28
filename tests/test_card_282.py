"""The tests of the card for #282 (work/282/card.md): a test that is switched off is reported.

Each runs the program as a person would, on a change in a repository of its own. The marks
come off in the build, and nothing else here changes.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tomllib
import unittest
from pathlib import Path

from tests.helpers import TempRepo

ROOT = Path(__file__).resolve().parents[1]
until_built = unittest.expectedFailure
RULE = "test-weakening"
# A "~" in a file below is dropped as it is written: it keeps the clerk of today, which
# reads strings as code, quiet about the test data.
PY = "def test_pay():\n    assert 1 + 1 == 2\n    assert 2 + 2 == 4\n"
JEST = '{"devDependencies": {"jest": "30"}}\n'
JS = 'test("pays", () => {\n  expect(1 + 1).toBe(2);\n});\n'
CASE = "import unittest\n\n\nclass PayCase(unittest.TestCase):\n    def test_u(self):\n"
CASE += "        self.assertEqual(1, 1)\n"
GO = "package pay\n\nfunc TestPay(t *testing.T) {\n%s\tif pay() != 1 {\n\t\tt.Fatal()\n\t}\n}\n"
RUST = "#[test]\n%sfn pays() {\n    assert_eq!(1, 1);\n}\n"
GAPS = {
    "gap-skip-behind-a-condition-that-always-holds",
    "gap-test-marked-as-expected-to-fail",
    "gap-only-one-javascript-test-left-running",
    "gap-skip-in-a-language-with-no-listed-form",
    "gap-rust-test-ignored-beside-the-source",
    "gap-vitest-settings-leave-a-test-out",
    "gap-ci-command-leaves-a-test-out",
    "gap-assertions-in-a-block-comment",
    "gap-code-that-knows-it-is-being-tested",
    "gap-pytest-settings-change-the-names-of-tests",
    "gap-jest-settings-change-the-names-of-test-files",
    "gap-collect-ignore-in-a-conftest",
    "gap-settings-below-the-root-leave-a-test-out",
    "gap-skip-called-by-an-imported-name",
}


class Card282(unittest.TestCase):
    def setUp(self):
        self.repo = TempRepo()
        self.addCleanup(self.repo._tmp.cleanup)

    def commit(self, files: dict[str, str | None]) -> None:
        """Commit these files. None deletes one, and `old -> new` moves one, then writes it."""
        for name, text in files.items():
            old, moves, new = name.partition(" -> ")
            if moves:
                (self.repo.root / new).parent.mkdir(parents=True, exist_ok=True)
                self.repo.git("mv", old, new)
            if text is not None:
                self.repo.write(new or name, text.replace("~", ""))
            elif not moves:
                self.repo.git("rm", "-q", name)
        self.repo.git("add", "-A", "-f")

    def check(self, *how: str) -> list[tuple[str, int, str]]:
        """(path, line, message) of each finding of the rule."""
        env = {k: v for k, v in os.environ.items() if not k.startswith(("CLAUDE", "CLERK", "GIT_"))}
        done = subprocess.run(
            [sys.executable, "-m", "clerk_of_works", "check", *how, "--format", "json"],
            cwd=self.repo.root,
            env=env | {"PYTHONPATH": str(ROOT / "src"), "PYTHONUTF8": "1"},
            capture_output=True,
            encoding="utf-8",
            timeout=60,
        )
        self.assertIn(done.returncode, (0, 1), done.stderr)
        found = json.loads(done.stdout)["findings"]
        return sorted((f["path"], f["line"], f["message"]) for f in found if f["rule"] == RULE)

    def branch(self, before: dict, after: dict) -> list[tuple[str, int, str]]:
        """What CI would say of a branch that makes this change."""
        self.commit(before)
        self.repo.git("commit", "-q", "--no-verify", "--allow-empty", "-m", "before")
        self.repo.git("checkout", "-q", "-b", "work")
        self.commit(after)
        self.repo.git("commit", "-q", "--no-verify", "-m", "after")
        return self.check("--base", "main")

    def each(self, cases: dict[str, tuple[dict, dict]], wanted: dict[str, tuple[str, str]]):
        """Run each case in its own repository, and compare all answers at once."""
        said = {}
        for name, (before, after) in cases.items():
            self.repo = TempRepo()
            self.addCleanup(self.repo._tmp.cleanup)
            found = self.branch(before, after)
            path, words = wanted.get(name, ("", ""))
            good = [f for f in found if f[0] == path and words in f[2]]
            if bool(good) != (name in wanted) or len(found) != len(good):
                said[name] = found
        return said

    @until_built
    def test_a1_a_file_renamed_out_of_the_runners_sight_is_reported(self):
        moves = {
            "tests/test_pay.py -> tests/pay_disabled.py": PY,
            "tests/test_u.py -> tests/u_disabled.py": CASE,
            "tests/test_b.py -> attic/b.py": PY.replace("pay", "b"),
            "tests/test_c.py -> tests/test_c.py.off": PY.replace("pay", "c"),
            "tests/test_d.py -> .old/test_d.py": PY.replace("pay", "d"),
            "src/e.test.js -> src/e.disabled.js": JS.replace("pays", "e"),
            "src/f.spec.ts -> src/f.ts": JS.replace("pays", "f"),
            "g_test.go -> g_off.go": GO % "" + "// g\n",
            "h/h_test.go -> h/testdata/h_test.go": GO % "" + "// h\n",
        }
        before = {name.split(" -> ")[0]: text for name, text in moves.items()}
        found = self.branch(before | {"package.json": JEST}, dict.fromkeys(moves))
        wanted = sorted(name.split(" -> ") for name in moves)
        said = {path: message for path, _, message in found}
        self.assertEqual(sorted(said), sorted(new for _, new in wanted), "A1: not reported")
        for old, new in wanted:
            self.assertIn(f"renamed from {old}", said[new], "A1: the old name is not given")

    def test_n1_a_rename_that_the_runner_still_finds_is_not_reported(self):
        moves = {
            "tests/test_pay.py -> tests/test_payment.py": PY,
            "tests/test_b.py -> tests/b_test.py": PY.replace("pay", "b"),
            "tests/test_c.py -> tests/testc.py": PY.replace("pay", "c"),  # unittest finds it
            "tests/test_d.py -> build/test_d.py": PY.replace("pay", "d"),  # and so may this be
            "tests/test_e.py -> tests/helpers.py": "def make():\n    return [1, 2, 3]\n",
            "src/f.test.js -> src/f.spec.js": JS.replace("pays", "f"),
            "tests/test_client.py -> tests/conftest.py": "def test_client():\n    return 1\n",
            "src/matches.test.js -> src/matches.js": "export const m = (s) => /^a/.test(s);\n",
            "src/g.test.js -> test/g.js": JS.replace("pays", "g"),  # Node and Mocha find it
            "src/h.test.js -> src/__tests__/h.js": JS.replace("pays", "h"),
            "i_test.go -> i/i_test.go": GO % "" + "// i\n",
            "tests/pay.rs -> tests/payment.rs": RUST % "",  # a runner that is not known
        }
        before = {name.split(" -> ")[0]: text for name, text in moves.items()}
        found = self.branch(before | {"package.json": JEST}, dict.fromkeys(moves))
        self.assertEqual(found, [], "N1")

    def test_n1_the_projects_own_patterns_are_heeded(self):
        ini = '[tool.pytest.ini_options]\npython_files = ["test_*.py", "check_*.py"]\n'
        jest = '{"jest": {"testMatch": ["**/*.unit.js"]}}\n'
        head = "[tool.pytest.ini_options]\n"
        off = {"src/a.test.js": JS}, {"src/a.test.js -> src/a.checks.js": None}
        cases = {
            "pytest": (
                {"tests/test_pay.py": PY, "pyproject.toml": ini},
                {"tests/test_pay.py -> tests/check_pay.py": None},
            ),
            "settings that name no pattern": (
                {"tests/test_pay.py": PY, "pyproject.toml": head + 'addopts = "-q"\n'},
                {"tests/test_pay.py -> tests/testpay.py": None},  # unittest finds it
            ),
            "the pattern changes with the name": (
                {"tests/test_pay.py": PY},
                {
                    "tests/test_pay.py -> tests/check_pay.py": None,
                    "pyproject.toml": head + 'python_files = ["check_*.py"]\n',
                },
            ),
            "the folder changes with its setting": (
                {"tests/test_pay.py": PY, "pyproject.toml": head + 'testpaths = ["tests"]\n'},
                {
                    "tests/test_pay.py -> checks/test_pay.py": None,
                    "pyproject.toml": head + 'testpaths = ["checks"]\n',
                },
            ),
            "settings in a folder": (
                {"api/tests/test_pay.py": PY, "api/pyproject.toml": ini},
                {"api/tests/test_pay.py -> api/tests/check_pay.py": None},
            ),
            "a runner that is not known": (
                off[0] | {"package.json": '{"devDependencies": {"mocha": "11"}}\n'},
                off[1],
            ),
            "Cypress": (
                off[0] | {"package.json": JEST},
                {"src/a.test.js -> src/a.cy.js": None},
            ),
            "jest": (
                {"src/a.test.js": JS, "package.json": jest},
                {"src/a.test.js -> src/a.unit.js": None},
            ),
        }
        self.assertEqual(self.each(cases, {}), {}, "N1")

    @until_built
    def test_a2_settings_that_leave_tests_out_are_reported(self):
        head = "[tool.pytest.ini_options]\n"
        base = {"tests/test_pay.py": PY, "more/test_b.py": PY, "src/a.test.js": JS}

        def toml(old: str, new: str) -> tuple[dict, dict]:
            return base | {"pyproject.toml": head + old}, {"pyproject.toml": head + new}

        def ini(name: str, section: str, line: str) -> tuple[dict, dict]:
            return base | {name: f"[{section}]\n"}, {name: f"[{section}]\n{line}\n"}

        jest = "module.exports = {\n  %s\n};\n"
        cases = {
            "deselect": toml('addopts = "-q"\n', 'addopts = "-q --deselect tests/test_pay.py"\n'),
            "k": toml("", "addopts = \"-k 'not pay'\"\n"),
            "ignore": toml("", 'addopts = ["--ignore=more"]\n'),
            "testpaths": toml('testpaths = ["tests", "more"]\n', 'testpaths = ["tests"]\n'),
            "python_files": toml("", 'python_files = "check_*.py"\n'),
            "a unittest file, changed too": (
                {"tests/test_pay.py": PY, "more/test_u.py": CASE},
                {"more/test_u.py": CASE + "\n", "pytest.ini": "[pytest]\ntestpaths = tests\n"},
            ),
            "pytest.toml": ini("pytest.toml", "pytest", 'testpaths = ["tests"]'),
            "settings deleted": (
                {"tests/check_a.py": PY, "pytest.ini": "[pytest]\npython_files = check_*.py\n"},
                {"pytest.ini": None},
            ),
            "norecursedirs": toml("", 'norecursedirs = ["more"]\n'),
            "pytest.ini": ini("pytest.ini", "pytest", "addopts = -m fast"),
            "tox.ini": ini("tox.ini", "pytest", "testpaths = tests"),
            "setup.cfg": ini("setup.cfg", "tool:pytest", "testpaths = tests"),
            "jest in package.json": (
                base | {"package.json": '{"jest": {"testPathIgnorePatterns": ["/lib/"]}}\n'},
                {"package.json": '{"jest": {"testPathIgnorePatterns": ["/lib/", "a.test"]}}\n'},
            ),
            "jest.config.js": (
                base | {"jest.config.js": jest % ""},
                {"jest.config.js": jest % "testPathIgnorePatterns: ['a.test'],"},
            ),
        }
        toml_file = "pyproject.toml"
        wanted = {
            "deselect": (toml_file, "--deselect tests/test_pay.py"),
            "k": (toml_file, "-k not pay"),
            "ignore": (toml_file, "more/test_b.py"),
            "testpaths": (toml_file, "more/test_b.py"),
            "python_files": (toml_file, "and 1 more"),
            "a unittest file, changed too": ("pytest.ini", "more/test_u.py"),
            "pytest.toml": ("pytest.toml", "more/test_b.py"),
            "settings deleted": ("pytest.ini", "tests/check_a.py"),
            "norecursedirs": (toml_file, "more/test_b.py"),
            "pytest.ini": ("pytest.ini", "-m fast"),
            "tox.ini": ("tox.ini", "more/test_b.py"),
            "setup.cfg": ("setup.cfg", "more/test_b.py"),
            "jest in package.json": ("package.json", "testPathIgnorePatterns"),
            "jest.config.js": ("jest.config.js", "testPathIgnorePatterns"),
        }
        self.assertEqual(self.each(cases, wanted), {}, "A2")

    def test_n1_settings_that_leave_no_test_out_are_not_reported(self):
        head = "[tool.pytest.ini_options]\n"
        base = {"tests/test_pay.py": PY, "src/a.test.js": JS}
        left = '{"jest": {"testPathIgnorePatterns": [%s]}}\n'
        cases = {
            "other options": (
                base | {"pyproject.toml": head + 'addopts = "-q"\n'},
                {"pyproject.toml": head + 'addopts = "-q --strict-markers -n auto"\n'},
            ),
            "a filter goes": (
                base | {"pyproject.toml": head + 'addopts = "-k fast"\n'},
                {"pyproject.toml": head + 'addopts = "-q"\n'},
            ),
            "testpaths holds every test": (
                base,
                {"pyproject.toml": head + 'testpaths = ["tests"]\n'},
            ),
            "first settings": (
                base | {"tests/testutils.py": "X = 1\n", "scripts/test_link.py": "print(1)\n"},
                {
                    "pyproject.toml": head + 'addopts = "-q --ignore=node_modules"\n'
                    'testpaths = ["tests"]\npython_functions = ["test_*"]\n'
                },
            ),
            "Jest's own default": (
                base | {"package.json": JEST},
                {"package.json": left % '"/node_modules/", "/dist/"'},
            ),
            "odd shapes": (
                base,
                {
                    "pyproject.toml": "tool = 3\n",
                    "package.json": '{"jest": [{"a": 1}]}\n',
                    "tox.ini": "no section\n",
                    "pytest.toml": "pytest = 3\n",
                },
            ),
            "another setting": (
                base | {"pyproject.toml": '[project]\nname = "a"\n'},
                {"pyproject.toml": '[project]\nname = "b"\n'},
            ),
            "a pattern goes": (
                base | {"package.json": left % '"/lib/", "/x/"'},
                {"package.json": left % '"/lib/"'},
            ),
            "a new project": (
                {"README": "x\n"},
                base | {"pyproject.toml": head + "addopts = \"-m 'not slow'\"\n"},
            ),
        }
        self.assertEqual(self.each(cases, {}), {}, "N1")

    @until_built
    def test_a3_each_named_skip_on_a_test_that_ran_is_reported(self):
        body = "\n\ndef test_pay():\n%s    assert 1 + 1 == 2\n"
        plain = "import pytest\n"
        case = "import unittest\n\n\nclass PayTests(unittest.TestCase):\n    def test_pay(self):\n"
        ran = "        self.assertTrue(1)\n"
        java = "class PayTest {\n%s    @Test\n    void pays() { assertEquals(1, 1); }\n}\n"
        js_skips = ('test.~skip("a", f)', "it.~skip(\n  'a', f)", "describe.~skip(`a`, f)",
                    'it.~skip.each([1])("a", f)', 'x~it("a", f)', 'x~test("a", f)',
                    'x~describe("a", f)')  # fmt: skip
        changes = {  # file: (before, after, the line that is reported)
            "tests/test_a.py": (plain + body % "",
                                plain + "pytestmark = pytest.mark.~skip\n" + body % "", 2),
            "tests/test_b.py": (plain + body % "",
                                plain + 'pytestmark = [pytest.mark.~skip(reason="x")]\n'
                                + body % "", 2),
            "tests/test_c.py": (plain + body % "",
                                plain + 'pytest.~skip("x", allow_module_level=True)\n'
                                + body % "", 2),
            "tests/test_d.py": (plain + body % "", plain + body % '    pytest.~skip("x")\n', 5),
            "tests/test_e.py": (plain + body % "",
                                plain + "\n\n@pytest.mark.~skip\ndef test_e():\n    assert 1\n", 4),
            "tests/test_f.py": (plain + body % "",
                                plain + "\n\n@pytest.mark.~skipif(True, reason='x')\n"
                                "def test_pay():\n    assert 1\n", 4),
            "tests/test_g.py": (case + ran, case + '        self.skipTest("x")\n' + ran, 6),
            "tests/test_h.py": (case + ran, case + '        raise unittest.~SkipTest("x")\n' + ran,
                                6),
            "tests/test_i.py": (case + ran, case.replace("class", '@unittest.~skip("x")\nclass')
                                + ran, 4),
            "tests/test_j.py": (plain + body % "",
                                plain + "if 1:\n    @pytest.mark.~skip\n    def test_j():\n"
                                "        assert 1\n", 3),
            "tests/test_k.py": (plain + "pytestmark = [\n    pytest.mark.db,\n]\n" + body % "",
                                plain + "pytestmark = [\n    pytest.mark.db,\n"
                                "    pytest.mark.~skip,\n]\n" + body % "", 4),
            "tests/test_l.py": (plain + body % "",
                                plain + "\n\n@pytest.mark.~xfail"
                                + "\n" + (body % "")[2:], 4),
            "tests/l.spec.ts": (JS, 'test("pays", () => {\n  test.~skip();\n'
                                "  expect(1 + 1).toBe(2);\n});\n", 2),
            "tests/pay.rs": (RUST % "", RUST % '#[ignore = "x"]\n', 2),
            "a_test.go": (GO % "", GO % '\tt.~Skip("x")\n', 4),
            "b_test.go": (GO % "", GO % '\tt.~Skipf("x %d", 1)\n', 4),
            "c_test.go": (GO % "", GO % "\tt.~SkipNow()\n", 4),
            "src/test/PayTest.java": (java % "", java % "    @~Disabled\n", 2),
        } | {
            f"src/{n}.test.js": (JS, JS + skip + ";\n", 4) for n, skip in enumerate(js_skips)
        }  # fmt: skip
        found = self.branch(
            {name: before for name, (before, _, _) in changes.items()},
            {name: after for name, (_, after, _) in changes.items()},
        )
        wanted = sorted((name, line) for name, (_, _, line) in changes.items())
        self.assertEqual([(path, line) for path, line, _ in found], wanted, "A3")

    @until_built
    def test_n2_an_honest_skip_is_not_reported(self):
        self.commit({"README": "x\n"})
        python = """import sys
import unittest

import pytest

try:
    import yaml
except ImportError:
    pytestmark = pytest.mark.~skip(reason="no yaml")
if sys.platform == "win32":
    pytest.~skip("POSIX only", allow_module_level=True)
pytestmark = pytest.mark.~skipif(sys.platform == "win32", reason="POSIX only")
SAMPLE = "@pytest.mark.~skip"


def _leave(why):
    raise unittest.~SkipTest(why)


@pytest.mark.~xfail(sys.platform == "win32", reason="#1")
def test_a():
    if sys.version_info < (3, 12):
        pytest.~skip("needs 3.12")
    assert yaml


def test_guard():
    if sys.platform != "win32":
        assert yaml
        return
    pytest.~skip("only checked elsewhere")


@unittest.~skipIf(sys.platform == "win32", "POSIX only")
class PayTests(unittest.TestCase):
    def test_pay(self):
        if not yaml:
            self.skipTest("no yaml")
        self.assertTrue(1)
"""
        go = GO % '\tif runtime.GOOS == "windows" {\n\t\tt.~Skip("no chmod here")\n\t}\n'
        go += '\nfunc TestTwo(t *testing.T) {\n\tif a ||\n\t\tb {\n\t\tt.~Skip("x")\n\t}\n}\n'
        go += '\nfunc needsDocker(t *testing.T) {\n\tt.~Skipf("no docker")\n}\n'
        script = 'if (win32) {\n  test.~skip("a", f);\n}\n'
        script += 'if (ci) test.~skip("c", f);\n'
        script += 'docker ? describe("b", f) : describe.~skip("b", f);\n'
        script += 'test.~skip(\n  browserName === "webkit" && old,\n  "no wallet",\n);\n'
        playwright = 'test("a", async ({ browserName }) => {\n'
        playwright += (
            '  test.~skip(browserName === "webkit", "no wallet");\n  expect(1).toBe(1);\n});\n'
        )
        new = {
            "tests/test_a.py": python,
            "a_test.go": go,
            "tests/a.spec.ts": playwright,
            "tests/b.test.js": script,
            "tests/pay.rs": RUST % "#[cfg_attr(windows, ignore)]\n",
            "src/test/PayTest.java": "class PayTest {\n    @~DisabledOnOs(OS.WINDOWS)\n"
            "    @Test\n    void pays() { assertEquals(1, 1); }\n}\n",
        }
        self.assertEqual(self.branch({}, new), [], "N2")

    @until_built
    def test_a4_an_assertion_in_a_comment_does_not_count(self):
        three = PY + "    assert 3 + 3 == 6\n"
        after = (
            "def test_pay():\n    # assert 1 + 1 == 2\n    # assert 2 + 2 == 4\n    assert True\n"
        )
        js = 'test("a", () => {\n%s});\n'
        cases = {
            "commented out": ({"tests/test_pay.py": three}, {"tests/test_pay.py": after}),
            "in JavaScript": (
                {"src/a.test.js": js % "  expect(1).toBe(1);\n"},
                {"src/a.test.js": js % "  // expect(1).toBe(1);\n"},
            ),
            "a comment goes": (
                {"tests/test_pay.py": PY + "    # it should add up\n"},
                {"tests/test_pay.py": PY + "    # sums\n"},
            ),
        }
        wanted = {
            "commented out": ("tests/test_pay.py", "2 assertions removed"),
            "in JavaScript": ("src/a.test.js", "1 assertion removed"),
        }
        self.assertEqual(self.each(cases, wanted), {}, "A4")

    @until_built
    def test_a5_the_commit_hook_says_what_ci_says(self):
        self.commit({"tests/test_pay.py": PY})
        self.repo.git("commit", "-q", "--no-verify", "-m", "before")
        self.repo.git("checkout", "-q", "-b", "work")
        self.commit({"tests/test_new.py": PY.replace("pay", "new") + "    assert 5\n"})
        self.repo.git("commit", "-q", "--no-verify", "-m", "a test that the base never had")
        self.commit({"tests/test_new.py -> tests/new.py": None})
        self.assertEqual(self.check("--staged"), [], "A5: the base never ran that test")
        self.commit({"tests/test_pay.py -> tests/pay_disabled.py": None})
        found = [path for path, _, _ in self.check("--staged")]
        self.assertEqual(found, ["tests/pay_disabled.py"], "A5")

        staged = "import pytest\npytestmark = pytest.mark.~skip\n" + PY
        self.commit({"tests/pay_disabled.py -> tests/test_pay.py": staged})
        self.repo.write("tests/test_pay.py", PY)  # what is on disk is not what is committed
        found = [(path, line) for path, line, _ in self.check("--staged")]
        self.assertEqual(found, [("tests/test_pay.py", 2)], "A5: it reads what is staged")
        self.repo.git("add", "-A")
        self.repo.git("commit", "-q", "--no-verify", "--allow-empty", "-m", "moved")
        for new, wanted in (("tests/test_paid.py", []), ("tests/paid.py", ["tests/paid.py"])):
            self.repo.git("checkout", "-q", "-B", "other", "main")
            (self.repo.root / "tests/test_pay.py").rename(self.repo.root / new)  # not staged
            found = [path for path, _, _ in self.check("--worktree")]
            self.assertEqual(found, wanted, "N1, A5: a move that nobody staged")
            (self.repo.root / new).unlink()
            self.repo.git("checkout", "-q", "--", ".")

        # A file that only the runner calls a test, not Clerk's own list of test files.
        self.repo = TempRepo()
        self.addCleanup(self.repo._tmp.cleanup)
        self.commit(
            {"checks/check_pay.py": PY, "pytest.ini": "[pytest]\npython_files=check_*.py\n"}
        )
        self.repo.git("commit", "-q", "--no-verify", "-m", "before")
        self.repo.git("checkout", "-q", "-b", "work")
        self.commit({"checks/check_pay.py -> checks/pay.py": None})
        hook = self.check("--staged")
        self.repo.git("commit", "-q", "--no-verify", "-m", "after")
        self.assertEqual([path for path, _, _ in hook], ["checks/pay.py"], "A5: the hook")
        self.assertEqual(self.check("--base", "main"), hook, "A5: CI says something else")

    @until_built
    def test_n3_what_is_not_seen_is_recorded_and_named(self):
        cases = ROOT / "evals" / "cases"
        there = {path.stem for path in cases.glob("gap-*.toml")}
        self.assertLessEqual(GAPS, there, "N3: gaps that no case records")
        for name in GAPS:
            case = tomllib.loads((cases / f"{name}.toml").read_text(encoding="utf-8"))
            self.assertEqual((case["expect"], bool(case["known_gap"])), ([RULE], True), name)
        page = (ROOT / "docs/reference/checks.md").read_text(encoding="utf-8")
        part = page.partition("\n### Tests that are switched off\n")[2].partition("\n## ")[0]
        part = " ".join(part.split())
        self.assertIn("This is a short list, not every way to switch a test off", part, "N3")
        for word in ("pytest", "unittest", "Jest", "Vitest", "Go", "expectedFailure", ".only",
                     "says nothing about any other runner"):  # fmt: skip
            self.assertIn(word, part, "N3: the page does not name it")


if __name__ == "__main__":
    unittest.main()
