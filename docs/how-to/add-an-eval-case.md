---
title: "Add an eval case"
description: "Turn a report into an eval case that guards against regressions."
icon: lucide/test-tube
---

Unit tests check that each function works. Evals check what matters to users: does the clerk catch slop, and does it stay quiet on good code? Every report from a tester should leave a case behind, so the same problem can never come back unnoticed.

## Run the evals

```sh
mise run evals
```

```text
Caught <n> of <n> problems.
Stayed quiet on <n> of <n> clean changes.
Said what it could not check in <n> of <n> cases.
Known gaps: <n> (not caught yet; see each case's known_gap note).
```

The numbers grow as cases are added. Any miss or false alarm fails the run. The unit test suite runs every case too, so CI fails if the clerk stops catching something or starts raising a false alarm.

## Turn a report into a case

| The report is                               | Do this                                                                                          |
| ------------------------------------------- | ------------------------------------------------------------------------------------------------ |
| A wrong finding                             | Add a `clean-` case with the code from the report, then fix the check until it passes            |
| A missed problem the clerk can now catch    | Add a case expecting the rule, then build or fix the check                                       |
| A missed problem the clerk cannot catch yet | Add a `gap-` case with a `known_gap` note saying why. The gap list is the backlog for new checks |
| A check that could not run and said nothing | Add a `must-report-` case: set `cannot_check` and pin `message_contains`                         |
| Wrong severity or wording                   | Pin `severity` or `message_contains` on that rule in `expect`                                    |

## Write the case

1. Create `evals/cases/<name>.toml`. Start the name with `clean-` for a change that must stay quiet, or `gap-` for a known gap.
2. Set `description` and `expect`. A case passes only if exactly the rules in `expect` fire.
3. Put the files as they were before the change under `[before]`, and the changed files under `[after]`. List removed files in `deleted`. For a submodule, give its path the text `{SUBMODULE}` and one digit, which stands for its commit.
4. For a whole-branch check, as in CI, set `kind = "branch"`. For an agent action, set `kind = "hook"` and use a `[hook]` table with `tool` and `input` instead of `[before]` and `[after]`.
5. Use placeholders such as `{FAKE_GITHUB_TOKEN}` for anything that looks like a secret or marker.
6. Run `python -m evals --write-index` to add the case to `evals/cases/index.txt`, and commit the list with the case. If it says a line was removed or changed, explain why in the pull request.
7. Run `mise run evals` and check the new case passes.

A new rule needs a case that catches it: the unit tests fail without one. [Eval case format](../reference/eval-cases.md#every-rule-has-a-case) says what happens when no case can.

[Eval case format](../reference/eval-cases.md) lists every key and placeholder.

The known gaps are the cases in `evals/cases/` whose names start with `gap-`. Each has a `known_gap` note that says why it is not caught yet.
