"""The card for issue #274 (work/274/card.md), as tests. Each marked test fails today; the marks
come off in the pull request that builds it. The two without a mark must go on passing.

`clerk init --ci` writes each pipeline as a user has it. Every script in the file then runs in
order, under its platform's shell, in a throwaway repository. The real `clerk check` runs;
`clerk deps`, `clerk scan`, `pip` and `zizmor` are stand-ins that pass, and their calls are kept.

What none shows: a run on GitHub, GitLab or Azure, or that a platform fills in its values as here.
"""

import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from clerk_of_works import __version__
from tests.helpers import FAKE_AWS_KEY, SH, TempRepo

ROOT = Path(__file__).resolve().parents[1]
BASH = shutil.which("bash")
FILES = {
    "github": ".github/workflows/clerk.yml",
    "gitlab": ".gitlab-ci.yml",
    "azure": "azure-pipelines.yml",
}
ZEROS = "0" * 40
NO_PUSH = ("web", "schedule", "api", "trigger", "pipeline")
GONE = "1234567890" * 4  # a full id that no clone holds
FLOW = ".github/workflows/ours.yml"
CLEAN, KEY = "x = 1\n", f'KEY = "{FAKE_AWS_KEY}"\n'

# The fixed words on the card. The tests read no others.
LAST_ONLY = "only the last commit is checked"
BY_HAND = "clerk check --base <"
AZURE_WARNING = "##vso[task.logissue type=warning]"

GITHUB_VALUE = re.compile(r"\$\{\{\s*([^}]*?)\s*\}\}")
SETTING = re.compile(r"\s*([A-Z][A-Z_]+):\s*(.*)")
STARTS = ("run: |", "- |", "- script: |")
CLERK = f"""\
printf 'clerk' >> "$CALLS"; for a in "$@"; do printf ' %s' "$a" >> "$CALLS"; done
echo >> "$CALLS"
case "$1" in deps | scan) exit 0 ;; esac
if [ -n "$ONLY_CALLS" ]; then exit 0; fi
exec "{Path(sys.executable).as_posix()}" -m clerk_of_works "$@"
"""


def _scripts(text: str) -> list[tuple[str, bool]]:
    """Each script in the pipeline file, in order, and whether it runs after a failure too."""
    lines, found = text.splitlines(), []
    part = ""
    for n, line in enumerate(lines):
        if re.match(r"  \w+:$", line):
            part = line.strip()
        if line.strip() not in STARTS:
            continue
        # `script:` is a key of its list item, so the keys beside it start where it does.
        indent = line.index("script") if "script" in line else len(line) - len(line.lstrip())
        body = [n + 1]
        while body[-1] + 1 < len(lines) and (
            not lines[body[-1] + 1].strip()
            or len(lines[body[-1] + 1]) - len(lines[body[-1] + 1].lstrip()) > indent
        ):
            body.append(body[-1] + 1)
        # The step's own lines: before `run:` on GitHub, after the script on Azure.
        step = "\n".join(lines[max(0, n - 4) : n] + lines[body[-1] + 1 : body[-1] + 5])
        always = "always()" in step or part == "after_script:"
        cut = len(lines[n + 1]) - len(lines[n + 1].lstrip())
        found.append(("\n".join(lines[i][cut:] for i in body), always))
    return found


def _settings(text: str, values: dict[str, str]) -> dict[str, str]:
    """The variables that the file sets, with GitHub's values filled in as GitHub does."""
    env = {}
    for line in text.splitlines():
        if (match := SETTING.fullmatch(line)) and not match[2].startswith("$("):
            value = GITHUB_VALUE.sub(lambda m: values.get(m[1], ""), match[2])
            env[match[1]] = value.split(" #")[0].strip().strip("\"'")
    return env


@unittest.skipIf(SH is None or BASH is None or os.name == "nt", "needs a POSIX shell")
class Card274(unittest.TestCase):
    def setUp(self) -> None:
        self.repo, self.made = TempRepo(), 0
        self.addCleanup(self.repo._tmp.cleanup)
        tools = tempfile.TemporaryDirectory()
        self.addCleanup(tools.cleanup)
        self.tools = Path(tools.name)
        python = f'case "$1" in -c) exit 0 ;; esac\nexec "{sys.executable}" "$@"\n'
        note = 'echo "$(basename "$0") $*" >> "$CALLS"\n'
        for name, body in {"clerk": CLERK, "pip": note, "zizmor": note, "python3": python}.items():
            (self.tools / name).write_text(f"#!/bin/sh\n{body}", encoding="utf-8")
            (self.tools / name).chmod(0o755)

    def clerk(self, *args: str) -> str:
        done = subprocess.run(
            [sys.executable, "-m", "clerk_of_works", *args],
            cwd=self.repo.root, capture_output=True, text=True, stdin=subprocess.DEVNULL,
            env={**os.environ, "PYTHONPATH": str(ROOT / "src"), "CLERK_NO_UPDATE_CHECK": "1"},
        )  # fmt: skip
        return done.stdout + done.stderr

    def written(self, host: str) -> str:
        """The pipeline as `clerk init` writes it, outside the repository's history."""
        path = self.repo.root / FILES[host]
        if not path.exists():
            self.clerk("init", "--ci", host)
        text = path.read_text(encoding="utf-8")
        with (self.repo.root / ".git/info/exclude").open("a") as file:
            file.write("*\n")
        shutil.rmtree(self.repo.root / ".git/hooks", ignore_errors=True)
        return text

    def commits(self, *files: str) -> str:
        """One commit for each text, on what is there. Gives the commit from before them."""
        before = self.repo.git("rev-parse", "HEAD").strip()
        for text in files:
            self.made += 1
            self.repo.stage(f"file{self.made}.py", text)
            self.repo.git("commit", "-q", "-m", f"commit {self.made}")
        return before

    def run_it(self, host: str, before: str = "", source: str = "push", **extra: str):
        """Run the whole pipeline. ``source`` is how it began, in GitLab's words."""
        text, home = self.written(host), self.tools / "home"
        shutil.rmtree(home, ignore_errors=True)
        home.mkdir()
        merge = source == "merge_request_event"
        event = {"merge_request_event": "pull_request", "web": "workflow_dispatch"}
        values = {
            "github.event_name": event.get(source, source),
            "github.base_ref": "main" if merge else "",
            "github.event.before": before,
        }
        env = {k: v for k, v in os.environ.items() if not k.startswith(("CI_", "CLERK_"))}
        env |= {"CI": "true", "HOME": str(home), "CALLS": str(home / "calls"),
                "PYTHONPATH": str(ROOT / "src"), "GITHUB_ENV": str(home / "env"),
                "GITHUB_OUTPUT": str(home / "output"), "GITHUB_STEP_SUMMARY": str(home / "summary"),
                "PATH": f"{self.tools}{os.pathsep}{os.environ['PATH']}"}  # fmt: skip
        env |= _settings(text, values)
        if host == "gitlab":
            env |= {"CI_PIPELINE_SOURCE": source, "CI_COMMIT_BEFORE_SHA": before or ZEROS}
            if merge:
                env["CI_MERGE_REQUEST_TARGET_BRANCH_NAME"] = "main"
        if host == "azure" and merge:
            env["SYSTEM_PULLREQUEST_TARGETBRANCH"] = "refs/heads/main"
        env |= extra
        plain = [BASH, "--noprofile", "--norc"]
        shell = {
            "github": [*plain, "-eo", "pipefail", "-c"],
            "gitlab": [SH, "-ec"],
            "azure": [*plain, "-c"],
        }[host]
        code, said = 0, ""
        scripts = _scripts(text)
        self.assertGreaterEqual(len(scripts), 3, "the test did not find the file's scripts")
        for script, always in scripts:
            if code and not always:
                continue
            self.assertNotIn("${{", script, "a value is pasted into a script")
            script = script.replace("$(Build.ArtifactStagingDirectory)", str(home))
            if (home / "env").exists():
                pairs = (x.partition("=") for x in (home / "env").read_text().splitlines())
                env |= {name: value for name, _, value in pairs}
            done = subprocess.run(
                [*shell, script], cwd=self.repo.root, env=env,
                capture_output=True, text=True, stdin=subprocess.DEVNULL,
            )  # fmt: skip
            said += done.stdout + done.stderr
            code = code or done.returncode
        self.assertNotIn(FAKE_AWS_KEY, said)
        self.calls = (home / "calls").read_text().splitlines()
        return code, said

    def bases(self) -> set[str]:
        """What `clerk check`, `deps`, `scan` and `task summary` were each compared with."""
        found = {}
        for call in self.calls:
            if match := re.match(r"clerk (check|deps|scan|task summary)\b.*--base[ =](\S+)", call):
                found.setdefault(match[1], set()).add(match[2])
        self.assertEqual(set(found), {"check", "deps", "scan", "task summary"}, self.calls)
        return {self.repo.git("rev-parse", b).strip() for part in found.values() for b in part}

    @unittest.expectedFailure
    def test_n2_a_push_is_compared_with_where_it_began(self):
        for host in ("github", "gitlab"):
            before = self.repo.git("rev-parse", "HEAD").strip()
            self.repo.stage(FLOW, "name: ours\n")
            self.commits(CLEAN, CLEAN + "y = 2\n", CLEAN + "z = 3\n")
            with self.subTest(host, key="none"):
                code, said = self.run_it(host, before)
                self.assertEqual(code, 0, said)
                self.assertNotIn(LAST_ONLY, said, "card: the whole push was checked")
                self.assertEqual(self.bases(), {before}, "card: every step uses the same start")
                if host == "github":
                    self.assertIn(f"zizmor {FLOW}", self.calls, "card: the workflow check too")
            for place in range(3):
                files = [CLEAN + f"n = {place}\n"] * 3
                files[place] = KEY
                self.repo.git("reset", "-q", "--hard", before)
                self.commits(*files)
                with self.subTest(host, key=f"in commit {place + 1} of 3"):
                    code, said = self.run_it(host, before)
                    self.assertIn("[block] secrets", said, "N2")
                    self.assertNotEqual(code, 0, "N2")
            self.repo.git("reset", "-q", "--hard", before)

    @unittest.expectedFailure
    def test_n2_a_push_with_no_known_start_never_passes(self):
        self.commits(CLEAN, CLEAN)
        for host in ("github", "gitlab"):
            for before in (ZEROS, GONE, ""):
                with self.subTest(host, before=before):
                    code, said = self.run_it(host, before)
                    self.assertIn("clerk: ", said)
                    self.assertNotIn("[block]", said, "it fails for its own reason only")
                    self.assertIn(LAST_ONLY, said, "N2")
                    self.assertNotEqual(code, 0, "N2: it reads as a pass")
                    self.assertIn(BY_HAND, said, "card: how to check the rest")
                    last = self.repo.git("rev-parse", "HEAD~1").strip()
                    self.assertEqual(self.bases(), {last}, "card: the other steps still run")
        self.commits(KEY)
        for host in ("github", "gitlab"):
            with self.subTest(host, key="in the last commit"):
                self.assertIn("[block] secrets", self.run_it(host, ZEROS)[1])

    @unittest.expectedFailure
    def test_a_run_that_no_push_began_passes_and_says_what_it_checked(self):
        self.commits(CLEAN, CLEAN)
        runs = [
            ("github", "web"),
            ("github", "schedule"),
            *(("gitlab", source) for source in NO_PUSH),
        ]
        for host, source in runs:
            with self.subTest(host, source=source):
                code, said = self.run_it(host, "", source)
                self.assertEqual(code, 0, said)
                self.assertIn(LAST_ONLY, said, "N2")
        for source in ("", "parent_pipeline"):
            with self.subTest("gitlab", source=source):
                self.assertNotEqual(self.run_it("gitlab", "", source)[0], 0, "N2: maybe a push")
        self.commits(KEY)
        for host, source in runs[:3]:
            with self.subTest(host, source=source, key="in the last commit"):
                self.assertNotEqual(self.run_it(host, "", source)[0], 0, "a finding still fails")

    @unittest.expectedFailure
    def test_n2_azure_says_on_the_run_what_it_checked(self):
        self.commits(KEY, CLEAN)
        code, said = self.run_it("azure")
        self.assertEqual(code, 0, said)
        warned = [x for x in said.splitlines() if x.startswith(AZURE_WARNING)]
        self.assertTrue(any(LAST_ONLY in x for x in warned), "N2: the run does not say so")
        self.commits(KEY)
        self.assertNotEqual(self.run_it("azure")[0], 0)

    def test_pull_and_merge_requests_stay_as_they_are(self):
        main = self.repo.git("rev-parse", "main").strip()
        self.repo.git("remote", "add", "origin", str(self.repo.root))
        self.repo.git("fetch", "-q", "origin", "main")
        self.repo.git("checkout", "-q", "-b", "feature")
        for files, passes in (((CLEAN, CLEAN), True), ((KEY, CLEAN), False)):
            self.commits(*files)
            for host in FILES:
                with self.subTest(host, passes=passes):
                    code, said = self.run_it(host, "", "merge_request_event")
                    self.assertEqual(code == 0, passes, said)
                    self.assertNotIn(LAST_ONLY, said)
                    if passes:
                        self.assertEqual(self.bases(), {main})

    @unittest.expectedFailure
    def test_n1_the_pipeline_installs_the_version_that_wrote_it(self):
        self.commits(CLEAN)
        own = "clerk-of-works @ https://mirror.example/clerk.whl"
        for host in FILES:
            with self.subTest(host):
                text = self.written(host)
                self.assertNotRegex(text, r"__[A-Z]+(_[A-Z]+)*__", "a mark was not filled in")
                self.run_it(host, ONLY_CALLS="1")
                self.assertIn(
                    f"pip install --quiet clerk-of-works=={__version__}", self.calls, "N1"
                )
                self.run_it(host, ONLY_CALLS="1", CLERK_PACKAGE=own)
                self.assertIn(
                    f"pip install --quiet {own}", self.calls, "another one in the file still works"
                )
                key = "not a real key"
                ssh_env = {"ONLY_CALLS": "1", "CLERK_SSH_KEY": key}
                self.run_it(host, **ssh_env, CLERK_REPO="git.example/clerk")
                [ssh] = [x for x in self.calls if "git+ssh" in x]
                want = f"git+ssh://git@git.example/clerk.git@v{__version__}"
                self.assertTrue(ssh.endswith(want), f"N1, over SSH: {ssh}")
                self.run_it(host, **ssh_env, CLERK_REF="v0.0.1")
                self.assertTrue(any(x.endswith(".git@v0.0.1") for x in self.calls), "CLERK_REF")

    def test_n1_init_leaves_a_pipeline_that_is_there(self):
        for host, path in FILES.items():
            with self.subTest(host):
                old = self.written(host).replace(__version__, "0.0.1") + "# ours\n"
                self.repo.write(path, old)
                self.clerk("init", "--ci", host)
                self.assertEqual((self.repo.root / path).read_text(encoding="utf-8"), old, "N1")

    @unittest.expectedFailure
    def test_doctor_names_a_pipeline_that_installs_another_version(self):
        def said(package: str, path: str) -> str:
            self.repo.write(path, f"  CLERK_PACKAGE: {package}\n  # clerk check\n")
            out = self.clerk("doctor").splitlines()
            return "\n".join(x for x in out if path in x and "installs" in x)

        for path in (*FILES.values(), ".azure/clerk-pipeline.yml", ".gitlab/clerk.gitlab-ci.yml"):
            with self.subTest(path):
                want = r"^info .*0\.0\.1.*" + re.escape(__version__)
                self.assertRegex(said('"clerk-of-works==0.0.1"', path), want, "card: doctor")
                self.assertRegex(said('"clerk-of-works"', path), "^info .*newest", "card: doctor")
                self.assertEqual(said(f'"clerk-of-works=={__version__}"', path), "")
                self.assertEqual(said('"clerk-of-works>=0.0.1"', path), "", "card: doctor")
                old = said('"clerk-of-works"', path)
                self.assertIn("CLERK_PACKAGE", old, "card: doctor says what to change")
                self.assertNotIn("CLERK_REF", old, "card: this file has no such line")
                both = said('"clerk-of-works==0.0.1"\n  CLERK_REF: "v0.0.1"', path)
                self.assertIn("CLERK_REF", both, "card: doctor names both lines")
                login = "me:" + "hunter" + "2"
                own = f'"clerk-of-works @ https://{login}@mirror.example/clerk.whl"'
                self.assertEqual(said(own, path), "", "your own source is your business")
                self.assertNotIn(login, self.clerk("doctor"))

    @unittest.expectedFailure
    def test_no_page_offers_an_untried_template_unsaid(self):
        offer = re.compile(r"--ci (gitlab|azure|<platform>)|# or gitlab|init --ci`, with your")
        label = re.compile(r"not (yet )?(been )?(yet )?(been )?run\b", re.I)
        pages = [ROOT / "README.md", *sorted((ROOT / "docs").rglob("*.md"))]
        texts = {str(p.relative_to(ROOT)): p.read_text(encoding="utf-8") for p in pages}
        texts["clerk init --help"] = " ".join(self.clerk("init", "--help").split())
        offers = {n: t for n, t in texts.items() if offer.search(t) or n == "clerk init --help"}
        self.assertGreater(len(offers), 5)
        for name, text in offers.items():
            with self.subTest(name):
                near = [x for x in text.splitlines() if re.search("gitlab|azure|platform", x, re.I)]
                self.assertTrue(any(label.search(x) for x in near), "card: it does not say so")

    @unittest.expectedFailure
    def test_n2_a_newer_push_does_not_cancel_the_check_of_an_older_one(self):
        [group] = re.findall(r"^  group: (.*)$", self.written("github"), re.M)
        pull_request = "github.event_name == 'pull_request' && github.ref"
        want = f"clerk-${{{{ {pull_request} || github.run_id }}}}"
        self.assertEqual(group, want, "N2: GitHub cancels the one that waits")


if __name__ == "__main__":
    unittest.main()
