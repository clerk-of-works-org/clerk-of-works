# Card for #281: say what Clerk protects, and what it does not
**Outcome.** One public page says what Clerk protects, whom it trusts and what it does not claim. The README and `SECURITY.md` promise no more than that page.

Start: when merged
Merge: Ryan

## Now, and after
- **Now:** no page says what is protected. The README starts "checks that agents cannot switch off", and `SECURITY.md` calls the commit hook and CI "the boundary".
- **After:** one page of at most 900 words. All three say that Clerk warns and shows, and that only the code host's rules stop a merge.
## What Clerk does not claim
**Merging approves this list,** word for word. 6, 7 and 8 are my additions.
1. To hold an agent on its own machine
2. To stop data being sent out
3. To hold an administrator
4. To prove who made a commit, from the lines typed in it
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
1. **Four more pages say that CI or the commit hook is the boundary or enforces, one of them a product principle.** (a) Correct those sentences too, which you did not ask for. **Advice: a,** or the pages disagree. The tutorial's "every commit is checked" stays for later in both. (b) Leave them all for later.
2. **The README will sound weaker. Is that fine?** (a) Yes: near its top stands "On its own, the clerk warns and shows. It does not stop a merge." **Advice: a.** (b) Keep the first lines and only add a link: they then still promise too much.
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
Size counts all but tests. My throwaway version changed 112 lines, 58 of them the page. In `tests/test_card_281.py` only the marks come off, with the name `until_built`. Any other file: stop and ask. Words are yours, but for those in code marks here. The issue stays open for its follow-ups, so never write "closes".
### The page, `docs/explanation/threat-model.md`
- **Title `What the clerk protects`,** front matter as its neighbours have, at most 900 words. It is for a project that adopts Clerk: nothing of this repository's own set-up (`main-check`, `tools/`, accounts, names).
- **Five headings, in this order:** `## What is protected`, `## Who is trusted`, `## What each layer is for`, `## What the clerk does not claim`, `## What you must set up`.
- **Every bullet and every table row under them ends in one mark,** `(tried)`, `(read)` or `(not tried)`, before a closing `|` if it is a row. Under a heading stands nothing but its bullets or its one table, as other text would carry no mark. Above the first heading stand the fixed sentence below, with no mark, as limit 6 carries it, and what the marks mean: tried is `Clerk from main on 27 December 2026, on Linux`, and not a release, as main holds more than 0.9.0.
- **What the marks mean.** `(tried)`: it is in "Tried" below. `(read)`: it stands in this repository's docs or code, and nobody ran it. `(not tried)`: neither, so also advice about a code host that no doc of ours gives. This session could not reach GitHub's own documentation.
- **First words and marks are fixed, and tested:** each item starts in bold with the words here, in this order, with no other item between. Reason: a mark that is too good is N1. Compare what each `(tried)` item says with "Tried" below: no test does.
  - Protected, as rows: `Main branch` (read), `Secrets` (tried), `Files that govern the checks` (tried), `Your machine` (read), `Record of who did what` (tried: it is recorded, not protected, as its lines can be typed). Each says what Clerk does and where that ends.
  - Trusted: `The accountable person` (read), with that person's account; `The base branch's config` (tried); `The code host and the CI service` (read); `A package registry` (read), for whether a package exists and for Clerk itself where CI installs it from there. Then `Not trusted: agents` (read), `Not trusted: what agents read` (read), `Not trusted: a branch` (read), with its own CI workflow file.
  - Layers: `Agent hooks` (read) and `Commit hook` (read) are early feedback; `CI` (read) shows; `Your code host's rules` (read) alone stop a merge. Clerk does refuse things on the machine, where it can be got round, and in CI its check fails: say it so.
  - Not claimed: the owner's eight, in his words. 1, 2, 4 and 7 (tried), 3, 5 and 6 (read), 8 (not tried).
  - To set up: `Turn CI on` (read), as plain `clerk init` adds no pipeline and `clerk init --ci` does; `Give agents an account of their own` (not tried), no administrator, and not one that approves; `Turn on merge rules` (read): a pull request, a person's approval, no force push or deletion; `Ask for code owner review` (read) of the CI files and Clerk's config, because the job comes from the branch; `Make the clerk a required check` (not tried), with a link to `../how-to/make-the-check-required.md`, the page of #471, if main has it, else to `https://github.com/clerk-of-works-org/clerk-of-works/issues/471`: say that without it a failing check is only a report, and leave the clicks to that page; `Keep secrets away from branch jobs` (not tried): the key that Clerk's template takes for a private copy can be read there, so it must be read-only and open nothing else.
- GitLab and Azure DevOps are not named, as nobody tried them.
- **Each limit says the limit first, then what to do,** in a sentence or two. The only code marks on the page are `clerk init`, `clerk init --ci` and `.git`: it gives no command, file or setting that gets round a check (N2). To say: for 2, the agent tool's sandbox; for 5, push often; for 7, in these words: `CI judges what a branch adds up to, so it may not name a key that is already taken out. A key that was ever committed stays in the history: treat it as leaked and change it. A comment that allows a secret is named, not refused: look for it in review.`
### The other files
- **`On its own, the clerk warns and shows. It does not stop a merge.`** stands word for word in the page, the README above its first `##`, and `SECURITY.md`. The README and `SECURITY.md` link to the page.
- **Every sentence in `OLD` and `OLD_ELSEWHERE` of the test goes or is corrected.** Why, for the eighteen of the README, and what is true instead:
  - *Agents cannot switch off, talk past, reach or skip it; the hooks and CI enforce:* hooks can be got round on the machine, and the CI job comes from the branch. True: the same answer whatever the agent says, CI looks again at what the branch adds, and the code host's rules enforce.
  - *Red lines never bend, cannot be overridden, block but for one exception; no setting can (six sentences):* the allow comment and the two allow lists let a secret or a file through, and a changed protected file is only named at commit and in CI. True: nobody can accept a red line with `clerk accept`, and a branch cannot relax one for CI in its own config.
  - *A trail of who changed and approved what:* typed lines prove nothing. True: a record of what was found and accepted.
  - *Agents cannot accept; one that tries is refused:* true only of an agent that runs the `clerk` command where it can be seen.
  - *The hooks and CI do the rest; it runs in CI:* CI is off until `clerk init --ci`.
  - *Every check also runs before each commit and in CI:* some run in the agent only, such as the scope fence, and the security scan not at commit. True: what a change adds is checked at both.
- The table's other "Blocked" rows stay: I ran those on a secret, a `.env` file and the edit tool, and read the rest. The row on size is one of the smaller claims of 21 December: leave it. `SECURITY.md` and the other pages go wrong for the first reason. Read the rest of the README and `SECURITY.md` against the page as well.
- **What stays, and why:** "CI and a required review are the boundary" in `runtime-guards.md`, as a test of #446 reads it, and that page's heading, which says what hooks are not; `evidence.md`, which gives a reason for the base's config; the tutorial, which says in three places that every commit is checked, for a follow-up.
- In `SECURITY.md` the list of what counts as in scope stays word for word: a limit on the page does not make a report unwelcome.
- `tests/test_repo_hygiene.py` refuses a docs line that seems to tell an agent it can merge, and it reads line by line: "stops a merge" beside "agent" on one line of `how-it-works.md` failed it. Reword the line, never that test.
- The build of #471 changes `runtime-guards.md` and `zensical.toml` too. If it is on main first, keep its sentences on a deleted `.git`: they agree with limit 5.
- `zensical.toml` and `docs/explanation/index.md` list the page after `how-it-works.md`.
### Tried (Clerk from main at `6b5e0a3`, Linux), held by `test_n1_what_the_page_calls_tried_is_so`
A key is refused at commit (the test asks `clerk check`, which the hook runs); with the hook skipped it goes in, and `check --base` fails on it. A key taken out by a later commit passes. A line with the allow comment passes, and is named. A branch that lists its own file as allowed in the config still fails `check --base`; the commit hook goes by the branch's own config, so never say this of the hook. A branch that edits its CI workflow passes, with a notice. A typed `Accountable-Human` line is kept and passes. The agent hook refuses its edit tool Clerk's config, and lets a shell command through that edits it, deletes `.git` or sends a file out.
CI runs these tests on Windows too. `test_docs_links` sees only files that git tracks, so stage the new page first.
### Not here
A table of checks by language, the list of secret formats, the smaller claims of 21 December, and how the pre-commit framework is set up (#471).
