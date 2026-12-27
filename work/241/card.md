# Card for #241: a merged task leaves no notes on main
**Outcome.** A finished task's notes go off its branch before the review, so main never gets them. `clerk task status` lists open work only.

Start: when merged
Merge: Ryan

## Now, and after
| | Now | After |
| --- | --- | --- |
| A task is merged | its four notes files stay on main | none reaches main |
| `clerk task status` on main | 100 lines on 52 tasks | `no open tasks`, and a count |
| A session takes over | reads the notes on the branch | the same. Once put away, status gives the command that brings them back |

**New: `clerk task clear-notes <id>`.** Run once the work is ready, it removes them and prints a summary.
## Must never happen
- **N1.** Notes of unfinished work are lost, or status hides it unsaid. `test_n1_*`
- **N2.** A file goes that main already had, or that Clerk did not write. (With an old copy of main it can: fetch first.) `test_n2_*`
- **N3.** CI no longer knows the task, or others are not warned that it claims the same files. `test_n3_*`
- **N4.** A finished review is done again only for this. No test shows it.
## Decisions for Ryan
**Merging takes the advice.**
1. **When do the notes go?** (a) Before the review. A fix round then keeps no notes; its comment says what it did. **Advice: a.** (b) After the merge, to an archive on main. That is a second pull request each time, and main still grows.
2. **What is "open"?** Clerk cannot ask GitHub. (a) Notes that this branch adds or changes, a task active on this machine, or one with a feature left. Who works straight on main sees pushed tasks only as a count elsewhere. **Advice: a.** (b) Every folder there.
3. **Somebody forgets the command?** (a) `clerk task summary` says so, and nothing is stopped. Our own CI does not run it. **Advice: a.** (b) A check that fails.
## What gets worse, and what this cannot do
- **With no notes on main,** a fresh clone no longer nudges an agent to start a task, and `clerk task finish` on another machine finds none. `clerk team status` stops counting a branch's task once its notes are away.
- **Clear out the 52 folders.** Separate: one pull request for those of closed issues (42).
- **Find the notes after a rebase** that drops their commit.
- **Know that work is unfinished** when no feature says so.
- **Tell agents in other projects,** but through that summary.

## For the engineer
```loop-build
engineer: settings
reviewer: settings
size: warn 390, block 460
first-line: Closes #241
files: src/clerk_of_works/tasks.py, src/clerk_of_works/cli.py, src/clerk_of_works/team.py, src/clerk_of_works/hooks.py, docs/reference/commands.md, docs/how-to/work-in-a-team.md, tools/loop/engineer.md, changelog.d/241.changed.md, tests/test_setup_and_tasks.py, tests/test_card_241.py, .clerk/state/241/
```
Size counts source, documents, the fragment and task notes, never tests. My throwaway version changed 253 lines, the challenger's 333, with less in it. In `tests/test_card_241.py` only the marks and `until_built` go. No earlier card's test changes. Any other file: stop and ask. Names and structure are yours, but for words in code marks here; list what this card does not say.
### `clerk task clear-notes <id> [--base REF]`
- **The rule.** It puts the four files that `clerk task` writes (`feature-list.json`, `progress.md`, `open-questions.md`, `scope.json`) back as they were at the merge base of base and `HEAD`: gone if they were not there, else as they were there, never main's newest. *Why:* an issue built in parts has its folder on main, and deleting it would delete main's files. Only files that the branch changed count. Wherever this card asks whether notes changed, came along or were put away, only these four count, so that a file of the project's own in the folder hides nothing.
- **Any other file in the folder stays,** and is named: `clerk: kept, as clerk did not write it: <paths>`.
- **One ordinary commit, of these files only,** with the project's hooks and the message `chore: put away the notes of task <id>`. What else is staged stays staged. If git refuses the commit, everything goes back: `git refused the commit, so the notes are back where they were`.
- **It refuses,** exit 2 as for any `TaskError`, and changes nothing: `this branch brings no notes of task <id> to <base>` (so always on main); `<folder> has uncommitted notes`, for these four, ignored ones too, as no commit would hold them; `task <id> is not finished (<first feature not passing>); its notes stay`; and a list it `cannot read`. No `--force`: a person can use git.
- **It prints** the title, the full id of the commit that still holds the notes, the features, each open question and the last progress note.
- **Leave the scope fence alone.** Only a person may lift it, and an agent runs this command. A test holds that.
### `clerk task status`
- **Open** is: files in the folder differ from the merge base with the base branch, committed, uncommitted, untracked or ignored; or it is the active task (`guards.active_scope`); or a feature is not passing; or its list cannot be read. Without a base or a common commit to compare with, all are listed, as today. A folder with none of the four files is no task: only `--all` lists it.
- **Lines for open tasks stay as today,** hints too. None open but some hidden: `clerk: no open tasks`. Then, if any are hidden: ``clerk: <count> more came from <base> and are not open here; `clerk task status --all` lists them``. `--all` prints what status prints today, and so does the function `tasks.status()`, which an earlier test calls.
- **Put away on this branch:** ``<id>: notes put away; `git checkout <commit> -- .clerk/state/<id>` brings them back``, in place of its other line, until the notes differ again. **Until then `start`, `log`, `feature` and `scope` refuse with that same sentence,** exit 2, and write nothing, whether or not the folder is there: new notes, or main's old ones changed, would hide those put away. `finish` still works, and still lifts the fence. Once the notes are brought back, even uncommitted, all four work again.
### Finding notes that were put away
- For each task with no net change in `base...ref`, go through the commits in `base..ref` that touch its notes, newest first. The first whose own notes differ from the merge base holds them. **Not simply the parent of the newest one:** where a merge took the notes away, that is a copy without the last note.
- **Give `git log` `--full-history`.** CI runs on a merge commit, and without it git leaves out the branch's side there and the task is lost (ran).
- **`clerk task summary`** falls back to this when the branch changes no notes, and takes the task touched last if there are several, as on a branch built on another. It reads title and features from that commit, not from the folder, which may hold an earlier part's. While notes would still come along, it adds: ``- merging brings `.clerk/state/<id>/` along; when the work is ready for review, run `clerk task clear-notes <id>` ``.
- **Not changed, and named above for Ryan:** the nudge (`hooks._uses_tasks`), `finish` and the count in `clerk team status`.
- **The scope warning** of `clerk task start --scope` reads `scope.json` there too. Look only at that moment, not in `changed_task_ids`: the session brief may make 115 git calls for 30 branches, and a test holds that. Put no new value from a branch into an f-string: another test lists those. A branch's `task_ids` can be `False`.
- **The stop reminder** to log stays quiet when the active task has no folder, as `clerk task log` would fail. Known limits: with an earlier part's folder there, it still reminds; and with an `origin/main` older than what the branch holds, notes of that newer main count as the branch's own, so `clear-notes` for that task would delete them from main. The pull request shows it. Say so in the how-to page: fetch first.
### The documents
- **`tools/loop/engineer.md`, step 6:** once, before the first hand-over, log the notes, commit them, run `clerk task clear-notes <n>` and put what it prints in the description, before the steps are run. Step 10 can come back to step 6 in the same round: if the notes are away already, write none, then or in a later round. Nothing else in that file changes: earlier cards' tests hold its sentences.
- **The two pages:** a row for each command, and a part "Tidy up before the review" with `PAY-12`. **The fragment** also says what changes for who works straight on main.
### Known, and how
- **Ran, on `312f449`:** 52 folders, 208 files; 42 of closed issues; none with a feature left. My version passes the whole suite with these tests' marks off. GitHub still serves a merged pull request's commits, whose branch is deleted.
- **Read, not run:** no merge setting of git acts on a squash merge on the platform, so "leave them out of the merge" needs a change on the branch.
- **Tests:** ten, all marked. The one that needs a shell is left out where there is none; no run on Windows was made. The one on documents shows only that the words are there.
