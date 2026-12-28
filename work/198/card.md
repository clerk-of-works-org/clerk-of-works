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
- **N3.** A branch softens the settings it is judged by, as it can today. (Not in the request.)
- **N4.** `clerk check` needs the network.
## Decisions for Ryan
**Merging takes the advice, (a), in all.**
1. **Private packages.** Naming your registry is not enough: the lookup cannot sign in. (a) **A new list, `[deps] known`, that a person fills:** those names are never looked up, and the log says so. A name already in the file is not looked up again. Worse: an invented name merged earlier stays quiet. (b) No list: a private package can block for good.
2. **No answer from the registry?** (a) **The job fails,** as when the security scan does not run. Worse: an outage stops merges that add packages. Other people's own `clerk deps` jobs turn stricter too, and must name `--base`. (b) It warns: green where only blocks fail.
3. **Which lockfiles?** (a) **uv, Poetry, PDM, Cargo and npm now.** A changed `yarn.lock`, `pnpm-lock.yaml` or other unread one gets a green notice that names it; the rest needs an issue of its own. (b) All at once: too much for one build.
## What this cannot do
- **Undo an install.** A package that an agent installed has already run by the time CI looks.
- **Tell a squatted name from a real one** once it is over 30 days old, or a new Go module from an old one.
- **Know a private registry named only in `.npmrc`, `pyproject.toml` or `requirements.txt`.** Unless a lockfile shows it, the name goes to the public one.
- **Change a pipeline you already have.** The docs say which line to add.
- **Promise GitLab and Azure.** Tests run their scripts, never on the platforms.

## For the engineer
```loop-build
engineer: settings
reviewer: settings
size: warn 700, block 850
first-line: Refs #198
files: src/clerk_of_works/deps.py, src/clerk_of_works/locks.py, src/clerk_of_works/cli.py, src/clerk_of_works/config.py, src/clerk_of_works/rules.py, src/clerk_of_works/templates/github-workflow.yml, src/clerk_of_works/templates/gitlab-ci.yml, src/clerk_of_works/templates/azure-pipelines.yml, src/clerk_of_works/templates/config.toml, docs/how-to/show-findings-in-ci.md, docs/how-to/work-on-a-restricted-network.md, docs/reference/configuration.md, docs/reference/checks.md, docs/reference/commands.md, docs/explanation/architecture.md, docs/explanation/how-the-checks-work.md, changelog.d/198.added.md, tests/test_card_198.py, tests/test_deps.py, tests/test_ci_platforms.py, .clerk/state/198/
```
Size counts all but tests. My throwaway version changed about 515 lines without docs, 130 of them a new `locks.py`. In `tests/test_card_198.py` only the marks come off; in the other two test files add tests and change none. Any other file: stop and ask. If Ryan chose anything but (a), stop and ask.
### What counts as added
- **A name that the same file, as it was where the branch began (`entry.old_id`), does not list as a registry package.** Where that old file cannot be read, every name counts. Compare PyPI names as PyPI does (`Foo_Bar` is `foo-bar`), and look each up once. *Why:* a new version of a private package is honest work.
- **Read whole, new and old:** `uv.lock`, `poetry.lock`, `pdm.lock`, `Cargo.lock`, `pyproject.toml` and `Cargo.toml` with `tomllib`; `package-lock.json`, `npm-shrinkwrap.json` and `package.json` (its four dependency tables, not `overrides`) with `json`. *Why:* the line reader misses single quotes, `[dependencies.name]` tables and one-line files, and then says that nothing was added. Go and Terraform keep it, and so do the offline checks for all files: change nothing there.
- **Requirements** are `*requirements*.txt` and `.in`, `constraints*`, and what lies in a `requirements/` folder. The finding gives the line that names the package.
- **In npm's lockfile** an entry's `name` wins over its path (an alias), and a `node_modules/` entry with neither `resolved` nor `link` is a registry package.
- **From no registry, so not asked about and not mentioned:** in a lockfile a package from git, a path, a link or the workspace (in `Cargo.lock`, one without `source`); in a manifest `workspace`, and in `package.json` also `file:` and `link:`. `npm:real@1` means `real`, and `package = "real"` in `Cargo.toml` too.
- **Named with a `notice`, as unread:** `yarn.lock`, `pnpm-lock.yaml`, `bun.lock`, `bun.lockb`, `.terraform.lock.hcl`, `pylock.toml`, `Pipfile`, `Gemfile`, `composer.json` and their lockfiles. Not `go.sum`: `go.mod` names every module. A file that should be read and cannot be, npm's lockfile version 1 included, is "could not look".
### What is said, and what fails
- **All stays under `dependency-missing`,** with the fixed words `not looked up: `, then the package or file and the reason. For one that was not answered, `not looked up: could not check `, as `tests/test_deps.py` reads those last words. No new rule, and `clerk accept` does not apply.
- **Could not look** is any answer but a 404, a 410 or a registry's own data: 401, 5xx, no connection, cut short, not JSON, JSON of another shape, `{}`, an unreadable date. A registry's own data is an object that has one of its keys, which may hold an empty list or object (`tests/test_terraform.py`) but not `null`: `info` or `releases` (PyPI), `name`, `versions` or `time` (npm), `crate`, `Version` (Go), `modules` or `versions` (Terraform). Never a traceback. It is a `block` in CI, whatever `[checks]` says, and a `warn` elsewhere, as `clerk scan` does (`required`). The agent's hook and the push step call `verify`: both keep today's `warn` and get no notices. The hook's made-up change has no `entry`, so it keeps the line reader, and gains only `known`, the redirect rule, no Go ages and a warning in place of a crash. The push step also gains the whole files and lockfiles.
- **Left out on purpose** is a `notice`, and passes: a known name, one from git, a URL or a path in a manifest (`fork @ git+https://…` too), a Terraform address on another host.
- **The last line:** `N added packages looked up, all found` only if nothing is missing and nothing was left out; else `N added packages found, K missing, M not looked up`, without a part that is 0; with nothing added and nothing left out, today's `0 new dependencies checked, all found`, which `tests/test_cli_commands.py` reads. With `dependency-missing = "off"`: `no package was looked up`, exit 0.
- **`dependency-new`** no longer covers Go: the proxy dates the newest version, so old modules look new. For the rest it follows `fail_on` and `ci_fail_on` through `_fail_on`, so `clerk deps` outside CI now fails on warnings where `fail_on = "warn"`.
- **Messages** name the registry's host and never the whole address: it may hold a login. A registry whose address holds one is not asked, as Python's client refuses it: could not look, and the way through is `known`. The fix for a missing or unasked package names `[deps] known`.
### Who is asked
- **Settings come from the base,** as in `_scan` (N3). In CI with neither `--base` nor `--worktree`, look nothing up and fail with `not looked up: `, naming `--base` in the text and the fix. *Why:* the default base's name stands in the branch's own `[team] base`, and a branch that names itself has no changes.
- **Ask nobody, and fail with `not looked up: `, naming `[deps]`,** if the change adds a package and either the base's config has a problem of severity `block`, or the branch changed the values in `[deps]` since it began (compare with the merge base, so that a stale branch is not blamed). *Why:* the clerk then falls back to the public registry, or the base still names it (N2). A problem of severity `warn`, a setting from a later release, does not count. A misspelt one anywhere does, and `clerk check` fails on it in CI already. The fix: merge a right `[deps]` first, alone.
- **`[deps] known`** is a list of globs, `[]` by default, in any case, for every registry. It is also read by the agent's hook.
- **Never follow a redirect to another scheme, host or port** (N2). One on the same host is fine: PyPI does that for names.
- **A lockfile that names another registry's host** (`source.registry` in uv, `source.url` with `type = "legacy"` in Poetry, `source` after `registry+` or `sparse+` in Cargo, `resolved` in npm; PDM names none): if `[deps]` names a registry for that kind, ask that one. If it is still the default, ask nobody: could not look, naming the host and the setting. Public hosts are `pypi.org`, `files.pythonhosted.org`, `registry.npmjs.org`, `registry.yarnpkg.com`, `index.crates.io`, and `github.com/rust-lang/crates.io-index`, not all of `github.com`.
- **Eight at a time,** and after ten failures at one registry ask it no more: one finding counts the rest. *Why:* a new lockfile can add hundreds, at up to 10 seconds each.
### Pipelines and docs
- **After `clerk check`, before the scan.** GitHub: a step of its own, `Package lookup`, for pull requests and pushes. GitLab and Azure: a line in the same script, as `clerk scan` is. Their "not yet run" notes stay.
- **Docs:** the line to add to an existing pipeline, for each platform; that it needs the network; `known`, and that `[deps]` must be merged first; that a registry which serves only private packages must not be named, since every public one would then be missing: leave the default and use `known`; what fails; every limit above. `clerk explain dependency-missing` covers "could not look". The changelog says that `clerk deps` got stricter.
### Tests
- **No older test changes.** `tests/test_planted_code.py` takes a tuple or list that starts with `"git"` for a git command: use a regular expression for such prefixes.
- **No test shows** the docs, the real registries, Go or Terraform lookups, a stale branch, or `clerk explain`. The pipeline test does not run on Windows; the others should, but only the unmarked one has. Run by hand and paste: an invented and a real package against PyPI and npm.
