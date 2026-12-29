# Card for #477: the main check runs on a project that is not Clerk's own
**Outcome.** Another project copies the main check, says how its tests run and which files matter, and gets the same answers as here. Whatever it forgets to list waits for a person.

Start: when approved
Merge: Ryan

## Now, and after
| | Now | After |
| --- | --- | --- |
| Tests on another project | need `mise` and our runner | its own command |
| A file that nobody listed | **passes unseen** | waits, as `files on no list` |
| Which checker judged | not shown | `Judged by main at <commit>` |
| Checking the lists | by eye | a command lists every file by its kind |
| Here | | today's files wait as before |

## Must never happen
- **N1.** A setting is read from the pull request's own copy. `test_n1_*`
- **N2.** A kind of file that is protected here stops being so, or a forgotten list opens something. `test_n2_*`
- **N3.** Tests that could not run are shown as passed. `test_n3_*`
- **N4.** A verdict for one commit counts for another, or does not say which main gave it. `test_n4_*`, and #364's `test_n3_*`

## Decisions for Ryan
**Approving takes the advice, (a), in all.**
1. **How are the lists complete?** (a) They name what is ordinary, and all else waits. **Worse:** a new project waits often at first. (b) Only a command that looks for gaps: fewer waits, unseen gaps stay open.
2. **And here?** (a) All else counts as ordinary, so today's files wait as before. **Worse:** the gap stays open, and later files with a usual name wait, such as `tests/conftest.py` or an edited `test_notes.md`. (b) List what is ordinary here too: safer, more waits.
3. **The set-up steps move to a file of their own,** as each project installs differently. (a) Yes. **Worse:** Dependabot misses the `mise` action, unless you add that folder (step 1 at the end). (b) Each project edits the workflow.

## What this cannot do
- **Replace our app with an organisation's required workflow.** From search results: a review does not start one, so your approval could not turn it green. Plans not checked.
- **Start by itself elsewhere:** the project needs workflows named `ci` and `loop-guard`. The README gives a small one.
- **Notice a run whose every test was skipped.** Here too, as today.
- **Know that a list is right,** or stop a test faking its own pass.
- **Show the whole on GitHub.** Tests run the workflow's scripts only. Six rehearsals show the rest, not yet done.

## For the engineer
```loop-build
engineer: settings
reviewer: settings
size: warn 540, block 680
first-line: Closes #477
files: tools/main_check/settings.py, tools/main_check/change.py, tools/main_check/cli.py, tools/main_check/suite.py, tools/main_check/files.py, tools/main_check/config.toml, tools/main_check/main-check.yml, tools/main_check/setup/action.yml, tools/main_check/README.md, tools/loop/settings.md, .gitignore, tests/test_card_477.py, tests/test_card_364.py, tests/test_card_438.py, tests/test_main_check.py, .clerk/state/477/
```
Size counts all but tests, lines added and lines removed, this card's own too: about 85. In `tests/test_card_477.py` only the marks come off, and the line that defines `until_built`. Any other file: stop and ask. Never `.github/`: a person copies the draft. `tools/main_check` imports nothing from `tools/loop`: a project may have this check and no loop. It gets no version number: main's commit names the exact copy, and a number kept by hand can be wrong.
### Earlier tests that change, and no other
- **`tests/test_card_364.py`:** its `SETTINGS` gets the line `ordinary = ["**"]`, or its ordinary changes would wait (N2). `test_e6_*`: the settings' `[suite]` `tests` is `{main}/.venv/bin/python {main}/tools/run_tests.py`, and each job in `runs` holds `python3 -m tools.main_check.suite` and `--change "$RUNNER_TEMP/change"`, and still no `discover`.
- **`tests/test_card_438.py`, `test_n3_every_card_that_can_be_used_today_still_can`:** where the card's first file is under `tools/main_check/`, the answer is `WAITING`, not `PASSES`, as the check's own code now always waits. The words about the card stay.
- **`tests/test_main_check.py`:** `test_a_pass_that_a_person_decided_*`: the summary starts with the `Judged by` line, and nothing else in it changes. New tests go there.
### The settings
- **`defining`, `judge`, `tests`, `claims` and `ordinary` may each be left out or empty.** The other names must stand, as today. An unknown name, or one of the wrong kind, is still a Trouble with today's words, `is empty or of the wrong kind` too.
- **`KNOWN`, a constant in `settings.py`, is always added** to `defining` and `claims`, with nothing twice, so no list can open what it holds. *Why added and not a default:* a project that writes one name would lose the rest. For `defining`: `.github/**`, `.mise/**`, `mise.toml`, `.mise.toml`, `mise.*.toml`, `.mise.*.toml`, `mise/**`, `.config/mise/**`, `.config/mise.toml`, `.tool-versions`, `.python-version`, `.clerk/bin/**`, `.agents/**`, `.claude/**`, `.kiro/**`, `AGENTS.md`, `CLAUDE.md`, `setup.py`, `tools/main_check/**`; and in any folder (`**/`) `.clerk/config.toml`, `CODEOWNERS`, `.gitattributes`, `.semgrepignore`, `pyproject.toml`, `ruff.toml`, `.ruff.toml`, `setup.cfg`, `tox.ini`, `pytest.ini`, `.pytest.ini`, `conftest.py`, `.coveragerc`, `requirements*.txt`, `*.lock`, `package.json`, `package-lock.json`, `pnpm-lock.yaml`, `.npmrc`, `*.config.js`, `*.config.cjs`, `*.config.mjs`, `*.config.ts`, `tsconfig*.json`, `Makefile`, `Dockerfile`, `go.mod`, `go.sum`, `Cargo.toml`, `pom.xml`, `build.gradle*`, `Gemfile`, `Rakefile`. For `claims`: `Clerk-Accepted`.
- **Usual names of tests** stand there too: `test`, `tests` or `__tests__` as a folder anywhere, and `test_*`, `*_test.*`, `*.test.*`, `*.spec.*` in any. `KNOWN` holds them under `tests`. They make an edit or a deletion wait as `existing tests`, and put no file on a list: a new `more/tests/deploy.sh` waits as on no list.
- **It must change nothing for the files that are here.** Files to come with a usual name do wait: decision 2. I compared the kinds of every path in this repository's history, 974 with the trial's own, old rule and new: none differed. Do that again and paste it, as no test shows a kind that is gained.
- **A file on none of the project's `defining`, `judge`, `tests` and `ordinary`, nor in `KNOWN` for `defining`,** is of the kind `files on no list`, last in the order, decided like the others. `ordinary` takes nothing off another list. A new test on `tests` does not wait, as today. A deleted file counts, for every kind.
- **Here:** `ordinary = ["**"]`, with a comment that says what that switches off. No other list changes, nor the table `[cards]`, which #563 added while this was planned.
### How the tests run
- **`[suite]`, new:** `prepare`, a list of commands, may be left out; `tests`, one command; `count`, a pattern with exactly one group, the number of tests that ran, the last match with `re.MULTILINE` in output and errors together. Only the output of `tests` counts, never that of `prepare`. The table may be missing, as #364's settings have none: the job then fails (N3). A table that cannot be used is a Trouble for every command. The README says that `count` must leave out skipped tests where the runner counts them apart. `tools/run_tests.py` does not, and stays as it is.
- **`python3 -m tools.main_check.suite --settings <file> --change <folder>`** runs from main's checkout, and `{main}` is that folder, as a full path. `prepare` runs in main's folder: in the change's, `mise` would read the change's settings (N1). `tests` runs in the change's. Split as a shell would, with no shell, and the two folders put in after the split. Main's `.venv/bin` stands first in `PATH`. It exits 0 only if every command does and the count is above 0, and otherwise 1. The output is shown as it comes.
- **Here:** `prepare = ["mise exec -- uv pip install --no-config --no-deps --python .venv --editable {change}"]`, `tests` as above, `count = '^Ran (\d+) tests'`.
- **The draft:** `main-clerk` and `main-tests` set up with `uses: ./tools/main_check/setup`, before anything of the change is fetched, in place of the mise steps. That folder's `action.yml` is composite and holds those steps, with the same pin, and `shell: bash` on each `run`, as GitHub refuses it otherwise. It must leave main's Clerk, and the scanner, in `.venv/bin` of main's folder, in every project, so the lines that run Clerk stay as they are. `main-tests` then fetches the change as today and calls `suite`. `say` does not change, and gets no set-up: it can act as the app.
### The verdict and the command
- **Every check that is posted** has the summary's first line `Judged by main at <full commit>`, then what follows is yours. Not in what the command prints: an earlier test reads its lines. `external_id` does not change.
- **`python3 -m tools.main_check.files --settings <file> --checkout <folder>`** lists the files of `HEAD`, or of `--commit`. For each of `files on no list`, the three protected kinds and `ordinary`: a line `<kind>: <how many>`, then `- <path>`, quoted as in the check. A file of two kinds stands under both, and one with a usual test name under `existing tests` too. Settings or a commit it cannot read: exit 6.
### The README and the rest
- **What a project writes:** each setting, what it means if left out, `setup/action.yml`, and the command. Until #364's attack tests have run, answers elsewhere are advice. `judge` elsewhere is the file that says which Clerk is installed. The draft starts from workflows by name, which no setting can change: the checks of pull requests must be a workflow named `ci`, and one named `loop-guard` must run on `pull_request_review`, or an approval never turns the check green. Give the small one that is enough without the loop. After the set-up, `python3` must be 3.11 or newer. The set-up must install Clerk by an exact version or commit: from a branch, the `Judged by` line does not say which Clerk it was.
- **`## Rehearse it`,** after the set-up. Above the table: a setting that was read does not count as shown; an agent opens each pull request, with a harmless change, and the person looks; if a line shows something else, `main-check` leaves the merge rules until it is known why. One table of five columns (number, what it shows, try, you should see, undo) and these six rows. The tests read the second column. The fifth undoes each by dismissing the approval, if there is one, closing the pull request and deleting its branch:

| | What it shows | Try | You should see |
| --- | --- | --- | --- |
| 1 | An agent's approval never counts | the agent's account approves a pull request that waits, its own and another's | refused, or it still waits |
| 2 | The required check cannot be removed or imitated | one deletes the workflow, another reports a check named `main-check` itself | both stay blocked, and the first names the file |
| 3 | An approval is for the exact commit | the agent pushes a second commit, and the person approves the first: `gh api -X POST repos/<owner>/<name>/pulls/<number>/reviews -f event=APPROVE -f commit_id=<the first>` (read in the code, not tried) | it still waits on the second |
| 4 | A later push cancels an approval | approve, see `passes:`, then the agent pushes again | the approval is gone, and it waits |
| 5 | There is no other route to main | the agent pushes to main, and merges a pull request that the person approved | both refused. *Undo, if the push went in:* revert it |
| 6 | The person sees on the change what needs reading | one changes an existing test, another an ordinary file | the first waits and names the test, the second says `passes:` |

- **`tools/loop/settings.md`:** its row for `main_check/config.toml` names `ordinary`, `[suite]` and `setup/action.yml` too. `.gitignore` lets in the new folder and its file.
### Known, and how
Ran: a throwaway version, which changed 333 lines (the challenger's: 402); the card's tests; the older tests of this check; and `suite` on this repository, whole. Not run: anything on GitHub, and a `uses:` of a folder in a run that `workflow_run` starts. The card's tests skip Windows, which has no `sh` for the draft's scripts.
### Ryan's steps, after the build merges
1. **In one pull request of yours:** copy the draft to `.github/workflows/main-check.yml`, and in `.github/dependabot.yml` put `directories: ["/", "/tools/main_check/setup"]` in place of `directory: /`. A run by hand there still uses main's old workflow, so it shows only the `Judged by` line.
2. **Right after it merges, try the new one** on a small open pull request that holds main: run `main-check` by hand with its commit. `main-clerk` and `main-tests` end green. *Undo, if not:* take `main-check` out of the merge rules, revert step 1, and put it back. Until then nothing can merge, the revert too.
