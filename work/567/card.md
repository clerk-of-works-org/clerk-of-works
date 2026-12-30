# Card for #567: the project check can answer in one line
**Outcome.** A build's session reads one line, and no commands, before it starts. We then see whether reviewers still get stopped.

Start: when merged
Merge: Ryan

## Now, and after
| | Now | After |
| --- | --- | --- |
| What the check prints before a start | nine settings, four of them commands | `yes: the settings agree` |
| When something is wrong | the reasons, and the session ends | the same |

The cause is not proven. The last three reviewers (#274, #477, #569) say they were stopped. In the 20 builds before that, none started late.
## Must never happen
- **N1.** A session goes on where today's check ends it, or a reason is lost. `test_n1_*`
- **N2.** The yes holds a setting. `test_n2_*`
- **N3.** The full list changes, or somebody who needs it gets the short answer. `test_n3_*`
- **N4.** The start command is reworded, or the check left out. `test_n4_*`
## Decisions for Ryan
**Merging takes the advice.**
1. **Change the text for plans too?** The issue does not say. (a) Yes: it has the same check and needs only yes or no. Two more tasks to save, in step 3. **Advice: a.** (b) No: saved as it is, it may stop challengers.
2. **Clerk's warning, that a session can see passwords or keys, is the second suspect.** Change it now? (a) No: else we cannot tell which change helped. **Advice: a.** (b) Yes, on its own card. Every user of Clerk sees it.
3. **Should the yes say whose project it is?** (a) No: you no longer see it before the start. **Advice: a.** (b) Yes, but then settings are read again.
## What this cannot do
- **Promise that it helps.** Sessions still read the full list after the start, and offers before it. A stop could move there.
- **Tell you of a stop.** `loop-watch` may, hours later.
- **Keep Windows CI as quick.** The new test file moves others between machines, and one now nears its 20-minute limit (#354).
## Your steps, after the build is merged
Not earlier: until then the new text ends every session silently.
1. Put the build's new text into four saved tasks: engineer and reviewer, for merged and for approved cards. *Undo:* the old text.
2. Watch the next three reviewers. Each should post on the issue within 3 minutes of the engineer's, without your yes.
3. **All three did:** close #567, then save the plan's text for planner and challenger. **One was stopped:** this did not fix it. Write on #567 what the session quoted. Clerk's warning is then the next suspect.

## For the engineer
```loop-build
engineer: settings
reviewer: settings
size: warn 90, block 150
first-line: Refs #567
files: tools/loop/project.py, tools/loop/launchers.md, tests/test_card_567.py, .clerk/state/567/
```
Size counts code, documents and task notes, never tests. My throwaway version changed 15 lines. In `tests/test_card_567.py` only the marks come off: delete each `@until_built` line and the line that defines `until_built`. No earlier card's test changes. Any other file: stop and ask. `Refs`, as the issue stays open until three reviewers have started.
### `tools/loop/project.py`
- **A new option, `--short`,** beside `--checkout`. On exit 0 it prints exactly `yes: the settings agree`, one line, and nothing else. The words are fixed, so that no value of a setting can come before a start: commands and names there are what auto mode may take for planted instructions.
- **Everything else is the same with it:** every check is made, and `no:` (exit 4) and `could not read:` (exit 6) print the same text as without it. So decide only what a yes prints, after the answer is known, and never skip a check for it.
- **Without it no answer changes,** by a single byte (`--help` does). It must be asked for: `engineer.md`, `reviewer.md`, `interface.md`, the offer's text and all tasks saved today run the check without it, and the issue keeps the listing for the first four.
- Say in the module's docstring and in `--help` what it is for.
### `tools/loop/launchers.md`
- **In step 2 of the build's text and of the plan's text,** the command becomes `(cd <folder> && python3 -m tools.loop.project --checkout <the folder you stand in> --short)`. The option goes last, as #452's test looks for the words before it. Nothing else in the two texts changes: not the start command, and not `end on anything but exit 0`. The test compares all three texts by a hash of today's, so a later card that changes one gives the new hash. The text for an offer stays, because the issue keeps it. The issue's reason, that its last step needs `<install>` and `<set-up>`, was not found on main: the offer uses only the exit code. So an offer still reads the commands before its start.
- **Outside the texts, one or two sentences** (no test reads them, nor what is said of the offer there)**:** what `--short` is for, and that a text with it is saved only once main has the option. An older `project.py` exits 2 on it, and the session ends without a word. The same happens if this build is ever reverted while the new text is saved.
### Not in this build
- An allow rule for the start command, a new wording of it, or a check left out: the issue rules them out.
- Clerk's note (`secrets_notice` in `src/clerk_of_works/guards.py`): decision 2. The full listing in step 3 of `engineer.md` and `reviewer.md`: the issue keeps it.
### Ways compared
- **Do nothing:** each reviewer may wait for his yes. **Send the output to a file in the text:** no code, but the reasons for a no are lost. **Make the short answer the default:** the saved build tasks need no change, but the saved offer loses its listing, and tests of #452 change. **An option:** chosen, and what the issue asks for. It costs saving four tasks again, and two more with decision 1.
### Known, and how
- Ran: on my version this card's tests pass, and so do those of #367, #369, #374, #418, #452, #476 and #527. 24 planted faults, at least one for each `must never` line, all caught. The first version of these tests missed three, which a fresh reader found. N1 is shown for #452's cases and seven more, not for every mix of settings, and no test changes the environment: no variable may switch the short answer on. On main an unknown option exits 2.
- Ran, on the start records since 26 December: 20 builds began on a merge before 29 December 18:15, and each reviewer's record came 0.5 to 0.8 minutes after it. For #274 and #569 it took 7.9 and 4.8, and #477's came 14.7 after its engineer's. Challengers run on the same model, and those of #569 and #567 came after the usual 2 minutes.
- Read: this planner's saved text has no project check, and this challenger says the same of its own. Neither was stopped. Not known: whether Clerk's note reached them before their start command, or whether auto mode itself changed that day.
- Ran: CI deals the test files out in turn, so this new file moves 15 others onto Windows machine 2 (`windows (2)`). It took 927 to 1155 seconds on this branch's first three runs, and was cut off at 1200 on the fourth. On main it took 601 to 936. If it is cut off in the build, no test has failed: say so, and leave `ci.yml` alone. Sharing the files out better is #354.
- Relayed: that the three were stopped, and what they quoted. No test shows what auto mode does, or that a session does what a text says. On Windows the test that runs the texts' command is skipped, and so are most of #452's cases of a missing setting.
