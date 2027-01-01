"""The card for issue #576 (work/576/card.md), as tests. The marked ones fail today, because the
first check that fails keeps the others from running. The marks come off in the pull request that
builds it. The two without a mark must go on passing.

`clerk init --ci` writes each pipeline as a user has it. Every step or script of the file then runs
in order, by its platform's rules for what runs after a failure, under its platform's shell. Where
a test says so the real `clerk` runs, and asks a registry on this machine. Elsewhere `clerk`, `pip`
and `zizmor` are stand-ins that fail when told to. Nothing here runs on Windows, but for the page.

What none shows: a run on GitHub, GitLab or Azure themselves.
"""

import http.server
import itertools
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from typing import NamedTuple

from tests.helpers import SH, TempRepo

ROOT = Path(__file__).resolve().parents[1]
PAGE = ROOT / "docs/how-to/show-findings-in-ci.md"
BASH = shutil.which("bash")
FILES = {
    "github": ".github/workflows/clerk.yml",
    "gitlab": ".gitlab-ci.yml",
    "azure": "azure-pipelines.yml",
}
# What each host runs, as the stand-ins note it down.
CHECKS = ("clerk check", "clerk deps", "clerk scan")
RUNS = {"github": (*CHECKS, "zizmor"), "gitlab": CHECKS, "azure": CHECKS}
CHECK_STEPS = ("Check changes", "Package lookup", "Security scan", "Workflow security")

# The fixed words on the card. The tests read no others.
ANYWAY = "if: ${{ !cancelled() }}"
LAST_LINE = "clerk: failed, or could not run: "
PUSH = "the earlier commits of this push"
STAYS = "Leave what follows `clerk scan` as it is"
OLDER = "Clerk 0.11.0 and older"
LINTER = "If you switched on your linter there, keep its line in the block"
HEADING = "## Let every check run in a pipeline you already have"
# Each would let a job pass although something in it failed.
# How a GitLab pipeline from Clerk 0.11.0 ends, below the lines that the page replaces.
OLD_END = 'if [ -n "$push_unknown" ]; then\n  echo "clerk: this push fails"\n  exit 1\nfi\n'
FORGIVES = ("continue-on-error", "continueOnError", "allow_failure")

CLERK = f"""\
echo "clerk $1" >> "$CALLS"
case " $FAIL " in *" clerk-$1 "*) echo "no: clerk $1"; exit 1 ;; esac
case "$REAL" in *"$1"*) exec "{Path(sys.executable).as_posix()}" -m clerk_of_works "$@" ;; esac
"""
PIP = 'case "$*" in *" $FAIL_PIP"*) [ -z "$FAIL_PIP" ] || { echo "no: pip"; exit 1; } ;; esac\n'
NOTES = 'echo "${0##*/}" >> "$CALLS"\ncase " $FAIL " in *" ${0##*/} "*) exit 1 ;; esac\n'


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


class Step(NamedTuple):
    name: str
    when: str  # its condition, or nothing
    script: str


class Run(NamedTuple):
    failed: bool
    steps: dict[str, str]  # each step: passed, failed or skipped
    said: str
    calls: list[str]


def _block(lines: list[str], at: int) -> str:
    """The script below line ``at``, which ends in `|`, without its indentation."""
    cut = len(lines[at + 1]) - len(lines[at + 1].lstrip())
    body = itertools.takewhile(lambda x: not x.strip() or x[:cut].isspace(), lines[at + 1 :])
    return "\n".join(x[cut:] for x in body)


def _steps(host: str, text: str) -> list[Step]:
    """Each step that runs a script. On GitLab, which has none, each part of the job."""
    if host == "gitlab":
        parts = re.split(r"(?m)^  (?=\w+:)", text)
        found = {p.split(":")[0]: p.splitlines() for p in parts if p.split(":")[0].endswith("ript")}
        return [Step(name, "", _block(lines, 1)) for name, lines in found.items()]
    indent = "      " if host == "github" else "  "
    found = []
    for part in re.split(rf"(?m)^{indent}- ", text.partition(f"\n{indent[2:]}steps:")[2]):
        lines = part.splitlines()
        at = next((n for n, x in enumerate(lines) if x.strip() in ("run: |", "script: |")), None)
        if at is None:
            one = re.search(r"(?m)^ *run: (.+)$", part)
            script = one[1] if one else ""
        else:
            script = _block(lines, at)
        if script:
            name = re.search(r"(?m)^ *(?:name|displayName): (.+)$", part)
            when = re.search(r"(?m)^ *(if: .+|condition: .+)$", part)
            found.append(Step(name[1] if name else "", when[1] if when else "", script))
    return found


def _marked_off(host: str, text: str) -> str:
    """The pipeline once a person has switched on the linter that it offers."""
    lines, command = text.splitlines(), "your lint command"
    [at] = [n for n, x in enumerate(lines) if command in x]
    first = next(n for n in range(at, 0, -1) if "- name:" in lines[n]) if host == "github" else at
    for n in range(first, at + 1):
        lines[n] = lines[n].replace("# ", "", 1)
    return "\n".join(lines).replace(command, "ourlint --all") + "\n"


@unittest.skipIf(SH is None or BASH is None or os.name == "nt", "needs a POSIX shell")
class PipelineTests(unittest.TestCase):
    def setUp(self) -> None:
        home = tempfile.TemporaryDirectory()
        self.addCleanup(home.cleanup)
        self.home = Path(home.name)
        (self.home / "bin").mkdir()
        python = f'case "$1" in -c) exit 0 ;; esac\nexec "{sys.executable}" "$@"\n'
        tools = {"clerk": CLERK, "pip": PIP, "zizmor": NOTES, "ourlint": NOTES, "python3": python}
        for name, body in tools.items():
            (self.home / "bin" / name).write_text(f"#!/bin/sh\n{body}", encoding="utf-8")
            (self.home / "bin" / name).chmod(0o755)

    def project(self, files: dict[str, str], config: str = "") -> Path:
        """A branch that adds ``files`` and a workflow, in a project with this config."""
        repo = TempRepo()
        self.addCleanup(repo.__exit__)
        repo.stage(".clerk/config.toml", config or '[checks]\nci_fail_on = "warn"\n')
        repo.git("commit", "-q", "-m", "config")
        repo.git("remote", "add", "origin", str(repo.root))
        repo.git("fetch", "-q", "origin", "main")
        repo.git("checkout", "-q", "-b", "feature")
        for path, text in {".github/workflows/ours.yml": "name: ours\n", **files}.items():
            repo.stage(path, text)
        repo.git("commit", "-q", "-m", "change")
        return repo.root

    def written(self, host: str) -> str:
        """The pipeline as `clerk init` writes it into a new project."""
        with TempRepo() as repo:
            env = {**os.environ, "PYTHONPATH": str(ROOT / "src"), "CLERK_NO_UPDATE_CHECK": "1"}
            clerk = [sys.executable, "-m", "clerk_of_works", "init", "--ci", host]
            subprocess.run(clerk, cwd=repo.root, env=env, capture_output=True, check=True)
            text = (repo.root / FILES[host]).read_text(encoding="utf-8")
        for word in FORGIVES:
            self.assertNotIn(word, text, "N1: the job could pass although a step failed")
        return text

    def run_it(self, host: str, at: Path, text: str = "", push: bool = False, **told: str) -> Run:
        calls = self.home / "calls"
        calls.write_text("")
        env = {k: v for k, v in os.environ.items() if not k.startswith(("CI", "CLERK_"))}
        env |= {
            "CI": "true", "HOME": str(self.home), "CALLS": str(calls), "FAIL": "", "FAIL_PIP": "",
            "REAL": "", "PYTHONPATH": str(ROOT / "src"), "CLERK_NO_UPDATE_CHECK": "1",
            "CLERK_PACKAGE": "clerk-of-works", "GITHUB_STEP_SUMMARY": str(self.home / "summary"),
            "PATH": f"{self.home / 'bin'}{os.pathsep}{os.environ['PATH']}",
            "EVENT_NAME": "push" if push else "pull_request", "BASE_REF": "" if push else "main",
            "CI_PIPELINE_SOURCE": "push" if push else "merge_request_event",
            "CI_MERGE_REQUEST_TARGET_BRANCH_NAME": "" if push else "main",
            "SYSTEM_PULLREQUEST_TARGETBRANCH": "" if push else "refs/heads/main",
        }  # fmt: skip
        env |= told
        plain = [str(BASH), "--noprofile", "--norc"]
        shells = {
            "github": [*plain, "-eo", "pipefail", "-c"],
            "gitlab": [str(SH), "-ec"],
            "azure": [*plain, "-c"],
        }
        failed, steps, said = False, {}, ""
        for step in _steps(host, text or self.written(host)):
            known = ("", ANYWAY, "if: always()", "condition: always()")
            self.assertIn(step.when, known, "card, The fixed words: the condition of a step")
            if failed and not step.when and step.name != "after_script":
                steps[step.name] = "skipped"
                continue
            script = step.script.replace("$(Build.ArtifactStagingDirectory)", str(self.home))
            done = subprocess.run(
                [*shells[host], script], cwd=at, env=env, stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=120,
            )  # fmt: skip
            said += done.stdout
            steps[step.name] = "failed" if done.returncode else "passed"
            failed = failed or (done.returncode != 0 and step.name != "after_script")
        self.assertGreaterEqual(len(steps), 3, "the test did not find the file's scripts")
        return Run(failed, steps, said, calls.read_text().splitlines())

    def path_without_clerk(self) -> str:
        """The PATH of a machine on which Clerk was never installed: all else is still there."""
        folders = [str(self.home / "bin"), *os.environ["PATH"].split(os.pathsep)]
        for n, folder in enumerate(folders):
            if (Path(folder) / "clerk").exists():
                rest = self.home / f"rest{n}"
                rest.mkdir()
                for tool in Path(folder).iterdir():
                    if tool.name != "clerk":
                        (rest / tool.name).symlink_to(tool)
                folders[n] = str(rest)
        path = os.pathsep.join(folders)
        self.assertIsNone(shutil.which("clerk", path=path))
        return path

    def assert_all_ran(self, host: str, run: Run) -> None:
        for check in RUNS[host]:
            self.assertIn(check, run.calls, f"card, Outcome: {check} did not run")

    @unittest.expectedFailure
    def test_one_run_names_both_findings_of_the_trial(self):
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Registry)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        url = f"http://127.0.0.1:{server.server_port}"
        config = f'[checks]\nci_fail_on = "warn"\n[deps]\npypi_url = "{url}"\n'
        at = self.project({"requirements.txt": "ghost-package\n"}, config)
        for host in FILES:
            with self.subTest(host):
                run = self.run_it(host, at, REAL="check deps")
                self.assertTrue(run.failed, "N1")
                self.assertIn("dependency-unpinned", run.said)
                self.assertIn("dependency-missing", run.said, "card, Outcome")
                self.assert_all_ran(host, run)

    @unittest.expectedFailure
    def test_every_check_runs_whichever_of_them_fails(self):
        at = self.project({"app.py": "x = 1\n"})
        for host, checks in RUNS.items():
            text = self.written(host)
            if host == "github":
                whens = [s.when for s in _steps(host, text) if s.name in CHECK_STEPS]
                self.assertEqual(whens, [ANYWAY] * 4, "card, The fixed words")
                whens = {s.name: s.when for s in _steps(host, text) if "always()" in s.when}
                self.assertEqual(set(whens), {"Task summary", "Start of the push"}, "card, GitHub")
            for bad in checks:
                with self.subTest(host, bad=bad):
                    run = self.run_it(host, at, text, FAIL=bad.replace(" ", "-"))
                    self.assertTrue(run.failed, "N1")
                    self.assert_all_ran(host, run)

    def test_n1_the_job_passes_only_if_every_check_did(self):
        at = self.project({"app.py": "x = 1\n"})
        for host, checks in RUNS.items():
            text = self.written(host)
            for count in range(len(checks) + 1):
                for bad in itertools.combinations(checks, count):
                    with self.subTest(host, bad=bad):
                        told = " ".join(x.replace(" ", "-") for x in bad)
                        run = self.run_it(host, at, text, FAIL=told)
                        self.assertEqual(run.failed, bool(bad), f"N1\n{run.said}")
            for tool in ("semgrep", "zizmor") if host == "github" else ("semgrep",):
                with self.subTest(host, not_installed=tool):
                    run = self.run_it(host, at, text, FAIL_PIP=tool)
                    self.assertTrue(run.failed, "N1: a check without its tool did not run")

    def test_n2_a_check_that_could_not_run_is_not_shown_as_passed(self):
        at = self.project({"app.py": "x = 1\n"})
        (self.home / "empty").mkdir()
        absent = {"FAIL_PIP": "clerk-of-works", "PATH": self.path_without_clerk()}
        for host in FILES:
            text = self.written(host)
            for what, where, told in (
                ("Clerk is not installed", at, absent),
                ("nothing was checked out", self.home / "empty", {"REAL": "check deps scan"}),
            ):
                with self.subTest(host, what=what):
                    run = self.run_it(host, where, text, GIT_CEILING_DIRECTORIES="/", **told)
                    self.assertTrue(run.failed, "N1")
                    shown = {k: v for k, v in run.steps.items() if k in (*CHECK_STEPS, "script")}
                    if what.startswith("Clerk"):
                        shown.pop("Workflow security", None)  # it needs no Clerk, so it can run
                    self.assertNotIn("passed", shown.values(), f"N2\n{shown}")

    @unittest.expectedFailure
    def test_the_last_line_of_the_one_script_names_what_failed(self):
        at = self.project({"app.py": "x = 1\n"})
        for host in ("gitlab", "azure"):
            text = self.written(host)
            name = "script" if host == "gitlab" else "Check changes"
            for count in range(4):
                for bad in itertools.combinations(CHECKS, count):
                    with self.subTest(host, bad=bad):
                        told = " ".join(x.replace(" ", "-") for x in bad)
                        run = self.run_it(host, at, text, FAIL=told)
                        lines = [x for x in run.said.splitlines() if LAST_LINE in x]
                        want = [LAST_LINE + ", ".join(bad)] if bad else []
                        self.assertEqual(lines, want, "card, The fixed words")
                        self.assertEqual(run.steps[name], "failed" if bad else "passed", "N1")
            with self.subTest(host, scanner="none"):
                run = self.run_it(host, at, text, FAIL_PIP="semgrep", FAIL="clerk-scan")
                self.assertIn(f"{LAST_LINE}pip install semgrep, clerk scan\n", run.said)
                self.assertIn("clerk scan", run.calls, "card: tried after a failed install too")
        for bad, names in (("clerk-deps", f"clerk deps, {PUSH}"), ("", PUSH)):
            with self.subTest("gitlab", push="with no known start", bad=bad):
                run = self.run_it("gitlab", at, push=True, FAIL=bad)
                self.assertTrue(run.failed, "N1: the earlier commits were not checked")
                self.assertIn("clerk: this push fails because", run.said, "card: both are said")
                self.assertIn(f"{LAST_LINE}{names}\n", run.said, "card: both are said")

    @unittest.expectedFailure
    def test_a_linter_that_a_person_switches_on_behaves_the_same(self):
        at = self.project({"app.py": "x = 1\n"})
        for host in FILES:
            text = _marked_off(host, self.written(host))
            if host == "github":
                [when] = [s.when for s in _steps(host, text) if s.name == "Project lint"]
                self.assertEqual(when, ANYWAY, "card, GitHub: the linter's step")
            for bad in ("ourlint", "clerk-check", ""):
                with self.subTest(host, bad=bad):
                    run = self.run_it(host, at, text, FAIL=bad)
                    self.assertEqual(run.failed, bool(bad), f"N1\n{run.said}")
                    self.assertIn("ourlint", run.calls, "card: the linter did not run")
                    self.assert_all_ran(host, run)

    @unittest.expectedFailure
    def test_the_lines_on_the_page_work(self):
        """The page's own script, run in place of a pipeline's, as a person would paste it."""
        at = self.project({"app.py": "x = 1\n"})
        part = PAGE.read_text(encoding="utf-8").partition(HEADING)[2].partition("\n## ")[0]
        self.assertTrue(part, "card, The page")
        [script] = [x for x in re.findall(r"(?s)```sh\n(.*?)```", part) if "failed=" in x]
        for bad, push in itertools.product((*CHECKS, "pip install semgrep", ""), ("", "yes")):
            with self.subTest(bad=bad, push_unknown=push):
                (self.home / "calls").write_text("")
                env = {**os.environ, "CALLS": str(self.home / "calls"), "BASE": "origin/main",
                       "FAIL": bad.replace(" ", "-"), "REAL": "", "push_unknown": push,
                       "FAIL_PIP": "semgrep" if bad.startswith("pip") else "",
                       "PATH": f"{self.home / 'bin'}{os.pathsep}{os.environ['PATH']}"}  # fmt: skip
                done = subprocess.run(
                    [str(SH), "-ec", script + OLD_END],
                    cwd=at,
                    env=env,
                    capture_output=True,
                    text=True,
                )
                self.assertEqual(done.returncode, 1 if bad or push else 0, "N1")
                self.assertEqual(f"{LAST_LINE}{bad}\n" in done.stdout, bool(bad), "card, The page")
                called = (self.home / "calls").read_text().splitlines()
                self.assertEqual([x for x in called if x in CHECKS], list(CHECKS), "card, The page")


class PageTests(unittest.TestCase):
    @unittest.expectedFailure
    def test_the_page_says_what_to_change_by_hand(self):
        text = PAGE.read_text(encoding="utf-8")
        part = text.partition(HEADING)[2].partition("\n## ")[0]
        self.assertIn(ANYWAY, part, "card, The page: GitHub")
        for step in CHECK_STEPS:
            self.assertIn(f"`{step}`", part, "card, The page: each step that gets the line")
        for word in (
            "GitLab",
            "Azure",
            "one script",
            "`BASE`",
            STAYS,
            OLDER,
            LINTER,
            LAST_LINE.strip(),
        ):
            self.assertIn(word, part, "card, The page: how the hosts differ")
        lookup = text.partition("## Look up new packages")[2].partition("\n## ")[0]
        self.assertIn(ANYWAY, lookup, "card, The page: the step that it offers there")


if __name__ == "__main__":
    unittest.main()
