# Card for #471: `clerk init` says what is not protected yet
**Outcome.** `clerk init` ends with what is not protected yet, and one next step for each gap. `clerk doctor` says the same. This covers #472 and #473.

Start: when merged
Merge: Ryan

## Now and after
| A project where | Now | After |
| --- | --- | --- |
| the pre-commit tool runs the hooks, without Clerk's entry | a key was committed, unseen | `init` says commits may go unchecked |
| Clerk's entry is there, but the hook is not installed | **`doctor` says `ok`**, a key was committed | both say so |
| Clerk's block is pasted as printed | the tool refuses the file | it works |
| no pipeline runs Clerk | `init` is silent | both say so, with the command |
| the hooks may not find Clerk | only `doctor` says so | both say so |

With no gap to see, `init` ends as today. New pages say how to make the check required, and that pushing often is what protects you from a deleted `.git`.

## Must never happen
- **N1.** Your pre-commit config, hooks or pipeline files change without your yes.
- **N2.** `init` says something is protected when it is not.
- **N3.** `init` fails, or asks a question, where today it does not.

## Decisions for Ryan
**Merging takes the advice in all.**
1. **Who adds Clerk to the pre-commit tool?**
   - (a) **You paste the block. Advice.** Until then commits stay unchecked, but it is said.
   - (b) A new option writes it when asked. More to build, later.
2. **How often is a missing pipeline named?**
   - (a) **At every `init`, until there is one. Advice.** Worse for somebody alone without a pipeline, and for a project that runs Clerk through a script: it is told that none was found.
   - (b) Only by `doctor`. New users then miss it.
3. **May `doctor` get stricter, beyond what you asked?**
   - (a) **Yes. Advice.** Some projects go from `ok` to `fix`. A hook of your own that Clerk cannot join is named too.
   - (b) No. `init` then agrees with a wrong `ok`.

## What this cannot do
- **See your code host.** Clerk cannot tell whether a check is required. After `init --ci` it says to do that; later only `doctor` does.
- **Show the GitLab and Azure steps.** Nobody has tried them, and the page says so.
- **Notice Husky that is not installed.** Both stay silent, as today.
- **Avoid every false alarm:** Windows, or the tool added after Clerk.

## For the engineer
```loop-build
engineer: settings
reviewer: settings
size: warn 340, block 440
first-line: Closes #471, closes #472, closes #473
files: src/clerk_of_works/setup.py, src/clerk_of_works/cli.py, docs/how-to/make-the-check-required.md, docs/how-to/set-up-a-project.md, docs/how-to/install.md, docs/how-to/show-findings-in-ci.md, docs/how-to/index.md, docs/how-to/troubleshoot.md, docs/tutorials/try-it-in-10-minutes.md, docs/explanation/runtime-guards.md, docs/reference/commands.md, docs/reference/code-map.md, README.md, zensical.toml, changelog.d/471.changed.md, tests/test_card_471.py, tests/test_enforcement.py, .clerk/state/471/
```
Size counts all but tests. My throwaway version added 200 lines, with very short pages. In `tests/test_card_471.py` only the marks and `until_built` come off. Any other file: stop and ask. If Ryan chose anything but (a), stop and ask.
### One answer for both
- **`init` and `doctor` ask the same functions,** one each for commits, merges and hooks, so they cannot differ. `init` asks after it has written its files. `--dry-run` stays as it is.
- **An error while looking never ends `init`** (N3): that point is then named as not looked at. Today `init` ends well where `.pre-commit-config.yaml` is a folder.
### What `init` ends with
- After everything it says today: `Not protected yet:`, then for each gap `  - <what>: <why>. Next: <one thing>`. `<what>` starts `Commits may go unchecked`, `Merges are not checked`, `Merges are not stopped` or `Agent hooks may`. No gap: not one byte more than today.
- **With a gap in commits or hooks, step 3 leaves out `The clerk works in the background.`** (N2). A gap in merges alone leaves it.
### Commits
- **With a `.pre-commit-config.yaml`, two things must hold:** a line that is no comment ends in `sh .clerk/bin/hook pre-commit`, and git's own `pre-commit` hook is executable and calls `pre-commit` or `prek` outside its comments. `doctor` keeps the labels `clerk hooks in .pre-commit-config.yaml` and `… hook not installed`, which now covers `pre-commit` too.
- **The block is printed as it must be pasted,** by both: indented as the first `- repo:` of the project's file, with nothing after its last line. *Why:* `describe()` closes its bracket behind it today, and the tool refuses the file (ran). When the entry is there, `init` does not print it again.
- **Without that file,** use what `doctor` uses today. Where `init` left a hook alone, such as one that is no shell script, both give that reason, not `run clerk init`.
- **DRAFT, not settled: the block's `commit-msg` entry.** It runs `sh .clerk/bin/hook commit-msg`, which the launcher does not know, and Clerk then ends with an error (seen once with the real tool). It must be corrected before this card is handed over, with a test that an honest commit goes through.
### Merges
- **Found means:** a line that is no comment runs `clerk check` (or `clerk_of_works check`), or names `clerk.gitlab-ci.yml`, in the files of `_CI_FILES` or `.azure/clerk-pipeline.yml`. Installing Clerk is not running it. If only `.gitlab/clerk.gitlab-ci.yml` is there, the next thing is the `include:` line.
- `doctor`: `warn a pipeline runs clerk: …`, or `ok` and an `info` line with `a failing check stops a merge` and `cannot see`. With `--ci` and a pipeline found, `init` says `Merges are not stopped` and links the page.
### Pages
- **`make-the-check-required.md`:** `## GitHub`, `## GitLab`, `## Azure DevOps`, `## See that it holds` (open a pull request with a made-up key; the merge must be blocked). Each host's part says `Tried on` what, or `not tried`. This repository requires the check `clerk` on `main` (ran, from GitHub's API); nobody clicked through the steps for this card. I could not reach the three hosts' own documentation: read it, or say on the page that you could not. Say which GitHub plans allow this for private repositories only if you read it.
- **`set-up-a-project.md`, `### The pre-commit framework`:** the whole block, `default_install_hook_types`, `pre-commit install` in every clone, `git add` of the config, that `repos: []` loses its brackets, and how to see a made-up key refused. `init` links it.
- **`runtime-guards.md`:** `Clerk cannot stop an agent deleting `.git``, `Clerk cannot bring it back`, `Push often`. **`install.md`:** which ways `hooks can always find`: pipx, `uv tool`, mise, or `.venv` in the project.
### Tests and evidence
- `test_enforcement.py`: the two fixtures with `entry: sh {adapters.LAUNCHER_PATH}` get ` pre-commit` after it, as Clerk's real entry has. Their answers stay.
- **Run the page by hand with the real pre-commit tool,** from an empty project to the refused key, and paste the output: the tests use a stand-in for it.
- **No test shows** Windows, a real code host, or that the page's steps are right. All but the one for the pages need a POSIX shell.
