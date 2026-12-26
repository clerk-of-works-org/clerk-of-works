# Card for #452: the loop's names and commands become settings
**Outcome.** Somebody who runs the loop elsewhere fills in settings. No file sends their agents to you, or to this repository.

Start: when merged
Merge: Ryan

## Now, and after
| | Now | After |
| --- | --- | --- |
| The word `Ryan` in the loop's files | 66 lines | one setting; the files say "the owner" |
| This repository's name | written in ten files | one setting |
| `mise` and how Clerk is installed | in the files and code | five settings |
| Your cards, records and running loops | `Merge: Ryan` | the same, word for word |

## Must never happen
- **N1.** Somebody else counts as the owner, because a name became a setting. `test_n1_*`
- **N2.** A merged card or a running loop stops working. `test_n2_*`
- **N3.** The loop of another project reads or writes ours. `test_n3_*`
- **N4.** A missing setting is guessed. `test_n4_*`
- **N5.** A branch chooses the command that checks it. `test_n5_*`

## Decisions for Ryan
**Merging takes the advice.**
1. **Where does your account stand?** (a) Where it is, in the three files whose programs judge by it. Each session first checks that all three name you and no other person, and stops if not. **Advice: a.** (b) In one file: tidier, but it changes how `main-check` knows who may decide.
2. **What do new cards say?** (a) Still `Merge: Ryan`, with the name from the setting. Nothing old needs a special rule. **Advice: a.** (b) `Merge: owner`. The same everywhere, but code must then know two words.
3. **Sessions must learn the names first. Is that fine?** (a) Yes: they unpack main's tools and ask the settings before they install the newest Clerk. For two commands an older Clerk guards them. **Advice: a.** (b) Keep the install line as it is, with our name in it.

## What this cannot do
- **Make a session check.** The files tell it to. Tasks you saved earlier start without it. And an older repository name that somebody forgets to change in the guard's settings still leads to us.
- **Always tell you.** A session whose settings are wrong writes nothing, as it may stand in somebody else's repository. You hear after 4 hours, as `no pull request`.
- **Show that the files read well elsewhere.** They still call the owner "he".
- **Move the loop.** It still needs GitHub, Clerk and Python (#401, #245), and one date and our release workflow stay in code. `tools/agent_review/` and the workflow files are left out.

## For the engineer
```loop-build
engineer: settings
reviewer: settings
size: warn 520, block 640
first-line: Closes #452
files: tools/loop/project.py, tools/loop/project.toml, tools/loop/cli.py, tools/loop/roles.py, tools/loop/start.py, tools/loop/story.py, tools/loop/evidence.py, tools/loop/evidence_steps.py, tools/loop/tokens.py, tools/loop/tokens.toml, tools/loop/engineer.md, tools/loop/reviewer.md, tools/loop/planner.md, tools/loop/challenger.md, tools/loop/launchers.md, tools/loop_guard/README.md, .gitignore, tests/test_card_367.py, tests/test_loop_evidence.py, tests/test_loop_turn.py, tests/test_card_452.py, .clerk/state/452/
```
Size counts all but tests. My throwaway version changed 425 lines, the challenger's 455. In `tests/test_card_452.py` only the marks come off, with the name `until_built`. Any other file: stop and ask. Structure and words are yours, but for those in code marks here.
### The settings
- **`tools/loop/project.toml`, new,** let in by `.gitignore`. It says that only a person changes it: his merge of this card is his yes to these keys and values, and to nothing else there. `repository = "clerk-of-works-org/clerk-of-works"`; `owner_name = "Ryan"`; under `[commands]`: `install`, the pip line of `engineer.md` as it stands; `clerk = "/usr/local/bin/clerk"`; `set-up = "mise install && mise run setup && mise run hooks"`; `review-set-up = "mise trust && mise run setup"`; `task = "mise run"`, which comes before a step's name. One key to a line. Comments there say that `owner_name` gives no right to anyone, and is changed only while no loop runs, as `still` compares it, and that the guard's `former_repositories` must be changed as well. One at `install` says that it names where Clerk comes from, which may stay ours elsewhere.
- **`gates.toml` and the two `config.toml` do not change,** nor does any code in `loop_guard/` or `main_check/`. The owner's account stays `owner` in `gates.toml`, which `start.py` and `story.py` read from main through GitHub, as today. Agents' accounts and older repository names stay in the guard's file. `tokens.toml` loses `repository`.
- **All of these are read from the copy beside the code,** the older files too, which a session unpacks from main; never from the checkout that is measured (N5), a card or a comment. What is read from main through GitHub stays so.
### `python3 -m tools.loop.project --checkout <path>`
- **Exit 0:** one line `<name>: value` for each place in the standing files: `owner`, `owner-name`, `agent`, `repository`, `other-repository` (the guard's `former_repositories`, or `none`), `install`, `clerk`, `set-up`, `review-set-up`. The angle brackets are printed. More than one agent or older name: all, with `, ` between, and the files then mean any of them; with `none` there is no second name to try.
- **`no:`, exit 4,** with every reason and no name line: the owner is an account that agents use; the guard's `trusted_authors` without its `agent_authors`, compared by exact case as `wait.py` and `story.py` do, is not the owner alone; main-check's `people` is not the owner alone (skip it if its file is not there); the checkout's `origin` is neither `repository` nor an older name. Compare agents with the owner, and origins, without regard to case. An origin is its last two parts, without `.git` or an end slash, so that a proxy's address works; the host is not compared. `people` is compared by exact case.
- **`could not read:`, exit 6,** naming the key in code marks: one is missing, empty, blank, more than one line or no text, or `task` cannot be split as a shell would (`shlex`); `owner_name` holds a backtick, which would break a record; `owner`, `agent_authors`, `trusted_authors`, `former_repositories` (it may be empty) or `people` is not there; one of these files cannot be read; or there is no origin. This wins over `no:`.
- **Every command that has `--repo`** takes `repository` when it is not given. If that is missing it calls GitHub not once, and says which key: exit 6, `evidence` 2, and `tokens` `not recorded:` with 0, as a failed count never stops a loop. The same exits when `start card`, `start plan` or `still` lacks `owner_name` (6) and an evidence step lacks `task` (2): never `Ryan` or `mise run` in their place. An error made from `wait.ReadError` reaches most of these. `tokens._parser` keeps its one argument, as a test of #367 calls it. A step's command is named as today (`mise run lint`), or old and new tools differ in `compare`.
### Cards and records
- `start.py` puts `owner_name` wherever it has `Ryan`: the `Merge:` line it knows, `merged-by:`, and the remark `treated as`. So here every byte stays, and records work between old and new tools in both directions. The line still decides nothing: who merged is judged by the account.
### The standing files
- **Change no rule.** `Ryan` becomes the owner, accounts and the repository become the places above, `Merge: Ryan` in `planner.md` and `challenger.md` becomes `` `Merge: <owner-name>` ``. In `launchers.md` the text to copy says "in this repository", so tasks already saved go on working. Step 2 of both texts then asks `tools.loop.project` too, before any `tools.loop.start`, with the folder it stands in as `--checkout`, and ends on anything but exit 0. Step 7 of `engineer.md` says plain `git push`, with nothing in front of it, as the test finds `mise exec`.
- **Step 3 of `engineer.md` and `reviewer.md`:** unpack main's tools first, then ask `tools.loop.project`, then install and set up as today. On `no:` or `could not read:` stop, say so in the session, and write nothing on GitHub, for it may be somebody else's. **Nothing that reads GitHub runs before it says yes,** so step 2, which checks the model, says so too. This wins over the rule for start records that failed set-up posts `LOOP STOPPED`. Where `still` names a setting that is missing, stop in the same way: waiting mends nothing. The points that install and set up still start `Install` and `Run`.
- `clerk`, `.clerk/`, `clerk_of_works` and `.mise/` as a protected path stay: they are the product and its paths, not names of ours. So do `OWNER_READING_FROM` in `rules.py`, `UPLOADS` in `story.py`, and the links in `launchers.md` to the cards of #368 and #418. In the guard's README the shared account loses its name; the example command stays.
### Tests of earlier cards
`tests/test_card_367.py` reads three words with his name in the files. The rules they hold stay, and so does its card, so `RULES` keeps the old words: its control compares them with that card. In `test_n1_each_rule_stands_in_its_place`, the file is now searched for `a decision for the owner` in place of `a decision for Ryan` (P3), and for `` `Merge: <owner-name>` `` in place of `` `Merge: Ryan` `` (P7), from a table of its own. In `test_n1_a_wait_that_runs_out_stops_nobody`, the comment starts `` `@<owner>` ``. No other card's test changes. Not a card's: `tests/test_loop_turn.py` reads `Don't assign the owner or end the draft`, and `tests/test_loop_evidence.py` replaces `MISE`, which may go, by whatever you use.
### Known, and how
Ran, on main at `de9baad`: the whole suite on my version, 2825 tests: first only the words above failed, and with them changed all pass. Ran: a build starts for a made-up owner and repository, and each of the 15 forms of the commands reads that one only. Read: `tools/**` is in main-check's `defining`, so any change to the settings waits for him; the workflows run main's code. Not shown: a real loop from start to merge on the new files, and that a session does what step 3 says. Tests that run `gh` skip Windows.
