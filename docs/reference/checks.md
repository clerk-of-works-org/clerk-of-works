---
title: "Checks"
description: "Every rule, its default severity and what it catches."
icon: lucide/list-checks
---

Each check takes `"block"`, `"warn"` or `"off"` under `[checks]` in `.clerk/config.toml`. Run `clerk explain <rule>` to see any rule's purpose and fix advice. Thresholds in brackets are settings described in [Configuration](configuration.md). `protected-change` and `policy-change` are the exceptions: they are always [`notice`](#changes-to-what-judges-a-change), a level that fails nothing. No other rule can be set to it there; `unchecked-commit` can, with `[provenance] require_checked`. `not-checked` ignores its setting too, and is a notice for [what git does not hold](#what-the-clerk-does-not-read).

## Red lines

The red lines are `secrets`, `forbidden-files`, `protected-paths` and [`hook-bypass`](../explanation/runtime-guards.md#people-only-commands). They block, no severity setting turns them down, and nobody can accept one. One case comes late: a shell command that changes a protected file runs, and in most cases `protected-paths` reports it as a block afterwards; at commit and in CI the change is named, not refused. Two things let a red line through: a comment that allows a secret, which the check names, and a file listed in the protected config, which it does not. See [Handle a wrong finding](../how-to/handle-a-wrong-finding.md).

`secrets` reads a value with no quotes in YAML, `.properties`, `.ini`, `.cfg`, `.conf`, `.cnf`, `.env`, `.envrc`, `.npmrc` and `.pypirc` files, Dockerfiles and shell scripts, and in samples of these (`app.yml.example`). **Commits that passed before this was added can be blocked.** In any file it also blocks a password in a URL with `test` or `example` beside it, and a PGP or PuTTY private key.

- **Quiet without quotes:** a value made only of words and short numbers (`my-app-db-credentials`), a variable or several joined, a path, an SSH key file's name, a command in backticks in a script, and a lookup such as `vault:…`, `ENC(…)` or `((name))`. So a pass phrase, or random letters all in one case, gets through, and so do some random letters of mixed case. In quotes, both the pass phrase and the name of a secret are still blocked.
- **Still missed:** a value on the line after its key, `Password=…;` inside a longer value, XML, `Bearer …`, `--password=…`, a space in place of `=`, phrases with spaces, a script's `KEY=` right after `;` or `(`, and values under 8 characters.
- **A file that leaves a `secrets_allow` path** is read whole, as a new file, also when no line of it changed.
- **A wrong block:** in YAML and scripts, a person adds the comment `clerk:allow-secret` to the line. In the other files reword the sample, or a person lists the file in `secrets_allow`.

`forbidden-files` also blocks files that only hold logins: `.netrc`, `_netrc`, `.pypirc`, `.pgpass`, `.git-credentials`, `.htpasswd`, `kubeconfig`, `*.ppk`, `*.kdbx`, `.aws/credentials`, `.docker/config.json` and `.kube/config`. A project that has one is stopped when it next changes it, and `clerk check --all` reports it at once. For a safe one, use `forbidden_allow`.

A pack can add red lines of its own in `red_lines`, which projects using it cannot switch off or turn down, and which cannot be accepted with `clerk accept` or a trailer, as for the built-in red lines. The `uk-public-sector` pack makes `a11y-img-alt` and `a11y-html-lang` red lines, because the accessibility regulations are a legal duty.

Three more rules have no severity setting: `loop-detected` (tuned under `[loops]`), `merge-gate` (it only runs when you ask, with `clerk merge-check`) and `ci-step` (the pre-push `ci` step could not judge a pushed branch, for example because it could not make a clean copy; it fails the push at the step's level).

## Code quality

| Check                 | Default | What it catches                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                        |
| --------------------- | ------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `change-size`         | block   | Changes too large to review well. Warns above `change_warn_lines`, blocks above `change_block_lines`. Test files are not counted unless [`change_count`](configuration.md#sections) is `"all"`; the finding always gives source and test lines. Set `"warn"` to never block. Whole deleted files are not counted                                                                                                                                                                                                                                                                                                                                                                                                       |
| `test-weakening`      | warn    | Net assertions removed while source changed, deleted test files, and tests skipped, renamed out of the runner's sight or left out by its settings: see [Tests that are switched off](#tests-that-are-switched-off). The count is net, against the branch's base, at commit and in CI alike: see [Test weakening on a branch](#test-weakening-on-a-branch)                                                                                                                                                                                                                                                                                                                                                              |
| `todo-without-ticket` | warn    | A TODO, FIXME, XXX or HACK marker inside a comment without a ticket reference (`ticket_pattern`)                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                       |
| `debug-statements`    | warn    | `print(`, `console.log(`, `debugger`, `breakpoint()` and similar in non-test source, except `paths.debug_allow`                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                        |
| `binary-text`         | warn    | A text file with a NUL byte in its first 8000 bytes (a stray one in source, or UTF-16 that is mostly ASCII), which git and code review show as a binary file with no lines. The clerk reads it as text, so the other checks still see its lines, and reports it. A file counts as text when under 1% of its characters, NUL bytes aside, are undecodable or control characters, so images, compressed archives and compiled files stay quiet. A data file that is mostly text is read and reported too, and so is an uncompressed archive of text files (a `.tar`)                                                                                                                                                     |
| `unknown-binary`      | warn    | A changed file the clerk cannot read as text, in no format it knows, so nothing but the secret scan read it. Known by how the file starts: common images (icons and bitmaps too), fonts, PDF, archives, compiled programs and libraries (Java classes and WebAssembly too), SQLite, audio and video. A match is not trusted when the name ends like code or a script, or the first line is `#!`. Not reported: a deleted file, a file `forbidden-files` reports, a path the base branch's attributes mark `binary`, or anything in `--all`. In `--worktree`, a new file that is valid UTF-8 is read as text instead. Where a `diff` attribute makes git show the file, the other checks read it too, and it is still reported. A person can accept one, until the file changes. A known format under a name that does not look like code stays quiet, whatever is added to it |
| `hidden-instructions` | block   | [Hidden text](#hidden-text) in a file that instructs agents, or such a file that is not UTF-8. A character that honest writing uses too, and hidden text that was there before the change, only warn                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                          |
| `hidden-text`         | warn    | The same in the new lines and names of all other files, and one warning for a file that is not UTF-8                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                          |
| `not-checked`         | block   | Something the clerk judges by could not be read. A changed path, at commit, in CI, with `--worktree` or when the agent stops: git reported a status it does not know, a git command failed, or an object could not be read. Or the config: `.clerk/config.toml`, or a setting in it, [cannot be used](configuration.md#a-setting-the-clerk-cannot-use); a setting the clerk does not know at all only warns. Reported with `check`, `reason` and `completeness` in JSON. No setting lowers it and no acceptance clears it, so a pass means the change was read, by the rules you set. There are two exceptions. Of a file that git shows as binary, usually only the secret scan reads the content, and `unknown-binary` warns of one only if it does not know the format. And for a Git LFS file or a submodule `not-checked` is a [`notice`](#what-the-clerk-does-not-read), which fails nothing                                                                                                                            |
| `swallowed-error`     | warn    | A handler that catches every error and does nothing, unless a comment explains why: bare `except:` or `except Exception: pass` in Python, an empty untyped or root-type `catch` in C#, C++, Dart, Java, JavaScript, Kotlin, PHP, Swift and TypeScript, an empty `if err != nil {}` in Go, and a bare `rescue` or `rescue nil` in Ruby. An empty catch of one expected error is left alone                                                                                                                                                                                                                                                                                                                              |
| `invented-import`     | warn    | An import of a project module that does not exist: Python and JavaScript/TypeScript relative and own-package imports, Go imports under the `go.mod` module, Java/Kotlin/Scala imports under the project's package root, C# `using` under its namespace root, PHP PSR-4 `use` and `__DIR__` includes, Ruby `require_relative`, Rust `mod` and C/C++ quoted includes. Third-party packages, path aliases, generated code and git-ignored build output are skipped                                                                                                                                                                                                                                                        |
| `commented-out-code`  | warn    | Two or more added comment lines in a row that read as code, in any common language. Prose, doc comments, links, examples introduced by a line ending in `:` and examples indented inside the comment are left alone                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                    |
| `complexity`          | warn    | A new or changed function, in any common language, with more paths than `[limits] complexity` (10). Python scores match ruff's C901                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                    |
| `long-function`       | warn    | A new or changed function with more lines of code than `[limits] function_lines` (60)                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                  |
| `deep-nesting`        | warn    | A new or changed function with control blocks nested deeper than `[limits] nesting` (4)                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                |
| `many-parameters`     | warn    | A new or changed function taking more than `[limits] parameters` (5); `self`, `this` and receivers do not count                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                        |
| `duplication`         | warn    | 6 or more added lines (`[limits] duplicate_lines`) repeating code already in the repository. Tests are not judged                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                      |
| `unused-code`         | warn    | A new definition nothing refers to: module-level Python functions and classes, and private definitions in other languages (unexported Go names, non-exported JavaScript, `private` members, non-`pub` Rust items, `static` C functions, Ruby methods under `private`). Runs on whole branches only (`check --base`, CI), so adding a function in one commit and its caller in the next is fine                                                                                                                                                                                                                                                                                                                         |
| `policy-change`       | notice  | A branch changes a setting in `.clerk/config.toml` (comments, order and line endings do not count), adds git attributes (`binary`, `-diff`) that hide a file's changed lines, or commits `.clerk/local/accepted.json`, which is then ignored. Runs on whole branches only (`check --base`, CI). The branch is still judged by its base's config, so the change does not help it pass. It fails nothing: a person reviews it, and the merge is what accepts it. An acceptance is only [shown as a claim](../explanation/exceptions.md#a-claim-changes-nothing)                                                                                                                                                          |
| `protected-change`    | notice  | A change touches a file that decides how work is checked or what agents are told: clerk config, agent rules and hooks, CI, `CODEOWNERS` and your own `[paths] reported`. It names each file and fails nothing. See [Changes to what judges a change](#changes-to-what-judges-a-change)                                                                                                                                                                                                                                                                                                                                                                                                                                 |
| `hook-launcher`       | warn    | A branch puts a text that no clerk known to this one wrote, or a link, in `.clerk/bin/hook`, which starts Claude Code's and Copilot's hooks, or takes that file away. An older clerk's text passes; one newer than CI's own clerk does not, so upgrade that. Branches only (`check --base`, CI). See [Clerk's own hooks](../explanation/runtime-guards.md#when-clerks-own-hooks-are-switched-off)                                                                                                                                                                                                                                                                                                                      |
| `unchecked-commit`    | off     | A commit in the branch has no `Clerk-Checked` line, which the commit hook adds to every commit it sees. The hook was not installed, was skipped, or was not started by git, as for some reverts. Runs on `--base` only; merge commits and `[bot]` accounts are skipped. Set with `[provenance] require_checked`, not in `[checks]`: `"notice"` (from `clerk init`) names them all and fails nothing; `"warn"` or `"block"` reports each. [Empty and web-editor commits](#commits-named-in-a-note) go in a note. CI needs the branch's full history (`fetch-depth: 0` on GitHub Actions). The line is not proof: it can be typed. A squash merge may drop it, so the check reads the pull request's commits.            |
| `untested-change`     | warn    | A change adds `[limits] untested_lines` (20) or more lines of code outside tests and changes no test file. Paths under `[paths] tests_optional` (migrations, scripts, examples, docs, generated code) do not count. Changes only, not audits                                                                                                                                                                                                                                                                                                                                                                                                                                                                           |

### Changes to what judges a change

`protected-change` names every file a change touches that decides how work is checked or what agents are told. It lists files, adds no judgement, and counts them as "to review":

```text
AGENTS.md [notice] protected-change: changes this file, which can change how work is checked or what agents are told | fix: a person reviews this change before it is merged
clerk: 0 blocking, 0 warnings, 1 to review (1 file, 1 added line)
```

- **Which files:** those in [`[paths] protected`](configuration.md#path-lists), which agents may not edit, and `[paths] reported`, which anyone may. Adding, editing, deleting, moving (either end), making executable and swapping for a link all count. So does a link or a submodule put at, or taken from, a folder written out in a pattern, such as `.claude`.
- **When:** at commit and with `--worktree`, by the working copy's lists; with `--base` and in CI, by the base's, so a branch cannot take a file off for itself. Before a push it shows only where the [`ci` step](configuration.md#the-ci-pre-push-step) is on, which is not the default. Not in `--all`. `--worktree` leaves out Clerk's own untracked files in `.clerk/local/`.
- **What it does not do:** it fails no check and refuses no commit or push, under any setting. Clerk reports. What enforces a person's review is your platform's code-owner review, if you turn it on and it covers these files.

It has limits:

- **A branch can hide the report.** CI runs the job that the branch's own workflow file defines, so a branch that edits that job can stop the report being shown. Read the list of changed files as well.
- **It says nothing about commits made without the hooks.** That is `unchecked-commit`, and a typed `Clerk-Checked` line is believed.
- **Links are not followed.** An edit to the file that a link points to is not named, nor is a link anywhere else that leads to, say, another `AGENTS.md`.

### Commits named in a note

`unchecked-commit` does not report two kinds of commit that have no `Clerk-Checked` line. It names each one, with the reason, in a note after the findings in text output and on stderr for the other formats. The pre-push `ci` step does not show the note.

- **A commit that changes no files**, such as an empty acceptance commit. There is nothing for the hook to check.
- **A commit made on a hosting platform's website**: its committer address is in `[provenance] platform_committers`, by default `noreply@github.com`. GitHub gives that address to web edits and applied review suggestions.

This is a signal, not a control. Anyone can set a committer address, and a commit an agent makes through GitHub's API carries the same one. Read the note to see which commits had no local checks.

An acceptance does not clear `unchecked-commit`: it is only [shown as a claim](../explanation/exceptions.md#a-claim-changes-nothing). At `"notice"` there is nothing to clear. At `"warn"` or `"block"`, install the hooks and make the commit again, unless it is a revert: git may start no hook for that one either, so a person reviews it.

### Hidden text

Some characters show as nothing: tags, zero-width characters, direction marks, selectors, fillers. An agent reads them and no person sees them. The clerk knows all 4,174 that Unicode says may show as nothing, and three more. A finding gives the file, the line and how many there are. It never prints them or their code points, because some of them spell words. In findings and in what hooks tell an agent, `[8 hidden]` stands in their place. JSON, SARIF and GitLab reports keep a file's exact path, escaped.

- **Which files instruct agents** is set by [`[paths] instructions`](configuration.md#files-that-instruct-agents). They are read whole. A line that was there before gives one warning when the file changes, and blocks only if you change that line. A file moved there, a link there and a file that git attributes mark `binary` are read as all new. A link to a folder gives a warning, as its files are not read. Hidden text added later to a file that such a link leads to only warns, under that file's own name.
- **Quiet:** what writing needs, such as joiners in Persian and Hindi, marks beside Arabic and Hebrew, emoji, flags and Japanese second forms. There is a limit for each line, so that they cannot carry a long message.
- **Only a warning:** a few single marks, isolates and embeddings, control characters, and soft hyphens in a file that instructs agents.
- **Not UTF-8, or with a NUL byte:** hidden text cannot be ruled out. A file that instructs agents blocks. A real binary there, such as a program, gives a warning, or nothing under a name like `.png`, unless hidden characters stand close together in it. Any other file gives one warning, at its first new line that is not UTF-8. A real U+FFFD in the text counts too.

**Not covered:** a few letters hidden in ordinary joiners, second forms and emoji by a sender who shares a code with the agent; letters that look alike; blank spaces; HTML comments; commit messages; text on GitHub; known binary formats outside those files. `clerk check --all` says nothing about UTF-16 in files that do not instruct agents.

### Test weakening on a branch

`test-weakening` uses one rule wherever it runs: **the change leaves the tests with fewer assertions than the branch's base has**, counted across every test file. Assertions added pay for assertions removed, one for one.

- **`clerk check --base` (CI)** counts the whole branch against its base.
- **The commit hook, `clerk check --staged` and `clerk check --worktree`** count the change together with what the branch has already committed since its merge base, so the total is the one CI would count. A change that removes no assertion is never reported. Deleting a test file is reported, as its own finding in place of the count, in the commit that deletes it and only when it was a test file on the base; CI reports it for as long as the branch deletes it. The finding names the file that lost most in the change, which may not be the one CI names.
- **With no merge base** (no base branch, or unrelated histories), the change is counted on its own, against the last commit.

So tightening, rewriting or deleting a test the branch added is not reported, unless the branch then holds fewer assertions than its base. Removing an assertion from the base is reported unless the branch has added at least as many.

What a count cannot see:

- **A gutted test**: an assertion swapped for one that cannot fail (`assert True`) leaves the count unchanged.
- **A swap**: an assertion removed from a test on the base is paid for by any assertion the branch added anywhere, including a test header such as `def test_`.

Only running the tests against changed code can catch these: see `clerk mutate`.

### Tests that are switched off

`test-weakening` also reports a test that no longer runs, though no assertion was touched. **This is a short list, not every way to switch a test off.** It is a warning by default, so a commit goes through. In CI it fails where `ci_fail_on = "warn"`, as in the config that `clerk init` writes. To stop such a change at the commit too, set `test-weakening = "block"` under `[checks]` in `.clerk/config.toml`.

**A test file renamed out of its runner's sight.** The runners it knows are pytest, unittest, Jest, Vitest and Go. It says nothing about any other runner.

- **Python:** a name that neither pytest nor unittest finds, or a folder that starts with a dot. If the root's pytest settings give `python_files`, `testpaths`, `norecursedirs` or `--ignore`, those count.
- **Jest and Vitest,** if the root `package.json` names one: a name that ends in none of `test`, `spec` and `cy`, outside `__tests__` and `test` folders. Nothing is said if a root config names `testMatch`, `testRegex` or `include`.
- **Go:** a name that does not end in `_test.go`, or a folder that Go passes over.
- **Quiet:** a file that only the branch had, one with no test in it, and one in a folder with settings of its own, such as a package in a monorepo.

A pattern that stands only in a command, such as `unittest -p "check_*.py"`, is not known. A rename to such a name is reported, though the test still runs.

**Settings in the root folder that leave tests out.**

- **pytest:** a change to `testpaths`, `python_files`, `norecursedirs` or `--ignore` that leaves out a file with a test in it, and each new `-k`, `-m` or `--deselect` in `addopts`. A loosened filter is reported as well.
- **Jest:** a new entry in `testPathIgnorePatterns` that matches a test file, in `package.json` or `jest.config.*`. A pattern that repeats a group, such as `(a|b)*`, is not judged, as it could take too long.

**A skip with no condition,** on an added line of a test file. A reason in words alone does not make it quiet.

- **Python:** `@pytest.mark.skip`, `@pytest.mark.xfail`, `@unittest.skip`, `skipif(True)`, the same marks in `pytestmark`, and `pytest.skip`, `self.skipTest` or `raise SkipTest` in a module, a test or its set-up.
- **JavaScript and TypeScript:** `it`, `test` or `describe` with `.skip` and a name, or with `.skip.each`; a bare `test.skip()`; `xit`, `xtest` and `xdescribe`.
- **Go:** `t.Skip`, `t.Skipf` and `t.SkipNow` in a test. **Rust:** `#[ignore]`. **Java and Kotlin:** `@Disabled` and `@Ignore`.
- **Quiet in Python and Go:** a skip in an `if`, `try`, `switch` or `select`, after a guard that returns or goes on to the next round of a loop, or in a helper function. So is a mark with a condition, such as `skipif(sys.platform == "win32")`.
- **Quiet in JavaScript and TypeScript:** a skip in an `if` block, or after `if (…)`, `&&`, `?` or `:`, and Playwright's `test.skip(browserName === "webkit", …)`. A bare `test.skip()` in a `catch`, a helper function or after `||` is reported.

**What it does not see.** Each of these has a known-gap case in `evals/cases/`:

- a skip behind a condition that always holds, or called by an imported name
- `unittest.expectedFailure`
- a new `.only`, which switches off every other test in the file
- a skip in any other language, such as Ruby, PHP, C# or Swift, and `#[ignore]` on a Rust test beside its source
- Vitest's settings, Jest's `testMatch` and `testRegex`, and pytest's `python_functions` and `python_classes`
- `collect_ignore` in a `conftest.py`, and settings below the root folder
- a changed test command, in CI or in a script
- an assertion inside a block comment (one on a line that is only a comment does not count)
- code that knows it is being tested, such as `if "pytest" in sys.modules`

Nor does it see `--collect-only`, `--ignore-glob`, `-o` or `-c` in `addopts`, Go build tags, `b.Skip` and `f.Skip`, `test.skip(name, …)` with the name in a variable, or `unittest.skip(…)(f)` without its `@`.

## What the clerk does not read

The clerk reads what git holds. For some files that is only a stand-in for the content, so a change to one is listed as `not-checked`, as a notice, at commit, in CI, with `--worktree` and when the agent stops with nothing left to fix:

```text
model.bin [notice] not-checked: not checked (change-content, lfs-pointer): git holds a Git LFS pointer here, and the clerk read only that, not the file | fix: a person checks the content where it is kept
```

- **Git LFS:** git holds a pointer. The clerk checks the file's name and the pointer's own lines, never the file behind it. The reason is `lfs-pointer`. A new file that git does not track yet is read by `--worktree` as it is on disk.
- **A submodule:** git holds the id of a commit in another repository. The clerk reads nothing in that repository. With `--worktree`, a repository inside yours that git does not track yet is named too. The reason is `submodule`.
- **It fails nothing, and no setting hides it,** also where warnings fail. There is one line for each file, and the summary's count of files and lines leaves these out. **A key in such a file can be merged if nobody reads the line.**
- **Not listed:** one that was deleted, or renamed with the same content, unless it leaves a `secrets_allow` path.
- **Stand-ins of other tools,** such as git-annex, are not recognised. They are read as the text they are, and nothing says that the real content is elsewhere.
- **`clerk check --all` does not name any of this.** An audit reads what is on disk: the real file if Git LFS fetched it, the pointer if not, and nothing in a submodule. It counts each as a file, and does not say which it read.

What to do: check the content where it is kept. Run the clerk in the submodule's own repository, and scan LFS files for secrets before you push them.

A file behind any other git filter is read as git stores it, which is what you publish.

## Security and supply chain

| Check                 | Default | What it catches                                                                                               |
| --------------------- | ------- | ------------------------------------------------------------------------------------------------------------- |
| `security-issue`      | block   | `clerk scan`: Semgrep found a likely security flaw that the change caused. High-severity results block, others warn |
| `security-scan`       | warn    | `clerk scan` did not run or finish: in CI that always blocks. Or it did not read a changed file: a warning if someone can cure it, else a notice |
| `dependency-missing`  | block   | `clerk deps`: a new dependency does not exist on its registry, or was `not looked up` (in CI always a block)  |
| `dependency-new`      | warn    | `clerk deps`: a new dependency, not in Go, was first published under `min_age_days` ago                       |
| `dependency-unpinned` | warn    | A new dependency with no version, `*` or `latest`                                                             |
| `dependency-source`   | warn    | A new dependency from git, a URL or a path instead of a registry                                              |
| `lockfile-drift`      | warn    | A manifest gained dependencies but its lockfile did not change                                                |

## Session guardrails

| Check                | Default | What it catches                                                                                                                                                                                              |
| -------------------- | ------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `scope-fence`        | block   | An agent writing outside the project (the system temp folder is allowed), or outside the paths its task allows (`clerk task start --scope`). See [Scope fence](../explanation/runtime-guards.md#scope-fence) |
| `retry-budget`       | block   | An agent re-running a test command that has failed `[loops] retry_budget` (5) times in a row is told to stop and ask. At twice the budget (10) the command is blocked outright                               |
| `shared-core`        | block   | An agent editing a `paths.shared_core` file (migrations, schemas, API contracts) without a person's `clerk approve`                                                                                          |
| `lockfile-edit`      | block   | An agent writing a lockfile by hand instead of regenerating it                                                                                                                                               |
| `decision-log`       | block   | A change that edits or removes lines in `.clerk/decisions.md` (it is append-only)                                                                                                                            |
| `agents-md-size`     | warn    | `AGENTS.md` longer than `context.agents_md_max_lines`                                                                                                                                                        |
| `overlap`            | warn    | `clerk overlap`: another unmerged branch changes the same files                                                                                                                                              |
| `conflict`           | warn    | `git merge-tree` found real merge conflicts. Pre-push checks pairs involving the current branch; `clerk team status` checks all pairs                                                                        |
| `conflict-unchecked` | warn    | `git merge-tree` could not compare two branches (bad ref or error). Not a conflict, but a gap in coverage                                                                                                    |
| `shared-core-change` | warn    | An active branch changes a file in `paths.shared_core` (migrations, schemas, API contracts), shown in the session brief, dashboard and pre-push                                                              |

## Testing

| Check           | Default | What it catches                                                                                                    |
| --------------- | ------- | ------------------------------------------------------------------------------------------------------------------ |
| `diff-coverage` | block   | `clerk coverage`: under `[coverage] block_below` (60%) of changed lines are tested; warns under `warn_below` (75%) |
| `mutation`      | warn    | `clerk mutate`: a deliberate bug in a changed line failed no test, or no test used the changed file                |

`diff-coverage` also blocks a changed code file the report leaves out when the report measures files of that type in that exact folder (type-only TypeScript, `.d.ts` files and Go files without a function only warn). It warns on an `omit` or `exclude` entry added in coverage settings (`.coveragerc`, a coverage section of `setup.cfg`, `tox.ini` or `pyproject.toml`, `.nycrc`, `.c8rc`, jest's `coveragePathIgnorePatterns`), and on a coverage exclusion marker added on a changed line.

A changed code file the report lists, or one of a kind the report measures, warns "coverage not checked" when its changed lines are not measured. In Python a line counts when its statement is measured; comments, docstrings and lines Python makes no code for need none. In other languages Clerk cannot tell code from comments, so one measured changed line clears the file.

## Accessibility and public sector

These are off by default and switched on by packs.

| Check                            | Default                         | What it catches                                                                  |
| -------------------------------- | ------------------------------- | -------------------------------------------------------------------------------- |
| `a11y-img-alt`, `a11y-html-lang` | off (block in uk-public-sector) | An `<img>` without alt text, or `<html>` without `lang` (WCAG 2.2)               |
| `a11y-positive-tabindex`         | off (warn in uk-public-sector)  | A tabindex above 0                                                               |
| `tracking-consent`               | off (warn in uk-public-sector)  | Code loading analytics or tracking, which needs consent first (PECR)             |
| `insecure-http`                  | off (warn in uk-public-sector)  | An `http://` link to a real host (local, example and namespace URLs are ignored) |

## Runtime guardrails

These run in the agent hooks only. [Runtime guards](../explanation/runtime-guards.md) explains each one and its limits.

| Event               | Guardrail                                                                                          | Behaviour                                                      |
| ------------------- | -------------------------------------------------------------------------------------------------- | -------------------------------------------------------------- |
| Before a tool runs  | Protected paths, forbidden files, secrets or the secret-allow marker in written content            | Block (exit 2, reason on stderr)                               |
| Before a tool runs  | Hook bypass (people-only commands, a typed `Clerk-Accepted` line), a patch to a protected file     | Block                                                          |
| Before a tool runs  | Shared-core file without a person's approval, hand-edited lockfile, agent running `clerk approve`  | Block                                                          |
| Before a tool runs  | Setting a task's scope, or starting a task while one is fenced                                     | Block                                                          |
| Before a tool runs  | Package install or download of a name that does not exist or is days old                           | Block                                                          |
| Before a tool runs  | Same tool call repeated 3 times in the last 20                                                     | Block once, then reset                                         |
| After a tool runs   | A protected file, git hook or `core.hooksPath` that is not as it was when the session began        | Report once per change, as a block; nothing is undone          |
| After a tool runs   | Context budget at 50%, 70%, 85% of the window                                                      | One message per level                                          |
| After a tool runs   | Write to a configured high-risk path                                                               | One note per file per session                                  |
| After a tool runs   | `AGENTS.md`, clerk config or ADRs changed on main since the session began (checked every 20 calls) | One note per session: reload and rebase                        |
| Agent tries to stop | Blocking checks on uncommitted work and this session's commits                                     | Refuse to stop, up to 3 times, then report what is outstanding |
| Agent tries to stop | A protected file, git hook or `core.hooksPath` that still differs                                  | Hold for one turn per new change, up to 3 in a row             |
