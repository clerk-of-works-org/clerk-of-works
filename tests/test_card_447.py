"""The card for issue #447 (work/447/card.md), as tests. The marked ones fail today, because Clerk
says nothing about the settings of Claude Code's own sandbox. The marks come off in the pull request
that builds it. The one without a mark must go on passing.

Clerk runs in a process of its own, with a made-up home folder, in a throwaway repository. No test
starts Claude Code or its sandbox, so none shows that a write is refused: a person tries that."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tests.helpers import TempRepo

ROOT = Path(__file__).resolve().parents[1]
LOCAL = ".claude/settings.local.json"
FLAG = "--refuse-writes"
OFFER = f"clerk init {FLAG}"
# The fixed words on the card. A test reads no others.
NOT_WRITTEN, NOT_REFUSED = "nothing was written", "nothing is refused"
UNSEEN, GONE = "clerk has not seen a write refused", "is listed but gone"
TRACKED, ONLY_A_PERSON = "git now tracks", "only a person can run"
NO_GIT, SWITCH = "a deleted .git is not refused", "/sandbox"
LABEL = "Claude Code settings to refuse writes"
PAGE = "docs/explanation/runtime-guards.md"
HEADING = "## What an agent's own tool can refuse"

posix_only = unittest.skipIf(os.name == "nt", "Claude Code's sandbox does not run on Windows")
until_built = unittest.expectedFailure


def sandbox(on: bool | None = None, *denied: str) -> str:
    inner = {} if on is None else {"enabled": on}
    return json.dumps({"sandbox": {**inner, "filesystem": {"denyWrite": list(denied)}}})


class Card447(unittest.TestCase):
    def setUp(self) -> None:
        opened = TempRepo()
        self.repo = opened.__enter__()
        self.addCleanup(opened.__exit__, None, None, None)
        self.home = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.home, True)
        self.bin = self.home / "bin"
        self.bin.mkdir()
        for tool in ("git", "sh", "cat"):
            os.symlink(str(shutil.which(tool)), self.bin / tool)
        self.have("bwrap", "socat")

    def have(self, *tools: str) -> None:
        for tool in ("bwrap", "socat"):
            (self.bin / tool).unlink(missing_ok=True)
        for tool in tools:
            (self.bin / tool).write_text("#!/bin/sh\nexit 0\n")
            (self.bin / tool).chmod(0o755)

    def clerk(self, *args: str, **more: str) -> tuple[int, str]:
        env = {
            **more,
            "HOME": str(self.home),
            "PATH": str(self.bin),
            "PYTHONPATH": str(ROOT / "src"),
            "CLERK_NO_UPDATE_CHECK": "1",
        }
        run = subprocess.run(
            [sys.executable, "-P", "-m", "clerk_of_works", *args],
            cwd=self.repo.root,
            env=env,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=60,
        )
        return run.returncode, run.stdout + run.stderr

    def set_up(self) -> None:
        """A project with Clerk committed in it, and one `.env` that git ignores."""
        for _ in range(2):  # the second run adds Clerk's section to the AGENTS.md of the first
            code, said = self.clerk("init", "--agents", "claude")
            self.assertEqual(code, 0, said)
        self.commit()
        self.repo.write(".env", "A=1\n")

    def commit(self) -> None:
        self.repo.git("add", "-A")
        self.repo.git("-c", "core.hooksPath=/dev/null", "commit", "-qm", "made up")

    def local(self) -> Path:
        return self.repo.root / LOCAL

    def denied(self) -> list[str]:
        self.assertTrue(self.local().exists(), f"`{OFFER}` lists the files in {LOCAL}")
        return json.loads(self.local().read_text())["sandbox"]["filesystem"]["denyWrite"]

    def everything(self) -> dict[str, bytes]:
        """Every file here, but for the lists that git itself rewrites."""
        root = self.repo.root
        found = (p for p in root.rglob("*") if p.is_file() and not p.is_symlink())
        return {p.relative_to(root).as_posix(): p.read_bytes() for p in found if p.name != "index"}

    def changed(self, before: dict[str, bytes]) -> set[str]:
        after = self.everything()
        return {p for p in before.keys() | after.keys() if before.get(p) != after.get(p)}

    def doctor(self) -> list[str]:
        return [ln for ln in self.clerk("doctor")[1].splitlines() if LABEL in ln or NO_GIT in ln]

    # --- the offer, and the yes ---------------------------------------------------------------

    @posix_only
    @until_built
    def test_init_offers_and_writes_none_of_it(self) -> None:
        self.set_up()
        before = self.everything()
        said = self.clerk("init", "--agents", "claude")[1]
        self.assertIn(OFFER, said, "The offer: `clerk init` names the command")
        self.assertIn(".env", said, "The offer: it names the files")
        self.assertEqual(self.changed(before), set(), "N3: nothing is written without a yes")
        (self.repo.root / ".env").unlink()
        self.assertNotIn(OFFER, self.clerk("init", "--agents", "claude")[1], "nothing to offer")

    @posix_only
    @until_built
    def test_the_yes_lists_the_file_and_turns_nothing_on(self) -> None:
        self.set_up()
        exclude = self.repo.root / ".git/info/exclude"
        exclude.parent.mkdir(exist_ok=True)
        exclude.write_text("private.txt")  # with no line ending
        self.repo.write("private.txt", "x")
        before = self.everything()
        code, said = self.clerk("init", FLAG, "--dry-run")
        self.assertEqual(code, 0, f"The yes: `{OFFER} --dry-run` works: {said}")
        self.assertEqual(self.changed(before), set(), "a dry run writes nothing")
        code, said = self.clerk("init", FLAG)
        self.assertEqual(code, 0, said)
        self.assertEqual(self.denied(), ["./.env"])
        self.assertEqual(
            json.loads(self.local().read_text()),
            {"sandbox": {"filesystem": {"denyWrite": ["./.env"]}}},
            "N2: the sandbox itself is not turned on",
        )
        wrote = self.changed(before)
        self.assertLessEqual(wrote, {LOCAL, ".git/info/exclude"}, "it writes nothing else")
        self.assertEqual(self.repo.git("status", "--porcelain"), "", "git does not offer the file")
        self.assertIn(SWITCH, said, "it says that a person turns the sandbox on")
        self.assertIn(NOT_REFUSED, said, "N1: the list alone refuses nothing")
        self.assertIn(NO_GIT, said, "N1: it says what is not covered")

    @posix_only
    @until_built
    def test_only_a_person_can_say_yes(self) -> None:
        self.set_up()
        before = self.everything()
        agent = {"CLAUDE_CODE_CHILD_SESSION": "1"}
        code, said = self.clerk("init", FLAG, "--dry-run", **agent)
        self.assertEqual(code, 0, f"The yes: an agent may look: {said}")
        code, said = self.clerk("init", FLAG, **agent)
        self.assertIn(ONLY_A_PERSON, said, "N3: an agent cannot say yes")
        self.assertEqual(code, 2)
        code, said = self.clerk("init", FLAG, "--ci", "github")
        self.assertIn(NOT_WRITTEN, said, "it does only this, so no other flag goes with it")
        self.assertEqual(code, 2)
        self.assertEqual(self.changed(before), set(), "N3")

    @posix_only
    @until_built
    def test_settings_that_were_there_are_kept(self) -> None:
        self.set_up()
        mine = {
            "permissions": {"deny": ["Bash(rm *)"], "allow": ["Bash(ls *)"]},
            "note": "caf\u00e9",
            "sandbox": {
                "enabled": True,
                "allowUnsandboxedCommands": False,
                "filesystem": {"denyWrite": ["/etc", "./b"], "allowWrite": ["/srv/x"]},
            },
        }
        self.repo.write(LOCAL, json.dumps(mine))
        code, said = self.clerk("init", FLAG)
        self.assertEqual(code, 0, f"The yes: `{OFFER}` works: {said}")
        mine["sandbox"]["filesystem"]["denyWrite"] = ["/etc", "./b", "./.env"]
        self.assertEqual(json.loads(self.local().read_text()), mine, "N3: all of it is kept")
        first = self.local().read_bytes()
        self.clerk("init", FLAG)
        self.assertEqual(self.local().read_bytes(), first, "a second run changes no byte")
        self.repo.write(LOCAL, sandbox(None, ".env"))
        self.clerk("init", FLAG)
        self.assertEqual(self.denied(), [".env"], "a person's own spelling counts")

    @posix_only
    @until_built
    def test_settings_it_cannot_add_to_are_left_alone(self) -> None:
        self.set_up()
        for name, text in {
            "not JSON": '{"sandbox": {} // mine\n}',
            "a list": "[]",
            "sandbox is no section": '{"sandbox": true}',
            "filesystem is no section": '{"sandbox": {"filesystem": []}}',
            "sandbox is null": '{"sandbox": null}',
            "a key that is there twice": '{"env": {"A": "1"}, "env": {}}',
            "half a character": '{"note": "\\ud800"}',
            "denyWrite is no list": '{"sandbox": {"filesystem": {"denyWrite": "/etc"}}}',
        }.items():
            with self.subTest(name):
                self.repo.write(LOCAL, text)
                before = self.everything()
                code, said = self.clerk("init", FLAG)
                self.assertIn(NOT_WRITTEN, said, "N3: it says that nothing was written")
                self.assertNotEqual(code, 0)
                self.assertNotIn("Traceback", said)
                self.assertEqual(self.changed(before), set(), "N3: not one byte changes")
        with self.subTest("not UTF-8"):
            self.local().write_bytes(b'{"note": "caf\xe9"}')
            self.assertIn(NOT_WRITTEN, self.clerk("init", FLAG)[1])
            self.assertEqual(self.local().read_bytes(), b'{"note": "caf\xe9"}', "N3")
        shared = self.repo.root / ".claude/settings.json"
        outside = self.home / "mine.json"
        outside.write_text("{}")
        for target in (shared, outside):
            with self.subTest("a link", to=target.name):
                self.local().unlink()
                self.local().symlink_to(target)
                before_link = target.read_bytes()
                self.assertIn(NOT_WRITTEN, self.clerk("init", FLAG)[1])
                self.assertEqual(target.read_bytes(), before_link, "N3: another file is written")
        with self.subTest("a file that git tracks"):
            self.local().unlink()
            self.repo.write(LOCAL, "{}")
            self.repo.git("add", "-f", LOCAL)
            self.assertIn(NOT_WRITTEN, self.clerk("init", FLAG)[1], "it would reach the team")
            self.assertEqual(self.local().read_text(), "{}")

    @posix_only
    @until_built
    def test_which_files_are_listed(self) -> None:
        self.set_up()
        repo = self.repo
        repo.write(".env.shared", "A=1\n")  # git holds it, so git can bring it back
        with (repo.root / ".gitignore").open("a") as rules:
            rules.write("Jenkinsfile\n.husky/_/\n.venv/\n")
        repo.git("add", "-f", ".env.shared")
        self.commit()
        for path in (
            ".env.local",  # as `.env`
            "Jenkinsfile",  # protected, and git ignores it
            "azure-pipelines.yml",  # protected and new: about to be committed
            ".env.sample",  # an example, not a secret
            ".husky/_/h",  # protected, but an install writes it
            ".venv/bin/clerk",
            ".clerk/local/approvals.json",
            "sub/.env",
        ):
            repo.write(path, "x\n")
        (repo.root / ".env.link").symlink_to(self.home / "elsewhere")
        (self.home / "elsewhere").write_text("x\n")
        (repo.root / ".env.d").mkdir()
        code, said = self.clerk("init", FLAG)
        self.assertEqual(code, 0, f"The yes: `{OFFER}` works: {said}")
        self.assertEqual(
            sorted(self.denied()),
            ["./.env", "./.env.local", "./Jenkinsfile"],
            "N2: only files that are there, that git does not hold, and that no install writes",
        )

        for path in (".env", ".env.local", "Jenkinsfile", LOCAL):
            (repo.root / path).unlink()
        before = self.everything()
        self.assertEqual(self.clerk("init", FLAG)[0], 0)
        self.assertEqual(self.changed(before), set(), "no file is made for an empty list")

    # --- doctor -------------------------------------------------------------------------------

    @posix_only
    @until_built
    def test_doctor_says_what_is_set_and_claims_no_more(self) -> None:
        self.set_up()
        shared, user = ".claude/settings.json", self.home / ".claude/settings.json"
        user.parent.mkdir()
        hooks = (self.repo.root / shared).read_text()

        def say(local: str, project: str = hooks, mine: str = "{}") -> str:
            self.repo.write(LOCAL, local)
            self.repo.write(shared, project)
            user.write_text(mine)
            lines = self.doctor()
            self.assertIn(NO_GIT, "\n".join(lines), "N1: doctor says that .git is not covered")
            return "\n".join(ln for ln in lines if LABEL in ln)

        on, off, env = sandbox(True), sandbox(False), sandbox(None, "./.env")
        with self.subTest("not set"):
            said = say("{}")
            self.assertIn(OFFER, said)
            self.assertNotIn(UNSEEN, said)
            self.assertIn(OFFER, say("{}", mine=sandbox(True, "./.env")), "that is ~/.claude/.env")
        for name, files, is_on in (
            ("in this file", (sandbox(True, "./.env"),), True),
            ("in the project's", (env, on), True),
            ("in the person's", (env, hooks, on), True),
            ("no switch", (env,), False),
            ("the project's says off", (env, off, on), False),
            ("this file says off", (sandbox(False, ".env"), on, on), False),
            ("a file that is not JSON", (env, "{", hooks), False),
            (
                "its limits on files are off",
                (env, on, '{"sandbox": {"filesystem": {"disabled": true}}}'),
                False,
            ),
            ("not true or false", (env.replace('{"f', '{"enabled": "yes", "f'), hooks), False),
        ):
            with self.subTest(name):
                said = say(*files)
                self.assertIn(UNSEEN if is_on else NOT_REFUSED, said, "N1")
                self.assertNotIn(NOT_REFUSED if is_on else UNSEEN, said, "N1")
                self.assertIn(".env", said)
                self.assertTrue(said.startswith("ok" if is_on else "warn"), said)
        with self.subTest("one of two"):
            self.repo.write(".env.local", "B=1\n")
            said = say(sandbox(True, "./.env"))
            self.assertIn(OFFER, said, "a file that came later is named")
            (self.repo.root / ".env.local").unlink()
        with self.subTest("git holds it now"):
            self.repo.git("add", "-f", ".env")
            self.assertIn(TRACKED, say(sandbox(True, "./.env")), "N2: a branch switch would fail")
            self.repo.git("rm", "-q", "--cached", ".env")
        with self.subTest("gone"):
            (self.repo.root / ".env").unlink()
            self.assertIn(GONE, say(sandbox(True, "./.env")))

    @unittest.skipUnless(sys.platform == "linux", "only there does it need these programs")
    @until_built
    def test_doctor_on_a_linux_that_cannot_run_it(self) -> None:
        self.set_up()
        self.repo.write(LOCAL, sandbox(True, "./.env"))
        for there, lacks in ((("socat",), "bwrap"), (("bwrap",), "socat")):
            with self.subTest(lacks):
                self.have(*there)
                said = "\n".join(self.doctor())
                self.assertIn(NOT_REFUSED, said, "N1: without them commands run unlimited")
                self.assertIn(lacks, said)
                self.assertNotIn(UNSEEN, said)

    # --- the page, and what stays -------------------------------------------------------------

    @until_built
    def test_the_page_names_every_agent_and_the_limits(self) -> None:
        text = (ROOT / PAGE).read_text(encoding="utf-8")
        self.assertTrue(HEADING in text, f"The page: {PAGE} has no section `{HEADING}`")
        section = " ".join(text.split(HEADING, 1)[1].split("\n## ", 1)[0].split())
        for words in (
            *("Claude Code", "Codex", "Copilot", "Kiro", "Gemini CLI", "Windows"),
            *(OFFER, SWITCH, NO_GIT, "outside the sandbox", "git add -A", "Try it"),
            "not in Claude Code itself",
        ):
            with self.subTest(words):
                self.assertTrue(words in section, "The page: these words are not in the section")
        for agent in ("Codex", "Copilot", "Kiro", "Gemini CLI"):
            with self.subTest(agent):
                self.assertTrue(f"**{agent}** (not tried)" in section, "N1: nobody tried this one")

    @posix_only
    def test_a_plain_init_and_uninstall_leave_the_file_alone(self) -> None:
        self.set_up()
        self.repo.write(LOCAL, sandbox(True, "/etc", "./.env"))
        before = self.local().read_bytes()
        self.clerk("init", "--agents", "claude")
        self.assertEqual(self.local().read_bytes(), before, "N3")
        self.clerk("uninstall")
        self.assertEqual(self.local().read_bytes(), before, "N3: uninstall loosens nothing")


if __name__ == "__main__":
    unittest.main()
