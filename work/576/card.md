# Card for #576: one failing check does not hide what the others would say
**Outcome.** One run of a pipeline that `clerk init --ci` writes tells a person everything that Clerk's checks have to say.

Start: when approved
Merge: Ryan

| A pull request adds an invented package with no version | Now | After |
| --- | --- | --- |
| no version limit (`dependency-unpinned`) | named | named |
| the package does not exist (`dependency-missing`) | not said | named in the same run |
| security scan, and GitHub's workflow check | not run | run |
| the job | fails | fails |

The same on GitHub, GitLab and Azure. On GitLab and Azure, where all checks are one script, its last line is `clerk: failed, or could not run: clerk check, clerk deps`.

## Must never happen
- **N1.** The job passes although a check failed or did not run.
- **N2.** A check that could not run is shown as passed.

## Decisions for Ryan
**Approving takes the advice, (a), in all.**
1. **A failing run takes longer, and may say one cause several times.** (a) **Accept it.** After a failure the scan is still installed and run. If Clerk cannot be installed, GitHub shows each check that needs it red, not skipped. (b) Skip the scan after a failure: quicker, but it hides what the scan would say, so the issue stays half open.
2. **GitLab and Azure too?** (a) **Yes, in their one script.** Worse: neither pipeline has been run on its own platform yet, so this is tested only here, as their pages already say. (b) GitHub only, and the page says that the others stop at the first failure.
3. **Who tells projects that have a pipeline already?** (a) **The page and the changelog say what to change by hand.** Worse: who reads neither keeps the old behaviour. (b) `clerk doctor` says it too: a card of its own, as it must recognise files that people have edited.

## What this cannot do
- **Run a check without its tools.** If the install or the checkout fails, mend that first.
- **Speak for `Task summary`.** It checks nothing, hides its own errors and looks passed, as today.
- **Change this repository's own CI.** Only a person edits that.

## For the engineer
```loop-build
engineer: settings
reviewer: settings
size: warn 150, block 210
first-line: Closes #576
files: src/clerk_of_works/templates/github-workflow.yml, src/clerk_of_works/templates/gitlab-ci.yml, src/clerk_of_works/templates/azure-pipelines.yml, docs/how-to/show-findings-in-ci.md, changelog.d/576.fixed.md, tests/test_card_576.py, tests/test_ci_platforms.py, .clerk/state/576/
```
Size counts all but tests, this card's own lines too. My throwaway version changed 71 lines beside them. In `tests/test_card_576.py` only the marks come off. If Ryan chose anything but (a), or another file is needed: stop and ask.
### The one earlier test that changes
`tests/test_ci_platforms.py`, `test_templates_check_then_fail_on_blocking_findings`: it looks for `clerk check --base "$BASE"` with the line's end right after it. New expected text, after the report as before: `clerk check --base "$BASE" || `. Its aim, that the report hides no failure, is now also shown by running the scripts.
### GitHub
- **`Check changes`, `Package lookup`, `Security scan` and `Workflow security` each get the line** `if: ${{ !cancelled() }}`, word for word. So does the `Project lint` step that is commented out, as a comment, or it would be skipped once switched on.
- **Not `always()`:** a run that a newer push cancels would go on. `Task summary` and `Start of the push` keep their `always()`, and no other step has it.
- **Never ask for the outcome of the install step** (N1): in a file where its `id` is missing, every check is skipped and the job passes. Without it, a check that has no Clerk fails by itself. Add nothing that leaves a check quietly when Clerk is not there (N2).
- **Never `continue-on-error`** or its like on the other hosts (N1).
### GitLab and Azure
- **The one script stays one.** An earlier card's tests read `clerk deps` and `clerk scan` from the same block. `set -e` stays, for the lines that no one catches.
- **Each check, and `pip install semgrep`, keeps its failure:** `|| failed="$failed, clerk check"`, then `clerk deps`, `pip install semgrep`, `clerk scan`, in that order. `failed=""` stands before them. Lines still start with `clerk deps` and `clerk scan`, as earlier tests look for that. The scan is tried after a failed install too: Clerk then says itself that it did not run.
- **The commented linter line gets** `|| failed="$failed, your linter"`, or it would stop what follows.
- **The end:** if `failed` holds anything, print `clerk: failed, or could not run: ` and the names, with `, ` between them, then exit 1. Nothing is printed if all passed. On GitLab the block on `push_unknown` comes before that one. In it, `failed="$failed, the earlier commits of this push"` takes the place of its `exit 1`: both are said, and either alone fails the job (N1). Its comment says that it is last: correct that.
- **The report line with `|| true` is unchanged.** It writes a file and judges nothing.
### The page
`show-findings-in-ci.md` gets `## Let every check run in a pipeline you already have`, after `## Look up new packages`. It says: what pipelines from `Clerk 0.11.0 and older` do, and that Clerk rewrites none; for GitHub the `if:` line, the four steps by name, the linter's step and never `continue-on-error`; that GitLab and Azure have one script, so one result, and the last line of its log names what failed; and one `sh` block to paste, which a test runs. The block takes the place of the lines from the second `clerk check` to `clerk scan`, sets `failed`, keeps each failure as above and has the same last `if`. Around it the page says ``Leave what follows `clerk scan` as it is``, as an older GitLab file fails a push with no known start there (N1), ``If you switched on your linter there, keep its line in the block`` with the ending that the template gives it, as it would otherwise be pasted away unseen, and that the lines need `BASE`, which the script from `clerk init` sets. The `Package lookup` step under `## Look up new packages` gets the `if:` line too.
The changelog entry says what changed for a person, and that a pipeline that is there is not changed.
### Known, and how
Ran on main `57583be`, each script under its platform's shell with the real `clerk` and a registry on this machine: the first table's "Now", on all three hosts. The throwaway version passes this card's tests and those of #198 and #274. 25 faults planted in it, all caught. Neither run nor looked up, as GitHub's pages cannot be reached from this session: that GitHub runs a step with `!cancelled()` after a failure and still fails the job. The card rests on that, so look at the first real run. Not run: any pipeline on its own platform. No test shows that the page is clear, or that an existing pipeline is left alone, which a test of #274 does. Only the last of this card's tests runs on Windows.
