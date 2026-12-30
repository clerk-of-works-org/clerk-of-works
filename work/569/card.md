# Card for #569: a push that only brings main in no longer stops an approved build
**Outcome.** You approve a card and its build starts. If a push then only brings main in, the build goes on, with no new approval.

Start: when merged
Merge: Ryan

`when merged`, as the other way is what is broken.
## Now, and after
| | Now | After |
| --- | --- | --- |
| Main is brought in after your approval | the build is stuck for good | it goes on |
| You approve the same card again | the build is ended | it goes on |
| `main-check` on that finished build | `could not judge:` | judges it by the card you read |
| GitHub moved your approval to another card | stuck, with advice that can fail | stopped, with advice that works |

PR #564 is stuck this way. A trial answers `go on:` for both its records.
## Must never happen
- **N1.** Your approval counts for a card that differs from the one you read. `test_n1_*`
- **N2.** A commit counts as approved that the push log does not show at that time. `test_n2_*`
- **N3.** A push that changes the card, or adds anything but main, is let through. `test_n1_n3_*`
- **N4.** `main-check` lets such a build in. `test_n4_*`
## Decisions for Ryan
**Merging takes the advice.**
1. **May main come in after your yes?** (a) Yes, if the card is the same and nothing else came along. Main may hold code you have not seen. **Advice: a.** (b) No: approve again each time.
2. **Mend `main-check` too?** The issue does not name it. (a) Yes, or the finished build cannot be merged. **Advice: a.** (b) On its own card.
3. **Let `loop-watch` reach you?** The issue does not ask for it. It failed to assign you on #564. (a) It may write to pull requests: more than assigning. **Advice: a.** (b) No: you hear nothing.
## What this cannot do
- **Stop a planner from pushing.** It looks first, but a push takes minutes. One in that gap is harmless if it only brings main in.
- **Bring back #564's finished build.** It was never pushed.
- **Save a rebased card.** It needs a new version.
- **Show it in the story** before the build is pushed.
## Your steps, after the build
1. **Decision 3:** in `.github/workflows/loop-watch.yml` change `pull-requests: read` to `write`. *Undo:* change it back.
2. **#564:** start an engineer with its record's link on #477, and a reviewer once the description names that record. Until then you may be told `no pull request`.

## For the engineer
```loop-build
engineer: settings
reviewer: settings
size: warn 220, block 320
first-line: Closes #569
files: tools/loop/in_place.py, tools/loop/start_watch.py, tools/loop/story.py, tools/loop/planner.md, tools/loop/loop-watch.yml, tools/main_check/cards.py, tools/main_check/change.py, tools/main_check/README.md, tests/test_card_569.py, tests/test_card_368.py, .clerk/state/569/
```
Size counts code, documents and task notes, never tests. My throwaway version changed 93 lines. In `tests/test_card_569.py` only the marks come off: delete each `@until_built` line and the line that defines `until_built`. One earlier test changes, as decision 3 widens what #368 promised: in `tests/test_card_368.py`, `test_n8_the_draft_that_tells_him_can_only_comment_and_assign` now expects `["issues", "pull-requests"]` as what the draft may write. With that, #368, #398, #418 and #527 pass on it. Names and structure are yours, but for words in code marks. Any other file: stop and ask.
### Which version was approved
- **Today** a review counts only if its `commit_id` is the commit that the push log shows at that time. The platform moves that id when a push brings main in, with no dismissal, so the two differ for good.
- **Now it counts too if they differ and all of this holds,** with H the log's commit at that time and C the review's: the log shows C, in any entry; C holds H; H and C each change only the card's own files (`work/<n>/`, `tests/test_card_<n>.py`) against the main that each holds; and those files are the same in both, by mode and content (no test covers the mode). That is what "only main came in" means, so no walk over the commits is needed. C must hold H because a branch that was rewritten is not one that a push only added to, and #527's tests hold a review of any other commit to `could not read:`.
- **The approved version is then H, never C.** The records name H, so `still`, `started` and the fingerprint agree again. A second approval of the same card is the same version, whose first commit is still H.
- **Why the log must show C:** it can be behind for a moment. If he approved C itself, H would be recorded, and the build would stop once the log caught up.
- **In every other case the answer stays as it is.** Another card, or a review of an older commit than the log's: `could not read:`. A C with other files is no plan, so nothing stands approved. A log that does not go back is never a yes, nor is an approval he took back.
- **An H that GitHub no longer has** counts as another card, not as a failed read, or `watch` could not tell him. Ask `compare/main...H` first, where a 404 says so, and `compare/H...C` only after that. Do not ask for its tree first: GitHub answers 422 there, which counts as a failed read. Any other commit that cannot be read, such as C itself, stays a failed read, as today.
- **The story** (`approved_plan`) names H as well. Before the build is pushed it takes another path, which stays as it is.
- **`main-check` finds the version itself,** from git, by the same rule but for the log showing C, as it records nothing. It imports nothing from the loop. It holds the build to the card at H and names H, or, after a second approval of the same card, that one's commit. Else `could not judge:`, as today.
- **`tools/main_check/README.md`** says of this case that `only a new approval helps`. That goes. In its place: a push that `only brings main in` changes nothing, and in any other case it is `could not judge:`, where a new approval helps if a start would then work. `docs/explanation/who-decides.md` speaks of the approval to merge, and stays right.
### What he is told
- **`watch` says nothing of the approval when only main came in.** Otherwise, where log and review differ, it assigns him on the pull request, once for each commit and each advice. The `approve again` note keeps its form, so what he was told already still counts.
- **`Approve again`, only if a start would then work:** the pull request is still exactly the card, by its files and first line (`is_card`), and no start record holds the fingerprint of the card at C. Then he presses `Ready for review` anew (a draft first), as the session that this button started has ended.
- **Else `Close this pull request`,** and approve `a new version` of the card in another one, never `Approve again`. That is so once the engineer took over the description, once a build is pushed, and after a rebase of the same card, whose start would be `already started`.
- This changes the words that #527's card gave `watch`. That card is a record: do not edit it. A changed card whose approval GitHub dismissed is not this case: `still` says `changed since the approval`, as today.
### `planner.md`
- For a card with `Start: when approved`, in one line: `Right before every push`, after all steps, look for an `engineer's record` on the issue for this card, then ask `still`. With a record the plan is over: push nothing, `not even main`, as the engineer brings that in. Else push only on `go on:`. It adds to the two older lines on `still` and replaces neither: today they cover the first push, each hand-over and the start of a round only. The planner of #477 pushed 16 minutes after its engineer started.
### Known, and how
Ran: `still` on PR #564's real records, on main (`could not read:`, twice) and on my version (`go on:`, twice); `watch` without `--post`, on main `would tell: approve again (PR #564)` and on mine `would tell: no pull request (#477)`; 24 planted faults, 23 caught, and one that changes no answer; that `compare` answers 404 for a commit GitHub lacks (the challenger), and a tree 422 (my fresh reader). Read: the review of 19:22:45 names `c46f1f6`, the log then shows `79caf4c`, and the timeline has no dismissal; `loop-watch`'s log says `gh failed: …/issues/564/assignees`, and its workflow has only `pull-requests: read`. That `write` mends it is my reading, not tried. `main-check` was not run on #564. No test shows that a session does what a file says. The loop's tests skip Windows; `main-check`'s run there.
