"""The card for issue #569 (work/569/card.md), as tests. Each marked test fails today; the marks
come off in the pull request that builds it.

The owner approved a card, both roles started, and a push that only brings main in lands after
that. The code host does not dismiss his approval: it moves it to the new commit. The loop's
commands and `main-check` run as their own processes, over the stand-ins of #527's tests.

What none shows: that a session does what a file says, or that the code host moves an approval.
"""

import json
import re
import sys
import unittest
from pathlib import Path

from tests import test_card_364 as base
from tests import test_card_368 as cards
from tests import test_card_398 as lists
from tests import test_card_527 as here
from tests import warm_gh
from tests.test_card_368 import CARD, CARD_PULL, FINAL, ISSUE, OWNER

until_built = unittest.expectedFailure

# The fixed words on the card. A test reads no others.
AGAIN, PRESS, CLOSE = "approve again", "ready for review", "close this pull request"
NEW_VERSION = "a new version"
BEFORE_EVERY_PUSH = "right before every push"
OLD_ADVICE, ONLY_MAIN = "only a new approval helps", "only brings main in"

MOVED, STRAY = "e" * 40, "tools/one.py"
ROLES = ("engineer", "reviewer")
OTHER_CARD = here.CARD_HERE.replace("One thing.", "One thing!")


class GitHub(here.GitHub):
    def _of_a_commit(self, path: str, query: dict):
        """A commit is compared with the commit of main that it holds or builds on."""
        if found := re.fullmatch(r"compare/([0-9a-f]{40})\.\.\.([0-9a-f]{40})", path):
            part, whole = map(self._sha, found.groups())
            base_of = part if part in (whole, *self.world["parts"].get(whole, [])) else cards.BASE
            return {"merge_base_commit": {"sha": base_of}, "files": []}
        found = re.fullmatch(r"compare/main\.\.\.([0-9a-f]{7,40})", path)
        if not found:
            return super()._of_a_commit(path, query)
        sha = self._sha(found[1])
        old = self.world["trees"][self.world["holds"].get(sha, cards.BASE)]
        new = self.world["trees"][sha]
        files = [{"filename": name, "status": "modified" if name in old else "added"}
                 for name in sorted(new) if new[name] != old.get(name)]  # fmt: skip
        return {"status": "diverged", "behind_by": 0, "files": files}


def gh(folder: Path, words: list[str]) -> int:
    cards.GitHub = GitHub
    return cards.gh(folder, words)


class World(here.World):
    def __init__(self):
        super().__init__()
        self.data["holds"], self.data["parts"] = {}, {}

    def brings_main_in(self, **files: str | None) -> None:
        """Main moves, and a push brings it in after his approval, which GitHub moves along. With
        ``files`` that push does more. Names: card, tests, code."""
        self.main_moves(other="2")
        names = {"card": CARD, "tests": cards.TESTS, "code": STRAY}
        trees = self.data["trees"]
        own = {name: trees[FINAL][name] for name in trees[FINAL] if name not in trees[cards.BASE]}
        trees[MOVED] = trees[cards.LATER] | own | {names[n]: x for n, x in files.items()}
        self.data["holds"][MOVED], self.data["parts"][MOVED] = cards.LATER, [FINAL]
        self.pushes.insert(0, {"timestamp": self.at(1000), "before": FINAL, "after": MOVED,
                               "activity_type": "push"})  # fmt: skip
        self.pull["head"]["sha"] = MOVED
        for one in self.reviews:
            if one["user"]["login"] == OWNER:
                one["commit_id"] = MOVED

    def builds(self, brief: str, **files: str) -> None:
        super().builds(brief, **files)
        self.data["holds"][here.BUILT] = cards.LATER
        self.pushes[0]["timestamp"] = self.at(1100)


@here.posix_only
class StartTests(here.LoopTests):
    def folder(self, world: World) -> Path:
        folder = super().folder(world)
        code = f"sys.exit(it.gh(it.Path({str(folder)!r}), sys.argv[1:]))"
        warm_gh.write(folder / "gh", __file__, code)
        (folder / "gh").chmod(0o755)
        return folder

    def started(self, line: str) -> tuple[World, list[dict]]:
        world = World()
        return world, [self.record(world, role, line) for role in ROLES]

    def assert_go_on(self, line: str, world: World, records: list[dict]) -> None:
        for role, record in zip(ROLES, records, strict=True):
            said = self.run_it(world, "still", str(record["id"]))
            self.assert_says(f"{line}, the {role}", cards.GO_ON, said)

    @until_built
    def test_e1_a_build_goes_on_when_a_push_only_brought_main_in(self):
        world, records = self.started("E1")
        world.brings_main_in()
        self.assert_go_on("E1, only main came in", world, records)
        world.builds(records[0]["html_url"])
        self.assert_go_on("E1, and then the build", world, records)

        world = World()
        world.brings_main_in()
        record = self.assert_starts("E1, it came before the start", self.start(world))
        self.assertIn(f"git show {FINAL}:{CARD}", record["body"], "E1: what the branch held then")

    @until_built
    def test_e2_a_second_approval_of_the_same_card_ends_no_build(self):
        world, records = self.started("E2")
        world.brings_main_in()
        world.says("APPROVED", MOVED, 1200)
        self.assert_go_on("E2, he approved the same card again", world, records)
        said = self.start(world)
        self.assert_refused("E2, and no second build", (cards.ALREADY,), said)

    def test_n1_n3_a_push_that_does_more_than_bring_main_in_still_stops(self):
        for line, files in (("a letter of the card", {"card": OTHER_CARD}),
                            ("a letter of its tests", {"tests": "tests!"}),
                            ("code beside it", {"code": "1"})):  # fmt: skip
            with self.subTest(line):
                world, records = self.started("N1")
                world.brings_main_in(**files)
                for record in records:
                    said = self.run_it(world, "still", str(record["id"]))
                    self.assertIn(said.exit, (4, 6), f"N1, {line}: {said.text[-600:]}")
                world.data["comments"][str(ISSUE)].clear()
                said = self.start(world)
                self.assertEqual([], said.posted, f"N1, {line}, before a start: {said.text}")

    def test_n2_only_what_the_push_log_shows_then_is_approved(self):
        def refused(line: str, change, exits: tuple[int, ...] = (4, 6)) -> None:
            with self.subTest(line):
                world, records = self.started("N2")
                world.brings_main_in()
                change(world)
                for record in records:
                    said = self.run_it(world, "still", str(record["id"]))
                    self.assertIn(said.exit, exits, f"N2, {line}: {said.text[-600:]}")

        def held_more(world: World) -> None:
            world.data["trees"][FINAL][STRAY] = "1"

        def held_another(world: World) -> None:
            world.data["trees"][FINAL][CARD] = OTHER_CARD

        def held_none(world: World) -> None:
            world.data["trees"][FINAL].pop(CARD)

        def named_older(world: World) -> None:
            world.pushes[0]["timestamp"] = world.at(-15)
            world.reviews[-1]["commit_id"] = FINAL

        refused("the review names an older commit than the log", named_older, (6,))
        refused("the log does not show the later push yet", lambda world: world.pushes.pop(0), (6,))
        refused("he took it back since", lambda world: world.event(world.reviews[-1]))
        refused("the branch held code too", held_more)
        refused("the branch held another card", held_another)
        refused("the branch held no card", held_none)
        refused("the log is empty", lambda world: world.pushes.clear(), (6,))
        refused("the log cannot be read", lambda world: world.data["fail"].append(
            f"activity?[('ref', 'refs/heads/{world.pull['head']['ref']}')]#1"), (6,))  # fmt: skip

    @until_built
    def test_e3_the_story_names_the_version_that_he_read(self):
        world, records = self.started("E3")
        world.brings_main_in()
        world.builds(records[0]["html_url"])
        source = {"number": CARD_PULL, "html_url": world.pull["html_url"]}
        source["pull_request"] = {"url": world.pull["url"]}
        world.data["timeline"][str(ISSUE)] = [
            {"event": "cross-referenced", "actor": cards.user(cards.AGENT),
             "created_at": world.at(-900), "source": {"type": "issue", "issue": source}}
        ]  # fmt: skip
        done = here.StartTests.run_module(self, world, "tools.loop.story", str(ISSUE))
        said = done.stdout + done.stderr
        self.assertRegex(said, rf"(?m)^Approval to build: yes, .*{FINAL[:7]}", "E3, the plan")
        self.assertRegex(said, r"(?m)^Approval to merge: missing", "E3, not yet the build")

    @until_built
    def test_e4_he_is_told_what_helps_and_nothing_when_nothing_is_wrong(self):
        world, records = self.started("E4")
        world.brings_main_in()
        said = self.run_it(world, "watch", "--post")
        self.assert_says("E4, only main came in", cards.NOTHING, said)

        world, records = self.started("E4")
        world.brings_main_in(card=OTHER_CARD)
        said = self.run_it(world, "watch", "--post")
        self.assert_says("E4, the card changed too", cards.TOLD, said)
        words = said.comments[0]["body"].lower().partition("-->")[2]
        self.assertIn(AGAIN, words, "E4: a new approval helps")
        self.assertIn(PRESS, words, "E4: and the button, as the sessions have ended")
        self.assertNotIn(CLOSE, words, "E4: nothing is built yet")
        world.says("APPROVED", MOVED, 1200)
        self.assert_starts("E4, doing that helps", self.start(world))

        # No approval helps where a start would be refused after it.
        for line in ("the engineer took the description over", "it is built", "it was rebased"):
            with self.subTest(line):
                world, records = self.started("E4")
                world.brings_main_in(card=OTHER_CARD)
                if line == "it is built":
                    told = self.run_it(world, "watch", "--post").comments[0]
                    told["user"] = cards.user(cards.BOT)
                    world.data["comments"][str(CARD_PULL)] = [
                        told | {"user": cards.user(cards.BOT)}
                    ]
                    world.builds(records[0]["html_url"], card=OTHER_CARD)
                elif line == "it was rebased":  # the same card, on commits that are all new
                    world.data["trees"][MOVED][CARD] = here.CARD_HERE
                    world.data["parts"][MOVED] = []
                else:
                    world.pull["body"] = cards.report(records[0]["html_url"])
                said = self.run_it(world, "watch", "--post")
                self.assert_says(f"E4, {line}", cards.TOLD, said)
                words = said.comments[0]["body"].lower().partition("-->")[2]
                self.assertIn(CLOSE, words, f"E4, {line}")
                self.assertIn(NEW_VERSION, words, f"E4, {line}: the same card starts nothing")
                self.assertNotIn(AGAIN, words, f"E4, {line}")

    @until_built
    def test_e5_the_planner_asks_before_every_push(self):
        text = (cards.ROOT / "tools/loop/planner.md").read_text(encoding="utf-8")
        lines = [line for line in text.splitlines() if BEFORE_EVERY_PUSH in line.lower()]
        self.assertTrue(lines, f"E5: planner.md does not say `{BEFORE_EVERY_PUSH}`")
        for words in ("`still`", "engineer's record", "not even main"):
            self.assertIn(words, lines[0], "E5: what to look for, and what to leave")

    @until_built
    def test_e7_the_readme_of_main_check_gives_the_same_advice(self):
        text = (cards.ROOT / "tools/main_check/README.md").read_text(encoding="utf-8")
        self.assertNotIn(OLD_ADVICE, text, "E7: it is no longer so")
        self.assertIn(ONLY_MAIN, text, "E7: what changes nothing")


class CheckTests(here.CheckTests):
    """`main-check` on the build of #90's plan, after a push that brought main in."""

    def crossed(self, plan: dict | None = None, held: dict | None = None) -> here.Host:
        """The build, after the review moved to a commit that brings main in. With ``plan`` that
        commit changes these files too, and with ``held`` the approved one held them."""
        if held:
            self.plan = self.repo.change(held, self.plan)
        self.repo.main = self.repo.change({"src/c.py": "9\n"})
        files = {self.PLAN: self.text, self.CHECKS: "marked\n"} | (plan or {})
        tree = self.repo.change(files)
        moved = self.repo.git("commit-tree", f"{tree}^{{tree}}", "-p", self.plan,
                              "-p", self.repo.main, "-m", "main in")  # fmt: skip
        host = self.host(self.repo.change({"src/a.py": "2\n"}, moved))
        host.pushes.append({"timestamp": "2026-01-01T09:35:00Z", "after": moved})
        host.reviews[0]["commit_id"] = moved
        return host

    @until_built
    def test_e6_main_check_holds_the_build_to_the_card_he_read(self):
        check = self.judge("E6, only main came in", base.PASSES, self.crossed())
        self.assert_first("E6, it kept to its card", lists.names_all(lists.RIGHT), check)
        self.assertIn(self.plan[:7], check["output"]["summary"], "E6: the version he read")

    def test_n4_main_check_lets_no_other_card_in(self):
        other = self.text.replace("size: 9", "size: 8")
        self.assertNotEqual(self.text, other)
        for line, answer, how in (
            ("a letter of the card", base.COULD_NOT, {"plan": {self.PLAN: other}}),
            ("its tests", base.COULD_NOT, {"plan": {self.CHECKS: "other\n"}}),
            ("code beside it", base.WAITING, {"plan": {"src/a.py": "1\n"}}),
            ("the approved commit held code", base.COULD_NOT, {"held": {"src/b.py": "1\n"}}),
            ("it held another card", base.COULD_NOT, {"held": {self.PLAN: other}}),
            ("it held no card", base.COULD_NOT, {"held": {self.PLAN: None}}),
        ):
            with self.subTest(line):
                self.setUp()
                self.judge(f"N4, {line}", answer, self.crossed(**how))
        self.setUp()
        host = self.crossed()
        host.timeline[0]["dismissed_review"]["dismissal_commit_id"] = None
        self.judge("N4, he took it back since", base.WAITING, host)
        self.setUp()
        host = self.crossed()
        host.pushes[-1]["timestamp"] = "2026-01-01T09:20:00Z"
        host.reviews[0]["commit_id"] = self.plan
        self.judge("N4, the review names an older commit than the log", base.COULD_NOT, host)


# The earlier card's own tests came with its classes, and run with that card.
for name in [name for name in dir(here.CheckTests) if name.startswith("test_")]:
    if name not in vars(CheckTests):
        setattr(CheckTests, name, None)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--world":
        print(json.dumps(World().data))
    else:
        unittest.main()
