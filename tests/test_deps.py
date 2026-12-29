import contextlib
import copy
import io
import unittest
import urllib.error
from datetime import UTC, datetime, timedelta
from email.message import Message
from unittest.mock import patch

from clerk_of_works import checks, cli, deps, git, guards, locks
from clerk_of_works.config import load
from clerk_of_works.git import FileChange
from tests.helpers import TempRepo


def _change(path: str, *lines: str) -> FileChange:
    return FileChange(path, added=list(enumerate(lines, start=1)))


def _names(changes: list[FileChange]) -> list[tuple[str, str, str]]:
    return [(d.ecosystem, d.name, d.spec) for d in deps.added_dependencies(changes)]


class ParsingTests(unittest.TestCase):
    def test_package_json_ignores_metadata_and_scripts(self):
        change = _change(
            "web/package.json",
            '  "name": "my-app",',
            '  "version": "1.0.0",',
            '  "build": "tsc -p .",',
            '  "left-pad": "^1.3.0",',
            '  "@scope/tool": "git+https://example.com/tool.git",',
        )
        self.assertEqual(
            _names([change]),
            [
                ("npm", "left-pad", "^1.3.0"),
                ("npm", "@scope/tool", "git+https://example.com/tool.git"),
            ],
        )

    def test_requirements_and_pyproject(self):
        reqs = _change(
            "requirements.txt", "# comment", "-r base.txt", "requests[socks]>=2.31", "flask"
        )
        pyproject = _change(
            "pyproject.toml",
            'requires-python = ">=3.11"',
            "    \"httpx>=0.27; python_version>='3.11'\",",
            'django = "^5.0"',
            'version = "0.1.0"',
        )
        self.assertEqual(
            _names([reqs, pyproject]),
            [
                ("pypi", "requests", ">=2.31"),
                ("pypi", "flask", ""),
                ("pypi", "httpx", ">=0.27"),
                ("pypi", "django", "^5.0"),
            ],
        )

    def test_cargo_and_go(self):
        cargo = _change(
            "Cargo.toml", 'serde = { version = "1.0", features = ["derive"] }', 'edition = "2021"'
        )
        gomod = _change(
            "go.mod",
            "module example.gov.uk/app",
            "require golang.org/x/text v0.14.0",
            "\tgithub.com/a/b v1.2.3",
        )
        self.assertEqual(
            _names([cargo, gomod]),
            [
                ("crates", "serde", "1.0"),
                ("go", "golang.org/x/text", "v0.14.0"),
                ("go", "github.com/a/b", "v1.2.3"),
            ],
        )


PYPROJECT = """[project]
name = "app"
keywords = ["ai", "guardrails"]
classifiers = [
  "Development Status :: 3 - Alpha",
  "Programming Language :: Python :: 3",
]
dependencies = [
  "httpx>=0.27",
]

[project.optional-dependencies]
test = ["pytest>=8"]

[project.urls]
Source = "https://github.com/example/app"

[tool.poetry.dependencies]
django = "^5.0"
"""

CARGO = """[package]
name = "app"
repository = "https://github.com/example/app"

[dependencies]
serde = "1.0"

[dev-dependencies]
proptest = "1"
"""


class ContextTests(unittest.TestCase):
    """Found when the clerk checked its own pull request: project URLs were
    flagged as dependencies, and classifiers would have been looked up on PyPI."""

    def _added(self, name: str, text: str) -> list[tuple[str, str]]:
        with TempRepo() as repo:
            repo.write(name, text)
            change = _change(name, *text.splitlines())
            return [(d.name, d.spec) for d in deps.added_dependencies([change], repo.root)]

    def test_pyproject_reads_only_dependency_tables(self):
        self.assertEqual(
            self._added("pyproject.toml", PYPROJECT),
            [("httpx", ">=0.27"), ("pytest", ">=8"), ("django", "^5.0")],
        )

    def test_cargo_reads_only_dependency_tables(self):
        self.assertEqual(self._added("Cargo.toml", CARGO), [("serde", "1.0"), ("proptest", "1")])

    def test_toml_places_track_tables_and_open_arrays(self):
        places = deps.toml_places(PYPROJECT)
        self.assertEqual(places[5], ("project", "classifiers"))
        self.assertEqual(places[9], ("project", "dependencies"))
        self.assertEqual(places[16], ("project.urls", ""))


class AddedDependenciesCachingTests(unittest.TestCase):
    """added_dependencies should be called once per run, not per check."""

    def test_unpinned_calls_added_dependencies_once(self):
        with TempRepo() as repo:
            config = load(repo.root)
            repo.write("main.tf", 'module "net" {\n  source = "git::https://e.com/m.git"\n}\n')
            changes = [
                _change("package.json", '"a": "*"'),
                _change("main.tf", '  source = "git::https://e.com/m.git"'),
            ]
            with patch.object(deps, "added_dependencies", wraps=deps.added_dependencies) as spy:
                deps.unpinned(changes, config)
                self.assertEqual(spy.call_count, 1)

    def test_run_all_calls_added_dependencies_once(self):
        with TempRepo() as repo:
            repo.write("package-lock.json", "{}\n")
            config = load(repo.root)
            changes = [_change("package.json", '"a": "*"', '"d": "github:x/d"', '"c": "^1.0"')]
            with patch.object(deps, "added_dependencies", wraps=deps.added_dependencies) as spy:
                checks.run_all(changes, config)
                self.assertGreaterEqual(spy.call_count, 1, "should call added_dependencies")
                self.assertEqual(spy.call_count, 1, "should call added_dependencies only once")


class OfflineCheckTests(unittest.TestCase):
    def test_unpinned_and_source_dependencies(self):
        with TempRepo() as repo:
            config = load(repo.root)
            changes = [
                _change(
                    "package.json",
                    '"a": "*"',
                    '"b": "latest"',
                    '"c": "^2.0.0"',
                    '"d": "github:x/d"',
                )
            ]
            self.assertEqual([f.line for f in deps.unpinned(changes, config)], [1, 2])
            [source] = deps.sources(changes, config)
            self.assertEqual((source.rule, source.line), ("dependency-source", 4))

    def test_lockfile_drift_only_when_a_lockfile_exists(self):
        with TempRepo() as repo:
            config = load(repo.root)
            changes = [_change("package.json", '"left-pad": "^1.3.0"')]
            self.assertEqual(deps.lockfile_drift(changes, config), [])
            repo.write("package-lock.json", "{}\n")
            [finding] = deps.lockfile_drift(changes, config)
            self.assertIn("package-lock.json", finding.message)
            changes.append(_change("package-lock.json", '"left-pad": {}'))
            self.assertEqual(deps.lockfile_drift(changes, config), [])


def _iso(days_ago: int) -> str:
    return (datetime.now(UTC) - timedelta(days=days_ago)).isoformat()


class FakeRegistry:
    def __init__(self, known: dict[str, dict]):
        self.known = known
        self.urls: list[str] = []

    def __call__(self, url: str):
        self.urls.append(url)
        for name, data in self.known.items():
            if url.endswith(name) or f"/{name}/" in url:
                return data
        return None


class VerifyTests(unittest.TestCase):
    def setUp(self):
        repo = self.enterContext(TempRepo())
        self.config = load(repo.root)

    def test_blocks_invented_and_warns_on_brand_new_packages(self):
        registry = FakeRegistry(
            {
                "requests": {"releases": {"2.0": [{"upload_time_iso_8601": _iso(4000)}]}},
                "fresh-thing": {"releases": {"0.1": [{"upload_time_iso_8601": _iso(3)}]}},
            }
        )
        changes = [
            _change("requirements.txt", "requests>=2", "fresh-thing==0.1", "made-up-helperz")
        ]
        findings = deps.verify(changes, self.config, registry)
        self.assertEqual(
            [(f.rule, f.severity, f.line) for f in findings],
            [("dependency-new", "warn", 2), ("dependency-missing", "block", 3)],
        )

    def test_uses_configured_mirror_and_skips_git_sources(self):
        with TempRepo() as repo:
            repo.write(
                ".clerk/config.toml", '[deps]\nnpm_url = "https://mirror.example.gov.uk/npm/"\n'
            )
            config = load(repo.root)
            registry = FakeRegistry({"@scope%2Ftool": {"time": {"created": _iso(900)}}})
            changes = [
                _change("package.json", '"@scope/tool": "^1.0.0"', '"x": "git+https://e.com/x.git"')
            ]
            self.assertEqual(deps.verify(changes, config, registry), [])
            self.assertEqual(registry.urls, ["https://mirror.example.gov.uk/npm/@scope%2Ftool"])

    def test_network_failure_warns_instead_of_blocking(self):
        def offline(url):
            raise OSError("no route to host")

        [finding] = deps.verify([_change("requirements.txt", "requests")], self.config, offline)
        self.assertEqual(finding.severity, "warn")
        self.assertIn("could not check", finding.message)


def _listed(path: str, text: str) -> list[tuple[str, str, bool]]:
    return [(p.name, p.host, p.aside) for p in locks.listed(path, text.encode())]


class WholeFileTests(unittest.TestCase):
    """What each kind of file names, for the lookup: see ``locks``."""

    def _names(self, path: str, text: str, names: str, aside: str = "") -> None:
        found = _listed(path, text)
        self.assertEqual([n for n, _, away in found if not away], names.split())
        self.assertEqual([n for n, _, away in found if away], aside.split())

    def test_requirements(self):
        text = (
            "# comment\n-r base.txt\n--index-url https://e.com\n"
            'real[extra]>=1,<2 ; python_version < "4"  # see https://e.com/x\n'
            "bare\nhashed==1 \\\n  --hash=sha256:aa \\\n  --hash=sha256:bb\nold (>=1)\n"
            "-e .\n./lib/x\nfoo.whl\nz @ https://me:"
            "word@e.com/z.whl?key=1\n"
            "git+https://"
            "word@e.com/fork?key=1\n# ends in a \\\nafter\n"
        )
        aside = ". ./lib/x foo.whl z git+https://e.com/fork"
        self._names("requirements.txt", text, "real bare hashed old after", aside)
        with self.assertRaises(ValueError):
            _listed("requirements.txt", "a line of prose\n")

    def test_which_files_are_read_or_named(self):
        for path in ("constraints.txt", "requirements/dev.in", "a/dev-requirements.txt"):
            self.assertTrue(locks.reads(path), path)
        for path in ("requirements/notes.md", "docs/reqs.txt", "go.mod", "yarn.lock"):
            self.assertFalse(locks.reads(path), path)
        for path in ("a/yarn.lock", "bun.lockb", "pylock.dev.toml", "Gemfile.lock"):
            self.assertTrue(locks.unread(path), path)
        self.assertFalse(locks.unread("go.sum"))

    def test_package_json(self):
        text = (
            '{"dependencies": {"a": "~1", "b": "npm:vue", "c": "npm:^1.0", "d": "org/repo",'
            ' "e": "npm:@s/p@1", "i": "npm:3d-x", "j": "npm:1.0.0-b",'
            ' "f": "workspace:*", "g": "../g", "h": "github:x/y"},'
            ' "peerDependencies": {"p": "^1 || 2"}, "overrides": {"no": "1"}}'
        )
        self._names("package.json", text, "a vue c @s/p 3d-x j p", "d g h")

    def test_pyproject(self):
        text = """
[build-system]
requires = ["backend"]
[project]
name = "My.App"
dependencies = ["x>1", "member", "forked"]
[project.optional-dependencies]
all = ["my-app[test]", "extra"]
[dependency-groups]
dev = ["grouped", {include-group = "x"}]
[tool.uv.sources]
member = {workspace = true}
forked = {git = "https://e.com/x"}
[tool.poetry.dependencies]
python = "^3"
plain = "^1"
away = {git = "https://e.com/x"}
many = [{version = "1"}, {git = "https://e.com/x"}]
[tool.poetry.group.test.dependencies]
tested = "1"
[tool.uv]
override-dependencies = ["over"]
[tool.pdm.dev-dependencies]
q = ["-e ./lib", "pd"]
[tool.hatch.envs.default]
dependencies = ["ha"]
"""
        names = "backend x extra grouped over pd ha plain many tested"
        self._names("pyproject.toml", text, names, "forked ./lib away")

    def test_cargo_toml(self):
        text = """
[dependencies]
s = "1"
r = {package = "real", version = "1"}
w = {workspace = true}
p = {path = "../p"}
c = {version = "1", registry = "corp"}
i = {version = "1", registry = "crates-io"}
[build_dependencies]
b = "1"
[workspace.dependencies]
shared = "1"
[target.'cfg(unix)'.dev-dependencies]
t = "1"
"""
        self._names("Cargo.toml", text, "s real c i b shared t", "p")
        self.assertIn(("c", "corp", False), _listed("Cargo.toml", text))

    def test_only_the_public_index_of_crates_is_public_on_github(self):
        lock = '[[package]]\nname = "a"\nsource = "registry+https://github.com/{}"\n'
        for where, host in (("rust-lang/crates.io-index", ""), ("acme/index", "github.com")):
            self.assertEqual(_listed("Cargo.lock", lock.format(where)), [("a", host, False)])
        local = lock.replace("https://github.com/{}", "file:///srv/index")
        self.assertEqual(_listed("Cargo.lock", local), [("a", None, False)])

    def test_where_npm_says_a_package_comes_from(self):
        for resolved, host in (
            ("https://registry.yarnpkg.com/a.tgz", ""),
            ("HTTPS://registry.npmjs.org:443/a.tgz", ""),
            ("https://files.pythonhosted.org/a.tgz", ""),
            ("https://me:" + "word@e.com/a.tgz", "e.com"),
            ("git+ssh://git@e.com/a.git", None),
            ("file:../a", None),
        ):
            lock = '{"packages": {"node_modules/a": {"resolved": "RESOLVED"}}}'.replace(
                "RESOLVED", resolved
            )
            self.assertEqual(_listed("package-lock.json", lock), [("a", host, False)])
        with self.assertRaisesRegex(ValueError, "^an address in it is not valid$"):
            odd = "https://me:" + "w\u2100@e.com/"
            _listed("package-lock.json", lock.replace("file:../a", odd))

    def test_another_shape_is_never_an_empty_list(self):
        old = '{"lockfileVersion": 1, "dependencies": {}}'
        for path, text in (
            ("package-lock.json", old),
            ("package-lock.json", "[]"),
            ("package.json", '{"dependencies": {"a": 1}}'),
            ("uv.lock", "package = 3"),
            ("uv.lock", "[[package]]\nname = 3\n"),
            ("poetry.lock", '[[package]]\nname = "a"\nsource = {type = "legacy"}\n'),
        ):
            with self.subTest(text), self.assertRaises(locks.UNREADABLE):
                _listed(path, text)

    def test_the_line_is_one_that_the_change_adds(self):
        data = b'{"scripts": {\n"left": "x"},\n"dependencies": {\n"left": "1"}}'
        self.assertEqual(locks.line_of("package.json", data, "left", {4}), 4)
        self.assertEqual(locks.line_of("package.json", data, "left", set()), 2)
        self.assertEqual(locks.line_of("package.json", data, "x", {2}), 0, "a script's words")
        toml = b'[project]\ndescription = "wraps left"\ndependencies = [\n  "left>=1",\n]\n'
        self.assertEqual(locks.line_of("pyproject.toml", toml, "left", {1, 2, 3, 4}), 4)


OLD = {"info": {}, "name": "x"}


class LookUpTests(unittest.TestCase):
    def setUp(self):
        self.repo = self.enterContext(TempRepo())
        self.asked: list[str] = []

    def _answer(self, url: str) -> dict:
        self.asked.append(url)
        return OLD

    def _branch(self, base: dict[str, str], branch: dict[str, str]) -> list[FileChange]:
        for files in (base, branch):
            for path, text in files.items():
                self.repo.stage(path, text)
            self.repo.git("commit", "-q", "--allow-empty", "-m", "change")
        return git.collect(self.repo.root, "base", "HEAD~1")

    def _config(self, **settings: object):
        config = copy.deepcopy(load(self.repo.root))
        config.data["deps"].update(settings)
        return config

    def test_a_lockfile_tells_where_a_package_of_a_manifest_comes_from(self):
        source = '[[package]]\nname = "acme"\nsource = {registry = "https://pkgs.e.com/s"}\n'
        files = {"pyproject.toml": '[project]\ndependencies = ["Acme"]\n', "uv.lock": source}
        changes = self._branch({}, files)
        result = deps.look_up(changes, self._config(), self._answer)
        self.assertEqual((self.asked, result.left_out), ([], 1))
        self.assertIn("pkgs.e.com", result.findings[0].message)
        own = self._config(pypi_url="https://pkgs.e.com/pypi")
        self.assertEqual(deps.look_up(changes, own, self._answer).findings, [])
        self.assertEqual(self.asked, ["https://pkgs.e.com/pypi/pypi/Acme/json"])

    def test_a_lockfile_that_did_not_change_is_believed(self):
        lock = (
            '{"packages": {"node_modules/@acme/a": {"link": true}, "node_modules/x":'
            ' {"link": true}, "node_modules/@acme/b":'
            ' {"resolved": "https://npm.e.com/b.tgz"}}}'
        )
        new = '{"name": "x", "dependencies": {"@acme/a": "1", "@acme/b": "1", "c": "1"}}'
        changes = self._branch({"package-lock.json": lock}, {"packages/x/package.json": new})
        result = deps.look_up(changes, self._config(), self._answer)
        self.assertEqual(self.asked, ["https://registry.npmjs.org/c"])
        self.assertEqual((result.found, result.left_out), (1, 2))
        own, other = result.findings
        self.assertEqual(own.severity, "notice")
        self.assertIn("`@acme/a`: a lockfile lists it as the project's own", own.message)
        self.assertIn("`@acme/b`: it comes from the registry npm.e.com", other.message)

    def test_a_lockfile_does_not_speak_for_a_file_outside_its_workspace(self):
        uv = '[[package]]\nname = "utilz"\nsource = {editable = "."}\n'
        npm = '{"packages": {"node_modules/utilz": {"link": true}}}'
        files = {
            "requirements.txt": "utilz==1\n",
            "apart/package.json": '{"name": "apart", "dependencies": {"utilz": "1"}}',
            "apart/pyproject.toml": '[project]\nname = "apart"\ndependencies = ["utilz"]\n',
        }
        for path, text in files.items():
            with self.subTest(path), TempRepo() as self.repo:
                self.asked.clear()
                changes = self._branch({"uv.lock": uv, "package-lock.json": npm}, {path: text})
                result = deps.look_up(changes, self._config(), self._answer)
                self.assertEqual((len(self.asked), result.found, result.left_out), (1, 1, 0))
        inside = '[project]\nname = "Utilz"\n[dependency-groups]\ndev = ["utilz-b"]\n'
        with TempRepo() as self.repo:
            lock = uv + uv.replace("utilz", "utilz-b")
            changes = self._branch({"uv.lock": lock}, {"sub/pyproject.toml": inside})
            self.assertEqual(deps.look_up(changes, self._config(), self._answer).left_out, 1)

    def test_a_url_and_a_known_name_are_left_out_once(self):
        lock = (
            '{"packages": {"node_modules/a": {"resolved": "https://e.com/a.tgz"},'
            ' "node_modules/b": {}}}'
        )
        new = '{"dependencies": {"a": "https://e.com/a.tgz", "b": "1"}}'
        changes = self._branch({}, {"package.json": new, "package-lock.json": lock})
        result = deps.look_up(changes, self._config(known=["b"]), self._answer)
        self.assertEqual([f.severity for f in result.findings], ["notice", "notice"])
        self.assertEqual((self.asked, result.left_out), ([], 2))

    def test_an_answer_of_null_is_not_a_missing_package(self):
        answer = contextlib.nullcontext(io.BytesIO(b"null"))
        with (
            patch("urllib.request.OpenerDirector.open", return_value=answer),
            self.assertRaises(ValueError),
        ):
            deps.fetch_json("https://e.com/x")

    def test_what_missing_means(self):
        for code in (404, 410):
            gone = urllib.error.HTTPError("https://e.com/x", code, "", Message(), io.BytesIO())
            with patch("urllib.request.OpenerDirector.open", side_effect=gone):
                self.assertIsNone(deps.fetch_json("https://e.com/x"), code)
        change = _change("requirements.txt", "a")
        result = deps.look_up([change], self._config(), lambda url: {"info": None})
        self.assertEqual((result.found, result.missing, result.left_out), (0, 0, 1))

    def test_a_new_version_of_a_go_module_is_not_looked_up(self):
        old = "module x\n\nrequire example.com/a v1.0.0\n"
        new = old.replace("v1.0.0", "v2.0.0") + "require example.com/b v1.0.0\n"
        changes = self._branch({"go.mod": old}, {"go.mod": new})
        deps.look_up(changes, self._config(), lambda url: self._answer(url) and {"Version": "v1"})
        self.assertEqual(self.asked, ["https://proxy.golang.org/example.com/b/@latest"])

    def test_a_go_file_that_git_hides_is_not_clean(self):
        hidden = {".gitattributes": "go.mod binary\n", "go.mod": "module x\n"}
        changes = self._branch(hidden, {"go.mod": "module x\nrequire example.com/b v1.0.0\n"})
        result = deps.look_up(changes, self._config(), self._answer, required=True)
        self.assertEqual([f.severity for f in result.findings], ["block"])
        self.assertEqual(result.summary(), "1 not looked up")

    def test_a_link_and_a_moved_file(self):
        changes = self._branch({"requirements.txt": "a\n"}, {})
        self.repo.git("mv", "requirements.txt", "dev-requirements.txt")
        self.repo.git("commit", "-q", "-m", "move")
        changes = git.collect(self.repo.root, "base", "HEAD~1")
        self.assertEqual(deps.look_up(changes, self._config(), self._answer).findings, [])
        self.assertEqual(self.asked, [], "a file that only moved adds nothing")
        blob = self.repo.git("hash-object", "-w", "--stdin", data="elsewhere").strip()
        self.repo.git("update-index", "--add", "--cacheinfo", f"120000,{blob},uv.lock")
        self.repo.git("commit", "-q", "-m", "link")
        changes = git.collect(self.repo.root, "base", "HEAD~1")
        [finding] = deps.look_up(changes, self._config(), self._answer).findings
        self.assertIn("it is a link", finding.message)

    def test_the_push_and_the_hook_only_warn_and_give_no_notices(self):
        files = {"yarn.lock": "x\n", "uv.lock": "<<<<\n", "requirements.txt": "./x\nacme-a\n"}
        config = self._config(known=["ACME_*"])
        found = deps.verify(self._branch({}, files), config, self._answer)
        self.assertEqual([(f.path, f.severity) for f in found], [("uv.lock", "warn")])
        self.assertEqual(guards.install_check("pip install Acme.b", config, self._answer), [])
        self.assertEqual(self.asked, [], "a known name is sent nowhere")
        self.repo.write("uv.lock", '[[package]]\nname = "x"\nsource = {editable = "."}\n')
        self.assertEqual(guards.install_check("pip install x", config, self._answer), [])
        self.assertEqual(self.asked, ["https://pypi.org/pypi/x/json"], "it reads no lock")

    def test_uncommitted_files_are_read_from_disk(self):
        self._branch({"requirements.txt": "a\n"}, {})
        self.repo.write("requirements.txt", "a\nb\n")
        self.repo.write("constraints.txt", "c\n")
        changes = git.collect(self.repo.root, "worktree")
        self.assertEqual(deps.look_up(changes, self._config(), self._answer).found, 2)

    def test_an_address_that_cannot_be_asked(self):
        word = "hunter" + "2"
        change = _change("requirements.txt", "a")
        logins = (f"https://me:{word}@e.com", f"me:{word}@e.com")
        for address in (*logins, "file:///etc", "http://[x", ""):
            with self.subTest(address):
                config = self._config(pypi_url=address)
                [finding] = deps.verify([change], config, self._answer)
                self.assertEqual((finding.severity, self.asked), ("warn", []))
                self.assertIn("[deps] pypi_url", finding.message)
                self.assertNotIn(word, finding.render())

    def test_a_date_without_a_zone_and_a_go_module_of_today(self):
        change = _change("requirements.txt", "a")
        data = {"releases": {"1": [{"upload_time_iso_8601": "2015-01-01T00:00:00"}]}}
        self.assertEqual(deps.verify([change], self._config(), lambda url: data), [])
        go = _change("go.mod", "require example.com/a v1.0.0")
        data = {"Version": "v1.0.0", "Time": _iso(1)}
        self.assertEqual(deps.verify([go], self._config(), lambda url: data), [])

    def test_a_failing_registry_does_not_stop_another(self):
        def half(url: str) -> dict:
            if "pypi" in url:
                raise OSError("down")
            return self._answer(url)

        lines = [f"p{n}" for n in range(40)]
        changes = [_change("requirements.txt", *lines), _change("package.json", '"a": "1"')]
        result = deps.look_up(changes, self._config(), half)
        self.assertEqual((result.found, result.left_out), (1, 40))
        self.assertIn("more packages", result.findings[-1].message)

    def _cli(self, *args: str, ci: bool = True) -> tuple[int, str]:
        out = io.StringIO()
        with (
            patch.object(cli, "_in_ci", return_value=ci),
            patch.object(deps.look_up, "__defaults__", (self._answer, False, "")),
            contextlib.redirect_stdout(out),
        ):
            code = cli.main(["-C", str(self.repo.root), "deps", *args])
        return code, out.getvalue()

    def test_a_branch_cannot_vouch_for_a_package_itself(self):
        self.repo.stage("requirements.txt", "acme\n")
        self.repo.stage(".clerk/config.toml", '[deps]\nknown = ["acme"]\n')
        self.repo.git("commit", "-q", "-m", "both")
        code, said = self._cli("--base", "HEAD~1")
        self.assertEqual((code, self.asked), (1, []), said)
        self.assertIn("this branch changes [deps]", said)

    def test_uncommitted_work_in_ci_needs_no_base(self):
        self.repo.write("requirements.txt", "a\n")
        code, said = self._cli("--worktree")
        self.assertEqual((code, said), (0, "clerk: 1 added packages looked up, all found\n"))


if __name__ == "__main__":
    unittest.main()
