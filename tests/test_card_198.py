"""The card for issue #198 (work/198/card.md), as tests. The marked ones fail today, because no
pipeline runs `clerk deps`, it reads no lockfile, and it passes what it could not look up. The
marks come off in the pull request that builds it. The one without a mark must go on passing.

Clerk runs in a process of its own, in a throwaway repository, and asks two stand-in registries
here: the one that the project names, and another that stands for the public one."""

import http.server
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

from clerk_of_works.caught import CI_VARIABLES
from tests.helpers import SH, TempRepo

SRC = Path(__file__).parent.parent / "src"
TEMPLATES = SRC / "clerk_of_works" / "templates"
CONFIG, REQS = ".clerk/config.toml", "requirements.txt"
NOT, ALL = "not looked up: ", "all found"
LONG_AGO = "2015-01-01T00:00:00Z"
ODD = {
    "odd-html": b"<html>Sign in</html>",
    "odd-list": b"[]",
    "odd-null": b'{"releases": null}',
    "odd-date": b'{"releases": {"1": [{"upload_time_iso_8601": "yesterday"}]}}',
    "odd-empty": b"{}",
}


class Registry(http.server.ThreadingHTTPServer):
    """Knows every package, but for those whose name says otherwise."""

    daemon_threads = True

    def __init__(self) -> None:
        super().__init__(("127.0.0.1", 0), Answer)
        self.asked: list[str] = []
        self.other = ""
        threading.Thread(target=self.serve_forever, daemon=True).start()

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.server_port}"

    def stop(self) -> None:
        self.shutdown()
        self.server_close()


class Answer(http.server.BaseHTTPRequestHandler):
    server: Registry

    def log_message(self, *args: object) -> None:
        pass

    def _send(self, code: int, body: bytes = b"", length: int = 0, **headers: str) -> None:
        self.send_response(code)
        for name, value in headers.items():
            self.send_header(name, value)
        self.send_header("Content-Length", str(length or len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        path = self.path
        self.server.asked.append(path)
        odd = next((body for name, body in ODD.items() if name in path), None)
        if "slow" in path:
            time.sleep(0.25)
        if "invented" in path:
            self._send(404)
        elif "locked" in path:
            self._send(401)
        elif "broken" in path:
            self._send(503)
        elif "moved" in path:
            self._send(302, Location=self.server.other + path)
        elif "odd-cut" in path:
            self._send(200, b"{", length=500)
        elif odd is not None:
            self._send(200, odd)
        else:
            born = time.strftime("%Y-%m-%dT%H:%M:%SZ") if "newborn" in path else LONG_AGO
            known = {
                "info": {"name": "x"},
                "releases": {"1": [{"upload_time_iso_8601": born}]},
                "name": "x",
                "time": {"created": born},
                "crate": {"created_at": born},
            }
            self._send(200, json.dumps(known).encode())


def _toml_lock(*packages: tuple[str, str]) -> str:
    entries = (f'[[package]]\nname = "{n}"\nversion = "1.0"\n{more}' for n, more in packages)
    return "version = 1\n\n" + "\n".join(entries)


def _npm_lock(**packages: dict) -> str:
    listed = {"": {"name": "app"}} | {k.replace("__", "/"): v for k, v in packages.items()}
    return json.dumps({"lockfileVersion": 3, "packages": listed}, indent=2)


PYPI = 'source = { registry = "https://pypi.org/simple" }\n'
CRATES = 'source = "registry+https://github.com/rust-lang/crates.io-index"\n'
NPM = "https://registry.npmjs.org/x/-/x-1.0.0.tgz"
# Each names one package that does not exist, one that does, and some from no registry.
LISTS = {
    "uv.lock": _toml_lock(
        ("app", 'source = { virtual = "." }\n'),
        ("fork", 'source = { git = "https://example.com/fork" }\n'),
        ("real", PYPI),
        ("invented", PYPI),
    ),
    "poetry.lock": _toml_lock(
        ("fork", '[package.source]\ntype = "git"\nurl = "https://example.com/fork"\n'),
        ("real", ""),
        ("invented", ""),
    ),
    "pdm.lock": _toml_lock(
        ("fork", 'git = "https://example.com/fork"\n'), ("real", ""), ("invented", "")
    ),
    "Cargo.lock": _toml_lock(
        ("app", ""),
        ("fork", 'source = "git+https://example.com/fork#1"\n'),
        ("real", CRATES),
        ("invented", CRATES),
    ),
    "package-lock.json": _npm_lock(
        packages__app={"version": "1.0.0"},
        node_modules__app={"resolved": "packages/app", "link": True},
        node_modules__fork={"resolved": "git+ssh://git@example.com/fork.git#1"},
        node_modules__real={"version": "1.0.0"},
        node_modules__real__node_modules__alias={"name": "invented", "resolved": NPM},
    ),
    "package.json": '{"dependencies": {"real": "1.0.0", "fork": "file:../fork", '
    '"alias": "npm:invented@1.0.0"}}\n',
    "pyproject.toml": "[project]\nname = 'app'\ndependencies = ['real>=1', 'invented>=2']\n",
    "Cargo.toml": '[dependencies.real]\nversion = "1"\n\n[dependencies.invented]\nversion = "1"\n',
    "dev-requirements.txt": "real==1\ninvented==1\n",
    "requirements/dev.txt": "real==1\ninvented==1\n",
}


class CardTests(unittest.TestCase):
    maxDiff = None

    def setUp(self) -> None:
        self.own, self.public = Registry(), Registry()
        self.own.other = self.public.url
        self.addCleanup(self.own.stop)
        self.addCleanup(self.public.stop)

    def _config(self, url: str = "", checks: str = "", deps: str = "") -> str:
        names = ("pypi_url", "npm_url", "crates_url")
        urls = "".join(f'{name} = "{url or self.own.url}"\n' for name in names)
        return f'[checks]\nci_fail_on = "warn"\n{checks}[deps]\n{urls}{deps}'

    def _clerk(
        self,
        branch: dict[str, str],
        config: str = "",
        base: dict[str, str] | None = None,
        *,
        ci: bool = True,
        named: bool = True,
        command: str = "deps",
        shell: tuple[list[str], str, dict[str, str]] | None = None,
    ) -> tuple[int, str]:
        """(exit code, all it printed) for a branch, judged against main."""
        self.own.asked.clear()
        self.public.asked.clear()
        env = {k: v for k, v in os.environ.items() if k not in CI_VARIABLES}
        env |= {"PYTHONPATH": str(SRC), "NO_PROXY": "127.0.0.1", "no_proxy": "127.0.0.1"}
        env |= {"CI": "true"} if ci else {}
        with TempRepo() as repo, tempfile.TemporaryDirectory() as tools:
            for path, text in {CONFIG: config or self._config(), **(base or {})}.items():
                repo.stage(path, text)
            repo.git("commit", "-q", "-m", "base")
            repo.git("checkout", "-q", "-b", "feature")
            for path, text in branch.items():
                repo.stage(path, text)
            repo.git("commit", "-q", "-m", "change")
            args = [sys.executable, "-m", "clerk_of_works", command]
            args += ["--base", "main"] if named else []
            if shell:
                repo.git("remote", "add", "origin", str(repo.root))
                repo.git("fetch", "-q", "origin", "main")
                real = f'exec "{sys.executable}" -m clerk_of_works "$@"'
                skip = 'if [ "$1" = scan ]; then exit 0; fi'
                for tool, body in (("pip", "exit 0"), ("clerk", f"{skip}\n{real}")):
                    Path(tools, tool).write_text(f"#!/bin/sh\n{body}\n", encoding="utf-8")
                    Path(tools, tool).chmod(0o755)
                start, script, more = shell
                args = [*start, script.replace("$(Build.ArtifactStagingDirectory)", tools)]
                env |= {**more, "PATH": f"{tools}{os.pathsep}{env['PATH']}"}
            done = subprocess.run(
                args, cwd=repo.root, env=env, capture_output=True, text=True, timeout=120
            )
        said = done.stdout + done.stderr
        self.assertNotIn("Traceback", said)
        return done.returncode, said

    def _left_out(self, result: tuple[int, str], code: int, line: str, *names: str) -> None:
        """It says that it did not look, never that all is well, and ends as it should."""
        self.assertIn(NOT, result[1], line)
        self.assertNotIn(ALL, result[1], line)
        for name in names:
            self.assertIn(name, result[1], line)
        self.assertEqual(result[0], code, f"{line}\n{result[1]}")

    @unittest.expectedFailure
    def test_n1_no_usable_answer_fails_in_ci(self):
        for name in ("locked", "broken", "odd-cut", *ODD):
            with self.subTest(name):
                self._left_out(self._clerk({REQS: f"{name}==1\n"}), 1, "N1", f"{REQS}:1", name)
        with self.subTest("nobody there"):
            nobody = self._config("http://127.0.0.1:1")
            self._left_out(self._clerk({REQS: "real==1\n"}, nobody), 1, "N1", "real")

    @unittest.expectedFailure
    def test_n1_what_it_does_not_read_is_named(self):
        for path in ("yarn.lock", "pnpm-lock.yaml", "web/Pipfile"):
            with self.subTest(path):
                self._left_out(self._clerk({path: "real\n"}), 0, "N1", path, "[notice]")
        with self.subTest("from git"):
            for spec in ("git+https://example.com/fork", "fork @ git+https://example.com/fork"):
                result = self._clerk({REQS: f"real==1\n{spec}\n"})
                self._left_out(result, 0, "N1", "[notice]", "1 added packages found")
        for path in ("uv.lock", "package-lock.json"):
            with self.subTest(path, state="cannot be read"):
                self._left_out(self._clerk({path: "<<<<<<< HEAD\n"}), 1, "N1", path)

    @unittest.expectedFailure
    def test_lockfiles_and_manifests_are_read(self):
        for path, text in LISTS.items():
            with self.subTest(path):
                code, said = self._clerk({path: text})
                asked = " ".join(self.own.asked)
                [finding] = [x for x in said.splitlines() if "[block]" in x] or [said]
                line = next(n for n, x in enumerate(text.splitlines(), 1) if "invented" in x)
                self.assertIn(f"{path}:{line} [block] dependency-missing: `invented`", finding)
                self.assertIn("| fix: ", finding)
                self.assertNotIn(ALL, said)
                self.assertIn("1 missing", said)
                self.assertEqual(code, 1, said)
                self.assertIn("real", asked)
                for other in ("app", "fork", "alias"):
                    self.assertNotIn(other, asked, "it comes from no registry")
                code, said = self._clerk({path: text.replace("invented", "honest")})
                self.assertEqual(code, 0, said)

    @unittest.expectedFailure
    def test_n2_a_private_name_stays_where_the_project_says(self):
        with self.subTest("its registry sends the lookup on"):
            self._left_out(self._clerk({REQS: "moved-acme==1\n"}), 1, "N2", "moved-acme")
            self.assertEqual(self.public.asked, [], "N2")
        with self.subTest("the branch names the registry, main does not yet"):
            branch = {REQS: "acme==1\n", CONFIG: self._config()}
            result = self._clerk(branch, self._config(self.public.url))
            self._left_out(result, 1, "N2", "[deps]")
            self.assertEqual(self.public.asked, [], "N2")
        with self.subTest("its lockfile names a registry, the project does not"):
            source = 'source = { registry = "https://pkgs.example.com/simple" }\n'
            result = self._clerk({"uv.lock": _toml_lock(("acme", source))}, "[checks]\n")
            self._left_out(result, 1, "N2", "acme", "pkgs.example.com", "pypi_url")
        there = "https://pkgs.example.com"
        legacy = f'[package.source]\ntype = "legacy"\nurl = "{there}/simple"\n'
        resolved = {"node_modules/acme": {"resolved": f"{there}/acme-1.0.0.tgz"}}
        for path, setting, text in (
            ("poetry.lock", "pypi_url", _toml_lock(("acme", legacy))),
            ("Cargo.lock", "crates_url", _toml_lock(("acme", f'source = "registry+{there}/i"\n'))),
            ("Cargo.lock", "crates_url", _toml_lock(("acme", f'source = "sparse+{there}/i/"\n'))),
            ("package-lock.json", "npm_url", _npm_lock(**resolved)),
        ):
            with self.subTest("a registry of its own", path=path):
                result = self._clerk({path: text}, "[checks]\n")
                self._left_out(result, 1, "N2", "acme", "pkgs.example.com", setting)
        with self.subTest("main's config cannot be used"):
            result = self._clerk({REQS: "acme==1\n"}, "[deps]\npypi_url = 7\n")
            self._left_out(result, 1, "N2", "[deps]")
        with self.subTest("main's config has a setting from a later release"):
            code, said = self._clerk({REQS: "acme==1\n"}, self._config() + "\n[wibble]\nx = 1\n")
            self.assertEqual(code, 0, said)
            self.assertIn(ALL, said)
        with self.subTest("a login in the address"):
            word = "hunter" + "2"
            config = self._config(self.own.url.replace("//", f"//me:{word}@"))
            result = self._clerk({REQS: "acme==1\n"}, config)
            self._left_out(result, 1, "N1", "acme")
            self.assertNotIn(word, result[1], "a secret value is never printed")

    @unittest.expectedFailure
    def test_n3_a_branch_is_judged_by_the_settings_of_its_base(self):
        off = self._config(checks='dependency-missing = "off"\n')
        code, said = self._clerk({REQS: "invented==1\n", CONFIG: off})
        self.assertEqual(code, 1, f"N3\n{said}")
        self.assertIn("[block] dependency-missing", said, "N3")
        for config in (off, self._config() + '[team]\nbase = "feature"\n'):
            with self.subTest("no --base, so the branch would name its own judge", config=config):
                result = self._clerk({REQS: "invented==1\n", CONFIG: config}, named=False)
                self._left_out(result, 1, "N3", "--base")
        code, said = self._clerk({REQS: "invented==1\n"}, off)
        self.assertEqual((code, self.own.asked), (0, []), said)
        self.assertIn("no package was looked up", said, "N1")

    @unittest.expectedFailure
    def test_private_packages_have_a_way_through(self):
        _, said = self._clerk({REQS: "invented==1\n"})
        self.assertIn("[deps] known", said, "the message names the way through")
        known = self._config(deps='known = ["invented-*", "@acme/*"]\n')
        lock = _npm_lock(**{"node_modules/@acme/ui": {"resolved": NPM}})
        result = self._clerk({REQS: "Invented_Tools==1\n", "package-lock.json": lock}, known)
        self._left_out(result, 0, "known", "Invented_Tools", "@acme/ui", "[notice]")
        self.assertEqual(self.own.asked, [], "a known name is sent nowhere")
        for path, old in {REQS: "invented==1\n", "uv.lock": LISTS["uv.lock"]}.items():
            with self.subTest("a new version of a package that was there", path=path):
                new = old.replace("==1", "==2").replace('"1.0"', '"2.0"')
                code, said = self._clerk({path: new}, base={path: old})
                self.assertEqual((code, self.own.asked), (0, []), said)

    @unittest.expectedFailure
    def test_a_new_package_follows_the_projects_own_level(self):
        gentle = self._config().replace('"warn"', '"block"')
        for config, ci, code in ((self._config(), True, 1), (gentle, True, 0), ("", False, 0)):
            with self.subTest(ci=ci, code=code):
                got, said = self._clerk({REQS: "newborn==1\n"}, config, ci=ci)
                self.assertIn("[warn] dependency-new: `newborn`", said)
                self.assertEqual(got, code, said)
        self._left_out(self._clerk({REQS: "locked==1\n"}, gentle), 1, "N1", "[block]")
        self._left_out(self._clerk({REQS: "locked==1\n"}, ci=False), 0, "N1", "[warn]")

    @unittest.expectedFailure
    def test_every_pipeline_looks_and_fails(self):
        bash = shutil.which("bash")
        if SH is None or bash is None or os.name == "nt":
            self.skipTest("needs a POSIX shell")
        plain = [bash, "--noprofile", "--norc"]
        github = _script("github-workflow.yml", "clerk deps")
        gitlab = _script("gitlab-ci.yml", "clerk scan")
        azure = _script("azure-pipelines.yml", "clerk scan")
        self.assertNotIn("clerk scan", github, "GitHub: a step of its own")
        self.assertNotIn("clerk check", github, "GitHub: a step of its own")
        strict = [*plain, "-eo", "pipefail", "-c"]
        target = "SYSTEM_PULLREQUEST_TARGETBRANCH"
        runs = {
            "github": (strict, github, {"EVENT_NAME": "pull_request", "BASE_REF": "main"}),
            "github push": (strict, github, {"EVENT_NAME": "push", "BASE_REF": ""}),
            "gitlab": ([SH, "-ec"], gitlab, {"CI_MERGE_REQUEST_TARGET_BRANCH_NAME": "main"}),
            "azure": ([*plain, "-c"], azure, {target: "refs/heads/main"}),
        }
        for name, shell in runs.items():
            for package, code in (("invented", 1), ("locked", 1), ("real", 0)):
                with self.subTest(name, package=package):
                    got, said = self._clerk({REQS: f"{package}==1\n"}, shell=shell)
                    self.assertEqual(got, code, said)
                    self.assertIn(ALL if code == 0 else package, said)

    @unittest.expectedFailure
    def test_a_long_lockfile_does_not_hold_up_the_job(self):
        def lock(name: str) -> str:
            return _toml_lock(*((f"{name}-{n}", PYPI) for n in range(80)))

        start = time.monotonic()
        code, said = self._clerk({"uv.lock": lock("slow")})
        self.assertEqual((code, len(self.own.asked)), (0, 80), said)
        self.assertLess(time.monotonic() - start, 15, "one at a time takes 20 seconds")
        result = self._clerk({"uv.lock": lock("broken")})
        self._left_out(result, 1, "N1", "80 not looked up")
        self.assertLess(len(self.own.asked), 30, "it stops asking a registry that fails")

    def test_n4_clerk_check_asks_no_registry(self):
        code, said = self._clerk({REQS: "invented==1\n", **LISTS}, command="check")
        self.assertEqual(self.own.asked + self.public.asked, [], "N4")
        self.assertNotIn("dependency-missing", said, "N4")
        self.assertIn(code, (0, 1))


def _script(name: str, holds: str) -> str:
    """The shell lines of the template's block that runs ``holds``, without indentation."""
    lines = (TEMPLATES / name).read_text(encoding="utf-8").splitlines()
    at = next((n for n, x in enumerate(lines) if x.strip().startswith(holds)), None)
    if at is None:
        raise AssertionError(f"{name} runs no `{holds}`")
    start = max(n for n in range(at) if lines[n].strip() in ("- |", "run: |", "- script: |")) + 1
    indent = len(lines[start]) - len(lines[start].lstrip())
    end = next(
        (n for n in range(at, len(lines)) if lines[n].strip() and not lines[n][:indent].isspace()),
        len(lines),
    )
    return "\n".join(x[indent:] for x in lines[start:end])


if __name__ == "__main__":
    unittest.main()
