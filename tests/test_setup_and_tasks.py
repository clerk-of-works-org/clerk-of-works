import io
import json
import os
import re
import subprocess
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from clerk_of_works import adapters, cli, git, setup, stacks, tasks, team
from clerk_of_works.checks import launcher
from clerk_of_works.config import load
from tests.helpers import SH, TeamRepos, TempRepo, sh_without_clerk


def _init(repo, agents=("claude", "kiro"), ci=None, init_git=False):
    actions = setup.plan(repo.root, list(agents), ci, init_git)
    setup.apply(repo.root, actions)
    return actions


def _cli(repo, *args):
    out = io.StringIO()
    with redirect_stdout(out):
        code = cli.main(["-C", str(repo.root), *args])
    return code, out.getvalue()


def _looks_for_clerk_itself(test: unittest.TestCase, hook: str) -> None:
    """The hook checks the commit without the launcher, which a commit can empty (#446)."""
    test.assertIn("check --staged", hook)
    test.assertNotIn(adapters.LAUNCHER_PATH, hook)


class NewProjectTests(unittest.TestCase):
    def test_init_writes_core_files_and_both_adapters(self):
        with TempRepo() as repo:
            _init(repo)
            for rel in (
                "AGENTS.md",
                ".clerk/config.toml",
                ".clerk/bin/hook",
                ".agents/skills/engineering-workflow/SKILL.md",
                ".claude/settings.json",
                ".claude/skills/engineering-workflow/SKILL.md",
                "CLAUDE.md",
                ".kiro/hooks/clerk.json",
                ".kiro/steering/engineering-workflow.md",
            ):
                with self.subTest(rel=rel):
                    self.assertTrue((repo.root / rel).exists())
            hook = (repo.root / ".git/hooks/pre-commit").read_text()
            _looks_for_clerk_itself(self, hook)
            self.assertIn(".clerk/local/", (repo.root / ".gitignore").read_text())

    def test_empty_folder_can_be_set_up_with_init_git(self):
        with TempRepo(init_git=False) as repo:
            self.assertEqual(setup.plan(repo.root, ["claude"], None, init_git=False), [])
            _init(repo, ["claude"], init_git=True)
            self.assertTrue((repo.root / ".git").is_dir())
            self.assertTrue((repo.root / ".git/hooks/pre-commit").exists())
            # Planned before `git init` runs, so no repository yet must not skip it.
            gitignore = (repo.root / ".gitignore").read_text()
            self.assertEqual(gitignore, "\n" + setup.GITIGNORE_BLOCK)

    def test_cli_without_git_explains_what_to_do(self):
        with TempRepo(init_git=False) as repo:
            code, out = _cli(repo, "init")
            self.assertEqual(code, 2)
            self.assertIn("--init-git", out)

    def test_dry_run_changes_nothing(self):
        with TempRepo() as repo:
            code, out = _cli(repo, "init", "--dry-run", "--agents", "claude")
            self.assertEqual(code, 0)
            self.assertIn("create  AGENTS.md", out)
            self.assertIn("Dry run", out)
            self.assertFalse((repo.root / "AGENTS.md").exists())

    def test_stack_commands_are_filled_into_agents_md(self):
        with TempRepo() as repo:
            repo.write(
                "package.json", json.dumps({"scripts": {"test": "jest", "lint": "eslint ."}})
            )
            _init(repo, ["claude"])
            text = (repo.root / "AGENTS.md").read_text()
            self.assertIn("`npm test`", text)
            self.assertIn("`npm run lint`", text)

    def test_stack_detection_covers_common_ecosystems(self):
        cases = {
            "go.mod": "go test ./...",
            "Cargo.toml": "cargo test",
            "pom.xml": "mvn test",
        }
        for marker, expected in cases.items():
            with self.subTest(marker=marker), TempRepo() as repo:
                repo.write(marker, "")
                self.assertEqual(stacks.detect(repo.root).test, expected)
        with self.subTest(marker="pyproject.toml"), TempRepo() as repo:
            repo.write("pyproject.toml", "")
            with patch("shutil.which", side_effect=lambda n: n if n == "python3" else None):
                self.assertEqual(stacks.detect(repo.root).test, "python3 -m unittest discover")

    def test_python_test_command_in_agents_md_has_no_absolute_path(self):
        with TempRepo() as repo:
            repo.write("pyproject.toml", "[project]\n")
            _init(repo, ["claude"])
            text = (repo.root / "AGENTS.md").read_text()
            self.assertIn("-m unittest discover", text)
            for line in text.splitlines():
                if "unittest" in line:
                    self.assertNotIn("/", line.split("unittest")[0])

    def test_makefile_targets_take_priority(self):
        with TempRepo() as repo:
            repo.write("go.mod", "")
            repo.write("Makefile", "test:\n\tgo test ./...\nlint:\n\tgolangci-lint run\n")
            commands = stacks.detect(repo.root)
            self.assertEqual((commands.test, commands.lint), ("make test", "make lint"))

    def test_pre_commit_config_detected_as_lint_runner(self):
        with TempRepo() as repo:
            repo.write(".pre-commit-config.yaml", "repos: []\n")
            commands = stacks.detect(repo.root)
            self.assertIsNotNone(commands)
            self.assertIn("run --all-files", commands.lint)

    def test_pre_commit_config_does_not_override_existing_lint(self):
        with TempRepo() as repo:
            repo.write("go.mod", "")
            repo.write(".pre-commit-config.yaml", "repos: []\n")
            commands = stacks.detect(repo.root)
            self.assertEqual(commands.lint, "go vet ./...")


class ExistingProjectTests(unittest.TestCase):
    def test_existing_agents_md_and_claude_md_are_kept_and_extended(self):
        with TempRepo() as repo:
            repo.write("AGENTS.md", "# Our rules\n\nUse tabs.\n")
            repo.write("CLAUDE.md", "Be concise.\n")
            _init(repo, ["claude"])
            _init(repo, ["claude"])  # running twice adds nothing more
            agents_md = (repo.root / "AGENTS.md").read_text()
            self.assertTrue(agents_md.startswith("# Our rules\n\nUse tabs."))
            self.assertEqual(agents_md.count(setup.START), 1)
            claude_md = (repo.root / "CLAUDE.md").read_text()
            self.assertTrue(claude_md.startswith("Be concise."))
            self.assertIn("@AGENTS.md", claude_md)

    def test_gitignore_is_left_alone_only_when_its_own_rules_ignore_the_secrets(self):
        covered = ".clerk/\n.env*\n*.pem\n*.key\n"
        leave = "leave   .gitignore (its own rules already ignore the paths clerk adds)"
        add = "add to  .gitignore (keeps secrets and local state out of git)"
        create = "create  .gitignore (keeps secrets and local state out of git)"
        cases = {  # name: (.gitignore, .git/info/exclude, expected)
            "default deny": ("*\n!/README.md\n", None, leave),
            "covers each path": (covered, None, leave),
            "misses keys": (".clerk/\n.env*\n*.pem\n", None, add),
            "root folder only": ("/.clerk/local/\n/.env\n/.env.*\n/*.pem\n/*.key\n", None, add),
            "re-allows one": (covered + "!.env.probe\n", None, add),
            "none": (None, None, create),
            # Rules outside .gitignore never reach a teammate's clone.
            "only in info/exclude": (None, covered, create),
        }
        for name, (text, exclude, expected) in cases.items():
            with self.subTest(name), TempRepo() as repo:
                if text is not None:
                    repo.write(".gitignore", text)
                if exclude is not None:
                    repo.write(".git/info/exclude", exclude)
                actions = setup.plan(repo.root, [], None, False)
                [action] = [a for a in actions if a.path == ".gitignore"]
                self.assertEqual(action.describe(), expected)

    def test_gitignore_rules_from_a_global_excludes_file_do_not_count(self):
        # Even when that file is itself named .gitignore: it never reaches a teammate.
        with TempRepo() as repo, TempRepo(init_git=False) as home:
            excludes = home.write(".gitignore", ".clerk/\n.env*\n*.pem\n*.key\n")
            repo.git("config", "core.excludesFile", str(excludes))
            [action] = [a for a in setup.plan(repo.root, [], None, False) if a.path == ".gitignore"]
            self.assertEqual(
                action.describe(), "create  .gitignore (keeps secrets and local state out of git)"
            )

    def test_existing_claude_settings_are_kept_and_old_clerk_hooks_replaced(self):
        with TempRepo() as repo:
            old = {"type": "command", "command": "clerk hook pre-tool --agent claude"}
            existing = {
                "model": "x",
                "hooks": {
                    "PreToolUse": [
                        {"matcher": "Bash", "hooks": [{"type": "command", "command": "my-check"}]},
                        {"matcher": "*", "hooks": [old]},
                    ]
                },
            }
            repo.write(".claude/settings.json", json.dumps(existing))
            _init(repo, ["claude"])
            merged = json.loads((repo.root / ".claude/settings.json").read_text())
            self.assertEqual(merged["model"], "x")
            commands = [h["command"] for g in merged["hooks"]["PreToolUse"] for h in g["hooks"]]
            self.assertEqual(commands, ["my-check", adapters.claude_command("pre-tool")])

    def test_existing_plain_git_hook_is_extended(self):
        with TempRepo() as repo:
            hook = repo.write(".git/hooks/pre-commit", "#!/bin/sh\nnpm run lint\n")
            hook.chmod(0o755)  # git ignores a hook that is not executable
            _init(repo, ["claude"])
            hook = (repo.root / ".git/hooks/pre-commit").read_text()
            self.assertIn("npm run lint", hook)
            _looks_for_clerk_itself(self, hook)

    def test_older_clerk_git_hook_is_upgraded(self):
        with TempRepo() as repo:
            old = "#!/bin/sh\n# Installed by clerk-of-works.\nexec clerk check --staged\n"
            repo.write(".git/hooks/pre-commit", old)
            _init(repo, ["claude"])
            hook = (repo.root / ".git/hooks/pre-commit").read_text()
            _looks_for_clerk_itself(self, hook)
            self.assertNotIn("exec clerk check --staged", hook)

    def test_husky_is_extended(self):
        with TempRepo() as repo:
            (repo.root / ".husky").mkdir()
            _init(repo, ["claude"])
            _looks_for_clerk_itself(self, (repo.root / ".husky/pre-commit").read_text())

    def test_pre_commit_framework_config_is_left_alone_with_yaml_hint(self):
        with TempRepo() as repo:
            repo.write(".pre-commit-config.yaml", "repos: []\n")
            actions = _init(repo, ["claude"])
            [hint] = [a for a in actions if a.path == ".pre-commit-config.yaml"]
            self.assertEqual(hint.kind, "skip")
            self.assertIn("repo: local", hint.note)
            self.assertIn("clerk-pre-commit", hint.note)
            self.assertIn("under `repos:`", hint.note)
            self.assertIn("default_install_hook_types", hint.note)
            self.assertIn("pre-commit 3.2+", hint.note)
            self.assertIn("pass_filenames: false", hint.note)
            self.assertNotIn('"$1"', hint.note)
            self.assertEqual((repo.root / ".pre-commit-config.yaml").read_text(), "repos: []\n")

    def test_existing_ci_selects_profile_a(self):
        with TempRepo() as repo:
            repo.write(".gitlab-ci.yml", "test: {}\n")
            self.assertEqual(setup.detect_profile(repo.root)[0], "A")

    def test_github_workflow_is_optional(self):
        with TempRepo() as repo:
            _init(repo, [], ci="github")
            self.assertTrue((repo.root / ".github/workflows/clerk.yml").exists())

    def test_next_steps_reassure_existing_projects(self):
        with TempRepo() as repo:
            code, out = _cli(repo, "init", "--agents", "kiro")
            self.assertEqual(code, 0)
            self.assertIn("existing code will not block you", out)


class KnownLauncherTests(unittest.TestCase):
    """Which launchers a commit and CI take for one that a clerk wrote (#446)."""

    def test_todays_launcher_is_known(self):
        """Whoever changes the launcher adds the new text to the list, and takes none away."""
        self.assertTrue(launcher.known(adapters.LAUNCHER.encode()))
        self.assertGreaterEqual(len(launcher.KNOWN), 6)

    def test_a_commit_says_what_became_of_the_launcher_on_disk(self):
        with TempRepo() as repo:
            path = repo.root / adapters.LAUNCHER_PATH
            self.assertEqual(launcher.at_commit(repo.root, git_hook=False), "")
            self.assertIn("is gone", launcher.at_commit(repo.root, git_hook=True))
            repo.write(".clerk", "a file where the folder was\n")
            self.assertIn("is gone", launcher.at_commit(repo.root, git_hook=True))
            (repo.root / ".clerk").unlink()
            repo.write(adapters.LAUNCHER_PATH, adapters.LAUNCHER)
            self.assertEqual(launcher.at_commit(repo.root, git_hook=True), "")
            path.write_text("")
            self.assertIn("is not one that this clerk knows", launcher.at_commit(repo.root, False))
            path.write_text(adapters.LAUNCHER)
            with patch.object(Path, "read_bytes", side_effect=PermissionError):
                said = launcher.at_commit(repo.root, git_hook=False)
            self.assertIn("is not one that this clerk knows", said)
            path.unlink()
            path.mkdir()
            said = launcher.at_commit(repo.root, git_hook=True)
            self.assertIn("is not one that this clerk knows", said)

    @unittest.skipUnless(hasattr(os, "mkfifo"), "no named pipes here")
    def test_a_pipe_in_its_place_does_not_hang_the_commit(self):
        with TempRepo() as repo:
            (repo.root / ".clerk/bin").mkdir(parents=True)
            os.mkfifo(repo.root / adapters.LAUNCHER_PATH)
            opened = AssertionError("the pipe was opened")
            with patch.object(Path, "read_bytes", side_effect=opened):
                said = launcher.at_commit(repo.root, git_hook=True)
            self.assertIn("is not one that this clerk knows", said)

    def test_a_commit_is_checked_though_looking_at_the_hooks_fails(self):
        with TempRepo() as repo:
            repo.write("a.txt", "a\n")
            repo.git("add", "a.txt")
            repo.write(adapters.LAUNCHER_PATH, "")
            with patch.object(setup, "old_git_hook", side_effect=RuntimeError("boom")):
                code, out = _cli(repo, "check", "--staged")
            self.assertEqual((code, "1 file" in out), (0, True), out)

    def test_only_a_commit_speaks_of_the_hooks_and_on_stderr(self):
        with TempRepo() as repo:
            repo.write("a.txt", "a\n")
            repo.git("add", "a.txt")
            repo.write(adapters.LAUNCHER_PATH, "")
            for mode, told in (("--staged", True), ("--worktree", False)):
                errors = io.StringIO()
                with redirect_stderr(errors):
                    _, out = _cli(repo, "check", mode, "--format", "json")
                self.assertTrue(json.loads(out))
                self.assertEqual("not one that this clerk knows" in errors.getvalue(), told)

    def _on_a_branch(self, before: str, after: str | None, moved: str = "") -> list:
        with TempRepo() as repo:
            repo.write(adapters.LAUNCHER_PATH, before)
            repo.git("add", "-A", "-f")
            repo.git("commit", "-q", "-m", "main")
            repo.git("branch", "base")
            path = repo.root / adapters.LAUNCHER_PATH
            if moved:
                path.rename(repo.root / moved)
            elif after is None:
                path.unlink()
            else:
                path.write_bytes(after.encode())
            repo.git("add", "-A", "-f")
            repo.git("commit", "-q", "-m", "work")
            changes = git.collect(repo.root, "base", "base")
            return launcher.check(changes, load(repo.root))

    def test_ci_names_a_launcher_that_no_clerk_wrote_and_one_taken_away(self):
        now = adapters.LAUNCHER
        for name, args, words in (
            ("edited", (now, now + "exit 0\n"), "is not one that this clerk knows"),
            ("deleted", (now, None), "takes the hook launcher away"),
            ("moved", (now, None, "hook"), "takes the hook launcher away"),
        ):
            with self.subTest(name):
                [found] = self._on_a_branch(*args)
                self.assertEqual((found.rule, found.severity), ("hook-launcher", "warn"))
                self.assertEqual(found.path, adapters.LAUNCHER_PATH)
                self.assertIn(words, found.message)
        self.assertEqual(self._on_a_branch("exit 0\n", now), [], "putting it right is no fault")

    def test_an_acceptance_of_one_launcher_does_not_cover_the_next(self):
        now = adapters.LAUNCHER
        [first], [second] = self._on_a_branch(now, "exit 0\n"), self._on_a_branch(now, "exit 1\n")
        self.assertTrue(first.fingerprint)
        self.assertNotEqual(first.fingerprint, second.fingerprint)

    def test_only_a_hook_that_init_would_replace_is_called_old(self):
        old = f"#!/bin/sh\n{setup.PRE_COMMIT_LINE} || exit 1\n"
        for name, hook, told in (
            ("older", old, True),
            ("only mentions it", f"#!/bin/sh\n# {setup.PRE_COMMIT_LINE}\necho a\n", False),
            ("not a shell script", old.replace("/bin/sh", "/usr/bin/fish"), False),
        ):
            with self.subTest(name), TempRepo() as repo:
                repo.write(".git/hooks/pre-commit", hook).chmod(0o755)
                self.assertEqual("older clerk" in setup.old_git_hook(repo.root), told)
                repo.write(".pre-commit-config.yaml", "repos: []\n")
                self.assertEqual(setup.old_git_hook(repo.root), "")
        with TempRepo() as repo:
            self.assertEqual(setup.old_git_hook(repo.root), "")
            _init(repo, ["claude"])
            self.assertEqual(setup.old_git_hook(repo.root), "")


class LauncherAndUninstallTests(unittest.TestCase):
    def test_launcher_lets_work_continue_when_clerk_is_missing(self):
        with TempRepo() as repo:
            _init(repo, ["kiro"])
            sh, env = sh_without_clerk()
            proc = subprocess.run(
                [sh, ".clerk/bin/hook", "pre-tool", "kiro"],
                cwd=repo.root,
                input="{}",
                capture_output=True,
                text=True,
                env=env,
            )
            self.assertEqual(proc.returncode, 0)
            self.assertIn("not installed", proc.stdout)

    def test_launcher_finds_clerk_in_dot_venv(self):
        with TempRepo() as repo:
            _init(repo, ["kiro"])
            sh, env = sh_without_clerk()
            venv_bin = repo.root / ".venv" / "bin"
            venv_bin.mkdir(parents=True)
            stub = venv_bin / "clerk"
            stub.write_text("#!/bin/sh\necho venv-clerk-found\n")
            stub.chmod(0o755)
            proc = subprocess.run(
                [sh, ".clerk/bin/hook", "pre-commit"],
                cwd=repo.root,
                capture_output=True,
                text=True,
                env=env,
            )
            self.assertEqual(proc.returncode, 0)
            self.assertIn("venv-clerk-found", proc.stdout)
            self.assertNotIn("not installed", proc.stdout)

    def test_launcher_finds_clerk_in_mise_shims(self):
        with TempRepo() as repo:
            _init(repo, ["kiro"])
            sh, env = sh_without_clerk()
            fake_home = repo.root / "fakehome"
            shims = fake_home / ".local/share/mise/shims"
            shims.mkdir(parents=True)
            stub = shims / "clerk"
            stub.write_text("#!/bin/sh\necho mise-clerk-found\n")
            stub.chmod(0o755)
            env["HOME"] = str(fake_home)
            proc = subprocess.run(
                [sh, ".clerk/bin/hook", "pre-commit"],
                cwd=repo.root,
                capture_output=True,
                text=True,
                env=env,
            )
            self.assertEqual(proc.returncode, 0)
            self.assertIn("mise-clerk-found", proc.stdout)
            self.assertNotIn("not installed", proc.stdout)

    def test_launcher_finds_clerk_in_pipx_local_bin(self):
        with TempRepo() as repo:
            _init(repo, ["kiro"])
            sh, env = sh_without_clerk()
            fake_home = repo.root / "fakehome"
            local_bin = fake_home / ".local/bin"
            local_bin.mkdir(parents=True)
            stub = local_bin / "clerk"
            stub.write_text("#!/bin/sh\necho pipx-clerk-found\n")
            stub.chmod(0o755)
            env["HOME"] = str(fake_home)
            proc = subprocess.run(
                [sh, ".clerk/bin/hook", "pre-commit"],
                cwd=repo.root,
                capture_output=True,
                text=True,
                env=env,
            )
            self.assertEqual(proc.returncode, 0)
            self.assertIn("pipx-clerk-found", proc.stdout)
            self.assertNotIn("not installed", proc.stdout)

    def test_agent_hook_finds_clerk_in_dot_venv(self):
        with TempRepo() as repo:
            _init(repo, ["claude"])
            sh, env = sh_without_clerk()
            venv_bin = repo.root / ".venv" / "bin"
            venv_bin.mkdir(parents=True)
            stub = venv_bin / "clerk"
            stub.write_text('#!/bin/sh\necho agent-venv-found "$@"\n')
            stub.chmod(0o755)
            proc = subprocess.run(
                [sh, ".clerk/bin/hook", "pre-tool", "claude"],
                cwd=repo.root,
                input="{}",
                capture_output=True,
                text=True,
                env=env,
            )
            self.assertEqual(proc.returncode, 0)
            self.assertIn("agent-venv-found", proc.stdout)
            self.assertIn("hook pre-tool --agent claude", proc.stdout)
            self.assertNotIn("not installed", proc.stdout)

    def test_agent_hook_finds_clerk_in_mise_shims(self):
        with TempRepo() as repo:
            _init(repo, ["claude"])
            sh, env = sh_without_clerk()
            fake_home = repo.root / "fakehome"
            shims = fake_home / ".local/share/mise/shims"
            shims.mkdir(parents=True)
            stub = shims / "clerk"
            stub.write_text('#!/bin/sh\necho agent-mise-found "$@"\n')
            stub.chmod(0o755)
            env["HOME"] = str(fake_home)
            proc = subprocess.run(
                [sh, ".clerk/bin/hook", "pre-tool", "claude"],
                cwd=repo.root,
                input="{}",
                capture_output=True,
                text=True,
                env=env,
            )
            self.assertEqual(proc.returncode, 0)
            self.assertIn("agent-mise-found", proc.stdout)
            self.assertIn("hook pre-tool --agent claude", proc.stdout)
            self.assertNotIn("not installed", proc.stdout)

    def test_agent_hook_finds_clerk_in_pipx_local_bin(self):
        with TempRepo() as repo:
            _init(repo, ["claude"])
            sh, env = sh_without_clerk()
            fake_home = repo.root / "fakehome"
            local_bin = fake_home / ".local/bin"
            local_bin.mkdir(parents=True)
            stub = local_bin / "clerk"
            stub.write_text('#!/bin/sh\necho agent-pipx-found "$@"\n')
            stub.chmod(0o755)
            env["HOME"] = str(fake_home)
            proc = subprocess.run(
                [sh, ".clerk/bin/hook", "pre-tool", "claude"],
                cwd=repo.root,
                input="{}",
                capture_output=True,
                text=True,
                env=env,
            )
            self.assertEqual(proc.returncode, 0)
            self.assertIn("agent-pipx-found", proc.stdout)
            self.assertIn("hook pre-tool --agent claude", proc.stdout)
            self.assertNotIn("not installed", proc.stdout)

    def test_uninstall_removes_hooks_but_keeps_user_content(self):
        with TempRepo() as repo:
            repo.write(".claude/settings.json", json.dumps({"model": "x"}))
            _init(repo)
            report = setup.uninstall(repo.root)
            settings = json.loads((repo.root / ".claude/settings.json").read_text())
            self.assertEqual(settings, {"model": "x"})
            self.assertFalse((repo.root / ".kiro/hooks/clerk.json").exists())
            self.assertFalse((repo.root / ".git/hooks/pre-commit").exists())
            self.assertTrue((repo.root / "AGENTS.md").exists())
            self.assertNotIn("AGENTS.md", report[-1])
            self.assertTrue(any(line.startswith("  - AGENTS.md: ") for line in report), report)

    def test_uninstall_leaves_settings_that_it_does_not_change(self):
        for text in ('{"hooks": {}}', '{"model":"x"}', "[]", '{"hooks": {"Stop": ["x"]}}', "{"):
            with self.subTest(text), TempRepo() as repo:
                repo.write(".claude/settings.json", text)
                setup.uninstall(repo.root)
                self.assertEqual((repo.root / ".claude/settings.json").read_text(), text)

    def test_uninstall_keeps_the_launcher_while_a_place_cannot_be_read(self):
        for place in (".gitattributes", ".claude/settings.local.json", "Jenkinsfile"):
            with self.subTest(place), TempRepo() as repo:
                _init(repo)
                real = setup._read_hook

                def refuse(path, place=place, real=real):
                    if path.as_posix().endswith(place):
                        raise PermissionError(13, "Permission denied")
                    return real(path)

                repo.write(place, "x\n")
                with patch.object(setup, "_read_hook", refuse):
                    report = "\n".join(setup.uninstall(repo.root))
                self.assertIn(f"  - {place}: could not be read", report)
                self.assertTrue((repo.root / adapters.LAUNCHER_PATH).exists())

    def test_uninstall_keeps_the_launcher_if_git_cannot_search_the_project(self):
        for answer in (([], False), ([("a.sh", f"sh {adapters.LAUNCHER_PATH}")], True)):
            with TempRepo() as repo:
                _init(repo)
                with patch.object(setup.git, "lines_with", return_value=answer):
                    setup.uninstall(repo.root)
                self.assertTrue((repo.root / adapters.LAUNCHER_PATH).exists())

    def test_what_names_the_launcher(self):
        line = f"sh {adapters.LAUNCHER_PATH} pre-commit\n"
        for path, text, stays in (
            ("a b.sh", line, True),
            ("a.sh", f"  # {line}", False),
            ("notes.md", line, False),
            (".claude/settings.local.json", line, True),
            (".git/hooks/post-merge", line, True),
            ("mac.sh", f"# x\r{line}", True),
        ):
            with self.subTest(path), TempRepo() as repo:
                _init(repo)
                (repo.root / path).parent.mkdir(parents=True, exist_ok=True)
                (repo.root / path).write_bytes(text.encode())
                repo.git("config", "grep.lineNumber", "true")
                repo.git("config", "submodule.recurse", "true")
                report = "\n".join(setup.uninstall(repo.root))
                self.assertEqual((repo.root / adapters.LAUNCHER_PATH).exists(), stays, report)
                self.assertEqual(f"  - {path}: names {adapters.LAUNCHER_PATH}" in report, stays)
                self.assertEqual("  - .clerk: holds the hook file that must stay" in report, stays)

    def test_a_folder_that_cannot_be_looked_into_does_not_end_uninstall(self):
        real = os.stat
        for folder in (".claude", ".agents/skills", ".github", ".clerk"):
            with self.subTest(folder), TempRepo() as repo:
                _init(repo)
                repo.write("t.sh", f"sh {adapters.LAUNCHER_PATH}\n")
                closed = f"{(repo.root / folder).as_posix()}/"

                def refuse(path, *args, closed=closed, **more):
                    if str(path).replace(os.sep, "/").startswith(closed):
                        raise PermissionError(13, "Permission denied")
                    return real(path, *args, **more)

                with patch.object(os, "stat", refuse):
                    report = "\n".join(setup.uninstall(repo.root))
                self.assertRegex(report, rf"  - {re.escape(folder)}/.*: could not be read")
                self.assertTrue((repo.root / adapters.LAUNCHER_PATH).exists())

    def test_uninstall_looks_in_folders_of_the_hooks_folder(self):
        with TempRepo() as repo:
            _init(repo)
            hook = repo.root / ".git/hooks/pre-commit.d/10"
            hook.parent.mkdir()
            hook.write_text(f"sh {adapters.LAUNCHER_PATH} pre-commit || exit 1\n")
            report = "\n".join(setup.uninstall(repo.root))
            self.assertIn("  - .git/hooks/pre-commit.d/10: names ", report)
            self.assertTrue((repo.root / adapters.LAUNCHER_PATH).exists())

    @unittest.skipIf(os.name == "nt", "there is no /dev/null")
    def test_hooks_switched_off_do_not_keep_the_launcher(self):
        with TempRepo() as repo:
            _init(repo)
            repo.git("config", "core.hooksPath", "/dev/null")
            report = "\n".join(setup.uninstall(repo.root))
            self.assertNotIn("/dev/null: could not", report)
            self.assertFalse((repo.root / adapters.LAUNCHER_PATH).exists())

    def test_uninstall_says_what_it_removed_from_a_skill_folder_that_stays(self):
        with TempRepo() as repo:
            _init(repo)
            folder = str(Path(adapters.SKILL_PATH).parent.as_posix())
            repo.write(f"{folder}/mine.md", "mine\n")
            report = setup.uninstall(repo.root)
            self.assertIn(f"removed {adapters.SKILL_PATH}", report)
            self.assertIn(
                f"  - {folder}: stays, as it holds files that Clerk did not write", report
            )

    def test_settings_nested_too_deep_do_not_end_uninstall(self):
        with TempRepo() as repo:
            repo.write(".claude/settings.json", "[" * 200_000)
            self.assertIn("left .claude/settings.json: ", "\n".join(setup.uninstall(repo.root)))

    def test_init_git_keeps_a_virtual_environment_out_too(self):
        with TempRepo() as repo:
            (repo.root / ".git").rename(repo.root / "was-git")  # Windows deletes no read-only file
            repo.write(".gitignore", "# clerk-of-works\n.env\n")
            repo.write(".venv/x.py", "x = 1\n")
            setup.apply(repo.root, setup.plan(repo.root, ["claude"], None, True))
            self.assertEqual(repo.git("status", "--porcelain", "--", ".venv"), "")

    def test_new_hooks_in_a_folder_of_the_project_are_to_be_committed(self):
        with TempRepo() as repo:
            _init(repo)
            repo.git("add", "-A")
            repo.git("commit", "-q", "--no-gpg-sign", "-m", "set up")
            self.assertFalse(setup.something_to_commit(repo.root))
            repo.git("config", "core.hooksPath", ".githooks")
            _init(repo)
            self.assertTrue(setup.something_to_commit(repo.root))

    def test_a_search_that_git_did_not_finish_is_not_complete(self):
        for code, said, complete in ((0, "", True), (1, "", True), (1, "error: x", False),
                                     (128, "", False), (None, "", False)):  # fmt: skip
            with patch.object(git, "_exec", return_value=(code, "", said)):
                self.assertEqual(git.lines_with(Path(), "x"), ([], complete), (code, said))

    def test_an_index_that_git_cannot_read_does_not_end_init_over_a_venv(self):
        with TempRepo() as repo:
            repo.write(".venv/x.py", "x = 1\n")
            self.assertTrue(setup._venv_would_be_added(repo.root))
            (repo.root / ".git/index").write_bytes(b"not an index, but long enough to be read")
            self.assertFalse(setup._venv_would_be_added(repo.root))

    def test_the_main_branch_of_the_project(self):
        origin = ("remote", "add", "origin", "https://example.org/x.git")
        for base, commands, want in (
            ("release/1.0", [], "release/1.0"),
            ("origin/release/1.0", [origin], "release/1.0"),
            ("refs/heads/trunk", [], "trunk"),
            ("HEAD", [], "main"),
            ("a" * 40, [], "main"),
            ("", [("branch", "-m", "trunk")], ""),
            ("", [("branch", "-m", "trunk"), ("config", "init.defaultBranch", "trunk")], "trunk"),
            ("", [origin], ""),
        ):
            with self.subTest(base=base, commands=commands), TempRepo() as repo:
                for command in commands:
                    repo.git(*command)
                if base:
                    repo.write(".clerk/config.toml", f'[team]\nbase = "{base}"\n')
                self.assertEqual(setup._main_branch(repo.root), want)
        with TempRepo() as repo:
            for text in ("[team\n", "team = 1\n", "[team]\nbase = 3\n"):
                repo.write(".clerk/config.toml", text)
                self.assertEqual(setup._main_branch(repo.root), "main", text)

    def test_a_branch_name_is_quoted_and_a_persons_list_is_not_judged(self):
        with TempRepo() as repo:
            repo.write(".clerk/config.toml", '[team]\nbase = "1.0"\n')
            setup.apply(repo.root, setup.plan(repo.root, ["claude"], "github", False))
            flow = repo.root / ".github/workflows/clerk.yml"
            self.assertIn('    branches: ["1.0"]\n', flow.read_text())
            self.assertIsNone(setup.push_gap(repo.root))
            text = flow.read_text()
            flow.write_text(text.replace('["1.0"]', "[main]"))
            self.assertIn("your main branch is `1.0`", setup.push_gap(repo.root).why)
            flow.write_text(text.replace('["1.0"]', "[main, dev]"))
            self.assertIsNone(setup.push_gap(repo.root))

    def test_kiro_hooks_use_the_documented_schema(self):
        config = adapters.kiro_hooks()
        self.assertEqual(config["version"], "v1")
        triggers = {h["trigger"] for h in config["hooks"]}
        self.assertEqual(triggers, {"PreToolUse", "PostToolUse", "Stop"})
        self.assertTrue(all(h["action"]["type"] == "command" for h in config["hooks"]))


class CheckAndExplainTests(unittest.TestCase):
    def test_nothing_staged_gives_a_hint(self):
        with TempRepo() as repo:
            code, out = _cli(repo, "check")
            self.assertEqual(code, 0)
            self.assertIn("nothing staged", out)

    def test_check_reports_file_and_line_counts(self):
        with TempRepo() as repo:
            repo.stage("app.py", "x = 1\ny = 2\n")
            code, out = _cli(repo, "check")
            self.assertEqual(code, 0)
            self.assertIn("1 file,", out)
            self.assertIn("2 added lines", out)

    def test_check_json_includes_counts(self):
        with TempRepo() as repo:
            repo.stage("app.py", "x = 1\n")
            code, out = _cli(repo, "check", "--format", "json")
            self.assertEqual(code, 0)
            doc = json.loads(out)
            self.assertEqual(doc["files_checked"], 1)
            self.assertEqual(doc["lines_checked"], 1)

    def test_empty_worktree_hints_at_base_when_ahead(self):
        with TempRepo() as repo:
            repo.git("checkout", "-b", "feat/x")
            repo.write("app.py", "x = 1\n")
            repo.git("add", ".")
            repo.git("commit", "-q", "-m", "feature")
            code, out = _cli(repo, "check", "--worktree")
            self.assertEqual(code, 0)
            self.assertIn("ahead of", out)
            self.assertIn("--base", out)

    def test_empty_worktree_no_commits_ahead(self):
        with TempRepo() as repo:
            code, out = _cli(repo, "check", "--worktree")
            self.assertEqual(code, 0)
            self.assertIn("nothing to check", out)

    def test_empty_worktree_json_includes_counts_and_hint(self):
        with TempRepo() as repo:
            repo.git("checkout", "-b", "feat/x")
            repo.write("app.py", "x = 1\n")
            repo.git("add", ".")
            repo.git("commit", "-q", "-m", "feature")
            code, out = _cli(repo, "check", "--worktree", "--format", "json")
            self.assertEqual(code, 0)
            doc = json.loads(out)
            self.assertEqual(doc["files_checked"], 0)
            self.assertEqual(doc["lines_checked"], 0)
            self.assertGreater(doc["commits_ahead"], 0)
            self.assertIn("hint", doc)

    def test_large_audits_are_summarised(self):
        with TempRepo() as repo:
            marker = "# " + "TO" + "DO later\n"
            for i in range(30):
                repo.stage(f"f{i}.py", marker)
            code, out = _cli(repo, "check", "--all")
            self.assertEqual(code, 0)
            self.assertIn("30 findings", out)
            self.assertIn("--full", out)

    def test_explain_teaches_what_why_and_fix(self):
        with TempRepo() as repo:
            _, out = _cli(repo, "explain", "change-size")
            self.assertIn("Why:", out)
            _, listing = _cli(repo, "explain")
            self.assertIn("secrets", listing)


class TaskStateTests(unittest.TestCase):
    def test_start_log_and_status(self):
        with TempRepo() as repo:
            tasks.start(repo.root, "PAY-12", "Refund flow")
            tasks.log(repo.root, "PAY-12", "added refund model; next: API")
            progress = (repo.root / ".clerk/state/PAY-12/progress.md").read_text()
            self.assertIn("next: API", progress)
            lines = tasks.status(repo.root)
            self.assertIn("PAY-12: Refund flow (0/0 features passing)", lines[0])

    def test_status_hints_when_no_features_tracked_but_has_progress(self):
        with TempRepo() as repo:
            tasks.start(repo.root, "T1", "Login")
            tasks.log(repo.root, "T1", "started work on login form")
            lines = tasks.status(repo.root)
            hint_lines = [ln for ln in lines if "hint:" in ln]
            self.assertEqual(len(hint_lines), 1)
            self.assertIn("no features tracked", hint_lines[0])
            self.assertIn("clerk task feature T1 add", hint_lines[0])

    def test_status_no_hint_on_fresh_task(self):
        with TempRepo() as repo:
            tasks.start(repo.root, "T0", "Fresh task")
            lines = tasks.status(repo.root)
            hint_lines = [ln for ln in lines if "hint:" in ln]
            self.assertEqual(len(hint_lines), 0)

    def test_status_no_hint_when_features_exist(self):
        with TempRepo() as repo:
            tasks.start(repo.root, "T2", "Signup")
            tasks.add_feature(repo.root, "T2", "user can register")
            lines = tasks.status(repo.root)
            hint_lines = [ln for ln in lines if "hint:" in ln]
            self.assertEqual(len(hint_lines), 0)

    def test_invalid_or_duplicate_task_ids_are_rejected(self):
        with TempRepo() as repo:
            with self.assertRaises(tasks.TaskError):
                tasks.start(repo.root, "../escape", "x")
            tasks.start(repo.root, "T1", "x")
            with self.assertRaises(tasks.TaskError):
                tasks.start(repo.root, "T1", "x")


class PutAwayNotesTests(unittest.TestCase):
    """What the card's own tests (tests/test_card_241.py) do not reach."""

    maxDiff = None

    def setUp(self):
        self.team = TeamRepos()
        self.addCleanup(self.team.__exit__)
        self.repo = self.team.alice
        self.repo.write(".git/info/exclude", ".clerk/local/\n")

    def commit(self, message="work", repo=None):
        repo = repo or self.repo
        repo.git("add", "-A")
        repo.git("commit", "-q", "-m", message)
        return repo.git("rev-parse", "HEAD").strip()

    def begin(self, task="T1", note="built"):
        """A finished task, committed on a branch of its own."""
        self.repo.git("checkout", "-q", "-B", f"work-{task}")
        if not (self.repo.root / ".clerk/state" / task).exists():
            tasks.start(self.repo.root, task, f"Title {task}")
            tasks.write_scope(self.repo.root, task, [])
        tasks.log(self.repo.root, task, note)
        return self.commit()

    def clear(self, task="T1"):
        return tasks.clear_notes(self.repo.root, task, "origin/main")

    def on_main(self, task, note):
        """A colleague brings notes to main, and this branch merges it."""
        bob = self.team.bob
        if not (bob.root / ".clerk/state" / task).exists():
            tasks.start(bob.root, task, f"Title {task}")
        tasks.log(bob.root, task, note)
        self.commit(repo=bob)
        bob.git("push", "-q", "origin", "main")
        self.repo.git("fetch", "-q")

    def test_the_printed_handover_is_exact(self):
        self.repo.git("checkout", "-q", "-b", "work")
        tasks.start(self.repo.root, "T1", "Refunds")
        tasks.add_feature(self.repo.root, "T1", "it refunds")
        tasks.set_passing(self.repo.root, "T1", 1)
        tasks.log(self.repo.root, "T1", "first")
        tasks.log(self.repo.root, "T1", "last, in\n- two lines")
        self.repo.write(".clerk/state/T1/open-questions.md", "# Open questions\n\nWho pays?\n")
        held = self.commit()
        said = re.sub(r"(?m)^\d{4}-\d\d-\d\d \d\d:\d\d UTC", "<time>", self.clear())
        self.assertEqual(
            said,
            "T1: Refunds\n"
            f"notes put away; commit {held} still holds them\n"
            "features:\n[x] 1. it refunds\nopen questions:\nWho pays?\n"
            "last note:\n<time>: last, in\n- two lines",
        )

    def test_main_brought_in_does_not_pass_for_notes_put_away(self):
        self.on_main("T1", "part one")
        self.on_main("OTHER", "one")
        self.repo.git("merge", "-q", "origin/main")
        held = self.begin()
        self.clear()
        for turn in ("two", "three"):  # main's notes of both tasks move on, and come in
            self.on_main("T1", turn)
            self.on_main("OTHER", turn)
            self.repo.git("merge", "-q", "--no-edit", "origin/main")
        self.assertEqual(tasks.put_away(self.repo.root, "origin/main"), {"T1": held})

    def test_notes_settled_in_a_merge_are_found_in_the_merge(self):
        self.begin()
        self.repo.git("branch", "-q", "other")
        self.begin(note="mine")
        self.repo.git("checkout", "-q", "other")
        tasks.log(self.repo.root, "T1", "theirs")
        self.commit()
        self.repo.git("checkout", "-q", "work-T1")
        with self.assertRaises(subprocess.CalledProcessError):
            self.repo.git("merge", "-q", "other")
        self.repo.write(".clerk/state/T1/progress.md", "# T1: Title T1\n\n- mine and theirs\n")
        held = self.commit("settled")
        self.clear()
        self.assertEqual(tasks.put_away(self.repo.root, "origin/main"), {"T1": held})

    def test_two_peoples_notes_that_merge_cleanly_all_come_back(self):
        self.begin()
        self.repo.git("branch", "-q", "other")
        self.begin(note="IMPORTANT last note")
        self.repo.git("checkout", "-q", "other")
        self.repo.write(".clerk/state/T1/open-questions.md", "Who pays?\n")
        self.commit()
        self.repo.git("checkout", "-q", "work-T1")
        self.repo.git("merge", "-q", "--no-edit", "other")
        held = self.repo.git("rev-parse", "HEAD").strip()
        self.assertIn(held, self.clear())
        self.assertEqual(tasks.put_away(self.repo.root, "origin/main"), {"T1": held})

    def test_what_git_says_of_signatures_is_not_read_as_a_commit(self):
        self.repo.git("config", "log.showSignature", "true")
        self.begin()
        # A signature nobody can check, as a commit made with somebody else's key has.
        raw = self.repo.git("cat-file", "commit", "HEAD").replace(
            "\n\n",
            "\ngpgsig -----BEGIN PGP SIGNATURE-----\n \n x\n -----END PGP SIGNATURE-----\n\n",
            1,
        )
        held = self.repo.git("hash-object", "-t", "commit", "-w", "--stdin", data=raw).strip()
        self.repo.git("reset", "-q", "--hard", held)
        self.clear()
        self.assertEqual(tasks.put_away(self.repo.root, "origin/main"), {"T1": held})

    @unittest.skipIf(SH is None, "a git hook needs a shell")
    def test_a_hook_that_changes_the_notes_in_the_commit_is_told(self):
        self.on_main("T1", "part one")
        self.repo.git("merge", "-q", "origin/main")
        self.begin()
        path = ".clerk/state/T1/progress.md"
        hook = self.repo.write(
            ".git/hooks/pre-commit", f"#!/bin/sh\necho x >>{path}\ngit add {path}\n"
        )
        hook.chmod(0o755)
        with self.assertRaisesRegex(tasks.TaskError, "a git hook changed the notes"):
            self.clear()

    def test_a_task_whose_file_looks_moved_to_another_is_still_open(self):
        self.on_main("OLD", "done")
        self.repo.git("merge", "-q", "origin/main")
        self.repo.git("checkout", "-q", "-b", "work")
        folder = self.repo.root / ".clerk/state"
        (folder / "NEW").mkdir()
        (folder / "OLD/progress.md").rename(folder / "NEW/progress.md")
        self.commit()
        self.assertEqual(tasks._tasks_brought(self.repo.root, "origin/main"), {"OLD", "NEW"})
        shown = [ln.split(":")[0] for ln in tasks.open_status(self.repo.root, "origin/main")]
        self.assertEqual([s for s in shown if not s.startswith(" ")], ["NEW", "OLD"])

    def test_status_counts_a_list_without_features_and_leaves_out_other_folders(self):
        self.repo.write(".clerk/state/A/feature-list.json", '{"task": "A", "title": "x"}\n')
        self.repo.write(".clerk/state/B/design.md", "ours\n")
        self.commit()
        self.repo.git("push", "-q", "origin", "main")
        more = (
            "clerk: 1 more came from origin/main and are not open here;"
            " `clerk task status --all` lists them"
        )
        said = _cli(self.repo, "task", "status")[1].splitlines()
        self.assertEqual(said, ["clerk: no open tasks", more])
        self.assertIn("B: (unreadable", _cli(self.repo, "task", "status", "--all")[1])

    def test_a_refused_commit_in_the_middle_of_a_merge_puts_everything_back(self):
        self.begin()
        self.on_main("OTHER", "one")
        self.repo.git("merge", "-q", "--no-commit", "--no-ff", "origin/main")
        before = self.repo.git("status", "--porcelain")
        with self.assertRaisesRegex(tasks.TaskError, "the notes are back where they were"):
            self.clear()
        self.assertEqual(self.repo.git("status", "--porcelain"), before)

    def test_a_worktree_is_asked_about_the_branch_it_starts_from(self):
        held = self.begin()
        self.clear()
        root = self.repo.root
        tasks.refuse_if_away(root, "T1", "origin/main", "origin/main")
        for ref in ("", "HEAD"):
            with self.assertRaises(tasks.TaskError) as caught:
                tasks.refuse_if_away(root, "T1", "origin/main", ref)
            self.assertEqual(str(caught.exception), tasks._way_back("T1", held))
        self.repo.git("checkout", held, "--", ".clerk/state/T1")
        tasks.refuse_if_away(root, "T1", "origin/main")
        with self.assertRaises(tasks.TaskError):  # a new worktree would not have them
            tasks.refuse_if_away(root, "T1", "origin/main", "HEAD")

    def test_nobody_is_warned_of_their_own_branch_or_of_an_earlier_parts_scope(self):
        root = self.repo.root
        tasks.start(root, "T1", "Part one")
        tasks.write_scope(root, "T1", ["old/**"])
        self.commit()
        self.repo.git("push", "-q", "origin", "main")
        self.repo.git("checkout", "-q", "-b", "work")
        tasks.write_scope(root, "T1", ["new/**"])
        self.commit()
        self.clear()
        self.repo.write(".clerk/state/T1/design.md", "ours\n")
        self.commit()
        self.repo.git("push", "-q", "origin", "work")

        def warned(repo, scope):
            return team.scope_overlap(team.team_view(repo.root, load(repo.root)), [scope])

        self.assertEqual(warned(self.repo, "new/a.py"), [])
        self.team.bob.git("fetch", "-q")
        self.assertEqual(len(warned(self.team.bob, "new/a.py")), 1)
        self.assertEqual(warned(self.team.bob, "old/a.py"), [])

    def test_summary_names_every_task_that_comes_along(self):
        self.begin("T1")
        self.begin("T2")
        said = tasks.summary(self.repo.root, "", "origin/main").splitlines()
        named = [ln.split("`")[1] for ln in said if ln.startswith("- merging brings")]
        self.assertEqual(named, [".clerk/state/T1/", ".clerk/state/T2/"])

    def test_summary_does_not_say_that_deleted_notes_come_along(self):
        self.on_main("OLD", "done")
        self.repo.git("merge", "-q", "origin/main")
        self.repo.git("checkout", "-q", "-b", "tidy")
        self.repo.git("rm", "-rq", ".clerk/state/OLD")
        self.commit()
        said = tasks.summary(self.repo.root, "OLD", "origin/main")
        self.assertNotIn("merging brings", said)


if __name__ == "__main__":
    unittest.main()
