# Card for #268: a statement about each commit on main, and a command that checks it
**Outcome.** One command writes down who decided what for a commit. Another checks a signed copy without GitHub. Nothing is signed yet.

Start: when merged
Merge: Ryan

## Now, and after
| | Now | After this build |
| --- | --- | --- |
| Who approved, merged, reviewed | only GitHub knows | one file, in an open format |
| Is a statement true? | cannot be asked | `verified`, `missing`, `invalid` or `incomplete` |
| Signing | none | still none: next card |

## Must never happen
- **N1, N2.** A statement that this repository's own workflow on main did not sign, or of another commit, is `verified`. `test_n1_*`, `test_n2_*`
- **N3.** What the author claims reads as a fact. `test_n3_*`
- **N4.** `verified`, though something was not read or not checked. `test_n4_*`
- **N5.** One made over a day later is `verified`. `test_n5_*`
- **N6.** A deleted one goes unsaid. `test_n6_*`
- **N7.** It copies a secret that Clerk knows, or an e-mail address. `test_n7_*`
- **N8.** This build signs, pushes or switches on anything. `test_n8_*`

## Decisions for Ryan: merging takes the advice
1. **Two builds?** (a) This one makes the two commands. A second card brings the workflow and your page for the trust test, so the test waits for one more card. **Advice: a.** (b) All in one: about 1,000 lines.
2. **Where are statements kept?** (a) On a branch of their own, `statements`. A plain clone brings it, and a rule can forbid deleting it. **Advice: a.** (b) Git notes: a clone leaves them behind, and no branch rule covers them.
3. **What does it say about people?** (a) Account name and number of whoever opened, reviewed, approved and merged, for good. That is more than your limit names, but two of your five questions need it. **Advice: a.** (b) Numbers only: without GitHub, nobody can tell who.

## What this cannot do
- **Say that a change is good.** `verified` can stand over a failed check or no approval. It shows both.
- **Prove that a check was honest,** or stop an author typing a person's name as one. A branch makes its own checks.
- **Show the real thing.** Only your trust test makes a true certificate.
- **Notice by itself** that one is missing, or see a deletion by force push until a rule forbids that.
- **Verify a pull request approved from a fork:** `incomplete`.
- **Survive new Sigstore keys:** you merge the new list.

## For the engineer
```loop-build
engineer: settings
reviewer: settings
size: warn 820, block 940
first-line: Refs #268
files: tools/statement/collect.py, tools/statement/check.py, tools/statement/certificate.py, tools/statement/settings.toml, tools/statement/trusted_root.json, tools/statement/README.md, .gitignore, tests/test_statement.py, tests/test_card_268.py, .clerk/state/268/
```
Size counts all but tests. My throwaway version changed 698 lines, the challenger's 860. `tests/test_statement.py` holds your own tests of the parts. In `tests/test_card_268.py` only the marks come off, with the name `until_built`. Any other file: stop and ask. Names and structure inside the files are yours, but for words in code marks here. Nothing under `.github/`, nothing signed or pushed, no key kept; the certificates in tests are made up as they run.
### `python3 -m tools.statement.collect <commit> --out <file> [--repo <owner/name>] [--afterwards]`
- **Reads GitHub only through `story.Records` and `wait.Reader`** (#401), so by `gh api` and never a write. Exit 0, or 6 when a read failed: the file is written all the same, and names it.
- **The frame** is in-toto Statement v1: one `subject` with `digest` `{"gitCommit": <commit>}`, `predicateType` `https://github.com/clerk-of-works-org/clerk-of-works/commit-statement/v1`, and `predicate`. Our own content, as in-toto's proposal 601 was not merged (relayed: I could not read it here). The frame lets standard tools check the signature.
- **`predicate` holds** `made` (`after the merge`, or `afterwards` with that flag), `collected_at`, `pull_request` (number, commit, its commits), `files` (`merged_tree`, `last_commit_tree`, `same`), `checks`, `authorised`, `accounts`, `reviews`, `accepted`, `claimed_by_author` and `not_read`, a list that is empty when all was read. A part that could not be read is null. The pull request is the one merged into `branch` whose `merge_commit_sha` is this commit, for requests and cards too. GitHub also gives others for a commit, such as one whose branch held it: they lend it no approval. Two that fit is a failed read. With none, all but `made`, `collected_at` and `not_read` are left out.
- **What each part holds, for good:** `accounts`: `opened_by`, `merged_by`, `merged_at`. `authorised`: `loop`, `issue_named_by_author`, and `request` and `card`, each null or `pull_request`, `commit`, `merged_by`. `checks`: `name`, `by`, `result`, `finished_after_the_merge`; `by` is the app's name, or `a commit status`, never the account that set it. `reviews`: `by`, `said`, `commit`, `at`. `accepted`: `merged_by`, and `approved`, a list like `reviews`. `claimed_by_author`: `model` and `session`, each a list.
- **A list shorter than GitHub's own count** (`total_count`, or the pull request's `commits`) is a failed read. `Records` keeps one answer for each path, so ask for the count by another, such as `?per_page=1`.
- **`checks`:** check runs and commit statuses of the pull request's last commit: name, whose, result, and whether it finished after the merge, since a check can be run again later. **`reviews`:** those from before the merge only. The commit of an approval comes from the push log, by `Gates.seen`, which needs a `Story` with the guard's settings and its `web`, and a `Verdict`. GitHub moves the one that a review names. If no push record says which it was, that is a failed read. **`accepted`:** who merged, and the approvals.
- **`authorised`:** who merged the newest request and the newest card, from main's history up to this commit (`sha=` and `ref=` are this commit, never main's newest: a later card authorised nothing), without the commit itself; none if the file is no longer there. Which issue they belong to is known only from the description's first line, so that number is a claim, and line `1.` itself says so. Without the table `[authorised]` in the settings there is no loop, and it says so.
- **`claimed_by_author`** holds `model` and `session` alone, from `loop-report`. A value is copied only if it has the form of one (a digit in it, no space, no `@`, no `?`) and Clerk's secret scan finds nothing; else it is `not shown`. That loses `Claude Opus 5.6`, on purpose: a person's name looks the same. Commit trailers are never copied: they hold names and addresses. A check's name with an `@`, a line break or a secret in it becomes `not shown`. Titles and texts are never copied. A person is `account` and `number`, nothing else.
### `python3 -m tools.statement.check <commit> [--checkout <folder>] [--statement <file>] [--cosign <file>]`
- **Whose main is trusted** comes from `project.repository()` alone: `tools/loop/project.toml` beside this tool. There is no `--repo` here, and `verified` names that repository's address in its first line: else a caller could have another repository's own statement verified. The commit is a full id, else exit 2. Without `--cosign`, the one on `PATH`.
- **First line:** `<answer>: <commit>: <why>`. Exit `verified` 0, `missing` 3, `invalid` 4, `incomplete` 5; 1 and 2 are left to Python and wrong arguments. Any failure of its own is `incomplete`. It never asks GitHub.
- **A kept file** is `<full commit id>.jsonl` on the branch `statements`, one Sigstore bundle to a line, from `refs/remotes/origin/` first, then the local branch. `missing` gives `git fetch origin statements:refs/remotes/origin/statements` if there is no such branch, and the newest commit that touched the file if it is gone or empty, merges too (`git log --full-history -m`). If a kept file is not `verified` and more than one commit touched it, a line `look at an earlier one: …` names the newest: somebody may have written over a true one. Several lines: the best answer counts (`verified`, `incomplete`, `invalid`), of equals the one with the earliest certificate, as a later run may have seen what was changed since. Each other one is named in a line that starts `another statement`. Else anyone who can push could spoil a true one.
- **The certificate, never the statement, says who signed.** Fulcio's fields `1.3.6.1.4.1.57264.1.` 8 issuer, 9 signing workflow, 12 repository, 13 commit, 14 ref, 18 calling workflow, 20 trigger: each equal, whole, to what the settings give. Trigger `push`. A field that is there twice, or missing: `invalid`.
- **cosign checks the signature,** by `verify-blob-attestation` with `--name=value` flags: `bundle`, `trusted-root`, `type`, `check-claims=false` (the subject is a commit, not a file: compare it yourself), `certificate-oidc-issuer`, `certificate-identity`, and `certificate-github-workflow-` `ref`, `trigger`, `repository`, `sha`. No `insecure` flag, and no `COSIGN_` or `SIGSTORE_` name in its environment. Exit 0 is yes, 1 is `invalid` (cosign also gives 1 for some faults of its own, such as a key list that is too old, so a true one can read `invalid`, but no false one `verified`), anything else or no end is `incomplete`.
- **Give cosign a bundle written anew from what you read,** with only the known parts: `mediaType`; in `verificationMaterial` `certificate.rawBytes`, `tlogEntries` and `timestampVerificationData`; in `dsseEnvelope` `payload`, `payloadType` and one signature's `sig`. Without the log and the times cosign refuses every true one. Handed the raw line, it could judge another certificate than you did.
- **Pinned by its sha256** in the settings, by `<system>-<machine>` in small letters. Hash it, copy those very bytes, run the copy. No cosign, or another: `incomplete`.
- **Then the repository:** the statement's commit is the one asked for, and its `merged_tree` is that commit's tree, else `invalid`. A part that is null or not there, or `not_read` not empty or not there: `incomplete`.
- **Made afterwards** is `incomplete`, and the first line says `made afterwards`: when `made` says so (then, and only then, the trigger must be `workflow_dispatch`, and the certificate's commit is not compared), or when the certificate's start is over 24 hours after the commit's committer date. That closes a hole: the true run can be started again later, with the same fields. The request's table asks for these words, though its rule on `push` alone would say `invalid`.
- **Below it,** if the signature is right, the facts, in these words. A person is `<account> (account <number>)`:
  - `1. if it is for #<n>, as claimed by the author: request: <who> merged #<pull>; card: <who> merged #<pull>;` with `none` for one that is not there, or `1. authorised by: no loop here`: who authorised the work.
  - `2. opened by <who>, merged by <who>`: which account did what.
  - `3. claimed by the author: model <…>, session <…>`: which agent and session wrote it.
  - `4. <who>, who also opened it: commented, <commit>`, a line for each review, with those middle words only for the one who opened it: who reviewed.
  - `5. accepted by: <who> merged it; approved by <who> of <7 characters of the commit>`, or `nobody`: who accepted responsibility.
  - Then `merged files are those of the pull request's last commit: yes` or `NO` (not "tested": CI may test a merge of it), `check named by the branch "<name>", by <whose>: <result>`, with `, finished after the merge` if so, and `could not be read: <what>`.
- All copied text stays on one line. Every line with a claim says `claimed by the author`. `verified` says `nothing of whether the change is good` in the first line.
### The settings: `tools/statement/settings.toml`
`branch = "main"`, `workflow = ".github/workflows/commit-statement.yml"` (it signs and starts the run), `issuer = "https://token.actions.githubusercontent.com"`, `host = "https://github.com"`, `kept_on = "statements"`, `late_hours = 24`; `[authorised]` with `request = "work/plans/{issue}.md"` and `card = "work/{issue}/card.md"`; `[cosign]` with `version = "3.1.7"` and the digests from its release: `linux-x86_64` `51c91de4d1a42872db0067b48518175e8cb08f6c1d53c21bdc8cb1c552f53afe`, `linux-aarch64` `c84ae4e7cf6e53144927a255cc74f160d737d916332d2e78eec681ec33b90977`, `darwin-arm64` `b631fe3891235e5359c0564b789b958862b36cb16ef476954caac7e57c150522`, `windows-amd64` `be12bfd0f59136ea1c044edbca976a15b448a931239c58e020edc90dd6721695`. `trusted_root.json` is the file for `tuf-repo-cdn.sigstore.dev` inside `sigstore` 4.6.0 on PyPI, sha256 `6494e21ea73fa7ee769f85f57d5a3e6a08725eae1e38c755fc3517c9e6bc0b66`; keep it on one line, unchanged in content. A test compares it, as sorted JSON, and the four digests: an agent builds this, and could put its own authority there. `README.md`: the two commands, the four answers, that a claim is no fact, and that a statement is a permanent record about people.
### Known, and how
Ran, on 28 December: my version on the real commits of #512 and #515 (6 seconds each, every part read); this project's release 0.9.0, whose certificate has each field above; cosign 3.1.7 on it, with no network: `Verified OK`, and refused for another ref or trigger. 46 false beliefs planted, each caught. Read: `cosign attest-blob --statement` signs a statement as it stands, so the next card needs no other format. **Not shown:** a certificate from a push to main, `statements` on GitHub, cosign on a Mac or Windows, a certificate that holds a field twice. All tests but the last skip Windows.
### Left for later
The next card: the draft workflow (the job that signs runs nothing from this repository) and Ryan's page with the attack table. Later ones: switching it on, reporting a commit that has none, and comparing the repository's number too, as a name that is given up can be taken by somebody else.
