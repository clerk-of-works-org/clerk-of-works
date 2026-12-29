---
title: "Install the clerk"
description: "Install the clerk with pipx, pip, uv or mise, on any platform, and keep it up to date."
icon: lucide/download
---

You need Python 3.11 or newer and git. Git 2.38 or newer gives conflict detection between branches; older git falls back to a file-level check.

## Choose an install method

| If you                                                      | Run                                                                                                                                                                                                |
| ----------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Want it isolated from your project's packages               | `pipx install clerk-of-works`                                                                                                                                                                      |
| Want it in the current environment                          | `pip install clerk-of-works`                                                                                                                                                                       |
| Use uv                                                      | `uv tool install clerk-of-works`                                                                                                                                                                   |
| Use mise                                                    | `mise use -g pipx:clerk-of-works`                                                                                                                                                                  |
| Are on Ubuntu 22.04 or WSL, where the system Python is 3.10 | `uv tool install clerk-of-works`, `pipx install --python python3.11 clerk-of-works` or `mise use -g pipx:clerk-of-works`                                                                           |
| Want the latest unreleased code                             | `pip install "clerk-of-works @ git+https://github.com/clerk-of-works-org/clerk-of-works"` (or `git+ssh://git@github.com/...` over SSH)                                                                   |
| Work inside a department mirror, such as Artifactory        | `pip install clerk-of-works` through the mirror as usual, and set `CLERK_PACKAGE` in your pipeline if it installs differently. See [Work on a restricted network](work-on-a-restricted-network.md) |

Agents and desktop apps may start hooks without your shell's `PATH`. The hooks can always find Clerk if you install it with pipx, `uv tool` or mise, in their default folders, or into `.venv` in the project. Kiro's hooks start `clerk` directly, so for Kiro it must be on the `PATH` that Kiro has. With pip in any other virtual environment they may not, and `clerk init` and `clerk doctor` say so.

Check it worked:

```sh
clerk doctor
```

If your agent is started from a desktop app (VS Code, Kiro IDE or WSL remote), run `clerk doctor` from inside the agent's terminal too. Desktop apps may not pass on your shell's PATH, so the hook launcher cannot find `clerk` and the guardrails silently switch off. See [#49](https://github.com/clerk-of-works-org/clerk-of-works/issues/49).

## Install on Windows

The clerk runs on Windows. Agent hooks differ by tool:

- **Claude Code** runs hooks with Git Bash, so install [Git for Windows](https://git-scm.com/downloads/win). Without it, Claude Code falls back to cmd.exe and the clerk's agent hooks will not run (commit checks still do).
- **Kiro** runs hooks with cmd.exe on Windows, so its hooks call `clerk` directly. Make sure the folder pip installs scripts into is on your `PATH`.
- **GitHub Copilot** uses the PowerShell commands in `.github/hooks/clerk.json`.
- **Git hooks** run under the shell that comes with Git for Windows.

`clerk doctor` tells you if anything is missing.

## Update to a newer release

1. Read what changed in the [changelog](https://github.com/clerk-of-works-org/clerk-of-works/blob/main/CHANGELOG.md).

2. Upgrade with the tool you installed with:

    - pipx: `pipx upgrade clerk-of-works`
    - pip: `pip install --upgrade clerk-of-works`
    - uv: `uv tool upgrade clerk-of-works`
    - mise: `mise upgrade pipx:clerk-of-works`
    - pip, from git: your install command again with `--upgrade --force-reinstall`, such as `pip install --upgrade --force-reinstall "clerk-of-works @ git+https://github.com/clerk-of-works-org/clerk-of-works"`. Without `--force-reinstall`, pip keeps the old code while the version number is the same

    If you installed an exact version, uv and mise stay on it. Run `uv tool install clerk-of-works@latest` or `mise use -g pipx:clerk-of-works@latest` instead.

3. Run `clerk init` in your project. Everyone does this once in each clone, at every upgrade, because git does not share its hooks. Then read `git diff`, and `git status` for new files. The git hooks do not show there: `clerk init` lists them. One person commits those changes, once everyone has upgraded: an older Clerk's `clerk init` can write the older launcher, `.clerk/bin/hook`, back. The others undo their own copy of those changes before they pull, or git may refuse the pull. Their git hooks stay as they are.

4. Run `clerk doctor` in the same clone, and do what each `fix` or `warn` line says. An `info` line needs no change here, but read it: one names what Clerk cannot see, which is whether your code host stops a merge when the check fails.

### Your pipeline

The pipeline that `clerk init --ci` writes installs the newest Clerk on a fresh machine at each run. So it can move to a new release before the people on your team do, and a new check can fail what passed the day before.

To stay on one version, change this line in the pipeline file:

```yaml
CLERK_PACKAGE: "clerk-of-works==<version>"
```

Running `clerk init --ci` again leaves that line as it is. You then get no fixes in CI until you raise it. Raise it in the same pull request as the files that `clerk init` changed, as an older Clerk in CI can fail them.

A pipeline with the secret `CLERK_SSH_KEY` ignores `CLERK_PACKAGE`: it installs the default branch, usually main, of the copy that `CLERK_REPO` names. So it moves at each merge there, not on release day. To stay on one version, write `.git@v<version>` for `.git` in the line that installs over SSH. The copy needs that tag.

Not tried: a run on GitHub, GitLab or Azure DevOps, or the install over SSH.

### The notice of a new release

Like pip, the clerk tells you when a newer release is out:

```text
clerk: a new release is available: <your version> -> <newest version>. To update, run: pip install --upgrade clerk-of-works
```

The notice may name pip, and so may `clerk doctor`, when you installed with uv or mise. Upgrade with the tool you installed with, as in the steps above.

It looks at the release tags on the project's repository, or on the repository you installed from if you installed from git, using the access you already have. It checks at most once a day, in the background, so commands never wait for it. It stays quiet when you are offline, in CI, inside agent hooks and the git hooks `clerk init` installs (the hooks set `CLERK_NO_UPDATE_CHECK=1`), and when output is not going to a terminal. `clerk doctor` checks straight away. To turn it off, set `CLERK_NO_UPDATE_CHECK=1`.

## Next

[Set up a project](set-up-a-project.md).
