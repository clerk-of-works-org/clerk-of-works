---
title: "Show findings in CI and code review"
description: "Show findings in GitHub, GitLab, Azure DevOps and Jenkins."
icon: lucide/git-pull-request
---

The clerk only needs git, so it works the same on any hosting platform. Only the way findings are displayed differs. Start with `clerk init --ci <platform>`, which writes a ready-made pipeline that runs `clerk check`, `clerk deps` and `clerk scan` on every pull request. A failing check stops a merge only once you [make it required](make-the-check-required.md).

## GitHub

`clerk init --ci github` adds a workflow that runs the checks, a lookup of each new package, a Semgrep scan of changed code and a [zizmor](https://docs.zizmor.sh) check of any workflow file the change touches.

To show findings on the pull request's changed lines, upload SARIF to code scanning. Code scanning is free on public repositories; private ones need GitHub Advanced Security.

```yaml
permissions:
  security-events: write
steps:
  # ... checkout and install as usual
  - run: clerk check --base origin/main --format sarif > clerk.sarif || true
  - uses: github/codeql-action/upload-sarif@536ab0cf61cdc964bbc218ac93b5274e7c297b2c # v4.39.7
    with:
      sarif_file: clerk.sarif
```

Keep the plain `clerk check` step as well, so blocking findings still fail the build.

To check every workflow file once, not just changed ones: `pip install zizmor`, then `zizmor .github/workflows`.

## GitLab

`clerk init --ci gitlab` adds a merge request job that writes a Code Quality report (`clerk check --format codequality`), so findings appear in the merge request's Code Quality widget on every GitLab tier. GitLab Ultimate can also ingest SARIF.

This project has not yet run the GitLab template on GitLab. Its tests run the job's check script with `sh -e`, as the runner does, but check the result of your first merge request.

To show diff coverage in the merge request too, add your Cobertura report as `artifacts:reports:coverage_report`.

## Azure DevOps

`clerk init --ci azure` adds a pipeline that publishes SARIF in the `CodeAnalysisLogs` artifact, which the SARIF SAST Scans Tab extension displays. For Azure Repos, make it a build validation policy on `main` so it runs on every pull request.

This project has not yet run the Azure template on Azure Pipelines. Its tests run the check script with bash, as Azure does, but check the result of your first run.

## Jenkins and other CI

Write JUnit XML, which Jenkins (`junit 'clerk.xml'`), GitLab and Azure DevOps display as test results:

```sh
clerk check --base origin/main --format junit > clerk.xml
```

## What a push is checked against

A pull or merge request is compared with its target branch. A push to main is compared with the commit from before it, where the host names one. A key that the same push took out again is not found:

| Host         | A push of several commits                                                      |
| ------------ | ------------------------------------------------------------------------------ |
| GitHub       | All of them are checked                                                        |
| GitLab       | All of them are checked. GitLab may cancel a waiting pipeline for a newer push |
| Azure DevOps | Only the last one, with a warning on the run: Azure names no earlier commit    |

**When a push fails because its start is not known.** On GitHub and GitLab, this happens at the first push to main, and when a force push removed the old commits. The last commit was checked; the ones before it were not. Check them yourself, from the last commit that you know was checked. In a new project there is none: run `clerk check --all` and `clerk scan --all` instead, and look at the packages yourself, as `clerk deps` has no `--all`. The first commit of all has nothing before it, so there Clerk fails with `not-checked`.

```sh
clerk check --base <the last commit that was checked>
clerk deps --base <the last commit that was checked>
clerk scan --base <the last commit that was checked>
```

If they pass, there is nothing to fix. That run stays red, and the next push has a known start. A run started by hand or on a schedule checks the last commit only, says so and passes, even after a push that failed.

A pipeline you already have does not change: on a push, it checks the last commit only.

## Look up new packages

The pipelines from `clerk init --ci` run `clerk deps`, which fails on an added package that does not exist, and on one it [could not look up](../explanation/how-the-checks-work.md#dependencies). It needs the network. A pipeline you already have does not change, so add the line yourself, after `clerk check`. First read what to do about [private packages](work-on-a-restricted-network.md#private-packages).

GitHub, as a step of its own. If the start of a push is not known, it compares with the commit before the last one:

```yaml
- name: Package lookup
  if: ${{ !cancelled() }}
  env:
    BASE_REF: ${{ github.base_ref }}
    PUSH_BEFORE: ${{ github.event.before }}
  run: |
    if [ -n "$BASE_REF" ]; then
      base="origin/$BASE_REF"
    elif git cat-file -e "$PUSH_BEFORE^{commit}" 2>/dev/null; then
      base="$PUSH_BEFORE"
    else
      base="HEAD~1"
    fi
    clerk deps --base "$base"
```

GitLab and Azure, in the script that runs `clerk check --base "$BASE"`: `clerk deps --base "$BASE"`.

## Let every check run in a pipeline you already have

In a pipeline from Clerk 0.11.0 and older, the first check that fails keeps the later ones from running. You mend one thing, and only then meet the next. New pipelines run every check, and still fail if any of them failed. Clerk never rewrites a pipeline that is there, so change yours by hand.

**GitHub.** Add this line to each of the steps `Check changes`, `Package lookup`, `Security scan` and `Workflow security`, and to the step that runs your linter, if it is in the same job:

```yaml
if: ${{ !cancelled() }}
```

Never use `continue-on-error` for this: the job would then pass although a check failed.

**GitLab and Azure.** All checks are in one script there, so they show one result. The last line of the script's log names what failed, after `clerk: failed, or could not run:`. Put these lines in place of those from the second `clerk check` to `clerk scan`, indented like the lines they replace:

```sh
failed=""
clerk check --base "$BASE" || failed="$failed, clerk check"
clerk deps --base "$BASE" || failed="$failed, clerk deps"
pip install --quiet semgrep==1.189.0 || failed="$failed, pip install semgrep"
clerk scan --base "$BASE" || failed="$failed, clerk scan"
if [ -n "$failed" ]; then
  echo "clerk: failed, or could not run: ${failed#, }"
  exit 1
fi
```

- Leave what follows `clerk scan` as it is. On GitLab, it fails a push whose start is not known.
- If you switched on your linter there, keep its line in the block, before the last `if`, and end it with `|| failed="$failed, your linter"`.
- The lines need `BASE`, which the script from `clerk init` sets further up.
- A pipeline from Clerk 0.10.0 and older has no `clerk deps` and no `Package lookup` step. The block adds that check, so read [Look up new packages](#look-up-new-packages) first, or leave its line out.

## Make warnings fail pull requests

New projects get `ci_fail_on = "warn"` under `[checks]`: in CI, warnings fail a pull request too, but only for what the change itself does, such as a line it adds or an assertion it takes out, so existing code never blocks anyone, while local commits stay gentle. The warnings of `clerk scan` and `clerk deps` count too, such as a package first published last week. Set it to `"block"` if only blocking findings should fail, or set `fail_on = "warn"` to apply it everywhere, including commits and the agent's stop guard. See [What fails a check](../reference/configuration.md#what-fails-a-check) for how the clerk detects CI.

## Run your own linters

The clerk does not replace your linter or type checker. `clerk init --ci` writes your project's detected lint command into the pipeline, ready to switch on once the job installs your tools, and `clerk doctor` warns if none of your pipelines runs a linter or type checker.

## Add the task summary

`clerk task summary` writes task progress, the AI-assisted share and accepted findings as Markdown. It lists what a person should review, such as a change to a protected file, and each accepted finding in full, with what accepted it and the reason given, so a reviewer sees them in one place. A branch that edits the job that runs it [can hide them](../reference/checks.md#changes-to-what-judges-a-change). The pipelines from `clerk init --ci` add it to each run's summary, which gives reviewers and assurance teams the evidence without extra work.
