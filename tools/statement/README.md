# A statement about each commit on main

`collect` writes down who decided what for a commit on main, from GitHub's own records. The card, `work/268/card.md`, holds the rules and the reason for each. A second command, which says whether a signed copy is true, comes in a pull request of its own.

**Nothing is signed, and no workflow here makes a statement.**

## Write one down

```sh
python3 -m tools.statement.collect <commit> --out <file>
```

It needs `gh` and the `clerk-of-works` package. It only reads, and it signs nothing. Exit code 0: everything was read. 6: something was not, and the file names it. Add `--afterwards` for an old commit, and the file says so.

## What it holds

- **A claim is no fact.** `claimed_by_author` holds the model and the session that the change names itself, and `issue_named_by_author` the issue in its first line. Nobody checked them.
- **A check's name comes from the branch,** and a branch can change its own checks.
- **It does not say that a change is good.** It holds a failed check, or that nobody approved, like anything else.

## It is a permanent record about people

A statement names the account, by name and number, of whoever opened, reviewed, approved and merged a change. It is signed and copied with the repository, so nothing can be taken out later. It never copies a commit's names and addresses, a title or a text. But an account's name can be a real one, and so can a word that the author chose, such as a check's name or a model. An organisation should put this to its own data protection check before it switches signing on.
