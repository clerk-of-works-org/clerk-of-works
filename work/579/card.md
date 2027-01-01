# Card for #579: where to keep secrets that a branch must not read
**Outcome.** Whoever sets Clerk up is told that an agent's branch can read a repository secret, where to keep it instead, and how to see that this holds.

Start: when merged
Merge: Ryan

| | Now | After |
| --- | --- | --- |
| The page on what Clerk protects | "a branch's job reads those it is given" | says it plainly, and links the steps |
| Steps on GitHub, and a try with a control | none | one short page |
| `clerk init --ci`, `clerk doctor` | silent | say that Clerk cannot see how secrets are stored, with the link |
| `CLERK_SSH_KEY` | "a repository secret" | also: every branch can read it, so what it may open |

## Must never happen
- **N1.** Clerk or a page calls a secret safe, or leaves out a known way that stays open.
- **N2.** The try uses a real secret, or prints a value.
- **N3.** A page sounds surer than what was tried or read.
- **N4.** `CLERK_SSH_KEY` is moved where branches get no key: the pipeline then installs another Clerk without a word.

## Decisions for Ryan
**Merging takes the advice, (a), in all.**
1. **Where does Clerk say it?** (a) **At each `clerk init --ci`, and always in `clerk doctor`.** Worse: `doctor` goes on saying it after you have done the steps, as Clerk cannot see that. (b) Only in `doctor`: many would learn it after the first branch.
2. **Who clicks through the steps, and when?** (a) **You, after the build, on a public test repository with a made-up secret. #579 stays open until then.** Worse: until then the page is public and says that nobody had done so. (b) You, before you merge the build: nothing untried goes out, and the build waits for you.
3. **GitLab and Azure DevOps?** (a) **The page names what each offers, marked `Not tried`.** Worse: it rests on what a web search quoted, so it can be wrong. (b) It says `not looked at`.

## What this cannot do
- **Stop a branch from reading a secret.** Only your settings on the code host can.
- **Help a private repository on GitHub's Free plan.** It has no such environments, so its secrets must stay out of GitHub.
- **Hold after a merge.** A workflow on `main` can use the secret.

## For the engineer
```loop-build
engineer: settings
reviewer: settings
size: warn 190, block 250
first-line: Refs #579
files: src/clerk_of_works/setup.py, docs/how-to/keep-secrets-from-branches.md, docs/how-to/index.md, docs/how-to/set-up-a-project.md, docs/how-to/work-on-a-restricted-network.md, docs/explanation/threat-model.md, docs/reference/commands.md, zensical.toml, changelog.d/579.added.md, tests/test_card_579.py, .clerk/state/579/
```
Size counts all but tests; my throwaway version changed 128 lines. In `tests/test_card_579.py` only the marks come off. No test of an earlier card changes. Another file, or an answer other than (a): stop and ask.
### What Clerk says
- **Both sentences word for word,** as `POINT` and `LINE` in the tests give them (N1). One constant for both, a `Gap`, so that they cannot differ.
- **`init` says it only with `--ci`,** as the last point under `Not protected yet:`, at each such run, for all three hosts. Without `--ci` it ends as today: #471 and #525 fix one point there. `--dry-run` names nothing.
- **`doctor` says it in every git repository, with or without a pipeline,** after the lines on the pipeline, and outside git says nothing. A branch can bring a workflow of its own, so having none helps nobody. `info`, never `ok` and never `fix`: Clerk cannot know. Its label names the danger: `a branch cannot read …` would read as a promise.
### The page, `docs/how-to/keep-secrets-from-branches.md`
- **The tests hold the whole page below its front matter, as `BODY`: copy it from there** (N1 to N4). *Why:* a reader of an earlier version turned each fixed phrase round with a sentence beside it, and every test passed. Front matter: this page's title, a `description`, and an `icon` as the others have.
- **If you find a fact on it wrong, stop and ask.** If the hosts' own documentation opens for you, read it first: the plans, GitLab and Azure DevOps rest on what a web search quoted.
- **Why these steps:** `Protected branches only` lets every branch in while none has a protection rule. The workflow is merged before the repository secret goes, or the job breaks. The old value is cancelled, as it may have been read. The try says nothing of the real secrets, so the page sends the reader to their names.
- **After Ryan's run (decision 2)** the sentence `Nobody had clicked through the steps` stays true, as it speaks of the day of writing. If the run shows a wrong step, a card of its own corrects it.
### The other pages
- **Word for word as the tests give them:** `ADDED` for four pages, `CHANGELOG`, and `MARK_LINE`, `ROW_END` and `ITEM` for `threat-model.md`. In `set-up-a-project.md` the sentence follows `or a failing check does not stop a merge.`; on the restricted network it ends step 3. `index.md` and `zensical.toml` list the page after the one on the required check.
- **`threat-model.md` is full:** 900 words, and #281 allows 900. #510 also fixes sentences there, such as `on 27 and 28 December 2026` and `Turn on the rules below.`: they stay. To make room my version took out `no release` and shortened the `description`, `How each statement is known`, and the sentence that links the page on the required check. Cut no limit.
### Known, and how
Ran on main `2161bfc`: what `init --ci` and `doctor` say today, the count of 900, and the throwaway version. Read: the three pipeline templates, which install the public Clerk when the key is empty. Relayed: the four results of the trial (#579), and the hosts' documentation as a web search quoted it. From general knowledge, not looked up: `workflow_run`, cloud roles, and the order of the steps. Not run: the workflow of the try on GitHub, only its shell line. Ways compared: do nothing (nobody is told); only a page (found by those who look); `init` and `doctor` as well (chosen); a check of Clerk's own (it cannot see the setting). No test shows that a step works on GitHub, or that a page is clear. The one that runs the shell line does not run on Windows.
