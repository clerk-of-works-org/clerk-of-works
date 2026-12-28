# Card for #487: a good test is no longer blamed for a bug it was never shown
**Outcome.** When Clerk plants a small bug to test the tests, they really run it. If not, Clerk says that it could not judge.

Start: when merged
Merge: Ryan

## Now, and after
| A bug is planted, and | Now | After |
| --- | --- | --- |
| the tests are quick | **by chance: "not noticed" of a good test, or "caught" by a weak one** | what the test does |
| the tests run an installed copy of the code | "not noticed" | "could not judge" |
| no test uses that file | "not noticed" | "could not judge" |
| a test uses the file and misses the bug | "not noticed" | the same |

**The issue names the wrong cause.** In a `src` folder the bug was missed 16 times out of 20 with the install and 14 without: Python had kept the old code. Any quick Python suite can meet this. The issue's cause is real where the code is in neither `src` nor the top folder.

## Must never happen
- **N1.** "Not noticed", when the changed file was never run. `test_n1_*`
- **N2.** A weak test is no longer named, or a block falls silent. `test_n1_*`, `test_n2_*`
- **N3.** Anything planted stays behind. `test_n1_*`

## Decisions for Ryan
**Merging takes the advice.**
1. **Does "could not judge" stop the loop?** (a) No: the pull request says it, as with "not noticed" today. **Advice: a.** (b) Yes: changing a file that the new tests do not use then stops.
2. **A file that no test uses is now "could not judge" too.** Clerk cannot tell the two apart. (a) Accept: it warns or blocks as before, and gives both reasons. **Advice: a.** (b) Keep "not noticed" for both.
3. **`src` and the `egg-info` folder.** (a) The settings page says to name the package. An ignored file beside it is then not seen. **Advice: a.** (b) The loop skips such folders: more code.

## What this cannot do
- **Always be sure.** A style check, a compiler or a chance failure can look like use, and a test that hides a broken file like none.
- **Tell whether the line was run,** only the file.
- **Mend `base`,** the check of new tests on old code, for an installed copy. The page already says to leave it out.
- **Come free:** one more test run for each file with a missed bug.

The issue's points 3 and 4 are done by this card's tests, and point 5 is built.

## For the engineer
```loop-build
engineer: settings
reviewer: settings
size: warn 140, block 210
first-line: Closes #487
files: src/clerk_of_works/mutation.py, tools/loop/evidence_steps.py, tools/loop/project.py, tools/loop/settings.md, docs/reference/commands.md, docs/reference/checks.md, src/clerk_of_works/rules.py, docs/explanation/how-the-checks-work.md, changelog.d/487.fixed.md, tests/test_card_487.py, .clerk/state/487/
```
Size counts all but tests. My throwaway version changed about 75 lines. In `tests/test_card_487.py` only the marks come off. No test of an earlier card changes, and none had to. Structure and words are yours, but for those in code marks here. Any other file: stop and ask.
### `src/clerk_of_works/mutation.py`
- **Each time a mutant is written, and each time the file is put back, it gets a modification time that is at least one whole second later than now, and later than every time it had before in this run.** Python reuses bytecode when size and whole second are the same, and `* 2` and `/ 2` are the same size. Later than now, because `cargo` builds again only if the file is newer than its last build. Never put the first time back: two mutants in one file would then share a time. Do not rely on `PYTHONDONTWRITEBYTECODE` alone: a test may start a Python without it.
- **When a mutant survives, find out once for each file whether the tests use it.** A mutant that was killed or timed out there has shown that they do, with no more to run. Else write text that is valid in no language in place of the whole file, run the test command, put the file back. If the run passes, the file was not used: this mutant and the later ones in that file are not judged, and need no run. A failure or a time-out means that it was used, and the mutant survived as today. Only a survivor causes this run, so a project with good tests pays nothing. At worst 10 mutants take 21 runs in place of 11. The loop's time limit for `mutation` stays, and a run that passes it is no pass, as today.
- **The summary line** gains `, N not judged` at its end, only if N is above 0. `selected` includes them; `tested` and `survived` do not. The rest of the line stays as it is, because the loop reads it.
- **One finding for each such file,** rule `mutation`, at the first of its lines, with the severity that a survivor has, so that nothing that blocks today falls silent. It holds `could not judge`, and never `tests still pass when`. Its fix gives both reasons: no test uses this file, or the tests import an installed copy. `every mutant was caught` is not printed then.
- Mutants on lines that a coverage report calls untested stay as they are. Standard library only.
### The loop
- **`evidence_steps.py`:** with N not judged, the result of `mutation` ends `, could not judge N` after `X of Y not noticed`, which counts as today. The heading `Not noticed by the changed test files…` stands only if X is above 0. The step still passes as `ran` (decision 1). An older Clerk that prints no such words gives today's text.
- **`project.py`:** `checks()` refuses a `task` that is there and cannot be used, also if no step uses it. `evidence` then exits 2 and names `task`, as `project` exits 6 today. A missing `task` that no step uses stays allowed.
### The pages
- **`settings.md`:** for a Python project with a `src` folder, `code = ["src/<package>", "tests"]`, with each package named; why, with `egg-info`; and what is then not seen. Also when `mutation` says `could not judge`.
- **`commands.md`:** the row of `clerk mutate` says what `not judged` means. `how-the-checks-work.md`: a sentence on it under "Mutation testing". The entry of `mutation` in `rules.py` and its row in `checks.md` name the second reason too. The changelog says that earlier results of quick Python suites may have been wrong, "survived" and "killed" alike.
### Known, and how
Ran, on main at `ace66f3`, with real pytest and `pip install -e .`: with `src`, the loop's `mutation` missed the mutant 16 of 20 times installed and 14 of 20 not installed, at random starting times, and 0 of 20 in both with `PYTHONDONTWRITEBYTECODE=1`; `clerk mutate` alone missed it 2 of 3. With the package in `lib` and installed, it was missed with and without bytecode, and `base` said `passes there` of a new test. On my version: `src` 20 of 20 killed installed and 20 of 20 not, `lib` 3 of 3 not judged. Ran: `code = ["src"]` stops at `egg-info`, `["src/widgets"]` does not. Ran, with this card's tests added to #485's merge: its changed lines pass `clerk coverage`, from 71%. Relayed, from the self-review: with `cargo test`, a time only one second after the file's last one made a killed mutant survive. A source that is not UTF-8 stops `clerk mutate` with a traceback, today and after: left out. Not run: Windows, pytest-xdist and .NET. The tests skip Windows, and use a script in place of pytest.
