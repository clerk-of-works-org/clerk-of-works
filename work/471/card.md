# Card for #471: `clerk init` says what is not protected yet
**Outcome.** `clerk init` ends with what is not protected yet, and one next step for each gap. `clerk doctor` says the same. This covers #472 and #473.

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
- **N1.** Your pre-commit config, hooks or pipeline files change without your yes.
- **N2.** `init` says something is protected when it is not.
- **N3.** `init` fails, or asks a question, where today it does not.
- **N4.** Clerk's block for the pre-commit tool refuses an honest commit.
## Decisions for Ryan
**Merging takes the advice, (a), in all.**
1. **Who adds Clerk to the pre-commit tool?** (a) **You paste the block.** Until then commits stay unchecked, and both say so. (b) A new option writes it when asked: more to build, later.
2. **How often is a missing pipeline named?** (a) **At every `init`, until there is one.** Worse if you work alone, or run Clerk through a script. (b) Only by `doctor`: new users miss it.
3. **May `doctor` get stricter, beyond what you asked?** (a) **Yes.** Some projects go from `ok` to `fix` or `warn`. (b) No: `init` then agrees with a wrong `ok`.
## What this cannot do
- **See your code host.** Clerk cannot tell whether a check is required. After `init --ci` it says to do that; later only `doctor` does.
- **Show tried GitLab and Azure steps.** Nobody tried them, and the page says so.
- **Mend a block pasted earlier.** Both name its bad line and the new one.
- **Avoid every false alarm:** the tool added after Clerk, or a hook in Python that you made run Clerk.

## For the engineer
```loop-build
engineer: settings
reviewer: settings
size: warn 420, block 540
first-line: Closes #471, closes #472, closes #473
files: src/clerk_of_works/setup.py, src/clerk_of_works/cli.py, docs/how-to/make-the-check-required.md, docs/how-to/set-up-a-project.md, docs/how-to/install.md, docs/how-to/show-findings-in-ci.md, docs/how-to/index.md, docs/how-to/troubleshoot.md, docs/tutorials/try-it-in-10-minutes.md, docs/explanation/runtime-guards.md, docs/reference/commands.md, docs/reference/code-map.md, README.md, zensical.toml, changelog.d/471.changed.md, tests/test_card_471.py, tests/test_enforcement.py, tests/test_init_stays_inside.py, .clerk/state/471/
```
Size counts all but tests. My throwaway version changed about 295 (235 added, 59 removed), with very short pages. In `tests/test_card_471.py` only the marks and `until_built` come off. Any other file: stop and ask. If Ryan chose anything but (a), stop and ask.
### One answer for both
- **`init` and `doctor` ask the same functions,** one each for commits, merges and hooks, so they cannot differ. `init` asks after it has written its files. `--dry-run` stays as it is.
- **An error while looking never ends `init`** (N3): that point is then named as not looked at. Today `init` ends well where `.pre-commit-config.yaml` is a folder.
### What `init` ends with
- After everything it says today: `Not protected yet:`, then for each gap `  - <what>: <why>. Next: <one thing>`. `<what>` starts `Commits may go unchecked`, `Merges are not checked`, `Merges are not stopped` or `Agent hooks may`. No gap: not one byte more than today.
- **With a gap in commits or hooks, step 3 leaves out `The clerk works in the background.`** (N2). A gap in merges alone leaves it.
### Commits
- **With a `.pre-commit-config.yaml`, two things must hold:** a line that is no comment ends in `sh .clerk/bin/hook pre-commit`, and git's own `pre-commit` hook is executable and calls `pre-commit` or `prek` outside its comments. `doctor` keeps the labels `clerk hooks in .pre-commit-config.yaml` and `… hook not installed`, which now covers `pre-commit` too. A missing `pre-push` or `prepare-commit-msg` hook is named by `doctor` only, as today: commits are checked.
- **The block is printed as it must be pasted,** by both: indented as the first `- repo:` of the project's file, with nothing after its last line. *Why:* `describe()` closes its bracket behind it today, and the tool refuses the file (ran). When the entry is there, `init` does not print it again. The block stays in the note of `init`'s action: `test_setup_and_tasks.py` reads it there.
- **Without that file,** use what `doctor` uses today. Where `init` left a hook alone, such as one that is no shell script, both give that reason, not `run clerk init`.
- **The block's `commit-msg` entry becomes** `entry: sh -c 'sh .clerk/bin/hook prepare-commit-msg "$0" commit-msg'` (N4). *Why:* the launcher does not know `commit-msg`, so today's entry refuses every commit. The tool starts no shell and puts the message's file last. With pre-commit 4.7.0 and prek 0.6.2, each in new repositories, commits, a merge and a push then went through, `Clerk-Checked` stayed, and a key was refused (ran). The launcher stays as it is.
- **An old entry is a gap:** where a line that is no comment ends in `sh .clerk/bin/hook commit-msg`, both say `refuses every commit` and give the new `entry:` line.
- **Husky:** only `.husky/pre-commit` has Clerk's block, and git's hooks folder is not inside `.husky`: a gap. With husky 9 set up the key was refused, without it committed (ran).
### Merges
- **Found means:** a line that is no comment runs `clerk check` (or `clerk_of_works check`), or names `clerk.gitlab-ci.yml`, in the files of `_CI_FILES` or `.azure/clerk-pipeline.yml`. Installing Clerk is not running it. If only `.gitlab/clerk.gitlab-ci.yml` is there, the next thing is the `include:` line.
- `doctor`: `warn a pipeline runs clerk: …`, or `ok` and an `info` line with `a failing check stops a merge` and `cannot see`. With `--ci` and a pipeline found, `init` says `Merges are not stopped` and links the page.
### Pages
- **`make-the-check-required.md`:** `## GitHub`, `## GitLab`, `## Azure DevOps`, `## See that it holds` (open a pull request with a made-up key; the merge must be blocked). Each host's part says `Tried on` what, or `not tried`. This repository requires the check `clerk` on `main` (ran, from GitHub's API); nobody clicked through the steps for this card. I could not reach the three hosts' own documentation: read it, or say on the page that you could not. Say which GitHub plans allow this for private repositories only if you read it.
- **`set-up-a-project.md`, `### The pre-commit framework`:** the whole block, `default_install_hook_types`, `pre-commit install` in every clone, `git add` of the config, that `repos: []` loses its brackets, and how to see a made-up key refused. `init` links it.
- **`runtime-guards.md`:** `Clerk cannot stop an agent deleting `.git``, `Clerk cannot bring it back`, `Push often`. **`install.md`:** which ways `hooks can always find`: pipx, `uv tool`, mise, or `.venv` in the project.
### Tests and evidence
- `test_enforcement.py`: the two fixtures with `entry: sh {adapters.LAUNCHER_PATH}` get ` pre-commit` after it, as Clerk's real entry has. Their answers stay.
- `test_init_stays_inside.py`, `test_husky_file_gets_the_block_first_and_is_restored`: after `self.init()` the answer is now `fix`, as Husky is not set up there; then `git config core.hooksPath .husky/_`, and it is `ok`. No other test changes.
- **Run the page by hand with the real pre-commit tool,** from an empty project to the refused key, and paste the output: the tests use a stand-in for it.
- **No test shows** Windows, a real code host, or that the page's steps are right. All but the one for the pages need a POSIX shell.
