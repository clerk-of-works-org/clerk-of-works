"""Which branch is the project's main one, and what to do when the base branch is not here.

`team.py` compares changes with the base branch, and `setup.py` writes its name into what
`clerk init` makes. Both ask here. Nothing here guesses.
"""

from __future__ import annotations

import re
from pathlib import Path

from clerk_of_works import git

# The names that Clerk writes into a file: GitHub and Azure read other characters as patterns.
PLAIN = re.compile(r"[A-Za-z0-9._/-]+")
# How a name starts that says itself where git finds it, whatever the remotes are called.
_PLACES = ("refs/", "heads/", "tags/", "remotes/", "origin/")
_SETTING = "under `[team]` in .clerk/config.toml"


def _advisable(name: str) -> bool:
    """Whether ``name`` may stand in advice, which people and agents paste into a shell."""
    return bool(PLAIN.fullmatch(name)) and not name.startswith("-")


def remotes(root: Path) -> list[str]:
    return git.run(root, "remote", check=False).split()


def from_git(root: Path, remote: str, there: list[str]) -> str:
    """The main branch as git tells it, or "". Never a guess from the branch that somebody
    stands on, which may be a feature. ``there`` is every remote."""
    noted = f"refs/remotes/{remote}/"
    branch = git.run(root, "symbolic-ref", "-q", f"{noted}HEAD", check=False).strip()
    if branch.startswith(noted) and git.succeeds(root, "show-ref", "--verify", "-q", branch):
        return branch.removeprefix(noted)
    if there:
        return ""
    refs = git.run(root, "for-each-ref", "--format=%(refname)", "refs/heads", check=False)
    unborn = git.run(root, "symbolic-ref", "-q", "HEAD", check=False)
    [first, *others] = [r.removeprefix("refs/heads/") for r in (refs or unborn).split()] or [""]
    usual = git.run(root, "config", "--get", "init.defaultBranch", check=False).strip()
    return first if not others and first in ("main", "master", usual) else ""


def find(root: Path, name: str, remote: str, named: bool = False) -> str:
    """The ref to compare with for the base ``name``, or "" if it is not here.

    The remote's copy comes first. A name with a slash is looked for there only if it comes
    from the config (not ``named`` by `--base`) and does not say itself where it is: else
    whoever pushes a branch called `origin/main` would replace the base.
    """
    on_remote = "/" not in name
    if not on_remote and not named:
        on_remote = not name.startswith((*_PLACES, *(f"{r}/" for r in remotes(root))))
    for candidate in (f"{remote}/{name}", name) if on_remote else (name,):
        if git.run(root, "rev-parse", "--verify", "-q", candidate, check=False).strip():
            return candidate
    return ""


def fix(root: Path, name: str, remote: str, named: bool = False) -> str:
    """How to put it right that ``find`` finds nothing; "" while nothing has a commit."""
    if named:
        return "run `git fetch`, or name a branch or commit that is here"
    places = ("refs/heads", "refs/remotes", "refs/tags")  # a clone of a tag has no branch
    if not git.run(root, "for-each-ref", "--count=1", *places, check=False):
        return ""
    there = remotes(root)
    told = from_git(root, remote, there)
    if told != name and _advisable(told):
        return f'set `base = "{told}"` {_SETTING}'
    advice = f"set `base` to your main branch {_SETTING}"
    command = _fetch(root, name, remote, there)
    return f"{advice}; if `{name}` is right, run `{command}`" if command else advice


def _fetch(root: Path, name: str, remote: str, there: list[str]) -> str:
    """The command that brings the base here, also in a clone of one branch; "" if none does."""
    name = name.removeprefix("refs/").removeprefix("remotes/")
    # A base such as `upstream/main` is looked for there, whatever remote this branch has.
    owner = max((r for r in there if name.startswith(f"{r}/")), key=len, default=remote)
    branch = name.removeprefix(f"{owner}/")
    if owner not in there or branch.startswith(_PLACES):
        return ""
    if not (_advisable(owner) and _advisable(branch)):
        return ""
    command = f"git fetch {owner} {branch}:refs/remotes/{owner}/{branch}"
    shallow = git.run(root, "rev-parse", "--is-shallow-repository", check=False).strip()
    # Without its history, the two branches would share no commit.
    return f"git fetch --unshallow {owner} && {command}" if shallow == "true" else command
