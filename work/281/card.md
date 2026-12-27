# Card for #281: say what Clerk protects, and what it does not
**Outcome.** One public page says what Clerk protects, whom it trusts and what it does not claim. The README and `SECURITY.md` promise no more than that page.

Start: when merged
Merge: Ryan

## Now, and after
- **Now:** no page says what is protected. The README starts "checks that agents cannot switch off", and `SECURITY.md` calls the commit hook and CI "the boundary".
- **After:** one page of at most 900 words. All three say that Clerk warns and shows, and that only the code host's rules stop a merge.
## What Clerk does not claim
**Merging approves this list,** word for word. 7 and 8 are my additions.
1. To hold an agent on its own machine
2. To stop data being sent out
3. To hold an administrator
4. To prove who wrote a line in a commit
5. To stop a deleted `.git`, or bring it back
6. To stop a merge by itself
7. To find every secret
8. To show that code is right, or that a person read it
## Must never happen
- **N1.** The page claims a protection that nobody has shown. `test_n1_*`
- **N2.** It tells how to use an open weakness. `test_n2_*`
- **N3.** Clerk is said to stop a merge by itself. `test_n3_*`
- **N4.** The README or `SECURITY.md` says more than the page. `test_n4_*`
## Decisions for Ryan
**Merging takes the advice.**
1. **Four more pages say that CI or the commit hook is the boundary or enforces, one of them a product principle.** (a) Correct those sentences too, which you did not ask for. **Advice: a,** or the site contradicts itself. (b) Leave them for later.
2. **The README will sound weaker. Is that fine?** (a) Yes: its first line says what Clerk does, and its limit. **Advice: a.** (b) Keep the first line and only add a link: it then still promises too much.
## What this cannot do
- **Find every boast, or a way round told in plain words.** The tests know today's sentences, some words and the marks. A page that breaks N1 to N4 in new words can pass them. Reading it is yours.
- **Keep "tried" true.** Tests hold only what is said of Clerk, not of GitHub.
- **Link to the page of #471,** which does not exist yet. Until then the link goes to that issue.
## For the engineer
```loop-build
engineer: settings
reviewer: settings
size: warn 170, block 240
first-line: Refs #281
files: docs/explanation/threat-model.md, docs/explanation/index.md, docs/explanation/how-it-works.md, docs/explanation/runtime-guards.md, docs/explanation/product-principles.md, docs/explanation/design-principles.md, README.md, SECURITY.md, zensical.toml, changelog.d/281.changed.md, tests/test_card_281.py, .clerk/state/281/
```
Size counts all but tests. My throwaway version changed 111 lines, 63 of them the page. In `tests/test_card_281.py` only the marks come off, with the name `until_built`. Any other file: stop and ask. Words are yours, but for those in code marks here. The issue stays open for its follow-ups, so never write "closes".
### The page, `docs/explanation/threat-model.md`
- **Title `What the clerk protects`,** front matter as its neighbours have, at most 900 words. It is for a project that adopts Clerk: nothing of this repository's own set-up (`main-check`, `tools/`, accounts, names).
- **Five headings, in this order:** `## What is protected`, `## Who is trusted`, `## What each layer is for`, `## What the clerk does not claim`, `## What you must set up`.
- **Every bullet and every table row under them ends in one mark,** `(tried)`, `(read)` or `(not tried)`, before a closing `|` if it is a row. Text outside bullets and tables only introduces them and claims nothing. Above the first heading stand the fixed sentence below, with no mark, as limit 6 carries it, and what the marks mean: tried is `Clerk from main on 27 December 2026, on Linux`, and not a release, as main holds more than 0.9.0.
- **The marks are fixed, and tested.** `(tried)`: the rows `Secrets`, `Files that govern the checks` and `Record of who did what`; the base branch's config under trust; limits 1, 2, 4 and 7. `(not tried)`: limit 8, and anything on GitLab or Azure DevOps. All else is `(read)`, limit 5 too, as nobody tried to bring a `.git` back. Reason: a mark that is too good is N1. Compare each `(tried)` with "Tried" below: no test reads what the sentence before it says.
- **What is protected:** `Main branch`, `Secrets`, `Files that govern the checks`, `Your machine`, `Record of who did what`, each a row that starts with those words and says what Clerk does and where that ends. The record is recorded, not protected: say so.
- **Who is trusted:** the accountable person and that person's account; the base branch's config; the code host and the CI service; `The base branch's config` starts its bullet; a package registry, for whether a package exists and for Clerk itself where CI installs it from there. **Who is not:** agents, all that they read, and a branch, with its own CI workflow file.
- **Layers:** agent hooks and the commit hook are early feedback; CI shows; only the code host's rules stop a merge. Clerk does refuse things on the machine (a commit, an edit), where it can be got round, and in CI its check fails. Say it so, and keep the README's true "Blocked" rows.
- **Not claimed:** eight bullets, each starting in bold with the words of the owner's list, in its order. Each then says the limit and what to do about it, and gives no command, file or setting that gets round a check (N2). To say: for 2, the agent tool's sandbox; for 5, push often; for 7, in these words, which name the limit and no recipe: `CI judges what a branch adds up to, so it may not name a key that is already taken out. A key that was ever committed stays in the history: treat it as leaked and change it. A comment that allows a secret is named, not refused: look for it in review.`
- **To set up:** `turn CI on`, as plain `clerk init` adds no pipeline (`clerk init --ci`); `an account of their own` for agents, which is no administrator and cannot approve; `merge rules` (a pull request, a person's approval, no force push or deletion); `code owner` review of the CI files and Clerk's config, because the job comes from the branch; a `required check`, with a link to the page of #471 if main has it, else to `https://github.com/clerk-of-works-org/clerk-of-works/issues/471`, and no steps of your own; `secrets` that a job run for a branch cannot read (the key that Clerk's template takes for a private copy can be read there, so it must be read-only and open nothing else). Put these words in the bullets.
### The other files
- **`On its own, the clerk warns and shows. It does not stop a merge.`** stands word for word in the page, the README above its first `##`, and `SECURITY.md`. The README and `SECURITY.md` link to the page.
- **Every sentence in `OLD` of the test goes or is corrected,** in the README, in `SECURITY.md` and in the three pages. Read the rest of the first two against the new page as well: the list holds what I found. A red line's level cannot be changed, but a person can take a file out of it by a list in the config, so "cannot be overridden" is false. What may stay: "CI and a required review are the boundary" in `runtime-guards.md`: a test of #446 reads it.
- In `SECURITY.md` the list of what counts as in scope stays word for word: a limit on the page does not make a report unwelcome.
- `tests/test_repo_hygiene.py` refuses a docs line that seems to tell an agent it can merge, and it reads line by line: "stops a merge" beside "agent" on one line of `how-it-works.md` failed it. Reword the line, never that test.
- `zensical.toml` and `docs/explanation/index.md` list the page after `how-it-works.md`.
### Tried (Clerk from main at `6b5e0a3`, Linux), held by `test_n1_what_the_page_calls_tried_is_so`
A key is refused at commit (the test asks `clerk check`, which the hook runs); with the hook skipped it goes in, and `check --base` fails on it. A key taken out by a later commit passes. A line with the allow comment passes, and is named. A branch that lists its own file as allowed in the config still fails `check --base`; the commit hook goes by the branch's own config, so never say this of the hook. A branch that edits its CI workflow passes, with a notice. A typed `Accountable-Human` line is kept and passes. The agent hook refuses its edit tool Clerk's config, and lets a shell command through that edits it, deletes `.git` or sends a file out.
### Read, not tried
GitHub takes the workflow of a pull request from its own branch, and code owners from the base. An administrator can change or pass the rules. Not here: a table of checks by language, the list of secret formats, the smaller claims of 21 December, and how the pre-commit framework is set up (#471).
