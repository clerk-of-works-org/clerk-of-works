# Card for #438: a card with two lists that look the same is refused
**Outcome.** A card says once which files its build may change. If it says so twice, `main-check` uses neither, waits for you and shows both.

Start: when merged
Merge: Ryan
## Now and after
GitHub does not show a block's name. **So two blocks with a `files:` line look the same to you, whatever their names.**

| A card with its list, and also | Now | After |
| --- | --- | --- |
| a block with a space before its name | One counts, in silence | Refused |
| a block with a list and any other name, or none | One counts, in silence | Refused |
| a line in the text that starts `files:` | One counts, in silence | Refused |
| two blocks named exactly alike | Refused, not where | Refused, and where |

- **On a build** the title says `no card to compare with (#90's list cannot be used)`, and it waits.
- **On a card you are about to merge** it says `whose list cannot be used`, and does not wait, as you decided for #398.
- **Both** show each list with its line number, as in GitHub's Code view.

The check of cards is still off. Nothing changes until you turn it on.
## Must never happen
- **N1.** A card with two lists that look the same is judged by either.
- **N2.** It is refused, and you cannot find the second list.
- **N3.** A card that can be used today no longer can.
## Decisions for Ryan
1. **What counts as a second list?** (a) Any line that starts with `files:`, in any letter case, with any symbols around the word. An honest `## Files:` heading or code sample is refused too, until reworded. **Advice: a.** (b) Only a block whose name is nearly the same. Another name still fools you.
2. **The loop's start command reads cards by its own code,** and still starts a build from some of these. (a) A follow-up, once #374's build, which is changing that file, is merged. Until then such a build runs, and waits for you only once the check is on. **Advice: a.** (b) In this build, which then waits for #374.

**Merging takes the advice in both.**
## What this cannot do
- **See a second list written another way:** a heading without a colon, `files:` in the middle of a line, a letter or colon that only looks the same, or what GitHub shows as something else, such as `files&#58;`, `:file_folder: files:`, `f**il**es:` or `[files](x):`.

## For the engineer
```loop-build
engineer: anthropic/claude-opus-5-6
reviewer: anthropic/claude-fable-5-2
size: warn 60, block 90
first-line: Closes #438
files: tools/main_check/cards.py, tools/main_check/README.md, tests/test_main_check.py, tests/test_card_438.py, .clerk/state/438/
```
Size counts source and documents, never tests. In `tests/test_card_438.py` only the marks come off. Any other file: stop and ask. Import nothing from `tools/loop/` or `tools/loop_guard/`. Structure is yours; list anything this card does not say.
### The rule
It adds one reason to point 4 of the rule in `work/398/card.md`. It replaces "Inside any other fence nothing counts" for list lines only; all else there stays.
- **A list line** is a line that, after any marks, holds `files` in any letter case, then any marks, then `:`. Marks are characters that are no letter and no digit (`_` is a mark), numbers of a list, such as `1.` or `2)`, and a ticked box, `[x]` or `[X]`. Lines end as in `listed`: `\r\n` is `\n`, and nothing else ends one. *Why:* the block's name is not shown, so what a line says is all that a reader has. One rule on the line needs no list of names.
- **With the named block and more than one list line on the whole card, `cannot be used`.** Count every line: in the block, in any other fence, and in the text. The one that counts today is among them.
- **Without the named block, the answers stay as today:** `has no list`, or `cannot be used` for a line that starts with exactly `files:` outside a fence. Two tests on main hold this. So a build may say `has no list` of a card with two list lines, and shows neither: it waits all the same. A planning pull request with such a card says `cannot be used`, as today, and does show them.
- **The titles do not change,** since #398's tests read them. No test of #398, and none in `tests/test_main_check.py`, changes its answer; add your own there.
- **The summary,** whenever the answer is `cannot be used` and the card has more than one list line: one line for each, in order, ``- a list of card #<n>, at line <number>: `<the line>` ``. Lines count from 1, and the text goes through `quoted`. On a build they follow the line that starts `No list of files`; on a planning pull request they are its only lines. With one list line or none, nothing is added. If they pass the length a check can hold, it is `could not judge:` in today's words, as for any lines.
- **Known limits, to leave:** a lone `\r` before a second list hides it from the count, but the card is refused anyway. A planning pull request that repairs such a card says `whose list grew` and names every entry, since main's list could not be used: Ryan then sees the whole list.
- **It must stay quick** on one line of 200,000 marks or digits, as `test_a_card_that_could_hide_its_list_is_found_in_a_moment` asks of the rest. Its cards have no named block, so add a case with one. `listed` is at lint's limit of branches, so a plain extra `if` there fails.
### The README
In "A build and its card", take out the bullet on a second list whose block has a space, and put what "What this cannot do" says above in its place. Where it explains `block`, say that a card has one list line, that a second one anywhere makes the list unusable, and that the summary shows each, with the fixed words `a list of card #`, and that GitHub's Code view has the line numbers. Name this card beside `work/398/card.md` in the README's first part and at the top of `cards.py`. The one in `rule.py` stays.
### Known, and how
- **My trial version:** 37 changed lines of source and README. It passes these tests, #398's and `tests/test_main_check.py` (ran).
- **The 14 cards on main that can be used** each hold one list line, and stay usable in my trial (ran).
- **GitHub's own page of `work/398/card.md`** holds the block's name only in an attribute that nobody sees (ran).
- **`tools/loop/start.py`** (ran, on `e41b55b`): it refuses a second block with a space or tab before its name, and takes the first in silence if the other is in capitals, has a word after it or has another name. A follow-up should use this same rule.
- **Other ways, each worse:** to compare names without spaces and capitals leaves `text` and no name; to list the names grows for ever; to do nothing goes against Ryan's decision of 25 December.
- **Tests:** all run on Windows. Two are controls that pass today and carry no mark: `test_n3_*`. No test shows the length limit or the speed.
