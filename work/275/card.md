# Card for #275: a secret in an earlier commit or a commit message is reported
**Outcome.** CI and the push look at each commit that a branch adds, so a key that was added and then removed is found.

Start: when approved
Merge: Ryan

| In a branch | Now | After |
| --- | --- | --- |
| one commit adds a key or a `.env`, the next removes it | passes | blocked, names commit, file and kind |
| a key in a commit message | passes | blocked, names commit and line |
| a key that is still there | blocked: "remove it" | blocked: change it first, make the branch again |
| history is cut off inside the branch | can pass | blocked: "not checked", and how to fetch the rest |

No limit on commits: 50 small ones took 0.8 seconds (now 0.3), 300 real ones 33 (21).

## Must never happen
- **N1.** The value of a secret is printed.
- **N2.** A branch is blocked for a secret in a commit that is already on main.
- **N3.** A commit that could not be read counts as clean.
- **N4.** A branch lets a secret through in silence, by a comment that it takes out again or by its own config.

## Decisions for Ryan
**Approving takes the advice, (a), in all.**
1. **More is blocked from the upgrade on: open branches with such a commit, and some pipelines that fetch little history.** (a) **Accept it;** the changelog says so. Clerk's own pipelines fetch everything. (b) Warn first: a leaked key then merges where warnings pass.
2. **A harmless sample that looks like a key, in an earlier commit?** (a) **The comment that allows a secret, added to the same line later, clears it,** and is listed for review. Worse: JSON and `.env` cannot hold that comment, and rewording is no longer enough: the branch is made again, or main allows the file. In a commit message, only a new branch helps. (b) Nothing clears it: each forgotten comment costs a branch.
3. **Messages of tags?** (a) **Left out, and the page says so.** Worse: a key there is still pushed with nothing said. (b) Read them at the push, as CI never sees them: another build.

## What this cannot do
- **Take a key back.** Your code host can keep old commits: change the key first.
- **Check a push without the `"ci"` step,** which `clerk init` writes, or one straight to main. CI says it afterwards.
- **Find every secret.** It knows today's formats, and reads no author or branch names.

## For the engineer
```loop-build
engineer: settings
reviewer: settings
size: warn 540, block 640
first-line: Closes #275
files: README.md, src/clerk_of_works/checks/history.py, src/clerk_of_works/checks/__init__.py, src/clerk_of_works/checks/secrets.py, src/clerk_of_works/git.py, src/clerk_of_works/rules.py, docs/explanation/threat-model.md, docs/reference/checks.md, docs/how-to/handle-a-wrong-finding.md, changelog.d/275.fixed.md, evals/cases/branch-key-in-a-commit-message.toml, evals/cases/index.txt, tests/test_card_275.py, tests/test_card_281.py, tests/test_card_510.py, tests/test_card_579.py, tests/test_history.py, .clerk/state/275/
```
Size counts all but tests and evals, this card's own lines too. My throwaway version changed 291 lines beside them, the challenger's 386. `.clerk/state/275/` holds your task notes. In `tests/test_card_275.py` only the marks come off, with the name `until_built`. Your own tests go in `tests/test_history.py`. If Ryan chose anything but (a), or another file is needed: stop and ask.
### The three earlier tests that change, and nothing else in them
- **`tests/test_card_281.py`, `test_n1_what_the_page_calls_tried_is_so`:** the case `a key that a later commit took out` expected exit 0, and now expects 1. Change that one number.
- **`tests/test_card_510.py`:** `REST` is a digest of that file, so it becomes `7bb773bf948d9739`. Another value means that you changed more.
- **`tests/test_card_579.py`:** it holds `threat-model.md` line by line. In its copy of the **Secrets** row put the new sentence below, and `OTHERS` becomes `aca65ed08ecd68e5ca86ba0df944c739e9da80b497c6be6e97c9f38e8a7fe2c5`.
### Where it goes
- **In `checks.run_all`, for a branch only,** so that `clerk check --base`, the `ci` step of a push and `clerk task summary` all have it. It is no new entry in `CHANGE_CHECKS`: the rules stay `secrets` and `forbidden-files`, both red lines, and the count of checks stays. Without `config.ref` there is no range, as in `provenance.py`.
- **The commits are those of `config.ref..HEAD`,** all of them. Read them by git's plumbing (`_plumb`), where any failure is an error (N3). If main's history is cut off and the branch's is not, also leave out what the parents written in main's cut commits reach, if they are here: else main's old commits count as the branch's (N2).
### Each commit
- **Compared with each of its parents; only what is new against all of them counts.** *Why:* against the first alone, a merge of main shows main's old keys (N2). Skipping merges misses what only the merge adds. A true first commit is compared with the empty tree. But a comparison that failed with any one parent is always reported (N3).
- **Renames are always followed** (`-M`), whatever `diff.renames` says in a person's git: else moving main's file blocks (N2).
- **What the branch only put back is left out:** a value that the same file holds on main, where the branch left it or now, or a forbidden file with that same content (N2). Judge this for each commit: one that puts main's `.env` back is not named, one that changed it is. *Why now, too:* a commit that the branch picked from main and took out again is main's.
- **Only `secrets`, `forbidden-files` and what could not be read** are judged, by main's config and attributes: `collect_commit`, `read_moved_out`, `secrets.check`, `check_forbidden`, `not_checked`, `not_held` are there already. Main's `secrets_allow` and `forbidden_allow` count as today.
### What it says
- **One finding for each value:** the same rule, file, message and text of the line (without spaces around it) is one, however many commits add it. The first line of every private key is the same, so there the text goes on to its `-----END` line. Another key in the same file is another; a line with two is named once, as today. *Why:* a person who changes one key must not miss the second.
- **Gone from the branch:** today's message, then `, in commit <10 characters>` or `, in commits <10>, <10>`, the oldest first. `line` is the line in the oldest.
- **Still there:** the finding of today, once, with its message, place and id unchanged; only its fix changes. The same for notices: no file gets a second line, as #272 promised. If no single commit adds it, as after a move and a rewrite, today's fix stays.
- **A notice or a warning,** such as a large binary file read in part, keeps its own fix, as it is no leak.
- **The fix, word for word** (`{}` is `commit <10>` or `commits <10>, <10>`): `treat it as leaked: a person changes the key first, then the branch is made again without {}; removing it in a further commit does not help`.
- **The id** is made from rule, file, line and commits, never from the value (N1).
### Commit messages
`possible <kind> (value withheld) in line <n> of the message of commit <10>`, with no path, `block`, and the same fix: one finding for each line that holds a key, in the messages of merges too. Known formats only (`_all_kinds`, with `docs` off, so a JSON web token counts). *Why:* a name such as `password =` in prose would block, and cannot be cleared. No marker counts there: no report would show it (N4).
### What lets a value through
- **A marked line clears an earlier one** if it is in the same file, the branch still adds it at its end, and it holds the whole text of the earlier line; for a private key the lines after it are the same too, or a sample would clear a real key. The report lists it already.
- **A marked line that has gone again** gives a `notice` of rule `secrets`, with file, line, kind and commit, never the value: the marker in code marks, then ` lets this through: `, then today's message, and the fix that a person checks that the value is not a real key. Scan the line as if the marker were not there, so that a password counts too. *Why:* else a marker could come and go unseen (N4).
### What it cannot read (always `not-checked`, `block`)
- **Cut-off history:** `not checked (branch-history, history-cut): history is cut off at commit <10>, so what came before is not here`, one for each such commit, when the parents written in the commit are not those that git follows. Its fix names `git fetch --unshallow` and `fetch-depth: 0`. Do not judge that commit's files or message: it can be main's (N2). If there is no common commit, judge no commit: today's block stays, and in a shallow clone `history-cut` stands beside it.
- **Content that is gone:** today's finding, with its commit named. Commits that cannot be listed: a finding too, in case; I found no state that reaches it, so no test shows it.
### The pages
- **`threat-model.md`,** two sentences. In the **Secrets** row, `A key that a later commit took out passes. So does a line with a comment that allows it, which is named.` becomes `A line with a comment that allows it passes, and is named.` In limit 7, the one that starts `CI judges what a branch adds up to` becomes `CI reads each commit and commit message that a branch adds, but knows only common formats, and reads no tags.` Keep the rest: three tests hold this page, and it is nearly full.
- **`checks.md`, `### A key in an earlier commit`** under `## Red lines`: a person must `change the key first`, then a new branch (`git merge --squash`, once the old one no longer holds the key), the code host, the sample, cut-off history, and what is not covered: tags, main, no `"ci"` in `pre_push`. `handle-a-wrong-finding.md` links to it. `clerk explain` of both rules says `removing it in a further commit does not help`.
- **`README.md`,** two changes. In `**Red lines:**`, `CI judges what the branch adds up to, so it may not name a key that is already taken out.` becomes `CI also reads each commit and commit message that the branch adds, so it names a key that is already taken out.` From #129, a new line: `Finding secrets is a best effort against mistakes. Clerk knows a short list of formats, so use a maintained scanner beside it, such as Gitleaks or your code host's own.` No other page holds the old claim (I searched them all).
### Known, and how
Ran on main `01fb777`: the table's "Now", and clones of depth 1 to 3. The throwaway passes this card's tests, and the earlier ones but for the three above. 34 faults planted, all caught. Not run: any pipeline on its own platform. No test shows that the pages are clear, or the time that a check takes. All tests should run on Windows; I ran them on Linux.
