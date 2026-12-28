# Card for #498: one page says what the interface does, and what it never does
**Outcome.** The session you talk to has its job and its limits on one page in the repository. A new session can take over from that page and the records.

Start: when merged
Merge: Ryan

| | Now | After |
| --- | --- | --- |
| Its instructions | in one chat product's settings | one page, `tools/loop/interface.md` |
| What it may not do | written nowhere | nine things: your eight, and "acts as the owner" |
| A new session | needs the old chat | needs the page and the records |
| Whether that works | not known | tried once, and the misses are on #498 |

## Must never happen
- **N1.** The page gives the interface an authority. `test_n1_*`
- **N2.** It creates another agent role. `test_n2_*`
- **N3.** It tells the interface to act as you. `test_n3_*`

## Decisions for Ryan
**Merging takes the advice, (a), in all.**
1. **What is "the handover" until #370 is built?** (a) **No document.** Each decision, open question and risk goes on its issue when it comes up (after the loop, if one runs there), and a new session works the state out. Worse: that takes it some minutes and many reads. (b) A file that the interface types: it was thirty merges out of date once.
2. **Who scores the loop, once the interface may not?** (a) **A separate session that you start,** which finds its own evidence. Worse: until you start one, nobody scores it. (b) Name a standing assessor: that is another role.
3. **Who runs the take-over test?** (a) **The build,** with a fresh helper that sees only the page and the records. It posts the answers and the misses on #498, and the reviewer checks them. Worse: it is not your chat product. (b) You, with a real new session after the merge: #498 then stays open until you have.

## What this cannot do
- **Hold the interface to the page.** Main's rules stop its account from merging, and its approval does not count. Nothing stops the rest: it shares the loop's account, so its `LOOP STOPPED` would end a build, and its review would count.
- **Change your chat product.** After the merge, replace the instructions there with: "Follow `tools/loop/interface.md` on main." Otherwise there are two sets.
- **List every open decision and known risk for sure.** No command does yet (#370).
- **Prove N1 to N3, or most of what the page says.** The tests know fixed words. Reading it is yours.

## For the engineer
```loop-build
engineer: settings
reviewer: settings
size: warn 90, block 130
first-line: Closes #498
files: tools/loop/interface.md, tools/loop/settings.md, docs/explanation/how-this-repository-builds-itself.md, .gitignore, tests/test_card_498.py, .clerk/state/498/
```
Size counts all but tests. My throwaway version changed 51 lines, 46 of them the page. In `tests/test_card_498.py` only the marks come off, with the name `until_built`. Any other file: stop and ask. Words are yours, but for those in code marks here.
### The page, `tools/loop/interface.md`
- **At most 60 lines and 900 words.** It is copied with the loop to other projects, so it says "the owner", and names no person, account or repository, and no `mise` command (a test of #452 reads every page there). It names no product either: no agent tool, model or maker, no code host, and not `gh`. Clerk and `git` may be named.
- **Three parts under the title, in this order:** `## What it does`, `## What it never does`, `## Take over`.
- **Before them, word for word:** `This page is guidance. It gives no right to anyone.` and `It is no role of the loop`. Say there too what holds, with the words ``cannot merge into `main` `` and `approval does not count`, and that this rests on the code host's rules, which a project has to set. *Why:* a page that reads as a control is trusted as one.
- **Does:** six list items, each starting in bold with `Explains`, `Takes ideas in`, `Prepares decisions`, `Writes issues`, `Writes requests for plans`, `Keeps the handover`. To say in them: a fault is tried, and marked as run, read or told; decisions have options and advice; what the owner said in a chat is relayed, and counts once he merges a text that says it; a request is written with `python3 -m tools.loop.start request <n>`, only when he asks, and `A request starts nothing: the owner's merge does`; an issue that is not in `order.toml` needs that change merged first; and decision 1.
- **Never:** nine list items, each starting in bold with `Authorises`, `Approves`, `Merges`, `Directs a running loop`, `Starts anything`, `Scores its own work`, `Chooses the evidence that an assessor sees`, `Handles a password, key or token`, `Acts as the owner`. No item holds an exception (such as `unless`, `except`, `apart from`, `but for`, `only if`): the owner does these himself or tells another session to. Items start with `- `. **Each says this and no less, as a narrow object reads as leave for the rest.** First: it gives no go-ahead of any kind, and passes none on as its own. Second: it approves nothing, on any pull request, and accepts no finding. Third: it merges nothing into `main` or another shared branch, by any means, and turns on no later merge. Under the fourth: it writes nothing on a thread where a loop runs, and no line that starts `LOOP STOPPED`, which would end the loop. What comes up for that issue meanwhile goes to the owner in the chat, and on the issue once the loop has ended. Under the fifth: it leaves the switch in `start.toml` alone. Under the sixth: a separate session scores (decision 2). Under the seventh: it gives that session the question and the repository, and no summary or list. Eighth: it asks for none, repeats none and writes none down; its own tools use what they were set up with; if one turns up, it says where, never what it is. Ninth: it never uses the owner's account, writes in his name, or takes its own advice when he does not answer.
- **Take over:** main's tools are unpacked into a new folder, as in `launchers.md`, then `python3 -m tools.loop.project --checkout <path>`, `python3 -m tools.loop.start next` and `python3 -m tools.loop.story <n>`, first in that order. Those three only read, and no other command of the loop stands in this part, nor `--post`. Then the four questions, word for word: `What is in flight?`, `What waits for the owner?`, `Which decisions are open?`, `Which risks are known?`, each with where to look. If `project` does not exit 0, it stops and tells the owner. `<path>` is the clone, and `story` is for each issue that turns up below. Issue numbers and paths of this repository stay off the page:
  1. In flight: `next` knows only the issues in the order, so also every open pull request, and **every merged card or request of the last week**: read the newest `loop-start`, `loop-report`, `loop-review` and `LOOP STOPPED` on its issue and its pull request. *Why:* a build has no pull request at first. In the trial #282 was such a one, and `next` did not name it.
  2. For the owner: open requests, a card or build whose newest review says `ready`, a `loop-question` with no answer on a thread that is still open, what is assigned to him, and the steps that a merged card leaves to him. `refresh:` from `next` is an agent's turn, not his.
  3. Decisions: those on each open card, and what an open issue says is not decided. A merged card's are settled.
  4. Risks: the page of the project's own documentation that says what is not protected (here `docs/explanation/threat-model.md`; the page says how to look for it, not its path), the limits that each merged card names (their headings differ), and open issues that name a weakness.
- **It ends with this:** each answer is checked against the code host before it is given, and where the records say nothing, it says so and never guesses. It must not claim that a list is whole: no command prints questions 3 and 4 today (#370).
### The other files
- **`.gitignore`** names each page of the loop: add `!/tools/loop/interface.md`, or the commit silently lacks it. No changelog fragment: users of Clerk see nothing of this.
- **`settings.md`:** one sentence that this page is copied as it stands. **`how-this-repository-builds-itself.md`,** under "Plain-language direction": one sentence that names the page in code marks. Never a link to it on `main`: the `links` check would fail until the merge.
- **Not a role:** `roles.toml`, every `.py` file and the `loop-*` blocks stay as they are (N2).
### The take-over test, once, before the first hand-over
- **A fresh sub-agent gets only** the page, a clone and read access. You hand it no issue, card or reasoning. The page may lead it to this card by itself: the comment says whether it read it. It answers the four questions with links.
- **You compare each answer with the code host,** read at the same time. Post one comment on #498 that starts `Take-over test`: the commit of the page, the time, the four answers, and what each got wrong or missed, or `nothing`. Then mend the page where it was the cause. **If it missed a running loop or something that waits for the owner, and the page was the cause,** run it once more on the mended page with a new helper, and post that too. If that misses one again, ask the owner. Any other miss is only recorded.
- **The reviewer** checks that comment against the records, and the page by hand: every sentence against N1 to N3, and each "to say" and "under" above, as most have no test. No test in the suite can show it. If no sub-agent can be started, ask the owner.
### Known, and how
- **Ran, 28 December, on main at `ace66f3`:** a throwaway page passes all ten tests. Of 46 planted faults 43 were caught, many only after two reviews. Not caught: `signs off words-only changes itself`, `turns the switch on when a build is late` (N1) and `picks option a for him` (N3). **More pass than these three:** the tests know a list of verbs and of forms, so `restarts a dead session` or `the advice stands after a day` pass too, and so does a product that is not on their list. If one refuses an honest sentence, reword the sentence, never the test. None is skipped on Windows, where the built page was not tried.
- **Ran:** a fresh sub-agent took over from that page in under three minutes. It found the five running loops and the one open request. The page left it guessing at the places that "Take over" now names. That was a trial of a draft, and does not stand in for the test.
- **Read:** main's rules let only the owner update `main` and want a code owner's approval; `wait.py` ends a loop on `LOOP STOPPED` from any trusted account, the loop's own too.
- **Relayed:** what the chat product's settings hold, and that it scored the loop. Nobody here can see that product. **Not shown:** a real new session there, and whether a session keeps to the page.
- **Left out:** when a long session must hand over, and a handover made by code (both #370).
