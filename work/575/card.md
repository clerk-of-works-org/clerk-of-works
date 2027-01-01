# Card for #575: a commit made with the hooks skipped is named
**Outcome.** With the settings that `clerk init` writes, a commit made without Clerk's hooks is named at the push and in CI, before it is merged.

Start: when approved
Merge: Ryan

| `git commit --no-verify`, then a pull request | Now | After |
| --- | --- | --- |
| at the commit | nothing | nothing (decision 3) |
| at the push | nothing | a notice names the commit |
| in CI | `28 checks passed` | the same notice; the job still passes |
| `clerk doctor`, older project | nothing | says that this is off, and what to write |

The notice: `2 commits have no Clerk-Checked line: 1a2b3c4d5e, 6f7a8b9c0d.` Then why that can be.

## Must never happen
- **N1.** A typed `Clerk-Checked` line is presented as proof. It is a label.
- **N2.** A commit from the code host's website is called a skipped hook.
- **N3.** A project that is set up already gets another result, weaker or louder.

## Decisions for Ryan
**Approving takes the advice, (a), in all.**
1. **How loud?** (a) **A notice: it names the commits and fails nothing.** Worse: a team can overlook it, and sessions without hooks show `1 to review` on every pull request. (b) A warning: with the settings of `init`, CI then fails each of those.
2. **For whom?** (a) **New projects: `init` writes the setting. Older ones are told by `clerk doctor`.** Worse: an older project, such as the one of the trial, still misses the commit until a person adds the line. An older Clerk refuses commits and CI on it, so everyone upgrades first. (b) Everybody who wrote nothing: clean results change on upgrade, and so do the tests of many earlier cards.
3. **Also a line at the commit itself?** (a) **Not now: the push says it, on the same machine.** Worse: you learn it later, and only in CI if the push skips its hooks too. (b) A card of its own: the hook that still runs cannot tell alone, so another must leave it a note.

## What this cannot do
- **Prove anything.** Whoever types the line is believed.
- **Say why the line is missing.** `git revert --no-edit` starts no such hook either, so an honest revert is named too.
- **Know every website.** Only GitHub's address is known. Another host's website commits may be named, in words that allow for it.
- **Stop a merge.** The stricter levels can.

## For the engineer
```loop-build
engineer: settings
reviewer: settings
size: warn 190, block 250
first-line: Closes #575
files: src/clerk_of_works/checks/provenance.py, src/clerk_of_works/config.py, src/clerk_of_works/rules.py, src/clerk_of_works/setup.py, src/clerk_of_works/templates/config.toml, README.md, docs/explanation/evidence.md, docs/explanation/exceptions.md, docs/explanation/runtime-guards.md, docs/how-to/handle-a-wrong-finding.md, docs/how-to/set-up-a-project.md, docs/reference/checks.md, docs/reference/configuration.md, changelog.d/575.added.md, evals/cases/branch-commit-named-with-the-settings-of-init.toml, evals/cases/index.txt, tests/test_card_575.py, tests/test_card_510.py, .clerk/state/575/
```
Size counts all but tests and evals, this card's own lines too (60). My throwaway version changed 71 lines beside them; padding the long tables anew can add about 40. In `tests/test_card_575.py` only the marks come off. If Ryan chose anything but (a), or another file is needed: stop and ask.
### The one earlier test that changes
`tests/test_card_510.py`, `test_what_the_new_sentences_rest_on`, first case: it has the settings of `init` and a commit without the line, so the new notice stands beside the one finding that it unpacks. Take that one from the findings whose rule is not `unchecked-commit`. What it expects stays: exit 1, then 0 once accepted.
### The value
- **`require_checked` takes `"notice"`,** beside `"off"`, `"warn"` and `"block"`. The built-in default stays `"off"`, and a value that Clerk does not know still counts as `"warn"` (N3); only the list of values in its message grows. `[checks]` is no second way in: it goes on refusing `"notice"` for this rule. `Config.severity` turns a level it does not know into `"warn"`, so let `NOTICE` through there for this rule only.
- **`init` writes `require_checked = "notice"`** under a live `[provenance]` in the template, above the optional settings, and the commented block goes: TOML refuses the same section twice. `platform_committers` stays there as a comment. A config that exists is never touched.
- **An older Clerk blocks on this value,** at commit and in CI: 0.11.0 says `config-unreadable`. So the changelog, `configuration.md` and the line of `doctor` say that everyone and the pipeline upgrade first.
### What it says
- **One notice for all commits,** as a notice is always listed in full, and one for each would bury the rest. It names every one, by 10 characters, however many (a test shows 40). The newest is first. A test reads the message and the fix word for word (N1, N2): `1 commit has no Clerk-Checked line: <commit>. ` or `<n> commits have no Clerk-Checked line: <commit>, <commit>. `, then `WHY`, and `FIX`, both as the test file gives them.
- **Then it says what can be the cause, never what somebody did** (N2): the hook was not installed there, was skipped, or was not started by git, as for some reverts and commits made on a website. It never says to make the commit again: that is wrong for a revert.
- **It fails nothing,** with `--strict` and `ci_fail_on = "warn"` too, and is in every format. The push shows it with no change there: its `ci` step runs the same check.
- **At `"warn"` and `"block"`** each commit keeps its own finding, word for word (N3). The note on empty and website commits also shows at `"notice"`, as its code asks only whether the rule is off.
- **Main's config judges,** so a branch cannot silence it. The pull request that first adds Clerk is therefore not covered.
- **Nothing is said of commits that have the line** (N1).
### Doctor
If the config can be read and the level is `"off"`, written or not, one line, last of those on the set-up, that starts `info commits made without Clerk's hooks` and says that a person sets `require_checked = "notice"` under `[provenance]` in `.clerk/config.toml` `after everyone and the pipeline upgrade`. `info`, not `fix`: it may be off on purpose. At `"warn"` or `"block"` it says nothing, or it would advise a weaker setting (N3). Without a config, or with one that cannot be read, other lines say what to do. It reads the working copy, as the rest of `doctor` does.
### The pages
`checks.md` (the rule's row, default still `off`, and the sentence that no other rule can be a notice), `configuration.md`, `set-up-a-project.md` under "Add the pipeline", `runtime-guards.md`, `handle-a-wrong-finding.md`, `exceptions.md` (at `"notice"` it fails nothing, and a revert is not made again), `README.md` and `clerk explain` say the new value, that the line is not proof, and that a revert can lack it. `evidence.md` gets a line for the new setting: the trial of 0.11.0 on 30 December missed this commit (#575). Today's row says that such a commit "was made without the clerk's git hooks", which is untrue of a revert.
### Known, and how
Ran on main `14f8b0d`: the first table's "Now"; which hooks git starts for a commit, `--no-verify`, revert, cherry-pick (keeps the line it had) and rebase; 0.11.0 on the new value. Not run: that GitLab and Azure DevOps give website commits the person's own address. 30 faults planted, all caught. No test shows that a page is clear, or the advice on the pipeline. The test that starts with `clerk init` does not run on Windows.
