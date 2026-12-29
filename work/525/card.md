# Card for #525: Clerk says what removing it leaves behind, and set-up commits no virtual environment
**Outcome.** Somebody new can set Clerk up and remove it by the pages.
**Beyond the request:** N3, a person's file in a skill folder, odd settings, Azure's pipeline, a new `doctor` warning, and `[team] base` naming the pipeline's branch.

Start: when merged
Merge: Ryan

| | Now | After |
| --- | --- | --- |
| `clerk uninstall` | does not name the pipeline, which runs on | lists what stays, pipeline first, and how to remove the package |
| with the pre-commit tool | **every later commit is refused** | commits go through |
| `.venv` with Python 3.12 | committed whole | left out |
| "Merges may not be stopped" | said once, after `init --ci` | said at every `init` |
| main branch is `master` | direct pushes unchecked, unsaid | the pipeline names `master`, or Clerk says that it could not tell |
| `check --base` with a missing branch | "make the change readable to git" | "there is no `origin/main` here" |
| `init` with nothing new | "Commit the new files" | that step goes |

## Must never happen
- **N1.** Clerk deletes a pipeline or a project's file unasked, or changes more than today, except `.venv` in `.gitignore`.
- **N2.** Clerk or a page says that something is protected when Clerk cannot see it, or drops a true warning.
- **N3.** Removing Clerk leaves something that refuses honest commits.
## Decisions for Ryan
**Merging takes the advice, (a), in all.**
1. **How often is "Merges may not be stopped" said?** (a) **At every `init`, for good.** This reverses #471. Worse: even when all is well. (b) As today: easily missed.
2. **What if something still starts Clerk when you remove it?** (a) **Its launcher file stays, and Clerk names what uses it.** (b) Delete it: commits or agents then fail.
3. **What if Clerk cannot tell your main branch?** (a) **The pipeline says `main`, and `init` and `doctor` warn.** Worse: whoever made the project locally and pushed it, not cloned it, reads this though `main` is right, until one git command or setting. (b) Stay silent: wrong guesses go unseen.
## What this cannot do
- **Lift a required check.**
- **Mend other people's clones.** Hooks from 0.9.0 or older then refuse commits, so `uninstall` in each clone first.
- **See a main branch renamed on the host,** until git is told.
- **Correct a pipeline that is there.**
- **Leave out a virtual environment by another name,** or one committed.
- **Clear old notes on main:** see #523.

## For the engineer
```loop-build
engineer: settings
reviewer: settings
size: warn 560, block 680
first-line: Closes #525
files: src/clerk_of_works/setup.py, src/clerk_of_works/cli.py, src/clerk_of_works/git.py, src/clerk_of_works/checks/__init__.py, docs/how-to/set-up-a-project.md, docs/how-to/install.md, docs/how-to/work-solo.md, docs/how-to/pilot-the-clerk.md, docs/how-to/make-the-check-required.md, docs/tutorials/try-it-in-10-minutes.md, docs/explanation/design-principles.md, docs/reference/commands.md, docs/reference/configuration.md, docs/reference/code-map.md, changelog.d/525.changed.md, tests/test_card_525.py, tests/test_card_471.py, tests/test_setup_and_tasks.py, .clerk/state/525/
```
Size counts all but tests. My throwaway version changed 270 lines (248 added, 22 removed), with short pages, no changelog, and `uninstall` still too long for the linter: split it. The challenger's changed 434, with four of the pages untouched. In `tests/test_card_525.py` only the marks come off. If Ryan chose anything but (a), or another file is needed: stop and ask.
### Removal
- **The list** begins `Still there.` and has one line for each place, as `  - <path>: <what>`. First each pipeline that `_pipelines` finds, or `.azure/clerk-pipeline.yml`, if it runs `clerk check`, whoever wrote it: it `still runs Clerk` on the code host; if the check is `required` there, `lift` that first, or no change can merge; then take Clerk out, or delete the file if it holds nothing else. Next `.gitlab/clerk.gitlab-ci.yml`, if it is there: it holds Clerk's jobs, which run `only if your pipeline includes` them, so never say that it runs. A pipeline that includes it runs Clerk, and stands among the first. Then what still starts the launcher. Then `AGENTS.md`, `CLAUDE.md`, `.gitignore`, `.gitattributes`, each only if something of Clerk's is in it, `.claude/settings.json` if it is now `{}`, and `.clerk`.
- **Nothing ends it early.** A place that cannot be read is listed as such, and counts as one that starts the launcher. Settings that are JSON of another shape, such as `{"hooks": {"Stop": ["x"]}}`, end `uninstall` with an error today: leave them and say so. Write the settings only if Clerk's hooks were in them.
- **A skill folder** loses Clerk's `SKILL.md`, and goes only if it is then empty. Today a person's own file in it is deleted too (N1). Otherwise a line says that it stays.
- **The launcher** goes last, after the git hooks. It stays while a line that does not start with `#` names `.clerk/bin/hook` in any file of the project that git tracks or would add (`git grep --untracked`), but for `.clerk/` and `*.md`; in any file of the hooks folder or `.husky/`; or in `.claude/settings.json` or `.claude/settings.local.json`. That line reads `  - <path>: names .clerk/bin/hook, …`. It may be prose, which errs to the safe side, so never say that it starts it. Without the file, the shell ends with an error: git refuses the commit, and Claude Code takes exit 2 for a block. A launcher outside the repository is reported as `left …`, as today, also when something still starts it. Once it is removed, the report says to run `clerk uninstall` `in each clone` before that clone gets this change.
- **It ends** by saying that Clerk looked only in the places it knows, then `The package is still installed`, with `pipx uninstall clerk-of-works` as an example and the page's address with `#remove-it`. Clerk cannot tell which tool installed it, so it never claims to.
### Set-up
- **`.venv`** joins the block for `.gitignore`, with no slash, as it may be a link. Where no block is written now, add two lines at the end, ``# added by `clerk init` `` and `.venv`, only if `git status` shows something new in `.venv` and nothing in it is committed. Python 3.13's ignores itself, and `git check-ignore .venv` does not see that. Never put the block's own marker there: it would keep the block out for good. Keep every other byte. Removal knows the line by the comment above it.
- **The main branch,** first answer wins: `[team] base` where the project's config writes it, `main` too, without `origin/` before it, or the name of another remote that is there (so not `release/` in `release/1.0`, if no remote is called that); the branch that the remote's note names (`refs/remotes/origin/HEAD`), if that branch is there, where the remote is that of the current branch's upstream, else `origin`, as `team.upstream_remote` says; with no remote at all, the only local branch, or the unborn one, if it is called `main`, `master` or what `init.defaultBranch` says. Otherwise it is not known. The branch somebody stands on may be a feature.
- **Write it when the pipeline is created,** after `git init`, as `--init-git` has no branch before. GitHub's `push: branches:` and Azure's `trigger:` name it, quoted, so that YAML reads `on` or `1.0` as text. GitLab asks GitLab. The hosts read some characters as patterns: a name with more than letters, digits and `. _ / -` is not written, and the gap below says so. The templates keep `main`.
- **The new gap,** `Pushes may not be checked`, comes after the one on merges, from one function for `init` and `doctor` (there `warn`), as #471 asks. It reads only a line shaped as Clerk writes it, in Clerk's own GitHub or Azure file. It says ``<file> names `main` ``, and then the project's branch, or `Clerk could not tell your main branch`. The next step then: change the file if that is wrong; if it is right, set `base` under `[team]`, or with a remote run `git remote set-head <remote> --auto`, which fails while the remote is empty.
- **`Merges may not be stopped`** comes whenever a pipeline runs Clerk, in the same words as today. `init` no longer needs `--ci` for it.
- **`Commit the new files`** is said only if `git status` shows something in the places that Clerk writes to: a fixed list, the pipeline files too, not this run's plan, which leaves out what an earlier run wrote. The other steps are numbered again.
- **A missing base,** in `clerk check` alone: if `git rev-parse --verify -q` ends with 1, ``there is no `<base>` here``, and advice to run `git fetch` or name a branch or commit that is there. It stays `[block] not-checked` and exit 1. Every other failure of git keeps today's words.
### Pages
- **Set up a project:** "Remove it" lists the same, with `pipx uninstall`, `pip uninstall`, `uv tool uninstall` (each with `clerk-of-works`) and `mise unuse -g pipx:clerk-of-works`; `uninstall` in each clone; the commit that removes Clerk may get notices or a warning from the pipeline that is still there; the first commit prints `protected-change` notices, which is expected. **Install:** `info` lines are not called optional, as one names what Clerk cannot see. **Configuration:** `[team] base` also decides which branch a new pipeline names. **Work solo:** `git switch -c` first; before the merge `clerk task clear-notes`, as the team page explains; after it `clerk task finish`. The other pages named change only where they now say something untrue. #510 has changed some of these pages, and the build of #272 will, with `git.py` and `checks/__init__.py`: keep what their cards promise.
### Tests of others that change
- **`test_card_471.py`, `test_a_pipeline_is_looked_for_by_both`:** where a pipeline is found, not "as short as today" but exactly one point, `Merges may not be stopped`. **`test_when_nothing_is_missing_the_end_is_todays`:** `init` ends with `TODAY`, then `Not protected yet:` and that one point. Decision 1 is the reason for both.
- **`test_setup_and_tasks.py`, `test_uninstall_removes_hooks_but_keeps_user_content`:** the last line of the report no longer names `AGENTS.md`; a line `  - AGENTS.md: …` is in the report.
### Known, and how
Ran on main `7f04e08`: every row of the table, but for `.venv`, where only the missing rule was run (Python 3.13 ignores its own). The pre-commit tool was a stand-in. Relayed: 1,127 files with Python 3.12. Also ran: a wrapper script, a clone with 0.9.0 hooks, and a skill folder with a person's file, each with the fault named above. From memory, as their pages could not be reached: how GitHub and Azure match branch names. Look it up before you rely on it. 28 faults planted, all caught. A first direct push of a single commit has no `HEAD~1` to compare with: so it is on `main` today, and stays. No test shows a run on a code host, the pattern rule there, an unreadable file (as root all can be read), or that a page is clear. Left as they are, for another issue: `init` rewrites a `.gitignore`, `.gitattributes` or `CLAUDE.md` with other line endings or not in UTF-8. On Windows only the page test runs.
