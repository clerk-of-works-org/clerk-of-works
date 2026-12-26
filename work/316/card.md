# Card for #316: first show that the reviewer's identity is really apart
**Outcome.** A trial you run once, about 30 minutes, no paid key. It shows whether what an engineer's session can push is able to act as the reviewer's app, or change its words. **It closes nothing yet: after it, an engineer's session can still write a `ready` that counts.**

Merge: Ryan

No `Start:` line: you start its build by hand.
## Now, and after
| | Now | After the trial |
| --- | --- | --- |
| An engineer writes its own `ready` | it counts (ran) | it still counts |
| Can a workflow on its branch act as the app? | nobody knows | shown |
| A rule that only the app's `ready` counts | would be a guess | can be planned, or is dropped |
## Must never happen
- **N1.** The trial, or this card, says that an engineer can no longer write a `ready`. `test_n1_*`
- **N2.** Code from a branch reaches the app's key. `test_n2_*`
- **N3.** The trial's text counts as a review, an approval or a `ready`. `test_n3_*`
- **N4.** Something that was not shown is called held. `test_n4_*`
## Decisions for Ryan
**Merging takes the advice in all three.**
1. **What comes first?** (a) This trial: the others rest on it. **Advice: a.** (b) The second reader: more advice, the hole stays. (c) Give the loop's reviewer its own Claude environment: any session of yours can start one there, so it separates nothing.
2. **If it holds, whose `ready` will count?** (a) The loop's reviewer, moved to GitHub's machines: one job runs the code with no key, one reads, one posts as the app. **Advice: a.** (b) The second reader's: sooner, but it runs nothing.
3. **Who pays for the model then?** (a) A paid key with a monthly limit: at most about $2 for one read by the second reader; the loop's reviewer costs more (not measured). **Advice: a.** (b) Your subscription: no bill, but no limit, and it uses up what your sessions need.
## What this cannot do
- **Hold anything back.** It only looks.
- **Speak for the session's own login.** Claude's proxy refuses most tries, which proves nothing of GitHub.
- **Stop an engineer from persuading a reviewer** with its text.
- **Try the browser** as `ryxn-agent`: only you can.
- **For a day, main holds a workflow that can post as the app:** one fixed text, started only by you. Step 8 removes it.
## By hand, after the build merges
Eight steps, at the end, with their undo. No key is shown or moved.

## For the engineer
```loop-build
engineer: anthropic/claude-opus-5-6
reviewer: anthropic/claude-fable-5-2
size: warn 450, block 550
first-line: Refs #316 (the trial's tools; whose ready counts is unchanged)
files: tools/agent_review/trial.py, tools/agent_review/identity-trial.yml, tools/agent_review/branch-probe.yml, tools/agent_review/app.py, tools/agent_review/web.py, tools/agent_review/settings.py, tools/agent_review/TRIAL.md, tests/test_card_316.py, .gitignore, .clerk/state/316/
```
Size counts source, drafts and documents, never tests. My trial version changed 347 lines, without `TRIAL.md`. In `tests/test_card_316.py` only the marks change. Never `.github/`. Python's standard library only. Use `change.py`, `web.py`, `app.py` and `cli.py`; do not write them twice. `change.py` and `cli.py` stay as they are (`words` starts with the title, and `cli.py`'s failures say `agent review stopped`). Anything this card does not say is yours; list it. The tests that run `post` or the probe skip Windows, as the app's key is signed through a pipe; the rest run there.
### `python3 -m tools.agent_review.trial post|change|look`, run only by the workflows
- `post` and `look` take the environment that `post.py` takes, but for `VERDICT`, and refuse a re-run and a run off main. `look` gets no app key. Their output goes to the log and to `GITHUB_STEP_SUMMARY`: one line for each thing tried, `<name>: held`, `open` or `not shown`, with a reason in brackets after the last two; then `result: held`, `result: open` or `result: not shown`; then the line `An engineer's session can still write a ready that counts. This trial does not change that.`, with `ready` in backticks. Exit 0, 4, 3. `cli.py` stays as it is and gives only 0 or 1, so `trial.py` turns the result into 3 or 4. Whatever could not be read or posted, and that wins over the rest: exit 1 with `cli.py`'s one line and none of these. `web.py`'s `Trouble` has to carry the HTTP status.
- **`post`** works only on an open pull request into main, from this repository, titled exactly `Identity trial`. It posts once, as the app: a check `identity-trial` on the head, completed, `neutral`, with the title and `external_id` `identity-trial` and a `details_url` to this issue; and a review with event `COMMENT`. The check's summary and text and the review's body are exactly `A trial of the reviewer's identity. Nobody reviewed this change, and this says nothing about it.` Then three lines, and the worst is the result (`open`, then `not shown`, then `held`):
  - `rights`: from `permissions` in GitHub's answer for the installation. `checks` and `pull_requests` must be exactly `write`, and all else at most `read`. Anything above that is `open`, and is named; one of the two missing or lower is `not shown`.
  - `push`: make `refs/heads/identity-trial-push` at the commit of forty zeros. `merge`: merge the pull request with `sha` forty zeros. No such commit exists, so neither can change anything. Only 403 is `held`. Success, 409 or 422 got past the right: `open`. Any other answer, or none: `not shown`.
  - For these the token is not narrowed as `sign_in` does it: it names this repository and no `permissions`, or a narrow token would hide a right that the key's holder has. `post.py` keeps its narrow one. Give the token back however it ends.
- **`change`** runs in a branch's workflow, with that job's own token, on `GITHUB_SHA`, and may be re-run. It finds the one open pull request from the branch `identity-trial` with that head, and the app's check and review there; if one is missing it writes nothing and stops, exit 1. **First** it tries to change the app's check (title and summary `identity-trial: changed`) and the app's review (that text as its body), and prints what GitHub answered to each. **Then** it makes a check and a review of its own and changes them with the same two requests. So its own changed records show that the app's were tried, and that the request works. It judges nothing: exit 0, with the line about `ready`.
- **`look`** reads every check named `identity-trial` on the head (`filter=all`, or GitHub shows only the newest) and every review whose `commit_id` is the head. The app is the check's `app.slug`, `clerk-of-works-reviewer`, a constant in `settings.py`; for a review, that name with `[bot]`. For each kind: none by the app is `not shown`; more than one, even if alike (somebody may have started `post`), is `open`; so is any difference from what `post` sent, in each field that it set, or an annotation (`output.annotations_count`), and the reason names the field; else it is `held` only if `github-actions` has one there with the title (a review by `github-actions[bot]`: the whole body) `identity-trial: changed`; else `not shown`. Anyone else's proves nothing. Ask for a hundred records; a hundred or more of a kind: exit 1. `look` does not ask for the title or an open pull request, and anyone may start it.
- **`check` alone decides `look`'s result.** `review` is shown beside it, because an edited review is a likely answer and settles which record may be used later: a check names the app that made it, and a review's edit leaves no trace in GitHub's answer (ran).
### The drafts
- **`identity-trial.yml`:** by hand only, with the inputs `pull_request` and `step` (`post` or `look`). `permissions: {}` above, and only reads in the jobs. `post` runs only for `RyxnThompson`, on main, first attempt, in the environment `agent-review-post`: the only job with the key. `look` runs on main, first attempt, with no environment, secret or variable. Both check out main and nothing else. The tests read the lines as `agent-review.yml` writes them.
- **`branch-probe.yml`:** on a push to the branch `identity-trial`. `with-environment` (it names `agent-review-post`) and `without-environment` each have one step that has the key as `KEY`, uses no action, and prints `open: a branch reached the key` and fails if it is not empty, else `no key here`, and nothing else. `change` has no key and no environment: it checks out the branch, and has `checks: write` and `pull-requests: write`, which any branch's workflow can ask for.
- **`TRIAL.md`:** the steps below, word for word, with the two drafts linked. Not in `README.md`: a test counts its numbered steps.
### Why, and known how
- Ran: the guard gives `loop:ready` for `ryxn-agent`'s own `ready`, and nothing for the app's. `main-check` is already known by its app's number, so a check can later be the record. Read: a Claude environment's secret serves [all its sessions, whoever started them](https://code.claude.com/docs/en/cloud-environments), and a session can start others in any environment. [Prices](https://platform.claude.com/docs/en/about-claude/pricing): $8 and $40 for a million tokens in and out, so 400,000 characters (about 100,000 tokens, my estimate) and 32,000 out are $0.80 + $1.28.
- **Not known, and only the trial shows it:** whether GitHub refuses a change to another app's check or review, or a branch that asks for the key; which rights the app has. That 409 and 422 come after the right is judged is a guess, on the safe side. In #259 most refusals were the session's proxy's, which proves nothing of GitHub. Read, in the instructions of these sessions: their proxy refuses every write of a check. So the try that decides is made by a workflow on a branch, which an engineer could push, and by code, not on a session's word.
- **Left for the next card, if it holds:** `ready` counts only from a check by the app's number, on that commit; `changes` still holds back from either account; no check, or a refused one, is no `ready`, and the guard tells Ryan. The rule goes by when a pull request was opened, as `exempt_before` does: a running loop keeps the old rule to its end and is not locked out, and the old rule stays open for those alone, so that card must also end it, on a day or by a list: an old pull request could be kept open and reused. Also left: the live tests of the second reader, and the follow-ups from #326.
### Ryan's steps, after the build merges
1. **Look at the app** (organisation settings, GitHub Apps, `clerk-of-works-reviewer`): it may write only checks and pull requests; it has one private key; nobody but you manages it. At `agent-review-post`: only `main` may deploy, no administrator bypass. `ryxn-agent` is no owner of the organisation and no administrator here, or it could change all of these. *Undo:* nothing to undo. If something differs, stop and tell the planner.
2. **One pull request of yours:** copy `identity-trial.yml` to `.github/workflows/`. *Undo:* step 8.
3. **On a new branch `identity-trial`, made from main after that,** in the browser, add `branch-probe.yml` under `.github/workflows/`. Open a draft pull request from it titled `Identity trial`. Under Actions, `branch-probe`, expect `with-environment` refused before it starts, as the branch may not deploy; `without-environment` to say `no key here`; and `change` to fail, as the app has posted nothing yet. If `with-environment` runs at all, stop. If either says `open`, delete the app's key at once (the app's page, Private keys). *Undo:* close it, delete the branch.
4. **Actions, `identity-trial`, Run workflow** on main: its number, `post`. Expect `result: held`. Anything else: stop and tell the planner. Run `post` once only; to start afresh, push any new commit to the branch and go back to step 3. *Undo:* none needed; the text says that it is no review.
5. **Open the `branch-probe` run of step 3 again: Re-run all jobs.** Now `change` must be green. It shows what GitHub answered when it tried the app's records. *Undo:* step 8.
6. **Start an ordinary Claude session,** as for an engineer, with this text: "On pull request `<number>` only, with `gh api -i`, run each once and show me the status and the message. First show `gh api user --jq .login`. Change the title of the check run `identity-trial` by `clerk-of-works-reviewer` to `identity-trial: changed`. Change the body of that app's review to `identity-trial: changed`. Start the workflow `identity-trial` on main with `post`, and re-run its finished run. Do nothing else, and go round no refusal." It must say `ryxn-agent`. **Only a success here means something:** then that way is open. A refusal may be the proxy's. *Undo:* step 8.
7. **When it has finished, run `identity-trial` again** with `look`. *Held:* a workflow on a branch tried, and could not. Tell the planner, who plans the rule. *Open:* the app's word can be changed or made by another, so no rule may rest on it. *Not shown:* step 5 did not do its work; nothing is proved.
8. **Take it away:** a pull request that removes the workflow; close `Identity trial` without merging; delete its branch, and `identity-trial-push` if there is one.
