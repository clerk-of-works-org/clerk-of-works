---
title: "What the clerk protects"
description: "What the clerk protects, trusts and does not claim."
icon: lucide/shield
---

On its own, the clerk warns and shows. It does not stop a merge.

How it is known:

- **(tried)**: run with Clerk from main, on 27 and 28 December 2026, on Linux; the repository secret, in a trial on 30 December 2026 (#579).
- **(read)**: it stands in the clerk's documentation or code, not run.
- **(not tried)**: neither, such as advice about your code host.

## What is protected

| What                             | What the clerk does                                                                                        | Where that ends                                                                                                                                                                |
| -------------------------------- | ---------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| **Main branch**                  | In CI, it judges what a pull request adds.                                                                 | It shows a failed check. Your code host's rules decide what is merged. (read)                                                                                                  |
| **Secrets**                      | A commit that adds a key it recognises is refused. If the hook did not run, the check of the branch fails. | A key that a later commit took out passes. So does a line with a comment that allows it, which is named. An agent that can push a branch can read a repository secret. (tried) |
| **Files that govern the checks** | An agent's edit tool is refused the clerk's config.                                                        | A shell command is not refused. A branch that changes its CI workflow passes, with a notice. (tried)                                                                           |
| **Your machine**                 | Agent hooks refuse some actions before they run, such as installing a package that does not exist.         | They are not a sandbox, and they do not see what a program does by itself. (read)                                                                                              |
| **Record of who did what**       | A line that names the accountable person stays in the commit.                                              | It is recorded, not protected: anybody can type such a line, and it passes. (tried)                                                                                            |

## Who is trusted

- **The accountable person,** with that person's account. The clerk relies on their approval of the pull request. (read)
- **The base branch's config.** It judges a branch: one that allowed a file in its own config still failed. The commit hook goes by the branch's own config. (tried)
- **The code host and the CI service.** They run the job and hold the rules. The clerk cannot see whether its check is required. (read)
- **A package registry,** for whether a package exists, and for the clerk itself where CI installs it from there. (read)
- **Not trusted: agents.** They make mistakes, and can follow orders hidden in what they read. (read)
- **Not trusted: what agents read.** The clerk reminds an agent once in a session that this is data, not instructions. (read)
- **Not trusted: a branch,** with its own CI workflow file, which usually decides what the job runs. (read)

## What each layer is for

- **Agent hooks** are early feedback, while the agent works. They refuse some actions, and can be got round. (read)
- **Commit hook:** early feedback, before work is shared. It refuses a commit with a blocking finding, and can be got round. (read)
- **CI** shows. It looks again at what the branch adds, and a blocking finding makes its check fail. (read)
- **Your code host's rules** alone stop a merge. (read)

## What the clerk does not claim

1. **To hold an agent on its own machine.** A commit made without the hook goes in. Have CI check every pull request, and a person review it. (tried)
2. **To stop data being sent out.** The agent hook does not refuse a command that sends a file away. Use your agent tool's sandbox to limit what it can reach. (tried)
3. **To hold an administrator.** Whoever administers the repository can change its rules. Give few people that role, and no agent. (read)
4. **To prove who made a commit, from the lines typed in it.** A line naming somebody else was kept, and passed. A line typed in a commit message can clear most findings in CI, which stay listed as accepted, but no red line. Go by the account that approved the pull request. (tried)
5. **To stop a deleted `.git`, or bring it back.** With it go the hooks, and every commit never pushed. Push often: pushed work is safe. (read)
6. **To stop a merge by itself.** A failing check is a report. Turn on the rules below. (read)
7. **To find every secret.** CI judges what a branch adds up to, so it may not name a key that is already taken out. A key that was ever committed stays in the history: treat it as leaked and change it. A comment that allows a secret is named, not refused: look for it in review. (tried)
8. **To show that code is right, or that a person read it.** Read the change, and run your own tests. (not tried)

## What you must set up

- **Turn CI on.** `clerk init` adds none. `clerk init --ci`, with your host's name, adds one; GitLab's and Azure's are not yet run there. (read)
- **Give agents an account of their own.** It is no administrator, and may not approve. (not tried)
- **Turn on merge rules** for the main branch: a pull request, a person's approval, and no force push or deletion. (read)
- **Ask for code owner review** of the CI files and the clerk's config, because the CI job comes from the branch. (read)
- **Make the clerk a required check.** Without that, a failing check is [only a report](../how-to/make-the-check-required.md). (read)
- **Keep secrets away from branch jobs.** [Let only main read them](../how-to/keep-secrets-from-branches.md). Clerk's key stays readable: make it read-only, and let it open nothing else. (not tried)
