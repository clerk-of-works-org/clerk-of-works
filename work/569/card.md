# Card for #569: a push that only brings main in no longer stops an approved build
**Outcome.** You approve a card and its build starts. If a push then only brings main in, the build goes on, with no new approval.

Start: when merged
Merge: Ryan

It says `when merged` because the other way is what is broken here.
## Now, and after
| | Now | After |
| --- | --- | --- |
| Main is brought in after your approval | the build is stuck for good | it goes on |
| You approve the same card again | the build is ended | it goes on |
| `main-check` on that finished build | `could not judge:` | judges it by the card you read |
| The card itself changed in that push | stuck, and `Approve again` leaves out a step | stopped, and you are told what helps |

PR #564 is stuck this way today. A trial of this change answers `go on:` for both its records.
## Must never happen
- **N1.** Your approval counts for a card that differs from the one you read. `test_n1_*`
- **N2.** A commit counts as approved that the push log does not show at that time. `test_n2_*`
- **N3.** A push that changes the card, or adds anything but main, is let through. `test_n1_n3_*`
- **N4.** `main-check` lets such a build in. `test_n4_*`
## Decisions for Ryan
**Merging takes the advice.**
1. **May main come in after your yes?** (a) Yes, if the card's files are the same and nothing else came along. Main may hold code that you had not seen, as in every build today. **Advice: a.** (b) No: each such push needs your approval again.
2. **Mend `main-check` too?** The issue does not name it. (a) Yes, or the finished build cannot be merged. **Advice: a.** (b) On its own card.
3. **Let `loop-watch` reach you?** Its last three runs could not assign you on #564, so you were told nothing. (a) You change one word, below. **Advice: a.** (b) Leave it: you hear nothing when a push changes an approved card.
## What this cannot do
- **Stop a planner from pushing.** It is told to ask first, but a push takes minutes. One that lands in that gap is now harmless if it only brings main in.
- **Bring back #564's finished build.** It was never pushed.
## Your steps, after the build
1. **Decision 3:** in `.github/workflows/loop-watch.yml`, and its copy in `tools/loop/`, change `pull-requests: read` to `write`. *Undo:* change it back.
2. **#564:** start an engineer and a reviewer with the links of their records on #477.

## For the engineer
```loop-build
engineer: settings
reviewer: settings
size: warn 200, block 300
first-line: Closes #569
files: tools/loop/in_place.py, tools/loop/start_watch.py, tools/loop/story.py, tools/loop/planner.md, tools/main_check/cards.py, tools/main_check/change.py, tests/test_card_569.py, .clerk/state/569/
```
Size counts code, documents and task notes, never tests. My throwaway version changed 75 lines. In `tests/test_card_569.py` only the marks come off, with the name `until_built`. No earlier card's test changes: all of #364, #368, #398, #418 and #527 passed on it. Names and structure are yours, but for words in code marks. Any other file: stop and ask.
### Which version was approved
- **Today** a review counts only if its `commit_id` is the commit that the push log shows at that time. The platform moves that id when a push brings main in, with no dismissal, so the two differ for good.
- **Now it counts too if they differ and all of this holds,** with H the log's commit and C the review's: C holds H; H and C each change only the card's own files (`work/<n>/`, `tests/test_card_<n>.py`) against the main that each holds; and those files are the same in both, by mode and content. That is what "only main came in" means here, so no walk over the commits is needed.
- **The approved version is then H, never C.** The records name H, so `still`, `started` and the fingerprint agree again. A second approval of the same card is the same version, whose first commit is still H.
- **In every other case the answer stays as it is.** Another card, or a review that names an older commit than the log: `could not read:`. A C with other files is no plan, so nothing stands approved. A log that does not go back is never a yes. An H that GitHub no longer has counts as another card, not as a failed read, or `watch` could not tell him.
- **The story** (`approved_plan`) names H as well.
- **`main-check` finds the version itself,** by the same rule, from git. It imports nothing from the loop. It holds the build to the card at H, and its summary names H. Else `could not judge:`, as today.
### What he is told
- **`watch` says nothing when only main came in.**
- **When the card differs,** it still assigns him on the pull request, once for each commit. If the pull request holds only the card: `Approve again`, then `Ready for review`, pressed anew (as a draft first), because the sessions end on `could not read:`. I ran it: a new start then works, with older records there too.
- **If a build was pushed there,** no approval helps, as a start is then refused with `not only a card`. It says `Close this pull request`, and to approve the card in a new one, and never `Approve again`.
- This changes the words that #527's card gave `watch`. That card is a record: do not edit it.
### `planner.md`
- For a card with `Start: when approved` it says `Right before every push`, and to ask `still` then, after all steps, and to push only on `go on:`. With an engineer's record on the issue the plan is over: push nothing, not even main, as the engineer brings that in. Today it asks before the first push and each hand-over only. The planner of #477 pushed 16 minutes after its engineer started.
### Known, and how
Ran: `still` on PR #564's real records, on main (`could not read:`, twice) and on my version (`go on:`, twice); `watch` without `--post` (`would tell: approve again (PR #564)`); 17 planted faults, 16 caught, and one that changes no answer. Read: the review of 19:22:45 names `c46f1f6`, the log then shows `79caf4c`, and the timeline has no dismissal; `loop-watch`'s log says `gh failed: …/issues/564/assignees`, and its workflow has only `pull-requests: read`. That the word `write` mends it is my reading, not tried. `main-check` was not run on #564. No test shows that a session does what a file says. The loop's tests skip Windows; `main-check`'s run there.
