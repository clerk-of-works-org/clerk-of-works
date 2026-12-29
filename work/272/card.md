# Card for #272: Clerk names what it did not read
**Outcome.** A key that leaves an allowed folder is found. A Git LFS file and a submodule that moved are named as "not checked", and never counted as checked.

Start: when merged
Merge: Ryan

| A change | Now | After |
| --- | --- | --- |
| moves a file with a key out of a `secrets_allow` folder | passes | blocked, with file and line |
| adds or changes a Git LFS file | passes, "1 file" checked | passes, with a line that names it as not checked |
| adds or moves a submodule | the same | the same |
| renames an ordinary file with an old key in it | passes | passes, as now |

This holds at commit, in CI and with `--worktree`.
## Must never happen
- **N1.** Clerk says or suggests that it checked something that it did not read.
- **N2.** An ordinary project with LFS or submodules cannot commit, also where warnings fail.
- **N3.** A plain rename in ordinary code brings back findings on lines that nobody changed.
## Decisions for Ryan
**Merging takes the advice, (a), in all.**
1. **What does "not checked" do for LFS and submodules?** (a) **A notice:** listed for a person to review, it fails nothing, and no setting hides it. So no list of accepted paths is needed. Worse: a key in there merges if nobody reads the line. (b) A block, with a list on main of accepted paths. Stricter, but every such project stops until someone fills the list.
2. **How many lines?** (a) **One for each file,** so nothing is hidden. Worse: 300 LFS files print 300 lines, also to the agent. (b) One for all, with a count: short, but the names are lost.
3. **`clerk check --all`, the audit of a whole project?** (a) **Left as it is, and the docs say so.** Worse: an audit still says nothing about LFS and submodules. (b) Named there too: a long list each time.

**`forbidden_allow` needs no decision:** a forbidden file that leaves such a folder is blocked today (ran).
## What this cannot do
- **Look inside** LFS files or submodules, or know other tools' stand-ins, such as git-annex's.
- **Tell a harmless sample from a key.** One that leaves its folder is blocked until a person marks or lists it. One marked `clerk:allow-secret` leaves in silence. To rename the folder, first merge both names.
- **Mend the agent's stop.** It judges each commit alone, and misses a key in a file that is edited again after its commit, as today.

## For the engineer
```loop-build
engineer: settings
reviewer: settings
size: warn 320, block 420
first-line: Refs #272 (part of what the issue lists under "Left here" stays open)
files: src/clerk_of_works/git.py, src/clerk_of_works/cli.py, src/clerk_of_works/rules.py, src/clerk_of_works/findings.py, src/clerk_of_works/checks/__init__.py, src/clerk_of_works/checks/secrets.py, evals/runner.py, evals/cases/, docs/reference/checks.md, docs/reference/configuration.md, docs/reference/eval-cases.md, docs/how-to/handle-a-wrong-finding.md, docs/how-to/add-an-eval-case.md, changelog.d/272.changed.md, tests/test_card_272.py, tests/test_evals.py, tests/test_worktree_reader.py, tests/test_inventory.py, .clerk/state/272/
```
Size counts all but tests and evals. My throwaway version changed about 160 lines, with hardly any docs; the challenger's about 235. In `tests/test_card_272.py` only the marks come off. Two older assertions change, and no other: in `tests/test_evals.py` the error text `severity must be block or warn`, and in `tests/test_worktree_reader.py` `test_a_nested_repository`, which now also expects `("not-checked", "nested")` first. Else only add tests. Any other file: stop and ask. If Ryan chose anything but (a), stop and ask.
### A file that leaves an allowed folder
- **If the old path matches `secrets_allow` and the new one does not, the secret scan reads the whole new file,** also when nothing or another line changed. *Why:* what was let off there was never judged.
- **Only that scan reads it whole.** No other check sees the old lines, and no other rename is read whole (N3).
- **Read it exactly as a new file is read** (`_whole_file`): UTF-16, NUL bytes, binary files, `RAW_LIMIT` and its warning included.
- **Take the bytes in `git.py`, never from disk.** With `--worktree` the object of a moved and edited file lies in a throwaway store that is gone when the checks run, so keep the reading while the store is there. A file that only moved has an object in the repository: read it by its id. One that git cannot read is `not-checked`, `block`, `check` `change-inventory`, `reason` `unreadable-object`, `completeness` `none` (N1).
- **Git may pair a moved file with a copy of it in the folder.** If the same change deletes a file outside the folder with the same old object id, nothing is new (N3). One deletion excuses one file, and only within one commit, as the agent's stop reads several. A deleted file with other content excuses none.
- **A submodule is never read:** one that leaves is only named (N2).
### Content that git does not hold
- **A new field on `FileChange`, never `unchecked`.** *Why:* `unchecked` hides the path from every other check (`forbidden-files`, `protected-change`) and stops `clerk coverage`. The name, mode and own lines of a stand-in are still checked.
- **An LFS pointer goes by what git holds:** under 1024 bytes, an `oid` line, and as first line `version ` with `https://git-lfs.github.com/spec/v1`, `https://hawser.github.com/spec/v1` or `http://git-media.io/v/2`. Allow blank lines before it and Windows line ends, as `git lfs pointer --check` does. Never by the `filter` attribute. *Why:* most filters store in git what is published, and that is read.
- **A submodule goes by mode `160000`** on the new side, when its commit is new or changed.
- **With `--worktree`, what git does not track yet** is named too: a file whose text on disk is a pointer, and a repository inside this one, by its path without the closing `/`. An LFS file with its real content on disk is read as any file.
- **Not named:** one deleted, or renamed with the same content. But one that leaves a `secrets_allow` folder is named, as it counts as new.
- **The finding:** rule `not-checked`, severity `notice` whatever `[checks]` says, `check` `change-content`, `reason` `lfs-pointer` or `submodule`, `completeness` `none`. The message starts `not checked (change-content, <reason>): `. One for each path and reason, also where the agent's stop reads several commits, and never in an audit.
- **The counts of files and lines,** in text and JSON, leave these paths out, and every submodule (N1). A renamed file with the same content counts as today. Count after the checks ran, as the secret scan can find a pointer. An audit counts as today.
### Evals and docs
- **Twelve cases,** each as `commit-` and `branch-`: `key-leaves-allowed-folder`, `lfs-pointer`, `submodule-moved`; and as `clean-commit-` and `clean-branch-`: `ordinary-rename-keeps-old-key`, `filtered-file-that-git-holds`, `submodule-removed`. The runner must learn two things: a submodule (`git update-index --cacheinfo` after its `git add`, which drops one with no folder), and `notice` as a pinned severity, so its error text and the assertion on it change.
- **`docs/reference/checks.md`** gets the section `## What the clerk does not read`: `Git LFS`, `submodule`, other stand-ins, `--all`, and what to do. Its `not-checked` row, and `clerk explain not-checked`, say that this one is a notice. A row there ends "a pass always means the change was read": make it true. The card of #510 changes that page too: if it merged, keep what it promises.
- **`secrets_allow`** in the docs: it ends where the file leaves the folder.
### Tests
- **No test shows** the agent's stop, real `git-lfs`, or whether docs and evals say it well: run the first two by hand and paste. Only the filter test needs `sed`. None has run on Windows.
