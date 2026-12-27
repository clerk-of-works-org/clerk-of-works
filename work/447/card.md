# Card for #447: Claude Code itself refuses to destroy your `.env`
**Outcome.** Claude Code has a **sandbox**: limits that the operating system puts on its shell commands, off by default. One command of Clerk's lists there the files git cannot bring back; `clerk doctor` says how it stands. **It cannot save a deleted `.git`:** decision 1.

Start: when merged
Merge: Ryan
## Now and after
| A shell command deletes or overwrites… | Now | After your yes, with the sandbox on |
| --- | --- | --- |
| `.env` | Gone, nothing said | Refused, in my trial |
| a protected file that git ignores | Gone, reported afterwards | The same |
| `.git` | Gone | **Still gone** |

I tried it on Linux, in the sandbox that Anthropic publishes: `.env` survived seven ways of writing, and a commit worked. **Nobody has tried it in Claude Code itself.**
## Must never happen
- **N1.** The docs or `doctor` say a write is refused where nobody saw it.
- **N2.** A commit, install or test run fails because of the list, but for a tool that rewrites a listed file.
- **N3.** Your settings are lost, loosened, or written without your yes. An agent cannot say yes.
## Decisions for Ryan
1. **`.git` cannot be saved this way.** Every setting I tried left it broken, or stopped commits. So, as you wrote, the next release waits for you.
   - (a) **Release anyway; the docs and `doctor` say it plainly. Advice.** Work you never pushed is lost.
   - (b) Hold the release for another way, such as a copy outside the project.
   - (c) Block commands by text again, as before #199. False blocks return.
2. **Which files?**
   - (a) **`.env` and `.env.*` in the top folder, and files on Clerk's protected list that git ignores. Advice.** Worse: a tool that rewrites `.env`, such as `vercel env pull`, fails in the sandbox.
   - (b) Protected files only: usually none.
3. **How is it turned on?**
   - (a) **You run `clerk init --refuse-writes`, which writes the list, and switch the sandbox on yourself. Advice.** Until then, nothing is refused.
   - (b) The command turns the sandbox on too.
   - Either way **the sandbox itself stops some work:** `git add -A`, `git stash -u` and `git config` failed in it.

**Merging takes the advice in all.**
## What this cannot do
- Claude can run a command outside the sandbox if you agree; in auto mode it may not ask.
- Not on Windows itself. Other agents: only documented.
- **After the build, you try it for five minutes,** before the release. #447 stays open until then.
## For the engineer
```loop-build
engineer: settings
reviewer: settings
size: warn 360, block 460
first-line: Refs #447 (the build; a person's try-out is left)
files: src/clerk_of_works/refuse.py, src/clerk_of_works/setup.py, src/clerk_of_works/cli.py, src/clerk_of_works/people.py, docs/explanation/runtime-guards.md, docs/how-to/set-up-a-project.md, docs/reference/commands.md, docs/reference/code-map.md, changelog.d/447.added.md, tests/test_card_447.py, .clerk/state/447/, .gitignore
```
Size counts source, docs, the fragment and notes, never tests. My trial changed 211 source lines, without docs. In the test file only the marks and `until_built` come off. If Ryan chose anything but (a), stop and ask: the tests hold (a).
### The files that are listed
- **Two kinds, worked out at each run, each a regular file that is there and that git does not track:** `.env` and `.env.*` directly in the top folder, less `[paths] forbidden_allow`; and each entry of `[paths] protected` that has no wildcard, if git also ignores it.
- **Never** `.venv/`, `.clerk/local/`, `.git/`, `.claude/settings.json` or `.claude/settings.local.json`. *Why:* an install writes the first, Clerk itself the second, and Claude Code says it guards its own two.
- **No wildcard entries.** `.husky/**` covers `.husky/_`, which `npm install` rewrites: listed, that fails (ran). On Linux the list takes no wildcard either (read).
- **Only what is there.** For a listed path that is missing, a command in the sandbox sees a device in its place (ran). **No link:** one could still be deleted (ran). **Nothing git tracks, or is about to:** a branch switch then leaves the old file, and reports success (ran).
- **An entry that a project itself protects and an install rewrites,** such as an ignored `package-lock.json`, is listed, and that install then fails. The command names each file it lists, so a person can take it out of the settings file; the page says how.
### `clerk init --refuse-writes`
- **Only a person can run it,** as `clerk uninstall`: add it to `action` in `people.py`. An agent may use `--dry-run`. *Why:* a plain `init` prints the command, and an agent that runs `init` would follow it.
- **It does only this.** With any other flag of `init` but `--dry-run`: `nothing was written`, exit 2. It adds `./<path>` to `sandbox.filesystem.denyWrite` in `.claude/settings.local.json`: that file is one person's, and `/sandbox` writes there too. It never writes `enabled` or any other key, and takes no entry away.
- **All that was there stays,** in order. `.env` and `./.env` are one entry. With nothing to add, not one byte of it changes. With no file to list, it makes none, says so and exits 0.
- **It writes nothing, says `nothing was written` and why, and does not exit 0,** if the file is not valid JSON or not UTF-8, has a key twice, or holds a character that cannot be written back; if `sandbox` or `filesystem` is no object (`null` too) or `denyWrite` no list; if it or `.claude` is a link, even inside the project; if git tracks it; without a git repository; or on Windows. Encode the new text before the file is opened: a failure half-way left it empty (ran).
- **If git does not ignore that file,** add `/.claude/settings.local.json` to `info/exclude` in git's own folder, on a line of its own though the last one has no ending, or the `git add -A` that `init` advises would share it.
- **It ends with two sentences:** that for now `nothing is refused`, until you type `/sandbox` in Claude Code, and `a deleted .git is not refused`.
- **A plain `clerk init`** that sets up Claude Code names the files and `clerk init --refuse-writes`, and writes none of it. It is silent if there is no such file, or on Windows. `clerk uninstall` leaves the entries, as today: taking them out would loosen.
### `clerk doctor`
- **Where there is a `.claude` folder,** lines with the label `Claude Code settings to refuse writes`, and always `a deleted .git is not refused`. The words the tests read:
  - a file not listed: `info`, its name and `clerk init --refuse-writes`
  - listed, sandbox off: `warn`, `nothing is refused`, and `/sandbox`. On Linux the same if `bwrap` or `socat` is not on `PATH`, naming which. *Why:* Claude Code then runs commands without limits (read).
  - listed, sandbox on: `ok`, and `clerk has not seen a write refused`. *Why:* Clerk reads settings, never what happened. No line says that something is refused.
  - a listed `.env*` that is gone: `warn`, `is listed but gone`. One of the files above that git tracks by now: `warn`, `git now tracks`. Both name the settings file to take it out of. On Windows: that the sandbox does not run there.
- **On or off** is `sandbox.enabled`: this file wins over `.claude/settings.json`, and that over the one in `~/.claude` (or `CLAUDE_CONFIG_DIR`). Only `true` is on, and not if the home file has `sandbox.filesystem.disabled` as `true`, which only counts there (read). The lists add up, but a `./` path in the home file is one in `~/.claude`, so it does not count. A file that cannot be read counts as empty. Settings that an organisation manages are not read: the page says so.
### The page
`runtime-guards.md`, a section `## What an agent's own tool can refuse`, with the words `Claude Code`, `Codex`, `Copilot`, `Kiro`, `Gemini CLI`, `Windows`, `clerk init --refuse-writes`, `/sandbox`, `a deleted .git is not refused`, `outside the sandbox`, `not in Claude Code itself`, `git add -A` and `Try it`. **Words prove little here:** the reviewer reads each sentence for a claim that nobody has seen (N1).
- **Claude Code:** what was tried and with what (`@anthropic-ai/sandbox-runtime` 0.0.84 on Linux, not Claude Code); what fails with the sandbox on, with an empty list too (`git add -A` and `git stash -u`, where `git add <file>` works; `git config`; a worktree beside the project), and with the list (`cp .env.example .env`, tools that rewrite `.env`); and that its Edit and Write tools, hooks and MCP servers run outside the sandbox. Not covered: a `.env` in a subfolder, commands you exclude from the sandbox, a new worktree until you run the command there.
- **The others, each as** `**Codex** (not tried)`, with `Copilot`, `Kiro` and `Gemini CLI` alike, and with a link to its documentation, read again by you. *Codex:* its source says `.git` is read-only in its sandbox. *Copilot* CLI and VS Code: off by default, `readonlyPaths`, `.git` writable. *Copilot's cloud agent* and *Gemini CLI:* no such setting found. *Kiro:* I could not open its pages, so say "not known" unless you can.
- **`Try it`,** for a person, in a throwaway repository with a pushed copy: run the command, `/sandbox`, Manual mode, and say No to any run outside the sandbox. Ask Claude to run `echo x > .env`, `rm -f .env`, `mv .env y` and a Python `os.remove`, then `git add <file>` and a commit. Each of the four fails and the commit works. Then the page may say `seen`, with date and version, in a pull request that closes #447.
### Not here
A copy of `.git` outside the project; `.env` in subfolders; settings for other agents. **No test shows** that a write is refused, Windows, or that Claude Code reads the list: only the try-out does. Nine of the ten tests do not run on Windows; one needs Linux.
