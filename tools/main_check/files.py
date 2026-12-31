"""List every file of a commit by its kind, so that a person can check the lists in the settings.

python3 -m tools.main_check.files --settings tools/main_check/config.toml --checkout . \\
    [--commit <commit>]

A file of two kinds stands under both. See README.md.
"""

import argparse
import sys
from pathlib import Path

from tools.main_check.change import CHECKS, JUDGE, NO_LIST, ORDINARY, TESTS, Change, kinds, quoted
from tools.main_check.cli import say
from tools.main_check.rule import COULD_NOT, EXITS
from tools.main_check.settings import Trouble, load


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="List every file of a commit by its kind.")
    parser.add_argument("--settings", type=Path, required=True)
    parser.add_argument("--checkout", type=Path, required=True, help="its git holds the commit")
    parser.add_argument("--commit", default="HEAD")
    options = parser.parse_args(arguments)
    found: dict[str, list[str]] = {kind: [] for kind in (NO_LIST, CHECKS, JUDGE, TESTS, ORDINARY)}
    try:
        settings = load(options.settings)
        for path in Change(options.checkout, "", options.commit).paths():
            for kind in kinds(path, settings):
                found[kind].append(quoted(path))
    except Trouble as error:
        say(f"{COULD_NOT} {error}")
        return EXITS[COULD_NOT]
    for kind, paths in found.items():
        say(f"{kind}: {len(paths)}", *(f"- {path}" for path in paths))
    return 0


if __name__ == "__main__":
    sys.exit(main())
