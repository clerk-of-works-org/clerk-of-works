"""Share the test files between the Windows machines of CI, run one machine's, and judge the times.

`list` and `run` rest on nothing but the test files and tools/windows_times.toml, so machines that
never speak to each other agree on who runs what. `say` only reports, and the `windows` check
decides without it. To bring the times up to date, paste the lines at the end of each machine's
log into that file. Run it with: python tools/windows_tests.py run 1 8
"""

import argparse
import json
import re
import subprocess
import sys
import time
import tomllib
from datetime import datetime
from pathlib import Path

TIMES = Path(__file__).resolve().with_name("windows_times.toml")
UNEVEN = 1.5  # times the average of all machines


def share(machine: int, machines: int) -> list[str]:
    """One machine's files, slowest first. Each file goes to the machine with the least so far."""
    from run_tests import test_files  # here, so that a fault in it cannot silence `say`

    times = tomllib.loads(TIMES.read_text(encoding="utf-8"))
    seconds = {name: times["seconds"].get(name, times["other"]) for name in test_files()}
    if not seconds:
        raise SystemExit("not OK: there are no test files here")
    loads = [0] * machines
    mine = []
    for name in sorted(seconds, key=lambda name: (-seconds[name], name)):
        least = loads.index(min(loads))
        loads[least] += seconds[name]
        if least == machine - 1:
            mine.append(name)
    return mine


def _tell(text: str) -> None:
    """Write it out at once: a machine can be cut off, and its log must hold all until then."""
    sys.stdout.write(f"{text}\n")
    sys.stdout.flush()


def run(files: list[str]) -> int:
    """Run each file in a process of its own, and go on after a failure."""
    took, failed = {}, []
    for name in files:
        _tell(f"running {name}")
        started = time.monotonic()
        module = name.removesuffix(".py").replace("/", ".")
        code = subprocess.run([sys.executable, "-m", "unittest", module], check=False).returncode
        took[name] = int(time.monotonic() - started)
        _tell("")  # a test's output may lack its last newline, and `failed:` must start a line
        if code:
            failed.append(name)
            _tell(f"failed: {name}")
        _tell(f"took {took[name]} s: {name}")
    for name in sorted(took, key=lambda name: -took[name]):
        _tell(f'"{name}" = {took[name]}')
    _tell(f"not OK: {', '.join(failed)}" if failed else f"OK: {len(files)} test files")
    return 1 if failed else 0


def _seconds(job: dict) -> float | None:
    """How long a machine worked, or None if GitHub's answer does not say."""
    if job.get("steps") == []:
        return 0  # it never began: its time is the wait in the queue
    try:
        started, ended = (datetime.fromisoformat(job[k]) for k in ("started_at", "completed_at"))
        return (ended - started).total_seconds()
    except (KeyError, TypeError, ValueError):
        return None


def _machines(path: Path) -> list[tuple[str, str, float | None]]:
    """The name, end and seconds of each Windows machine in GitHub's answer, if it holds any."""
    try:
        jobs = json.loads(path.read_text(encoding="utf-8"))["jobs"]
        return [
            (job["name"], str(job.get("conclusion")), _seconds(job))
            for job in jobs
            if re.fullmatch(r"windows \([0-9]+\)", job["name"])
        ]
    except (OSError, ValueError, KeyError, TypeError, AttributeError, RecursionError):
        return []


def _notice(name: str, ended: str, seconds: float | None, limit: float) -> str:
    """What to say about one machine, or nothing. ``limit`` is in seconds."""
    if seconds is None:
        return f"::warning::{name}: could not read its time. It ended as: {ended}."
    if ended != "success" and seconds >= limit:
        return (
            f"::error::{name} ran out of time: it was stopped after {seconds:.0f} s, and the "
            f"limit is {limit:.0f} s. Look in its log for a line that starts `failed:`, which is "
            "a failed test. With none, bring main in, which runs it once more."
        )
    if ended != "success":
        return f"::error::{name} did not pass. It ended as: {ended}, after {seconds:.0f} s."
    if seconds > limit / 2:
        return f"::warning::{name} took {seconds:.0f} s, more than half its limit of {limit:.0f} s."
    return ""


def say(path: Path, minutes: float) -> list[str]:
    """What the times of a run's Windows machines tell. It never fails, whatever the file holds."""
    machines = _machines(path)
    if not machines:
        return ["::warning::The times of the Windows machines: could not read them."]
    lines = [
        f"{name}: {'no time' if seconds is None else f'{seconds:.0f} s'}, {ended}"
        for name, ended, seconds in machines
    ]
    lines += filter(None, (_notice(*machine, minutes * 60) for machine in machines))
    times = {name: seconds for name, ended, seconds in machines if ended == "success"}
    if len(times) == len(machines) and None not in times.values():
        average = sum(times.values()) / len(times)
        slowest = max(times, key=times.__getitem__)
        if times[slowest] > UNEVEN * average:
            lines.append(
                f"::warning::{slowest} took {times[slowest]:.0f} s, much longer than the others: "
                f"the average is {average:.0f} s. One slow machine can be chance. If it comes "
                f"back, bring tools/{TIMES.name} up to date from the end of each machine's log."
            )
    return lines


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.partition("\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    for name, about in (("list", "print one machine's test files"), ("run", "run them")):
        command = commands.add_parser(name, help=about)
        command.add_argument("machine", type=int, help="which machine, from 1")
        command.add_argument("machines", type=int, help="how many there are")
    command = commands.add_parser("say", help="judge the times of a run's machines")
    command.add_argument("jobs", type=Path, help="a file with GitHub's answer for the run's jobs")
    command.add_argument("--limit", type=float, required=True, help="a machine's, in minutes")
    options = parser.parse_args()
    if options.command == "say":
        _tell("\n".join(say(options.jobs, options.limit)))
        return 0
    if not 1 <= options.machine <= options.machines:
        parser.error(f"there is no machine {options.machine} of {options.machines}")
    files = share(options.machine, options.machines)
    if options.command == "run":
        return run(files)
    for name in files:
        _tell(name)
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(errors="replace")  # an odd name must not stop the report
    sys.exit(main())
