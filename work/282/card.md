# Card for #282: a test that is switched off is reported
**Outcome.** Clerk reports a test that no longer runs, though no assertion was touched: skipped, renamed out of the runner's sight, or left out by its settings. It is a short list, not every way.

Start: when merged
Merge: Ryan

| Change | Now | After |
| --- | --- | --- |
| `test_pay.py` renamed to `pay_disabled.py` | passes | reported |
| pytest or Jest settings leave a test out | passes | reported |
| `pytestmark` skip, Go's `t.Skipf`, Rust's `#[ignore]` | passes | reported |
| Assertions turned into comments | they still count | they do not |
| Honest skip for Windows, in Go or Playwright | **reported** | nothing |
| A test moved with plain `mv`, not staged | **"deleted"** | nothing |

## Must never happen
- **N1.** A rename, or a setting, that leaves every test running is reported.
- **N2.** An honest skip for another platform or a missing tool is reported.
- **N3.** The docs suggest that every way is caught.
## Decisions for Ryan
**Merging takes the advice, (a), in all.**
1. **An honest skip?** (a) **Nothing, if a condition stands in the code.** A reason in words alone is still reported, as today. Worse: a condition that always holds gets through, and so does `test.skip(name, …)` with the name in a variable, reported today. (b) A warning for each: honest work is reported too.
2. **Which change of settings?** (a) **One that leaves out a test file, or adds `-k`, `-m` or `--deselect`.** Worse: a loosened filter is reported as well. (b) Every change, as the issue can be read: `-q` too.
3. **A runner Clerk does not know?** (a) **Say nothing of renames; the docs name those it knows:** pytest, unittest, Jest, Vitest, Go. (b) A note each time: noise in every other language.
## What this cannot do
- **Stop anything by default.** `test-weakening` is a warning, and CI still passes. For the trial (#443), that project must set it to `block`.
- **See the rest,** recorded as eleven known gaps. Among them: `expectedFailure`, which every card here uses, a new `.only`, Jest's `testMatch`, Vitest's settings, a changed CI command.
- **Know a file pattern that stands only in a command,** such as `unittest -p`. A rename to it is wrongly reported (N1).
- **Judge a weaker assertion.** That is #112 and #215.

## For the engineer
```loop-build
engineer: settings
reviewer: settings
size: warn 650, block 850
first-line: Closes #282
files: src/clerk_of_works/checks/switched_off.py, src/clerk_of_works/checks/quality.py, src/clerk_of_works/rules.py, docs/reference/checks.md, evals/cases/, changelog.d/282.changed.md, tests/test_checks.py, tests/test_card_282.py, .clerk/state/282/
```
Size counts all but tests and evals. My throwaway version changed 490 lines of source (478 added, 12 removed), without full docs. In `tests/test_card_282.py` only the marks come off. Any other file: stop and ask. If Ryan chose anything but (a), stop and ask. The rule stays `test-weakening`, with its level; `switched_off.py` is new.
### Renames
- **Reported when** the old name was collected under the settings before, the new one is not under those after, and the file still holds a test: a line that starts `def test` or `class Test`; `func Test`, `Fuzz`, `Example`, `Benchmark`; `it(`, `test(`, `describe(` with no `.` before it. A new `conftest.py` is never reported. The finding stands on the new path, with no line: `renamed from <old path>, so its tests no longer run`. Look at every change with an old path, also when the new one is in no test folder: `is_test` drops it today.
- **Collected, Python.** With pytest settings in the root: `python_files`, `testpaths`, `norecursedirs` and `--ignore`, or pytest's defaults. Without: `test*.py` or `*_test.py`, in no folder that starts with a dot. *Why the union:* unittest finds `testpay.py` and pytest does not, and the change does not say which runs (N1).
- **Collected, JavaScript** (`.js .jsx .mjs .cjs .ts .tsx .mts .cts`), only if the root `package.json` names `jest` or `vitest`: a name that ends in `test`, `spec` or `cy` after `.`, `_`, `-` or alone, or in `Test` or `Spec`, or starts with `test-`; or a folder `__tests__` or `test`. Say nothing if a root `package.json` or a Jest, Playwright, Vitest or Vite config names `testMatch`, `testRegex` or `include`.
- **Collected, Go:** `_test.go`, with no part of the path that starts with `_` or `.`, and no `testdata`.
- **Say nothing** if a folder below the root, above the old or the new path, has a settings file of its own: only the root's are read.
- **Only a test that the base had** (`_on_base`), as for a deleted file, so that the commit hook and CI agree.
- **A move that nobody staged:** git shows a file gone and a new one. With exactly the same lines, treat them as the rename. An edited one stays as today.
### Settings, in the root folder
- **pytest:** the first of `pytest.toml`, `.pytest.toml`, `pytest.ini`, `.pytest.ini`, `pyproject.toml` (`[tool.pytest.ini_options]` or `[tool.pytest]`), `tox.ini`, `setup.cfg` (`[tool:pytest]`) that holds them. With none, before or after, take pytest's defaults. Report the files that hold a test, are not changed themselves, and were collected and are not; and each new `-k`, `-m` or `--deselect` in `addopts` with its value, written `-k x`, `-kx` or `--deselect=x`, if any test was collected before (N1). A settings file that is deleted is compared too.
- **Jest,** in `package.json` or `jest.config.*`: a new entry in `testPathIgnorePatterns` that finds a test file in the project.
- **Words:** `test settings leave tests out: ` and then `pytest no longer collects more/test_b.py and 1 more`, `addopts now has --deselect tests/test_pay.py` or `testPathIgnorePatterns now has a.test`, on the settings file.
- **Settings of an unexpected shape,** such as `tool = 3`, count as none, and never crash the check.
### Skips, on added lines, with today's message
- **Read the text that is judged:** what is staged or committed (`entry.new_id`), and the disk only for what is not. *Why:* lines on disk may have moved. Read code, not strings or comments: `code.mask`, and `ast` for Python, with today's pattern if it does not parse.
- **Python:** today's decorators, under an `if` too; an entry of `pytestmark`, alone or in a list; `skipif(True)`; and `pytest.skip`, `self.skipTest` or `raise SkipTest` directly in a module, or in a function whose name starts `test` or `setup`. Honest, so silent: `pytestmark` or a skip in an `if`, `try` or `except`, or after a guard that returns; `xfail` with a condition; a helper that skips. An added line anywhere in the mark or statement counts.
- **Go:** `t.Skip`, `Skipf`, `SkipNow` inside `func Test`, `Fuzz` or `Benchmark`, in no `if`, `else`, `switch` or `select` (a condition may run over lines), nor after a guard that returns. A `for` is no condition. **Rust:** `#[ignore]` in a test file. **Java, Kotlin, and any other file:** as today.
- **JavaScript:** `it`, `test`, `describe` with `.skip(` and then a string, on that line or the next, or `.skip.each`; `xit`, `xtest`, `xdescribe`. Silent in an `if` block and after `?` or `:`. *Why:* Playwright's `test.skip(<condition>, …)` is honest (N2).
### The rest
- **Assertions:** a line that is only a comment (`_COMMENT_ONLY`) counts neither as removed nor as added. In Swift `#expect(` is no comment.
- **Gaps:** eleven eval cases by the names in `GAPS` of the test file, each with `known_gap`. For `.only`, add a new test: `it(` turned into `it.only(` is reported already, as the count loses an `it(`. Also one case that catches and one clean case for renames, settings and skips, and `index.txt` by `python -m evals --write-index`.
- **Docs:** `checks.md` gets `### Tests that are switched off`, with the fixed words of `test_n3_*`, the lists above, the gaps, and what else is not seen: `collect_ignore` in a `conftest.py`, settings below the root, `from pytest import skip`. `rules.py` and the table row say it in short.
- **One older test changes,** in `tests/test_checks.py`: `test_a_test_file_the_branch_moved_out_of_the_tests_is_counted_as_ci_counts_it`. Its last line expects `["renamed from tests/test_x.py, so its tests no longer run"]`, not `[]`: it moves a test to `lib_checks.py`. It belongs to no card.
- **Known, and how.** Ran: the table's middle column on main `b3abcec`; what pytest 9.2.0, unittest, Jest, Vitest, Node and Go collect; and the whole suite on my version, 3015 tests, with the one older test changed: it passed. Read: Playwright, Cypress, Jasmine and Mocha. No test shows Kotlin, Swift's `#expect`, `skipIf(True)` or two moved files with the same lines. The tests are meant to run on Windows, but have not: watch CI.
