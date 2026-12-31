# Card for #354: the Windows machines share the tests evenly, and CI warns before the time runs out
**Outcome.** CI warns before a Windows machine runs out of time, and says so if one did.

Start: when merged
Merge: Ryan

**It is happening now:** on 30 December a machine was cut off at 20 minutes, on PR #587.

| | Now | After |
| --- | --- | --- |
| A machine passes half its limit | nothing | a warning, and the check stays green |
| A machine is cut off | `windows` failed, no reason | "ran out of time", with the machine's name |
| One machine takes over 1.5 times the average (my number) | nothing | a warning |
| Time of each test file | not shown | in each machine's log |
| New test files | the machines drift apart | they stay about even |

## Must never happen
- **N1.** `windows` turns green although a machine did not pass.
- **N2.** A test file runs on no machine, or on two.
- **N3.** A failed test file counts as a pass.
- **N4.** A warning, or a failure to look, fails the check.
- **N5.** An ordinary failure or cancel is called a time-out, or a time-out is not named.
## Decisions for Ryan
**Merging takes the advice.**
1. **How many machines?** Five, shared evenly, need about 11 minutes each, over half: a warning on every run. (a) **Eight**, about 7 minutes each. Worse: three more places in the queue. **Advice: a.** (b) Five: evener, but always a warning.
2. **Where do the times live?** You asked for the lists in `ci.yml`. (a) **In a file under `tools/`**: you commit the workflow once, and later times come in pull requests that you merge. Worse: agents can draft them. **Advice: a.** (b) In `ci.yml`: every change is yours to commit.
3. **Cut off, and main has not moved?** Engineers may not start a workflow. (a) **The engineer stops and tells you;** you press "Re-run failed jobs". **Advice: a.** (b) It may re-run by itself: a new right.
## What this cannot do
- **Promise even times.** GitHub's machines differ: a slow one can still pass half.
- **Be exact at first.** The first times are my estimate from logs.
- **Act before your commit.**
## Your steps, after the build
1. In `.github/workflows/ci.yml`, replace the jobs `windows-tests` and `windows` with those in `tools/windows-tests.yml`. The `windows` job may then read this repository's runs. *Undo:* revert that commit.
2. On its pull request, look for eight green machines, and times at the end of each log.

## For the engineer
```loop-build
engineer: settings
reviewer: settings
size: warn 320, block 440
first-line: Refs #354
files: tools/windows_tests.py, tools/windows_times.toml, tools/windows-tests.yml, tools/loop/engineer.md, .gitignore, tests/test_card_354.py, .clerk/state/354/
```
Size counts code, documents and task notes, never tests. My throwaway version changed 247 lines. In `tests/test_card_354.py` only the marks come off: delete each `@until_built` line and the line that defines `until_built`. No earlier card's test changes. `Refs`, as the workflow is a person's to commit and the comments hold more. Any other file: stop and ask. Never edit `.github/`. The request recommends models; that line steers and was not followed.
### `tools/windows_tests.py`, standard library only
- **It takes its files from `test_files()` in `tools/run_tests.py`,** by `from run_tests import test_files`, so that Windows and Linux run the same ones. That finds today's 140 and this card's, as the workflow's own pattern does.
- **`list MACHINE OF`** prints that machine's files, one path a line, such as `tests/test_a.py`. Slowest first, by name where equal, each file goes to the machine with the least so far, the first where equal. Each machine works this out alone, so it may rest on nothing but the files and the times: no clock, no random order. A recorded file that is gone is left out.
- **`run MACHINE OF`** runs each in a process of its own (`python -m unittest tests.test_a`) and goes on after a failure, which is any exit code but 0. What the tests print goes to the log as it is. It prints `running <path>` before and `took <n> s: <path>` after each, in whole seconds rounded down, and between the two, for one that failed, `failed: <path>`. Each is flushed at once, or a killed process leaves an empty log and a failed test passes for a time-out: now the log of a machine that was cut off names the file it was in. At the end it prints each as `"<path>" = <n>`, slowest first, to paste into the times. The last line starts `OK` or `not OK`, which names the failed files, with exit 1.
- **Both refuse** a MACHINE outside 1 to OF with an exit code that is not 0.
- **`say JOBS --limit MINUTES`** needs neither that import nor the times file, so a fault there cannot silence it. It reads GitHub's answer for a run's jobs from a file and always exits 0 with nothing on stderr. It looks only at jobs named `windows (<n>)`, from `started_at` to `completed_at`, and prints a line with the time of each. Then:
  - Not `success`, and at the limit or over: `::error::` with the machine and `ran out of time`, to look in its log for a line that starts "`failed:`" (with the backticks, as the test reads them), and with none to bring main in. `say` sees no log, so it may not claim that no test failed. GitHub calls such a job `cancelled`, and so it does one that a newer push cancelled: only the time tells them apart. The real ones took 908 to 913 s with a limit of 900, and 1,213 with 1,200. **A job whose `steps` is empty never began:** its time is the wait in the queue, so count it as 0 s and never as out of time (real: `windows (1)` of run 52027752291, 396 s).
  - Any other that is not `success`: `::error::` with how it ended, without those words.
  - `success` and over half the limit, however far: `::warning::` with `more than half`. Exactly half is none.
  - All `success`, and the slowest over 1.5 times the average of all: one `::warning::` for that machine, with `much longer than the others`, that one slow machine can be chance, and which file to bring up to date if it comes back. After a failure say nothing of this: a machine that ended early spoils the average.
  - No file, no JSON or no such jobs: one `::warning::` with `could not read`. If one machine lacks a time, that warning names it, the others are judged as usual, and nothing is said of the average. Never an exception.
### `tools/windows_times.toml`
- `other = 13`, then `[seconds]` with `"tests/test_<name>.py" = <seconds>` for these, at least 30: loop_start 95, card_335 93, batched_reader 93, checks 84, judge 83, card_241 72, main_check 71, loop_guard_rules 69, loop_evidence 65, card_341 63, card_364 62, loop_story 62, setup_and_tasks 59, team 58, allow_markers 54, card_362 49, card_360 46, card_133 45, clerk_checked 45, git_helpers 45, card_134 45, caught 44, hooks 42, coverage 39, worktree_reader 38, loop_guard_models 37, card_372 36, init_stays_inside 36, loop_guard_main 35, card_332 35, loop_turn 34, red_lines_stay 32.
### `tools/windows-tests.yml`, the draft
- A comment that it does nothing there, then the two whole jobs for `ci.yml`. Keep all that this card does not name as it is there, the pinned actions and `timeout-minutes: 20` too.
- **`windows-tests`:** `shard: [1, 2, 3, 4, 5, 6, 7, 8]`, no `SHARD_` lists, and as its test step `mise exec -- python tools/windows_tests.py run` in `shell: bash`, with `matrix.shard` and `strategy.job-total`, both through `env`, as `"$ONE" "$OF"` (any names). The number of machines then stands in one place.
- **`windows`:** the last step stays as it is, letter for letter, and alone decides (N1). Before it come three: a checkout; one with `GH_TOKEN: ${{ github.token }}` whose one `run:` line saves this run's jobs with `gh api` (`/actions/runs/${{ github.run_id }}/jobs?per_page=100`) to a file; and `run: python3 tools/windows_tests.py say <that file> --limit 20`, the limit of the other job, without the token, as it runs the pull request's own code. Each has `continue-on-error: true` and `timeout-minutes: 1`, within the job's 5, so none can hold up or fail the check (N4), and `say` runs after a failed read. The job's permissions are `contents: read` and `actions: read`, and nothing may write.
### `tools/loop/engineer.md`, step 9
- After `That is not a round.`: if `windows` says that a machine `ran out of time`, look in its log for a line that starts `failed:`, which is a failed test. Next: `With none, bring main in` as in step 6, which runs it once more. Next: if main has not moved, or it `runs out again`, `stop and say so`.
### In the pull request
- Say that the workflow is a person's to commit, and copy "Your steps" there. In `.gitignore` name the three new files.
### Known, and how
Ran: `say` on GitHub's real answers for run 51187005109 (limit 15: `windows (3)` named as out of time), run 52836873880 (two over half, one much slower) and run 52842373757 (limit 20: `windows (2)` out of time); 107 green runs since 29 December, each with a machine over 600 s; `list` for 5 and 8 machines, each of the 140 files once; the whole suite on my version; 45 planted faults, 44 caught, and one that loses nothing (`failed:` not flushed, as `took` flushes it); `zizmor --offline` on `ci.yml` with the two jobs in it. Worked out, not tried: the times, from where the logs of nine runs break their lines, about 3,200 s in all, and so 11 and 7 minutes. Not tried: the workflow on GitHub, `run` on Windows, and whether a queue of eight waits longer. No test shows that a session does what a file says. The card's tests also run on Windows.
