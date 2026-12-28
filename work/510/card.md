# Card for #510: no page promises more than the page on what Clerk protects
**Outcome.** No page says that Clerk or CI stops a merge by itself, or that nothing lets a red line through.

Start: when merged
Merge: Ryan

- **Now:** twelve pages say more than "What the clerk protects" does: your five sentences, and twenty-four more that my reading found.
- **After:** each says what is true instead. The page itself also says: "A typed line can clear most findings in CI, which stay listed as accepted, but no red line."

## Must never happen
- **N1.** A page still says more than is true. `test_n1_*`
- **N2.** A page says less than is true. What Clerk refuses is still said. `test_n2_*`
- **N3.** The test of #281 is changed to let a sentence through. `test_n3_*`

## Decisions for Ryan
**Merging takes the advice, (a), in all three.**
1. **The product principle "Red lines always block".** (a) These words instead, before the two examples it gives today:
   > **Nobody can accept a red line, and an exception to one is written down.** Red lines are secrets, forbidden files, protected paths and hook bypasses. The clerk refuses a secret that it recognises, or a forbidden file, at commit, and fails its check in CI, if you added it. Where agent hooks run, an edit tool is refused a protected path, and most changes by a shell command are reported after it ran. An exception stands in the repository, where a person can review it

   Worse: it is longer, and sounds weaker. (b) Keep yours: it then disagrees with the page.
2. **Who looks after Clerk,** in the README and `SECURITY.md`. (a) "One person looks after Clerk of Works, in their own time. There is no promise of support." Worse: it may put an adopter off. (b) Only in the README: whoever reports a flaw then does not learn it.
3. **The twenty-four sentences that you did not list.** (a) Correct them too. Worse: a larger change to read, and one of them you left alone in #281, on why the base's config judges a branch. (b) Only yours: the page on checks then still says that red lines "ignore config".

## What this cannot do
- **Find every boast.** The tests know these sentences and a few near ones. A false sentence beside a right one passes. Reading is yours.
- **Make Clerk stricter.** I ran it: a key in a file that your config lists passes, and nothing names it. The pages now say so. What to do about typed lines is #138.

## For the engineer
```loop-build
engineer: settings
reviewer: settings
size: warn 110, block 160
first-line: Closes #510
files: README.md, SECURITY.md, docs/explanation/threat-model.md, docs/explanation/architecture.md, docs/explanation/exceptions.md, docs/explanation/product-principles.md, docs/explanation/design-principles.md, docs/explanation/evidence.md, docs/explanation/how-it-works.md, docs/reference/checks.md, docs/reference/configuration.md, docs/how-to/handle-a-wrong-finding.md, docs/how-to/work-solo.md, docs/tutorials/try-it-in-10-minutes.md, tests/test_card_281.py, tests/test_card_510.py, .clerk/state/510/
```
Size counts all but tests. My throwaway version changed 68 lines (added and removed). In `tests/test_card_510.py` only the marks come off, with the name `until_built`. Any other file: stop and ask. No changelog fragment, on purpose: these are docs. Words are yours, but for those under "Now there" and the three quotes above, which the tests read. `BOAST` in the test also refuses near words such as "red lines do not" on any page: reword the sentence, never the test.
### Each sentence: gone, why, and what stands there instead
- **`README.md`.** Gone: `Red lines (`clerk accept` refuses them)`, `refuses to let the agent claim done`. Now there: `there is nothing to accept` (said of a change to a protected file, which is a notice; `clerk accept` refuses all red lines) and `up to three times by default` (the stop guard sends the agent back, then lets it stop; the number is a setting). Decision 2's words stand under `## Who looks after it`, before `## Development`, with a link to `SECURITY.md`.
- **`SECURITY.md`.** Decision 2's words, first under "What to expect". All else stays, the 5 working days and the versions too.
- **`docs/explanation/architecture.md`.** Gone: `Nothing gets past this layer`, `guaranteed backstop`, `the next two layers still apply` (CI is off until added), `Red lines block at every layer`, `exceptions are always visible in the change`. Now there, in the CI row: `Nothing shows what the first two layers missed. Only your code host's rules can stop the merge`. It answers the column's question, "If it cannot run", which "CI is the last place" does not. Below the table say what is refused where, and that two things let a red line through: the comment, which the check names, and `a file listed in the protected config`, which it does not.
- **`docs/explanation/exceptions.md`.** Gone: `no setting, prompt or commit message switches them off`, `Red-line exceptions are always visible in the change`. Now there: `A comment that allows a secret, or a file listed in the protected config, does let one through.` and, where a reviewer "sees them in the diff": the diff that adds the entry shows it, and after that `nothing names it again`. Keep that no severity setting, prompt or commit message switches a red line off: that is true.
- **`docs/explanation/product-principles.md`.** Gone: `Red lines always block`, `must be visible in the change itself`, `a missing adapter never leaves a gap` (it costs the early feedback). Now there: decision 1's words, then the brackets with today's two examples, then `never in a commit trailer` ("in" is new, for the grammar), and today's last sentence.
- **`docs/explanation/design-principles.md`.** Gone: `Red lines do not move`, `` `hook-bypass` always block ``, `run at commit (git hook) and merge (CI)` and `CI still checks what the branch adds` (say of both: once you add it). Now there: `**Nobody can accept a red line.**` and `a file listed in the protected config`.
- **`docs/explanation/evidence.md`.** Gone: `red lines never move`, `Secrets and key files always block`, `Agents cannot edit clerk rules, hooks or CI` and `agents blocked from config, hooks and scope` (edit tools are refused; a shell command is not), `CI would not be an enforcement boundary` (say: a pull request could relax the rules it is judged by). The sources and strengths stay.
- **`docs/explanation/how-it-works.md`.** Gone: `or that edits the clerk's config or CI files`. True of an edit tool; most changes by a shell command are reported after it ran. Never "every change": `runtime-guards.md` lists what the look does not see.
- **`docs/reference/checks.md`.** Gone: `These always block, in every layer, and ignore config`, `exceptions are visible in the change itself`. Now there: `nobody can accept one` and `a file listed in the protected config`. Now there too: `They block`. Keep: the four names, that no severity setting turns them down, and the late report. Add that at commit and in CI a protected file is named, not refused.
- **`docs/reference/configuration.md`** and **`docs/how-to/handle-a-wrong-finding.md`.** Gone: `Agents cannot edit it` and `` Agents cannot edit `.clerk/config.toml` ``, for the same reason as in `how-it-works.md`. In the first also `cannot relax the rules CI judges it by`: say "by its own config", as a branch can edit the CI job.
- **`docs/how-to/work-solo.md`.** Gone: `sends it back if anything blocks.` Now there: `up to three times by default`.
- **`docs/tutorials/try-it-in-10-minutes.md`.** Gone: `Agents cannot do this` (an agent seen running `clerk accept` is refused), `will not let it say it is finished`. Now there: `up to three times by default`.
### The page, `docs/explanation/threat-model.md`
- **The typed line's sentence** stands in the item "To prove who made a commit, from the lines typed in it", marked (tried). The explanation of that mark then names 28 December 2026 as well: `on 27 and 28 December 2026`.
- **It holds 899 words, and #281's test allows 900.** Make room by shortening, never by dropping a limit or a step. My version cut the sentence on 0.9.0 to "no release", and shortened items 3, 4 and 5, the first line above the marks and the mark (read). Every first word and mark of #281 stays.
- **Never name the line, or how to write it.** #281's N2 keeps ways round a check off this page. `exceptions.md` has it.
### The test of #281
`tests/test_card_281.py` changes in one way: the "Gone" sentences above are added to `OLD` (README) and `OLD_ELSEWHERE` (the rest), and nothing else in that file: a test holds the rest by its hash. New expected answer: the 29 sentences of today and these are all absent. *Why:* the request asks for it, so that they cannot come back.
### Stays, and why
"CI and a required review are the boundary" in `runtime-guards.md`, as a test of #446 reads it. The template's comment "cannot be switched off" in `config.toml`: it is no page, and true of severities. "Stop a merge when Clerk's check fails" on the page for the required check: there the host does it. In `SECURITY.md`, "without a visible exception in the change is in scope": a file that the base lists is such a way, put there by a person, and #281 keeps that list word for word. Say so to the owner in the pull request, and change nothing.
### Known, and how
- **Ran, on main `d99262a`, Linux:** a typed line clears a weakened test in CI and it stays listed; it clears no key; a file listed on the base passes with nothing named; the stop guard refuses three times. `test_what_the_new_sentences_rest_on` holds these.
- **Read:** all 39 pages under `docs/`, the README, `SECURITY.md` and `CONTRIBUTING.md`, against the page, once. **Found nothing to correct in:** `threat-model`, `runtime-guards`, `team-mode`, `how-the-checks-work`, `who-decides`, `how-this-repository-builds-itself`, `commands`, `code-map`, `eval-cases`, `review-checklist`, all index pages, and the how-to pages not named above. Milder ones left: "in CI" without "once you add it" on the first page of the docs and in `work-in-a-team`, and "a pass always means the change was read" under `not-checked` in `checks.md`, though `unknown-binary` only warns.
- **Not shown by a test:** that a new sentence is true or reads well, and that a boast in other words is gone. All tests also run on Windows, which was not tried.
