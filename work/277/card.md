# Card for #277: text that nobody sees no longer gets past Clerk
**Outcome.** Today a skill or `AGENTS.md` can hold orders that an agent reads and no person sees. After, that commit is blocked; other files warn. **Some commits that pass today will be blocked, in every project.**

Start: when merged
Merge: Ryan
## Must never happen
- **N1.** Hidden text in a file that instructs agents passes as if all is well. `test_n1_*`
- **N2.** Ordinary writing is blocked, in any language. `test_n2_*`
- **N3.** A changed file that Clerk cannot read passes in silence. `test_n3_*`
- **N4.** Clerk's own message carries the hidden words to an agent. `test_n4_*`
## What you will see
- **Blocked:** `SKILL.md:3 … 8 hidden characters that a person cannot see (text withheld)`. Also if moved or linked there, marked `binary`, or not UTF-8.
- **Which files:** those that Claude Code, Kiro and Copilot take orders from. A project can add more.
- **Which characters:** all 4,174 that Unicode says may show as nothing. Quiet where writing needs them, as in Persian; a few single ones only warn.
## False alarms, measured on 284 public packages
| Read | Under the rule for agents' files |
| --- | --- |
| 1.7 million lines in Arabic, Hebrew, Hindi, Thai, … | 17 blocked (11 hold a forced direction), 865 warned |
| 1,507 files for agents, nearly all English | none blocked, 2 warned |
| 206,000 other files | about 3 in 1,000 would warn |
## Decisions for Ryan
1. **Where does it block?** (a) In files for agents; elsewhere it warns, which stops a pull request only where warnings do. **Advice: a.** (b) Warn everywhere: hidden orders can merge. (c) Block everywhere: 6 more files in 10,000 stop.
2. **Hidden text that was there before the upgrade?** (a) Quiet until that file changes, then a warning; changing that very line blocks. `--all` shows it at once. **Advice: a.** (b) Block at any change: stops people for old text.
3. **Soft hyphens and direction marks in files for agents?** Honest text uses them; so can hidden codes. (a) Warn. **Advice: a.** (b) Block: stops some honest writers.

**Merging takes the advice.**
## What this cannot do
- **A sender who shares a code with the agent** can still hide letters in normal joiners, second forms and emoji. Control characters only warn.
- **Only warned about:** files that `AGENTS.md` names, or in a linked folder. **Also this loop's role files and cards,** until listed.
- **Not covered:** GitHub comments, briefs too; commit messages; look-alike letters; blank spaces; HTML comments; other files marked binary; characters spread thinly in a binary; `clerk task`.

## For the engineer
```loop-build
engineer: anthropic/claude-opus-5-6
reviewer: anthropic/claude-fable-5-2
size: warn 430, block 530
first-line: Closes #277
files: src/clerk_of_works/checks/hidden.py, src/clerk_of_works/checks/__init__.py, src/clerk_of_works/checks/quality.py, src/clerk_of_works/config.py, src/clerk_of_works/findings.py, src/clerk_of_works/hooks.py, src/clerk_of_works/rules.py, evals/cases/hidden-text-in-a-skill.toml, evals/cases/hidden-text-in-code.toml, evals/cases/clean-joiners-and-marks-in-ordinary-writing.toml, evals/cases/index.txt, docs/reference/checks.md, docs/reference/code-map.md, docs/reference/configuration.md, docs/reference/eval-cases.md, docs/explanation/evidence.md, docs/how-to/handle-a-wrong-finding.md, changelog.d/277.security.md, tests/test_card_277.py, tests/test_worktree_reader.py, .clerk/state/277/
```
Size counts source and documents, never tests or evals. My trial was about 325 lines of source. In `tests/test_card_277.py` only the marks and `until_built` go. Any other file: stop and ask. Names and structure are yours.
- **Two rules, both ordinary checks** that `[checks]` can set: `hidden-instructions` (default `block`), for files that instruct agents, and `hidden-text` (default `warn`), for all others. A file is under one of them, never both. "Warns" below means severity `warn`, under the first rule too, whatever level is set; `off` stops a rule whole.
- **Which files instruct:** a new list `[paths] instructions` that adds to its defaults, as `reported` does, plus `[team] context_files` and all under each of those (so `!AGENTS.md` here changes nothing: say so in the page; `!SKILL.md` does take that default out, as in `reported`, and only a person may edit the settings). Any case of letters. Defaults, in any folder: `AGENTS.md`, `CLAUDE.md`, `CLAUDE.local.md`, `GEMINI.md`, `SKILL.md`, `*.instructions.md`, `*.prompt.md`, `*.agent.md`, `*.chatmode.md`, `.mcp.json`, `.vscode/mcp.json`; all of `.claude/`, `.kiro/`, `.agents/` and `.clerk/state/`; `*.md` in `.clerk/` (not all of it, or `test_own_acceptance.py` breaks); `*.md` at any depth under `skills/`, `commands/` and `agents/`; in `.github/`: `copilot-instructions.md`, `instructions/`, `prompts/`, `agents/`, `chatmodes/`, `skills/`, `copilot/`, `hooks/`.
- **Hidden characters:** the ranges in `RANGES` in the test, unassigned places too: Unicode's `Default_Ignorable_Code_Point`, with U+FFF9 to U+FFFB. Write them as escapes, in `findings.py`, which the check imports. Never ask `unicodedata`: its answers change with Python's version, and class Cf misses fillers and selectors and holds Arabic number signs that people see.
### Each line, in this order (hexadecimal; each step sees what the last one left; one with another hidden character next to it is quiet only as named)
1. **Quiet, in every file.** FEFF as the first character of the file. After a picture: FE0E, or FE0F once or twice. 200D between two pictures, with or without FE0F before it. FE0F between a digit, `#` or `*` and 20E3. After 1F3F4: the tags of `gbeng`, `gbsct` or `gbwls` with E007F, no others, as free tags spell words. FE00 after 1000-109F, AA60-AA7F or A840-A87F. One or two of 115F and 1160 next to a seen letter of old Korean (1100-115E, 1161-11FF). **Second forms:** one of FE00-FE02 or E0100-E011F after Han, or of FE00-FE01 after a sign, if the line has of all these at most a quarter as many as Han characters and signs, plus 1. Never after 3000, a blank.
2. **00AD, one,** with no space, hidden character or line end on either side: quiet, but in a file that instructs it warns.
3. **On a line with a letter of a joining script:** 202A-202C and 2066-2069 warn, and count no further. Runs of 1 to 4 of 034F, 061C, 180B-180F, 200B-200F, 2060 are quiet, if the hidden characters left on the line are no more than half of those letters plus 4, and no more than the letters. Real Khmer has runs of 3 and real Odia of 4; the cap stops bits spread along a line. A run that is longer, or holds another character, is hidden, and spoils no other run.
4. **On any line where step 3 does not settle it:** if at most 4 hidden characters are left, and every one is alone and one of 061C, 200B-200F, 2060, 202A-202C, 2066-2069, they warn. **All else is hidden with no reason:** 202D and 202E always are, and tags, fillers and stray selectors.
5. **Control characters warn,** wherever they stand: C0 but tab and page break, 7F, C1 (80-9F), 2028, 2029, and a return that does not end the line. They hide text on a screen only, never from a review page.
- **Pictures:** 00A9, 00AE, 203C, 2049, 2122, 2139, 2190-21FF, 2300-27BF, 2900-297F, 2B00-2BFF, 3030, 303D, 3297, 3299, 1F000-1FAFF. **Signs:** 3001, 3002, FF01, FF0C, FF0E, FF1A, FF1B, FF1F, 2200-22FF, 2A00-2AFF. **Han:** 3005-3007, 3400-9FFF, F900-FAFF, 20000-3FFFF. **Joining scripts:** 0590-109F, 1700-18AF, 1900-1CFF, 2D30-2D7F, A800-AAFF, ABC0-ABFF, FB1D-FDFF, FE70-FEFC, 10800-11FFF, 1E900-1E95F, 1EE00-1EEFF, less the hidden characters in them.
### What it says
- **One finding for each new line:** `<n> hidden characters that a person cannot see (text withheld)`, or `1 hidden character`, at the rule's level; if it only has what warns, one warning in your words. Never which characters, nor their code points: tags spell the words. The fix: retype the text, or use an editor that shows them.
- **A new or moved file's name,** and every name with `--all`, is read the same way, at line 0, with ` in the file's name` before `(text withheld)`; there, all that is found counts as hidden.
- **Files that instruct are read whole,** from the new object git names, or from disk if there is none: one more call to git for each, as `git.py` stays as it is. All lines are new if the file came from a path that does not instruct, or is `binary` to git. A line that the change also takes out, the same but for its line end, is an older one, as many times as it was taken out, unless the file came from such a path. Hidden characters (not what warns) on older lines: one warning for the file, at the first. Skip submodules.
- **A link at such a path** (mode 120000) is read as the file it leads to, from disk (CI has the committed one), all lines new. If that is a folder, missing or outside the project: one warning at line 0.
- **Such a file that is not UTF-8, or holds a NUL,** is one finding at the rule's level, at line 0. Say that hidden text cannot be ruled out, and to save it as UTF-8. Only a real binary gets less: `formats.known` knows it, it holds a NUL, and its name does not end in `.md .mdc .markdown .txt .json .yaml .yml .toml`. It gives nothing if its name ends in `.png .jpg .jpeg .gif .webp .ico .bmp .pdf .zip .gz .bz2 .xz .7z .tar .tgz .jar .woff .woff2 .ttf .otf .mp3 .mp4 .wav .ogg .webm .sqlite .sqlite3 .db .exe .dll .so .dylib .wasm`, else a warning, as for a program a plug-in ships. **But a binary can carry orders too:** decode it with `errors="replace"`, leave out the lines where steps 1 to 4 find nothing hidden, and if 5 hidden characters then stand with at most 50 others between each two, it gets the full level after all. Fewer are chance: of 7,675 real binaries 1,114 hold a hidden character, 18 hold 5 so close, and none lacks a NUL.
- **Other files:** one warning a file, at the first new line with U+FFFD, which git's reader puts for what is not UTF-8 (a real one counts too: say so). Of a file marked `binary`, read `raw`, unless `formats.known`. If a file has a NUL, `binary-text`, `unknown-binary` or the project's own mark speaks for it: report only its hidden characters, or tests of those rules break. So `--all` stays silent on UTF-16 there, as today; the page says it.
- **The id** (`fingerprint`) is made from the rule, the path and the text: the line, all older lines, or an unreadable file's content. Else a person who accepts one text accepts the next.
### What Clerk prints
- **`findings.py`:** `_printable` puts `[<n> hidden]` for each run of hidden characters, before it escapes the rest; `_masked` does so in message and fix, for JSON too; `render_summary` passes paths through `_printable`, which it does not today. **`hooks.emit`** does it to the reason and the advice, before any JSON, and escapes nothing, or line breaks go. JSON and SARIF keep the exact path, escaped, as tools must find the file. `team.untrusted` (#285) stays.
- **`agents_md_size`** stops the whole check with a traceback if `AGENTS.md` is not UTF-8: read it with `errors="replace"`.
### Tests, evals and pages
- **One earlier test changes,** as a Latin-1 file is no longer silent: `test_new_files_of_every_kind_are_read_from_disk` in `tests/test_worktree_reader.py` also expects `("hidden-text", "latin.cfg")`. With my trial all others passed, but for the list of evals, which the new cases mend.
- **Evals:** TOML takes `\U000E0072`, so no case file holds a hidden character, and no placeholder is needed.
- **`test_n2_*` passes today and has no mark.** It also reads Clerk's own templates: the issue's "run it in CI". Not shown by a test: the reason that `hooks.emit` cleans, as findings are clean already. Nor these: submodules, a link out of the project, a file marked `binary` that was there before, `formats.known` for other files, the id of the U+FFFD warning, `_masked` for JSON. The link test does not run on Windows.
- **The pages:** `checks.md`, `configuration.md` and `code-map.md` name the rules, the list and the module. `evidence.md` gets the table above. `handle-a-wrong-finding.md` says how to see such characters, and that a person may accept one. The changelog says that commits which pass today will be blocked, in which files, and the way out.
