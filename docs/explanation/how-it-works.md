---
title: "How the clerk works"
description: "Why the same checks run in agent hooks, git hooks and CI."
icon: lucide/layers
---

The clerk is a set of deterministic checks that run in three places: inside the agent as it works, before each commit and push, and in CI once you add it. This page explains why it is built that way and what that means for how you use it.

## Three layers, one set of checks

Most checks run in every layer. Each catches what the one before it missed.

| Layer           | When it runs                                                           | What it is for                                                             | If it is missing                                                                                    |
| --------------- | ---------------------------------------------------------------------- | -------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------- |
| **Agent hooks** | Before and after each agent action, and when the agent says it is done | Early feedback, so the agent fixes problems while it still has the context | The agent works without guardrails; commits, and CI if you added it, still check what a change adds |
| **Git hooks**   | On each commit, push and commit message                                | A person's last check before work is shared                                | CI, if you added it, still checks what the branch adds                                              |
| **CI**          | On every pull request                                                  | Shows whether what the branch adds passes                                  | Nothing shows what the hooks missed                                                                 |

Agent hooks and git hooks **fail open**: if the clerk is not installed, or has a bug, they say so and let you carry on. A teammate who has not installed the clerk is never locked out. CI does not depend on anyone's machine, so set it up first if you can only do one thing.

The commit hook and CI read what actually changed. The agent hooks read commands before they run, so they see less. [Runtime guards](runtime-guards.md) explains the difference. No layer enforces anything by itself: the hooks can be got round on the machine, and CI shows a failed check. Only your code host's rules stop a merge. [What the clerk protects](threat-model.md) says what to set up.

A change to a tracked file is read the same way at commit, in CI, by `clerk check --worktree` and when the agent stops: git's own list of changed files, then each file's content as git stores it. For the working folder, the clerk puts that content in a temporary copy of git's index, so your repository does not change. A new file that git does not track yet is read from disk.

## Red lines

A few rules are red lines, which nobody can accept with `clerk accept`: secrets, forbidden files (such as `.env`), protected paths (the clerk's own config and your CI files) and hook bypasses such as an agent accepting its own finding. While an agent works, its edit tools are refused a protected path, and a shell command that changes one is [reported after it ran](runtime-guards.md#changes-to-protected-files-and-git-hooks). At commit and in CI a change to one is [named for a person to review](../reference/checks.md#changes-to-what-judges-a-change), whoever made it. An exception is a `clerk:allow-secret` comment in the change, or a file listed in the clerk's config. A force push to main is not one of these rules: your hosting platform's branch rule refuses it, if you have turned the rule on.

Everything else can be tuned in `.clerk/config.toml`, and a person can accept a wrong finding once, on record, with `clerk accept <id>`. An agent seen running it is refused. [Why exceptions work this way](exceptions.md) explains the reasoning.

## Only what changes

The clerk judges only what a change adds. Existing code never blocks you, so you can add it to a large old codebase on day one. This also means a healthy project-wide number, such as overall coverage, cannot hide an untested new feature.

## Checks are code, not model calls

Every check is a script, so it is fast, gives the same answer every time and costs almost no tokens. Each finding names the file, line, rule and fix in one line, so the agent can act on it without rerunning anything. No gate depends on a model judging its own work. [Design principles](design-principles.md) covers this in more detail.

## Talk to your agent, not the terminal

You don't have to learn the commands. The clerk is built so that people work in plain language and agents run the commands. `AGENTS.md` and the skills teach the agent which commands to run and when, and the hooks run the checks whether or not anyone remembers them.

In practice you give short instructions and the agent does the rest:

| You say                    | The agent does                                                                                                                                                                                                   |
| -------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| "Pick up issue 88"         | Reads the issue and its comments, starts a task, writes a failing test, fixes it, runs `clerk check --base origin/main` and the evals, follows the self-review skill, and opens a pull request with the evidence |
| "Review PR 99"             | Checks out the branch, reruns the evidence, probes the risky cases, and leaves line-by-line comments. Best done by a second agent session that didn't write the code                                             |
| "Rereview"                 | Checks what changed since its last review, resolves fixed comments, and raises anything new                                                                                                                      |
| "Is PR 99 ready to merge?" | Checks CI is green, the branch merges cleanly, and reports whether it is ready for a human to merge                                                                                                              |
| "Why was that blocked?"    | Runs `clerk explain <rule>` and tells you                                                                                                                                                                        |
| "Release the next version" | Assembles the changelog, bumps the version and opens the release pull request                                                                                                                                    |

You are accountable for the code, so you decide how much to hand over. A person merges: the accountable human reviews an exact revision and decides it goes in. Agents prepare the evidence, confirm CI is green and the branch merges cleanly, and report when a pull request is ready, but they do not merge. This is enforced by the platform (branch protection rules and who holds merge rights), not by the clerk. A few other decisions also stay with a person: accepting a wrong finding, approving shared-core changes and widening a task's scope. The clerk refuses an agent that runs `clerk accept`, `clerk approve` or `clerk task scope`, or whose edit tool names the clerk's config or CI files. These refusals stop an agent doing it in passing, not one that hides what it is. Most changes to those files by a shell command are reported after it ran. So your approval of the pull request is still the control. [People-only commands](runtime-guards.md#people-only-commands) lists the limits.

## It does not replace your linter

The clerk checks the things linters miss: secrets, test weakening, scope violations and AI-specific mistakes. Run your project's linter and formatter as usual.
