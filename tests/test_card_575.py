"""The card for issue #575 (work/575/card.md), as tests. The marked ones fail today, because a
commit made without Clerk's hooks is named only where a person set `require_checked`. The marks
come off in the pull request that builds it. The three without a mark must go on passing.

Clerk runs in a process of its own, as CI starts it. The first test sets a project up with
`clerk init` and lets git start the hooks, so it does not run on Windows. The others do."""

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path

from tests.helpers import SH, TempRepo

HERE = Path(__file__).parent.parent
CONFIG, RULE = ".clerk/config.toml", "unchecked-commit"
MARK = "Clerk-Checked: 0.11.0"
WEB = "noreply@github.com"  # what GitHub gives a commit made on its website
STRICT = '[checks]\nci_fail_on = "warn"\n'  # as `clerk init` writes it
NOTICE = STRICT + '[provenance]\nrequire_checked = "notice"\n'  # and so it will write this
# Word for word, so that no build can add who did what, or what a line proves.
WHY = (
    "The clerk's commit hook was not installed there, was skipped, or was not started by git, "
    "as for some reverts and commits made on a website"
)
FIX = "if the hook should have run, install it with `clerk init`; a person reviews the commits"


def clean_env() -> dict[str, str]:
    agents = ("CLAUDE", "CLERK", "GIT_", "AI_AGENT", "MISE_", "CODEX", "COPILOT", "CURSOR")
    env = {k: v for k, v in os.environ.items() if not k.startswith(agents)}
    for who in ("AUTHOR", "COMMITTER"):
        env |= {f"GIT_{who}_NAME": "Pat", f"GIT_{who}_EMAIL": "pat@example.org"}
    env |= {"GIT_CONFIG_NOSYSTEM": "1", "CLERK_NO_UPDATE_CHECK": "1", "PYTHONUTF8": "1"}
    return env | {"PYTHONPATH": str(HERE / "src"), "CI": "true"}


def run(at: Path, env: dict[str, str], *command: str) -> tuple[int, str, str]:
    done = subprocess.run(
        command, cwd=at, env=env, stdin=subprocess.DEVNULL, capture_output=True, timeout=120
    )
    return done.returncode, done.stdout.decode(), done.stderr.decode()


class Branch(unittest.TestCase):
    """A branch of a project with a config, judged by main's copy of it, as CI does."""

    def project(self, config: str = NOTICE) -> TempRepo:
        repo = TempRepo()
        self.addCleanup(repo.__exit__)
        repo.stage(CONFIG, config)
        repo.git("commit", "-q", "-m", f"Set up\n\n{MARK}")
        repo.git("checkout", "-q", "-b", "feature")
        return repo

    def commit(self, repo: TempRepo, name: str, message: str = "Say more", mail: str = "") -> str:
        repo.stage(f"docs/{name}.md", f"# {name}\n")
        env = clean_env() | ({"GIT_COMMITTER_EMAIL": mail} if mail else {})
        code, _, err = run(repo.root, env, "git", "commit", "-q", "-m", message)
        self.assertEqual(code, 0, err)
        return repo.git("rev-parse", "HEAD").strip()[:10]

    def check(self, repo: TempRepo, *more: str) -> tuple[int, str, str]:
        clerk = (sys.executable, "-m", "clerk_of_works")
        return run(repo.root, clean_env(), *clerk, "check", "--base", "main", *more)

    def found(self, repo: TempRepo) -> tuple[int, list[dict], str]:
        """The exit code, what the rule found, and what Clerk said beside the report."""
        code, out, err = self.check(repo, "--format", "json")
        return code, [f for f in json.loads(out)["findings"] if f["rule"] == RULE], err

    def one_notice(self, repo: TempRepo, *commits: str) -> str:
        code, found, _ = self.found(repo)
        levels = [f["severity"] for f in found]
        self.assertEqual(levels, ["notice"], "card, What it says: one notice, for all commits")
        self.assertEqual(code, 0, "card, What it says: a notice fails nothing")
        have = "1 commit has" if len(commits) == 1 else f"{len(commits)} commits have"
        listed = ", ".join(reversed(commits))  # the newest first, as git lists them
        said = f"{have} no Clerk-Checked line: {listed}. {WHY}"
        self.assertEqual(found[0]["message"], said, "N1, N2 and card, What it says")
        self.assertEqual(found[0]["fix"], FIX, "N2 and card, What it says")
        return said


class Named(Branch):
    @unittest.skipIf(os.name == "nt" or SH is None, "git starts the hooks with a shell")
    @unittest.expectedFailure
    def test_the_commit_is_named_with_the_settings_that_init_writes(self):
        home = Path(tempfile.mkdtemp(prefix="clerk-575-")).resolve()
        self.addCleanup(shutil.rmtree, home, ignore_errors=True)
        tool = home / ".local/bin/clerk"
        tool.parent.mkdir(parents=True)
        tool.write_text(f'#!/bin/sh\nexec "{sys.executable}" -m clerk_of_works "$@"\n')
        tool.chmod(0o755)
        env = clean_env() | {"HOME": str(home)}
        env["PATH"] = f"{tool.parent}{os.pathsep}{env['PATH']}"
        local = {k: v for k, v in env.items() if k != "CI"}
        at, remote = home / "project", home / "remote.git"
        at.mkdir()

        def git(*command: str) -> str:
            code, out, err = run(at, local, "git", *command)
            self.assertEqual(code, 0, out + err)
            return out + err

        git("init", "-q", "--bare", "-b", "main", str(remote))
        git("init", "-q", "-b", "main")
        git("remote", "add", "origin", str(remote))
        run(at, local, "clerk", "init", "--agents", "claude", "--ci", "github")
        written = tomllib.loads((at / CONFIG).read_text(encoding="utf-8"))
        level = written.get("provenance", {}).get("require_checked")
        self.assertEqual(level, "notice", "card, The value: init writes it into a new config")
        git("add", "-A")
        git("commit", "-q", "-m", "Add Clerk of Works")
        git("push", "-q", "-u", "origin", "main")
        git("checkout", "-q", "-b", "feature")
        for name in ("seen", "unseen"):
            (at / f"{name}.md").write_text(f"# {name}\n")
            git("add", f"{name}.md")
            git("commit", "-q", "-m", name, *(["--no-verify"] if name == "unseen" else []))
        seen, unseen = (git("rev-parse", name).strip()[:10] for name in ("HEAD~1", "HEAD"))
        pushed = git("push", "-u", "origin", "feature")
        code, out, _ = run(at, env, "clerk", "check", "--base", "origin/main")
        self.assertEqual(code, 0, out)
        for where, said in (("CI", out), ("the push", pushed)):
            line = "".join(x for x in said.splitlines() if RULE in x)
            self.assertIn(f"[notice] {RULE}", line, f"card, Outcome: named by {where}")
            self.assertIn(unseen, line, f"card, Outcome: named by {where}")
            self.assertNotIn(seen, line, "card, What it says: a commit with the line is not named")

    @unittest.expectedFailure
    def test_one_notice_names_every_commit_and_no_level_fails_it(self):
        repo = self.project()
        commits = [self.commit(repo, f"page{n}") for n in range(40)]
        self.commit(repo, "typed", f"Say more\n\n{MARK}")
        self.one_notice(repo, *commits)
        for more in (["--strict"], *(["--format", f] for f in ("sarif", "codequality", "junit"))):
            with self.subTest(more):
                code, out, _ = self.check(repo, *more)
                self.assertEqual(code, 0, "card, What it says: a notice fails nothing")
                self.assertIn(commits[0], out, "card, What it says: in every format")

    @unittest.expectedFailure
    def test_a_branch_cannot_silence_it_and_the_value_is_known(self):
        repo = self.project()
        repo.stage(CONFIG, '[provenance]\nrequire_checked = "off"\n')
        self.one_notice(repo, self.commit(repo, "page"))
        plain = self.project()
        self.commit(plain, "typed", f"Say more\n\n{MARK}")
        self.assertEqual(self.found(plain), (0, [], ""), "N1: nothing is said of a typed line")
        self.one_notice(plain, self.commit(plain, "page"))
        _, out, err = self.check(plain)
        self.assertNotIn("require_checked", out + err, "card, The value: `notice` is one")

    @unittest.expectedFailure
    def test_doctor_tells_a_project_whose_config_lacks_it(self):
        off = STRICT + '[provenance]\nrequire_checked = "off"\n'
        cases = [(STRICT, True), (off, True), (NOTICE, False), ("", False), ("[checks\n", False)]
        cases += [(NOTICE.replace("notice", level), False) for level in ("warn", "block")]  # N3
        for config, told in cases:
            with self.subTest(config):
                repo = self.project(config)
                if not config:
                    (repo.root / CONFIG).unlink()  # another line says to run `clerk init`
                clerk = (sys.executable, "-m", "clerk_of_works")
                said = run(repo.root, clean_env(), *clerk, "doctor")[1].splitlines()
                lines = [x for x in said if x.startswith("info commits made without Clerk's hooks")]
                self.assertEqual(len(lines), int(told), "card, Doctor")
                if told:
                    self.assertIn('`require_checked = "notice"`', lines[0], "card, Doctor")
                    self.assertIn("a person sets", lines[0], "card, Doctor: no agent edits it")
                    self.assertIn(
                        "after everyone and the pipeline upgrade", lines[0], "card, Doctor"
                    )


class NeverSaid(Branch):
    @unittest.expectedFailure
    def test_n2_a_website_commit_is_no_skipped_hook(self):
        repo = self.project()
        web = self.commit(repo, "web", mail=WEB)
        code, found, note = self.found(repo)
        self.assertEqual((code, found), (0, []), "N2: a website's commit is no finding")
        self.assertIn(f"{web} (platform committer", note, "N2: it is in the note, with the reason")
        # Another host gives such a commit the person's own address, so the words allow for it.
        self.one_notice(repo, self.commit(repo, "elsewhere"))
        env = clean_env()
        run(repo.root, env, "git", "commit", "-q", "--allow-empty", "-m", "Accept")
        empty = repo.git("rev-parse", "HEAD").strip()[:10]
        _, found, note = self.found(repo)
        self.assertNotIn(
            empty, found[0]["message"], "N2: a commit with no files had no check to skip"
        )
        self.assertIn(f"{empty} (changes no files)", note, "N2: it is in the note")

    def test_n1_a_typed_line_is_believed_and_never_praised(self):
        repo = self.project(STRICT + '[provenance]\nrequire_checked = "warn"\n')
        typed = self.commit(repo, "typed", f"Say more\n\n{MARK}")
        code, out, err = self.check(repo)
        self.assertEqual(code, 0, out)
        for word in (typed, "Clerk-Checked", RULE, "proof", "verified"):
            self.assertNotIn(word, out + err, "N1: nothing is said of a line that is there")

    def test_n3_a_written_setting_gives_the_result_it_gave(self):
        for written, level, code in (
            ("warn", "warn", 1),
            ("block", "block", 1),
            ("wran", "warn", 1),
        ):
            with self.subTest(written):
                repo = self.project(f'{STRICT}[provenance]\nrequire_checked = "{written}"\n')
                commits = [self.commit(repo, name) for name in ("one", "two")]
                web = self.commit(repo, "web", mail=WEB)
                got, found, note = self.found(repo)
                self.assertEqual(got, code, "N3: it fails as it did")
                self.assertEqual([f["severity"] for f in found], [level] * 2, "N3: one for each")
                for commit, finding in zip(reversed(commits), found, strict=True):
                    start = f"commit {commit} has no Clerk-Checked line, so the clerk's commit hook"
                    self.assertEqual(finding["message"], f"{start} did not check it", "N3")
                self.assertIn(f"{web} (platform committer", note, "N3: the note stays")

    def test_n3_off_and_no_setting_stay_silent(self):
        for config in (f'{STRICT}[provenance]\nrequire_checked = "off"\n', STRICT):
            with self.subTest(config):
                repo = self.project(config)
                self.commit(repo, "page")
                self.commit(repo, "web", mail=WEB)
                self.assertEqual(self.found(repo), (0, [], ""), "N3: as it was")
                clerk = (sys.executable, "-m", "clerk_of_works")
                run(repo.root, clean_env(), *clerk, "init", "--agents", "claude")
                kept = (repo.root / CONFIG).read_text(encoding="utf-8")
                self.assertEqual(kept, config, "N3: init changes no config that is there")


class Pages(unittest.TestCase):
    @unittest.expectedFailure
    def test_the_pages_say_what_it_shows_and_what_not(self):
        def page(name: str) -> str:
            return " ".join((HERE / name).read_text(encoding="utf-8").split())

        checks = page("docs/reference/checks.md")
        row = re.search(r"\| `unchecked-commit` +\| (\S+) +\| (.*?) \| `", checks)
        self.assertIsNotNone(row, "card, The pages: the rule's row")
        self.assertEqual(row[1], "off", "card, The pages: the default of a config without it")
        for word in ("not proof", "revert", '"notice"', "clerk init"):
            self.assertIn(word, row[2], "card, The pages: checks.md")
        self.assertRegex(
            page("docs/reference/configuration.md"), r'`require_checked` \([^)]*`"notice"`'
        )
        self.assertIn("require_checked", page("docs/how-to/set-up-a-project.md"), "card, The pages")
        env = clean_env()
        said = run(HERE, env, sys.executable, "-m", "clerk_of_works", "explain", RULE)[1]
        for word in ("revert", "notice", "anyone can type the line"):
            self.assertIn(word, " ".join(said.split()), "card, The pages: clerk explain")


if __name__ == "__main__":
    unittest.main()
