"""The card for issue #452 (work/452/card.md), as tests. Each marked test fails today; the marks
come off in the pull request that builds it.

Every command runs as its own process, from a copy of `tools/` in a folder of its own, as a session
unpacks it. GitHub is the made-up one of #368's tests. In the copy only settings files are changed,
so whatever still names this repository was written into the code.

What none shows: that a session does what a file says, or that the files read well elsewhere.
"""

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path
from typing import NamedTuple

from tests import test_card_368 as cards
from tests import warm_gh

ROOT = Path(__file__).resolve().parents[1]
until_built = unittest.expectedFailure

# The fixed words on the card. A test reads no others.
MODULE, FILE = "tools.loop.project", "tools/loop/project.toml"
NO, COULD_NOT = "no:", "could not read:"
PLACES = ("owner", "owner-name", "agent", "repository", "other-repository", "install", "clerk",
          "set-up", "review-set-up")  # fmt: skip
SETTINGS = ("repository", "owner_name", "commands.install", "commands.clerk", "commands.set-up",
            "commands.review-set-up", "commands.task")  # fmt: skip

GUARD, GATES = "tools/loop_guard/config.toml", "tools/loop/gates.toml"
CHECK = "tools/main_check/config.toml"
OURS = {"owner": cards.OWNER, "owner-name": "Ryan", "agent": cards.AGENT, "repository": cards.REPO,
        "other-repository": f"{cards.OWNER}/clerk-of-works"}  # fmt: skip
THEIRS = {"owner": "ada-makes", "owner-name": "Ada", "agent": "ada-bot",
          "repository": "acme/widgets", "other-repository": "ada-makes/widgets"}  # fmt: skip
LINK = "https://github.com/acme/widgets/issues/5#issuecomment-6"
SINCE = ("--issue", "360", "--since", "2026-12-22T09:00", "--until", "2026-12-22T09:01")
HEAD = ("--commit", cards.FINAL)
# Every command that has a repository of its own accord, each in a form that reads GitHub.
COMMANDS = {
    "wait ci": ("wait", "ci", *SINCE, *HEAD),
    "wait head": ("wait", "head", *SINCE, "--round", "0"),
    "wait review": ("wait", "review", *SINCE, *HEAD, "--pull", "377", "--round", "0"),
    "wait after": ("wait", "after", *SINCE, *HEAD, "--pull", "377"),
    "roles": ("roles", "engineer", "--brief", "5000", "--model", cards.OPUS),
    "story": ("story", "360"),
    "tokens": ("tokens", "--issue", "360", "--pull", "377", "--phase", "plan", "--post"),
    "start card": ("start", "card", "377", "--role", "engineer", "--model", cards.OPUS, "--post"),
    "start plan": ("start", "plan", "377", "--role", "planner", "--model", cards.OPUS, "--post"),
    "start request": ("start", "request", "360"),
    "start still": ("start", "still", "5000"),
    "start watch": ("start", "watch", "--post"),
    "start ask": ("start", "ask", "360", "--question", "q", "--option", "a", "--option", "b",
                  "--advice", "a", "--if-no-answer", "wait", "--post"),
    "start answer": ("start", "answer", "5000", "--post"),
    "evidence compare": ("evidence", "compare", "--pull", "377", "--checkout", "{checkout}"),
}  # fmt: skip
posix_only = unittest.skipIf(os.name == "nt", "the stand-in for gh is a script; loops run on Linux")


def theirs(text: str) -> str:
    """The same text for the made-up project. The longest name goes first, as one holds another."""
    for key in ("other-repository", "repository", "owner", "agent"):
        text = text.replace(OURS[key], THEIRS[key])
    return re.sub(r"\bRyan\b", THEIRS["owner-name"], text)


def git(folder: Path, *words: str) -> None:
    env = os.environ | {"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_SYSTEM": os.devnull}
    env |= {f"GIT_{who}_{what}": "t@example.invalid" for who in ("AUTHOR", "COMMITTER")
            for what in ("NAME", "EMAIL")}  # fmt: skip
    subprocess.run(["git", "-C", str(folder), *words], check=True, env=env, capture_output=True)


class Said(NamedTuple):
    exit: int
    text: str
    posted: list[dict]
    reads: list[dict]
    wrong: list[dict]

    @property
    def paths(self) -> list[str]:
        """What it asked that the stand-in did not know: a path of another repository, or of this
        one that #368's GitHub has no answer for."""
        return [" ".join(one["words"]) for one in self.wrong]


class Tools(unittest.TestCase):
    def new_folder(self) -> Path:
        made = tempfile.TemporaryDirectory()
        self.addCleanup(made.cleanup)
        return Path(made.name)

    def tools(self, change=lambda text: text) -> Path:
        """A copy of the loop's tools, with this change made to its settings files only."""
        folder = self.new_folder()
        skip = shutil.ignore_patterns("__pycache__", "agent_review")
        shutil.copytree(ROOT / "tools", folder / "tools", ignore=skip)
        for file in (folder / "tools").rglob("*.toml"):
            file.write_text(change(file.read_text(encoding="utf-8")), encoding="utf-8")
        return folder

    def edit(self, folder: Path, path: str, old: str, new: str) -> None:
        self.assertTrue((folder / path).exists(), f"Done 1: there is no {path}")
        text = (folder / path).read_text(encoding="utf-8")
        self.assertRegex(text, old, f"{path}: the setting to change")
        changed = re.sub(old, lambda _: new, text, count=1)
        (folder / path).write_text(changed, encoding="utf-8")

    def checkout(self, origin: str) -> Path:
        """A repository with this origin, and one commit that its origin/main lacks."""
        folder = self.new_folder()
        git(folder, "init", "-q", "-b", "main")
        git(folder, "remote", "add", "origin", origin)
        for name in ("one", "two"):
            (folder / name).write_text(name, encoding="utf-8")
            git(folder, "add", name)
            git(folder, "commit", "-q", "-m", name)
        git(folder, "update-ref", "refs/remotes/origin/main", "HEAD~1")
        return folder

    def run_it(self, tools: Path, *words: str, world: Path | None = None) -> Said:
        env = {name: os.environ[name] for name in ("HOME", "TMPDIR") if name in os.environ}
        path = f"{world}{os.pathsep}" if world else ""
        env |= {"PATH": path + os.environ["PATH"], "PYTHONIOENCODING": "utf-8"}
        if os.name == "nt":
            env |= {"SYSTEMROOT": os.environ["SYSTEMROOT"]}
        done = subprocess.run([sys.executable, "-m", f"tools.loop.{words[0]}", *words[1:]],
                              cwd=tools, env=env, capture_output=True, encoding="utf-8",
                              timeout=120)  # fmt: skip
        noted = [
            cards._noted(world, name) if world else [] for name in ("posted", "reads", "wrong")
        ]
        return Said(done.returncode, done.stdout + done.stderr, *noted)

    def settings(self, tools: Path, checkout: Path) -> Said:
        return self.run_it(tools, "project", "--checkout", str(checkout))

    def world(self, change=theirs, repo: str = THEIRS["repository"], record: str = "") -> Path:
        """Where #368's GitHub is served from, for the made-up project unless told."""
        world, folder = cards.World(), self.new_folder()
        if record:
            world.comment(cards.AGENT, record, world.at(30), 5000)
        (folder / "world.json").write_text(change(json.dumps(world.data)), encoding="utf-8")
        code = f"it.REPO, it.WEB = {repo!r}, {'https://github.com/' + repo!r}; "
        code += f"sys.exit(it.gh(it.Path({str(folder)!r}), sys.argv[1:]))"
        file = folder / "gh"
        warm_gh.write(file, cards.__file__, code)
        file.chmod(0o755)
        return folder


class Card452(Tools):
    @until_built
    def test_n1_the_settings_that_name_the_owner_agree_or_nothing_goes_on(self):
        ours = self.checkout(f"https://github.com/{cards.REPO}")
        said = self.settings(self.tools(), ours)
        self.assertEqual(0, said.exit, f"N1, a control: {said.text[-600:]}")
        agent = (GATES, r"(?m)^owner = .*$", f'owner = "{cards.AGENT}"')
        shouted = (GATES, r"(?m)^owner = .*$", f'owner = "{cards.AGENT.upper()}"')
        decides = (CHECK, r'people = \["RyxnThompson"\]', f'people = ["{cards.AGENT}"]')
        for name, edits in {
            "an agent's account": [agent],
            "an agent's, and main-check agrees": [agent, decides],
            "the same in capitals": [shouted, decides],
            "an agent's in other letters, everywhere": [
                (GATES, r"(?m)^owner = .*$", 'owner = "Ryxn-Agent"'),
                (GUARD, r'"RyxnThompson", "ryxn', '"Ryxn-Agent", "ryxn'),
                (CHECK, r'people = \["RyxnThompson"\]', 'people = ["Ryxn-Agent"]'),
            ],
            "the guard has another": [(GUARD, r'"RyxnThompson", "ryxn', '"ada-makes", "ryxn')],
            "main-check has another": [decides],
            "the guard has a second": [
                (GUARD, r'"RyxnThompson", "ryxn', '"ada", "RyxnThompson", "ryxn')
            ],
            "main-check has a second": [(CHECK, r'\["RyxnThompson"\]', '["RyxnThompson", "ada"]')],
            "an agent in other letters": [
                (GUARD, r'"RyxnThompson", "ryxn', '"RyxnThompson", "Ryxn')
            ],
            "main-check has the owner in other letters": [
                (CHECK, r'people = \["RyxnThompson"\]', 'people = ["ryxnthompson"]')
            ],
            "the owner in other letters": [
                (GUARD, r'"RyxnThompson", "ryxn', '"ryxnthompson", "ryxn')
            ],
        }.items():
            with self.subTest(name):
                tools = self.tools()
                for edit in edits:
                    self.edit(tools, *edit)
                said = self.settings(tools, ours)
                self.assertTrue(said.text.startswith(NO), f"N1: {said.text[-600:]}")
                self.assertEqual(4, said.exit, "N1: the exit code")
                self.assertNotIn("<", said.text, "N1: no name is given beside the refusal")
        tools = self.tools()
        self.edit(tools, *agent)
        said = self.settings(tools, self.checkout("https://github.com/acme/widgets"))
        for word in (cards.AGENT, "acme/widgets"):
            self.assertIn(word, said.text, "N1: every reason is given")

    @posix_only
    def test_n1_no_name_on_a_card_or_in_the_new_settings_makes_an_owner(self):
        """A control: it passes today, and has to go on passing."""
        tools = self.tools()
        file = tools / FILE
        text = file.read_text(encoding="utf-8") if file.exists() else ""
        text = f'owner = "{cards.OUTSIDER}"\n' + text.replace('"Ryan"', f'"{cards.OUTSIDER}"')
        file.write_text(text, encoding="utf-8")

        def his(text: str) -> str:
            data = json.loads(text)
            data["pulls"][str(cards.CARD_PULL)]["merged_by"] = cards.user(cards.OUTSIDER)
            return json.dumps(data).replace("Merge: Ryan", f"Merge: {cards.OUTSIDER}")

        world = self.world(his, cards.REPO)
        said = self.run_it(tools, *COMMANDS["start card"], world=world)
        self.assertIn(cards.NOT_HIS_MERGE, said.text, "N1: who merged is judged by the account")
        self.assertEqual([], said.posted, "N1: nothing is posted")

    @posix_only
    def test_n2_a_card_and_a_record_from_before_are_read_as_they_were(self):
        """A control: it passes today, and has to go on passing."""
        tools = self.tools()
        world = self.world(lambda text: text, cards.REPO)
        said = self.run_it(tools, *COMMANDS["start card"], world=world)
        self.assertTrue(said.text.startswith(cards.START), f"N2: {said.text[-600:]}")
        record = said.posted[0]["comment"]["body"]
        self.assertIn("\nmerged-by: Ryan\n```", record, "N2: the record is what it was")
        self.assertNotIn("treated as", record, "N2: `Merge: Ryan` needs no remark")
        world = self.world(lambda text: text, cards.REPO, record)
        said = self.run_it(tools, *COMMANDS["start still"], world=world)
        self.assertTrue(said.text.startswith(cards.GO_ON), f"N2: {said.text[-600:]}")

    @until_built
    @posix_only
    def test_n3_every_command_reads_the_made_up_repository_and_never_ours(self):
        tools = self.tools(theirs)
        checkout = str(self.checkout("https://github.com/acme/widgets"))
        for name, words in COMMANDS.items():
            with self.subTest(name):
                world = self.world(record="**Brief `brief-360-engineer-r0`**\n")
                words = [word.replace("{checkout}", checkout) for word in words]
                said = self.run_it(tools, *words, world=world)
                for path in said.paths:
                    self.assertIn(f" repos/{THEIRS['repository']}/", path, "N3: another place")
                self.assertTrue(said.reads + said.wrong, f"N3: no read. {said.text[-600:]}")
                for one in OURS.values():
                    self.assertNotRegex(said.text, rf"\b{one}\b", "N3: what it says")

    @until_built
    @posix_only
    def test_n3_a_build_starts_for_the_made_up_owner_with_nothing_of_ours_in_it(self):
        tools = self.tools(theirs)
        said = self.run_it(tools, *COMMANDS["start card"], world=self.world())
        self.assertTrue(said.text.startswith(cards.START), f"N3: {said.text[-600:]}")
        record = said.posted[0]["comment"]["body"]
        self.assertIn("\nmerged-by: Ada\n```", record, "N3: the owner's name is the setting's")
        self.assertNotIn("treated as", record, "N3: `Merge: Ada` is his line there")
        for one in OURS.values():
            self.assertNotRegex(record, rf"\b{one}\b", "N3: the record")

    @until_built
    def test_n3_settings_that_were_copied_and_not_changed_are_refused(self):
        tools, other = self.tools(), self.tools(theirs)
        for origin, ours in {
            f"https://github.com/{cards.REPO}": True,
            f"https://github.com/{cards.REPO.upper()}.git": True,
            f"git@github.com:{cards.REPO}.git": True,
            f"ssh://git@github.com/{cards.REPO}/": True,
            f"http://proxy@127.0.0.1:4242/git/{cards.REPO}": True,
            f"https://github.com/{OURS['other-repository']}": True,
            "https://github.com/acme/widgets": False,
            "https://github.com/acme/clerk-of-works": False,
            "git@github.com:clerk-of-works-org/widgets.git": False,
        }.items():
            with self.subTest(origin):
                said = self.settings(tools, self.checkout(origin))
                self.assertEqual(0 if ours else 4, said.exit, f"N3: {said.text[-600:]}")
                self.assertEqual(ours, not said.text.startswith(NO), "N3: what it says")
        said = self.settings(other, self.checkout("https://github.com/acme/widgets"))
        self.assertEqual(0, said.exit, f"N3: the made-up project's own. {said.text[-600:]}")
        bare = self.new_folder()
        git(bare, "init", "-q")
        said = self.settings(tools, bare)
        self.assertTrue(said.text.startswith(COULD_NOT), "N3: a checkout with no origin")
        self.assertEqual(6, said.exit, "N3: a checkout with no origin")

    @until_built
    @posix_only
    def test_n4_a_setting_that_is_missing_or_empty_stops_and_is_named(self):
        ours = self.checkout(f"https://github.com/{cards.REPO}")
        for setting in SETTINGS:
            key = setting.rpartition(".")[2]
            for name, line in {
                "missing": "",
                "empty": f'{key} = " "',
                "two lines": f'{key} = "a\\nb"',
                "a list": f"{key} = []",
            }.items():
                with self.subTest(setting, how=name):
                    tools = self.tools()
                    self.edit(tools, FILE, rf"(?m)^{key} = .*$", line)
                    said = self.settings(tools, ours)
                    self.assertTrue(said.text.startswith(COULD_NOT), f"N4: {said.text[-600:]}")
                    self.assertEqual(6, said.exit, "N4: the exit code")
                    self.assertIn(f"`{key}`", said.text, "N4: which one")
        tools = self.tools()
        world = self.world(lambda text: text, cards.REPO)
        record = self.run_it(tools, *COMMANDS["start card"], world=world).posted[0]["comment"]
        self.edit(tools, FILE, r"(?m)^owner_name = .*$", "")
        for name, body in (("start card", ""), ("start still", record["body"])):
            world = self.world(lambda text: text, cards.REPO, body)
            said = self.run_it(tools, *COMMANDS[name], world=world)
            self.assertEqual((6, []), (said.exit, said.posted), f"N4: {name}. {said.text[-600:]}")
            self.assertIn("`owner_name`", said.text, f"N4: {name}, which one")
        tools = self.tools()
        self.edit(tools, FILE, r"(?m)^owner_name = .*$", "owner_name = 'A```b'")
        said = self.settings(tools, ours)
        self.assertEqual(6, said.exit, f"N4: it would break a record. {said.text[-600:]}")
        for line in ("", 'task = "python3 \'x"'):
            tools = self.tools()
            self.edit(tools, FILE, r"(?m)^task = .*$", line)
            for words in (("evidence", "lint"), ("evidence", "coverage")):
                said = self.run_it(tools, *words, "--checkout", str(ours))
                self.assertEqual(2, said.exit, f"N4: no command. {said.text[-600:]}")
                self.assertIn("`task`", said.text, "N4: which one")
        # Beside a checkout that is not ours, so that this answer goes before `no:`.
        other = self.checkout("https://github.com/acme/widgets")
        tools = self.tools()
        (tools / CHECK).write_text("people = [", encoding="utf-8")
        said = self.settings(tools, other)
        self.assertTrue(said.text.startswith(COULD_NOT), f"N4: a broken file. {said.text[-600:]}")
        (tools / CHECK).unlink()
        said = self.settings(tools, ours)
        self.assertEqual(0, said.exit, f"N4: a project without main-check. {said.text[-600:]}")
        for path, key in ((GATES, "owner"), (GUARD, "agent_authors"), (GUARD, "trusted_authors"),
                          (GUARD, "former_repositories"), (CHECK, "people")):  # fmt: skip
            with self.subTest(path):
                tools = self.tools()
                self.edit(tools, path, rf"(?m)^{key} = .*$", "")
                said = self.settings(tools, other)
                self.assertTrue(said.text.startswith(COULD_NOT), f"N4: {said.text[-600:]}")
                self.assertIn(f"`{key}`", said.text, "N4: which one")
        tools = self.tools()
        self.edit(tools, FILE, r"(?m)^repository = .*$", "")
        for name, words in COMMANDS.items():
            with self.subTest(name):
                world = self.world(lambda text: text, cards.REPO)
                words = [word.replace("{checkout}", str(ours)) for word in words]
                said = self.run_it(tools, *words, world=world)
                self.assertEqual([], said.reads + said.wrong + said.posted, "N4: it guessed one")
                self.assertNotIn("Traceback", said.text, "N4: it says so in a line")
                if name == "tokens":  # a failed count never stops a loop
                    self.assertTrue(said.text.startswith("not recorded:"), "N4: no count")
                else:
                    self.assertIn("`repository`", said.text, "N4: which one")
                    self.assertEqual(2 if "evidence" in name else 6, said.exit, "N4: the exit code")

    @until_built
    def test_n5_a_step_runs_the_settings_command_and_never_the_branchs(self):
        tools, checkout = self.tools(), self.checkout(f"https://github.com/{cards.REPO}")
        for folder, word in ((tools, "from-main"), (checkout, "from-the-branch")):
            stand_in = self.new_folder() / "task.py"
            code = f"import sys; print({word!r}, sys.argv[1])"
            stand_in.write_text(code, encoding="utf-8")
            line = f"""task = '"{Path(sys.executable).as_posix()}" "{stand_in.as_posix()}"'"""
            if folder is tools:
                self.edit(tools, FILE, r"(?m)^task = .*$", line)
            else:
                (folder / FILE).parent.mkdir(parents=True)
                (folder / FILE).write_text(f"[commands]\n{line}\n", encoding="utf-8")
        git(checkout, "add", "-A")
        git(checkout, "commit", "-q", "-m", "another command")
        for step in ("lint", "check-branch"):
            with self.subTest(step):
                said = self.run_it(tools, "evidence", step, "--checkout", str(checkout))
                self.assertIn(f"from-main {step.replace('-', ':')}", said.text, "N5: the step")
                self.assertNotIn("from-the-branch", said.text, "N5: the branch chose the command")

        # Another owner, agent, repository and command, in every settings file of the branch.
        clean = self.settings(self.tools(), checkout)
        for path in (FILE, GATES, GUARD, CHECK, "tools/loop/tokens.toml"):
            text = theirs((ROOT / path).read_text(encoding="utf-8")).replace("mise ", "other ")
            (checkout / path).parent.mkdir(parents=True, exist_ok=True)
            (checkout / path).write_text(text, encoding="utf-8")
        git(checkout, "add", "-A")
        git(checkout, "commit", "-q", "-m", "another owner")
        said = self.settings(self.tools(), checkout)
        self.assertEqual(0, said.exit, f"N5: {said.text[-600:]}")
        self.assertEqual(clean.text, said.text, "N5: the branch chose who and where")
        if os.name != "nt":
            words = COMMANDS["evidence compare"]
            words = [word.replace("{checkout}", str(checkout)) for word in words]
            world = self.world(lambda text: text, cards.REPO)
            said = self.run_it(self.tools(), *words, world=world)
            self.assertTrue(said.reads, f"N5: no read. {said.text[-600:]}")
            self.assertEqual([], said.wrong, "N5: the branch chose the repository")

    @until_built
    def test_done_no_name_and_no_command_of_ours_outside_the_settings(self):
        self.assertTrue((ROOT / FILE).exists(), f"Done 1: there is no {FILE}")
        held = tomllib.loads((ROOT / FILE).read_text(encoding="utf-8"))
        self.assertEqual(OURS["repository"], held["repository"], "Done 1: the setting")
        files = [*(ROOT / "tools/loop").glob("*.md"), *(ROOT / "tools/loop").glob("*.py")]
        for folder in ("loop_guard", "main_check"):
            files += (ROOT / "tools" / folder).glob("*.py")
        self.assertGreater(len(files), 25, "Done 1: the files that are read")
        for file in files:
            with self.subTest(file.name):
                text = file.read_text(encoding="utf-8")
                for one in OURS.values():
                    self.assertNotRegex(text, rf"(?i)\b{one}\b", "Done 1: a name")
                self.assertNotRegex(text, r"\bmise (run|install|trust|exec)\b|\"mise\"",
                                    "Done 1: a command")  # fmt: skip
        for file in (ROOT / "tools/loop").glob("*.toml"):
            count = file.read_text(encoding="utf-8").count(f'repository = "{cards.REPO}"')
            self.assertEqual(
                file.name == "project.toml", bool(count), f"Done 1: once ({file.name})"
            )

    @until_built
    def test_done_a_session_gets_each_name_that_its_file_leaves_open(self):
        said = self.settings(self.tools(), self.checkout(f"https://github.com/{cards.REPO}"))
        given = dict(re.findall(r"(?m)^<([a-z-]+)>: (.+)$", said.text))
        self.assertEqual(sorted(PLACES), sorted(given), f"Done 2: the places. {said.text[-600:]}")
        self.assertEqual(OURS, {key: given[key] for key in OURS}, "Done 3: the names here")
        self.assertIn(f"git+https://github.com/{cards.REPO}@main", given["install"], "Done 3")
        self.assertEqual("/usr/local/bin/clerk", given["clerk"], "Done 3")
        hooks = "mise install && mise run setup && mise run hooks"
        self.assertEqual(hooks, given["set-up"], "Done 3")
        self.assertEqual("mise trust && mise run setup", given["review-set-up"], "Done 3")
        tools = self.tools()
        self.edit(tools, GUARD, r"(?m)^former_repositories = .*$", "former_repositories = []")
        self.edit(tools, GUARD, r"(?m)^agent_authors = .*$", 'agent_authors = ["ryxn-agent", "b"]')
        said = self.settings(tools, self.checkout(f"https://github.com/{cards.REPO}"))
        self.assertIn("<other-repository>: none\n", said.text, "Done 2: no older name")
        self.assertIn("<agent>: ryxn-agent, b\n", said.text, "Done 2: more than one agent")
        for name in ("engineer.md", "reviewer.md"):
            text = (ROOT / "tools/loop" / name).read_text(encoding="utf-8")
            asks = text.find(f"python3 -m {MODULE} --checkout")
            self.assertGreater(asks, 0, f"Done 2: {name} says how to ask")
            for place in ("install", "set-up"):  # where it is used, not where it is listed
                used = re.search(rf"(?m)^   - (?:Run|Install)\b.*`<{place}>`", text)
                self.assertGreater(used.start() if used else 0, asks, f"Done 2: {name}, <{place}>")
            for place in ("owner", "repository"):
                self.assertIn(f"<{place}>", text, f"Done 2: {name}")
        text = (ROOT / "tools/loop/launchers.md").read_text(encoding="utf-8")
        texts = re.findall(r"(?ms)^```text\n(.*?)^```$", text)
        self.assertEqual(2, len(texts), "Done 2: the texts to copy")
        for text in texts:
            asks = text.find(f"python3 -m {MODULE} --checkout")
            starts = text.find("python3 -m tools.loop.start")
            self.assertTrue(0 < asks < starts, "Done 2: a launched session asks before it starts")
        for name in ("planner.md", "challenger.md"):
            text = (ROOT / "tools/loop" / name).read_text(encoding="utf-8")
            self.assertIn("`Merge: <owner-name>`", text, f"Done 2: {name}")


if __name__ == "__main__":
    unittest.main()
