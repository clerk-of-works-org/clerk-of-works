# Card for #446: Clerk's checks at a commit no longer hang on one file
**Outcome.** Emptying `.clerk/bin/hook`, **the launcher** that starts Clerk, switches off its commit checks, unseen. After this the commit is still checked, and says what happened.

Start: when merged
Merge: Ryan
## Now and after
A commit with a made-up password, Clerk installed. "After" needs `clerk init` once in each clone.

| What was changed | Now | After |
| --- | --- | --- |
| nothing | Refused | Refused |
| `.clerk/bin/hook` emptied or edited | **Goes through, silent** | Refused, and says so |
| That file, or all of `.clerk`, deleted | Refused by the shell, even without Clerk | Refused, and says so |
| `.git/hooks/pre-commit` emptied, or `core.hooksPath` moved | **Goes through, silent** | The same |

An honest commit then goes through in every row. Without Clerk every commit does, and in the first three says so.
## Must never happen
- **N1.** With that file changed, a commit goes through unchecked and in silence, but for decision 3.
- **N2.** Somebody with an older launcher, or without Clerk, cannot commit.
- **N3.** The docs say that local hooks cannot be got round. CI and your review are the boundary.
- **N4.** A changed launcher is run to find out if it was changed.
## Decisions for Ryan
1. **What does a commit do when Clerk did not write the file?**
   - (a) **It is checked, warns and goes through. Advice.** Worse for a project that edited the file to find Clerk elsewhere: its commits may pass unchecked, and say so. A colleague's newer file warns at each commit, until you upgrade.
   - (b) It is refused. A colleague's newer Clerk then stops everybody else.
2. **What does CI do with such a file, or none, in a branch?** Merged, it can silence Claude Code and Copilot for the team.
   - (a) **A new warning, `hook-launcher`. Advice.** It fails CI where warnings do, which `clerk init` sets. Older launchers pass. **One newer than CI's own Clerk fails, as does removing Clerk,** until a person accepts it.
   - (b) Only today's note.
3. **What stays open:**
   - Silent as today: the table's last row, the pre-commit tool, and hooks that are not shell scripts. Husky's hooks are in the repository, so one commit can empty them.
   - Without that `clerk init`, a clone stays as "Now". Each commit asks for it, while the launcher is whole. An agent hears nothing until its next commit.
   - (a) **Accept, and say so in the docs. Advice.** (b) Wait for #246, which checks every layer.

**Merging takes the advice in all.**

## For the engineer
```loop-build
engineer: settings
reviewer: settings
size: warn 340, block 440
first-line: Closes #446
files: src/clerk_of_works/adapters.py, src/clerk_of_works/setup.py, src/clerk_of_works/cli.py, src/clerk_of_works/config.py, src/clerk_of_works/rules.py, src/clerk_of_works/update.py, src/clerk_of_works/checks/__init__.py, src/clerk_of_works/checks/launcher.py, docs/explanation/runtime-guards.md, docs/explanation/design-principles.md, docs/explanation/architecture.md, docs/explanation/evidence.md, docs/how-to/work-in-a-team.md, docs/how-to/install.md, docs/reference/checks.md, docs/reference/code-map.md, changelog.d/446.changed.md, evals/cases/, tests/test_card_446.py, tests/test_setup_and_tasks.py, tests/test_init_stays_inside.py, .gitignore, .clerk/state/446/
```
Size counts source, docs, the fragment and notes, never tests or evals. My trial changed 175 lines without most of the docs, the challenger's about 250. In `tests/test_card_446.py` only the marks and `until_built` come off. Any other file: stop and ask. If Ryan chose anything but (a), stop and ask: the tests hold (a).
### Git's own hooks
- **Each of the four hooks looks for Clerk itself.** Its block holds the same search as the launcher, in the same order, and never names `.clerk/bin/hook`. Keep one source text for the search, used by both: `PATH`, `$VIRTUAL_ENV`, `.venv`, mise, pipx, then `python3 -P`. *Why:* a commit can empty a file in the repository for everybody; it cannot reach `.git/hooks`.
- **Run the search in a subshell that starts with `set +eu`.** It uses `exec`, and a person's own lines after the block must still run. Their hook may start with `#!/bin/bash -eu`, where the search would stop at `$VIRTUAL_ENV` and lock out somebody without Clerk (ran). The pre-push refs go through as today, and a refusal still stops the hook.
- **Without Clerk,** pre-commit prints today's sentence, `commit checks were skipped` in it, and exits 0. It sets `CLERK_NO_UPDATE_CHECK=1` before the search, as the launcher does; `update.py`'s docstring and `install.md` name the launcher only. The other three stay quiet, as today.
- **The launcher's text does not change by one byte,** or every colleague's file becomes an older one for nothing.
- **`clerk init` replaces the block of 0.9.0 and all older lines, and `clerk uninstall` removes old and new.** A person's own lines stay. `uninstall` finds hooks by the launcher's path today, which the new block does not hold.
- **`clerk doctor`** says ``fix  checks run before each commit: run `clerk init` `` for a hook that still runs the launcher.
- **The pre-commit tool's entry and the hint for a hook that is not a shell script stay as they are,** and so stay silent (decision 3; both ran).
### The known launchers
- **Compare the whole text by SHA-256,** with `\r\n` read as `\n`, and never run the file. A mark or a version line inside it proves nothing: whoever edits it keeps them.
- **The six that Clerk ever wrote** since 0.4.0 (ran: read from every tag and every commit on main that changed it). The test builds each text. The list only grows. Add a test to `test_setup_and_tasks.py` that today's launcher is in it, so that whoever changes the launcher must add to it.
  - `dc31b62e36558bfc79513b025f6a85501f5d2bf169136494801af536f8ac2dc1` 0.4.0, 0.5.0
  - `52cd6c6b6655aa105d404785bc711e3feb14ceab51d01044d3bc474c76a35c94` main only, 16 December
  - `12506233599a27e35441d1745106992f5e8dbe25c9ce267c536f08f30b551dda` 0.6.0
  - `a9eeb122af987f47788fd373f4977f8c24ba5771355da840e5998c50cde0c4ea` 0.7.0 to 0.7.2
  - `49efe863dd4b0d9057cd316f66eb6af68fe0eb7b4a9bbc504532275516cbbc78` 0.8.0
  - `f2b1d17e0f2b156c1e1d0d6812229991d0dd29e23ba744e9d1abc787a8edf962` 0.9.0 and main
### What a commit says
- **A line on stderr from `clerk check --staged`, before the findings, that never changes the exit code,** also with `fail_on = "warn"`. It is no finding, so nothing can count or accept it. It reads the file on disk, staged or not. A link in its place, or a launcher that cannot be read, such as a folder, is `not one that this clerk knows`. Any other error stops nothing.
- **Words the tests read:** `.clerk/bin/hook is not one that this clerk knows`, `.clerk/bin/hook is gone`, and `clerk init` in both. Say too that the agent's hooks run through it, and ask an agent to tell the user: that is how the agent hears of it. **For one that is not known, say `newer clerk` too:** then upgrade Clerk here, as `clerk init` would write the older file back over a colleague's (ran).
- **`is gone` only when git's hook asked,** which the block tells Clerk by the environment variable `CLERK_GIT_HOOK=pre-commit`. A new flag would make an older Clerk refuse the commit. Somebody who runs the check by hand in a project that was never set up hears nothing.
- **An older git hook:** `this clone's git hooks are from an older clerk`, at each commit, with `clerk init`. Find it by reading the pre-commit hook for the launcher's command, not by the missing variable: the pre-commit tool and a run by hand lack that too. Say nothing where there is a `.pre-commit-config.yaml`, as `clerk init` changes no hook there.
### CI
- **`hook-launcher`, `warn`, with `--base` only,** and only when the branch changes the file: a project whose main holds an edited one must not fail every branch. Read the committed text, not the disk; a link there counts as not known. Deleted or moved away warns too, and so a link in place of `.clerk` or `.clerk/bin`, which git shows as deleting the file. Where `sh` is dash the agent is then stopped (exit 2), but where it is bash, as on macOS, it exits 127 (ran), which Claude Code does not take as a refusal (read). A person can accept it, like any warning. Its fix names `newer clerk`. `protected-change` stays as it is: a test of #199 reads it.
### Tests that change, with their new answer
- `test_setup_and_tasks.py`, four that look for `PRE_COMMIT_LINE` in the hook: it holds `check --staged` and not the launcher's path. One of them, `test_older_clerk_git_hook_is_upgraded`, also says that the hook holds no `exec clerk`, which the search does: it holds no `exec clerk check --staged`.
- `test_init_stays_inside.py`: `test_line_an_older_version_added…` and `test_husky_file_gets…` look for the new block; doctor says `fix`, not `ok`, in `test_commands_added_to_a_hook_an_older_version…`; the push tests put their stand-in on `PATH` as `clerk`, not in the launcher.
- **Evals:** `hook-launcher` needs one case that is caught and a clean one with an older launcher. As a new default it needs its line in `evidence.md`.
### The pages
- **`runtime-guards.md`: a section `## When Clerk's own hooks are switched off`,** with `Local hooks can be got round`, `CI and a required review are the boundary`, each part of decision 3, and what the agents do: Claude Code, and Copilot except on Windows, run the launcher; Kiro, and Copilot on Windows, call `clerk` themselves. #199's build edits this page. Whichever is second, the words ``Emptying `.clerk/bin/hook` `` stay in its list, and no line says that only CI names it.
- **Correct** "the git hook call `.clerk/bin/hook`" in `design-principles.md`, and the diagram and table in `architecture.md`. `work-in-a-team.md` and the fragment say that each person runs `clerk init` once in each clone after upgrading, and the fragment names decisions 1 and 2.
- **Known limits, for the page:** an agent that runs `clerk init` to upgrade is told that a git hook changed, as at earlier upgrades. A launcher with Windows line endings counts as known, though on Linux it stops the agent, loudly.
### Not here
#142 (a mode that refuses without Clerk) must now reach the git hooks as well as the launcher. #246 (every layer is on) can use the list. #447 (the agent's own tool refuses). Follow-up: the pre-commit tool's entry.
**No test shows** Windows (nine of the ten need a POSIX shell), a real Copilot or Kiro session, or that CI is switched on.
