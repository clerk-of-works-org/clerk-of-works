"""The card for issue #275 (work/275/card.md), as tests. The marked ones fail today, because Clerk
judges what a branch adds up to, and not each commit in it. The marks come off in the pull request
that builds it. The two without a mark must go on passing.

Clerk runs in a process of its own, as CI and git's hook start it. All of them run on Windows."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tests.helpers import FAKE_AWS_KEY, FAKE_GITHUB_TOKEN, PRIVATE_KEY_HEADER, TempRepo

HERE = Path(__file__).parent.parent
CONFIG = ".clerk/config.toml"
KEY = f'key = "{FAKE_AWS_KEY}"\n'
POSSIBLE = "possible AWS access key (value withheld)"
FORBIDDEN = "file type that holds secrets or state must not be committed"
MARKER = "clerk:allow-" + "secret"  # split, so that this file adds no marker itself
NAMED = "pass" + 'word = "changed-Xk29fjQ81"'  # a secret in code, by its name alone
LEAKED = (
    "treat it as leaked: a person changes the key first, then the branch is made again without "
    "{}; removing it in a further commit does not help"
)
until_built = unittest.expectedFailure


def clerk(at: Path, *command: str, given: str = "") -> tuple[int, str]:
    agents = ("CLAUDE", "CLERK", "GIT_", "AI_AGENT", "MISE_", "CODEX", "COPILOT", "CURSOR")
    env = {k: v for k, v in os.environ.items() if not k.startswith(agents)}
    env |= {"PYTHONPATH": str(HERE / "src"), "PYTHONUTF8": "1", "CLERK_NO_UPDATE_CHECK": "1"}
    done = subprocess.run(
        [sys.executable, "-m", "clerk_of_works", *command],
        cwd=at, env=env | {"CI": "true"}, input=given.encode(), capture_output=True, timeout=120,
    )  # fmt: skip
    return done.returncode, (done.stdout + done.stderr).decode()


class Card275(unittest.TestCase):
    def branch(self, config: str = "", main: str = "", said: str = "More") -> TempRepo:
        """A branch off a main that holds a config and, if given, a file with a key."""
        repo = TempRepo()
        self.addCleanup(repo.__exit__)
        repo.stage(CONFIG, config)
        self.commit(repo, "old.py", main or "old = 1\n", said)
        repo.git("checkout", "-q", "-b", "feature")
        return repo

    def commit(self, repo: TempRepo, name: str, text: str | None, message: str = "More") -> str:
        """Commit a file, or its removal; the commit's first 10 characters."""
        if text is None:
            repo.git("rm", "-q", "-f", name)
        else:
            repo.write(name, text)
            repo.git("add", "-f", name)
        repo.git("commit", "-q", "--allow-empty", "-m", message)
        return repo.git("rev-parse", "HEAD").strip()[:10]

    def lose(self, repo: TempRepo, ident: str) -> None:
        held = repo.root / ".git/objects" / ident[:2] / ident[2:]
        held.chmod(0o600)
        held.unlink()

    def judged(self, at: Path, base: str = "main") -> tuple[int, list[tuple], str]:
        """The exit code, each finding but those on tests and size, and the whole report."""
        code, out = clerk(at, "check", "--base", base, "--format", "json")
        self.assertNotIn(FAKE_AWS_KEY, out, "N1: the value is never printed")
        found = json.loads(out[: out.rindex("}") + 1])["findings"]
        rules = ("secrets", "forbidden-files", "not-checked")
        kept = [f for f in found if f["rule"] in rules]
        keys = ("severity", "rule", "path", "line", "message", "fix")
        return code, [tuple(f[k] for k in keys) for f in kept], out

    @until_built
    def test_what_a_later_commit_removed_is_named_with_its_commit(self):
        repo = self.branch()
        key = self.commit(repo, "k.py", "a = 1\n" + KEY)
        self.commit(repo, "k.py", None)
        env = self.commit(repo, ".env", "A=1\n")
        self.commit(repo, ".env", None)
        again = self.commit(repo, "k.py", "a = 1\n" + KEY)
        self.commit(repo, "k.py", "a = 1\n")
        code, found, _ = self.judged(repo.root)
        both = f"commits {key}, {again}"
        expected = [
            ("block", "forbidden-files", ".env", 0, f"{FORBIDDEN}, in commit {env}",
             LEAKED.format(f"commit {env}")),
            ("block", "secrets", "k.py", 2, f"{POSSIBLE}, in {both}", LEAKED.format(both)),
        ]  # fmt: skip
        self.assertEqual(found, expected, "card, What it says: one finding for each value")
        self.assertEqual(code, 1, "card, Outcome: CI fails")
        for form in ("text", "sarif", "codequality", "junit"):
            _, out = clerk(repo.root, "check", "--base", "main", "--format", form)
            self.assertIn(key, out, f"card, What it says: the commit is named in {form}")
            self.assertNotIn(FAKE_AWS_KEY, out, f"N1: the value is never printed, in {form}")
        repo = self.branch()
        repo.git("checkout", "-q", "main")
        self.commit(repo, ".env", "A=1\n")
        repo.git("checkout", "-q", "-b", "other")
        filled = self.commit(repo, ".env", "A=2\n")
        self.commit(repo, ".env", "A=1\n")
        said = [f[4] for f in self.judged(repo.root)[1]]
        self.assertEqual(said, [f"{FORBIDDEN}, in commit {filled}"], "N2: other content is new")

    @until_built
    def test_a_key_that_is_still_there_stays_one_finding_with_the_right_advice(self):
        repo = self.branch()
        gone = self.commit(repo, "k.py", KEY + f'other = "{FAKE_AWS_KEY[:-1]}A"\n')
        self.commit(repo, "k.py", KEY)
        _, found, _ = self.judged(repo.root)
        fix = LEAKED.format(f"commit {gone}")
        expected = [
            ("block", "secrets", "k.py", 1, POSSIBLE, fix),
            ("block", "secrets", "k.py", 2, f"{POSSIBLE}, in commit {gone}", fix),
        ]
        self.assertEqual(found, expected, "card, What it says: another key in the file is another")
        self.commit(repo, "k.py", None)
        _, out = clerk(repo.root, "check", "--base", "main", "--format", "json")
        ids = {f["fingerprint"] for f in json.loads(out)["findings"] if f["rule"] == "secrets"}
        self.assertEqual(len(ids), 2, "card, What it says: each has an id of its own")

    @until_built
    def test_a_key_in_a_commit_message_is_named_and_no_marker_counts_there(self):
        repo = self.branch()
        first = self.commit(
            repo, "a.md", "a\n", f"Say more\n\nIt used {FAKE_AWS_KEY}\nand {FAKE_GITHUB_TOKEN}"
        )
        second = self.commit(repo, "b.md", "b\n", f"Use {FAKE_GITHUB_TOKEN} # {MARKER}")
        self.commit(repo, "c.md", "c\n", f"Say that {NAMED} is no known format")
        repo.git("checkout", "-q", "main")
        self.commit(repo, "d.md", "d\n")
        repo.git("checkout", "-q", "feature")
        repo.git("merge", "-q", "-m", f"Merge main with {FAKE_AWS_KEY}", "main")
        merge = repo.git("rev-parse", "HEAD").strip()[:10]
        code, found, out = self.judged(repo.root)
        said = {(f[2], f[4], f[5]) for f in found}
        where = "(value withheld) in line {} of the message of commit {}"
        expected = {
            ("", f"possible {kind} {where.format(n, sha)}", LEAKED.format(f"commit {sha}"))
            for kind, n, sha in (
                ("AWS access key", 3, first),
                ("GitHub token", 4, first),
                ("GitHub token", 1, second),
                ("AWS access key", 1, merge),
            )
        }
        self.assertEqual(said, expected, "card, Commit messages: each line, and a merge's too")
        self.assertEqual(code, 1, "card, Commit messages: they block")
        self.assertNotIn(FAKE_GITHUB_TOKEN, out, "N1")

    def test_n2_what_is_on_main_is_never_held_against_the_branch(self):
        repo = self.branch(main=KEY, said=f"Say {FAKE_AWS_KEY}")
        self.commit(repo, "a.md", "a\n")
        repo.git("checkout", "-q", "main")
        self.commit(repo, "late.py", KEY, f"Say {FAKE_AWS_KEY}")
        self.commit(repo, ".env", "A=1\n")
        repo.git("checkout", "-q", "feature")
        repo.git("merge", "-q", "--no-edit", "main")
        self.commit(repo, "b.md", "b\n")
        self.assertEqual(self.judged(repo.root)[:2], (0, []), "N2: main was merged in")
        repo.git("checkout", "-q", "-b", "other", "main")
        self.commit(repo, "moved.md", "c\n")
        repo.git("merge", "-q", "--no-edit", "feature")
        self.assertEqual(self.judged(repo.root)[:2], (0, []), "N2: a branch was merged in")
        with self.subTest("main is cut off"), tempfile.TemporaryDirectory() as folder:
            source = ["-b", "feature", "--single-branch", repo.root.as_uri()]
            repo.git("clone", "-q", *source, folder)
            ref = "+main:refs/remotes/origin/main"
            repo.git("-C", folder, "fetch", "-q", "--depth=1", "origin", ref)
            self.assertEqual(self.judged(Path(folder), "origin/main")[:2], (0, []), "N2")
        with self.subTest("main's own line, and its own file, taken out and put back"):
            repo.git("checkout", "-q", "feature")
            for name, text in (("old.py", KEY), (".env", "A=1\n")):
                self.commit(repo, name, None)
                self.commit(repo, name, text)
            self.assertEqual(self.judged(repo.root)[:2], (0, []), "N2")
        with self.subTest("a commit of main that the branch picked and took out again"):
            repo.git("checkout", "-q", "main")
            self.commit(repo, "newest.py", KEY)
            repo.git("checkout", "-q", "feature")
            repo.git("cherry-pick", "main")
            self.commit(repo, "newest.py", None)
            self.assertEqual(self.judged(repo.root)[:2], (0, []), "N2")
        with self.subTest("a move, where a person turned renames off"):
            repo.git("config", "diff.renames", "false")
            repo.git("mv", "old.py", "new.py")
            repo.git("commit", "-q", "-m", "Move")
            self.assertEqual(self.judged(repo.root)[:2], (0, []), "N2")

    @until_built
    def test_what_only_a_merge_commit_adds_is_named(self):
        repo = self.branch()
        self.commit(repo, "a.md", "a\n")
        repo.git("checkout", "-q", "main")
        self.commit(repo, "b.md", "b\n")
        repo.git("checkout", "-q", "feature")
        repo.git("merge", "-q", "--no-commit", "--no-ff", "main")
        merge = self.commit(repo, "k.py", KEY)
        self.commit(repo, "k.py", None)
        code, found, _ = self.judged(repo.root)
        self.assertEqual([f[4] for f in found], [f"{POSSIBLE}, in commit {merge}"], "card, Merges")
        self.assertEqual(code, 1)

    @until_built
    def test_n3_history_that_is_cut_off_or_unreadable_never_passes(self):
        repo = self.branch(main=KEY)
        self.commit(repo, "a.md", "a\n")
        repo.git("checkout", "-q", "main")
        self.commit(repo, "b.md", "b\n", f"Say {FAKE_AWS_KEY}")
        repo.git("checkout", "-q", "feature")
        repo.git("merge", "-q", "--no-edit", "main")
        self.commit(repo, "c.md", "c\n")
        for depth in (1, 3):  # with 3 git still finds where the two parted, and passes today
            with self.subTest(depth=depth), tempfile.TemporaryDirectory() as folder:
                source = ["--depth", str(depth), "--no-single-branch", repo.root.as_uri()]
                repo.git("clone", "-q", *source, folder)
                code, found, _ = self.judged(Path(folder), "origin/main")
                self.assertEqual(code, 1, "N3")
                cut = [f for f in found if "(branch-history, history-cut)" in f[4]]
                self.assertTrue(cut, "N3: it says that it could not look")
                self.assertIn("git fetch --unshallow", cut[0][5], "card, What it cannot read")
                self.assertIn("fetch-depth: 0", cut[0][5], "card, What it cannot read")
                rules = {f[1] for f in found}
                self.assertEqual(rules, {"not-checked"}, "N2: main's key is not the branch's")
        with self.subTest("the cut commit is main's"), tempfile.TemporaryDirectory() as folder:
            other = self.branch(said=f"Say {FAKE_AWS_KEY}")
            self.commit(other, "a.md", "a\n")
            other.git("checkout", "-q", "main")
            self.commit(other, "b.md", "b\n")
            self.commit(other, "c.md", "c\n")
            other.git("checkout", "-q", "feature")
            other.git("merge", "-q", "--no-edit", "main")
            self.commit(other, "d.md", "d\n")
            source = ["-b", "feature", "--single-branch", other.root.as_uri()]
            other.git("clone", "-q", "--depth=4", *source, folder)
            ref = "+main:refs/remotes/origin/main"
            other.git("-C", folder, "fetch", "-q", "--depth=1", "origin", ref)
            code, found, _ = self.judged(Path(folder), "origin/main")
            self.assertEqual(code, 1, "N3")
            self.assertEqual({f[1] for f in found}, {"not-checked"}, "N2: nor main's message")
        with self.subTest("one parent of a merge cannot be read"):
            other = self.branch()
            self.commit(other, "a.md", "a\n")
            other.git("checkout", "-q", "main")
            self.commit(other, "b.md", "b\n")
            tree = other.git("rev-parse", "HEAD^{tree}").strip()
            self.commit(other, "c.md", "c\n")
            other.git("checkout", "-q", "feature")
            other.git("merge", "-q", "--no-commit", "--no-ff", "main~1")
            merge = self.commit(other, "k.py", KEY)
            self.commit(other, "k.py", None)
            other.git("merge", "-q", "--no-edit", "main")  # so the whole branch can be compared
            self.lose(other, tree)
            code, found, _ = self.judged(other.root)
            self.assertEqual(code, 1, "N3")
            self.assertIn(merge, " ".join(f[4] for f in found if f[1] == "not-checked"), "N3")
        with self.subTest("the content of an earlier commit is gone"):
            lost = self.commit(repo, "d.md", "only here\n")
            blob = repo.git("rev-parse", "HEAD:d.md").strip()
            self.commit(repo, "d.md", None)
            self.lose(repo, blob)
            code, found, _ = self.judged(repo.root)
            self.assertEqual(code, 1, "N3")
            self.assertEqual([f[:3] for f in found], [("block", "not-checked", "d.md")], "N3")
            self.assertIn(lost, found[0][4], "card, What it cannot read: the commit is named")

    def test_a_sample_marked_by_a_later_commit_passes(self):
        """Passes today, and must not come to need a new branch. Main's allow list counts too."""
        repo = self.branch('[paths]\nsecrets_allow = ["samples/**"]\n')
        self.commit(repo, "k.py", KEY)
        self.commit(repo, "k.py", KEY.rstrip() + f"  # {MARKER}\n")
        self.commit(repo, "samples/a.py", KEY)
        self.commit(repo, "samples/a.py", None)
        code, found, out = self.judged(repo.root)
        self.assertEqual((code, found), (0, []), "card, What lets a value through")
        self.assertEqual(len(json.loads(out[: out.rindex("}") + 1])["allow_markers"]), 1)

    @until_built
    def test_n4_a_marker_that_went_again_is_named_and_a_branch_allows_nothing(self):
        repo = self.branch()
        marked = self.commit(repo, "k.py", KEY.rstrip() + f"  # {MARKER}\n")
        self.commit(repo, "k.py", None)
        code, found, _ = self.judged(repo.root)
        self.assertEqual(code, 0, "card, What lets a value through: named, not refused")
        self.assertEqual([f[:4] for f in found], [("notice", "secrets", "k.py", 1)], "N4")
        self.assertIn(marked, found[0][4], "N4")
        self.assertIn("AWS access key", found[0][4], "N4")
        other = self.branch()
        self.commit(other, "k.py", f"{NAMED}  # {MARKER}\n")
        self.commit(other, "k.py", None)
        self.assertEqual([f[:2] for f in self.judged(other.root)[1]], [("notice", "secrets")], "N4")
        other = self.branch()
        gone = self.commit(other, "k.py", KEY)
        self.commit(other, "k.py", None)
        self.commit(other, "sample.py", KEY.rstrip() + f"  # {MARKER}\n")
        said = [(f[2], f[4][-10:]) for f in self.judged(other.root)[1]]
        self.assertEqual(said, [("k.py", gone)], "N4: a marker clears nothing in another file")
        other = self.branch()  # the first line is the same for every private key
        real = self.commit(other, "a.txt", f"{PRIVATE_KEY_HEADER}\nreal\n")
        self.commit(other, "a.txt", f"{PRIVATE_KEY_HEADER} # {MARKER}\nsample\n")
        also = self.commit(other, "b.txt", f"{PRIVATE_KEY_HEADER}\nreal\n")
        self.commit(other, "b.txt", None)
        said = [(f[2], f[4][-10:]) for f in self.judged(other.root)[1] if f[0] == "block"]
        self.assertEqual(said, [("a.txt", real), ("b.txt", also)], "N4: a sample clears no key")
        repo.stage(CONFIG, '[paths]\nsecrets_allow = ["own.py"]\n')
        own = self.commit(repo, "own.py", KEY)
        self.commit(repo, "own.py", None)
        code, found, _ = self.judged(repo.root)
        self.assertEqual(code, 1, "N4: main's config judges")
        self.assertIn(("own.py", f"{POSSIBLE}, in commit {own}"), [(f[2], f[4]) for f in found])

    @until_built
    def test_a_push_is_refused_for_the_branch_it_sends(self):
        repo = self.branch('[team]\npre_push = ["ci"]\n')
        key = self.commit(repo, "k.py", KEY)
        self.commit(repo, "k.py", None)
        for n in range(50):  # no limit: the key is the oldest of 52
            self.commit(repo, f"page{n}.md", f"{n}\n")
        sha = repo.git("rev-parse", "HEAD").strip()
        repo.git("checkout", "-q", "main")
        ref = "refs/heads/feature"
        code, out = clerk(repo.root, "pre-push", given=f"{ref} {sha} {ref} {'0' * 40}\n")
        self.assertEqual(code, 1, "card, Outcome: the push is refused")
        self.assertIn(f"{POSSIBLE}, in commit {key}", out, "card, Outcome")
        self.assertNotIn(FAKE_AWS_KEY, out, "N1")

    @until_built
    def test_the_pages_say_what_is_covered(self):
        page = (HERE / "docs/explanation/threat-model.md").read_text(encoding="utf-8")
        limit = next(x for x in page.splitlines() if x.startswith("7. **To find every secret.**"))
        for words in ("each commit", "commit message", "tag", "treat it as leaked and change it"):
            self.assertIn(words, limit, "card, The pages: the limit")
        for rule in ("secrets", "forbidden-files"):
            _, said = clerk(HERE, "explain", rule)
            self.assertIn("removing it in a further commit does not help", said, "card, The pages")
        readme = (HERE / "README.md").read_text(encoding="utf-8")
        for name, text in (("the page", page), ("the README", readme)):
            old = "may not name a key that is already taken out"
            self.assertNotIn(old, text, f"card, The pages: {name}")
        red = next(x for x in readme.splitlines() if x.startswith("**Red lines:**"))
        self.assertIn("each commit and commit message", red, "card, The pages: the README")
        scanner = [line for line in readme.splitlines() if "maintained scanner" in line]
        self.assertEqual(len(scanner), 1, "card, The pages: the README, from #129")
        self.assertIn("best effort against mistakes", scanner[0], "card, The pages: the README")
        checks = (HERE / "docs/reference/checks.md").read_text(encoding="utf-8")
        _, head, part = checks.partition("\n### A key in an earlier commit\n")
        self.assertTrue(head, "card, The pages: the part is there")
        part = part.partition("\n## ")[0]
        for words in ("change the key first", "git merge --squash", "tag", "code host", "pre_push"):
            self.assertIn(words, part, "card, The pages: what to do, and what is not covered")
