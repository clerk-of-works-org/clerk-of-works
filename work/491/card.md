# Card for #491: the public docs, made ready for the next release
**Outcome.** Somebody who upgrades finds the steps in one place, and what is broken, old or too wide in the docs is put right. Words only.

Start: when merged
Merge: Ryan

**Merge this after the build of #281 is merged.** The build starts at once, and point 5 links to the page that #281 adds.

| | Now | After |
| --- | --- | --- |
| 1 | the steps for the pre-commit tool show as 1, 1, 1, 2 | 1, 2, 3, 4 |
| 2 | the steps after an upgrade are on two pages; the advice fails with mise | one list on the install page |
| 3 | only the changelog says that your users' pipeline moves on release day | the install page says so, and how to stay on one version |
| 4 | the tutorial says every commit and agent action is checked | it says where, and that hooks can be skipped |
| 5 | the page on requiring the check names one limit | it links to all of them |
| 6 | 61 and 27 eval cases, both old | no numbers |
| 7 | 0.7.1 and 0.7.2 in examples | no versions |
| 8 | the changelog says only CI names an emptied launcher | a commit too, though not everywhere |
## Must never happen
- **N1.** A page promises more than Clerk does.
- **N2.** Words that #281 settles are changed here.
## Decisions for Ryan
**Merging takes the advice, (a), in both.**
1. **May the build mend what is wrong beside the eight?** (a) **Yes, four things:** the upgrade commands, Clerk's own notice that names pip to uv users (the page warns of it), "every agent action", and a list naming 2 of 6 known gaps. Worse: that page only says where they are, and the tutorial promises less. (b) No: those stay wrong.
2. **What do we advise for a pipeline?** (a) **Show both ways; the newest stays the default.** Worse if you fix a version: no mends until you raise it, and CI can fail when a colleague upgrades first. (b) Advise one version for all: old Clerks stay in use.
## What this cannot do
- **Stop a pipeline moving by itself** (#274), **or mend the notice:** that is code.
- **Show that it works on GitLab, on Azure DevOps or over SSH.** Nobody ran those, and the page says so.
- **Prove N1 or N2 by a test.** Tests know today's sentences and some words. Reading is yours.

## For the engineer
```loop-build
engineer: settings
reviewer: settings
size: warn 200, block 270
first-line: Closes #491
files: docs/how-to/set-up-a-project.md, docs/how-to/install.md, docs/how-to/work-in-a-team.md, docs/how-to/make-the-check-required.md, docs/how-to/add-an-eval-case.md, docs/tutorials/try-it-in-10-minutes.md, docs/explanation/how-it-works.md, changelog.d/199.changed.md, changelog.d/491.changed.md, tests/test_card_491.py, tests/test_card_471.py, .clerk/state/491/
```
Size counts all but tests. My throwaway version changed 139 lines (89 added, 50 removed), 66 of them only indented; a reader who built it from an earlier text of this card changed 117. In `tests/test_card_491.py` only the marks and `until_built` come off. Any other file: stop and ask. If Ryan chose anything but (a), stop and ask. "Ran" is Linux, 27 December 2026, Clerk from main at `9eb9cf6`.
- **First, look for `docs/explanation/threat-model.md` on main.** If it is not there, #281's build is not merged: ask Ryan, and make no page or link of your own in its place.
- **N2:** #281's card (`work/281/card.md`) settles the README, `SECURITY.md` and the sentences its tests name. In `how-it-works.md` change one table row only: no test holds that, so paste its diff in the pull request. Bring main in before you start: #490 changes `set-up-a-project.md` too.
- **1.** Indent both code blocks by four spaces under their steps, and put a blank line before step 4, or `rumdl` finds a new fault (ran: the site then shows 1 to 4). Change nothing else there. This changes `test_the_pages_say_it` in `tests/test_card_471.py`, which looks for the block unindented: it now looks for `textwrap.indent(pre_commit_yaml_block(), "    ")`. Its other answers stay.
- **2.** In `install.md`, under `## Update to a newer release`, one numbered list: read the changelog; upgrade; `clerk init`, by everyone, once in each clone, at every upgrade, as git's hooks are not shared; `clerk doctor`, and do what each `fix` or `warn` line says, as the `info` lines are optional. Say that one person commits what `init` changed, `once everyone has upgraded`, as an older Clerk's `init` writes the older launcher back. `work-in-a-team.md` links there, and its `after upgrading from 0.9.0 or older` becomes `after an upgrade`, or the two pages disagree. The clause `until then their commits ask for it` goes: a commit asks only where the git hooks are from 0.9.0 or older (ran). Say that in a sentence of its own, with `0.9.0 or older` in it.
  - The commands: `pipx upgrade clerk-of-works`, `pip install --upgrade clerk-of-works`, `uv tool upgrade clerk-of-works`, `mise upgrade pipx:clerk-of-works` (ran, 0.8.0 to 0.9.0; for uv only that it finds nothing newer). `Add --upgrade to the command` goes: `mise use` refuses it. An install from git runs its install command again with `--upgrade`: run that before you write it. After an install at an `exact version`, uv and mise stay there (ran): `uv tool install clerk-of-works@latest`, which uv itself advises, or `mise use -g pipx:clerk-of-works@latest` (ran).
  - **`doctor` and the notice name pip to uv users** (ran), and by the code to mise users: `upgrade_command` knows only pipx and pip. So the page says `The notice may name pip` and to use the tool you installed with, and no longer promises `the exact command`. The notice stands under a heading of its own after `### Your pipeline`, `### The notice of a new release`.
  - After `init`, say to read `git diff` and that one person commits it. From 0.9.0, `init` renewed the four git hooks and added 11 lines to Clerk's own `AGENTS.md` (ran), which #490 ends. So name no file: the steps must be true before and after #490.
- **3.** In the same part, a heading `### Your pipeline`, for what `clerk init --ci` writes, never "Clerk's own pipeline". The pipeline installs the `newest` Clerk on each fresh machine, so it can move before the people do, and a new check can fail what passed the day before. To stay: `CLERK_PACKAGE: "clerk-of-works==<version>"`, with the word `<version>`, as a number would age. A second `clerk init --ci` leaves that line (ran). Raise it in the `same pull request` as the files that `init` changed, and say why with the words `an older Clerk in CI can fail them`. *Can,* as the check for it, `hook-launcher`, is newer than 0.9.0, which does not know it (ran). From the next release on it warns, and that fails CI in the config that `clerk init` writes (`ci_fail_on = "warn"`). Then, word for word, ``A pipeline with the secret `CLERK_SSH_KEY` ignores `CLERK_PACKAGE` ``: it installs the main branch of the copy that `CLERK_REPO` names, so it moves at each merge there and not on release day. To stay, write `.git@v<version>` for `.git` in the install line (read; the tag was installed over HTTPS, ran). One sentence is, word for word, `Not tried: a run on GitHub, GitLab or Azure DevOps, or the install over SSH.` `set-up-a-project.md`, `## Add the pipeline`, links to `install.md#your-pipeline`.
- **4.** `A commit is checked only where the git hooks are set up and nobody skips them.` stands in the tutorial word for word, and no sentence there says every, each or all commits or agent actions. Say too that each clone needs `clerk init`, and link the step for the pre-commit tool. Name no way to skip that is not there today.
- **5.** The last paragraph of `make-the-check-required.md` stays, from `A required check does not stop a change that edits the pipeline file` on, and links to `../explanation/threat-model.md#what-the-clerk-does-not-claim`.
- **6.** The sample shows the four lines that the evals print, with `<n>` for each number: `Caught`, `Stayed quiet on`, `Said what it could not check in`, `Known gaps:`. The list of gaps, with its heading, becomes one or two sentences that name no gap: they are the cases named `gap-`, each with a `known_gap` note. Generated examples are #216.
- **7.** In `install.md` the notice shows `<your version> -> <newest version>`. In `how-it-works.md` the row says "Release the next version".
- **8.** In `199.changed.md`, `(only CI names it)` becomes a clause with `CI names it, and so does a commit, though not everywhere, for example`. A commit does not where the `pre-commit tool` runs the hooks, where a hook is no shell script, or in a clone where `clerk init` was not run again (read, `runtime-guards.md`): name the first as an example, never as the only one. If a release has moved the line into `CHANGELOG.md`, stop and ask.
- **`changelog.d/491.changed.md`** is one line: where the steps stand, and what was corrected. `.clerk/state/491/` holds the notes that `clerk task` writes.
- **No test holds** a sentence that takes back what a fixed one says, such as "one run for the whole project is enough"; the clause on `CLERK_REPO`; or that `git diff` is read first. Read for these yourself.
- **Run every command that the changed parts give,** in throwaway folders, and paste the output. What you cannot run, the page marks as not tried. Build the site with `mise run docs:build` and look at the four steps. `rumdl` finds 61 faults in the docs today, none of them yours: add none, and leave those.
- **Not here:** the table of checks by language and the secret formats (#281), generated examples (#216), the templates (#274), and the example tag in `CONTRIBUTING.md`, which shows a form.
