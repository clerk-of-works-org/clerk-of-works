# Card for #471: `clerk init` says what is not protected yet
**Outcome.** `clerk init` ends with what is not protected yet, and one next step for each gap. `clerk doctor` says the same. Covers #472 and #473.

Start: when merged
Merge: Ryan

| A project where | Now | After |
| --- | --- | --- |
| the pre-commit tool runs, without Clerk's entry | a key was committed, unseen | `init` says commits may go unchecked |
| the entry is there, the hook is not | **`doctor` says `ok`**, a key was committed | both say so |
| Clerk's block is pasted | the tool refuses the file; once mended, **every commit is refused** | it works |
| Husky is not set up in this clone | `doctor` says `ok`, a key was committed | both say so |
| no pipeline runs Clerk | `init` is silent | both say so, with the command |
| the hooks may not find Clerk | only `doctor` says so | both say so |

With no gap to see, `init` ends as today. The docs say how to make the check required, and that pushing often protects against a deleted `.git`.
## Must never happen
- **N1.** Your pre-commit config, hooks or pipeline files change beyond what `init` does today.
- **N2.** `init` says something is protected when it is not.
- **N3.** `init` fails, or asks a question, where today it does not.
- **N4.** Clerk's block for the pre-commit tool refuses an honest commit.
## Decisions for Ryan
**Merging takes the advice, (a), in all.**
1. **Who adds Clerk to the pre-commit tool?** (a) **You paste the block.** Until then both say so. (b) A new option writes it when asked: more to build.
2. **How often is a missing pipeline named?** (a) **At every `init`, until there is one.** Worse if you work alone, or run Clerk through a script. (b) Only by `doctor`: easily missed.
3. **May both go beyond what you asked?** (a) **Yes.** Some go from `ok` to `fix` or `warn`; Husky and a Python hook are named. (b) No: `init` then agrees with a wrong `ok`.
## What this cannot do
- **See your code host.** Whether a check is required stays unknown. `init --ci` says so; later only `doctor`.
- **Show steps that somebody tried,** for any host.
- **Mend a block pasted earlier.** Both name its bad line.
- **See all of a pipeline or config,** such as `stages: [manual]`, or an Azure pipeline nobody created.
- **Avoid every false alarm:** the tool added after Clerk, or a Python hook that you made run Clerk.

## For the engineer
```loop-build
engineer: settings
reviewer: settings
size: warn 440, block 560
first-line: Closes #471, closes #472, closes #473
files: src/clerk_of_works/setup.py, src/clerk_of_works/cli.py, docs/how-to/make-the-check-required.md, docs/how-to/set-up-a-project.md, docs/how-to/install.md, docs/how-to/show-findings-in-ci.md, docs/how-to/index.md, docs/how-to/pilot-the-clerk.md, docs/tutorials/try-it-in-10-minutes.md, docs/explanation/runtime-guards.md, docs/reference/commands.md, zensical.toml, changelog.d/471.changed.md, tests/test_card_471.py, tests/test_enforcement.py, tests/test_init_stays_inside.py, .clerk/state/471/
```
Size counts all but tests. My throwaway version changed 328 (264 added, 64 removed), with very short pages; a reader who built it from this card alone changed 372. In `tests/test_card_471.py` only the marks and `until_built` come off. Any other file: stop and ask. If Ryan chose anything but (a), stop and ask.
### One answer for both
- **`init` and `doctor` ask the same functions,** one each for commits, merges and hooks, so they cannot differ. `init` asks after it has written its files. `--dry-run` looks for no gap and names none; it prints the mended block too.
- **An error while looking never ends `init`** (N3), nor `doctor`: that point is then the gap, such as `Merges are not checked: Clerk could not look (PermissionError). Next: mend that, then run clerk doctor`. All three looks need it: today `init` ends well where `.pre-commit-config.yaml` is a folder, or a workflow cannot be read. `doctor` reads the workflow in `lint_in_ci` as well: guard that call too. As root the tests cannot show either.
### What `init` ends with
- **`init` asks nothing new at a terminal, and never runs `pre-commit` or `prek` itself** (N3, N1): that would change git's hooks.
- After everything it says today: `Not protected yet:`, then for each gap `  - <what>: <why>. Next: <one thing>`. `<what>` starts `Commits may go unchecked`, `Merges are not checked`, `Merges may not be stopped` or `Agent hooks may`. One line for each of the three, the first fault only, in the order of this card. No gap: not one byte more than today.
- **With a gap in commits or hooks, step 3 leaves out `The clerk works in the background.`** (N2). A gap in merges alone leaves it. **What `init` begins with promises too much as well,** before anything is known: `detect_profile` says only `no CI found`, or `uses …; your CI is left alone`, and `Commit checks and CI still apply.` goes.
### Commits
- **With a `.pre-commit-config.yaml`, two things must hold:** an `entry:` line that is no comment ends in `sh .clerk/bin/hook pre-commit`, and git's own `pre-commit` hook is executable and has, outside its comments, `hook-impl` (both tools' own hooks do) or a line that runs `pre-commit run` or `prek run`. Naming the tool is not running it, and git skips a hook that is not executable. A comment after the entry (` # …`) is no part of it. `doctor` keeps the labels `clerk hooks in .pre-commit-config.yaml` and `… hook not installed`, which now covers `pre-commit` too. If that hook is there and does not run the tool, say so instead: `git's pre-commit hook does not run the tool that .pre-commit-config.yaml is for`. A missing `pre-push` or `prepare-commit-msg` hook is named by `doctor` only, as today: commits are checked.
- **The block is printed as it must be pasted,** by both: indented as the first `- repo:` of the project's file (any spaces after the dash, comments skipped), with nothing after its last line. *Why:* `describe()` closes its bracket behind it today, and the tool refuses the file (ran). When the entry is there, `init` does not print it again. The block stays in the note of `init`'s action: `test_setup_and_tasks.py` reads it there.
- **Without that file,** use what `doctor` uses today. Where `init` left a hook alone, such as one that is no shell script, both give that reason, not `run clerk init`.
- **The block's `commit-msg` entry becomes** `entry: sh -c 'sh .clerk/bin/hook prepare-commit-msg "$0" commit-msg'` (N4). *Why:* the launcher does not know `commit-msg`, so today's entry refuses every commit. The tool starts no shell and puts the message's file last. With pre-commit 4.7.0 and prek 0.6.2, each in new repositories, commits, a merge and a push then went through, `Clerk-Checked` stayed, and a key was refused (ran). The launcher stays as it is.
- **An old entry is a gap:** where an `entry:` line that is no comment ends in `sh .clerk/bin/hook commit-msg`, both say it `refuses every commit` once its hook is installed, and give the new `entry:` line.
- **Husky:** where only `.husky/pre-commit` has Clerk's block, git's own `pre-commit` hook must be inside `.husky`, exist and be executable, or it is a gap: git keeps `core.hooksPath` after that folder is gone. Next: install your packages, so that Husky sets itself up. With husky 9 set up the key was refused, without it committed (ran).
### Merges
- **Found means:** a line that is no comment runs `clerk check` (or `clerk_of_works check`), or names `clerk.gitlab-ci.yml`, in the files of `_CI_FILES` or `.azure/clerk-pipeline.yml`. `//` starts a comment too, so does ` #` after a command, a `name:` runs nothing, and installing Clerk is not running it.
- **The next thing must work here:** the first of `_CI_FILES` that is there decides: `clerk init --ci github`, `gitlab` or `azure` (`github` if none is); with Jenkins, CircleCI or Bitbucket, add `clerk check --base <your main branch>`; with only `.gitlab/clerk.gitlab-ci.yml`, the `include:` line. Then the page.
- `doctor`: `warn a pipeline runs clerk: …`, or `ok` and an `info` line with `a failing check stops a merge` and `cannot see`. With `--ci` and a pipeline found, `init` says `Merges may not be stopped` and links the page; with `.azure/clerk-pipeline.yml`, it first says to create that pipeline.
### Pages
- **`make-the-check-required.md`:** `## GitHub`, `## GitLab`, `## Azure DevOps`, `## See that it holds` (open a pull request with a made-up key; the merge must be blocked). Each host's part says `Tried on` what, or `not tried`. This repository requires the check `clerk` on `main` (ran, from GitHub's API); nobody clicked through the steps for this card. I could not reach the three hosts' own documentation: read it, or say on the page that you could not. Say which GitHub plans allow this for private repositories only if you read it.
- **`set-up-a-project.md`, `### The pre-commit framework`:** the whole block, `default_install_hook_types`, `pre-commit install` in every clone, `git add` of the config, that `repos: []` loses its brackets, and how to see a made-up key refused. `init` links it.
- **`runtime-guards.md`:** `Clerk cannot stop an agent deleting `.git``, `Clerk cannot bring it back`, `Push often`. **`install.md`:** which ways `hooks can always find`: pipx, `uv tool`, mise, or `.venv` in the project.
- **`pilot-the-clerk.md`** says that `doctor` shows only `ok` or `info`: no longer so without a pipeline. **`index.md`, `show-findings-in-ci.md`, the tutorial** link the new page, `zensical.toml` lists it, and `commands.md` says what `init` and `doctor` now name.
### Tests and evidence
- `test_enforcement.py`: the two fixtures with `entry: sh {adapters.LAUNCHER_PATH}` get ` pre-commit` after it, as Clerk's real entry has; wrap the lines for `ruff`. Their answers stay.
- `test_init_stays_inside.py`, `test_husky_file_gets_the_block_first_and_is_restored`: after `self.init()` the answer is now `fix`, not `ok`, as Husky is not set up there. No other test changes.
- **Run the page by hand with the real pre-commit tool,** from an empty project to the refused key, and paste the output: the tests use a stand-in for it.
- **No test shows** Windows, a real code host, or that the page's steps are right. All but the one for the pages need a POSIX shell.
