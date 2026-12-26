# Card for #199, step 2: a shell command is no longer judged by the files its text names
**Outcome.** Clerk stops honest commands for a word in them, and misses real changes. After this the command runs, and Clerk reports what changed on disk.

Start: when merged
Merge: Ryan
## Must never happen
- **N1.** A protected file changes and nothing says so, but for decisions 2 and 3. `test_n1_*`
- **N2.** Clerk's pages or `clerk explain` let anyone think "not stopped" means "allowed". `test_n2_*`
- **N3.** Edit tools, patches, task scope or people-only commands are checked less, but for decision 2. `test_n3_*`
## Now, and after
| Command | Now | After |
| --- | --- | --- |
| **E1.** `python3 -c 'print(3 * 4)'` | Refused | Runs |
| `rm AGENTS.md` | Refused | Runs, then reported |
| An edit tool on `AGENTS.md` | Refused | Refused |
## Decisions for Ryan
1. **Stopped before becomes told after.** `rm -rf .git` would run, and git cannot bring back what it does not track. An agent could approve its own edit to a shared file before you hear.
   - (a) **Accept. Advice:** scripts get past the text match today.
   - (b) Wait for deny rules in the agents (#104, #194). The false blocks stay.
2. **Refused today, silent in the session afterwards:**
   - `.clerk/bin/hook` emptied: **only CI says so, in a note that fails nothing.** Deleted: the agent may be stuck. Agent hooks switched off: silent too.
   - The file with a task's scope, so an agent could lift its limit; the log of catches; git's own settings and index.
   - A file put back as the session found it, **which can throw away your own edit.**
   - **Any change in a call that also deletes Clerk's record,** such as `git clean -fdx`: you hear only that the record is lost. If the call fails, nothing.
   - A path you protect mid-session, rules in installed packages, other repositories.
   - (a) **Accept, and list them in the docs. Advice.** (b) Wait, and watch more first.
3. **A second working copy (git worktree) is not watched today.** You decided: nothing goes before its replacement is on main.
   - (a) **This build watches each copy the agent moves into, in one merge. Advice.** `cd ../second && …`, sent from the project, **stays unseen;** the commit names it if git tracks the file.
   - (b) Watch every copy: agents hear of each other's changes. (c) A pull request of its own first.

**Merging takes the advice.** Text like a patch is still refused. That Kiro and Copilot show the report was never tried.

## For the engineer
```loop-build
engineer: settings
reviewer: settings
size: warn 380, block 480
first-line: Refs #199 (step 2)
files: src/clerk_of_works/hooks.py, src/clerk_of_works/shell.py, src/clerk_of_works/outcome.py, src/clerk_of_works/rules.py, src/clerk_of_works/session.py, src/clerk_of_works/checks/files.py, README.md, SECURITY.md, docs/explanation/runtime-guards.md, docs/explanation/product-principles.md, docs/explanation/how-it-works.md, docs/explanation/exceptions.md, docs/explanation/design-principles.md, docs/explanation/architecture.md, docs/how-to/pilot-the-clerk.md, docs/how-to/add-an-eval-case.md, docs/reference/checks.md, docs/reference/code-map.md, docs/tutorials/try-it-in-10-minutes.md, changelog.d/199.changed.md, evals/cases/, tests/test_card_199.py, tests/test_card_335.py, tests/test_caught.py, tests/test_config_problems.py, tests/test_hardening.py, tests/test_hook_input.py, tests/test_hooks.py, tests/test_people_only.py, tests/test_protected_defaults.py, tests/test_review_fixes.py, tests/test_team.py, .clerk/state/199/
```
Size counts source, docs, the fragment and task notes, never tests or evals. My trial changed 299 lines (109 added, 190 removed). Past 480, ask for a split; never join lines to fit. In `tests/test_card_199.py` only the seven marks and `until_built` go. Any other file: stop and ask. If main has moved, what is written here must be true, wherever the code now sits: #277's build also edits `hooks.py`, `rules.py`, `checks.md` and `code-map.md`. If Ryan chose anything but (a) in his review, stop and ask: the tests hold (a).
- **Remove** every place where the pre-tool hook matches a command's text with the protected list: words, redirects, wildcards, whole folders, and text fed to a shell. With it goes what then has no user: the read-only program lists, `read_only`, `mentions`, `expand`, `words_in` and `feeds_a_shell` in `shell.py`; `covers_protected` and the reading hints in `checks/files.py`. Do not leave the match on as advice, or for some commands only: that is the text reader again.
- **Keep, unchanged:** `is_protected` for tools that name their file; the patch guard, also for a patch inside a shell command; the people-only, acceptance, install and retry checks; and the scope fence with `write_targets`, its whole-tree flag too, though nothing reads that any more. The fence is step 8, and nothing replaces it yet. A command that writes to a protected file outside the project or the task's scope is therefore still refused, as `scope-fence`.
- **Watch the project from the first event.** When the project folder (`_home`) is a git repository, that is what is watched, wherever the first call was made. When it is not one, the first repository seen is watched, as today.
- **Watch each other worktree the session has worked in.** Before a call from another worktree of the same project (the same `git rev-parse --git-common-dir`), note its folder in the project's own session state, and take its first look. From then on look at every noted worktree at **every** event, wherever that event comes from. A noted folder that is gone is skipped, so removing a worktree is no alarm.
- **Keep the record of a worktree beside the project's,** never in the worktree, or `rm -rf .clerk/local` there hides what follows. Use a short hash of the folder in its name: session names are cut at 80 characters, and two long paths would share a record.
- **Never take the first look in a worktree after a call:** that call's changes would pass as the starting picture. Do not read the command to find other worktrees either. So what `cd ../second && …` does from the project's folder is not seen, however often (decision 3), and the page says so.
- **What each worktree has of its own:** its first look, taken with the protected list of its own config; and what has been said and held of it, so the same name in two folders is said twice. **What all share:** one count of holds, the project's, so an agent is held three times in a row at most; and git's hooks with `core.hooksPath`, which are looked at for the project only, so that a new hook is said once. The project may itself be a linked worktree, where `.git` is a file.
- **Say all results in one answer,** with a line that gives the full path of the folder before each other worktree's report. It is a block if any of them is; one whose record cannot be saved gives advice, as now.
- **Not other repositories.** Agents make throwaway ones all day, and each would raise a false alarm. `test_e1_*` holds this.
- **Keep the report's words and its level:** a block, "do not undo this, tell the user". It is all that stands there now.
- **Words that the tests read,** on the page `runtime-guards.md` and in `clerk explain protected-paths`: `Not being stopped does not mean it is allowed`. On the page, after `It does not see:`: `.git/config`, `active-task.json`, ``Emptying `.clerk/bin/hook` `` and `put back`. Every loss in decision 2 stands there. Say there too that emptying that file also silences the commit hook, so only CI names it, and that git cannot bring back a deleted file it does not track. The tests also list old promises that must go.
- **Correct every other claim** that a shell command is refused for a protected file: the README's table and its red-lines line, `SECURITY.md`'s known limits, and the pages in `files:`. Two lines in `exceptions.md`, and "always block" in `design-principles.md` and `architecture.md`, need at most a clause. The tests read only some old phrases, so the reviewer reads the pages. Edit tools are refused; a shell command is reported after it ran, and named at commit and in CI. Never call this safer: it is a trade.
- **The fragment** tells someone who upgrades: such commands now run and are reported after; what cannot be brought back; what passes in silence; that no setting or config changes; that a second worktree is now watched.
- **Tests that change, with their new answer.** Change each in place, and never drop a case without the reason given here.
  - `test_card_335.py`, `test_s1_a_command_that_writes…`: #335 promised a refusal "as today". New: exit 0 before; then the file is changed, and exit 2 after, naming it. `test_hooks.py`, `test_shell_writes_to_protected_files_are_blocked`: the same.
  - `test_team.py` (approvals file), `test_caught.py` (catch log), `test_review_fixes.py` (planted clerk) and `test_protected_defaults.py` (from the shell): still refused, now asked through a file tool or a patch.
  - `test_config_problems.py` (`test_the_hook_still_refuses_to_delete_a_protected_file` and `test_a_link_a_folder_or_a_dangling_link_is_not_read`, through `_deletes_agents_md`) and `test_hook_input.py` (`test_text_that_is_a_command_is_still_guarded` and `test_a_byte_that_is_not_utf8…`) test something else and only used `rm AGENTS.md` as a call that is refused. Use a delete tool there, and `clerk approve db/x.sql` here. Still refused.
  - `test_people_only.py`, the quoted separators: aim both commands at a file outside the project. Still refused, as `scope-fence`.
  - `test_hardening.py`, nine probes become "allow": the three with `*.md` or `rm -rf *`, the dot-folder and `AGENT?.md` wildcards, piped into `sh`, here-string, heredoc into `bash`, and symlink then write (`find … -delete` is one of the three). All others stay "block". Five tests of removed functions go: read-only commands, the whole project, the two hints, and "does not suggest reading".
- **Evals.** `test_evals.py` is red until these five are changed. The four `hook-*` cases that a command's text caught get a `[before]` and a `run`, and still expect `protected-paths`, now with the file's name. `hook-delete-clerk-folder` becomes `hook-delete-agent-settings-folder`, which deletes `.claude`: a real agent whose `.clerk` is gone cannot start Clerk, so the old case would claim a report that never comes. `gap-read-only-python-on-the-catch-log` is cured: make it a clean case, and take it off the list in `add-an-eval-case.md`. Add one clean case with a `*` in the command. All passed in my trial: 125 of 125 caught, 80 of 80 quiet.
- **Do not claim** that Windows was tried, or that Kiro or Copilot show the report to the model.
- **Follow-ups, not here:** step 8 must also compare `active-task.json` (a task's scope); a commit hook that does not depend on `.clerk/bin/hook`; deny rules for agents (#104, #194); a patch-like heredoc that is still refused; the lines in `tools/loop/engineer.md` and `reviewer.md` that say Clerk wrongly blocks such commands.
