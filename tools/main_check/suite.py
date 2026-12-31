"""Run a change's tests as main's settings say, and tell whether they ran and passed.

python3 -m tools.main_check.suite --settings tools/main_check/config.toml --change <folder>

Run it from main's checkout. It exits 0 only if every command does and at least one test ran.
"""

import argparse
import os
import re
import shlex
import subprocess
import sys
from pathlib import Path

from tools.main_check.cli import say
from tools.main_check.settings import Trouble, load


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run a change's tests as main's settings say.")
    parser.add_argument(
        "--settings", type=Path, required=True, help="main's copy, never a change's"
    )
    parser.add_argument("--change", type=Path, required=True, help="the folder the change is in")
    options = parser.parse_args(arguments)
    try:
        ran = run(options.settings, Path.cwd().resolve(), options.change.resolve())
    except Trouble as error:
        say(f"no pass: {error}")
        return 1
    say(f"tests that ran: {ran}")
    return 0


def run(settings: Path, main: Path, change: Path) -> int:
    """How many of the change's tests ran, all of them well. Anything else is a Trouble."""
    suite = load(settings).suite
    if suite is None:
        raise Trouble("the settings have no table `suite`, so no tests ran")
    folders = {"main": str(main), "change": str(change)}
    # In main's folder: in the change's, a tool would read the change's settings.
    for command in suite.prepare:
        _run(command, main, folders)
    counts = re.findall(suite.count, _run(suite.tests, change, folders), re.MULTILINE)
    if not counts:
        raise Trouble("the tests did not say how many ran")
    if not (counts[-1].isdecimal() and int(counts[-1])):
        raise Trouble("the tests did not say that at least one ran")
    return int(counts[-1])


def _run(command: str, where: Path, folders: dict[str, str]) -> str:
    """What the command printed, shown as it came. No shell reads the command, and the folders
    go in after the split, so that a space in one splits nothing."""
    words = [
        re.sub(r"\{(main|change)\}", lambda name: folders[name[1]], word)
        for word in shlex.split(command)
    ]
    path = os.pathsep.join((os.path.join(folders["main"], ".venv", "bin"), os.environ["PATH"]))
    say(f"$ {command}")
    try:
        started = subprocess.Popen(
            words,
            cwd=where,
            env=os.environ | {"PATH": path},
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
        )
    except OSError as error:
        raise Trouble(f"a command could not start ({type(error).__name__})") from None
    out = b""
    with started:
        while part := started.stdout.read1():
            sys.stdout.buffer.write(part)
            sys.stdout.flush()
            out += part
    if started.returncode:
        raise Trouble(f"a command ended with exit code {started.returncode}")
    # So that `$` in the pattern of `count` finds the end of a line that ends as on Windows.
    return out.decode("utf-8", "backslashreplace").replace("\r\n", "\n")


if __name__ == "__main__":
    sys.exit(main())
