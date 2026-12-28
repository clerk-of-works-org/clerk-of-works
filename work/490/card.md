# Card for #490: a second `clerk init` leaves Clerk's own `AGENTS.md` alone
**Outcome.** `clerk init` knows the `AGENTS.md` that Clerk wrote, also after edits, and leaves it. If one of Clerk's rules is not in it, `init` says which.

Start: when merged
Merge: Ryan

| Your `AGENTS.md` | Now, at the next `init` | After |
| --- | --- | --- |
| Clerk wrote it, edited or not | 11 lines added, mostly repeats | not one byte changed |
| the same, and a rule is cut or reworded | the same | unchanged; `init` names the rule |
| the same, from 0.6.0 or older | the same | unchanged; `init` names two newer rules |
| your own | the section, once | the same |
| your own, Windows line endings or not UTF-8 | **every line ending changes, `é` is lost** | your text keeps every byte |
| your own, in UTF-16 | **your text is destroyed** | left alone; `init` says the rules are not in it |
| Clerk's marked section, rules cut out | "already present" | `init` also names the rules |

`clerk init --pack …` still lists the pack in Clerk's file.
## Must never happen
- **N1.** A person's text in `AGENTS.md` is changed or lost.
- **N2.** `init` says that Clerk's rules are there when they are not.
- **N3.** A project's own file no longer gets the section.
## Decisions for Ryan
**Merging takes the advice, (a), in all.**
1. **A rule is missing from Clerk's file?** (a) **`init` names it and changes nothing.** Worse: a 0.6.0 file no longer gets newer rules. (b) `init` adds it. A rule you took out on purpose comes back.
2. **When is a file Clerk's?** (a) **When it holds two of the lines that only Clerk's own file has.** Worse: your own file with two copied lines gets no section, but is told which rules it lacks. (b) Only when nobody edited it: any edited file still gets the 11 lines.
3. **May the build go past the issue?** (a) **Yes: your own text keeps every byte, and a marked section is read too.** Your "must never" lines need both. (b) No: only Clerk's own file.
## What this cannot do
- **Take out a section added earlier.**
- **Understand a rule in other words,** which it names as missing, or see that other text, or an indented code sample, takes a rule back.
- **Mend `CLAUDE.md`,** where line endings and `é` still change, or `clerk doctor`, which says `ok` for any `AGENTS.md`.
- **Know Clerk's file once nearly all is rewritten.** It gets the section.

## For the engineer
```loop-build
engineer: settings
reviewer: settings
size: warn 110, block 160
first-line: Closes #490
files: src/clerk_of_works/setup.py, docs/how-to/set-up-a-project.md, docs/explanation/design-principles.md, changelog.d/490.fixed.md, tests/test_card_490.py, tests/test_packs.py, .clerk/state/490/
```
Size counts all but tests. My throwaway version changed 73 lines of `setup.py` (59 added, 14 removed), without docs; two readers who built it from earlier texts of this card changed 81 and 99. In `tests/test_card_490.py` only the marks come off. Any other file: stop and ask. If Ryan chose anything but (a), stop and ask.
### Reading the file
- **Compare whole items, not lines or parts of lines.** An item is a paragraph or a list entry, joined to one line, without its list mark (`-`, `*`, `+`, `4.`, `4)`). *Why:* people renumber and wrap. An indented paragraph below an entry is part of it; a heading and a nested entry are items of their own. A rule with words after it, or struck out, is another rule (N2).
- **Text in an HTML comment or a fenced code sample (backticks or `~~~`) is not in the file** (N2, N3), and one that is never closed runs to the end. A sample ends only at the same sign, at least as many times as it began. A `<!--` between backticks opens no comment. In a file with the marker, look for the rules in the whole file.
- **Clerk's rules** are the five items that stand both in `AGENTS_SECTION` and in `templates/AGENTS.md`: work them out, do not list them again. The section's `Workflow skill:` line is not one, as Clerk's own file says it in other words.
- **Clerk's own lines** are the template's other items without its headings. Two different ones in the file: Clerk wrote it; one line twice is one. *Why not a marker in new files:* files from 0.9.0 have none, and the text that Clerk writes in a new project must not change. *Why not the rules:* the section has them too, so a project that copied them would lose it (N3).
### What `init` does and says
- **The order:** no file, as today; the marker; Clerk's own lines; UTF-16 (a NUL in the text); a project's own file.
- **Fixed words:** `leave   AGENTS.md (clerk wrote it`, then `, and its rules are in it)`, or a sentence that holds `not in it word for word`, asks to add those that are wanted, and is followed by one line for each rule, which ends `- <rule>`. The marked section keeps `clerk section already present` and gets the same sentence only if a rule is missing. For UTF-16: `rules are NOT in it`, and to save the file as UTF-8 and run `init` again. `--dry-run` says the same. The exit code stays 0, and `Not protected yet:` gets no new line.
- **Adding is only adding** (N1): read and write the file with every byte kept, as `init` does for git hooks (`_read_hook`, `exact=True`). Put a line end after the text only if it has none, and give what is added the file's own line ending. `init` drops blank lines at the end today: no longer.
- **`--pack`:** in Clerk's own file the pointer goes at the end, once, as in a new file; `init` then prints the `leave` line and, below it, `update  AGENTS.md (standards pack listed)`, as it does today for a marked file. In a marked section it goes before the last end mark that has a line to itself, and at the end if there is none: a person's sentence may name that mark, and today is cut in two (N1). `_pack_actions` reads and writes the file by itself, so it too must keep every byte. A UTF-16 file gets no pointer: the next `init --pack` adds it. *Why this needs work:* today Clerk's own file lists the pack only because the section is added in the same run, and `_pack_actions` looks for the marker.
### Docs
- **`set-up-a-project.md`,** in "things you already have": Clerk's own `AGENTS.md` stays as it is, and `init` names the rules it lacks. **`design-principles.md`:** the line on files that are never overwritten says the same. The changelog entry also says that a section added earlier stays.
### Tests and evidence
- **Run by hand:** `init` of 0.9.0 from PyPI in a new repository, commit, then `init` of the build: `git status` shows no change to `AGENTS.md`. Paste the output.
- **One older test changes, in `tests/test_packs.py`:** `test_existing_project_keeps_its_config` runs `init`, then `init --pack`, and expects the pack before `setup.END`. Its last line becomes two: `setup.END` is not in the file, and the file's last line names `uk-public-sector`. *Why:* Clerk's own file no longer gets the section. It belongs to no card, and with that change the whole suite passed on my version.
- **No test shows** the docs, or a file from before 0.4.0, when the tool had another name. All tests here run on Windows too, but there only the unmarked ones have passed: watch CI once the marks are off. `init` on Windows gives every file Windows line endings today, also one that had none.
