"""The card for issue #577 (work/577/card.md), as tests. The marked ones fail today; the marks come
off in the pull request that builds it. The three without a mark must go on passing.

Each test runs `clerk`, or the hook that `clerk init` writes, in a throwaway project, as a newcomer
or an agent would. What none shows: a session in a real cloud, or that a page is clear.
"""

import json
import os
import re
import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HOW_TO = ROOT / "docs/how-to"
CONFIG = ".clerk/config.toml"
FILLED = '[project]\nname = "x"\n[tool.ruff]\n[tool.pytest.ini_options]\n[tool.mypy]\n'

# The fixed words on the card. The tests read no others.
WINDOW = (
    "If your model's window is larger, ask a person to set `window_tokens` under `[context]` in"
    " .clerk/config.toml."
)
STRICT = "Strict mode: warnings fail this check."
FAILS = 'Warnings fail this check: `{} = "warn"` under `[checks]` in .clerk/config.toml.'
NOT_CHANGED = "your own pipeline files are not changed"
FILL_IN = "<!-- Fill in: how to install, run, test and lint this project. -->"
CHECK_THESE = (
    "<!-- Check these two, and add what else this project has: how to install and run it,"
    " a type check, a format check. -->"
)
SET_HEAD = "git remote set-head {} --auto"
TOLD = (
    "run `git remote set-head {0} --auto` (fails if the remote is empty), then `clerk doctor`."
    " If it still says this, a person changes the file if `{1}` is wrong, or sets"
    ' `base = "{1}"` under `[team]` in .clerk/config.toml if it is right'
)
DOES = "only for what the change itself does, such as a line it adds or an assertion it takes out"
PERSON = "## What is left for a person"
CLOUD = "## Install it for an agent in the cloud"


class Project:
    def __init__(self, test: unittest.TestCase) -> None:
        folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        test.addCleanup(folder.cleanup)
        self.top = Path(folder.name).resolve()
        self.at = self.top / "project"
        self.at.mkdir()
        self.git("init", "-q", "-b", "main")
        self.commit({"app.py": "x = 1\n"})

    def env(self, **more: str) -> dict[str, str]:
        kept = {k: v for k, v in os.environ.items() if not k.startswith(("CI", "CLERK", "GIT_"))}
        kept |= {"PYTHONPATH": str(ROOT / "src"), "CLERK_NO_UPDATE_CHECK": "1"}
        kept |= {"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}
        for who in ("AUTHOR", "COMMITTER"):
            kept |= {f"GIT_{who}_NAME": "A Person", f"GIT_{who}_EMAIL": "person@example.com"}
        return kept | more

    def git(self, *args: str) -> str:
        done = subprocess.run(
            ["git", "-c", f"core.hooksPath={os.devnull}", *args],
            cwd=self.at, env=self.env(), capture_output=True, text=True, check=True,
        )  # fmt: skip
        return done.stdout

    def commit(self, files: dict[str, str]) -> None:
        for name, text in files.items():
            (self.at / name).parent.mkdir(parents=True, exist_ok=True)
            (self.at / name).write_text(text, encoding="utf-8")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "change")

    def clerk(self, *args: str, said: str = "", **env: str) -> tuple[int, str]:
        done = subprocess.run(
            [sys.executable, "-m", "clerk_of_works", *args],
            cwd=self.at, env=self.env(**env), input=said, capture_output=True, text=True,
        )  # fmt: skip
        return done.returncode, done.stdout + done.stderr

    def init(self, *more: str) -> str:
        code, out = self.clerk("init", "--agents", "claude", *more)
        assert code == 0, out
        return out

    def hook(self, event: str, tool: str, given: dict, session: str = "s", **more) -> str:
        told = {"session_id": session, "tool_name": tool, "tool_input": given, "cwd": str(self.at)}
        return "{}\n{}".format(*self.clerk("hook", event, "--agent", "claude",
                                           said=json.dumps(told | more)))  # fmt: skip


def section(page: str, heading: str) -> str:
    text = (HOW_TO / page).read_text(encoding="utf-8")
    return text.partition(f"{heading}\n")[2].partition("\n## ")[0]


class CardTests(unittest.TestCase):
    maxDiff = None

    def context(self, project: Project, used: int, session: str = "") -> str:
        log = project.top / f"{used}.jsonl"
        log.write_text(json.dumps({"message": {"usage": {"input_tokens": used}}}) + "\n")
        given, session = {"file_path": "app.py", "at": used}, session or str(used)
        said = project.hook("post-tool", "Read", given, session, transcript_path=str(log))
        found = re.search(r"clerk: context about .*?(?=\\n|\"\}|\n|$)", said)
        return found[0] if found else ""

    @unittest.expectedFailure
    def test_2_the_context_warning_names_the_size_it_assumes_and_the_setting(self):
        project = Project(self)
        project.init()
        for used, pct, advice in (
            (174_000, 87, "Stop now: write a handoff note"),
            (150_000, 75, "Write progress and open questions"),
            (110_000, 55, "Finish the current step"),
        ):
            with self.subTest(used=used):
                said = self.context(project, used)
                start = f"clerk: context about {pct}% full ({used // 1000}k of 200k tokens). "
                self.assertTrue(said.startswith(start + advice), f"card, Context, N2: {said}")
                self.assertTrue(said.endswith(WINDOW), f"card, Context: {said}")
        self.assertEqual(self.context(project, 90_000), "", "card, Context: below every level")
        for used in (110_000, 150_000, 174_000):
            with self.subTest("one session that grows", used=used):
                self.assertIn(f"({used // 1000}k of", self.context(project, used, "one"), "N2")
        config = (project.at / CONFIG).read_text().replace("200000", "400000")
        (project.at / CONFIG).write_text(config)
        self.assertEqual(self.context(project, 174_001), "", "card, Context")
        said = self.context(project, 348_000)
        self.assertIn("87% full (348k of 400k tokens). Stop now", said, "card, Context, N2")
        self.assertNotIn("window_tokens", said, "card, Context: a person has set it")

    @unittest.expectedFailure
    def test_5_the_line_on_warnings_names_what_makes_them_fail(self):
        main, own = 'ci_fail_on = "warn"\n', 'fail_on = "warn"\n'
        for settings, args, ci, want in (
            # The branch sets another one, which judges nothing until it is merged.
            ((main, own), (), "true", FAILS.format("ci_fail_on")),
            ('ci_fail_on = "warn"\n', (), "true", FAILS.format("ci_fail_on")),
            ('fail_on = "warn"\n', (), "", FAILS.format("fail_on")),
            ('fail_on = "warn"\nci_fail_on = "warn"\n', (), "true", FAILS.format("fail_on")),
            ('ci_fail_on = "warn"\n', ("--strict",), "true", STRICT),
            ("", ("--strict",), "", STRICT),
            ('ci_fail_on = "warn"\n', (), "", ""),
        ):
            with self.subTest(settings=settings, args=args, ci=ci):
                project = Project(self)
                tests = "def test_a():\n    assert 1\n    assert 2\n"
                on_main, *later = (settings,) if isinstance(settings, str) else settings
                project.commit({CONFIG: f"[checks]\n{on_main}", "test_a.py": tests})
                project.git("checkout", "-q", "-b", "change")
                project.commit({"test_a.py": tests.replace("    assert 2\n", ""), "app.py": "y\n"})
                for text in later:
                    project.commit({CONFIG: f"[checks]\n{text}"})
                env = {"CI": ci} if ci else {}
                code, out = project.clerk("check", "--base", "main", *args, **env)
                self.assertIn("test-weakening", out)
                self.assertEqual(code, 1 if want else 0, "N2: what fails is as today")
                lines = [x for x in out.splitlines() if "arnings fail this check" in x]
                self.assertEqual(lines, [want] if want else [], "card, What makes warnings fail")
        for settings, args, want in (
            ('fail_on = "warn"\n', (), FAILS.format("fail_on")),
            ("", ("--strict",), STRICT),
        ):
            for how in ("--staged", "--worktree"):
                with self.subTest("before a commit", args=args, how=how):
                    project = Project(self)
                    project.commit({CONFIG: f"[checks]\n{settings}", "test_a.py": tests})
                    (project.at / "test_a.py").write_text("def test_a():\n    assert 1\n")
                    (project.at / "app.py").write_text("y = 1\n")
                    if how == "--staged":
                        project.git("add", "-A")
                    code, out = project.clerk("check", how, *args)
                    self.assertEqual(code, 1, "N2")
                    self.assertIn(want, out.splitlines(), "N2: it still says why")

    @unittest.expectedFailure
    def test_6_init_does_not_say_that_ci_is_left_alone_and_then_add_a_pipeline(self):
        project = Project(self)
        mine = {".github/workflows/ours.yml": "name: ours\n"}
        project.commit(mine)
        for more in (("--dry-run", "--ci", "github"), ("--ci", "github"), ()):
            with self.subTest(more):
                out = project.init(*more)
                self.assertNotIn("left alone", out, "card, The pipeline")
                self.assertIn(f"Project: uses GitHub Actions; {NOT_CHANGED}.", out)
        self.assertEqual((project.at / next(iter(mine))).read_text(), "name: ours\n", "N3")
        self.assertIn(
            f"info set-up: uses GitHub Actions; {NOT_CHANGED}", project.clerk("doctor")[1]
        )

    @unittest.expectedFailure
    def test_7_agents_md_does_not_ask_to_fill_in_what_is_filled_in(self):
        for name, files, want, other in (
            ("both", {"pyproject.toml": FILLED}, CHECK_THESE, FILL_IN),
            ("no lint", {"requirements.txt": "x\n"}, FILL_IN, CHECK_THESE),
            ("neither", {}, FILL_IN, CHECK_THESE),
        ):
            with self.subTest(name):
                project = Project(self)
                project.commit(files or {"app.py": "x = 2\n"})
                project.init()
                text = (project.at / "AGENTS.md").read_text(encoding="utf-8")
                self.assertIn(want, text, "card, AGENTS.md")
                self.assertNotIn(other, text, "card, AGENTS.md")
                if name == "both":
                    self.assertIn("- Test: `pytest`\n- Lint: `ruff check .`\n", text)
                self.assertIn("clerk wrote it, and its rules are in it", project.init(), "N3")

    @unittest.expectedFailure
    def test_8_the_command_that_an_agent_may_run_comes_first_and_works(self):
        alone = Project(self)
        alone.git("branch", "work")
        said = alone.init("--ci", "github")
        self.assertIn("could not tell your main branch. Next: if that is wrong", said, "as today")
        self.assertNotIn("set-head", said, "card, The main branch: there is no remote")
        other = Project(self)
        other.git("init", "-q", "--bare", "-b", "main", str(other.top / "away.git"))
        other.git("remote", "add", "up", str(other.top / "away.git"))
        other.git("push", "-q", "-u", "up", "main")
        self.assertIn(
            TOLD.format("up", "main"), other.init("--ci", "github"), "card: the branch's remote"
        )
        project = Project(self)
        away = str(project.top / "away.git")
        project.git("init", "-q", "--bare", "-b", "main", away)
        project.git("remote", "add", "origin", away)
        project.git("push", "-q", "origin", "main")
        for said in (project.init("--ci", "github"), project.clerk("doctor")[1]):
            [line] = [x for x in said.splitlines() if "could not tell your main branch" in x]
            self.assertTrue(
                line.endswith(TOLD.format("origin", "main")), f"card, The main branch: {line}"
            )
        project.git("remote", "set-head", "origin", "--auto")
        self.assertNotIn("could not tell", project.clerk("doctor")[1])
        project.git("branch", "-m", "main", "trunk")
        project.git("push", "-q", "origin", "trunk")
        self.assert_names_the_file_s_branch()
        project.git("remote", "set-head", "origin", "trunk")
        [line] = [x for x in project.clerk("doctor")[1].splitlines() if "is `trunk`" in x]
        self.assertIn(
            "is `trunk`; if that is wrong, change the file; if it is right", line, "as today"
        )

    def assert_names_the_file_s_branch(self):
        """A pipeline that names `trunk`, in a clone where git no longer says which is main."""
        project = Project(self)
        project.git("branch", "-m", "main", "trunk")
        project.commit({CONFIG: "[checks]\n"})
        project.git("init", "-q", "--bare", "-b", "trunk", str(project.top / "away.git"))
        project.git("remote", "add", "origin", str(project.top / "away.git"))
        project.git("push", "-q", "origin", "trunk")
        project.git("remote", "set-head", "origin", "trunk")
        project.init("--ci", "github")
        project.git("remote", "set-head", "origin", "--delete")
        said = project.clerk("doctor")[1]
        self.assertIn(TOLD.format("origin", "trunk"), said, "card, The main branch: the name")

    def test_n1_an_agent_still_may_not_edit_what_is_left_for_a_person(self):
        project = Project(self)
        project.init("--ci", "github")
        for name in ("AGENTS.md", CONFIG, "CODEOWNERS", ".github/workflows/clerk.yml"):
            with self.subTest(name):
                given = {"file_path": str(project.at / name), "content": "x"}
                self.assertRegex(project.hook("pre-tool", "Write", given), r"^2\n.*protected-paths")

    def test_n2_the_settings_and_the_size_warning_of_a_new_project_stay(self):
        project = Project(self)
        project.init("--ci", "github")
        config = tomllib.loads((project.at / CONFIG).read_text(encoding="utf-8"))
        self.assertEqual(config["context"], {"window_tokens": 200_000, "advisory": 0.5,
                                             "warning": 0.7, "stop": 0.85})  # fmt: skip
        self.assertEqual(config["limits"]["change_warn_lines"], 400)
        self.assertEqual(config["checks"]["change-size"], "warn")
        self.assertEqual(config["checks"]["ci_fail_on"], "warn")
        project.git("add", "-A")
        self.assertIn("[warn] change-size", project.clerk("check", "--staged")[1], "decision 2")
        # The way round that the page gives where main has the settings already.
        for steps, want in (
            ((("claude,kiro,copilot", "--ci", "github"),), [1]),
            ((("claude", "--ci", "github"), ("kiro,copilot",)), [0, 0]),
        ):
            project, codes = Project(self), []
            project.commit({CONFIG: '[checks]\nci_fail_on = "warn"\n'})
            for n, (agents, *more) in enumerate(steps):
                project.git("checkout", "-q", "-b", f"step{n}")
                self.assertEqual(project.clerk("init", "--agents", agents, *more)[0], 0)
                project.git("add", "-A")
                project.git("commit", "-q", "-m", "set-up")
                codes.append(project.clerk("check", "--base", "main", CI="true")[0])
                project.git("checkout", "-q", "main")
                project.git("merge", "-q", "--ff-only", f"step{n}")
            self.assertEqual(codes, want, "card, The pages: in two pull requests")

    def test_n3_what_is_there_is_not_changed(self):
        project = Project(self)
        old = f"# Agent instructions\n\n{FILL_IN}\n\n- Test: `pytest`\n"
        files = {"AGENTS.md": old, CONFIG: "[context]\nwindow_tokens = 200000\n"}
        files[".github/workflows/clerk.yml"] = "name: mine\n"
        project.commit({**files, "pyproject.toml": FILLED})
        project.init("--ci", "github")
        self.assertTrue((project.at / "AGENTS.md").read_text(encoding="utf-8").startswith(old))
        for name in (CONFIG, ".github/workflows/clerk.yml"):
            self.assertEqual((project.at / name).read_text(encoding="utf-8"), files[name])

    @unittest.expectedFailure
    def test_9_the_steps_for_a_session_in_the_cloud_work_in_a_fresh_clone(self):
        part = section("install.md", CLOUD)
        self.assertTrue(part, "card, The pages: a session in the cloud")
        install, start = (x.strip() for x in re.findall(r"(?s)```sh\n(.*?)```", part))
        self.assertEqual(install, 'pip install "clerk-of-works==<version>"', "card, The pages")
        self.assertEqual(start, "clerk init && clerk doctor", "card, The pages")
        for word in ("**nothing guards that session**", "**Setup script**", "Not tried",
                     "`CLERK_PACKAGE`", "ask the agent", "#choose-an-install-method"):  # fmt: skip
            self.assertIn(word, part, "card, The pages")
        project = Project(self)
        project.init("--ci", "github")
        project.commit({"app.py": "x = 2\n"})
        project.git("clone", "-q", str(project.at), str(project.top / "clone"))
        project.at = project.top / "clone"
        self.assertFalse((project.at / ".git/hooks/pre-commit").exists())
        for command in start.split(" && "):
            self.assertEqual(project.clerk(*command.split()[1:])[0], 0)
        self.assertIn("clerk", (project.at / ".git/hooks/pre-commit").read_text())
        self.assertEqual(project.git("status", "--porcelain"), "", "card: changes no such file")

    @unittest.expectedFailure
    def test_1_2_3_4_the_pages_say_it(self):
        part = section("set-up-a-project.md", PERSON)
        for word in ("`AGENTS.md`", "`window_tokens`", f"`{CONFIG}`", "`CODEOWNERS`",
                     "make-the-check-required.md", "That is intended", "Clerk refuses its edits",
                     "the pipeline", "fails on `change-size`", "in two pull requests"):  # fmt: skip
            self.assertIn(word, part, "card, The pages: what is left for a person")
        page = (HOW_TO / "set-up-a-project.md").read_text(encoding="utf-8")
        self.assertIn("do not split this commit", page, "card, The pages: the size")
        for name in (
            "show-findings-in-ci.md",
            "work-in-a-team.md",
            "../reference/configuration.md",
        ):
            text = (HOW_TO / name).read_text(encoding="utf-8")
            self.assertIn(DOES, text, f"card, The pages: {name}")
            self.assertNotRegex(
                text, r"only (for|on) lines|for the lines it adds", f"card, The pages: {name}"
            )
        project = Project(self)
        project.init()
        config = (project.at / CONFIG).read_text(encoding="utf-8")
        self.assertIn("for what a change adds or takes out.", config, "card, The pages")


if __name__ == "__main__":
    unittest.main()
