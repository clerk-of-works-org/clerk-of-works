# What a project fills in

The loop's tools can be copied unchanged into another GitHub project. Only the files below change, and only a person changes them. Every command reads the copy on main, so a branch cannot choose its own checks. A setting that is missing or cannot be used stops the loop, and is named. [interface.md](interface.md), for the session that the owner talks to, is copied as it stands.

## `project.toml`

| Key | What it says |
| --- | --- |
| `repository` | The project, as `owner/name` |
| `owner_name` | What cards and records call the owner |
| `install`, `clerk` | The command that installs Clerk, and where that puts it. Both may often stay |
| `set-up`, `review-set-up` | What an engineer and a reviewer run in their checkout. The reviewer's must install no hooks |
| `task` | What `{task}` stands for in `[steps]`. It may go if no step uses it |

**`[steps]`** holds the commands that check the project, in the order they run. Each is one command, with no shell, so no `&&` and no pipe: put those in a script. `"none"` says that the project has no such step. The evidence then says `left out`, never that it passed.

- `lint`, `check-branch` and `coverage` must stand there. `check-branch` is Clerk's own check and is never `"none"`, such as `clerk check --base origin/main`.
- Any other name, such as `evals` here, is a step of the project's own: small letters, digits and hyphens. The names of the loop's own steps and calls are taken.

**`[tests]`** says how the tests are run and found. Path patterns: `**` is any depth, and `*` and `?` stay in one folder.

| Key | What it says |
| --- | --- |
| `runner` | `"own"`. The other value, `"unittest"`, is for Clerk's own repository only, even if the project uses Python's unittest |
| `files` | Patterns of the test files |
| `beside` | Patterns of what the tests need beside them, such as helpers. It goes to main's code with them |
| `uncounted` | Patterns of what the size leaves out |
| `code` | Folders in which an ignored file stops a step, because a test could see it and the commit lacks it |
| `all` | With `"own"`: the command that runs every test |
| `count` | With `"own"`: a pattern with exactly one group, the number of tests that ran. The last match counts. Some runners exit 0 without a test |
| `some` | With `"own"`: the command that runs the test files put after it, or `"none"`. That leaves out `base` and `mutation` |

For pytest, `all` and `some` can both be `python -m pytest -q`, and `count` `'(\d+) passed'`.

For a Python project with a `src` folder, write `code = ["src/<package>", "tests"]`, with each package named, and not `src` itself. `pip install -e .` leaves an ignored `*.egg-info` folder in `src`, and that would stop every step. An ignored file elsewhere in `src`, beside the packages, is then not seen.

- `base` runs each changed test file on main's code, in a fresh copy that holds no ignored file. If the tests need one, such as `node_modules`, or an installed copy of the project, set `some` to `"none"`.
- These two put the project's `.venv` first in `PATH`, if there is one, and `test` does not. Name the program by its full path if that matters.
- `mutation` finds nothing to do in a language that `clerk mutate` cannot change.
- `mutation` says `could not judge` when the changed test files pass even with a changed code file broken: none of them uses that file, or they import an installed copy of it. It does not stop the loop. In the second case `base` is wrong too, so set `some` to `"none"`. An editable install does this if the package is neither in `src` nor in the top folder.
- Any change to these two tables voids every kept result, so each step runs again.

## The other files

| File | What to change |
| --- | --- |
| `gates.toml` | `owner`, the account that decides |
| `roles.toml` | The models, if others do the work |
| `start.toml` | `switch`, the number of the project's own issue that turns starts on, or 0. `requests` and `cards`: how many open requests, or cards that wait for the owner, pause new offers |
| `order.toml` | `order`, the project's own issues in the order to offer them, and `[after]`, which of them wait for others. Without the file no order is kept: nothing is offered, and any merged request starts |
| `carry.toml` | `ci`: the project's own steps, each with the CI checks that show it. Name only `test` and names from `[steps]`, and none that the project lacks, or nothing is carried. `defining`: see below |
| `loop_guard/config.toml` | `trusted_authors`, `agent_authors`, `former_repositories`, where a name left there still leads here, and `required_checks` |
| `main_check/config.toml` | `app`, `people`, `defining`, `judge`, `tests` and `ordinary`, and how the tests run, under `[suite]`. How the tools are installed is in `main_check/setup/action.yml`. A project without main-check deletes the file |

**`in_place` in `main_check/config.toml`,** under `[cards]`, turns on cards that are approved, and then built, in one pull request. Its value is the exact line `Start: when approved`. Without it such a card starts nothing, because nothing would say that a build changed its card.

**A copied `defining` in `carry.toml` misses the project's own files.** Name each file that decides what a check does, such as `package.json`. It must name `.clerk/config.toml` too, as `max_mutants` there can empty `mutation`.

## What the settings cannot do

A branch can still change what a command does, such as a script in `package.json`. That is for main-check, or for the person who merges. Nor can the loop know that a setting is right: run each step once by hand after filling them in.
