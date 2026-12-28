# Card for #198: CI looks up whether a package that a change adds exists
**Outcome.** The pipelines that `clerk init --ci` writes run `clerk deps` as a step. It fails on a package that does not exist, and on one it could not look up.

Start: when merged
Merge: Ryan

| A pull request adds | Now, in CI | After |
| --- | --- | --- |
| an invented package | passes | fails, with file, line and fix |
| one that only a lockfile names | passes | fails |
| any package, while the registry is down or wants a login | passes | fails: `not looked up` |
| a package first published last week | passes | a warning, which fails where yours do |
## Must never happen
- **N1.** "Could not look" is shown as clean.
- **N2.** A private name goes to another registry when `[deps]` names yours.
- **N3.** A branch softens the settings it is judged by, as it can today.
- **N4.** `clerk check` needs the network.
## Decisions for Ryan
**Merging takes the advice, (a), in all.**
1. **Private packages.** Naming your registry is not enough: the lookup cannot sign in. (a) **A new list, `[deps] known`, that a person fills:** those names are never looked up, and the log says so. A name already in the file is not looked up again. Worse: an invented name merged earlier stays quiet. (b) No list: a private package can block for good.
2. **No answer from the registry?** (a) **The job fails,** as when the security scan does not run. Worse: an outage stops merges that add packages. Other people's own `clerk deps` jobs turn stricter too. (b) It warns: green where only blocks fail.
3. **Which lockfiles?** (a) **uv, Poetry, PDM, Cargo and npm now.** A changed `yarn.lock`, `pnpm-lock.yaml` or other unread one gets a green notice that names it; the rest needs an issue of its own. (b) All at once: too much for one build.
## What this cannot do
- **Undo an install.** A package that an agent installed has already run by the time CI looks.
- **Tell a squatted name from a real one** once it is over 30 days old.
- **Know a private registry named only in `.npmrc`, `pyproject.toml` or `requirements.txt`.** Unless a lockfile shows it, the name goes to the public one.
- **Change a pipeline you already have.** The docs say which line to add.
- **Promise GitLab and Azure.** Tests run their scripts, never on the platforms.

## For the engineer
```loop-build
engineer: settings
reviewer: settings
size: warn 620, block 750
first-line: Closes #198
files: src/clerk_of_works/deps.py, src/clerk_of_works/locks.py, src/clerk_of_works/cli.py, src/clerk_of_works/config.py, src/clerk_of_works/rules.py, src/clerk_of_works/templates/github-workflow.yml, src/clerk_of_works/templates/gitlab-ci.yml, src/clerk_of_works/templates/azure-pipelines.yml, src/clerk_of_works/templates/config.toml, docs/how-to/show-findings-in-ci.md, docs/how-to/work-on-a-restricted-network.md, docs/reference/configuration.md, docs/reference/checks.md, docs/reference/commands.md, docs/explanation/architecture.md, docs/explanation/how-the-checks-work.md, changelog.d/198.added.md, tests/test_card_198.py, tests/test_deps.py, tests/test_ci_platforms.py, .clerk/state/198/
```
Size counts all but tests. My throwaway version changed 442 lines without docs, 87 of them a new `locks.py`. In `tests/test_card_198.py` only the marks come off; in the other two test files add tests and change none. Any other file: stop and ask. If Ryan chose anything but (a), stop and ask.
### What counts as added
- **A name that the base's version of the same file does not list as a registry package.** Compare PyPI names as PyPI does (`Foo_Bar` is `foo-bar`), and look each up once. *Why:* a new version of a private package is honest work.
- **Read whole, new and old:** `uv.lock`, `poetry.lock`, `pdm.lock`, `Cargo.lock` with `tomllib`; `package-lock.json`, `npm-shrinkwrap.json` and `package.json` with `json`. The other manifests keep today's line reader. The finding gives the line that names the package.
- **From no registry, so not asked about and not mentioned:** in a lockfile a package from git, a path, a link or the workspace (in `Cargo.lock`, one without `source`); in `package.json` a spec such as `file:`, `workspace:` or `git`. `npm:real@1` means `real`. Leave the offline checks' reader of `package.json` alone.
- **Named with a `notice`, as unread:** `yarn.lock`, `pnpm-lock.yaml`, `bun.lock`, `bun.lockb`, `.terraform.lock.hcl`, `pylock.toml`, `Pipfile`, `Gemfile`, `composer.json` and their lockfiles. Not `go.sum`: `go.mod` names every module. A lockfile that should be read and cannot be, npm's version 1 included, is "could not look".
### What is said, and what fails
- **All stays under `dependency-missing`,** with the fixed words `not looked up: `, then the package or file and the reason. No new rule.
- **Could not look** is any answer but a 404, a 410 or a registry's own data: 401, 5xx, no connection, cut short, not JSON, JSON of another shape, `{}`, an unreadable date. Never a traceback. It is a `block` in CI with `--base`, whatever `[checks]` says, and a `warn` elsewhere, as `clerk scan` does (`required`). The agent's hook and the push step keep today's `warn`.
- **Left out on purpose** is a `notice`, and passes: a known name, one from git or a URL in a manifest, a Terraform address on another host.
- **The last line:** `all found` only if nothing was left out; else `N added packages found, M not looked up`; with nothing added, that no package was added in the files the clerk reads. With `dependency-missing = "off"`: `no package was looked up`, exit 0.
- **`dependency-new`** follows `fail_on` and `ci_fail_on` through `_fail_on`, so `clerk deps` outside CI now fails on warnings where `fail_on = "warn"`.
- **Messages** name the registry's host and never the whole address: it may hold a login. The fix for a missing or unasked package names `[deps] known`.
### Who is asked
- **Settings come from the base,** as in `_scan` (N3). If the branch's own `[deps]` differs from the base's and it adds a package, ask nobody and fail with `not looked up: `, naming `[deps]`: merge that change first, alone. *Why:* the base may still name the public registry (N2).
- **`[deps] known`** is a list of globs, `[]` by default, in any case, for every registry. It is also read by the agent's hook.
- **Never follow a redirect to another scheme, host or port** (N2). One on the same host is fine: PyPI does that for names.
- **A lockfile that names another registry's host:** if `[deps]` names a registry for that kind, ask that one. If it is still the default, ask nobody: could not look, naming the host and the setting. Public hosts are `pypi.org`, `files.pythonhosted.org`, `registry.npmjs.org`, `registry.yarnpkg.com`, `index.crates.io`, and `github.com` for crates.
- **Eight at a time,** and after ten failures at one registry ask it no more: one finding counts the rest. *Why:* a new lockfile can add hundreds, at up to 10 seconds each.
### Pipelines and docs
- **After `clerk check`, before the scan.** GitHub: a step of its own, `Package lookup`, for pull requests and pushes. GitLab and Azure: a line in the same script, as `clerk scan` is. Their "not yet run" notes stay.
- **Docs:** the line to add to an existing pipeline, for each platform; that it needs the network; `known`, and that `[deps]` must be merged first; what fails; every limit above. `clerk explain dependency-missing` covers "could not look". The changelog says that `clerk deps` got stricter.
### Tests
- **No test shows** the docs, the real registries, Go or Terraform lookups, or `clerk explain`. The pipeline test does not run on Windows; the others should, but only the unmarked one has. Run by hand and paste: an invented and a real package against PyPI and npm.
