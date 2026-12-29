"""The card for issue #527 (work/527/card.md), as tests. Each marked test fails today; the marks
come off in the pull request that builds it.

The loop's commands run as their own processes against the made-up GitHub of #368's tests. In it
the owner has approved a card, nothing is merged, and the build is to go on in the same pull
request. `main-check` runs as its own process too, over the small repository of #364's tests.

What none shows: that his press of "Ready for review" starts a session, and that a session does
what a file says.
"""

import json
import os
import re
import subprocess
import sys
import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path

from tests import test_card_364 as base
from tests import test_card_368 as cards
from tests import test_card_369 as offers
from tests import test_card_398 as lists
from tests import test_card_410 as guard
from tests import test_card_418 as plans
from tests import warm_gh
from tests.test_card_368 import AGENT, CARD, CARD_PULL, FINAL, ISSUE, OWNER, TESTS

until_built = unittest.expectedFailure
posix_only = unittest.skipIf(os.name == "nt", "the stand-in for gh is a script; loops run on Linux")

# The fixed words on the card. A test reads no others.
HERE = "Start: when approved"
NOT_YET = "not yet:"
LEAVES_OPEN, NOT_OPEN = "its build leaves the issue open", "its pull request is not open"
NO_COMPARING = "main-check does not compare it"
PLAN_ONLY = "and nothing is built"
OTHER_CARD, OTHER_TESTS = "CARD NOT AS APPROVED", "whose tests changed since"
CHECKER = "tools/main_check/config.toml"
IN_PLACE = f'[cards]\nin_place = "{HERE}"\n'

BUILT, LAST, CARD_HERE = "b" * 40, "9" * 40, cards.CARD_TEXT.replace("Start: when merged", HERE)


class GitHub(cards.GitHub):
    def _of_a_commit(self, path: str, query: dict):
        found = re.fullmatch(r"compare/main\.\.\.([0-9a-f]{7,40})", path)
        if not found:
            return super()._of_a_commit(path, query)
        sha = self._sha(found[1])
        old, new = self.world["trees"][cards.BASE], self.world["trees"][sha]
        files = [{"filename": name, "sha": cards.blob(new[name]),
                  "status": "modified" if name in old else "added"}
                 for name in sorted(new) if new[name] != old.get(name)]  # fmt: skip
        return {"status": "diverged", "behind_by": 0, "files": files}


def gh(folder: Path, words: list[str]) -> int:
    cards.GitHub = GitHub
    return cards.gh(folder, words)


class World(cards.World):
    """The owner approved PR #377's last commit an hour ago. The pull request is open."""

    def __init__(self, card: str = CARD_HERE, loop: str = "ready", settings: str = IN_PLACE):
        now = datetime.now(UTC) - timedelta(hours=1)
        super().__init__(card, now.strftime("%Y-%m-%dT%H:%M:%SZ"), loop)
        self.pull |= {"state": "open", "merged": False, "merged_at": None, "closed_at": None}
        self.pull |= {"merged_by": None, "merge_commit_sha": None, "updated_at": self.at(0)}
        self.data["main"] = [cards.BASE]
        self.data["trees"].pop(cards.MERGE)
        for tree in self.data["trees"].values():
            tree[CHECKER] = settings
        self.switch["created_at"] = self.at(-500000)

    def event(self, review: dict, by_push: str = "") -> None:
        """GitHub dismissed this review: by a push, or because a person asked."""
        was = {"review_id": review["id"], "state": review["state"].lower()}
        was |= {"dismissal_commit_id": by_push} if by_push else {"dismissal_message": "no"}
        listed = self.data["timeline"].setdefault(str(CARD_PULL), [])
        listed.append({"event": "review_dismissed", "dismissed_review": was,
                       "actor": cards.user(AGENT), "created_at": self.at(100)})  # fmt: skip
        review["state"] = "DISMISSED"

    def pushed(self, sha: str, seconds: float, **files: str) -> None:
        """A later commit on the branch. Names: card, tests, code."""
        names = {"card": CARD, "tests": TESTS, "code": "tools/one.py"}
        old = self.pull["head"]["sha"]
        self.data["trees"][sha] = self.data["trees"][old] | {names[n]: x for n, x in files.items()}
        self.pull["head"]["sha"] = sha
        self.pushes.insert(0, {"timestamp": self.at(seconds), "before": old, "after": sha,
                               "activity_type": "push"})  # fmt: skip
        for one in self.reviews:
            if one["user"]["login"] == OWNER and one["state"] == "APPROVED":
                self.event(one, sha)

    def builds(self, brief: str, **files: str) -> None:
        """The engineer's first push, and the description it then has."""
        self.pushed(BUILT, 200, **{"code": "2", "tests": "no marks"} | files)
        self.pull["body"] = cards.report(brief)
        tree, was = self.data["trees"][BUILT], self.data["trees"][cards.BASE]
        listed = [{"filename": name, "status": "added"} for name in tree if name not in was]
        self.data["files"][str(CARD_PULL)] = listed
        self.pull["changed_files"] = len(listed)

    def says(self, state: str, commit: str, seconds: float) -> dict:
        one = cards.review(OWNER, state, commit, self.at(seconds))
        self.reviews.append(one | {"id": 880000 + len(self.reviews)})
        return self.reviews[-1]


class LoopTests(cards.CardTests):
    def folder(self, world: World) -> Path:
        folder = super().folder(world)
        code = f"sys.exit(it.gh(it.Path({str(folder)!r}), sys.argv[1:]))"
        warm_gh.write(folder / "gh", __file__, code)
        (folder / "gh").chmod(0o755)
        return folder

    def assert_not_yet(self, line: str, said: cards.Said) -> None:
        self.assertTrue(said.lines[0].startswith(NOT_YET), f"{line}: {said.text[-900:]}")
        self.assertEqual((3, [], []), (said.exit, said.posted, said.wrong), line)


# The earlier card's own tests came with its class, and run with that card.
for name in [name for name in dir(cards.CardTests) if name.startswith("test_")]:
    setattr(LoopTests, name, None)


@posix_only
class StartTests(LoopTests):
    @until_built
    def test_n1_only_his_standing_approval_of_a_plan_starts_its_build(self):
        record = self.assert_starts("N1, he approved the card", self.start(World()))
        self.assertIn(f"git show {FINAL}:{CARD}", record["body"], "N1: the version he approved")
        block = dict(re.findall(r"(?m)^([a-z-]+): (.+)$", record["body"]))
        self.assertEqual((FINAL, str(CARD_PULL)), (block["approved"], block["card"]), "N1")
        self.assertIn(f"PR #{CARD_PULL}", record["body"], "N1: where to build")

        world = World()
        world.reviews.pop()
        self.assert_not_yet("N1, no approval", self.start(world))
        world.reviews.append(cards.review(AGENT, "APPROVED", FINAL, world.at(-13)))
        self.assert_not_yet("N1, an agent's approval", self.start(world))
        world = World()
        world.says("CHANGES_REQUESTED", FINAL, 50)
        self.assert_not_yet("N1, he asked for changes since", self.start(world))
        world = World()
        world.event(world.reviews[-1])
        self.assert_not_yet("N1, he took it back", self.start(world))

        # A push after his approval, his no to that commit, and the push taken away again.
        world = World()
        world.pushed(BUILT, 40, code="stray")
        world.says("CHANGES_REQUESTED", BUILT, 50)
        world.data["trees"][LAST] = world.data["trees"][FINAL]
        world.pushed(LAST, 60)
        self.assert_not_yet("N1, his last word was no", self.start(world))
        world = World()
        world.pull |= {"state": "closed", "closed_at": world.at(50)}
        self.assert_refused("N1, he closed it", (NOT_OPEN,), self.start(world))
        world.reviews.pop()
        said = self.start(world)
        self.assertTrue(said.lines[0].startswith(cards.NO_START), f"N1, no approval: {said.text}")
        for seconds in (-20, 50):
            with self.subTest("N1, the loop asks for changes", seconds=seconds):
                world = World()
                text = cards.verdict("changes", FINAL, 1, 2)
                world.reviews.append(
                    cards.review(AGENT, "COMMENTED", FINAL, world.at(seconds), text)
                )
                self.assert_refused("N1", (cards.LOOP_SAYS_NO,), self.start(world))

    @until_built
    def test_n1_n3_only_the_version_that_he_approved_as_a_plan_starts(self):
        for name in ("card", "tests"):
            with self.subTest(name):
                world = World()
                text = CARD_HERE + "\nmore\n" if name == "card" else "other tests"
                world.pushed(BUILT, 40, **{name: text})
                said = self.start(world)
                self.assert_refused(f"N1, {name} pushed since", (cards.CHANGED,), said)
        world = World()
        world.pushed(BUILT, 40, card=CARD_HERE + "\nmore\n")
        world.says("APPROVED", BUILT, 60)
        record = self.assert_starts("N1, he approved the new one", self.start(world))
        self.assertIn(f"git show {BUILT}:", record["body"], "N1: the newest approved version")

        world = World()
        record = self.record(world, line="N1")
        world.pushed(BUILT, 40, code="1")
        world.data["trees"][BUILT].pop("tools/one.py")
        world.says("APPROVED", BUILT, 60)
        said = self.run_it(world, "still", str(record["id"]))
        self.assert_says("N1, he approved the same card again", cards.GO_ON, said)

        world = World()
        world.pushed(BUILT, 40, code="1")
        world.data["files"][str(CARD_PULL)].append({"filename": "tools/one.py", "status": "added"})
        world.pull["changed_files"] = 3
        self.assert_refused("N1, code before a start", (cards.NOT_A_CARD,), self.start(world))
        world = World()
        world.data["trees"][FINAL].pop(CARD)
        world.pushed(BUILT, 40, card=CARD_HERE)
        self.assert_not_yet("N1, what he approved held no card", self.start(world))

        settings = CARD_HERE
        for role, model in (("engineer", cards.OPUS), ("reviewer", cards.FABLE)):
            settings = settings.replace(f"{role}: {model}", f"{role}: settings")
        world = World(settings)
        older = plans.MODELS.replace("claude-opus-5-6", "claude-opus-5-5")
        for tree in world.data["trees"].values():
            tree[plans.SETTINGS] = older
        world.main_moves(other="2")
        world.data["trees"][cards.LATER][plans.SETTINGS] = plans.MODELS
        self.assert_starts("N1, main's models and not the branch's", self.start(world))

        world = World()
        world.reviews.pop()
        world.builds("x")
        world.says("APPROVED", BUILT, 300)
        self.assert_not_yet("N3, he approved only a commit with code", self.start(world))

        for line, path in (("its reviews", f"pulls/{CARD_PULL}/reviews"),
                           ("what the commit holds", f"compare/main...{FINAL}")):  # fmt: skip
            with self.subTest(line):
                world = World()
                world.data["fail"] = [f"{path}?[]#1"]
                said = self.start(world)
                self.assertTrue(said.lines[0].startswith(cards.COULD_NOT), f"{line}: {said.text}")
                self.assertEqual([], said.posted, line)
        world = World()
        world.data["trees"][BUILT] = dict(world.data["trees"][FINAL])
        world.pushes[0]["after"] = BUILT
        said = self.start(world)
        self.assertTrue(said.lines[0].startswith(cards.COULD_NOT), f"the push log: {said.text}")

    @until_built
    def test_n2_a_build_goes_on_only_with_the_approved_card(self):
        def still(**files: str) -> tuple[World, dict, cards.Said]:
            world = World()
            record = self.record(world, line="N2")
            world.builds(record["html_url"], **files)
            return world, record, self.run_it(world, "still", str(record["id"]))

        world, record, said = still()
        self.assert_says("N2, the card is as approved", cards.GO_ON, said)
        self.assert_starts("N2, the reviewer comes later", self.start(world, "reviewer"))
        world.says("CHANGES_REQUESTED", BUILT, 300)
        said = self.run_it(world, "still", str(record["id"]))
        self.assert_says("N2, he asks for changes in the build", cards.GO_ON, said)

        plan, built = World(), World()
        body = f"```loop-report\nissue: {ISSUE}\nround: 0\nhead: "
        plan.pull["body"] = f"{cards.FIRST_LINE}\n\n{body}{FINAL}\n```\n"
        self.assertEqual(3, self.waits(plan), "N2, the plan's hand-over is not the build's")
        built.builds("x")
        built.pull["body"] = f"Closes #{ISSUE}\n\n{body}{BUILT}\n```\n"
        self.assertEqual(0, self.waits(built), "N2, the build's hand-over")

        *_, said = still(card=CARD_HERE.replace("One thing", "Another"))
        self.assert_refused("N2, the build changed its card", (cards.CHANGED,), said, cards.STOP)

        world, record, _ = still()
        world.pull |= {"state": "closed", "closed_at": world.at(400)}
        said = self.run_it(world, "still", str(record["id"]))
        self.assert_refused("N2, closed", (NOT_OPEN,), said, cards.STOP)

    @until_built
    def test_n4_work_that_may_need_more_than_one_pull_request_stays_on_the_old_way(self):
        leaves = CARD_HERE.replace(f"first-line: Closes #{ISSUE}", f"first-line: Refs #{ISSUE}")
        said = self.start(World(leaves))
        self.assert_refused("N4, more is to come", (LEAVES_OPEN,), said)
        said = self.start(World(settings="check = 'main-check'\n"))
        self.assert_refused("N4, nothing compares it", (NO_COMPARING,), said)

    @until_built
    def test_n5_he_is_told_when_an_approved_plan_starts_nothing(self):
        world = World()
        said = self.run_it(world, "watch", "--post")
        self.assert_says("N5, nothing started for an hour", cards.TOLD, said)
        self.assertEqual([(ISSUE, [OWNER])], said.assigned, "N5: he is assigned")
        self.assertIn(cards.NEVER, said.comments[0]["body"].lower(), "N5")
        for role in ("engineer", "reviewer"):
            self.record(world, role, "N5")
        said = self.run_it(world, "watch", "--post")
        self.assert_says("N5, both started", cards.NOTHING, said)

        world.builds("x")
        world.data["trees"][cards.MERGE] = world.data["trees"][BUILT]
        world.data["main"].insert(0, cards.MERGE)
        world.pull |= {"state": "closed", "merged": True, "merged_by": cards.user(OWNER)}
        world.pull |= {"merged_at": world.at(600), "closed_at": world.at(600)}
        world.pull |= {"merge_commit_sha": cards.MERGE}
        said = self.run_it(world, "watch", "--post")
        self.assert_says("N5, built and merged: no false alarm", cards.NOTHING, said)

        world = World()
        world.data["trees"][cards.MERGE] = world.data["trees"][FINAL]
        world.data["main"].insert(0, cards.MERGE)
        world.pull |= {"state": "closed", "merged": True, "merged_by": cards.user(OWNER)}
        world.pull |= {"merged_at": world.at(0), "closed_at": world.at(0)}
        world.pull |= {"merge_commit_sha": cards.MERGE}
        said = self.run_it(world, "watch", "--post")
        self.assert_says("N5, he merged the card alone", cards.TOLD, said)

        world = World()
        world.pushes[0]["after"] = BUILT
        said = self.run_it(world, "watch", "--post")
        self.assert_says("N5, a push crossed his approval", cards.TOLD, said)
        self.assertEqual([(CARD_PULL, [OWNER])], said.assigned, "N5: he is assigned there")
        self.assertIn("approve again", said.comments[0]["body"].lower(), "N5: what to do")

    @until_built
    def test_n5_he_is_shown_the_next_step_and_what_he_closed_stays_closed(self):
        story = guard.Story().ci().review()
        title = f"{guard.WAITS.partition(':')[0]}: only the card of #{ISSUE}, {PLAN_ONLY}"
        story.check(guard.DECIDER["check"], "action_required", guard.DECIDER["app"], title).look()
        self.assertIn("Ready for review", story.lines[0], "N5: the step that starts it")
        self.assertNotIn(guard.MERGE, story.lines[0], "N5: he is not told to merge a plan")
        self.assertTrue(story.assigned, "N5: and it is his turn")

        world = offers.World()
        world.shut(601, offers.SECOND, OWNER)
        record = world.record("engineer", offers.SECOND)
        merge = f"merge: {'d' * 40}\n"
        record["body"] = record["body"].replace(merge, f"approved: {'d' * 40}\n{merge}")
        world.data["pulls"]["601"]["body"] = cards.report(record["html_url"], offers.SECOND)
        world.data["files"]["601"].append({"filename": "a.py", "status": "modified"})
        folder = offers.CardTests.folder(self, world)
        said = self.run_it(folder, "next")
        self.assertRegex(said.text, rf"(?m)^- #{offers.SECOND}: .*/pull/601", "N5: he closed it")

    @until_built
    def test_n6_the_story_tells_the_plans_approval_from_the_builds(self):
        world = World()
        world.builds("x")
        source = {"number": CARD_PULL, "pull_request": {}, "html_url": world.pull["html_url"]}
        source["pull_request"] = {"url": world.pull["url"]}
        world.data["timeline"][str(ISSUE)] = [
            {"event": "cross-referenced", "actor": cards.user(AGENT), "created_at": world.at(-900),
             "source": {"type": "issue", "issue": source}}
        ]  # fmt: skip
        done = self.story(world)
        self.assertRegex(done, rf"(?m)^Approval to build: yes, .*{FINAL[:7]}", "N6, the plan")
        self.assertRegex(done, r"(?m)^Approval to merge: missing", "N6, not yet the build")
        self.assertRegex(done, r"(?m)^Card on main now: missing", "N6, no card on main yet")
        world.says("APPROVED", BUILT, 300)
        done = self.story(world)
        self.assertRegex(done, rf"(?m)^Approval to build: yes, .*{FINAL[:7]}", "N6, still the plan")
        self.assertRegex(done, rf"(?m)^Approval to merge: yes, .*{BUILT[:7]}", "N6, now the build")

    def waits(self, world: World) -> int:
        """The exit code of the reviewer's wait for the first hand-over of the build."""
        words = ["head", "--issue", str(ISSUE), "--since", world.at(0), "--until", world.at(1)]
        words += ["--round", "0", "--built"]
        return self.run_module(world, "tools.loop.wait", *words).returncode

    def story(self, world: World) -> str:
        done = self.run_module(world, "tools.loop.story", str(ISSUE))
        return done.stdout + done.stderr

    def run_module(self, world: World, module: str, *words: str) -> subprocess.CompletedProcess:
        env = os.environ | {"PATH": f"{self.folder(world)}{os.pathsep}{os.environ['PATH']}"}
        command = [sys.executable, "-m", module, *words]
        return subprocess.run(command, cwd=cards.ROOT, env=env, capture_output=True,
                              encoding="utf-8", timeout=120)  # fmt: skip


# --- main-check ------------------------------------------------------------------------------


class Host(base.GitHub):
    """#364's stand-in, which also gives one pull request, its timeline and its push log."""

    def __init__(self, test: unittest.TestCase, commit: str) -> None:
        super().__init__(test, commit)
        self.timeline: list[dict] = []
        self.pushes: list[dict] = []

    def answer(self, method: str, path: str, query: dict, body: bytes) -> tuple[int, object]:
        first = query.get("page", ["1"])[0] == "1"
        if method == "GET" and path == f"pulls/{base.NUMBER}":
            return 200, self.pulls[0]
        if method == "GET" and path == f"issues/{base.NUMBER}/timeline":
            return 200, self.timeline if first else []
        if method == "GET" and path == "activity":
            return 200, self.pushes
        return super().answer(method, path, query, body)


class CheckTests(lists.CardTests):
    """A pull request that adds the plan of #90 and is, or is not yet, its build too."""

    SETTINGS = lists.CARDS + f'in_place = "{HERE}"\n'
    PLAN, CHECKS = f"plans/{lists.RIGHT}/plan.md", f"checks/plan_{lists.RIGHT}.py"

    def setUp(self) -> None:
        super().setUp()
        self.repo.main = self.repo.change({self.PLAN: None})
        text = lists.plan(lists.KEPT).replace("Words.", HERE)
        self.text, files = text, {self.PLAN: text, self.CHECKS: "marked\n"}
        self.plan = self.repo.change(files)

    def host(self, commit: str, state: str = "APPROVED", who: str = base.PERSON) -> Host:
        host = Host(self, commit)
        host.pulls[0] |= {"body": lists.FIRST, "user": {"login": base.AGENT}}
        host.pushes = [{"timestamp": "2026-01-01T09:00:00Z", "after": self.plan}]
        host.reviews = [{"id": 7, "user": {"login": who}, "state": state, "commit_id": self.plan,
                         "submitted_at": "2026-01-01T09:30:00Z"}]  # fmt: skip
        if commit != self.plan:
            host.pushes.append({"timestamp": "2026-01-01T09:40:00Z", "after": commit})
            host.reviews[0]["state"] = "DISMISSED"
            was = {"review_id": 7, "state": state.lower(), "dismissal_commit_id": commit}
            host.timeline = [{"event": "review_dismissed", "dismissed_review": was}]
        return host

    def judge(self, line: str, answer: str, host: Host, *options: str) -> dict:
        return self.look(line, answer, host, *options, cards=self.SETTINGS)

    def built(self, **files: str | None) -> str:
        names = {"code": "src/a.py", "card": self.PLAN, "checks": self.CHECKS, "other": "src/b.py"}
        return self.repo.change({names[n]: x for n, x in files.items()}, self.plan)

    @until_built
    def test_n3_his_approval_of_a_plan_lets_nothing_in(self):
        host = self.host(self.plan)
        host.reviews = []
        check = self.judge("N3, a plan alone", base.WAITING, host)
        self.assertIn(PLAN_ONLY, check["output"]["title"], "N3: it says what he approves")
        self.keep(host, "2026-01-01T09:20:00Z")
        host.reviews = self.host(self.plan).reviews
        self.judge("N3, a plan that he approved", base.WAITING, host, "--earlier")

    @until_built
    def test_n2_a_build_is_held_to_the_version_he_approved(self):
        names = lists.names_all(lists.RIGHT)
        check = self.judge("N2, it kept to it", base.PASSES, self.host(self.built(code="2\n")))
        self.assert_first("N2, it kept to it", names, check)
        check = self.judge("N2, marks off", base.WAITING,
                           self.host(self.built(code="2\n", checks="unmarked\n")))  # fmt: skip
        self.assertIn(OTHER_TESTS, check["output"]["title"], "N2: the tests are not as approved")
        self.assertIn(self.CHECKS, check["output"]["summary"], "N2: by name")

        wider = self.text.replace("src/a.py", "src/a.py, src/b.py")
        host = self.host(self.built(other="2\n", card=wider))
        check = self.judge("N2, the build let itself in", base.WAITING, host)
        self.assert_first("N2, it says so first", f"{OTHER_CARD} #{lists.RIGHT}", check)
        self.assert_outside("N2, held to the approved list", check, "src/b.py")

        # Main has an older card of the issue, and has moved since he approved.
        self.repo.main = self.repo.change({self.PLAN: lists.plan("src/b.py"), "src/c.py": "9"})
        old = self.repo.change({"src/a.py": "2\n", self.CHECKS: "marked\n",
                                self.PLAN: self.text.replace("size: 9", "size: 8")})  # fmt: skip
        merge = self.repo.git("commit-tree", f"{old}^{{tree}}", "-p", self.plan,
                              "-p", self.repo.main, "-m", "main in")  # fmt: skip
        check = self.judge("N2, main has an older card", base.WAITING, self.host(merge))
        self.assert_first("N2, an older one", f"{OTHER_CARD} #{lists.RIGHT}", check)

    @until_built
    def test_n1_n3_only_a_persons_approval_of_a_plan_gives_the_card(self):
        commit = self.built(code="2\n")
        self.judge("N1, he approved it", base.PASSES, self.host(commit))
        taken = self.host(commit)
        taken.timeline[0]["dismissed_review"]["dismissal_commit_id"] = None
        for line, host in (("an agent's", self.host(commit, who=base.AGENT)),
                           ("asked for changes", self.host(commit, "CHANGES_REQUESTED")),
                           ("taken back", taken)):  # fmt: skip
            with self.subTest(line):
                check = self.judge(f"N1, {line}", base.WAITING, host)
                self.assert_first(f"N1, {line}", lists.NO_CARD, check)
        bare = self.repo.change({self.CHECKS: "marked\n"})
        host = self.host(self.repo.change({self.PLAN: self.text, "src/a.py": "2\n"}, bare))
        host.pushes[0]["after"] = host.reviews[0]["commit_id"] = bare
        check = self.judge("N1, what he approved held no card", base.WAITING, host)
        self.assert_first("N1, no card", lists.NO_CARD, check)
        host = self.host(commit)
        host.pushes[0]["after"] = self.repo.main
        self.judge("N1, the push log shows another commit", base.COULD_NOT, host)

        code = self.built(code="2\n")
        host = self.host(self.repo.change({"src/a.py": "3\n"}, code))
        host.pushes[0]["after"] = host.reviews[0]["commit_id"] = code
        check = self.judge("N3, he approved plan and code at once", base.WAITING, host)
        self.assert_first("N3", lists.NO_CARD, check)


for name in [name for name in dir(lists.CardTests) if name.startswith("test_")]:
    if name not in vars(CheckTests):
        setattr(CheckTests, name, None)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--world":
        print(json.dumps(World().data))
    else:
        unittest.main()
