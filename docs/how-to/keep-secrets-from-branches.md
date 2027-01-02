---
title: "Keep secrets from branches"
description: "Keep a project's secrets where an agent's branch cannot read them, and see that it holds."
icon: lucide/key-round
---

**An agent that can push a branch can read a repository secret.** A workflow on that branch runs at the push, before anybody approves or merges it. Clerk names the changed workflow, and cannot stop the run. Do this before you let an agent push.

Clerk cannot see how your code host stores secrets, so no check of Clerk's covers this page.

## GitHub

Keep each secret in an environment that only your main branch may use. In [a trial](https://github.com/clerk-of-works-org/clerk-of-works/issues/579) on 30 December 2026, on a public repository, a person set this up and an agent's branch got nothing. Nobody had clicked through the steps as they are written here when this page was written, and names in the menus may differ.

You need to be an administrator of the repository. No agent may be one, and an agent that works with your own login is one.

1. Open **Settings**, **Environments**, **New environment**, and name it, such as `production`.
2. Under **Deployment branches and tags**, choose **Selected branches and tags** and add one branch rule, with the name of your main branch, such as `main`. Do not choose **Protected branches only**: while no branch has a protection rule, it lets every branch in.
3. Where the secret was issued, make a new value. Add it under **Environment secrets**. Any branch could read the old value.
4. In the workflow, add `environment: production` to the job that needs the secret. Let that job run on your main branch only, such as with `if: github.ref == 'refs/heads/main'`, as GitHub refuses it on any other. Merge this, and see that the job works.
5. Open **Settings**, **Secrets and variables**, **Actions**, and delete the repository secret. Look at the organisation's secrets there too: a branch can read each one that is shared with this repository.
6. Where the secret was issued, cancel the old value. Until then, whoever read it can still use it.
7. Protect your main branch: a pull request and a person's approval for every change. Whoever can push to it can read the secret.

If tests on branches need a secret, give them one of their own that opens nothing of value, and treat it as read.

Which repositories have this, as a web search quoted GitHub's documentation on 1 January 2027. The pages themselves could not be opened.

| Repository | Plan                    | Environments with a branch rule |
| ---------- | ----------------------- | ------------------------------- |
| Public     | Every current plan      | Yes                             |
| Private    | Free                    | No                              |
| Private    | Pro, Team or Enterprise | Yes                             |

If yours has none, keep the secret out of GitHub, and run the job that needs it where no branch's workflow can.

## See that it holds

Use a made-up secret, never a real one. First add `TRY_SECRET` to the environment, with any made-up value.

1. On a new branch, add `.github/workflows/secret-try.yml` and push it:

    ```yaml
    name: secret-try
    on: push
    permissions: {}
    jobs:
      asks:
        runs-on: ubuntu-latest
        environment: production
        env:
          VALUE: ${{ secrets.TRY_SECRET }}
        steps:
          - run: if [ -n "$VALUE" ]; then echo "there"; else echo "empty"; fi
      does-not-ask:
        runs-on: ubuntu-latest
        env:
          VALUE: ${{ secrets.TRY_SECRET }}
        steps:
          - run: if [ -n "$VALUE" ]; then echo "there"; else echo "empty"; fi
    ```

2. On the branch, GitHub must refuse to start `asks`, and `does-not-ask` must say `empty`. If either says `there`, a branch can read the secret.

3. **The control:** merge it. On your main branch, `asks` must say `there`. If it says `empty`, the secret is not in the environment, and the second step showed nothing. GitHub may list this run as a deployment.

4. Delete the file, the branch and `TRY_SECRET`.

This shows that the environment holds. It says nothing of your real secrets: under **Settings**, **Secrets and variables**, **Actions**, none of their names may be left among the repository's or the organisation's secrets.

## GitLab

Not tried. As a web search quoted GitLab's documentation: a CI/CD variable marked **Protect variable** reaches only pipelines on protected branches and tags. Merge request pipelines can be allowed to read it too, if the source and the target branch are both protected. **Masked** only hides a value in the log, and keeps it from no branch.

## Azure DevOps

Not tried. As a web search quoted Microsoft's documentation: put the secret in a variable group, and add the check **Branch control** to that group, with your main branch as the only one allowed. The pipeline then has to name the group. Such a check is set on the website and not in the pipeline's file, so a branch cannot take it out.

## Clerk's own key

Only a pipeline that installs Clerk from a private copy has `CLERK_SSH_KEY`. It has to run on branches, so leave the key where they can read it: in no environment for the main branch, not with **Protect variable** on GitLab, and not behind **Branch control** on Azure DevOps. Where the key comes empty, as for a pull request from a fork, the pipeline that Clerk wrote installs the public Clerk and does not say so. Treat the key as read by every branch:

- Let it read that one copy, and write nothing. A deploy key without write access does both.
- Keep nothing in that copy but Clerk.
- Or use no key: point pip at a package mirror, as [Work on a restricted network](work-on-a-restricted-network.md#install-the-clerk-in-ci-from-a-private-mirror) says.

## What this does not do

- **It does not hold once a change is merged.** A workflow on your main branch can use the secret, so review every change to a workflow.
- **It does not cover a workflow on your main branch that runs a branch's code,** such as one on `pull_request_target` or `workflow_run`. That code runs beside the secret.
- **It does not cover access without a stored secret,** such as a cloud role that trusts the whole repository, or a key that lies on your own runner. Limit the role to your main branch, and keep keys off such a runner.
- **It does not cover the `GITHUB_TOKEN` that each run gets.** A branch's workflow can ask for more rights for it.
- **It does not stop an agent sending out what it can already read,** such as a key on its own machine.
