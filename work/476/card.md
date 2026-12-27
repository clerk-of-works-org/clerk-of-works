# Card for #476: the loop runs on a project that is not Clerk's own
**Outcome.** Somebody who copies the loop to another project says in its settings how that project is checked. The loop runs those commands, and says plainly what it did not run.

Start: when merged
Merge: Ryan

## Now, and after
| On another project | Now | After |
| --- | --- | --- |
| Lint, tests, coverage | fail: `mise` has no such task | the project's own commands |
| A step it does not have | fails for ever | "left out", never "passed" |
| Do new tests fail without the change? | **"pass", and no test was run** | they are run, or it says it could not judge |
| Here | eight steps | the same eight, the same text |

I ran the middle column today, on two small projects: one with pytest, one in Node.

## Must never happen
- **N1.** A step that did not run is shown as passed. `test_n1_*`
- **N2.** A branch chooses weaker checks for itself. `test_n2_*`
- **N3.** A loop here behaves differently. `test_n3_*`

## Decisions for Ryan
**Merging takes the advice.**
1. **One settings file, or several?** (a) Several, as today: the commands go into `project.toml`, and one page lists what to fill in where. **Advice: a.** (b) One: tidier, but the guard and main-check read theirs from fixed places, so a second build.
2. **How are new tests judged with a runner the loop does not know?** (a) File by file: each must pass on the branch, then is run on main's code. It counts files, not tests. **Advice: a.** (b) Always "could not judge": simpler, but nobody then sees a test that proves nothing.
3. **May the loop go on using Clerk's code, not only its command?** (a) Yes: the set-up installs it anyway. **Advice: a.** (b) Only the command: Clerk then needs new commands first.

A project with no self-review skill gets a short one with the loop's files.

## What this cannot do
- **Judge new tests that need files git ignores,** such as `node_modules`, or an installed copy of the project's code. Such a project leaves that step out.
- **Stop a branch changing what a command does,** such as `package.json`, `.clerk/config.toml` or a committed `.venv`. That is main-check's work, and #477.
- **Know that the settings are right.** A person fills them in.
- **Show a whole loop elsewhere.** Only the steps were run. The tests use a stand-in for pytest; I ran the real one by hand.

## For the engineer
```loop-build
engineer: settings
reviewer: settings
size: warn 560, block 700
first-line: Closes #476
files: tools/loop/project.py, tools/loop/project.toml, tools/loop/evidence.py, tools/loop/evidence_steps.py, tools/loop/evidence_compare.py, tools/loop/engineer.md, tools/loop/reviewer.md, tools/loop/settings.md, tools/loop/self-review.md, .gitignore, tests/test_card_476.py, .clerk/state/476/
```
Size counts all but tests. My throwaway version changed 400 lines, the challenger's 515. In `tests/test_card_476.py` only the marks come off, with the name `until_built`. No test of an earlier card changes, and none had to: `STEPS` and `LIMITS` stay as they are, tables of these eight names in this order, because older tests replace entries in `STEPS`. Any other file: stop and ask. Structure and words are yours, but for those in code marks here.
### `tools/loop/project.toml`
- **`[commands]`** stays as it is, `task` too. His merge of this card is his yes to the two tables below, with these values, and to nothing else there.
- **`[steps]`, new:** `lint = "{task} lint"`, `check-branch = "{task} check:branch"`, `evals = "{task} evals"`, `coverage = "{task} coverage"`. `{task}` stands for the words in `task`, so what runs here, and how it is named, stays the same. `task` may be missing only if no step uses it. The first two and `coverage` must stand there; any other name is a step of the project's own. `"none"` says that it has no such step: any step may be that but `check-branch`, as Clerk runs wherever the loop does. A missing line is never read as `none`: a forgotten line must not look like a choice. Each is one command, split as a shell would, with no shell.
- **`[tests]`, new:** `runner = "unittest"`, `files = ["tests/**/test*.py"]`, `beside = ["tests/**"]`, `uncounted = ["tests/**", "evals/**"]`, `code = ["src", "tests", "tools", "evals"]`: what the code holds today as the pattern in `_is_test`, the folder `base` takes from the branch, `UNCOUNTED` and `CODE`. Patterns are read by `matches` of `tools/main_check/settings.py`.
- **`runner = "own"`** is for every other project, one with Python's unittest too: `unittest` stays bound to this repository, as `base` then asks where `clerk_of_works` came from. `own` needs three more: `all`, the command for every test; `count`, a pattern with exactly one group, the number of tests that ran, the last match with `re.MULTILINE` in its output, then its errors; `some`, the command that takes test files as its last words, or `"none"`.
### What the code does
- **`project` says `could not read:`, exit 6, and every call of `evidence` that needs a setting exits 2,** with the key in code marks: one of the above missing, empty or of the wrong kind; `count` that is no pattern or has not one group; `all` that is `none`; another `runner`; `coverage` that is `none` with `unittest`, as that run is the test result; a step named like one of the loop's own (`test`, `base`, `mutation`, `size`, `catches`) or like a call (`steps`, `text`, `carry`, `compare`), or not in small letters, digits and hyphens. `project` prints no new place: a test of #452 counts them.
- **The line `Coverage runs the whole suite…`** in `text` stands only with `unittest`.
- **`evidence steps`, new,** prints the names of the steps that the project has, one to a line: `test` (only with `own`), those of `[steps]` in their order, then `base`, `mutation`, `size`, `catches`.
- **A step that is `none`:** its call exits 2 and says `left out`; its row in `text` says `left out` and holds no `pass`; the block says `<step>=none`; `text` may still exit 0. `some = "none"` leaves out `base` and `mutation`, with `fails-on-main: none`. `compare` takes `none` only where the settings say so, and there takes nothing else. Its gates are `test` and the names in `[steps]`, and with `own` the reason for `test` comes from the `test` step: if that failed here, `test=ci` is `DIFFERENT`, whatever CI says.
- **`test`, with `own`:** passes only if `all` exits 0 and the last number that `count` finds is above 0. `node --test` exits 0 with no test at all. `coverage` is then a step that only its exit code decides. Both have the time limit that `coverage` has now; a step of the project's own has `SHORT`.
- **`base`, with `own`:** each added or changed test file runs by `some`, alone, twice: in a fresh copy of the branch, where it must pass as `test` does, and on the merge base with the branch's `files` and `beside` in place of its own. **It fails with `could not judge`, and gives no number,** if a file does not pass on the branch; if the first test file that the merge base itself holds, run there before anything is replaced, does not pass (the runner may be missing there); or if a run on the merge base exits 0 without a test. "First" is by `git ls-files`, and if there is none, that check falls away. Any other failure there counts, also a file that cannot be loaded. Lost test files are named as today. It prints `fails there: <path>` or `passes there: <path>`, and `fails-on-main:` is the number of files, `0` if none changed; when it could not judge, the field stays to be filled in, as today when `base` fails. Both copies get `PYTHONPATH` and the checkout's `.venv` as `_clone` gives them today. With `unittest` nothing changes.
- **`mutation`, with `own`:** as today, with `some` and the changed test files as the test command, and Clerk from the `python3` that runs the loop, started with `-E -P`: else a branch that holds a folder `clerk_of_works` runs in Clerk's place.
- **A kept result counts only under the settings it was measured with,** `task` filled in, or a pass of the old command stands for the new one. Any change to `[steps]` or `[tests]` voids every kept result: more runs, and nothing to get wrong. So the first call after the build runs again.
- **`carry`** leaves to CI each step that `carry.toml` names under `ci`; with `unittest`, `test` there means the `coverage` run, as today. If `ci` or `carried` names one that the project does not have, nothing is carried, and it says which; every step then runs, which is safe.
- **Without Clerk in this `python3`,** `evidence` exits 2 with one line that names `install`. With broken settings `--help` may exit 2 as well. The help of `carry` and the head of `project.toml` must stay true.
### The files
- **`engineer.md` and `reviewer.md`:** run the steps that `python3 -m tools.loop.evidence steps` names, the project's own too; in `reviewer.md`, `` but not `mutation`, `size` or `catches` ``, in these words, as a reviewer runs none of them today. The block of commands stays, as the way to run them. A step of the project's own that fails stops a hand-over as `lint` does. The sentence `If ... still fails and your change cannot fix it, stop` stays word for word, as `tests/test_loop_wait.py` reads it: add to it after. `engineer.md` names `<folder>/tools/loop/self-review.md` for a project with no such skill. No other rule changes.
- **`self-review.md`, new:** at most 25 lines, with no path and no command of ours. It asks for: the brief read again against the whole diff; the real scenario run and its output kept; the five likeliest ways to fail, each tried; each new test failing with the fix taken out; every number traced to pasted output of the last commit; and what was not tried. **`settings.md`, new:** every key of `project.toml`, and what to change in `gates.toml`, `roles.toml`, `carry.toml`, `loop_guard/config.toml` and `main_check/config.toml`, each in code marks. It says that `unittest` is for this repository only, and that a copied `defining` in `carry.toml` misses the project's own files, and must name `.clerk/config.toml`, as `max_mutants` there can empty `mutation`. And that `mutation` finds nothing to do in a language that `clerk mutate` cannot change. `.gitignore` lets both in.
### Known, and how
Ran, on main at `de96356`: the table above, and the whole suite on my version, 2942 tests: one failed, on that sentence of `engineer.md`, and passes since I put it back. Ran: my tests with real pytest 9.1.1; and `test`, `check-branch`, `base` and `mutation` on a pytest and a Node 22 project, where both new test files fail on the base and the one mutant is caught. Read: `tools/**` is in main-check's `defining`, so a change to the settings waits for him; no code outside `evidence*.py` reads `gates:`. Not run: Go, and a project whose tests need ignored files. The tests skip Windows, and use a stand-in for pytest where it is not installed.
