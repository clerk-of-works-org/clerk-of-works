# Card for #179: a person can let agents edit a template that has a protected name
**Outcome.** One line that you put on main lets agents edit one such file. Without a line, everything stays as it is.

Start: when merged
Merge: Ryan

| An agent edits | Now | After, with a line for it on main |
| --- | --- | --- |
| `templates/CLAUDE.md` | blocked | allowed |
| `packages/web/.mcp.json` | blocked | allowed |
| `templates/azure-pipelines.yml` | blocked | allowed |
| `src/app.py` | allowed | allowed, no line needed |

The line is `protected_allow = ["templates/CLAUDE.md"]` in Clerk's config. A refused edit says how to add it.
## Must never happen
- **N1.** An agent allows a file for itself.
- **N2.** A wide pattern lets go a copy that really governs, unsaid.
- **N3.** Agent hook, commit hook and CI disagree on whether a file is protected.
- **N4.** A branch is judged by its own line, not main's.
- **N5.** Without a line, something is let go that is blocked today.
## Decisions for Ryan
**Merging takes the advice, (a), in all.**
1. **What may a line name?** (a) **One whole path.** A pattern allows nothing, and fails each commit and CI. Each template needs a line. It can be a package's `CLAUDE.md`, which Claude really reads: the docs warn of it. (b) Folders too, such as `templates/**`: fewer lines, but files nobody thought of go too.
2. **Is a change to an allowed file still named at commit and in CI?** (a) **No:** all layers then agree. Worse: a reviewer gets no notice, also for a package's `CLAUDE.md`. (b) Yes: a notice for every template change.
3. **Which copy of the line counts?** (a) **Only that of `origin`'s main branch.** Worse: useless with no such remote, and a clone needs `git fetch`. (b) The local main too: an agent can commit there.
## What this cannot do
- **Hold an agent that rewrites git's own notes** on its machine. CI still names the file.
- **Know main's name in every clone.** With no note of it, Clerk takes `main`. If yours is `trunk`, an agent can push a `main` and be believed.
- **Keep an agent off main.** Only your code host's rules do.
- **Make a pull request into another branch agree:** CI goes by that branch's list.
- **Always see that a governing file, or its folder, links to the allowed file or imports it.** The session names most links afterwards; commit and CI none.

**Yours, after the build is merged:** this repository needs a line for `src/clerk_of_works/templates/azure-pipelines.yml`. Not before: today's Clerk does not know it, and CI fails.

## For the engineer
```loop-build
engineer: settings
reviewer: settings
size: warn 200, block 260
first-line: Closes #179
files: src/clerk_of_works/config.py, src/clerk_of_works/checks/files.py, src/clerk_of_works/checks/protected.py, src/clerk_of_works/hooks.py, src/clerk_of_works/outcome.py, src/clerk_of_works/rules.py, docs/reference/configuration.md, docs/how-to/handle-a-wrong-finding.md, docs/explanation/exceptions.md, changelog.d/179.added.md, tests/test_card_179.py, .clerk/state/179/
```
Size counts all but tests. My throwaway version changed 135 lines; two readers who built from the card alone changed 104 and 163. With it the whole suite passed, and no earlier test had to change. In `tests/test_card_179.py` only the marks and `until_built` come off. Any other file: stop and ask. If Ryan chose anything but (a), stop and ask.
### The setting
- **`[paths] protected_allow`, a list, empty by default,** that adds to its default as the other path lists do. `paths.protected` stays a red line that only grows.
- **An entry counts only if it is one whole path that can be let go.** It cannot if it has `*` or `?`; has no `/` (the root's copy); has a backslash or an empty, `.` or `..` part; starts with a dot, or is `docs/CODEOWNERS` in any case of letters (a tool reads the file there for the whole project); or matches, in any case, an entry of `paths.protected` that has a `/`. *Why the dot only at the start:* `templates/.github/CODEOWNERS` is an honest template.
- **Any other entry is a config problem, as a wrong setting is today** (`reading.problem`): it allows nothing, the good entries beside it still count, and the check fails with `protected_allow`, the entry in single quotes and the reason. So a branch that adds one fails its own check. Judge entries once packs and the project's config are merged, as `paths.protected` must be whole.
- **Say nothing of an entry that names no protected file,** such as a typo: a later Clerk may protect less, and must not then fail every commit. One that protects more may make a good entry a problem: that is meant. `!` in front works as in the other lists.
- **The path is compared exactly, a line break in it too, letters' case included,** though protection ignores case: a wrong case then blocks, which is the safe side.
### Which copy counts (N1, N4)
- **With a base given** (`check --base`, `Config.ref`): the list in the config read from that base.
- **Else, never the working tree's,** which the hook, `--staged`, `--worktree` and `--all` use for the rest. `forbidden_allow` is read from there, and typing a path into it lets an agent through at once (ran): do not copy it.
- Then: the list of `refs/remotes/origin/HEAD`, or of `…/main` if git has no such note. If the config there sets `[team] base` to another name than the built-in `main`, the list of `refs/remotes/origin/<base>` instead (an `origin/` in front of the name is dropped). None there: nothing is allowed. *Why:* an agent may push a branch called `main` where the real one is `trunk`, so `HEAD` goes first and the built-in name is never followed. On disk, `[team] base` can be typed too.
- **Ask for each ref by its exact name,** with `git show-ref --verify --hash refs/remotes/origin/…`, and read the config at the commit that it prints. `rev-parse` also takes a local branch called `origin/main`, or even `refs/remotes/origin/HEAD` (ran). An `origin/HEAD` that is there but leads nowhere allows nothing: only where there is none does `main` stand in. `[team] base` is followed once, never on from the base's own config.
- The session's look asks anew each time something differs, so a `git fetch` in a session counts, as it does for the hook.
- Ask git only when a file that could be let go is at hand, as the hook runs at each tool call.
### Every layer asks the same question (N3)
- **`files.is_protected` holds the answer.** The edit tool and patches use it already, but a path that leads out of the project reaches it as it was typed: no line covers such a path, as `templates` can be a link to another project's root (ran). `protected-change` must use it too, for `paths.protected`: a file in `paths.reported` is still named. It turns a line break into a space for patterns: compare the list with the real path.
- **A link or a submodule at an allowed path is never let go,** at commit, in CI or in the session: it can lead to the root's copy.
- **Two differences stay, both on the strict side:** a branch that protects more, such as `templates/**`, is held to it by the edit tool and the commit hook, while CI goes by the base; and a hard link to the root's copy is let through by the edit tool, but named afterwards and at commit.
- **`outcome.py`** compares by patterns of its own: take let-go files out of what differs, before anything is said or held. Never a git hook, wherever `core.hooksPath` points, nor a place that could not be read.
- **Nothing else is let go:** secrets, forbidden files, hidden instructions, the scope fence and shared files are checked in an allowed file as before.
### Words
- **The `fix` of a refused edit or patch** keeps today's text. Where the file could be let go it adds how: the path in double quotes, `protected_allow`, `.clerk/config.toml`, and that it counts once on the remote's main. For any other file it says nothing of it, as that would be false. The report after a shell command keeps its text: it refuses nothing, and `test_outcome.py` holds its words. `clerk explain` covers it.
- **`handle-a-wrong-finding.md`:** the setting as in the test, one whole path each, what cannot be let go, `git fetch` to get the line, no use without a remote named `origin`, and the risk: agents then change the file with no block and no notice, so never list one that a tool `really reads`, or that a protected file links to or imports. `git remote set-head origin --auto` helps where the main branch has another name. Until then a pushed branch called `main` would count: say so.
- `configuration.md` describes the setting, `exceptions.md` names it among the red lines' exceptions, and `clerk explain protected-paths` in `rules.py` too.
### Tests
- `test_n5_*` passes today, on purpose. No test shows: the real agent; in an allowed file, the other checks but secrets; a governing link, an import or a hard link; a `!` entry, or silence on a typo; a submodule; a place that could not be read; that git is asked only when needed; or that the docs are good. On Windows the cases for links and line breaks are left out.
