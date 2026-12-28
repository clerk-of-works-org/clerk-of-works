# Card for #369: code offers the next plan, and your merge starts it
**Outcome.** You keep one list of issues. Code opens the next request and keeps it mergeable. You paste nothing.

Start: when merged
Merge: Ryan

## Now, and after
| | Now | After |
| --- | --- | --- |
| What comes next | agreed in chat | a list on main that only your merge changes |
| The request | you paste a box | opened by itself, one at a time |
| Main moves | the request goes stale: all five open ones are | refreshed by itself |
| A plan stops | you paste again | its new request comes first, once none is open |

## Must never happen
- **N1.** Anything but the list decides the order. `test_n1_*`
- **N2.** An issue is passed over unsaid: the request names each, and why. `test_n2_*`
- **N3.** A second request or plan for work under way. `test_n3_*`
- **N4.** A stopped plan is forgotten, or what you closed comes back. `test_n4_*`
- **N5.** Offers pile up: one request, or two waiting cards, pause them. `test_n5_*`
- **N6.** A stale request waits for you to notice. `test_n6_*`
- **N7.** A plan starts for an issue taken off the list, or you are not told. `test_n7_*`
- **N8.** A limit holds back what you merged. `test_n8_*`

## Decisions for Ryan: merging takes the advice
1. **The first list?** (a) `179, 490, 491` (under way, so a stop is offered again), then the open requests by age: `477, 268, 487, 198, 498`. **Advice: a.** (b) Another order: request changes with the numbers.
2. **A fifth saved task?** (a) Yes: it runs when any pull request closes, and every 6 hours. You make it once. **Advice: a.** (b) One of the four also does it: they miss merged builds and cards you close. (c) A workflow: it needs write rights, and its pull requests may start no checks (not tried).
3. **A plan outside the list?** (a) It does not start, so a sudden idea takes two merges. **Advice: a.** (b) It starts anyway: taking an issue out then stops nothing.

## What this cannot do
- **Stop a build.** A card you merge builds, whatever the list says.
- **Bring back what you closed or ended.** Reopen it, or have an agent request it. What an agent closes comes back.
- **Notice at once.** It wakes when a pull request closes, or every 6 hours. A silent death shows after a week.
- **Tell you why nothing is offered,** unless an agent runs `start next`. An agent's comment can hold offers back.

## For the engineer
```loop-build
engineer: settings
reviewer: settings
size: warn 430, block 560
first-line: Closes #369
files: tools/loop/start.py, tools/loop/start_plan.py, tools/loop/start_next.py, tools/loop/start.toml, tools/loop/order.toml, tools/loop/launchers.md, tools/loop/settings.md, .gitignore, tests/test_loop_start.py, tests/test_card_452.py, tests/test_card_369.py, .clerk/state/369/
```
Size counts all but tests. My throwaway version, on main at `42af5a7`, changed 354 lines, and the challenger's 361. In `tests/test_card_369.py` only the marks come off, with the name `until_built`. One test of an earlier card changes, as `launchers.md` gets a third text: in `tests/test_card_452.py`, `Done 2: the texts to copy` expects 3, not 2. In `tests/test_loop_start.py` one line lists the command's forms: it becomes `{card,plan,request,next,still,watch,ask,answer}`. Any other file: stop and ask. Names and structure are yours, but for words in code marks here. Reuse `Desk`, `Request`, `is_over`, `under_way`, `counted_reviews`, `ask.waiting` and `story.Records`: GitHub is read only through them (#401), and no text names a product.
### The files on main
- **`tools/loop/order.toml`:** `order = [179, 490, 491, 477, 268, 487, 198, 498]` on one line, as below, and a table `[after]`, which ships empty. There `268 = [477]` would mean that #268 is offered only once #477 is closed as `completed`. It holds back offers only, never an open or merged request. Its head says what it does, and that only the owner's merge changes it. His merge of this card is his yes to the list, to the two keys below, and to nothing else there.

order = [179, 490, 491, 477, 268, 487, 198, 498]

- **Broken** is `could not read:` for `next`, `request` and a start: no TOML, no `order`, another key, a value that is no whole number above 0, an issue twice, an `[after]` for an issue not in `order`. An empty list is right, and starts nothing. **No file at all** means that no order is kept: `next` offers nothing, and a merged request starts as today. #418's tests and copies of the loop without the file rest on that. A file taken away later is `could not read:`, and none of this touches `still`. A failed read is never "no file": ask with `commits?sha=main&path=…`, whose empty list says so, as `_had_roles` does. A 404 would break #418's N6 test.
- **`start.toml`** gets `requests = 1` and `cards = 2`, each with its comment. Only `next` reads them; missing or below 1 is `could not read:`.
### `start next [--mine <pull>]`: reads only, and has no `--post`
- **Its first line** is `next: #<n>: <why>` (exit 0), `refresh: #<n>: <why, with the request's link>` (0), `nothing next: <why, with links>` (3) or `could not read:` (6). Then `- #<n>: <why>` for every other issue in the order, and a line for each open request that does not count. Only numbers, links and our own words: no title, no body.
- **The first that holds decides:** switched off: nothing. An open request is stale: refresh the first one in the order, before any limit. `requests` or more are open: nothing. `cards` or more wait: nothing. The first stopped issue in the order that is not passed over. The first free one. Nothing. Time counts too, as in #418: 6 hours, and a week.
- **Only the loop's own pull requests into main count,** of any age, by their exact first lines (252 pull requests are 3 reads). **An open request counts** only if its issue is open, in the order and has a text that `request` would accept, no lower-numbered open request asks for the same issue, and no build, waiting card or plan of it is under way (merged under 6 hours ago included). Only one that counts is refreshed or kept; any other is named as not needed. Else a double, refreshed and merged, would end the running plan.
- **Stale:** its head lacks main's newest commit (`behind_by` of `compare/main...<head's commit id>`), or its file is not what `text_of` makes now with the file's own count.
- **A card waits for him,** in the order or not, when it is open and has an unanswered `loop-question`, or its newest loop review says `ready` on any commit and he has not requested changes, nor the loop posted `LOOP STOPPED` on the issue, since. Never the label or `is_ready`: those go off whenever main moves, which is when this runs.
- **An issue is passed over,** in this order: not open; its request is open; a build is under way (an open `loop-report` for it that is no card, or an engineer's record); its card waits; its card merged after its newest request, or with no request; he closed its request or card, unmerged, after its newest merged request; `[after]`; its text is empty or `hidden`; its plan runs, or merged under 6 hours ago (`TRIES`) with no record; a card in work with no request. "He closed" is `closed_by` of the issue's record, which GitHub gives only on `issues/<n>`, never on a pull request, and means anyone but the loop's account, also when GitHub names nobody. **A closed request holds its issue only if it was closed after that plan ended** (its first stop, its card's closing, a week after its start, or 6 hours without one): earlier it was a double. A stop that starts `LOOP STOPPED: the owner chose to end` counts as closed by him if it is newer than a start record of the newest merged request; with no such record it means nothing. A newer request, open or merged, frees the issue again. A number that is no issue is passed over.
- **Stopped:** its newest merged request has a record that `is_over`, or none after 6 hours, or the loop closed its card.
- **`--mine <pull>`:** `keep: #<pull>` (0) if it is among the first `requests` open ones that count, by number; else `close: #<pull>: <why>` (4). Two sessions that opened one at the same moment then get opposite answers.
### Elsewhere
- **`Request.reasons_to_wait`** gains `not in the order`: by the order on main now, for a start of a request with no record yet (`records_here`), never in `still`. So taking an issue out neither ends a plan under way nor refuses its second role. `watch` then tells him with no change there. `start request` says `no request:` for such an issue, and writes no file.
- **`launchers.md`:** one more text to copy. It takes nothing from the event; unpacks main's tools and asks `project`, as the others do; runs `python3 -m tools.loop.start next`; ends unless it prints `` `next:` `` or `` `refresh:` ``, and never picks another issue. On `next:` it runs `request` on a new branch from main, does what that prints, and pastes all that `next` said below the description's first line. A minute later it runs `next --mine <its own pull request>`, and closes its own on `close:`. On `refresh:` it merges main into that branch, runs `request` again, commits the file if it changed, pushes (if that is refused, it takes no other route and opens no second request: it says so on that pull request, once, and ends), puts what `next` says now in place of the old reasons, and starts again at `next`, until that names a pull request it has refreshed already. An agent's pull request that changes only the order gets `loop:escalated`, as it has no brief: the guard is not touched here. **`settings.md`:** a row for `order.toml`, and the two keys.
### Known, and how
Ran, on 28 December: my version on the real records (14 seconds): #477 to be refreshed, #490 and #491 waiting, #447 held because he closed its card, #474; and 31 false beliefs, each caught. Read: main's rules drop his approval on a push and want the newest main; [Claude's page](https://code.claude.com/docs/en/routines) says one task may combine a schedule and events, and that events over an hourly cap are dropped. Relayed: that a workflow's pull request may start no checks. No older scheme of order is on main (searched), so none is marked. **Not shown: the push of a refresh, to a branch that another session opened. Nobody has tried it, and it may have to be allowed (#418's card says the same).** Nor a real event, and a session that follows the text. Tests that run `gh` skip Windows.
### Ryan's steps, after the build
1. **One more saved task,** any model, signed in as `ryxn-agent`, with the text from `launchers.md`: pull request closed, base `main`, merged or not; and a schedule, every 6 hours. *Undo:* switch it off.
2. **Try a refresh first:** let it run while a request is behind main. If its push is refused, it says so there: allow the task to push to such branches, or have an agent refresh it. Then look at the first request it opens: its checks run, and it names what it passed over.
