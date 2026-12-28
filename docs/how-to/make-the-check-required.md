---
title: "Make the check required"
description: "Stop a merge when Clerk's check fails, on GitHub, GitLab and Azure DevOps."
icon: lucide/lock
---

A pipeline that runs `clerk check` shows a failure. It stops a merge only if your code host requires it, and Clerk cannot see that setting. Add the pipeline first, with [`clerk init --ci`](set-up-a-project.md#add-the-pipeline), merge it and let it run once. You need to be an administrator of the repository.

The steps below are from memory: the hosts' own documentation could not be reached when this page was written, so names in the menus may differ. Whether your plan includes the setting was not checked either. [See that it holds](#see-that-it-holds) is the real test.

## GitHub

Tried on this project's own repository, which requires the check `clerk` on `main` through a ruleset. The setting was read from GitHub's API; nobody clicked through these steps for this page.

1. Open **Settings**, **Rules**, **Rulesets**, and make a new branch ruleset.
2. Set its enforcement to **Active** and its target to the default branch.
3. Turn on **Require status checks to pass** and add the check `clerk`, the name of the job.
4. Leave the bypass list empty, or the people on it can merge anyway.

## GitLab

These steps were not tried.

1. Open **Settings**, **Merge requests**, and find **Merge checks**.
2. Turn on **Pipelines must succeed** and save.

This requires the whole pipeline, so the `clerk` job must not have `allow_failure`.

## Azure DevOps

These steps were not tried. They are for Azure Repos.

1. In **Pipelines**, create a pipeline from the file: `azure-pipelines.yml`, or `.azure/clerk-pipeline.yml` if you had a pipeline already.
2. Open **Project settings**, **Repositories**, your repository, **Policies**, then the policies of `main`.
3. Under **Build validation**, add that pipeline, with the trigger **Automatic** and the requirement **Required**.

## See that it holds

1. On a new branch, add a file with a made-up key, such as the `fetch.py` of the [tutorial](../tutorials/try-it-in-10-minutes.md#watch-it-stop-a-bad-commit-2-minutes), without its comment. Never use a real key.
2. Clerk's hook refuses that commit, as it should. Make the file in your code host's web editor instead, which runs no hooks.
3. Open a pull request. The check must fail, and **the merge must be blocked**. If you can still merge, the check is not required.
4. Close the pull request and delete the branch.

A required check does not stop a change that edits the pipeline file which runs the check, as the host usually takes that file from the branch. Have a person review every change to it. [What the clerk does not claim](../explanation/threat-model.md#what-the-clerk-does-not-claim) lists the other limits.
