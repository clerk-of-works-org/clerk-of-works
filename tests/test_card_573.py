"""The card for issue #573 (work/573/card.md), as tests. The marked ones fail today, because Clerk
looks for a branch called main, skips the checks before a push without it, and says `ok`. The marks
come off in the pull request that builds it. The two without a mark must go on passing.

Clerk runs in a process of its own, in a throwaway repository with a remote on disk, as a person
starts it. On Windows only the test that reads the pages runs."""

import http.server
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import tomllib
import unittest
from pathlib import Path

from clerk_of_works.setup import pre_commit_yaml_block
from tests.helpers import SH

needs_sh = unittest.skipIf(os.name == "nt" or SH is None, "clerk is started by a shell script")

HERE = Path(__file__).parent.parent
CONFIG, FLOW = ".clerk/config.toml", ".github/workflows/clerk.yml"
UNSET = '# base = "main"'  # how the config that `init` writes shows the default
TODAY = "ok   overlap warning before push and AI commit labels"
SKIPPED = "Checks before a push are skipped"  # the point that `init` ends with
SMELL = 'print("here")\n'  # a warning, which refuses a push of a branch in a new project


class Registry(http.server.BaseHTTPRequestHandler):
    """Knows every package but those called ghost."""

    def log_message(self, *args: object) -> None:
        pass

    def do_GET(self) -> None:
        there = "ghost" not in self.path
        self.send_response(200 if there else 404)
        self.end_headers()
        if there:
            self.wfile.write(b'{"info": {}, "releases": {}, "urls": []}')


class Project(unittest.TestCase):
    """A place for repositories, and a `clerk` that runs this source."""

    def setUp(self) -> None:
        self.home = Path(tempfile.mkdtemp(prefix="clerk-573-")).resolve()
        self.addCleanup(shutil.rmtree, self.home, ignore_errors=True)
        self.tool = self.home / ".local/bin/clerk"
        self.tool.parent.mkdir(parents=True)
        source = f'PYTHONPATH="{HERE / "src"}" exec "{sys.executable}" -m clerk_of_works "$@"'
        self.tool.write_text(f"#!/bin/sh\n{source}\n")
        self.tool.chmod(0o755)
        agents = ("CLAUDE", "CLERK", "GIT_", "VIRTUAL_ENV", "AI_AGENT", "MISE_", "CODEX", "COPILOT")
        ours = ("CI", "TF_BUILD", "JENKINS_URL", "TEAMCITY_VERSION", "GITHUB_ACTIONS")
        ours += ("CURSOR_AGENT", "GEMINI_CLI", "VSCODE_AGENT", "AGENT_CONTEXT_OUT")
        kept = {k: v for k, v in os.environ.items() if not k.startswith(agents) and k not in ours}
        self.env = kept | {"PATH": f"{self.tool.parent}{os.pathsep}{kept['PATH']}"}
        self.env |= {"HOME": str(self.home), "CLERK_NO_UPDATE_CHECK": "1", "PYTHONUTF8": "1"}
        self.env |= {"GIT_CONFIG_NOSYSTEM": "1", "NO_PROXY": "127.0.0.1"}
        nowhere, here = "http://127.0.0.1:9", "127.0.0.1"  # no test asks a real registry
        self.env |= {"HTTPS_PROXY": nowhere, "https_proxy": nowhere, "no_proxy": here}
        for who in ("AUTHOR", "COMMITTER"):
            self.env |= {f"GIT_{who}_NAME": "Pat", f"GIT_{who}_EMAIL": "pat@example.org"}

    def run_it(self, at: Path, *command: str) -> tuple[int, str]:
        done = subprocess.run(
            command,
            cwd=at,
            env=self.env,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=60,
        )
        return done.returncode, done.stdout + done.stderr

    def git(self, at: Path, *args: str) -> str:
        code, said = self.run_it(at, "git", *args)
        self.assertEqual(code, 0, said)
        return said

    def clerk(self, at: Path, *args: str) -> str:
        return self.run_it(at, str(self.tool), *args)[1]

    def init(self, at: Path, *more: str) -> str:
        return self.clerk(at, "init", "--agents", "claude", *more)

    def commit(self, at: Path, name: str, text: str = "fine\n") -> None:
        (at / name).write_text(text)
        self.git(at, "add", "-A")
        self.git(at, "commit", "-q", "-m", name)

    def remote(self, branch: str, *others: str) -> Path:
        """A remote whose main branch is ``branch``, with one commit, also on ``others``."""
        where = Path(tempfile.mkdtemp(dir=self.home)) / "remote.git"
        self.git(self.home, "init", "-q", "--bare", "-b", branch, str(where))
        first = where.parent / "first"
        self.git(self.home, "clone", "-q", str(where), str(first))
        self.git(first, "checkout", "-q", "-B", branch)
        self.commit(first, "zero.txt")
        self.commit(first, "first.txt")
        refs = [f"{branch}:refs/heads/{name}" for name in (branch, *others)]
        self.git(first, "push", "-q", "origin", *refs)
        return where

    def clone(self, remote: Path, *options: str) -> Path:
        at = Path(tempfile.mkdtemp(dir=self.home)) / "clone"
        self.git(self.home, "clone", "-q", *options, remote.as_uri(), str(at))
        return at

    def local(self, branch: str) -> Path:
        """A project on ``branch`` with one commit and no remote."""
        at = Path(tempfile.mkdtemp(dir=self.home))
        self.git(at, "init", "-q", "-b", branch)
        self.commit(at, "first.txt")
        return at

    def before(self, at: Path) -> None:
        """Set ``at`` up as Clerk did before this card: its config names no base."""
        self.init(at)
        path = at / CONFIG
        path.write_text(re.sub('^base = ".*"$', UNSET, path.read_text(), flags=re.M))
        self.assertIn(UNSET, path.read_text())

    def base(self, at: Path) -> str | None:
        return tomllib.loads((at / CONFIG).read_text())["team"].get("base")

    def says_skipped(self, at: Path, advice: str, card: str) -> None:
        """`clerk doctor` says so in one line that is not `ok`, with ``advice``."""
        said = self.clerk(at, "doctor")
        self.assertNotIn(TODAY, said, f"{card}: it says ok for checks that are skipped")
        lines = [ln for ln in said.splitlines() if "before a push" in ln]
        self.assertEqual(len(lines), 1, f"{card}: one line on it\n{said}")
        self.assertTrue(lines[0].startswith("fix  "), f"{card}: {lines[0]}")
        self.assertIn("skip", lines[0], card)
        self.assertIn(advice, lines[0], card)


@needs_sh
class NewProjectTests(Project):
    @unittest.expectedFailure
    def test_a_new_config_names_the_main_branch_as_the_pipeline_does(self):
        card = "card, set-up: a new config names the main branch"
        self.git(self.home, "config", "--global", "init.defaultBranch", "master")
        new = Path(tempfile.mkdtemp(dir=self.home))
        for what, at, branch, more in (
            ("no repository yet", new, "master", ["--init-git"]),
            ("no remote", self.local("master"), "master", []),
            ("the remote's note", self.clone(self.remote("develop")), "develop", []),
            ("a slash", self.clone(self.remote("release/1.0")), "release/1.0", []),
        ):
            with self.subTest(what):
                self.init(at, "--ci", "github", *more)
                self.assertEqual(self.base(at), branch, card)
                self.assertIn(f'branches: ["{branch}"]', (at / FLOW).read_text(), card)
        with self.subTest("without a pipeline"):
            at = self.clone(self.remote("trunk"))
            self.init(at)
            self.assertEqual(self.base(at), "trunk", card)

    @unittest.expectedFailure
    def test_a_push_from_a_new_project_is_judged(self):
        for branch in ("master", "release/1.0"):
            with self.subTest(branch):
                at = self.clone(self.remote(branch))
                self.init(at)
                self.commit(at, "second.txt")
                self.git(at, "push", "-q", "origin", branch)
                self.git(at, "switch", "-q", "-c", "feat")
                self.commit(at, "a.py", SMELL)
                code, said = self.run_it(at, "git", "push", "origin", "feat")
                self.assertNotIn("skipped", said, "card, set-up: the checks before a push run")
                self.assertNotEqual(code, 0, f"card, set-up: a warning refuses the push\n{said}")
                self.assertIn("debug-statements", said)
                self.assertIn(TODAY, self.clerk(at, "doctor"), "card, doctor: ok when they run")

    def test_a_guess_is_never_written_and_a_config_that_is_there_never_changed(self):
        two = self.local("trunk")
        self.git(two, "switch", "-q", "-c", "feature")
        unnoted = self.clone(self.remote("trunk"))
        self.git(unnoted, "remote", "set-head", "origin", "--delete")
        for what, at in (("two branches", two), ("a remote with no note", unnoted)):
            with self.subTest(what):
                self.init(at, "--ci", "github")
                self.assertIsNone(self.base(at), "card, N1: a guess")
        renamed = self.clone(self.remote("master", "main"), "-b", "main")  # git still notes master
        with self.subTest("main is there, whatever git notes"):
            self.init(renamed)
            self.assertIsNone(self.base(renamed), "card, N3: main is there")
        with self.subTest("a config that is there"):
            at = self.clone(self.remote("master"))
            self.before(at)
            was = (at / CONFIG).read_bytes()
            self.init(at)
            self.assertEqual((at / CONFIG).read_bytes(), was, "card, N1: init changed it")


@needs_sh
class DoctorTests(Project):
    @unittest.expectedFailure
    def test_doctor_never_says_ok_for_checks_that_are_skipped(self):
        noted = self.clone(self.remote("master"))
        unnoted = self.clone(self.remote("master"))
        self.git(unnoted, "remote", "set-head", "origin", "--delete")
        gone = self.clone(self.remote("master"))
        for at in (noted, unnoted, gone):
            self.before(at)
        path = gone / CONFIG
        path.write_text(path.read_text().replace(UNSET, 'base = "old"'))
        framework = self.clone(self.remote("master"))
        block = "".join(f"  {ln}\n" for ln in pre_commit_yaml_block().splitlines())
        (framework / ".pre-commit-config.yaml").write_text(f"repos:\n{block}")
        self.before(framework)
        for what, at, advice in (
            ("git knows the branch", noted, 'set `base = "master"`'),
            ("git does not know it", unnoted, "set `base` to your main branch"),
            ("the config names one that is gone", gone, 'set `base = "master"`'),
            ("the pre-commit tool", framework, 'set `base = "master"`'),
        ):
            with self.subTest(what):
                self.says_skipped(at, advice, "card, doctor (N2)")
        with self.subTest("a branch with no commit yet"):
            self.git(gone, "switch", "-q", "--orphan", "fresh")
            self.before(gone)
            self.says_skipped(gone, 'set `base = "master"`', "card, doctor (N2)")
        with self.subTest("a name that a shell would run"):
            odd = self.clone(self.remote("a$(x)"))
            self.before(odd)
            self.says_skipped(odd, "set `base` to your main branch", "card, message")
            self.assertNotIn("$(", self.clerk(odd, "deps"), "card, message: only plain names")
        with self.subTest("small point 5"):
            first = self.clerk(noted, "doctor").splitlines()[0]
            self.assertEqual(first, "info set-up: no CI found", "card, small point 5")
        with self.subTest("init says it too"):
            end = self.init(unnoted).partition("\nNot protected yet:\n")[2]
            self.assertIn(f"  - {SKIPPED}: ", end, "card, doctor: init ends with the same point")

    @unittest.expectedFailure
    def test_a_clone_without_main_is_told_how_to_fetch_it(self):
        remote = self.remote("main", "feat")
        at = self.clone(remote, "--single-branch", "-b", "feat")
        self.git(at, "remote", "set-head", "origin", "--delete")
        self.before(at)
        fetch = "git fetch origin main:refs/remotes/origin/main"
        self.says_skipped(at, f"`{fetch}`", "card, doctor: a clone of one branch")
        self.git(at, *fetch.split()[1:])
        self.assertIn(TODAY, self.clerk(at, "doctor"), "card, doctor: its advice works")
        with self.subTest("a shallow clone"):
            at = self.clone(remote, "--depth", "1", "-b", "feat")
            self.git(at, "remote", "set-head", "origin", "--delete")
            self.before(at)
            self.says_skipped(at, f"`git fetch --unshallow origin && {fetch}`", "card, message")
            self.git(at, "fetch", "-q", "--unshallow", "origin")
            self.git(at, *fetch.split()[1:])
            self.commit(at, "b.txt")
            self.git(at, "push", "-q", "origin", "HEAD:feat2")

    def test_a_project_on_main_sees_no_change(self):
        self.git(self.home, "config", "--global", "init.defaultBranch", "main")
        new = Path(tempfile.mkdtemp(dir=self.home))
        cloned = self.clone(self.remote("main"))
        for what, at, more in (("new", new, ["--init-git"]), ("cloned", cloned, [])):
            with self.subTest(what):
                said = self.init(at, "--ci", "github", *more)
                self.assertNotIn("before a push are", said, "card, N3")
                lines = (at / CONFIG).read_text().splitlines()
                self.assertIn(UNSET, lines, "card, N3: the config is as today")
                self.assertIsNone(self.base(at), "card, N3")
                self.assertIn("branches: [main]", (at / FLOW).read_text(), "card, N3")
                doctor = self.clerk(at, "doctor")
                self.assertIn(TODAY, doctor.splitlines(), "card, N3: doctor is as today")
                self.assertNotIn("before a push", doctor, "card, N3")
        self.commit(cloned, "second.txt")
        self.git(cloned, "push", "-q", "origin", "main")
        self.git(cloned, "switch", "-q", "-c", "feat")
        self.commit(cloned, "a.py", SMELL)
        code, said = self.run_it(cloned, "git", "push", "origin", "feat")
        self.assertNotEqual(code, 0, "card, N3: a push is judged as today")
        self.assertNotIn("skipped", said, "card, N3")


@needs_sh
class MessageTests(Project):
    @unittest.expectedFailure
    def test_the_message_says_how_to_put_it_right(self):
        card, start = "card, message", "cannot find base branch"
        at = self.clone(self.remote("master"))
        self.before(at)
        self.git(at, "switch", "-q", "-c", "feat")
        advice = 'set `base = "master"` under `[team]` in .clerk/config.toml'
        for command in ("deps", "scan"):
            with self.subTest(command):
                self.assertIn(f"{start} main: {advice}", self.clerk(at, command), card)
        with self.subTest("a push"):
            self.commit(at, "b.txt")
            self.assertIn(advice, self.git(at, "push", "origin", "feat"), card)
        with self.subTest("a branch that somebody named"):
            said = self.clerk(at, "deps", "--base", "nope")
            self.assertIn(f"{start} nope: ", said, card)
            self.assertIn("git fetch", said, card)
            self.assertNotIn("config.toml", said, f"{card}: the setting is not at fault")
        with self.subTest("the advice works"):
            path = at / CONFIG
            path.write_text(path.read_text().replace(UNSET, 'base = "master"'))
            self.assertNotIn(start, self.clerk(at, "deps"), card)

    @unittest.expectedFailure
    def test_a_name_with_a_slash_is_found_on_the_remote(self):
        remote = self.remote("release/1.0", "feat")
        at = self.clone(remote, "-b", "feat")  # so no local branch is called release/1.0
        self.before(at)
        path = at / CONFIG
        path.write_text(path.read_text().replace(UNSET, 'base = "release/1.0"'))
        said = self.clerk(at, "deps")
        self.assertNotIn("cannot find", said, "card, message: a slash in the name")
        self.assertIn("all found", said)
        for by, name in (  # each is also the name of a branch that somebody pushed to origin
            ("--base", "origin/main"),
            ("--base", "topic/x"),
            ("--base", "upstream/main"),
            ("config", "origin/main"),
            ("config", "upstream/main"),
            ("config", "refs/remotes/origin/main"),
        ):
            with self.subTest("a name that keeps today's lookup", by=by, name=name):
                remote = self.remote("main", "feat")
                other = self.clone(remote, "-b", "feat")
                self.git(other, "remote", "add", "upstream", remote.as_uri())
                self.git(other, "fetch", "-q", "upstream")
                self.git(other, "branch", "-q", "--no-track", "topic/x", "origin/main")
                self.before(other)
                self.commit(other, "requirements.txt", "acme==1.0\n")
                self.git(other, "push", "-q", "--no-verify", "origin", f"HEAD:refs/heads/{name}")
                if by == "config":
                    path = other / CONFIG
                    path.write_text(path.read_text().replace(UNSET, f'base = "{name}"'))
                said = self.clerk(other, "deps", *(["--base", name] if by == "--base" else []))
                # No registry answers here. Judged by the pushed branch, nothing would be new.
                self.assertIn("1 not looked up", said, "card, message (N3): it is not the base")
        with self.subTest("the remote comes first"):  # its own copy is behind, or not its own
            self.commit(at, "a.py", SMELL)
            self.git(at, "push", "-q", "--no-verify", "origin", "feat:release/1.0")
            self.git(at, "branch", "-q", "--no-track", "release/1.0", "HEAD~1")
            self.commit(at, "c.txt")
            code, said = self.run_it(at, "git", "push", "origin", "HEAD:feat3")
            self.assertNotIn("a.py", said, "card, message: judged by an old local copy")
            self.assertEqual(code, 0, said)

    @unittest.expectedFailure
    def test_a_missing_package_is_not_counted_as_found(self):
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Registry)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        at = self.local("main")
        (at / ".clerk").mkdir()
        url = f"http://127.0.0.1:{server.server_port}"
        (at / CONFIG).write_text(f'[deps]\npypi_url = "{url}"\n')
        (at / "requirements.txt").write_text("real==1.0\nghost==1.0\n")
        said = self.clerk(at, "deps", "--worktree")
        self.assertIn("clerk: 1 added packages found on the registry, 1 missing", said, "card, 2")


class PageTests(unittest.TestCase):
    @unittest.expectedFailure
    def test_the_pages_say_what_is_true(self):
        def read(rel: str) -> str:
            return " ".join((HERE / rel).read_text(encoding="utf-8").split())

        flow = read("src/clerk_of_works/templates/github-workflow.yml")
        for what, text, there, not_there in (
            ("1", read("docs/reference/checks.md"), "ci_fail_on", "so CI still passes"),
            ("3", flow, "how-to/work-on-a-restricted-network/", "getting # started guide"),
            ("4", read("docs/tutorials/try-it-in-10-minutes.md"), "`clerk deps", None),
            ("4, home", read("docs/index.md"), "`clerk deps`", None),
        ):
            with self.subTest(what):
                self.assertIn(there, text, f"card, small point {what}")
                if not_there:
                    self.assertNotIn(not_there, text, f"card, small point {what}")
