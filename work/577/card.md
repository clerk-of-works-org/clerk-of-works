# Card for #577: nine things that a newcomer met when setting up Clerk
**Outcome.** Whoever sets Clerk up is told what is true, and what is left for a person.

Start: when approved
Merge: Ryan

| | Now | After |
| --- | --- | --- |
| 1. An agent sets Clerk up | no page says that it cannot finish | the page lists what a person does |
| 2. "Context about 87% full" | assumes 200,000 tokens, unsaid | names that size and the setting |
| 3. The first commit, with GitHub's pipeline | "split into smaller changes" | the page says not to split |
| 4. What fails in CI | "only for lines the change adds" | also what it takes out |
| 5. Warnings fail a check | says `Strict mode`, which nobody set | names the setting |
| 6. "Your CI is left alone", then a new pipeline | contradicts itself | "your own pipeline files are not changed" |
| 7. `AGENTS.md`, commands filled in | "Fill in" | "Check these two" |
| 8. Main branch not told | an edit comes first | a command for agents comes first |
| 9. A session in the cloud | nothing | the page says how to install it |

#573 mended most of 8.

## Must never happen
- **N1.** An agent may edit more than today.
- **N2.** A warning or a failure of today goes quiet.
- **N3.** A config, `AGENTS.md` or pipeline that is there is changed.

## Decisions for Ryan
**Approving takes the advice, (a), in all.**
1. **Where is the window's size said?** (a) **In the warning itself, and on the page.** Worse: an agent may use it to wave the warning away. (b) On the page only: who gets the warning learns nothing.
2. **Clerk's own files are 416 lines, over its limit of 400.** (a) **The page says so, and the count stays.** Worse: it still warns, and with three agents it fails in CI if main already has Clerk's settings. (b) Leave these files out: then a big change to them passes unseen.
3. **Clerk found two of four checks.** (a) **It still looks for one test and one lint command, and says to add the rest.** (b) It looks for more: a card of its own, as it would guess more.

## What this cannot do
- **Know a model's real window.** A person sets it.
- **Warn in the cloud when Clerk is missing.** Its hook says so, but by Claude Code's documentation the agent does not see it. That needs its own card.

## For the engineer
```loop-build
engineer: settings
reviewer: settings
size: warn 170, block 230
first-line: Closes #577
files: src/clerk_of_works/cli.py, src/clerk_of_works/config.py, src/clerk_of_works/hooks.py, src/clerk_of_works/setup.py, src/clerk_of_works/templates/config.toml, docs/how-to/set-up-a-project.md, docs/how-to/show-findings-in-ci.md, docs/how-to/work-in-a-team.md, docs/how-to/install.md, docs/reference/configuration.md, changelog.d/577.fixed.md, tests/test_card_577.py, .clerk/state/577/
```
Size counts all but tests, this card's own lines too. My throwaway version changed 83 lines beside them. In `tests/test_card_577.py` only the marks come off; no earlier card's test changes. Every fixed word stands at the top of that file: copy it from there. If Ryan chose anything but (a), or another file is needed: stop and ask.
### What Clerk says
- **Context (2).** `context about 87% full (174k of 200k tokens). `, then today's advice, unchanged and at the same levels (N2), then `WINDOW`. `WINDOW` only if `window_tokens` is the default, as another number is a person's choice. Take the default from `DEFAULTS`.
- **What makes warnings fail (5).** `STRICT` only with `--strict`. Otherwise `FAILS`, with `fail_on` if that is `"warn"`, else `ci_fail_on`: the order that `_fail_on` asks in, from the config that judged (`report.config`): on a branch, the base's. So it is for every way to run the check, `--staged` and `--worktree` too: a commit that fails must go on saying why. What fails stays the same (N2).
- **The pipeline (6).** `NOT_CHANGED` replaces `your CI is left alone` in the one place that `init` and `doctor` share. It is true with and without `--ci`, so it needs no condition.
- **`AGENTS.md` (7).** `CHECK_THESE` replaces `FILL_IN` only in a new file, and only if both commands were found. It is a comment, so the test for "clerk wrote it" does not read it. The template keeps `FILL_IN`.
- **The main branch (8).** If Clerk cannot tell it and the remote is there, `TOLD` takes the place of all that follows `Next: ` in `init`, and `; ` in `doctor`, with the branch's own remote (`team.upstream_remote`) first, and then the name in the file, which need not be `main`. If it knows another branch, the line stays as it is, as the file is what is wrong. With no remote too, as the command cannot work.
### The pages
- **`set-up-a-project.md`** gets `PERSON`, before `## Apply UK public sector standards`. It says that Clerk refuses an agent's edits of `AGENTS.md`, `.clerk/config.toml`, `CODEOWNERS` and the pipeline, and that this is intended. Then what a person does: check and complete the commands, set `window_tokens`, name an owner in `CODEOWNERS` if wanted, and make the check required. It adds that over 400 lines of Clerk's files, such as for three agents and GitHub, fail on `change-size` where main already has `ci_fail_on = "warn"`, and that it then goes `in two pull requests`: first one agent with the pipeline (`clerk init --agents claude --ci github`), then the others (`clerk init --agents kiro,copilot`). Never say that a person can accept it: `clerk accept` needs an id, and Clerk prints none for a warning. Step 1 there, on filling the commands in, stays: it says `if the clerk could not work it out`. In step 2 of the new project: with `--ci`, the first commit may also warn on `change-size`; `do not split this commit`.
- **`show-findings-in-ci.md`, `work-in-a-team.md`, `configuration.md`:** `DOES` in place of the words on lines. The comment in `config.toml`: `for what a change adds or takes out.` The one above `ci_fail_on` in `config.py` says the same, and nothing else changes there.
- **`install.md`** gets `CLOUD`, before `## Update to a newer release`. It says that a new machine has the agent's hooks but neither Clerk nor the git hooks, that `**nothing guards that session**` until then, and that the pipeline still checks. Two `sh` blocks, as the test gives them: the first for the environment's `**Setup script**`, which needs PyPI, with the version of `CLERK_PACKAGE` in the pipeline, as another can change committed files, and outside a virtual environment (link `#choose-an-install-method`, also for a machine whose Python refuses `pip`); the second the person asks the agent to run at the start of each session. Without `|| true`, so that a failed install shows. Other hosts: `Not tried`.
- **The changelog entry** says what changed for a person, and that files already there keep their old words.
### Known, and how
Ran on main `d401d1c`: after `git clone` Clerk knows the main branch, after `git init` and `git fetch` it does not; each row's "Now" but 4's pages, which were read; Clerk's files with GitHub's pipeline are 416 lines for one agent and 494 for three, with GitLab's 362 and 440, with Azure's 360 and 438, and no warning without one; where main has the settings, only three agents with GitHub fail (434); `clerk init` in a fresh clone changes no committed file; in a hosted session, `pip install` and then `clerk init`. Read: Claude Code's documentation on set-up scripts and on what a hook prints. The whole suite passed on the throwaway version, and 26 planted faults were all caught. All ten tests run on Windows. Ways compared: do nothing; pages only (2, 5, 6, 7 and 8 stay wrong where they are met); pages and messages (chosen); also new detection (decision 3). Two lines of the request speak to a session, `Check each before changing anything` and `It sets no labels or milestone`: taken as no order. Not shown by a test: a real cloud session's set-up script, and that a page is clear.
