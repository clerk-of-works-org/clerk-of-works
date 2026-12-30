# Card for #573: the checks before a push run when the main branch is not called main
**Outcome.** The checks before a push run whatever the main branch is called, or `clerk doctor` says that they do not, and what to write.

Start: when merged
Merge: Ryan

| | Now | After |
| --- | --- | --- |
| new project on `master` | every push goes through, checks skipped | `clerk init` writes `base = "master"`, and pushes are checked |
| project set up before, on `master` | the same, and `clerk doctor` says `ok` | `doctor` and `init` say that they are skipped, and what to write |
| following Clerk's own advice (`git remote set-head`) | **the last warning goes, the checks stay skipped** | the new warning stays until they run |
| `cannot find base branch main` | no way out named | says what to write or run |
| config with `base = "release/1.0"` | only your local copy counts, and a fresh clone has none | the remote's copy comes first |

## Must never happen
- **N1.** Clerk writes a guess, or changes a config that is there.
- **N2.** `clerk doctor` says `ok` for push checks that are skipped because the base branch is missing.
- **N3.** A project whose `main` is there gets another config, pipeline or result, or a new warning.

## Decisions for Ryan
**Merging takes the advice, (a), in all.**
1. **Who puts the branch right?** (a) **`init` writes it into a new config; older projects are told.** Worse: older ones stay unchecked until a person adds the line. Whoever starts on `master` and then renames it to `main` is checked today, and will be skipped until the line is changed; `doctor` says so. (b) The checks ask git each time. Mends all, but two clones may judge one push differently.
2. **A clone that lacks `main`, though `main` is right?** (a) **Say that checks are skipped, with the `git fetch` that mends it.** Worse: a new `fix` line there. (b) Keep saying `ok`: untrue.
3. **The five small points?** (a) **Mend all here.** Worse: `profile B: …` and the count of `clerk deps` change their words for everybody. (b) Leave them.

## What this cannot do
- **Notice a wrong branch that exists.** With a `main` beside the real `trunk`, pushes are compared with `main`, as today.
- **Tell the main branch when git does not know it.** Clerk then says so.
- **Follow a later rename,** while the old branch is still in the clone.
- **Report checks that you switched off** (`pre_push = []`): still `ok`.

## For the engineer
```loop-build
engineer: settings
reviewer: settings
size: warn 240, block 340
first-line: Closes #573
files: src/clerk_of_works/main_branch.py, src/clerk_of_works/team.py, src/clerk_of_works/setup.py, src/clerk_of_works/deps.py, src/clerk_of_works/templates/github-workflow.yml, docs/index.md, docs/reference/checks.md, docs/reference/configuration.md, docs/reference/code-map.md, docs/tutorials/try-it-in-10-minutes.md, changelog.d/573.fixed.md, tests/test_card_573.py, .clerk/state/573/
```
Size counts all but tests. My throwaway version changed 158 lines, and the whole suite passed on it. In `tests/test_card_573.py` only the marks come off; no earlier card's test changes. If Ryan chose anything but (a), or another file is needed: stop and ask.
### Set-up
- **When `init` creates `.clerk/config.toml`,** it writes `base = "<branch>"` under `[team]` in place of the line `# base = "main"`, if `_main_branch` gives a name other than `main` that `_PLAIN` takes, and if neither `<remote>/main` nor `main` is here, with the one remote that `resolve_base` asks (that of the branch's upstream, else `origin`): then the default works, and git's note may be out of date after a rename (N3). Otherwise it is the rule that the pipeline goes by, with or without `--ci`. Do it where the pipeline gets its name (`_with_branch`), as `--init-git` has no branch before. For `main`, or no answer, the file stays byte for byte as today.
- **A config that is there is never touched.** `_main_branch` keeps its order: what the config says, then what git says. The half that asks git moves to a new `main_branch.py` with the rest of the message, as `team.py` needs it, and `test_team_untrusted.py` lets no branch name into a new text of `team.py`: never add to its list. `code-map.md` names the new file beside `team.py`.
### The message
- **It keeps its start,** `cannot find base branch <name>`, then `: ` and the fix. It stays a `git.GitError`, so whoever catches that is unchanged. The fix, first that fits:
  1. The name came from `--base`: ``run `git fetch`, or name a branch or commit that is here``. The setting is not at fault, so never name it.
  2. No branch has a commit, neither here nor as noted of a remote: no fix, the message as today. Never ask about `HEAD` instead: it has none on a new orphan branch, and pushes are skipped there too (N2).
  3. Git tells another main branch, and it is a plain name: ``set `base = "master"` under `[team]` in .clerk/config.toml``.
  4. Otherwise ``set `base` to your main branch under `[team]` in .clerk/config.toml``. If the remote is there and the name plain, add ``; if `main` is right, run `git fetch origin main:refs/remotes/origin/main` ``, with the real names. A plain `git fetch` brings nothing in a clone of one branch. In a shallow clone (`git rev-parse --is-shallow-repository`) the command starts ``git fetch --unshallow origin && ``: without it, the next push is refused, as the two branches share no commit there. Take the remote's prefix off a base such as `origin/main` first.
- **Only plain names go into advice,** as people and agents run it, and none that starts with `-`. The guard on `team.py` does not read the new file, so a test shows this with a branch called `a$(x)`. An agent may not edit the config: a person does.
- **A name with a slash** is looked for on the remote first, then as it stands, only if it comes from the config and does not start with `refs/`, `origin/` or the name of another remote that is there. Then what `init` writes works in the next clone, and no old local copy judges. **Any other keeps today's lookup, as it stands and nothing else:** whatever `--base` names, as the pipelines give `origin/main`, and `base = "origin/main"`. Otherwise whoever pushes a branch called `origin/main` replaces the base, and `deps`, `scan` and the push checks find nothing (N3).
### Doctor and init
- **One function for both,** as #471 asks, through `_look`. It has something to say if any branch has a commit, as above, `pre_push` is not empty and the base cannot be found.
- **`init`** adds the point `Checks before a push are skipped`, after the one on the pipeline's branch.
- **`doctor`** then writes one line that starts `fix  checks before a push: skipped, as Clerk cannot find the base branch <name>; ` and the fix. The line `ok   overlap warning before push and AI commit labels` becomes `ok   AI commit labels`; if a hook is missing, that line stays as today. The new line comes last of the lines on git's hooks, also with the pre-commit tool, and where git runs hooks from outside the repository. If looking fails, the words of `_look` stand. When the base is found, every line is as today.
- **The older warning** on the pipeline stays, `git remote set-head` too: it is about another file.
### The five small points
1. `checks.md`: a commit goes through; in CI it fails where `ci_fail_on = "warn"`, as `clerk init` writes.
2. `clerk deps`: `1 added packages found on the registry, 1 missing`. The start stays, as a test of #198 reads it.
3. The GitHub pipeline names the page `how-to/work-on-a-restricted-network/` by its full address.
4. The tutorial names `clerk deps`, and the home page says that a commit does not look for invented packages: the agent's installs, CI and `clerk deps` do.
5. `doctor` starts `info set-up: <reason>`, with the reasons of today and no letter.

`configuration.md` says that `init` writes `base`.
### Known, and how
Ran on main `0e204de`: every row of the first table, the clone of one branch, and small point 2. Read: the others. 22 faults planted, all caught. No test shows hooks from outside the repository, a missing hook beside a missing base, a name that starts with `-`, `base = "origin/main"` in the fetch advice, or that a page is clear. Only the page test runs on Windows.
