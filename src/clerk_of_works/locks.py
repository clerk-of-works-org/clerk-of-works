"""Which packages a manifest or lockfile names, read whole, for `clerk deps`.

The offline checks read only added lines (see ``deps``). A lookup must not miss a package
because of how its file is laid out, so these files are parsed. A file that cannot be read,
or has another shape, raises one of ``UNREADABLE``: it is never read as one with no packages.
"""

from __future__ import annotations

import contextlib
import functools
import json
import re
import tomllib
import urllib.parse
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

UNREADABLE = (ValueError, TypeError, AttributeError, KeyError, RecursionError)


@dataclass(frozen=True)
class Listed:
    """One package that a file names."""

    ecosystem: str
    name: str
    line: int = 0  # 0: not known yet, see ``line_of``
    # The registry it comes from, where the file names another than the public one. None in a
    # lockfile for one from no registry: git, a path, a link or the project itself.
    host: str | None = ""
    aside: bool = False  # from git, a URL or a path, so there is no registry to ask


_PUBLIC = re.compile(
    r"(pypi\.org|files\.pythonhosted\.org|registry\.npmjs\.org|registry\.yarnpkg\.com"
    r"|index\.crates\.io|github\.com/rust-lang/crates\.io-index)(/|$)"
)
_REQUIREMENT = re.compile(r"([A-Za-z0-9][\w.-]*)\s*(\[[^\]]*\])?\s*(@|[(<>=!~;,]|$)")
_FROM_A_PLACE = re.compile(r"[/\\@]|^\.|\.(whl|zip|tar\.gz)$")
_NOT_NPM = re.compile(r"(?!npm:|catalog:)[a-z+]+:|git@|[.~]*/|[^@\s/]+/", re.I)
_NPM_ALIAS = re.compile(r"npm:(@?[^@]+)(@|$)")
_VERSION = re.compile(r"[\^~<>=*]|v?\d+(\.[\dx*]+)*$|v?\d+\.\d+\.\d+[-+ ]")
_UNREAD = re.compile(
    r"(yarn\.lock|pnpm-lock\.yaml|bun\.lockb?|\.terraform\.lock\.hcl|pylock\.(.+\.)?toml"
    r"|Pipfile(\.lock)?|Gemfile(\.lock)?|composer\.(json|lock))"
)


def plain(ecosystem: str, name: str) -> str:
    """The name as its registry compares it."""
    return re.sub(r"[-_.]+", "-", name).lower() if ecosystem == "pypi" else name


def _other_host(url: str) -> str | None:
    """The host in a lockfile's address, "" for a public registry, or None for a path."""
    try:
        parts = urllib.parse.urlsplit(url)
    except ValueError:  # whose words may quote a login
        raise ValueError("an address in it is not valid") from None
    if not parts.netloc:
        return None
    host = parts.netloc.rpartition("@")[2].lower().removesuffix(":443")
    return "" if _PUBLIC.match(host + parts.path) else host


# --- lockfiles ----------------------------------------------------------------


def _uv(package: dict) -> str | None:
    return _other_host(package.get("source", {"registry": "https://pypi.org"}).get("registry", ""))


def _poetry(package: dict) -> str | None:
    source = package.get("source")
    if not source:
        return ""
    return _other_host(source["url"]) if source["type"] == "legacy" else None


def _pdm(package: dict) -> str | None:
    return None if {"git", "path", "url"} & set(package) else ""


def _cargo_lock(package: dict) -> str | None:
    kind, _, url = package.get("source", "").partition("+")
    return _other_host(url) if kind in ("registry", "sparse") else None


_TOML_LOCKS = {
    "uv.lock": ("pypi", _uv),
    "poetry.lock": ("pypi", _poetry),
    "pdm.lock": ("pypi", _pdm),
    "Cargo.lock": ("crates", _cargo_lock),
}


def _toml_lock(name: str, text: str) -> Iterator[Listed]:
    ecosystem, host_of = _TOML_LOCKS[name]
    for package in tomllib.loads(text).get("package", []):
        yield Listed(ecosystem, package["name"], host=host_of(package))


def _npm_lock(text: str) -> Iterator[Listed]:
    data = json.loads(text)
    if "packages" not in data:
        raise ValueError("it has no `packages`, as in lockfile version 1")
    for place, package in data["packages"].items():
        inside, _, name = place.rpartition("node_modules/")
        resolved = package.get("resolved") or ""
        if not (inside or place.startswith("node_modules/")):
            continue  # the project itself, or a folder of its workspace
        elsewhere = package.get("link") or re.match(r"git|file:", resolved, re.I)
        host = None if elsewhere else _other_host(resolved) if resolved else ""
        yield Listed("npm", package.get("name") or name, host=host)


# --- manifests ----------------------------------------------------------------


def _package_json(text: str) -> Iterator[Listed]:
    data = json.loads(text)
    for kind in ("", "dev", "peer", "optional"):
        table = data.get(f"{kind}Dependencies" if kind else "dependencies", {})
        for name, spec in table.items():
            alias = _NPM_ALIAS.match(spec)
            if alias and (alias[2] or not _VERSION.match(alias[1])):
                yield Listed("npm", alias[1])
            elif not spec.startswith(("workspace:", "file:", "link:")):
                yield Listed("npm", name, aside=bool(_NOT_NPM.match(spec)))


def _requirement(text: str, line: int = 0) -> Listed | None:
    """What one requirement names; None for an option, which names no package."""
    text = re.sub(r"(^|\s)#.*", "", text).strip()
    text = re.sub(r"^(-e|--editable)[\s=]+", "", text)
    if not text or text.startswith("-"):
        return None
    text = re.split(r"\s--?[a-z]", text)[0].rstrip("\\ ")  # such as --hash
    named = _REQUIREMENT.match(text)
    if _FROM_A_PLACE.search(text.partition(";")[0].strip()):
        # Without what may hold a login: a user before the host, or a query.
        address = re.split(r"[?#]", re.sub(r"//[^/]*@", "//", text))[0]
        return Listed("pypi", named[1] if named and named[3] == "@" else address, line, aside=True)
    if not named:
        raise ValueError(f"line {line} is not a requirement" if line else "a requirement is odd")
    return Listed("pypi", named[1], line)


def _requirements(text: str) -> Iterator[Listed]:
    before = ""
    for number, line in enumerate(text.splitlines(), start=1):
        if not before.endswith("\\") and (found := _requirement(line, number)):
            yield found
        before = "" if line.lstrip().startswith("#") else line.rstrip()


def _origin(specs: object) -> str:
    """Where a uv source or a Poetry dependency says that the package comes from: "place",
    "workspace", or "" for a registry."""
    tables = [s for s in (specs if isinstance(specs, list) else [specs]) if isinstance(s, dict)]
    if any(t.get("workspace") for t in tables):
        return "workspace"
    places = [t for t in tables if {"git", "url", "path", "file"} & set(t)]
    return "place" if places and places == tables else ""


def _pyproject(text: str) -> Iterator[Listed]:
    data = tomllib.loads(text)
    project, tool = data.get("project", {}), data.get("tool", {})
    uv, pdm, poetry = (tool.get(name, {}) for name in ("uv", "pdm", "poetry"))
    tables = [poetry, *poetry.get("group", {}).values()]
    kinds = ("dependencies", "dev-dependencies", "requires-plugins")
    named = [t.get(k, {}) for t in tables for k in kinds]
    envs = tool.get("hatch", {}).get("envs", {}).values()
    groups: list[Iterable] = [
        data.get("build-system", {}).get("requires", []),
        project.get("dependencies", []),
        *project.get("optional-dependencies", {}).values(),
        *data.get("dependency-groups", {}).values(),
        *(uv.get(f"{k}-dependencies", []) for k in ("dev", "override", "constraint")),
        *pdm.get("dev-dependencies", {}).values(),
        *(env.get(k, []) for env in envs for k in ("dependencies", "extra-dependencies")),
    ]
    origins = {plain("pypi", n): _origin(s) for t in named for n, s in t.items()}
    origins |= {plain("pypi", n): _origin(s) for n, s in uv.get("sources", {}).items()}
    # `app[test]` in the extras of `app` is the project itself, and Poetry lists Python.
    own = {plain("pypi", t["name"]) for t in (project, poetry) if "name" in t} | {"python"}
    # A table in a group includes another group.
    found = [_requirement(item) for group in groups for item in group if not isinstance(item, dict)]
    found += [Listed("pypi", name) for table in named for name in table]
    for package in filter(None, found):
        origin = origins.get(plain("pypi", package.name), "")
        if plain("pypi", package.name) not in own and origin != "workspace":
            yield Listed("pypi", package.name, aside=package.aside or origin == "place")


def _cargo_toml(text: str) -> Iterator[Listed]:
    data = tomllib.loads(text)
    for table in (data, data.get("workspace", {}), *data.get("target", {}).values()):
        kinds = [k for k in table if re.fullmatch(r"((dev|build)[-_])?dependencies", k)]
        for name, spec in ((n, s) for k in kinds for n, s in table[k].items()):
            more = spec if isinstance(spec, dict) else {}
            if not more.get("workspace"):
                index = _other_host(more.get("registry-index", "").rpartition("+")[2])
                host = index or more.get("registry", "").replace("crates-io", "")
                aside = bool({"git", "path"} & set(more))
                yield Listed("crates", more.get("package", name), host=host, aside=aside)


def unread(path: str) -> bool:
    """A file that lists packages, of a kind that nothing here reads."""
    return bool(_UNREAD.fullmatch(PurePosixPath(path).name))


def _reader(path: str):
    file = PurePosixPath(path)
    name = file.name
    if name in _TOML_LOCKS:
        return lambda text: _toml_lock(name, text)
    readers = {
        "package-lock.json": _npm_lock,
        "npm-shrinkwrap.json": _npm_lock,
        "package.json": _package_json,
        "pyproject.toml": _pyproject,
        "Cargo.toml": _cargo_toml,
    }
    folder = name.startswith("constraints") or "requirements" in file.parts[:-1]
    if folder and file.suffix in (".txt", ".in", ".pip"):
        return _requirements
    if "requirements" in name and file.suffix in (".txt", ".in"):
        return _requirements
    return readers.get(name)


def _own_name(file: Path) -> str | None:
    """What a manifest calls its own project, "" if nothing; None for a requirements file."""
    if file.name not in ("package.json", "pyproject.toml", "Cargo.toml"):
        return None
    text = file.read_text(encoding="utf-8-sig")
    data = json.loads(text) if file.suffix == ".json" else tomllib.loads(text)
    tables = (data, data.get("project", {}), data.get("package", {}))
    return next((plain("pypi", t["name"]) for t in tables if "name" in t), "")


@functools.lru_cache(maxsize=64)
def beside(root: Path, path: str) -> list[Listed]:
    """What the lockfiles next to a manifest, or in a folder above it, say of every package.
    One counts as the project's own only if the lockfile is this manifest's: it lies in the
    same folder, or lists this manifest's project as its own too, as for a workspace."""
    found, own = [], None
    with contextlib.suppress(OSError, *UNREADABLE):
        own = _own_name(root / path)
    for folder in PurePosixPath(path).parents:
        for name in (*_TOML_LOCKS, "package-lock.json", "npm-shrinkwrap.json"):
            # One that cannot be read is reported where a change touches it.
            with contextlib.suppress(OSError, *UNREADABLE):
                said = listed(name, (root / folder / name).read_bytes())
                local = {plain("pypi", p.name) for p in said if p.host is None}
                here = own is not None and folder == PurePosixPath(path).parent
                found += [p for p in said if p.host is not None or here or own in local]
    return found


def reads(path: str) -> bool:
    return _reader(path) is not None


def listed(path: str, data: bytes) -> list[Listed]:
    """Every package that the file names, each as often as it does."""
    found = list(_reader(path)(data.decode("utf-8-sig")))
    if not all(p.name and isinstance(p.name, str) for p in found):
        raise TypeError("a package has no name")
    return found


def line_of(path: str, data: bytes, name: str, added: set[int]) -> int:
    """The line that names a package, one that the change adds if there is one."""
    places = {
        ".lock": r'^name\s*=\s*"{}"',
        "npm": r'(node_modules/|"name"\s*:\s*"){}"',
        ".json": r'"{}"\s*:|npm:{}(?![\w-])',
        ".toml": r"""(["'.{,]|^)\s*{}(?=["'\s\[\]<>=!~;(@.]|$)""",
    }
    file = PurePosixPath(path)
    kind = "npm" if file.name in ("package-lock.json", "npm-shrinkwrap.json") else file.suffix
    pattern = re.compile(places[kind].replace("{}", re.escape(name)))
    lines = enumerate(data.decode("utf-8-sig").splitlines(), start=1)
    found = [number for number, line in lines if pattern.search(line)]
    return next((n for n in found if n in added), found[0] if found else 0)
