# Card for #277: text that nobody sees no longer gets past Clerk
**Outcome.** Today a skill or `AGENTS.md` can hold orders that no person sees and an agent reads, and Clerk says nothing. After, that commit is blocked, and other files get a warning. **Some commits that pass today will be blocked, in every project that uses Clerk.**

Start: when merged
Merge: Ryan
## Must never happen
- **N1.** Hidden text in a file that instructs agents passes as if all is well. `test_n1_*`
- **N2.** Ordinary writing is blocked, in any language. `test_n2_*`
- **N3.** A file that is not readable text passes in silence. `test_n3_*`
- **N4.** Clerk's own message carries the hidden words to an agent. `test_n4_*`
## What you will see
- **Blocked:** `SKILL.md:3 … 8 hidden characters that a person cannot see (text withheld)`. Also if the file is only moved there, marked `binary`, or not UTF-8.
- **Which files:** those that Claude Code, Kiro and Copilot take orders from, in any folder. A project can add more.
- **Which characters:** all 4,174 that Unicode says may show as nothing, a fixed set, unless they stand where real writing needs them (emoji, Persian, Hindi, Khmer).
## False alarms, measured on 284 public packages
| Read | Reported |
| --- | --- |
| 1.7 million lines in scripts such as Arabic, Hebrew, Hindi, Thai | 13 would block in an agent's file |
| 1,507 files for agents, nearly all English | none blocked, 2 warned |
| 206,000 other files, whole | about 3 in 1,000 warned |
## Decisions for Ryan
1. **Where does it block?** (a) In files for agents; elsewhere it warns, which stops pull requests only where warnings do. **Advice: a.** (b) Warn everywhere: hidden orders can be merged. (c) Block everywhere: about 2 files in 1,000 stop, mostly stray characters from copying.
2. **Hidden text that was there before the upgrade?** (a) Quiet until someone changes that file, then a warning. `clerk check --all` reports it at once. **Advice: a.** (b) Block at the next change: safer, but it stops people for old text.
3. **Marks that turn the direction of Arabic or Hebrew text?** They are honest there, and can also make a line look different. (a) Warn: 4 in 10,000 such lines. **Advice: a.** (b) Quiet: a turned line passes unseen.

**Merging takes the advice.**
## What this cannot do
- **A patient sender** can still spread a few bits over honest places, such as joiners in Persian.
- **Not covered:** letters that look alike; blank-looking spaces; HTML comments; files that `AGENTS.md` only links to (they warn); commit messages; what `clerk task` prints.

## For the engineer
```loop-build
engineer: anthropic/claude-opus-5-6
reviewer: anthropic/claude-fable-5-2
size: warn 380, block 480
first-line: Closes #277
files: src/clerk_of_works/checks/hidden.py, src/clerk_of_works/checks/__init__.py, src/clerk_of_works/checks/quality.py, src/clerk_of_works/config.py, src/clerk_of_works/findings.py, src/clerk_of_works/hooks.py, src/clerk_of_works/rules.py, evals/cases/hidden-text-in-a-skill.toml, evals/cases/hidden-text-in-code.toml, evals/cases/clean-joiners-and-marks-in-ordinary-writing.toml, evals/cases/index.txt, docs/reference/checks.md, docs/reference/configuration.md, docs/reference/eval-cases.md, docs/explanation/evidence.md, docs/how-to/handle-a-wrong-finding.md, changelog.d/277.security.md, tests/test_card_277.py, tests/test_worktree_reader.py, .clerk/state/277/
```
Size counts source and documents, never tests or evals. My trial was 263 lines of source. In `tests/test_card_277.py` only the marks and `until_built` go. Any other file: stop and ask. Names and structure are yours.
- **Two rules, both ordinary checks** that `[checks]` can set: `hidden-instructions` (default `block`), for files that instruct agents, and `hidden-text` (default `warn`), for all others. A file is under one of them, never both. "Warns" below means severity `warn`, also under the first rule.
- **Which files instruct:** a new list `[paths] instructions` that adds to its defaults, as `reported` does, plus `[team] context_files` and everything under each of those. Any case of letters. Defaults, in any folder: `AGENTS.md`, `CLAUDE.md`, `CLAUDE.local.md`, `GEMINI.md`, `SKILL.md`, `*.instructions.md`, `*.prompt.md`, `*.agent.md`, `*.chatmode.md`, all of `.claude/`, `.kiro/` and `.agents/`, `*.md` under `skills/`, and in `.github/`: `copilot-instructions.md`, `instructions/`, `prompts/`, `agents/`, `chatmodes/`, `skills/`, `copilot/`, `hooks/`. Also `.clerk/**`, `.mcp.json`, `.vscode/mcp.json`.
- **Hidden characters:** the ranges in `RANGES` in the test, unassigned places included. That is Unicode's `Default_Ignorable_Code_Point` with U+FFF9 to U+FFFB. Write them as escapes, in `findings.py`, which the check imports. Never ask `unicodedata`: its answers change with Python's version, class Cf misses fillers and selectors, and it holds Arabic number signs that people see.
### Where one is honest, in every file
- **Pictures:** U+FE0E or U+FE0F after one; U+200D between two, with or without U+FE0F before it; U+FE0F between a digit, `#` or `*` and U+20E3. A picture is a code point in 00A9, 00AE, 203C, 2049, 2122, 2139, 2190-21FF, 2300-27BF, 2900-297F, 2B00-2BFF, 3030, 303D, 3297, 3299, 1F000-1FAFF. After U+1F3F4, the tags of `gbeng`, `gbsct` or `gbwls` with U+E007F, and no others: free tags there spell words.
- **Chinese and Japanese:** one U+E0100 to U+E01EF after a Han character; one U+FE00 to U+FE02 after a Han character, a mathematical operator, or CJK or full-width punctuation. **Old Korean:** U+115F or U+1160 beside U+1100 to U+11FF.
- **U+00AD:** one, with two letters on each side. **U+FEFF:** as the first character of the file.
- **Joiners and marks** (034F, 061C, 180B-180F, 200B-200F, 2060): in runs of 1 to 4, on a line that holds a letter of a script written with them, if the line has no more of them than half its such letters plus 4. Real Khmer has runs of 3, real Odia of 4; the cap stops bits spread along a line. The scripts: 0590-109F, 1700-18AF, 1900-1CFF, A800-AAFF, ABC0-ABFF, FB1D-FDFF, FE70-FEFC, 10800-11FFF, 1E900-1E95F, 1EE00-1EEFF, less the hidden characters in them.
- **Two selectors, or any two of these in a row, are not honest,** but for the cases above.
### What it says
- **One finding for each new line,** with its number: `<n> hidden characters that a person cannot see (text withheld)`, or `1 hidden character`, at the rule's level. Never which ones, nor their code points: tags spell the words. The fix says to retype the text, or to use an editor that shows them.
- **Warns, never blocks,** if the line has nothing worse: control characters other than tab, page break and a return at the line's end, with U+2028 and U+2029; and 202A-202C and 2066-2069 on a line with a letter of those scripts. On any other line these last are hidden characters. 202D and 202E always are.
- **The name of a new or moved file** is read in the same way, at line 0, with ` in the file's name` before `(text withheld)`; there, everything found counts as hidden.
- **Files that instruct are read whole,** from the new object git names, or from disk when there is none. All lines are new if the file was moved from a path that does not instruct, or is `binary` to git. Hidden characters on other lines: one warning for the file, at the first. Submodules are skipped; a link is read as git stores it.
- **Such a file that is not UTF-8, or holds a NUL,** is one finding at the rule's level, at line 0, unless it is in a known format (`formats.known`) and its name does not end in `.md`, `.mdc`, `.markdown`, `.txt`, `.json`, `.yaml`, `.yml`, `.toml` or nothing: a `SKILL.md` that starts like a PDF is text. The words are yours; say that hidden text cannot be ruled out, and to save it as UTF-8.
- **Other files:** one warning a file, at the first new line that holds U+FFFD, which git's reader puts for what is not UTF-8. Of a file marked `binary`, read `raw` if it is mostly text. A file with a NUL already has `binary-text` or `unknown-binary`: report only its hidden characters. Otherwise tests of those rules break.
- **The id** (`fingerprint`) is made from the rule, the path and the line's own text, or the whole content for an unreadable file. Without it, a moved file has one id whatever it says, and a person who accepts one text accepts the next.
### What Clerk prints
- **`_printable` in `findings.py`** puts `[<n> hidden]` for each run of hidden characters, before it escapes the rest. **`hooks.emit`** does the same to the reason and the advice, before any JSON: that covers task names, commit subjects and all that is added later. Honest joiners go too; it is a message, not a file. JSON and SARIF keep the exact path, escaped, as tools must find the file. `team.untrusted` (#285) stays.
- **`agents_md_size`** stops the whole check with a traceback if `AGENTS.md` is not UTF-8: read it with `errors="replace"`.
### Tests, evals and pages
- **One earlier test changes,** as a Latin-1 file is no longer silent: `test_new_files_of_every_kind_are_read_from_disk` in `tests/test_worktree_reader.py` also expects `("hidden-text", "latin.cfg")`. With my trial, all others passed or were the eval list.
- **Evals:** TOML takes `\U000E0072`, so no case file holds a hidden character, and no placeholder is needed.
- **Two tests pass today and carry no mark:** `test_n2_*` and `test_e5_*`. The second is the issue's "run it over the templates in CI". I planted 32 false versions, and each failed at least one test.
- **The pages:** `checks.md` and `configuration.md` name both rules and the list. `evidence.md` gets the table above. `handle-a-wrong-finding.md` says how to see such characters, and that a person may accept one. The changelog says that commits which pass today will be blocked, in which files, and the way out.
