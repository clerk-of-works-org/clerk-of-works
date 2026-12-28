"""Dependency checks: guard against invented, unpinned and untraceable packages.

AI assistants sometimes suggest packages that do not exist, and attackers
register those names with malicious code ("slopsquatting"). Spracklen et
al. (2025) found at least 5.2% of packages suggested by commercial models,
and 21.7% by open-source models, were hallucinated.

Offline checks run on every change and read only the diff:
  dependency-unpinned  no version, "*" or "latest"
  dependency-source    installed from git, a URL or a local path, so it skips
                       the registry and its provenance
  lockfile-drift       a manifest gained dependencies but its lockfile did not change

Terraform counts too: registry modules and providers without a version, git
module sources without a ``?ref=``, and providers added without updating
``.terraform.lock.hcl``.

`clerk deps` goes online: each new dependency must exist on its registry
(`dependency-missing`) and should not be brand new (`dependency-new`), since
a hallucinated name an attacker has registered will be recent. It reads manifests
and lockfiles whole (see ``locks``), and says so when it could not look.
"""

from __future__ import annotations

import http.client
import json
import re
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from fnmatch import fnmatchcase
from pathlib import Path, PurePosixPath

from clerk_of_works import git, locks, terraform
from clerk_of_works.config import CONFIG_PATH, DEFAULTS, Config, load
from clerk_of_works.findings import NOTICE, Finding
from clerk_of_works.git import FileChange


@dataclass(frozen=True)
class Dependency:
    ecosystem: str  # pypi, npm, crates, go, terraform-module, terraform-provider
    name: str
    spec: str
    path: str
    line: int


LOCKFILES = {
    "package.json": ("package-lock.json", "pnpm-lock.yaml", "yarn.lock", "bun.lockb"),
    "pyproject.toml": ("poetry.lock", "uv.lock", "pdm.lock"),
    "Cargo.toml": ("Cargo.lock",),
    "go.mod": ("go.sum",),
}
_NOT_DEPENDENCIES = {
    "name", "version", "description", "license", "main", "module", "type", "node", "npm",
    "python", "requires-python", "edition", "rust-version", "readme", "homepage",
}  # fmt: skip
_JSON_ENTRY = re.compile(r'^\s*"(?P<name>[@\w./-]+)"\s*:\s*"(?P<spec>[^"]*)"')
_VERSIONISH = re.compile(r"^(\^|~|[<>=!]=?|\*|x$|latest$|\d|v\d|git|https?:|file:|github:|link:)")
_PEP508 = re.compile(r"^\s*(?P<name>[A-Za-z0-9][A-Za-z0-9._-]*)(\[[^\]]*\])?\s*(?P<spec>[^;#]*)")
_TOML_ENTRY = re.compile(r"^\s*(?P<name>[A-Za-z0-9][\w.-]*)\s*=\s*(?P<value>.+)$")
_TOML_QUOTED = re.compile(r'^\s*"(?P<req>[^"]+)"\s*,?\s*$')
_GO_REQUIRE = re.compile(r"^\s*(require\s+)?(?P<name>[\w.-]+\.[\w./-]+)\s+(?P<spec>v[\w.+-]+)")


def _json_deps(path: str, added: list[tuple[int, str]]) -> list[Dependency]:
    found = []
    for number, text in added:
        match = _JSON_ENTRY.match(text)
        if match and match["name"] not in _NOT_DEPENDENCIES and _VERSIONISH.match(match["spec"]):
            found.append(Dependency("npm", match["name"], match["spec"], path, number))
    return found


# Starts only where a scheme can: never inside a word, so a long word is not quadratic.
_URL = re.compile(r"(?<![a-z0-9+.-])[a-z][a-z0-9+.-]*://[^\s'\"]+", re.I)


def _without_user(text: str) -> str:
    """Text with the user part (often a token) taken out of every URL in it."""

    def strip(match: re.Match[str]) -> str:
        try:
            parts = urllib.parse.urlsplit(match[0])
        except ValueError:  # such as a bad IPv6 host: drop everything before the last @
            return re.sub(r"(//)[^/]*@", r"\1", match[0], count=1)
        if "@" not in parts.netloc:
            return match[0]
        return urllib.parse.urlunsplit(parts._replace(netloc=parts.netloc.rpartition("@")[2]))

    return _URL.sub(strip, text)


def _requirements(path: str, added: list[tuple[int, str]]) -> list[Dependency]:
    found = []
    for number, text in added:
        stripped = _without_user(text.strip())
        if not stripped or stripped.startswith(("#", "-")):
            continue
        if "://" in stripped or stripped.startswith(("git+", "./", "../", "/")):
            found.append(Dependency("pypi", stripped.split("@")[0].strip(), stripped, path, number))
            continue
        match = _PEP508.match(stripped)
        if match:
            found.append(Dependency("pypi", match["name"], match["spec"].strip(), path, number))
    return found


_TABLE = re.compile(r"^\s*\[+\s*([^\]]+?)\s*\]+")
_INLINE_ARRAY = re.compile(r"^\s*[\w.-]+\s*=\s*\[(.*)\]\s*,?\s*$")
_ARRAY_START = re.compile(r"^\s*([\w.-]+)\s*=\s*\[(?!.*\])")


def toml_places(text: str) -> dict[int, tuple[str, str]]:
    """Line number -> (table, open array key), so entries are read in context."""
    places: dict[int, tuple[str, str]] = {}
    table, array = "", ""
    for number, line in enumerate(text.splitlines(), start=1):
        header = _TABLE.match(line)
        if header and not array:
            table = header[1]
        start = _ARRAY_START.match(line)
        places[number] = (table, start[1] if start else array)
        if start:
            array = start[1]
        elif array and line.strip().startswith("]"):
            array = ""
    return places


def _is_dependency_place(place: tuple[str, str] | None, line: str) -> bool:
    """True where TOML lists dependencies: [project] dependencies, optional groups,
    build requirements, Poetry and Cargo dependency tables. None means unknown."""
    if place is None:
        return True
    table, array = place
    entry = _TOML_ENTRY.match(line)
    key = array or (entry["name"] if entry else "")
    if table == "project":
        return key == "dependencies"
    if table == "build-system":
        return key == "requires"
    return table in ("project.optional-dependencies", "dependency-groups") or (
        table.split(".")[-1] in ("dependencies", "dev-dependencies", "build-dependencies")
    )


def _pep508_strings(text: str, place: tuple[str, str] | None) -> list[str] | None:
    """Requirement strings on a pyproject line, or None if it is not that kind of line."""
    inline = _INLINE_ARRAY.match(text)
    if inline and place is not None:  # only with context: elsewhere it may be keywords
        return re.findall(r'"([^"]+)"', inline[1])
    quoted = _TOML_QUOTED.match(text)
    return [quoted["req"]] if quoted else None


def _toml_entry(text: str) -> tuple[str, str] | None:
    """(name, spec) for `name = "1.0"` or `name = { version = "1.0" }` lines."""
    entry = _TOML_ENTRY.match(text)
    if not entry or entry["name"] in _NOT_DEPENDENCIES:
        return None
    value = entry["value"].strip()
    if value.startswith("{"):
        spec = re.search(r'(version|git|path|url)\s*=\s*"([^"]*)"', value)
        if spec:
            return entry["name"], ("" if spec[1] == "version" else f"{spec[1]}:") + spec[2]
    elif value.startswith('"') and _VERSIONISH.match(value.strip('"')):
        return entry["name"], value.strip('"')
    return None


def _toml(
    path: str, added: list[tuple[int, str]], ecosystem: str, places: dict | None = None
) -> list[Dependency]:
    found = []
    for number, text in added:
        place = places.get(number) if places else None
        if not _is_dependency_place(place, text):
            continue
        requirements = _pep508_strings(text, place) if ecosystem == "pypi" else None
        if requirements is not None:
            for match in filter(None, map(_PEP508.match, requirements)):
                found.append(Dependency("pypi", match["name"], match["spec"].strip(), path, number))
            continue
        entry = _toml_entry(text)
        if entry:
            found.append(Dependency(ecosystem, entry[0], entry[1], path, number))
    return found


def _go(path: str, added: list[tuple[int, str]]) -> list[Dependency]:
    found = []
    for number, text in added:
        match = _GO_REQUIRE.match(text)
        if match and not text.lstrip().startswith(("module", "go ", "//")):
            found.append(Dependency("go", match["name"], match["spec"], path, number))
    return found


def _terraform(root: Path | None, path: str, added: list[tuple[int, str]]) -> list[Dependency]:
    """Modules and providers whose block or source line the change adds."""
    try:
        text = (root / path).read_text(encoding="utf-8") if root else ""
    except (OSError, UnicodeDecodeError):
        return []
    new = {n for n, _ in added}
    found = []
    for block in terraform.read(text):
        if block.kind not in ("module", "provider"):
            continue
        line, source = block.attributes.get("source", (block.line, ""))
        source = _without_user(source)
        if block.kind == "provider" and not source:
            source = f"hashicorp/{block.name}"  # Terraform's default namespace
        if not source or terraform.is_local(source) or not new & {block.line, line}:
            continue
        version = block.attributes.get("version", (0, ""))[1]
        registry = terraform.is_registry(source)
        name = terraform.address(source) if registry else source
        found.append(Dependency(f"terraform-{block.kind}", name, version if registry else source,
                                path, line))  # fmt: skip
    return found


def _places(root: Path | None, path: str) -> dict | None:
    try:
        return toml_places((root / path).read_text(encoding="utf-8")) if root else None
    except OSError:
        return None


def added_dependencies(changes: list[FileChange], root: Path | None = None) -> list[Dependency]:
    """New dependencies in the diff. With ``root``, TOML files are read in full so
    only real dependency tables count (not project URLs, keywords or classifiers)."""
    found: list[Dependency] = []
    for change in changes:
        if change.deleted or not change.added:
            continue
        name = PurePosixPath(change.path).name
        if name == "package.json":
            found += _json_deps(change.path, change.added)
        elif re.match(r"requirements.*\.(txt|in)$", name):
            found += _requirements(change.path, change.added)
        elif name == "pyproject.toml":
            found += _toml(change.path, change.added, "pypi", _places(root, change.path))
        elif name == "Cargo.toml":
            found += _toml(change.path, change.added, "crates", _places(root, change.path))
        elif name == "go.mod":
            found += _go(change.path, change.added)
        elif name.endswith(terraform.SUFFIXES):
            found += _terraform(root, change.path, change.added)
    return found


# --- offline checks -----------------------------------------------------------


def _is_source(spec: str) -> bool:
    return bool(
        re.match(
            r"^(git[:+@]|https?:|file:|github:|link:|path:|url:|s3::|gcs::|hg::|"
            r"(github\.com|bitbucket\.org)/|\.{0,2}/)",
            spec,
        )
    )


def unpinned(
    changes: list[FileChange], config: Config, *, added: list[Dependency] | None = None
) -> list[Finding]:
    severity = config.severity("dependency-unpinned")
    if added is None:
        added = added_dependencies(changes, config.root)
    return [
        Finding(
            "dependency-unpinned",
            severity,
            f"`{dep.name}` has no version limit, so any future release installs",
            dep.path,
            dep.line,
            "give a version range, and commit the lockfile",
        )
        for dep in added
        if dep.ecosystem != "go"
        and not _is_source(dep.spec)
        and dep.spec.strip() in ("", "*", "latest", "x")
    ] + [
        Finding(
            "dependency-unpinned",
            severity,
            f"`{dep.name}` has no ?ref=, so it follows whatever the default branch holds",
            dep.path,
            dep.line,
            "pin it to a tag or commit with ?ref=, or use a versioned registry module",
        )
        for dep in added
        if dep.ecosystem == "terraform-module" and _is_source(dep.spec) and "ref=" not in dep.spec
    ]


def sources(
    changes: list[FileChange], config: Config, *, added: list[Dependency] | None = None
) -> list[Finding]:
    severity = config.severity("dependency-source")
    if added is None:
        added = added_dependencies(changes, config.root)
    return [
        Finding(
            "dependency-source",
            severity,
            f"`{dep.name}` comes from git, a URL or a path, not the registry",
            dep.path,
            dep.line,
            "use a published, versioned release; if you must, pin to a commit or tag",
        )
        for dep in added
        if _is_source(dep.spec) and not _pinned_terraform_module(dep)
    ]


def _pinned_terraform_module(dep: Dependency) -> bool:
    """A git module pinned to a tag or commit: the usual way to share internal Terraform
    modules without a private registry, and already what the fix asks for."""
    return dep.ecosystem == "terraform-module" and "ref=" in dep.spec


def lockfile_drift(
    changes: list[FileChange], config: Config, *, added: list[Dependency] | None = None
) -> list[Finding]:
    severity = config.severity("lockfile-drift")
    changed = {c.path for c in changes}
    findings = []
    if added is None:
        added = added_dependencies(changes, config.root)
    # Terraform locks providers only, in the folder of the configuration.
    for manifest in sorted({d.path for d in added if d.ecosystem != "terraform-module"}):
        folder = PurePosixPath(manifest).parent
        name = PurePosixPath(manifest).name
        locks = (".terraform.lock.hcl",) if name.endswith(".tf") else LOCKFILES.get(name, ())
        present = [str(folder / lock) for lock in locks if (config.root / folder / lock).exists()]
        if present and not changed.intersection(present):
            findings.append(
                Finding(
                    "lockfile-drift",
                    severity,
                    f"new dependencies but {PurePosixPath(present[0]).name} did not change",
                    manifest,
                    fix="run the package manager install so the lockfile records them",
                )
            )
    return findings


# --- online checks ------------------------------------------------------------

Fetcher = Callable[[str], "dict | None"]  # URL -> JSON, None for not found
NOT_LOOKED_UP = "not looked up: "
_AT_ONCE = 8
_MOST_FAILURES = 10  # at one registry, before it is asked no more
# The setting that names each registry, and keys of which one is in every answer of its own.
_REGISTRIES = {
    "pypi": ("pypi_url", ("info", "releases")),
    "npm": ("npm_url", ("name", "versions", "time")),
    "crates": ("crates_url", ("crate",)),
    "go": ("go_proxy", ("Version",)),
    "terraform-module": ("terraform_registry", ("modules", "versions")),
    "terraform-provider": ("terraform_registry", ("modules", "versions")),
}
_KNOWN = "a person can list it in [deps] known"


def _origin(url: str) -> tuple[str, str | None, int | None]:
    parts = urllib.parse.urlsplit(url)
    return parts.scheme, parts.hostname, parts.port or {"http": 80, "https": 443}.get(parts.scheme)


class _SameHost(urllib.request.HTTPRedirectHandler):
    """Follows no redirect to another scheme, host or port: a private name stays where the
    project sends it. One that is not followed is raised as the answer it came with."""

    def redirect_request(self, req, *answer):  # the last one is the new address
        if _origin(req.full_url) != _origin(answer[-1]):
            return None
        return super().redirect_request(req, *answer)


def fetch_json(url: str, timeout: float = 10.0) -> dict | None:
    request = urllib.request.Request(url, headers={"User-Agent": "clerk-of-works"})
    try:
        with urllib.request.build_opener(_SameHost).open(request, timeout=timeout) as response:
            data = json.loads(response.read().decode("utf-8"))
            if data is None:  # which here means that the package is not there
                raise ValueError("the answer is null")
            return data
    except urllib.error.HTTPError as exc:
        exc.close()
        if exc.code in (404, 410):
            return None
        raise


def _first_release(ecosystem: str, data: dict) -> datetime | None:
    """None where the registry does not say. The Go proxy dates only the newest version."""
    stamps: list[str] = []
    if ecosystem == "pypi":
        for files in data.get("releases", {}).values():
            stamps += [f.get("upload_time_iso_8601", "") for f in files]
    elif ecosystem == "npm":
        stamps = [data.get("time", {}).get("created", "")]
    elif ecosystem == "crates":
        stamps = [data.get("crate", {}).get("created_at", "")]
    parsed = [datetime.fromisoformat(s.replace("Z", "+00:00")) for s in stamps if s]
    return min((d if d.tzinfo else d.replace(tzinfo=UTC) for d in parsed), default=None)


def _address(ecosystem: str, config: Config) -> str:
    return config.section("deps")[_REGISTRIES[ecosystem][0]].rstrip("/")


def _url(ecosystem: str, name: str, config: Config) -> str:
    registries = config.section("deps")
    quoted = urllib.parse.quote(name, safe="@/" if ecosystem == "npm" else "")
    if ecosystem == "pypi":
        return f"{registries['pypi_url'].rstrip('/')}/pypi/{quoted}/json"
    if ecosystem == "npm":
        return f"{registries['npm_url'].rstrip('/')}/{quoted.replace('/', '%2F')}"
    if ecosystem == "crates":
        return f"{registries['crates_url'].rstrip('/')}/api/v1/crates/{quoted}"
    if ecosystem.startswith("terraform"):
        # The registry protocols' version lists, which any Terraform registry serves.
        kind = "modules" if ecosystem == "terraform-module" else "providers"
        parts = name.split("/")
        parts = parts[1:] if "." in parts[0] else parts  # registry.terraform.io/...
        address = "/".join(urllib.parse.quote(p, safe="") for p in parts)
        return f"{registries['terraform_registry'].rstrip('/')}/v1/{kind}/{address}/versions"
    return f"{registries['go_proxy'].rstrip('/')}/{name.lower()}/@latest"


def _private(dep: Dependency) -> bool:
    """A Terraform address on another host, such as a private registry: not ours to look up."""
    if not dep.ecosystem.startswith("terraform"):
        return False
    parts = dep.name.split("/")
    hosted = len(parts) == (4 if dep.ecosystem == "terraform-module" else 3)
    return hosted and parts[0] != "registry.terraform.io"


@dataclass(frozen=True)
class _Item:
    """A package that the change adds, or a file whose packages are not known."""

    name: str
    path: str
    line: int = 0
    ecosystem: str = ""
    host: str = ""  # the other registry that a lockfile names
    aside: str = ""  # why it is left out on purpose
    failed: str = ""  # why it could not be looked up

    @property
    def key(self) -> tuple[str, str]:
        return self.ecosystem, locks.plain(self.ecosystem, self.name)


_FROM_A_PLACE = "it comes from git, a URL or a path, not a registry"


def _from_lines(change: FileChange, root: Path) -> Iterator[_Item]:
    """What the line reader finds: Go, Terraform, and any change made by hand."""
    for dep in added_dependencies([change], root):
        aside = _FROM_A_PLACE if _is_source(dep.spec) else ""
        aside = aside or ("it is on another Terraform registry" if _private(dep) else "")
        yield _Item(dep.name, dep.path, dep.line, dep.ecosystem, aside=aside)


def _new_data(change: FileChange, root: Path) -> bytes:
    if change.entry.is_link:
        raise ValueError("it is a link")
    try:
        return git.read_blob(root, change.entry.new_id)
    except git.GitError:  # not committed yet, so git may not hold it
        return (root / change.path).read_bytes()


def _why(exc: Exception) -> str:
    said = str(exc) if isinstance(exc, ValueError) else "it has another shape than expected"
    return f"the file could not be read: {said[:120]}"


def _from_file(change: FileChange, root: Path) -> list[_Item]:
    """What a file that is read whole names now and did not name where the branch began."""
    try:
        data = _new_data(change, root)
        now = [p for p in locks.listed(change.path, data) if p.host is not None]
    except (*locks.UNREADABLE, OSError) as exc:
        return [_Item(change.path, change.path, failed=_why(exc))]
    try:
        before = locks.listed(change.path, git.read_blob(root, change.entry.old_id))
    except (*locks.UNREADABLE, git.GitError):  # or there was none: every name counts
        before = []
    old = {(p.aside, locks.plain(p.ecosystem, p.name)) for p in before if p.host is not None}
    added = {number for number, _ in change.added}
    items: dict[tuple, _Item] = {}
    for package in now:
        key = (package.aside, locks.plain(package.ecosystem, package.name))
        if key in old or (key in items and not package.host):
            continue
        line = package.line or locks.line_of(change.path, data, package.name, added)
        aside = _FROM_A_PLACE if package.aside else ""
        items[key] = _Item(
            package.name, change.path, line, package.ecosystem, package.host, aside=aside
        )
    return list(items.values())


def _items(change: FileChange, root: Path) -> list[_Item]:
    if change.deleted:
        return []
    if change.entry is None:
        return list(_from_lines(change, root))
    if locks.reads(change.path):
        return _from_file(change, root)
    if locks.unread(change.path) and change.entry.old_id != change.entry.new_id:
        return [_Item(change.path, change.path, aside="this kind of file is not read")]
    by_line = change.path.endswith(terraform.SUFFIXES) or change.path.split("/")[-1] == "go.mod"
    if by_line and change.binary:
        return [_Item(change.path, change.path, failed="git does not show the file as text")]
    old = {d.name for d in _go(change.path, [(0, text) for text in change.removed])}
    return [i for i in _from_lines(change, root) if i.ecosystem != "go" or i.name not in old]


def _known(item: _Item, config: Config) -> bool:
    names = {item.name.lower(), item.key[1].lower()}
    globs = [g.lower() for g in config.section("deps")["known"]]
    globs += [locks.plain("pypi", g) for g in globs if item.ecosystem == "pypi"]
    return any(fnmatchcase(name, glob) for name in names for glob in globs)


def _cannot_ask(item: _Item, config: Config) -> str:
    """Why the registry that the settings name is not the one to ask, or "". What is said
    never holds the address itself, which may hold a login."""
    setting = _REGISTRIES[item.ecosystem][0]
    address = _address(item.ecosystem, config)
    if item.host and address == DEFAULTS["deps"][setting]:
        return f"it comes from the registry {item.host}, and [deps] {setting} does not name one"
    if "@" in address:
        return f"the address in [deps] {setting} holds a login, which a lookup cannot use"
    try:
        scheme, host, _ = _origin(address)
    except ValueError:
        scheme = host = ""
    if scheme not in ("http", "https") or not host:
        return f"[deps] {setting} is not a web address"
    return ""


@dataclass(frozen=True)
class _Answer:
    exists: bool = False
    first: datetime | None = None
    failed: str = ""
    unasked: bool = False  # the registry had failed too often by then


def _reason(exc: Exception) -> str:
    """Why there is no answer, never with the address, which some errors quote."""
    if isinstance(exc, urllib.error.HTTPError):
        moved = ", which sends the lookup to another address" if 300 <= exc.code < 400 else ""
        return f"answered {exc.code}{moved}"
    if isinstance(exc, OSError):
        cause = getattr(exc, "reason", exc)
        return f"could not be reached: {getattr(cause, 'strerror', None) or cause}"
    return "gave no usable answer"


def _ask(items: list[_Item], config: Config, fetch: Fetcher) -> list[_Answer]:
    failures: Counter[str] = Counter()  # a count lost between threads costs one more lookup

    def one(item: _Item) -> _Answer:
        registry = _address(item.ecosystem, config)
        if failures[registry] >= _MOST_FAILURES:
            return _Answer(unasked=True)
        try:
            data = fetch(_url(item.ecosystem, item.name, config))
            if data is None:
                return _Answer()
            if all(data.get(key) is None for key in _REGISTRIES[item.ecosystem][1]):
                raise ValueError("not a registry's own answer")
            return _Answer(exists=True, first=_first_release(item.ecosystem, data))
        except (*locks.UNREADABLE, OSError, http.client.HTTPException) as exc:
            failures[registry] += 1
            return _Answer(failed=_reason(exc))

    with ThreadPoolExecutor(_AT_ONCE) as pool:
        return list(pool.map(one, items))


@dataclass
class Lookup:
    findings: list[Finding]
    found: int = 0
    missing: int = 0
    left_out: int = 0

    def leave(self, severity: str, why: str, fix: str, at: _Item, count: int = 1) -> None:
        """Say that ``count`` packages, or files, were not looked up."""
        self.left_out += count
        why = f"{NOT_LOOKED_UP}{why}"
        self.findings.append(Finding("dependency-missing", severity, why, at.path, at.line, fix))

    def summary(self) -> str:
        if not (self.missing or self.left_out):
            some = f"{self.found} added packages looked up, all found"
            return some if self.found else "0 new dependencies checked, all found"
        counts = [
            (self.found, f"{self.found} added packages found"),
            (self.missing, f"{self.missing} missing"),
            (self.left_out, f"{self.left_out} not looked up"),
        ]
        return ", ".join(text for count, text in counts if count)


def without_base() -> Lookup:
    """For CI, where the branch's own settings could name the branch as its own base."""
    why = "in CI, `clerk deps` needs --base to know what the change adds, and whose settings count"
    fix = "run `clerk deps --base <the branch this merges into>`"
    result = Lookup([])
    result.leave("block", why, fix, _Item("", ""))
    return result


def unsettled(config: Config) -> str:
    """Why the settings do not say for sure which registry may be asked, or ""."""
    if any(problem.severity == "block" for problem in config.problems):
        return "the config has a mistake, so [deps] may not name the registry it should"
    if config.ref:
        start = git.merge_base(config.root, config.ref, "HEAD")
        old, new = (load(config.root, ref=ref).section("deps") for ref in (start, "HEAD"))
        if old != new:
            return "this branch changes [deps], and the settings it is judged by do not have that"
    return ""


def _collect(changes: list[FileChange], config: Config) -> tuple[list[_Item], list[_Item]]:
    """(what to ask a registry about; what is not looked up, and why), each name once"""
    ask: dict[tuple, _Item] = {}
    rest: dict[tuple, _Item] = {}
    for item in [i for change in changes for i in _items(change, config.root)]:
        if item.ecosystem and not item.aside and _known(item, config):
            item = replace(item, aside="[deps] known lists it")
        if item.aside or item.failed:
            rest.setdefault(item.key, item)
        elif item.key not in ask:
            ask[item.key] = item
        elif item.host:  # a manifest does not say what its lockfile does
            ask[item.key] = replace(ask[item.key], host=item.host)
    real = {change.path for change in changes if change.entry}  # not the hook's made-up one
    for item in [i for i in ask.values() if i.path in real]:
        _settle(item, ask, rest, config.root)
    return list(ask.values()), list(rest.values())


def _settle(item: _Item, ask: dict[tuple, _Item], rest: dict[tuple, _Item], root: Path) -> None:
    """Corrects ``ask`` by what the lockfiles beside a manifest say of the package."""
    said = locks.beside(root, item.path)
    hosts = {p.host for p in said if (p.ecosystem, locks.plain(p.ecosystem, p.name)) == item.key}
    # The project's own, as its lockfile says, or a URL that the manifest names.
    if hosts == {None} or (item.host and item.key in rest):
        del ask[item.key]
    elif not item.host and (others := sorted(filter(None, hosts))):
        ask[item.key] = replace(item, host=others[0])


def look_up(
    changes: list[FileChange],
    config: Config,
    fetch: Fetcher = fetch_json,
    required: bool = False,
    refused: str = "",
) -> Lookup:
    """Check that every package the change adds exists and is not brand new. ``required``
    makes one that could not be looked up a block. With ``refused``, nobody is asked."""
    severity = "block" if required else "warn"
    ask, rest = _collect(changes, config)
    result = Lookup([])
    for item in rest:
        level = NOTICE if item.aside else severity
        fix = "repair the file, or rename it if it lists no packages"
        fix = "check by hand what it adds" if item.aside else fix
        result.leave(level, f"`{item.name}`: {item.aside or item.failed}", fix, item)
    if refused and ask:
        why = f"{len(ask)} added packages, such as `{ask[0].name}`: {refused}"
        fix = "merge a right [deps] first, in a change of its own"
        result.leave(severity, why, fix, _Item("", CONFIG_PATH.as_posix()), len(ask))
        return result
    able = []
    for item in ask:
        if why := _cannot_ask(item, config):
            setting = _REGISTRIES[item.ecosystem][0]
            fix = f"name a registry that needs no login in [deps] {setting}, or {_KNOWN}"
            result.leave(severity, f"`{item.name}`: {why}", fix, item)
        else:
            able.append(item)
    _judge(able, _ask(able, config, fetch), config, severity, result)
    return result


def _judge(
    items: list[_Item], answers: list[_Answer], config: Config, severity: str, result: Lookup
) -> None:
    """Adds what the registries said to ``result``."""
    now = datetime.now(UTC)
    unasked: dict[str, list[_Item]] = {}
    for item, answer in zip(items, answers, strict=True):
        host = _origin(_address(item.ecosystem, config))[1]
        if answer.unasked:
            unasked.setdefault(str(host), []).append(item)
        elif answer.failed:
            why = f"could not check `{item.name}`: {host} {answer.failed}"
            setting = _REGISTRIES[item.ecosystem][0]
            fix = f"check the network and [deps] {setting}, then run it again; "
            fix += f"if the package is private, {_KNOWN}"
            result.leave(severity, why, fix, item)
        elif not answer.exists:
            result.missing += 1
            why = f"`{item.name}` does not exist on the {item.ecosystem} registry at {host}"
            fix = "check the name: AI tools invent package names that attackers then register; "
            fix += f"if it is private, {_KNOWN}"
            finding = config.finding("dependency-missing", why, fix, item.path, item.line)
            result.findings.append(finding)
        else:
            result.found += 1
            age = max((now - answer.first).days, 0) if answer.first else None
            if age is not None and age < config.section("deps")["min_age_days"]:
                why = f"`{item.name}` was first published {age} days ago"
                fix = "make sure it is the package you meant and who publishes it"
                finding = config.finding("dependency-new", why, fix, item.path, item.line)
                result.findings.append(finding)
    for host, left in unasked.items():
        why = f"{len(left)} more packages, such as `{left[0].name}`: {host} failed too often"
        result.leave(severity, why, "run it again once the registry answers", left[0], len(left))


def verify(changes: list[FileChange], config: Config, fetch: Fetcher = fetch_json) -> list[Finding]:
    """``look_up`` for the agent's hook and the push, which only warn when it could not look
    and say nothing of what is left out on purpose."""
    return [f for f in look_up(changes, config, fetch).findings if f.severity != NOTICE]
