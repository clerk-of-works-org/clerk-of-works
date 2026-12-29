# A statement about each commit on main

Two commands. One writes down who decided what for a commit on main, from GitHub's own records. The other says whether a signed copy of that is true, without asking GitHub. The card, `work/268/card.md`, holds the rules and the reason for each.

**Nothing is signed yet.** No workflow here makes a statement, so none is kept, and `check` says `missing` for every commit.

## Write one down

```sh
python3 -m tools.statement.collect <commit> --out <file>
```

It needs `gh` and the `clerk-of-works` package. It only reads, and it signs nothing. Exit code 0: everything was read. 6: something was not, and the file names it. Add `--afterwards` for an old commit: such a statement is never `verified`.

## Check one

The first command fails until there is a branch `statements`:

```sh
git fetch origin statements:refs/remotes/origin/statements
python3 -m tools.statement.check <commit>
```

| Answer | Exit | Meaning |
| --- | --- | --- |
| `verified` | 0 | This repository's own workflow on main signed it for this commit, within a day, and it is whole. |
| `missing` | 3 | None is there. It says whether one was deleted, or how to fetch them. |
| `invalid` | 4 | Somebody else signed it, it was changed, or it is about something else. |
| `incomplete` | 5 | Something was not read or not checked, or it was made afterwards. |

- **`verified` does not mean good.** It can stand over a failed check, or a change that nobody approved. The lines below it show both.
- **A claim is no fact.** Each line with `claimed by the author` holds what the change says of itself: its model, its session, and the issue it is for. The signature proves only that the workflow saw those words.
- **A check's name comes from the branch,** and a branch can change its own checks.
- **It needs `cosign`,** in the one release that `settings.toml` names by its digest. Without it nothing is `verified`. `trusted_root.json` holds Sigstore's keys. When Sigstore changes them, a person merges the new list.

## It is a permanent record about people

A statement names the account, by name and number, of whoever opened, reviewed, approved and merged a change. It is signed and copied with the repository, so nothing can be taken out later. It never copies a commit's names and addresses, a title or a text. But an account's name can be a real one, and so can a word that the author chose, such as a check's name or a model. An organisation should put this to its own data protection check before it switches signing on.
