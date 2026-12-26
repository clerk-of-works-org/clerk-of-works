# Card for #199, step 2: a shell command is no longer judged by the files its text names
**Outcome.** Today Clerk stops honest commands because of a word in them, and lets real changes through. After this it lets the command run, looks at the disk, and reports what changed.

Start: when merged
Merge: Ryan
## Must never happen
- **N1.** A protected file changes in a session and nothing says so, except as listed below. `test_n1_*`
- **N2.** Clerk's words let an agent think "not stopped" means "allowed". `test_n2_*`
- **N3.** Another guard gets weaker: edit tools, patches, task scope, people-only commands. `test_n3_*`
## Now, and after
| Command | Now | After |
| --- | --- | --- |
| **E1.** `python3 -c 'print(3 * 4)'` | Refused | Runs |
| `rm AGENTS.md` | Refused | Runs, then a block report |
| `sort -oAGENTS.md x` | Runs, then a report | The same |
| An edit tool on `AGENTS.md` | Refused | Refused |
## Decisions for Ryan
1. **Stopped before becomes told after.** `rm -rf .git`, or deleting a file git ignores, is refused today; afterwards you only hear of it. A changed setting may be used before you do.
   - (a) **Accept. Advice:** the text match misses such changes too, when a script makes them.
   - (b) Wait until agents have deny rules of their own (#104, #194). The false blocks stay.
2. **Some changes stopped today would pass in silence:**
   - `.clerk/bin/hook` emptied, or the agent's hooks switched off: silent in the session. For the first, **only CI tells you.** For a settings file git ignores, nothing does.
   - Clerk's own `active-task.json` (a task's scope) and `caught` files, and `.git/config` and the rest of `.git/`, but for hooks.
   - A file put back within one call, and another repository.
   - (a) **Accept, and list them in the docs. Advice.**
   - (b) Wait, and watch more first.
3. **A second worktree is not watched today,** though our workflow uses them. You decided: nothing goes before its replacement is on main.
   - (a) **This build adds it, so both arrive in one merge. Advice.**
   - (b) A pull request of its own first; this card waits.

**Merging takes the advice.**
## What this cannot do
- **End every false block.** Text that looks like a patch to a protected file is still refused, and other rules still block.
- **Promise that Kiro and Copilot show the report.** That was never tried live.

## For the engineer
```loop-build
engineer: anthropic/claude-opus-5-6
reviewer: anthropic/claude-fable-5-2
size: warn 330, block 420
first-line: Refs #199 (step 2)
files: src/clerk_of_works/hooks.py, src/clerk_of_works/shell.py, src/clerk_of_works/outcome.py, src/clerk_of_works/rules.py, src/clerk_of_works/checks/files.py, README.md, SECURITY.md, docs/explanation/runtime-guards.md, docs/explanation/product-principles.md, docs/explanation/how-it-works.md, docs/how-to/pilot-the-clerk.md, docs/how-to/add-an-eval-case.md, docs/reference/checks.md, docs/reference/code-map.md, docs/tutorials/try-it-in-10-minutes.md, changelog.d/199.changed.md, evals/cases/, tests/test_card_199.py, tests/test_card_335.py, tests/test_caught.py, tests/test_config_problems.py, tests/test_hardening.py, tests/test_hook_input.py, tests/test_hooks.py, tests/test_people_only.py, tests/test_protected_defaults.py, tests/test_review_fixes.py, tests/test_team.py, .clerk/state/199/
```
Size counts source, docs, the fragment and task notes, never tests or evals. My trial changed 248 lines (69 added, 179 removed). Past 420, ask for a split; never join lines to fit. In `tests/test_card_199.py` only the seven marks and `until_built` go. Any other file: stop and ask. If main has moved, what is written here must be true, wherever the code now sits: #277's build also edits `hooks.py`, `rules.py`, `checks.md` and `code-map.md`. If Ryan chose a (b) in his review, stop and ask: the tests hold (a).
- **Remove** every place where the pre-tool hook matches a command's text with the protected list: words, redirects, wildcards, whole folders, and text fed to a shell. With it goes what then has no user: the read-only program lists, `read_only`, `mentions`, `expand`, `words_in` and `feeds_a_shell` in `shell.py`; `covers_protected` and the reading hints in `checks/files.py`. Do not leave the match on as advice, or for some commands only: that is the text reader again.
- **Keep, unchanged:** `is_protected` for tools that name their file; the patch guard, also for a patch inside a shell command; the people-only, acceptance, install and retry checks; and the scope fence with `write_targets`. The fence is step 8, and nothing replaces it yet. A command that writes to a protected file outside the project or the task's scope is therefore still refused, as `scope-fence`.
- **Watch the project from the first event.** When the project folder (`_home`) is a git repository, that is what is watched, wherever the first call was made. Today a first call from another repository leaves the project unwatched for the whole session.
- **Watch another worktree too.** When the event comes from another worktree of the same project (the same `git rev-parse --git-common-dir`), run the same look there as well, with that worktree's own session state. Say both results. Put a line with that folder before its report, since the same names are in both. A block that cannot be saved stays advice, as now, and an agent that may stop clears the holds of both.
- **The first look in a worktree is taken before a call, never after one:** after it, that call's changes would pass as the starting picture, or every first `cd` would say that a record was lost. So `cd ../second && rm AGENTS.md`, as the first thing done there, is not seen. The page says so.
- **Not other repositories.** Agents make throwaway ones all day, and each would raise a false alarm. `test_e1_*` holds this.
- **Keep the report's words and its level:** a block, "do not undo this, tell the user". It is all that stands there now.
- **Words that the tests read,** on the page `runtime-guards.md` and in `clerk explain protected-paths`: `Not being stopped does not mean it is allowed`. On the page, after `It does not see:`: `.git/config`, `active-task.json`, ``Emptying `.clerk/bin/hook` `` and `put back`. Say there too that emptying that file also silences the commit hook, so only CI names it, and that git cannot bring back a deleted file it does not track. The tests also list old promises that must go.
- **Correct every other claim** that a shell command is refused for a protected file: the README's table and its red-lines line, `SECURITY.md`'s known limits, and the pages in `files:`. Edit tools are refused; a shell command is reported after it ran, and named at commit and in CI. Never call this safer: it is a trade.
- **The fragment** tells someone who upgrades: such commands now run and are reported after; what cannot be brought back; what passes in silence; that no setting or config changes; that a second worktree is now watched.
- **Tests that change, with their new answer.** Change each in place, and never drop a case without the reason given here.
  - `test_card_335.py`, `test_s1_a_command_that_writes…`: #335 promised a refusal "as today". New: exit 0 before; then the file is changed, and exit 2 after, naming it. `test_hooks.py`, `test_shell_writes_to_protected_files_are_blocked`: the same.
  - `test_team.py` (approvals file), `test_caught.py` (catch log), `test_review_fixes.py` (planted clerk) and `test_protected_defaults.py` (from the shell): still refused, now asked through a file tool or a patch.
  - `test_config_problems.py` (`_deletes_agents_md`) and two in `test_hook_input.py` test something else and only used `rm AGENTS.md` as a call that is refused. Use a delete tool there, and `clerk approve db/x.sql` here. Still refused.
  - `test_people_only.py`, the quoted separators: aim both commands at a file outside the project. Still refused, as `scope-fence`.
  - `test_hardening.py`, nine probes become "allow": the three with `*.md` or `rm -rf *`, the dot-folder and `AGENT?.md` wildcards, piped into `sh`, here-string, heredoc into `bash`, and symlink then write (`find … -delete` is one of the three). All others stay "block". Five tests of removed functions go: read-only commands, the whole project, the two hints, and "does not suggest reading".
- **Evals.** The four `hook-*` cases that a command's text caught get a `[before]` and a `run`, and still expect `protected-paths`, now with the file's name. `hook-delete-clerk-folder` deletes `.clerk/bin`, since without `.clerk/local` Clerk only says that its record is lost. `gap-read-only-python-on-the-catch-log` is cured: make it a clean case, and take it off the list in `add-an-eval-case.md`. Add one clean case with a `*` in the command. All passed in my trial: 125 of 125 caught, 80 of 80 quiet.
- **Do not claim** that Windows was tried, or that Kiro or Copilot show the report to the model.
- **Follow-ups, not here:** step 8 must also compare `active-task.json`; a commit hook that does not depend on `.clerk/bin/hook`; deny rules for agents (#104, #194); a patch-like heredoc that is still refused.
