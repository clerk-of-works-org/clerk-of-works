# Card for #527: approving a card starts its build in the same pull request
**Outcome.** You approve a card and press "Ready for review". The build goes on in that pull request, and main moves once, when it is done.

Start: when merged
Merge: Ryan

## Now, and after
| | Now | After |
| --- | --- | --- |
| To start a build | merge the card | approve the card, then press **Ready for review** |
| Merges for one piece of work | 3 | 2: its request, then card and build together |
| Which card counts | main's | the version you approved, by the code host's own records |
| `main-check` on a card alone | may pass | waits, though you approved: `and nothing is built` |

This removes about a quarter of all merges: most of 11 cards in 32.
## Must never happen
- **N1.** A build starts from a card that you did not approve, or that changed since. `test_n1_*`
- **N2.** A build goes on with, or is judged by, another card than that one, and nothing says so. `test_n2_*`
- **N3.** Your approval of a card counts for its build, or the reverse. `test_n3_*`, `test_n1_n3_*`
- **N4.** Work that needs several pull requests is taken for finished. `test_n4_*`
- **N5.** Nothing starts, and nobody tells you. `test_n5_*`
- **N6.** The record mixes the two approvals up. `test_n6_*`
## Decisions for Ryan
**Merging takes the advice.**
1. **What starts a build?** (a) Your approval is the yes, and the button only wakes the agents: they start on no review. **Advice: a.** (b) Merging the card, as today.
2. **How much now?** (a) Cards and builds. Requests, 10 of the 32 merges, come next, on their own card. Work that needs several builds stays on today's way until #504. **Advice: a.** (b) All at once: twice the size.
3. **Several approved builds as one batch?** (a) Not now: they still wait for each other. Count again after this. **Advice: a.** (b) Plan it now.
## What this cannot do
- **Take your yes back once a build began.** Close it instead.
- **Show on main who approved a card.** The pull request does.
- **Notice a push while you approve.** You may then approve a card you did not read.
- **Tell a build of task notes alone from a real one.** Its reviewer must.
- **Keep a plan on main if its build never came.** The closed pull request does.
- **Run without your two steps,** at the end. The first also turns on #398: it compares every agent's pull request with its card.

## For the engineer
```loop-build
engineer: settings
reviewer: settings
size: warn 780, block 900
first-line: Refs #527 (cards and builds in one pull request; requests follow)
files: tools/loop/in_place.py, tools/loop/start.py, tools/loop/start_watch.py, tools/loop/start_next.py, tools/loop/story.py, tools/loop/wait.py, tools/loop/cli.py, tools/loop/planner.md, tools/loop/challenger.md, tools/loop/engineer.md, tools/loop/reviewer.md, tools/loop/launchers.md, tools/loop/settings.md, tools/main_check/cards.py, tools/main_check/change.py, tools/main_check/github.py, tools/main_check/rule.py, tools/main_check/settings.py, tools/main_check/README.md, tools/loop_guard/turn.py, tools/loop_guard/guard.py, tools/loop_guard/README.md, tests/test_card_527.py, tests/test_loop_guard_models.py, .clerk/state/527/
```
Size counts code, documents and task notes, never tests. My throwaway version changed 491 lines of code and the challenger's 642, both without documents: allow about 100 for those. In `tests/test_card_527.py` only the marks come off, with the name `until_built`. No earlier card's test changes. `tools.loop.story` prints who approved which version, as main alone no longer shows it. In `tests/test_loop_guard_models.py` the two stand-ins for a card (`models.func(card)` and `_why(it, …)`) may get fields that yours needs, with the same answers expected. All of #347, #362, #364, #368, #369, #398, #410, #418 and #438 pass, and so does the rest of the suite. Names, structure and words are yours but for those in code marks. Any other file: stop and ask. `config.toml` is Ryan's.
### Which cards, and which version
- **A card chooses this way with the line `Start: when approved`,** alone and above `## For the engineer`. `Start: when merged` means what it does today, so cards and requests on main need nothing.
- **The approved version** is the commit of the owner's newest verdict on the plan, if that is an approval that stands. A verdict is on the plan if its commit, compared with its merge base with main, changes only `work/<n>/` and `tests/test_card_<n>.py` and holds the card. A verdict on any other commit is about the build once a role has started, and changes nothing here. Before that, one that is newer than the approval and no approval itself ends it: his last word must be a yes. A review that only comments is no verdict. The same card files approved again, as when main was brought in, are the same version: the first commit with them. Or his second yes would end the build.
- **The commit** is what the branch's push log says it held when he reviewed. It must be the review's own `commit_id` too, as the platform can move that: if they differ, as when a push crosses his approval, `could not read:`, and only a new approval helps. `tools/main_check/README.md` says that GitHub stamps an approval with the newest commit when a push crosses it. Then nothing differs, and nothing here can notice.
- **A dismissed review** no longer says what it was. The timeline's `dismissed_review` does. With a `dismissal_commit_id` a push dismissed it, and it still stands: the build's own first push does that. Without one a person took it back, and it does not.
### `start card`, `still` and `watch`
- `start card <pull>` takes an open pull request with such a card. If a standing approval is all that lacks: `not yet:` (exit 3), nothing posted, as he may press the button first. With any other reason beside it: `no start:`. Otherwise the answers and reasons of today, `not only a card` too if the branch holds any other file before a role has started, and three more: `its pull request is not open`; `its build leaves the issue open`, if the block's `first-line:` has no `Closes`, `Fixes` or `Resolves` with the issue; `main-check does not compare it`, if main's `tools/main_check/config.toml` has no `in_place` under `[cards]`. Without that, nothing would say that a build changed its card.
- **`changed since the approval`:** before the first record, any of the card's files differs now. Once either role has started, only `work/<n>/` counts, as the build takes the marks off the tests.
- **The issue's number** comes from the description's first line, `Refs`, `Closes`, `Fixes` or `Resolves`, because the engineer changes it. A pull request is never `another build` to itself. The loop's requests for changes count up to his approval, and after it only until a role has started.
- **The models** for `settings` are those of main's `roles.toml` when he first approved this version, for both roles and `still` (`roles_as_of`), never the branch's copy, which may be older.
- **The record** has `approved:` and `merge:` both as the approved commit, which is how `still` knows the kind, and `approved-by:` in place of `merged-by:`. Its text names `git show <commit>:<card>` and `PR #<pull>`, where to build.
- **`watch`** also looks at the loop's open pull requests with an approved card of this kind, from the approval's time. It skips a merged one that holds more than the card's files, or it would tell of a finished build that nothing started; a card merged alone is told. Where the log and the review differ, it assigns him on the pull request, once for each commit, and says `Approve again`.
- **`wait head` gets `--built`:** it leaves out a pull request that holds only the card's files. Without it the reviewer takes the planner's block for the build's.
- **`next`** passes over an issue if a person closed, unmerged, a pull request whose `brief:` is an engineer's record there. It finds cards by their first line, which the engineer replaces. Only a record of this new kind counts there. An approved card counts towards `cards` in `start.toml` until then, as an open card does today.
### The story, `main-check` and the guard
- **The story:** a pull request that closes the issue and holds the card and other files is both. `Approval to build` gives the approved plan's commit and `Approval to merge` the last commit's. Read the card's text only for a pull request that also closes the issue and holds other files, and take one that is not there (404) as not of this kind: earlier tests count on both. One with `Start: when merged` stays `but it holds the card`.
- **`[cards]` gets an optional `in_place`,** the exact line. Without it every answer is as today. `cards.py` still imports nothing from the loop, so it finds the approved version itself, by the same rules, from git and GitHub. It takes anyone in `people`, and the loop only the owner in `gates.toml`: today both are Ryan. Main-check needs no rule for his later no, as the code host stops the merge. What it cannot read is `could not judge:`.
- **"With that line"** is there any line of the card, in a fence too, as `main-check` knows no `## For the engineer`. That can only make it wait.
- **A card alone** with that line, other than main's: `only the card of #<n>, and nothing is built`. It waits, and no approval or tick lets it in.
- **Its build,** when the change brings a card that differs from main's, or that main lacks, and the approved version has that line: held to that version's list, whatever main has. The card's own files are always allowed. `CARD NOT AS APPROVED #<n>` comes first if the card differs; else `, whose tests changed since` if only its tests do. Both wait and name each file. No approval: `no card to compare with (…)`.
- **The guard's line** for him, while `main-check`'s title says `and nothing is built`, is to approve, then press `Ready for review`, and not to merge. Today it would tell him to merge, and later that he is stuck.
### The files for sessions
- **`planner.md`, `challenger.md`:** when to write which line (`Start: when approved` only for one build that closes its issue, and only if main's `config.toml` of `main-check` has `in_place`). The card's size limits then include the card's own lines, as they are counted in its build. After `ready`, and before any round, ask `still`: if an engineer's record is on the issue for this card, the plan is over, so end. This replaces "put that right" for `a build is open` there. The builder's commits are never "another commit" to answer.
- **`engineer.md`:** work on the card's branch, never on a new one. First make the pull request a draft again, then put the block's first line and your own `loop-report` in place of the planner's, keeping his text below. Bring main in by merging. Never edit the card. "If the pull request is already open" is only for a block whose `brief:` is an engineer's record. Rounds start again at 0, and only reviews after that record count, for the limits and for the first `ready`.
- **`reviewer.md`:** `wait head` with `--built`, from round 0, and compare the card's tests with the approved commit, not with main. **`launchers.md`:** the text runs `start card` again on `not yet:`, every 8 minutes for 6 hours. **`settings.md`** and the README: the new key, and Ryan's steps.
### Known, and how
Ran: 36 planted faults, 35 caught, and one that changes no answer; PR #402's timeline gives `approved` and the commit of a review that now says only `DISMISSED`; PRs #512 and #541 hold commits of two sessions each, so a session can push to another's branch. Read: the ruleset (strict, dismisses on push, only the owner merges); a guard's count of review rounds starts again when his approval is dismissed; [saved tasks](https://code.claude.com/docs/en/routines) start on pull request events, not on reviews. GitLab's approval call [takes a commit](https://docs.gitlab.com/api/merge_request_approvals/); Azure DevOps keeps each push, but I did not confirm that a vote names one. This code reads GitHub only. No test shows a real start, or that a session does what a file says. The loop's tests skip Windows; `main-check`'s run there.
### Ryan's steps, after the build
1. **Turn it on:** in `tools/main_check/config.toml`, the table of #398's step 1 (it is not there today), with the line `in_place = "Start: when approved"`. *Undo:* take that line out.
2. **Two saved tasks** (engineer, reviewer) with the build text of `launchers.md`: pull request ready for review, author `ryxn-agent`, base `main`, body contains `(the card; nothing is built)`. Then try it on a small card. *Undo:* switch them off.
