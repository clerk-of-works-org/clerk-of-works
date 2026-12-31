# Card for #598: a page that says what the binding and the loop protect
**Outcome.** One public page says what the binding (`main-check`) and the loop protect, whom they trust and what they do not claim. Every line says what holds it, and how that is known.

Start: when merged
Merge: Ryan

| | Now | After |
| --- | --- | --- |
| The binding's limits | in its README | on one page, with what holds each |
| The loop's limits | spread over several files | on the same page |
| "Only an instruction" | said here and there | said on each line that it is true of |

**What you will read there:** the merge rules and `main-check` hold what enters main. Between the roles almost nothing holds: they share one account, so only instructions tell them apart.

## Must never happen
- **N1.** The page says that something is protected when only an instruction, or nothing, holds it.
- **N2.** It tells how to use an open weakness.
- **N3.** It sounds surer than what was tried, or takes our settings for another project's.

## Decisions for Ryan
**Merging takes the advice, (a), in all.**
1. **Who attacks the page?** (a) **A fresh session on another model, which you start after the build, with only the page and the repository.** Worse: it is still a model, and not an outsider. (b) A person from outside: better, but #597 waits for them.
2. **Where does a newly found weakness go?** (a) **Nowhere on GitHub: the session says it to you there, and the pull request says only that something waits for you.** Worse: you must open that session. (b) A private report on GitHub: whether the agents' account can make one was not tried.
3. **Gaps with no issue: two,** an edited review and a file on no list. (a) **The page says `no issue yet`, and you have one issue raised for both.** Agents of the loop may raise none. (b) Leave them off the page: then it hides them.

## What this cannot do
- **Show that the page is complete,** or find a wrong fact, or a way round told in plain words. The tests know some words only. Reading it is yours, and the attacker's.
- **Close #598.** After the build: the attack (decision 1), then the issue for the two gaps, then close it. #597 waits for that.
- **Replace the tries of #364.** Until you have done them, those lines say `(read)`.

## For the engineer
```loop-build
engineer: settings
reviewer: settings
size: warn 130, block 190
first-line: Refs #598
files: docs/explanation/loop-threat-model.md, docs/explanation/index.md, zensical.toml, tests/test_card_598.py, .clerk/state/598/
```
Size counts all but tests; my throwaway version changed 91 lines. In `tests/test_card_598.py` only the marks come off: each `@until_built` line, and the line that defines `until_built`. The tests read the lists below from this card, and all run on Windows too. Any other file, or an answer other than (a): stop and ask. If you find a weakness that no public file here names: decision 2, and never on GitHub.
### The page, `docs/explanation/loop-threat-model.md`
- **Title** `What the binding and the loop protect`, front matter as `who-decides.md` has, at most 1700 words. It is listed after `who-decides.md` in `zensical.toml`, and in `index.md` under Contributing.
- **Before the first heading** stands this, exactly, and nothing else (N1, N3). Line ends are free:
> The binding is `main-check`, one required check that main's own copy makes. The loop is how agents plan, build and review here. This page says what holds each of them, and what does not. The limits stand in full in the README of [the binding](https://github.com/clerk-of-works-org/clerk-of-works/blob/main/tools/main_check/README.md) and of [the loop guard](https://github.com/clerk-of-works-org/clerk-of-works/blob/main/tools/loop_guard/README.md). Clerk itself has [a page of its own](threat-model.md). What holds a line is one of four: **a permission**, which is a rule or setting at the code host; **a check in code**; **only an instruction**, which an agent may fail to follow; or **nothing**. An instruction is not a control. A line held by a permission is true only where a person has made that setting. How a line is known is one of three: **(tried)**, it was seen on GitHub in this repository in December 2026, by the page's planner or by an earlier session that recorded it, and the line links to where; **(read)**, it stands in code, settings or documents, or only tests against an imitated GitHub show it; **(not tried)**, neither. Until the tries that [#364](https://github.com/clerk-of-works-org/clerk-of-works/issues/364) lists are done, take the binding's answers on another project as advice.
- **Six headings in this order:** `Who is trusted`, `What the binding holds`, `What the loop holds`, `What the owner could fail to see`, `What is not claimed`, `Gaps and their homes`. The first is a table `| Who or what | What rests on it | Known |`. The next three hold one table each, `| What | What happens, and where that ends | What holds it | Known |`, the fifth a numbered list, the sixth a table `| Gap | Home |`. A row or item starts with its words in bold. Nothing else stands under a heading, as it would carry no mark.
- **Every row in this order, with these words, holder and mark.** What follows the last `|` is the fact to say, in your words, **but for the part in bold, which stands in the row word for word** (not in bold). Drop no limit, add none, and add no promise. The words of `BOASTS` in the tests may stand in the title only. Say limits, never steps (N2): no command, no comment that hides a finding, no file to change, and no code marks but around the words in `CODE` in the tests. Each number is a link that starts `https://github.com/clerk-of-works-org/clerk-of-works/issues/`.
### `## What the binding holds`
- A branch changes the check | a permission | (read) | GitHub takes this workflow from main, and the app lets in only that file on main; **it uses main's code and settings**
- A change to the judge itself | a check in code | (tried) | **waits for the owner**, and names each file: Clerk's own code on #600, other files under the tools folder on #451
- Another check with the same name | a permission | (read) | the merge rule accepts it **from one app only**
- Somebody switches it off | a permission | (read) | only who may edit or bypass the merge rules; the agents' account may not bypass them, and **cannot see who may**
- The check never answers | a permission | (read) | **without an answer the merge waits**
- A job breaks off | a check in code | (tried) | never a pass; it may say `refused:` **though no test ran**, as on #451
- A setting is missing | a check in code | (read) | without a name, the app or a person no pass is given; without the list of what defines the checks, of the judge's code or of tests, **fewer files wait, and it can pass**; without the list of ordinary files more wait
- Which version judged | a check in code | (tried) | the summary's first line **names main's commit**, as on #600
- A push after the approval | a permission | (tried) | **the approval goes**, as on #361, #378 and #402
- An agent approves, or pushes to main | a permission | (read) | a code owner must approve, and the agents' account may not update main; **no refusal was looked for**
- The change's tests are honest | nothing | (read) | **the change's own code runs in them**, and each pass says so
### `## What the loop holds`
- What starts a plan or a build | only an instruction | (read) | code asks GitHub whether the owner merged or approved, but **only its text makes a session ask**, and obey
- What an agent reads | only an instruction | (read) | issues, comments and files are to be taken as information; **a planted text could still steer a session**
- Whose text the tools count | a check in code | (read) | **only the accounts in the guard's settings**; it cannot tell who used one
- What each role's account can do | a permission | (read) | all four roles and the interface **share one**: it writes branches, comments and reviews, and cannot merge into main
- One role taken for another | only an instruction | (read) | the account is the same, so **an engineer's session could post a review that counts**
- Which model did the work | only an instruction | (read) | **the session says it itself**
- A build keeps to its card | a check in code | (tried) | the files are compared with the card's list, as on #600, where all was in order; **no refusal was looked for**, and what is inside a file is not compared
- An agent's list of "never" | only an instruction | (read) | such as skipping hooks or stopping another's loop; **an agent may still do it**
- The reviewer's `ready` | only an instruction | (read) | advice: **no merge rule reads it**
### `## What the owner could fail to see`
- A push while the approval page is open | nothing | (read) | **it is not stopped**; look at the files that the check names before merging
- An edited review or description | nothing | (read) | the tools **read the text as it is now**
- A file that is on no list | nothing | (read) | **here it counts as ordinary**, by choice, unless its name is a usual one; another project's waits unless it chooses so
- A build that names the wrong card | nothing | (read) | it passes **if that card lists its files**; the owner sees its number and heading
- A session that never started | a check in code | (read) | a clocked run tells the owner on the issue, and **can be late**
### `## Who is trusted`, `## What is not claimed`, `## Gaps and their homes`
- Trusted, in this order, all `(read)`, each with its fact: `The owner's account`: **whoever can use it** can approve a plan and a merge; `Administrators`: they can change or go round the merge rules, and **nothing here holds them**; `The code host`: its records say who approved what and when, and **no copy is kept**; `Main's own code and settings`: they judge a change and the start of work, so **what is merged there judges the next one**; `Not trusted: a branch`: it can hold its own workflow, settings and tests, and **its other checks can be edited by it**; `Not trusted: what an agent reads`: it is information, and **may hold planted orders**; `Not trusted: an agent's word`: which model it is and what it says it ran are **its own claim**.
- Not claimed, in this order, each with its fact and no mark: `To hold an administrator`: whoever runs the repository **can change its rules**; `To show that the code is right`: the tests that ran **are the change's own**; `To show that the owner read the change`: the record shows **an approval, not what was read**; `To keep the roles independent`: **they share one account**; `To make an agent follow its instructions`: it **can be led astray by what it reads**; `To keep a secret from a branch`: a branch's workflow **can read a repository secret** before anything is merged; `To hold on another project before it is tried there`: **its settings and merge rules are its own**; `To know every way round`: the tries so far are few, and **somebody may find another**.
- Gaps: `Tries still to do, and a push while the approval page is open` #364; `Tests that a build can make pass` #360; `Tries that run on a schedule` #371; `Secrets that a branch can read` #579; `A session that starts late or not at all` #594; `Code hosts other than GitHub` #401; `All roles share one account` #316; `An edited review leaves no trace` and `A file on no list passes here`: `no issue yet`.
### Known, and how
Ran: the merge rules as GitHub gives them, the checks of #407, #451 and #600, the settings with a name or a list taken out, who merged the last 12 pull requests (the owner, each time), and 330 tests in seven files, which the pull request names. Relayed, from #364: #361, #378, #402, and the run of #451 with no test. Ways compared: do nothing (the limits stay spread); a section in each README (nobody sees both); one page (chosen: a third place that can go out of date, so one test fails when `ordinary`, `defining`, `judge` or `people` of `main_check`, or `trusted_authors` or `agent_authors` of the guard, no longer fits). No test shows that a sentence is true, clear or harmless.
