# Card for #274: a pipeline names its version of Clerk, and checks the whole push
**Outcome.** The pipelines that `clerk init --ci` writes change only when a person changes them, and check the whole push where the host says where it began.

Start: when merged
Merge: Ryan

| | Now | After |
| --- | --- | --- |
| A new release of Clerk | runs in every pipeline at once | runs where a person raised the number |
| Three commits pushed to main, a key in the first | **passes** on all three | fails on GitHub and GitLab |
| The same on Azure | passes | passes, with a warning on the run |
| First push, or one whose old commits are gone | the last commit decides | fails, and says how to check the rest |

Pull requests, and pipelines you already have, stay as they are. **Beyond the request:** on GitHub, checks of pushes no longer queue, as a newer push can cancel a waiting one.
## Must never happen
- **N1.** An upgrade of Clerk changes a pipeline without a person's change to a file.
- **N2.** A push that could not be compared reads as a pass.
## Decisions for Ryan
**Merging takes the advice, (a), in all.**
1. **A push whose start is unknown.** (a) **It fails,** once every step has checked the last commit. Worse: a new project's first push is red once. A manual or scheduled run passes and says so, even after a red push. (b) It passes with a warning: against N2.
2. **Azure never says where a push began.** (a) **It passes, with a warning on every such run.** N2 rests on it. (b) Azure checks pull requests only.
3. **A named version gets no fixes until somebody raises it.** (a) **Accept, for the install over SSH too,** whose copy then needs the release's tag. `clerk doctor` says, as `info`, when a pipeline installs another version, or the newest. (b) `warn`: wrong while a team upgrades.
## What this cannot do
- **Find a key that the same push took out again,** as with pull requests.
- **Name a hash:** Clerk cannot hold that of its own package. A mirror must hold the version.
- **Pin a Clerk from main:** its pipeline installs the release of that number.
- **Stop GitLab** cancelling a waiting pipeline when a newer push comes.
- **Show a real run.** GitLab and Azure are #401's.
## You may do this first
Clerk refuses agents its own Azure template. Add `protected_allow = ["src/clerk_of_works/templates/azure-pipelines.yml"]` under `[paths]` in `.clerk/config.toml` on main, or the build asks you. It stays.

## For the engineer
```loop-build
engineer: settings
reviewer: settings
size: warn 230, block 320
first-line: Closes #274
files: src/clerk_of_works/templates/github-workflow.yml, src/clerk_of_works/templates/gitlab-ci.yml, src/clerk_of_works/templates/azure-pipelines.yml, src/clerk_of_works/setup.py, src/clerk_of_works/cli.py, docs/how-to/install.md, docs/how-to/set-up-a-project.md, docs/how-to/show-findings-in-ci.md, docs/how-to/work-on-a-restricted-network.md, docs/how-to/upgrade-from-engineering-harness.md, docs/explanation/threat-model.md, docs/reference/configuration.md, changelog.d/274.changed.md, tests/test_card_274.py, tests/test_card_491.py, .clerk/state/274/
```
Size counts all but tests. My throwaway version changed 156 lines, 34 of them docs and changelog. In `tests/test_card_274.py` only the marks come off. **One earlier test changes, and no other:** in `tests/test_card_491.py`, `test_3_what_the_pages_say_of_the_pipeline_is_so` holds the old lines. Its new answers: `CLERK_PACKAGE: "clerk-of-works==__CLERK_VERSION__"`, `….git@${CLERK_REF}"`, and the line that it replaces after `init` names `__version__`, imported from `clerk_of_works`. Any other file: stop and ask. If Ryan chose anything but (a), stop and ask. If Clerk refuses the Azure edit, ask Ryan; do not make it another way.
### What a push is compared with
- **One base for every step of a run:** check, lookup, scan, task summary and, on GitHub, the workflow check. On GitHub each step works it out for itself: one that relied on another would fall back unseen when a user drops that one. A pull or merge request keeps today's.
- **The start of the push** is `github.event.before`, through the job's `env:` and never pasted into a script, and `CI_COMMIT_BEFORE_SHA`. It is known if `git cat-file -e "$X^{commit}"` finds it. *Why:* `git rev-parse --verify` accepts forty zeros. It need not be an ancestor of `HEAD`: `clerk check --base` compares from where the two parted, and fails by itself where they share nothing (ran).
- **Not known** (empty, zeros, not in the clone): the base is `HEAD~1`, and before the check the log says `only the last commit is checked`. The tests read these words. A finding in that commit fails the job whatever began it. With a first commit ever there is no `HEAD~1`, and Clerk fails with `not-checked`, as today.
- **Then a push fails,** also when the last commit is clean, and prints this as it stands, for a person to fill in: `clerk check --base <the last commit that was checked>`, then that `clerk deps` and `clerk scan` need the same base. It fails last, so that lookup, scan and workflow check still see the last commit, as today: on GitLab at the end of the script, after the scan; on GitHub in a step of its own after all the others. No other step fails for this. *Why:* earlier tests run them alone, with no start given.
- **A run that no push began** passes with those words: on GitHub any event but `push`; on GitLab the sources `schedule`, `web`, `api`, `trigger` and `pipeline`. Any other source, or none, counts as a push (N2).
- **Azure** has no such value: `HEAD~1`, with the words on a line that starts `##vso[task.logissue type=warning]`. A comment there says why.
- **GitHub's `concurrency` group** is `clerk-${{ github.event_name == 'pull_request' && github.ref || github.run_id }}`; put its comment right. *Why:* in a shared group a newer run cancels the one still waiting, whose commits nobody then checks. I read that in a search result of GitHub's documentation, not on the page. Runs on main then overlap, which harms nothing: they only read.
### The version
- **`CLERK_PACKAGE: "clerk-of-works==__CLERK_VERSION__"` and, beside `CLERK_REPO`, `CLERK_REF: "v__CLERK_VERSION__"`,** which the SSH install uses: `….git@${CLERK_REF}`. `_ci` in `setup.py` fills in `__version__`. A comment says that moving to a newer version means changing both. Any other `CLERK_PACKAGE` in the file still works. `init` still never edits a pipeline that is there (N1).
- **`doctor`:** for each file of `_pipelines`, `.azure/clerk-pipeline.yml` and `.gitlab/clerk.gitlab-ci.yml` whose `CLERK_PACKAGE` line names plain `clerk-of-works`, one `info` line if it differs from this Clerk: the path, `installs`, then the version or `the newest`, this Clerk's version, and the new `CLERK_PACKAGE` line; `CLERK_REF` too, but only if the file has one. Only no version, and `==` with one version, are plain. Silent if they agree, and for every other requirement, `>=` and `~=` too, as it may hold a login: never print it. It compares `CLERK_PACKAGE` only. A file that cannot be read ends nothing. It cannot see which install a secret chooses.
- **No hash:** pip takes none on its command line (ran).
- **#525's card is merged, and its build changes `_ci`, `doctor` and `install.md` too.** Whichever comes second keeps what both cards promise: `_ci` then also puts the project's main branch in the file.
### Pages
- **`install.md`, "Your pipeline":** the pipeline stays on its version, the two lines to raise, in the same pull request as `clerk init`'s changes; the SSH copy needs the tag; what to write in an older pipeline, one with no `CLERK_REF` line, which installs the newest; a Clerk from main: its pipeline names that version, and fails to install until the release is out. Name no version number there, and keep the words that `tests/test_card_491.py` reads. `set-up-a-project.md` stops saying "newest".
- **`show-findings-in-ci.md`:** what a push is checked against on each host, what to do when it fails for an unknown start, and the hand-added GitHub lookup step with the right base. `work-on-a-restricted-network.md`: the default, that the mirror holds that version, and the tag. `configuration.md`: `CLERK_REF`.
- **Not yet run:** `threat-model.md`, `upgrade-from-engineering-harness.md` and `clerk init --help` offer GitLab or Azure without saying that this project has not run them there. Say it in the words of the other pages (`not yet been run`, or `not yet run`), on a line that names GitLab or Azure. `threat-model.md` is at its 900 words, so there: `` `clerk init` adds none. `clerk init --ci`, with your host's name, adds one; GitLab's and Azure's are not yet run there. (read) ``
- **Changelog:** under "changed", with what to do about an old pipeline.
### Tests
- **Left out:** this repository's own `.github/workflows/ci.yml` compares with `HEAD~1` too. It is a person's to change.
- **No test shows** a run on a platform, the real names of its values, cancelled runs beyond the text of `group:`, the docs' meaning beyond the label, or a real install. The card's tests do not run on Windows. They follow `GITHUB_ENV` from step to step, but not `steps.<id>.outputs`.
- **By hand, and paste it:** `clerk init --ci` for each host, read the file, `pip install` its `CLERK_PACKAGE` in a fresh environment, and run `zizmor` on the GitHub one: I could not.
