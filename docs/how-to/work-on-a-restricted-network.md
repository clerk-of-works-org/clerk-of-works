---
title: "Work on a restricted network"
description: "Use the clerk behind a proxy, with package mirrors and offline security rules."
icon: lucide/network
---

The clerk's core needs no network. Three things reach out: registry lookups for new packages, the update check and the Semgrep scan. The first two give up after a short wait when offline. The Semgrep scan can wait until `[security] timeout`, 600 seconds by default. Each says so. This page covers proxies, private mirrors and offline security rules.

## Use a proxy or TLS inspection

Many government networks send traffic through a proxy that inspects TLS with the department's own root certificate. Point each tool at your proxy and at a certificate bundle that includes that root (ask your network team for the file):

| What                 | Used by                                                            | Setting                                                                                                |
| -------------------- | ------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------ |
| Registry lookups     | `clerk deps` and the agent's install check                         | `HTTPS_PROXY` and `NO_PROXY`, and `SSL_CERT_FILE` for the bundle. These are Python's standard settings |
| Update check         | `clerk doctor` and the daily check, which ask git for release tags | git's own settings: `git config --global http.proxy ...` and `http.sslCAInfo`, or `GIT_SSL_CAINFO`     |
| Installing the clerk | `pip install`                                                      | `pip config set global.cert /path/to/bundle.pem` and `global.proxy`, or `PIP_CERT`                     |
| Security scan        | `clerk scan` (Semgrep)                                             | If it still cannot reach semgrep.dev, use local rule files, as below                                   |

Never turn certificate checking off to make a tool work. That hides the inspection proxy and anything pretending to be it.

## Look up packages in a mirror

`clerk deps` and the agent's install check ask public registries by default. If you use a mirror such as Artifactory, set its URLs under `[deps]` in `.clerk/config.toml`: `pypi_url`, `npm_url`, `crates_url`, `go_proxy` and `terraform_registry`. See [Configuration](../reference/configuration.md#sections).

In CI, a package that could not be looked up fails the job: the registry does not answer, wants a login, or sends the lookup to another host. So does a job of your own that runs `clerk deps` without `--base`.

### Private packages

A lookup cannot sign in. List the names of private packages, and nobody is asked about them:

```toml
[deps]
known = ["acme-*", "@acme/*"]
```

- **Merge `[deps]` first, in a change of its own.** A branch is judged by the settings of its base, so one that changes `[deps]` and adds a package fails.
- **Do not name a registry that serves only private packages.** Every public package would then be missing. Leave the default, and use `known`.
- **A name that is already in the file** is not looked up again, so an invented one that was merged earlier stays quiet.

## Scan with local security rules

`clerk scan` uses Semgrep's OWASP rule set from semgrep.dev by default. If your network blocks that, keep rule files in the repository (for example `.clerk/semgrep/rules.yml`, written in [Semgrep's rule format](https://semgrep.dev/docs/writing-rules/overview)) and list them in config:

```toml
[security]
semgrep_configs = [".clerk/semgrep/rules.yml"]
```

In CI, a scan that did not run or did not finish fails the job, whatever `fail_on` and `ci_fail_on` say. That means Semgrep is missing, cannot start, times out, exits with an error (which is what happens when the rules cannot be fetched) or prints no report. Anywhere else, the push hook's `scan` step included, the same problem is a warning, which fails `clerk scan` only where `fail_on = "warn"`. Two other results:

- **A scan that finished but lists errors**, such as a file Semgrep could not read, warns. In CI that fails where `ci_fail_on` or `fail_on` is `"warn"`. A person can [accept it](handle-a-wrong-finding.md#a-file-the-security-scan-cannot-read).
- **A change with nothing to scan** passes in CI, with or without Semgrep: only deleted files, pictures or renamed documents. A change that only deletes lines of code is scanned, as that can make a flaw too.

This is a change in behaviour. A CI job of your own that runs `clerk scan` without Semgrep now fails until the job installs it (`pip install semgrep`). The pipelines `clerk init --ci` writes already do.

If your network blocks semgrep.dev, use local rule files, as above. `clerk scan --base` reads the config of the base branch, so the pull request that first adds `semgrep_configs` is still judged without it and its scan still fails. Someone who can merge it has to decide to do so; later pull requests use the local rules.

Telemetry is always off.

## Install the clerk in CI from a private mirror

The pipelines `clerk init --ci` creates install the clerk over HTTPS, which needs no setup. If your department keeps a private mirror of the repository, give the pipeline read-only SSH access to it instead:

1. Make a key pair just for this: `ssh-keygen -t ed25519 -N "" -C clerk-ci -f clerk-ci`.
2. On your mirror of the repository, add `clerk-ci.pub` as a **deploy key**, with write access left off.
3. In your project, add the contents of `clerk-ci` as a secret called `CLERK_SSH_KEY`: a repository secret on GitHub, a masked CI/CD variable on GitLab, or a secret pipeline variable on Azure DevOps. Every branch can read it, so let it open nothing but that copy, and do not limit it to your main branch: see [Clerk's own key](keep-secrets-from-branches.md#clerks-own-key).
4. Delete both key files from your machine.
5. In the pipeline file, set `CLERK_REPO` to your copy, for example `github.com/your-org/clerk-of-works`. The copy needs the release tag that `CLERK_REF` names, such as `v<version>`.

When the secret is present, the pipeline installs the tag `CLERK_REF` over SSH from `CLERK_REPO`. It trusts only GitHub's published host keys, fetched over HTTPS from `api.github.com/meta`, never whatever key the server first offers. If that lookup fails, the install stops rather than continuing unchecked. The lookup is unauthenticated, so very busy shared runners could occasionally hit GitHub's rate limit; a rerun fixes it.

Without the secret, the pipeline runs `pip install "$CLERK_PACKAGE"` (default `clerk-of-works==<version>`, the version that wrote the pipeline), so it installs through whatever package mirror pip is configured to use. The mirror must hold that version. Change `CLERK_PACKAGE` to name another version or a different requirement: see [Your pipeline](install.md#your-pipeline).
