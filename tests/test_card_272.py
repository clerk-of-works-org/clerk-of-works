"""The card for issue #272 (work/272/card.md), as tests. The marked ones fail today, because
Clerk passes in silence a key that leaves an allowed folder, a Git LFS pointer and a submodule
that moved. The marks come off in the pull request that builds it. Those without a mark must go
on passing.

Clerk runs in a process of its own, in a throwaway repository: at commit, on the working folder
and as CI does."""

import json
import os
import subprocess
import sys
import unittest
import xml.etree.ElementTree as ET
from collections.abc import Callable
from pathlib import Path

from clerk_of_works.caught import CI_VARIABLES
from tests.helpers import FAKE_AWS_KEY, TempRepo

ROOT = Path(__file__).parent.parent
CONFIG = '[paths]\nsecrets_allow = ["fixtures/**"]\nforbidden_allow = ["samples/**"]\n'
STRICT = CONFIG + '[checks]\nfail_on = "warn"\nci_fail_on = "warn"\n'
MODES = {"commit": ["--staged"], "folder": ["--worktree"], "ci": ["--base", "main"]}
FILLER = "".join(f"value_{n} = {n}\n" for n in range(20))
KEYED = f'{FILLER}key = "{FAKE_AWS_KEY}"\n'
OLDER = "http://git-media.io/v/2"
STOPS = ("secrets", "block", "src/a.py")
CASES = ("key-leaves-allowed-folder", "lfs-pointer", "submodule-moved")
QUIET = ("ordinary-rename-keeps-old-key", "filtered-file-that-git-holds", "submodule-removed")

WHO = ("AUTHOR", "COMMITTER")

Change = Callable[[TempRepo], object]


def pointer(digit: str, more: str = "") -> str:
    return f"version https://git-lfs.github.com/spec/v1\noid sha256:{digit * 64}\n{more}size 9\n"


def put(path: str, text: str) -> Change:
    return lambda repo: repo.stage(path, text)


def put_bytes(repo: TempRepo, path: str, data: bytes) -> None:
    (repo.root / path).write_bytes(data)
    repo.git("add", path)


def both(*changes: Change) -> Change:
    return lambda repo: [change(repo) for change in changes]


def delete(path: str) -> Change:
    return lambda repo: repo.git("rm", "-q", path)


def move(old: str, new: str, text: str | None = None, staged: bool = True) -> Change:
    def change(repo: TempRepo) -> None:
        (repo.root / new).parent.mkdir(parents=True, exist_ok=True)
        repo.git("mv", old, new)
        if text is not None:
            (repo.stage if staged else repo.write)(new, text)

    return change


def library(commit: int, path: str = "vendor/lib") -> Change:
    """The submodule at ``path``, on disk too, at the first or the second of its commits."""

    def change(repo: TempRepo) -> None:
        inner = repo.root / path
        if not (inner / ".git").exists():
            inner.mkdir(parents=True)
            who = ["-c", "user.name=T", "-c", "user.email=t@example.com"]
            env = os.environ | {f"GIT_{w}_DATE": "2026-01-01T00:00:00Z" for w in WHO}
            repo.git("init", "-q", "-b", "main", path)
            for name in ("one", "two"):
                (inner / name).write_text(KEYED, encoding="utf-8")
                repo.git("-C", path, "add", ".")
                made = ["git", "-C", path, *who, "commit", "-q", "-m", name]
                subprocess.run(made, cwd=repo.root, env=env, check=True)
                repo.git("-C", path, "tag", name)
        repo.git("-C", path, "checkout", "-q", "one" if commit == 1 else "two")
        repo.git("-c", "advice.addEmbeddedRepo=false", "add", path)

    return change


def filtered(repo: TempRepo) -> None:
    repo.git("config", "filter.strip.clean", "sed s/draft/final/")
    repo.stage(".gitattributes", "*.txt filter=strip\n")
    repo.stage("notes.txt", "a draft\n")


def without_library(repo: TempRepo) -> None:
    repo.git("rm", "-q", "-f", "--cached", "vendor/lib")
    (repo.root / "vendor").rename(repo.root / ".git" / "gone")


def clerk(repo: TempRepo, *args: str, ci: bool = False) -> subprocess.CompletedProcess[str]:
    env = {name: value for name, value in os.environ.items() if name not in CI_VARIABLES}
    env |= {"PYTHONPATH": str(ROOT / "src"), "PYTHONIOENCODING": "utf-8"}
    if ci:
        env["CI"] = "true"
    command = [sys.executable, "-m", "clerk_of_works", *args]
    return subprocess.run(
        command, cwd=repo.root, env=env, capture_output=True, encoding="utf-8", check=False
    )


def judge(
    before: Change, change: Change, config: str = CONFIG, form: str = "json"
) -> dict[str, tuple[int, str]]:
    """The exit code and the output of ``clerk check`` in each mode."""
    said = {}
    with TempRepo() as repo:
        repo.stage(".clerk/config.toml", config)
        before(repo)
        repo.git("commit", "-q", "-m", "before")
        repo.git("checkout", "-q", "-b", "work")
        change(repo)
        for mode, args in MODES.items():
            if mode == "ci":
                repo.git("commit", "-q", "-m", "change")
            done = clerk(repo, "check", *args, "--format", form, ci=mode == "ci")
            said[mode] = (done.returncode, done.stdout)
    return said


def found(said: tuple[int, str]) -> list[tuple[str, str, str]]:
    listed = json.loads(said[1])["findings"]
    return [(f["rule"], f["severity"], f["path"]) for f in listed]


def nothing(repo: TempRepo) -> None:
    pass


LONG = pointer("0", "".join(f"x-{n} {n}\n" for n in range(9)))


def runs(repo: TempRepo) -> None:
    (repo.root / "big.bin").chmod(0o755)
    repo.git("update-index", "--chmod=+x", "big.bin")


STAND_INS: dict[str, tuple[Change, Change, str, str]] = {
    "a pointer that is new": (nothing, put("big.bin", pointer("a")), "big.bin", "lfs-pointer"),
    "a pointer that changed": (
        put("big.bin", pointer("a")),
        put("big.bin", pointer("b")),
        "big.bin",
        "lfs-pointer",
    ),
    "a pointer with an extension": (
        nothing,
        put("big.bin", pointer("a").replace("oid", f"ext-0-x sha256:{'c' * 64}\noid", 1)),
        "big.bin",
        "lfs-pointer",
    ),
    "a pointer that leaves the folder": (
        put("fixtures/big.bin", pointer("a")),
        move("fixtures/big.bin", "src/big.bin"),
        "src/big.bin",
        "lfs-pointer",
    ),
    "a pointer with Windows line ends": (
        nothing,
        lambda repo: put_bytes(repo, "big.bin", pointer("a").replace("\n", "\r\n").encode()),
        "big.bin",
        "lfs-pointer",
    ),
    "a pointer of an older tool": (
        nothing,
        put("big.bin", pointer("a").replace("https://git-lfs.github.com/spec/v1", OLDER)),
        "big.bin",
        "lfs-pointer",
    ),
    "a pointer with blank lines before it": (
        nothing,
        put("big.bin", f"\n\n{pointer('a')}"),
        "big.bin",
        "lfs-pointer",
    ),
    "a pointer renamed and changed": (
        put("a.bin", LONG.replace("oid sha256:0", "oid sha256:1")),
        move("a.bin", "big.bin", LONG),
        "big.bin",
        "lfs-pointer",
    ),
    "a pointer that git shows as binary": (
        put(".gitattributes", "*.bin -diff\n"),
        put("big.bin", pointer("a")),
        "big.bin",
        "lfs-pointer",
    ),
    "a pointer that can be run": (
        nothing,
        both(put("big.bin", pointer("a")), runs),
        "big.bin",
        "lfs-pointer",
    ),
    "a file that becomes a submodule": (
        put("vendor/lib", "a file\n"),
        both(delete("vendor/lib"), library(1)),
        "vendor/lib",
        "submodule",
    ),
    "a submodule renamed and moved": (
        library(1, "old/lib"),
        lambda repo: (
            repo.git("rm", "-q", "-f", "--cached", "old/lib"),
            (repo.root / "old").rename(repo.root / "vendor"),
            library(2)(repo),
        ),
        "vendor/lib",
        "submodule",
    ),
    "a submodule that leaves the folder": (
        library(1, "fixtures/lib"),
        lambda repo: (
            repo.git("rm", "-q", "-f", "--cached", "fixtures/lib"),
            (repo.root / "fixtures").rename(repo.root / "vendor"),
            library(1)(repo),
        ),
        "vendor/lib",
        "submodule",
    ),
    "a submodule that is new": (nothing, library(1), "vendor/lib", "submodule"),
    "a submodule that moved": (library(1), library(2), "vendor/lib", "submodule"),
}


class Card272Tests(unittest.TestCase):
    maxDiff = None

    @unittest.expectedFailure
    def test_a_key_that_leaves_an_allowed_folder_is_found(self):
        start = put("fixtures/a.py", KEYED)
        cases = {
            "no line changed": move("fixtures/a.py", "src/a.py"),
            "another line changed": move("fixtures/a.py", "src/a.py", f"{KEYED}other = 1\n"),
            "another file deleted": both(move("fixtures/a.py", "src/a.py"), delete("lib/z.py")),
        }
        start = both(start, put("lib/z.py", "z = 1\n"))
        for name, change in cases.items():
            for mode, said in judge(start, change).items():
                with self.subTest(name, mode=mode):
                    what = "card: a file that leaves an allowed folder is scanned whole"
                    self.assertEqual(([STOPS], 1), (found(said), said[0]), what)
                    self.assertEqual(21, json.loads(said[1])["findings"][0]["line"])

        copies = both(*(put(f"{name}.py", KEYED) for name in ("fixtures/a", "fixtures/b", "lib/z")))
        moves = [move(f"fixtures/{name}.py", f"src/{name}.py") for name in "ab"]
        for mode, said in judge(copies, both(*moves, delete("lib/z.py"))).items():
            with self.subTest("two moved, one ordinary copy deleted", mode=mode):
                what = "card: one deletion excuses one file"
                self.assertEqual([("secrets", "block")], [f[:2] for f in found(said)], what)

    @unittest.expectedFailure
    def test_a_moved_file_is_read_as_a_new_one_is(self):
        wide = KEYED.encode("utf-16")
        guess = "Zq8vL2mN" + "9xR4tY7w"
        named = f'\npass{"word"} = "{guess}"\n'.encode()  # counts in text, and not in an image
        image = b"\x89PNG\r\n\x1a\n" + bytes(range(256)) * 9 + named
        keyed = image + f"\n{FAKE_AWS_KEY}\n".encode()
        cases = {
            "UTF-16": (wide, ["secrets"]),
            "an image": (image, []),
            "an image with a key": (keyed, ["secrets"]),
        }
        for name, (data, expected) in cases.items():
            said = judge(
                lambda repo, data=data: (
                    repo.write("fixtures/a.dat", ""),
                    put_bytes(repo, "fixtures/a.dat", data),
                ),
                move("fixtures/a.dat", "src/a.dat"),
            )
            for mode, answer in said.items():
                with self.subTest(name, mode=mode):
                    rules = [rule for rule, _, _ in found(answer)]
                    self.assertEqual(expected, rules, "card: read exactly as a new file is")

    @unittest.expectedFailure
    def test_a_moved_file_is_read_from_where_its_mode_looks(self):
        with TempRepo() as repo:
            repo.stage(".clerk/config.toml", CONFIG)
            repo.stage("fixtures/a.py", KEYED)
            repo.git("commit", "-q", "-m", "before")
            repo.git("checkout", "-q", "-b", "work")
            move("fixtures/a.py", "src/a.py", f"{KEYED}# not staged\n", staged=False)(repo)
            done = clerk(repo, "check", "--worktree", "--format", "json")
            what = "card: with --worktree a moved file is read as it is on disk"
            self.assertEqual([STOPS], found((done.returncode, done.stdout)), what)
            repo.git("commit", "-q", "-m", "moved")
            ident = repo.git("rev-parse", "HEAD:src/a.py").strip()
            stored = repo.root / ".git" / "objects" / ident[:2] / ident[2:]
            stored.rename(repo.root / ".git" / "away")
            repo.write("src/a.py", FILLER)
            done = clerk(repo, "check", "--base", "main", "--format", "json", ci=True)
            what = "card: an object that git cannot read blocks, and the disk never stands in"
            expected = ([("not-checked", "block", "src/a.py")], 1)
            answer = (done.returncode, done.stdout)
            self.assertEqual(expected, (found(answer), done.returncode), what)

    @unittest.expectedFailure
    def test_content_that_git_does_not_hold_is_named(self):
        for name, (before, change, path, reason) in STAND_INS.items():
            for mode, said in judge(before, change).items():
                with self.subTest(name, mode=mode):
                    what = "card: named as not checked, as a notice, and nothing fails"
                    expected = ([("not-checked", "notice", path)], 0)
                    self.assertEqual(expected, (found(said), said[0]), what)
                    finding = json.loads(said[1])["findings"][0]
                    self.assertEqual((reason, "none"), (finding["reason"], finding["completeness"]))
                    start = f"not checked (change-content, {reason}): "
                    self.assertTrue(finding["message"].startswith(start), finding["message"])

        with self.subTest("what git does not track yet"), TempRepo() as repo:
            repo.write("big.bin", pointer("a"))
            library(1)(repo)
            repo.git("rm", "-q", "--cached", "-f", "vendor/lib")
            done = clerk(repo, "check", "--worktree", "--format", "json")
            expected = [("not-checked", "notice", name) for name in ("big.bin", "vendor/lib")]
            self.assertEqual(expected, found((done.returncode, done.stdout)), "card: untracked")

    @unittest.expectedFailure
    def test_the_notice_fails_nothing_and_no_setting_hides_it(self):
        off = STRICT + 'not-checked = "off"\n'
        for name in ("a pointer that changed", "a submodule that moved"):
            before, change, path, _ = STAND_INS[name]
            for mode, (code, out) in judge(before, change, off).items():
                with self.subTest(name, mode=mode):
                    what = "card: a notice under every setting"
                    kept = [f for f in found((code, out)) if f[2] == path]
                    self.assertEqual([("not-checked", "notice", path)], kept, what)
            for mode, (code, out) in judge(before, change, STRICT, "junit").items():
                with self.subTest(name, mode=mode, form="junit"):
                    suite = ET.fromstring(out)[0]
                    self.assertEqual((0, "0"), (code, suite.get("failures")))
                    self.assertIn("[notice] not checked", out, "card: listed in every format")

    @unittest.expectedFailure
    def test_the_summary_does_not_count_it_as_checked(self):
        def all_three(repo: TempRepo) -> None:
            library(2)(repo)
            repo.stage("big.bin", pointer("b"))
            repo.stage("notes.txt", "one line\n")

        for mode, (_, out) in judge(library(1), all_three, form="text").items():
            with self.subTest(mode=mode):
                last = next(line for line in out.splitlines() if line.startswith("clerk: "))
                expected = "clerk: 0 blocking, 0 warnings, 2 to review (1 file, 1 added line)"
                self.assertEqual(expected, last, "card: only what was read counts as checked")
        for mode, said in judge(library(1), library(2)).items():
            with self.subTest(mode=mode, form="json"):
                doc = json.loads(said[1])
                self.assertEqual((0, 0), (doc["files_checked"], doc["lines_checked"]))

    @unittest.expectedFailure
    def test_every_other_check_still_reads_the_name_and_the_pointer(self):
        keyed = pointer("a", f"x-key {FAKE_AWS_KEY}\n")
        cases = {
            "a forbidden name": (put("src/x.pfx", pointer("a")), "forbidden-files", "src/x.pfx"),
            "a key in the pointer": (put("big.bin", keyed), "secrets", "big.bin"),
        }
        for name, (change, rule, path) in cases.items():
            for mode, said in judge(nothing, change).items():
                with self.subTest(name, mode=mode):
                    expected = [(rule, "block", path), ("not-checked", "notice", path)]
                    what = "card: the notice stands beside other findings, never in their place"
                    self.assertEqual((expected, 1), (found(said), said[0]), what)

    @unittest.expectedFailure
    def test_the_docs_the_rule_and_the_evals_say_it(self):
        page = (ROOT / "docs" / "reference" / "checks.md").read_text(encoding="utf-8")
        self.assertIn("\n## What the clerk does not read\n", page, "card: a section of its own")
        section = page.split("\n## What the clerk does not read\n")[1].split("\n## ")[0]
        with TempRepo() as repo:
            rule = clerk(repo, "explain", "not-checked").stdout
        for text in (section, rule):
            self.assertIn("Git LFS", text)
            self.assertIn("submodule", text)
        self.assertIn("--all", section)
        cases = ROOT / "evals" / "cases"
        named = [f"{kind}-{case}.toml" for case in CASES for kind in ("commit", "branch")]
        named += [f"clean-{kind}-{case}.toml" for case in QUIET for kind in ("commit", "branch")]
        self.assertEqual([], [name for name in named if not (cases / name).is_file()])

    def test_what_changes_nothing_stays_quiet(self):
        old = put("lib/a.py", KEYED)
        cases = {
            "an ordinary rename": (old, move("lib/a.py", "src/a.py")),
            "one with another line": (old, move("lib/a.py", "src/a.py", f"{KEYED}other = 1\n")),
            "a move into the folder": (old, move("lib/a.py", "fixtures/a.py")),
            "a move inside it": (
                put("fixtures/a.py", KEYED),
                move("fixtures/a.py", "fixtures/b.py"),
            ),
            "a pointer renamed": (put("a.bin", pointer("a")), move("a.bin", "b.bin")),
            "a pointer deleted": (
                put("a.bin", pointer("a")),
                lambda repo: repo.git("rm", "-q", "a.bin"),
            ),
            "a submodule taken out": (library(1), without_library),
            "one that git pairs with a copy in the folder": (
                lambda repo: (old(repo), repo.stage("fixtures/b.py", KEYED)),
                lambda repo: (
                    move("lib/a.py", "src/b.py")(repo),
                    repo.git("rm", "-q", "fixtures/b.py"),
                ),
            ),
            "a filter whose output git holds": (nothing, filtered),
            "text about pointers": (nothing, put("notes.txt", f"A pointer:\n{pointer('a')}")),
        }
        for name, (before, change) in cases.items():
            for mode, said in judge(before, change).items():
                with self.subTest(name, mode=mode):
                    self.assertEqual(([], 0), (found(said), said[0]))

    def test_a_forbidden_file_that_leaves_an_allowed_folder_is_blocked(self):
        said = judge(put("samples/x.pfx", FILLER), move("samples/x.pfx", "src/x.pfx"))
        for mode, answer in said.items():
            with self.subTest(mode=mode):
                self.assertEqual([("forbidden-files", "block", "src/x.pfx")], found(answer))


if __name__ == "__main__":
    unittest.main()
