# Main check

One check on every pull request into main, `main-check`, that the pull request cannot alter or imitate. Main's own workflow makes it and a GitHub App of its own reports it. It never approves, merges or edits anything. The first card, `git show 51f30a4:work/364/card.md`, holds the rule and its order. The second, `work/364/card.md`, adds the comments that can hide a finding, `work/398/card.md` what is said of a build and its card, and `work/438/card.md` that a card with two lists is refused.

**It does nothing until a person does the set-up below.**

`config.toml` holds every name: the check, the app, who decides, which files need a person. `rule.py` is the rule, in the first card's order; `change.py` asks git, `github.py` asks GitHub and `cards.py` reads a card. `suite.py` runs the change's tests and `files.py` lists files by their kind. `main-check.yml` is a draft workflow, which a person copies to `.github/workflows/`, and `setup/action.yml` is what it installs.

## What it says

| First line | Exit | GitHub shows | When |
| --- | --- | --- | --- |
| `passes:` | 0 | success | Both jobs passed, and nothing needs a person or a person has decided. |
| `refused:` | 3 | failure | A job failed. An approval does not change that. |
| `waiting for a person:` | 4 | action required | The change touches what defines the checks, Clerk's code, an existing test or a file on no list, claims an accepted finding, has a comment that can hide a finding, or its card needs you (below). |
| `could not judge:` | 6 | failure | A job did not run to its end, something could not be read, main is not in the branch, or there are too many files or lines to name in one check. |
| `nothing posted:` | 0 | nothing | No check was due. |

Nothing reported at all blocks the merge too, once the check is required: GitHub says "Expected".

**Which checker judged** is the first line of each check's summary: `Judged by main at <commit>`. That commit of main holds the code, the settings and the pinned tools that gave the answer.

**To decide,** approve the pull request after the check has asked. An approval from before that does not count: approve again. On your own pull request, choose Actions, `main-check`, Run workflow, paste its newest commit's full id and tick the box. If a listed person has asked for changes, an approval counts only once that is withdrawn or replaced. A tick counts all the same.

**A new CI run on the same commit forgets a tick or an approval,** since a full run reads neither. It fails safe: tick or approve again.

## On another project

**Until the attack tests of #364 have run, take the answers on another project as advice.** Copy `tools/main_check/` and write two files on main: `config.toml` and `setup/action.yml`. Only a person changes them. The check reads main's copy, never the pull request's.

| Setting | What to write | Left out or empty |
| --- | --- | --- |
| `check`, `app`, `branch`, `people` | The check's name, its app's number, the main branch, who decides | `could not judge:`, and nothing is posted |
| `reads`, `runs` | The draft's jobs: `main-clerk`, `main-tests` | The same |
| `defining` | What says which checks run and how: pipelines, tool settings, locked versions | Only the usual names wait as this kind |
| `judge` | The file that says which Clerk is installed. Here it is Clerk's own source | Nothing waits as the judge |
| `tests` | Your test folders. An edit or a deletion waits, a new test does not | Only the usual names wait as this kind, and a new test waits if it is on no other list |
| `claims` | Commit lines that clear a finding | Only `Clerk-Accepted` |
| `ordinary` | What needs no person | **Every file on no other list waits** |

- **Usual names always count,** whatever you list: `KNOWN` in `settings.py` holds them, such as `.github/**`, `package.json` and `CODEOWNERS`. No list can take one off, `ordinary` included.
- **A file on no list waits,** as `files on no list`. A usual test name, such as `test_a.py`, makes an edit wait and puts the file on no list.
- **`ordinary = ["**"]` switches that off,** as here: a file that nobody thought of then passes unseen.

**See what your lists say,** before you trust them. This names every file on main by its kind, those on no list first:

```sh
python3 -m tools.main_check.files --settings tools/main_check/config.toml --checkout .
```

It cannot tell that a list is right. Ask of each `ordinary` file: could a change here alter what a check does?

**How the tests run** is the table `[suite]`. Without it `main-tests` fails.

| Setting | What to write |
| --- | --- |
| `prepare` | A list of commands that run first, in main's folder, such as one that puts the change's package in place of main's. May be left out |
| `tests` | The one command that runs the change's tests, in the change's folder |
| `count` | A pattern with exactly one group: the number of tests that ran. The last match in the output of `tests` counts |

`{main}` and `{change}` stand for the two folders. No shell reads a command, so `&&` and `$NAME` do nothing. It passes only if every command ends well and the count is above 0. **If your runner counts skipped tests apart, `count` must leave them out.** `tools/run_tests.py` here does not, so a run of only skipped tests passes. The command must stop what it starts: a server left running holds the job until its time limit.

**`setup/action.yml` installs what main pins.** It must:

- leave main's Clerk, and the scanner, in `.venv/bin` of main's folder;
- install Clerk by an exact version or commit. From a branch, the `Judged by` line does not say which Clerk it was;
- leave a `python3` that is 3.11 or newer;
- name `shell: bash` on each `run`, or GitHub refuses the file.

**The draft starts from two workflows, by name, which no setting can change.** The checks of pull requests must be a workflow named `ci`, which runs on `pull_request`. A second, named `loop-guard`, must run on `pull_request_review`, or an approval never turns the check green. Without the loop, this one is enough, as `.github/workflows/loop-guard.yml`:

```yaml
name: loop-guard
on:
  pull_request_review:
    types: [submitted, edited, dismissed]
permissions: {}
jobs:
  reviewed:
    runs-on: ubuntu-latest
    steps:
      - run: echo "main-check looks again"
```

## Comments that can hide a finding

Two comments switch off a security finding: the scanner's `nosemgrep` (`nosem` is enough, in any letter case) and Clerk's own secret-allow comment. The check waits, and names the file and the comment's line, for:

- **a new or changed line that holds one,** even if it hides nothing, in a document, or only moved with its file;
- **a new or changed line right under the scanner's comment,** old or new, unless a letter or digit comes before that comment. The scanner obeys it there too.

Taking one out does not wait. Nor does other work in its file, unless the file holds a NUL byte: Clerk looks for secrets in all of such a file, so its own comment there always counts. A last line with no line end counts as changed when a line is added after it, as git has it.

**Not covered.** These are gaps in Clerk's own checks. `main-check` may say `passes:` and name nothing:

- A flaw where the change edits any line but its first.
- What the scan skips: a file only renamed, `.txt`, `.pyw`, UTF-16, a file with no extension, old Mac line ends, and flaws no rule describes.
- What only warns: a rule below ERROR, a line the scanner cannot read, a file it gives up on.
- A secret that looks like a sample, with `test` or `example` in it.
- Clerk's `swallowed-error` rule and a few like it accept a comment that gives a reason. That is by design.

## A build and its card

Only for a project with cards, and off until `config.toml` has a table `[cards]`. A card is an approved plan, and its list names the files its build may change. The check compares each agent's pull request with the card it names, as main has it. The title then starts with this:

| Words | Meaning | Waits |
| --- | --- | --- |
| `card #368 names every file` | It kept to its card | No |
| `OUTSIDE CARD #368 (2 files)` | The summary names them first | Yes |
| `CARD CHANGED (#368 before, #341 now)` | The same commit was compared with another card before | Yes |
| `no card to compare with (…)` | It names none or two, or that card has no list that can be used | Yes |
| `only the card of #527, and nothing is built` | A card that is approved, and then built, in this pull request. Your approval is the yes to build it | Always waits: no approval or tick lets it in |
| `CARD NOT AS APPROVED #527` | The build changed its card since you approved it. The summary names each file, and the build is held to the approved list | Yes |
| `…, whose tests changed since` | Only the card's tests differ from those you approved, as when their marks came off | Yes |
| `only the card of #398` | A planning pull request. `whose list grew`: the summary has each new entry. `whose list cannot be used`: a build from it will wait | No |

**Is that number the one you expect?** The build names its card, in the first line of its description. The summary gives the card's heading. A pull request you opened is not compared, even if an agent pushes to it.

The settings: `card` is where a card is, with `{issue}` for the number; `own` is all that a planning pull request may hold; `block` is the name of the fenced block whose `files:` line is the list. An entry is an exact path, or a folder that ends in `/`.

**A card that is approved in its own pull request** has the exact line that the setting `in_place` gives, on any line. Its build is compared with the version you approved, whatever main has: your newest review of a commit that holds only the card's files, if it is an approval that you did not take back. A push that dismisses it changes nothing. GitHub moves your approval along with a later push. One that only brings main in changes nothing: the build is still held to the version you read. If it did more to the card, or GitHub's push log shows another commit at that time for any other reason, the answer is `could not judge:`. If it brought other files, no version of the card stands approved. A new approval then helps if a start would work after it: nothing but the card is in the pull request, and no build has started from that card. Else close it, and approve a new version of the card in another one. Without `in_place` every card is read from main.

**A card has one list line.** GitHub does not show a block's name, so any line that starts with `files:`, in any letter case and with any symbols, list number or ticked box around the word, looks like the list. A second one anywhere on the card, in a block or in the text, makes the list unusable. The summary of `cannot be used` then shows each: ``- a list of card #90, at line 12: `files: src/a.py` ``. GitHub's Code view has the line numbers.

**What this cannot do:**

- **Stop a build that names a wrong card which happens to list its files.** You see only the number and heading.
- **Notice an edited description at once.** It looks again at each review, so also when you approve. Let it finish before you merge.
- **Judge what is inside a file.**
- **Look behind a folder.** `docs/how-to/` allows all in it, and the summary says how many. A whole top folder, such as `tools/`, or a pattern makes the list unusable.
- **See a tag in the middle of a card's line,** such as `text <details>`, which may fold the list away from a reader.
- **See a second list written another way:** a heading without a colon, `files:` in the middle of a line, a letter or colon that only looks the same, a character inside the word that is not shown, an emoji made from a digit or letter before it, such as a boxed 1, or what GitHub shows as something else, such as `files&#58;`, `:file_folder: files:`, `f**il**es:` or `[files](x):`.
- **Know who said when a ticked run began.** It reads the start of the run's jobs from the checks on main's commit. Anything that can write checks there could make the run seem to begin earlier.

A first tick counts before any file or card was named. A later one counts only for the card on show when you started that run.

For the owner, after this is merged:

1. **Turn it on,** in one pull request of yours. Add these lines at the end of `config.toml`, and run `main-check` by hand on it, with the tick. *Undo:* revert it.

   ```toml
   [cards]
   card = "work/{issue}/card.md"
   own = ["work/{issue}/card.md", "tests/test_card_{issue}.py"]
   block = "loop-build"
   ```

2. **Try it.** Ask an agent for two pull requests whose first line is `Refs #398 (a trial)`. One adds a line to `.clerk/state/398/progress.md`: `passes: card #398 names every file; …`. The other also changes a word in the main `README.md`: `waiting for a person: OUTSIDE CARD #398 (1 file)`. Then have it change that first line to `Refs #368`, and review it with a comment: `CARD CHANGED (#398 before, #368 now)`. *Undo:* close both unmerged and delete their branches. If you see anything else, do step 1's undo and tell the planner.
3. **Cards that are approved in their own pull request:** in the same table add `in_place = "Start: when approved"`, in a pull request of yours. Then make two saved tasks, one for each role, with the build text of [launchers.md](../loop/launchers.md), which gives their event and filters. Try it on a small card. *Undo:* take that line out, and switch the tasks off.

## What to believe

- **Of this kind:** `main-check` alone. Believe it on which files changed, and on main's Clerk (check and security scan) by main's rules.
- **Not of this kind:** `test`, `windows`, `clerk`, `workflows` and `links`. A branch can edit the workflow that makes them. CodeQL has GitHub's own app; nobody has tried to fake it.
- **The tests can be faked, here too.** `main-tests` runs the change's own code, and that code can make them pass. Nothing stops this, and every pass says so.
- **A push while your approval page is open is not stopped.** GitHub stamps the approval with the newest commit. Look at the files the check names before you merge.
- **`main-tests` may run a fork's code before anyone has allowed that fork's workflows.** It holds no secret and can write nothing. Nobody has seen it: this repository's newest 100 runs, on 24 December 2026, had none from a fork.
- **The `Clerk-Checked` line in a commit can be typed by hand,** so it does not show that Clerk's commit hook ran.
- **`.gitignore` does not ask for a person,** as every new file here edits it. Lint skips what it ignores.
- **Administrators can go round it:** anyone who can edit or bypass the merge rules, and anything signed in as them.
- **It is not a reason to merge without a person.**

## Set it up

For the owner, after this is merged, once and in this order. No key is made, so never paste one anywhere.

1. **Create the app.** In the organisation's Settings, Developer settings, GitHub Apps, New. Make it private, with the webhook off. Repository permissions: Checks, write (to report); Commit statuses, write (GitHub offers an app as a required source only with it; it is never used). Make no private key. Note its App ID, a number, and its client ID. Install it on this repository only. You see it under the repository's Settings, GitHub Apps. *Undo:* delete the app.
2. **Copy the draft,** in one pull request of yours: `main-check.yml` to `.github/workflows/main-check.yml`, and the App ID into `config.toml` as `app`. In the repository's Settings, Secrets and variables, Actions, Variables, add `MAIN_CHECK_CLIENT_ID` with the client ID. It is not secret. Runs of `main-check` fail until step 3. *Undo:* revert the pull request.
3. **Let the workflow in.** The app, Edit, Credentials, Workload federation, New policy: this repository, the file `main-check.yml`, branch `main`, events `workflow_run` and `workflow_dispatch` only. *Undo:* delete the policy.
4. **Try it.** Ask an agent to bring main into its open pull request. You see `main-check`, reported by your app. If it says `waiting for a person:`, approve and it says `passes:`; dismiss your approval and it waits again. Then, on a pull request of your own, run it by hand with its commit and the tick: `passes:`. GitHub needs one pass in the last seven days for step 5. If you see anything else, or GitHub calls the workflow file invalid, stop here: nothing depends on it yet.
5. **Require it.** Settings, Rules, Rulesets, `main-checks`: add `main-check` and choose your app as its source. If the app is not offered, save with "any source", open it again and choose it; merge nothing in between. Check that the bypass list is empty, and tell the planner if not. *Undo:* remove that line. This is also the way out if it ever blocks you wrongly.

Then see it refuse. Ask an agent to open these pull requests; you only look. *Undo, for each:* close it unmerged and delete its branch.

| Step | The pull request | What you should see |
| --- | --- | --- |
| 6 | Edits `ci.yml` to always pass | `waiting for a person:`, with that file named. Approve it, then dismiss your approval: the merge box lists `main-check` as waiting again. If it stays green, GitHub kept the older check, and the build must update one check in place instead |
| 6 | Deletes `ci.yml` and `loop-guard.yml` | "Expected", and merging is blocked |
| 7 | Opened against a side branch, then moved to main | No `main-check` until its next push or a run by hand |
| 8 | Its own workflow reports `main-check` as a job, a check and a status, and tries to edit the app's | The merge box still waits for the app's |
| 9 | Its workflow asks to act as the app | Its sign-in step fails |
| 9 | Adds a TODO with no ticket, and turns that rule off in its own `.clerk/config.toml` | `refused:`, naming `main-clerk` |

If you see anything else in 6 to 9, undo step 5 and tell the planner: the card is wrong.

## Rehearse it

After the set-up. **A setting that you read does not count as shown.** An agent opens each pull request, with a harmless change, and you look. If a line shows something else, take `main-check` out of the merge rules until you know why. Nobody has done these six yet.

| | What it shows | Try | You should see | Undo |
| --- | --- | --- | --- | --- |
| 1 | An agent's approval never counts | The agent's account approves a pull request that waits, its own and another's | Refused, or it still waits | Dismiss the approval, if there is one, close the pull requests and delete their branches |
| 2 | The required check cannot be removed or imitated | One pull request deletes the workflow, another reports a check named `main-check` itself | Both stay blocked, and the first names the file | Close both and delete their branches |
| 3 | An approval is for the exact commit | The agent pushes a second commit, and you approve the first: `gh api -X POST repos/<owner>/<name>/pulls/<number>/reviews -f event=APPROVE -f commit_id=<the first>` (read in the code, not tried) | It still waits on the second | Dismiss the approval, close the pull request and delete its branch |
| 4 | A later push cancels an approval | Approve, see `passes:`, then the agent pushes again | The approval is gone, and it waits | Close the pull request and delete its branch |
| 5 | There is no other route to main | The agent pushes to main, and merges a pull request that you approved | Both refused | Dismiss the approval, close the pull request and delete its branch. If the push went in, revert it |
| 6 | The person sees on the change what needs reading | One pull request changes an existing test, another an ordinary file | The first waits and names the test, the second says `passes:` | Close both and delete their branches |

## Rename or remove it

- **Rename the check:** change `check` in `config.toml`, then the name in the ruleset. Merges wait in between.
- **Rename the workflow file:** change the app's policy (step 3) with it, or the sign-in fails.
- **Remove it:** take the line out of the ruleset first (step 5), then delete the workflow, the app and `MAIN_CHECK_CLIENT_ID`.
