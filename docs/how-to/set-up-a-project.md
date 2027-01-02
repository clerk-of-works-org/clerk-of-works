---
title: "Set up a project"
description: "Add the clerk to a new or existing project, audit it, and remove it."
icon: lucide/folder-plus
---

`clerk init` detects which agents you use, fills in your test and lint commands from `package.json`, `pyproject.toml`, `go.mod` or a Makefile, and never overwrites your files.

## Start a new project

```sh
mkdir my-service && cd my-service
clerk init --init-git
```

`--init-git` creates a git repository first, so every change an agent makes can be undone. Then:

1. Open `AGENTS.md` and fill in how to run tests and lint, if the clerk could not work it out.
2. Commit: `git add -A && git commit -m "Add Clerk of Works"`. This first commit prints a `protected-change` notice for several of the files that Clerk added. That is expected, and stops nothing. With `--ci`, it may also warn on `change-size`, as Clerk's own files can come to more than 400 lines. That stops nothing either: do not split this commit.
3. Start your agent and ask it to build something. The clerk steps in only when something is wrong.

## Add it to an existing project

```sh
cd existing-project
clerk init --dry-run      # see exactly what would change
clerk init
```

What happens to things you already have:

| You already have                    | What the clerk does                                                                                                                                                                    |
| ----------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `AGENTS.md` or `CLAUDE.md`          | Keeps your content and adds a short, clearly marked section at the end                                                                                                                 |
| An `AGENTS.md` that the clerk wrote | Leaves it as it is, also after your edits. If one of the clerk's rules is not in it word for word, `clerk init` names it, and you decide whether to add it                             |
| `.claude/settings.json`             | Keeps your settings and adds its hooks alongside yours                                                                                                                                 |
| Git hooks of your own               | Adds a short block at the top of each hook it uses. See [Your own git hooks](#your-own-git-hooks)                                                                                      |
| Husky                               | Adds the same block at the top of the files in `.husky/`                                                                                                                               |
| The pre-commit framework            | Leaves your config alone. [You add the entry](#the-pre-commit-framework)                                                                                                               |
| CI (GitHub, GitLab, Azure, Jenkins) | Leaves it alone. Use `--ci github`, `--ci gitlab` or `--ci azure` for a ready-made pipeline. If you already have one, the clerk writes a separate file and tells you how to include it |

Your existing code will not block you. Checks look only at what you change, so years of history do not suddenly fail.

### Your own git hooks

- The clerk's block goes straight after the `#!` line, so an early `exit` or `exec` in your hook cannot skip it. If the clerk refuses the commit or push, your commands do not run.
- A `pre-push` hook still gets everything git sends it on standard input, and every hook still gets its arguments.
- Your `prepare-commit-msg` and `commit-msg` hooks run after the clerk's, so they can still change the message, including the lines the clerk added.
- The clerk leaves a hook unchanged, and says what to do, when the hook is not a shell script, is not executable (git ignores it) or is one file serving several hooks.

### The pre-commit framework

If you have a `.pre-commit-config.yaml`, `clerk init` leaves it alone, and **commits are not checked until you do this**:

1. Paste this under `repos:`, with its dashes in line with those of your other entries. `clerk init` prints it indented for your file. If the file says `repos: []`, take the brackets away first.

    ```yaml
    - repo: local
      hooks:
        - id: clerk-pre-commit
          name: clerk pre-commit (runs checks before each commit)
          entry: sh .clerk/bin/hook pre-commit
          language: system
          always_run: true
          pass_filenames: false
          stages: [pre-commit]
        - id: clerk-pre-push
          name: clerk pre-push (checks for conflicts and shared-core changes before push)
          entry: sh .clerk/bin/hook pre-push
          language: system
          always_run: true
          pass_filenames: false
          stages: [pre-push]
        - id: clerk-prepare-commit-msg
          name: clerk prepare-commit-msg (labels AI-assisted commits)
          entry: sh .clerk/bin/hook prepare-commit-msg
          language: system
          always_run: true
          stages: [prepare-commit-msg]
        - id: clerk-commit-msg
          name: clerk commit-msg (counts what the clerk caught, once the message is final)
          entry: sh -c 'sh .clerk/bin/hook prepare-commit-msg "$0" commit-msg'
          language: system
          always_run: true
          stages: [commit-msg]
    ```

2. Add this at the top level of the file, so that every hook is installed:

    ```yaml
    default_install_hook_types: [pre-commit, pre-push, prepare-commit-msg, commit-msg]
    ```

3. Run `git add .pre-commit-config.yaml`, then `pre-commit install`. **Everyone runs `pre-commit install` once in each clone.** It needs pre-commit 3.2 or newer; with prek, run `prek install`.

4. See it work: commit a file with a made-up key, such as the `fetch.py` of the [tutorial](../tutorials/try-it-in-10-minutes.md#watch-it-stop-a-bad-commit-2-minutes) without its comment. The commit must be refused, with `[block] secrets`. Then delete the file.

`clerk doctor` says what is still missing. A block from Clerk 0.9.0 or older refuses every commit: `clerk doctor` gives the line to put in its place.

### Where it writes

`clerk init` writes only inside the repository. In a subfolder, it sets up the repository's top folder. It writes nothing at all, says why and exits 2 when:

- **Git's hooks folder is outside the repository**, usually because `core.hooksPath` is set for the whole machine. It prints the command that gives this repository its own hooks folder. That also stops the machine-wide hooks running in this repository, so the clerk never runs it for you.
- **A file it would write is a link to somewhere outside the repository.** Links that stay inside work, such as `AGENTS.md` linked to `CLAUDE.md`.

## Audit the whole codebase once

```sh
clerk check --all
```

Large audits are summarised by rule. Add `--full` to see every finding.

## Add the pipeline

```sh
clerk init --ci github   # or gitlab, or azure
```

The GitHub and Azure files name your main branch, so that a direct push to it is checked. If Clerk cannot tell which branch that is, the file says `main`, and `clerk init` and `clerk doctor` say so, with what to do. They also say so if the file names another branch than your main one. GitLab knows the branch itself.

The GitLab and Azure templates have not yet been run on those platforms by this project. Their tests run each check script under the platform's shell, but check the result of your first run. The pipeline stays on the version of Clerk that wrote it: [Your pipeline](install.md#your-pipeline) says how to move to a newer one. Then [make the check required](make-the-check-required.md), or a failing check does not stop a merge. Before an agent pushes a branch, [keep your project's secrets from branches](keep-secrets-from-branches.md): Clerk cannot see how they are stored. See [Show findings in CI](show-findings-in-ci.md) for what each platform displays.

A new config has `require_checked = "notice"` under `[provenance]`. The push and the pipeline then name each commit with no `Clerk-Checked` line, such as one made with `git commit --no-verify`, and fail nothing. It is not proof: anyone can type the line, and an honest revert can lack it. The pull request that first adds Clerk is not covered, as main's config judges. `clerk init` never changes a config you already have: `clerk doctor` says if this is off there, and what to write once everyone and the pipeline upgrade.

## What is left for a person

An agent can run `clerk init`, but it cannot finish the set-up. From then on Clerk refuses its edits of `AGENTS.md`, `.clerk/config.toml`, `CODEOWNERS` and the pipeline. That is intended: these files hold the rules that the agent works under. A person does the rest:

1. **Check the commands in `AGENTS.md`**, and add what is missing. Clerk looks for one test command and one lint command. Add the others that your project has, such as a type check or a format check.
2. **Set `window_tokens`** under `[context]` in `.clerk/config.toml` to the size of your model's context window. Clerk cannot see that size and assumes 200,000 tokens. If the window is larger, it tells the agent to stop too early.
3. **Name an owner in `CODEOWNERS`**, if you want your code host to ask somebody to review changes to these files.
4. **[Make the check required](make-the-check-required.md)**, or a failing check does not stop a merge.

**If your main branch already has Clerk's settings**, with `ci_fail_on = "warn"`, a change that adds more than 400 lines of Clerk's own files fails on `change-size` in CI. Setting up three agents and the GitHub pipeline at once does that. Do it in two pull requests, and merge the first before you start the second:

1. One agent and the pipeline: `clerk init --agents claude --ci github`
2. The other agents: `clerk init --agents kiro,copilot`

## Apply UK public sector standards

```sh
clerk init --pack uk-public-sector
```

On an existing project, also add `packs = ["uk-public-sector"]` at the top of `.clerk/config.toml`, before any `[section]`.

## Make warnings fail

When your team is used to the clerk, run `clerk check --strict` for one run, or set `fail_on = "warn"` under `[checks]` in `.clerk/config.toml` to make warnings block everywhere. See [What fails a check](../reference/configuration.md#what-fails-a-check).

## Remove it

```sh
clerk uninstall
```

This removes Clerk's hooks and the files it generated, and your own git hooks go back to how they were. **It does not remove everything.** It lists what is still there, as far as it knows:

- **The pipeline, which still runs Clerk:** `.github/workflows/clerk.yml`, `.gitlab-ci.yml`, `azure-pipelines.yml`, `.azure/clerk-pipeline.yml`, or another that runs `clerk check`. If the check is required on your code host, lift that there first, or no change can merge. Clerk cannot see or change that setting. Then take Clerk out of the file, or delete it if it holds nothing else. `.gitlab/clerk.gitlab-ci.yml` runs only if your pipeline includes it: take out the `include` first.
- **What names `.clerk/bin/hook`,** such as Clerk's entry in `.pre-commit-config.yaml`, or a script of yours. Without that file it could refuse your commits, so the file stays. Take the line out, then run `clerk uninstall` again.
- **Files that may hold your own content:** `AGENTS.md`, `CLAUDE.md`, `.gitignore`, `.gitattributes`, `.claude/settings.json` if nothing is left in it, a skill folder with a file of yours in it, and `.clerk`, with your settings and task notes. Take Clerk's lines out, or delete the file, if you want.

Anything outside the repository, such as a machine-wide hook or the target of a link, is left alone and listed.

**In a team,** run `clerk uninstall` in each clone before that clone gets the change. Git does not share its hooks, and those of Clerk 0.9.0 or older refuse commits once `.clerk/bin/hook` is gone.

The commit that removes Clerk may get notices or a warning from a pipeline that is still there.

Then remove the package, with the tool you installed it with:

- pipx: `pipx uninstall clerk-of-works`
- pip: `pip uninstall clerk-of-works`
- uv: `uv tool uninstall clerk-of-works`
- mise: `mise unuse -g pipx:clerk-of-works`
