"""The card for issue #369 (work/369/card.md), as tests. Each marked test fails today; the marks
come off in the pull request that builds it.

Every command runs as its own process, against the made-up GitHub of #418's tests: the owner has
merged a request for a plan of issue #360, and here main holds an order of work too.

What none shows: that an event or a clock starts a session, and that a session does what a file
says. All but the last skip Windows, as #368's do.
"""

import re
import tomllib
import unittest
from pathlib import Path

from tests import test_card_368 as cards
from tests import test_card_418 as plans

ROOT = Path(__file__).resolve().parents[1]
ORDER, START_FILE = "tools/loop/order.toml", "tools/loop/start.toml"
MAIN_ISSUE, SECOND, THIRD = plans.ISSUE, 501, 502

# The fixed words on the card. A test reads no others.
NEXT, REFRESH, NOTHING = "next:", "refresh:", "nothing next:"
KEEP, CLOSE, COULD_NOT = "keep:", "close:", "could not read:"
EXITS = {NEXT: 0, REFRESH: 0, KEEP: 0, NOTHING: 3, CLOSE: 4, COULD_NOT: 6}
OUTSIDE = "not in the order"
HOUR = 3600


def gh(folder: Path, words: list[str]) -> int:
    cards.GitHub = GitHub
    return cards.gh(folder, words)


class GitHub(cards.GitHub):
    """Says too whether a branch holds main's newest commit, and, as GitHub does, who closed
    something only on `issues/<n>`: never on a pull request."""

    def answer(self, path, query):
        if found := re.fullmatch(r"issues/(\d+)", path):
            closer = {"closed_by": self.world.get("closed_by", {}).get(found[1])}
            return super().answer(path, query) | closer
        if found := re.fullmatch(r"compare/(.+)\.\.\.([0-9a-f]{40})", path):
            behind = found[2] in self.world.get("behind", [])
            base = cards.BASE if behind else self.main[0]
            return {"behind_by": int(behind), "ahead_by": 1, "merge_base_commit": {"sha": base},
                    "status": "diverged" if behind else "ahead", "files": []}  # fmt: skip
        return super().answer(path, query)


class World(plans.World):
    """#418's world, its plan for #360 merged ten minutes ago, with #360, #501 and #502 in order."""

    def __init__(self, order: str = f"order = [{MAIN_ISSUE}, {SECOND}, {THIRD}]\n", **more):
        super().__init__(**more)
        limits = "requests = 1\ncards = 2\n"
        for tree in self.data["trees"].values():
            tree[START_FILE] += limits
            if order:
                tree[ORDER] = order
        for number in (SECOND, THIRD):
            self.data["issues"][str(number)] = self.other(number)
            self.data["comments"][str(number)] = []

    def main_holds(self, path: str, text: str) -> None:
        self.data["trees"][self.data["main"][0]][path] = text

    def opened(self, number: int, issue: int, card: bool = False, **more) -> dict:
        """A pull request of the loop's: a request, or a card whose newest review says ready."""
        what = "the card; nothing is built" if card else "asks for a plan; nothing is built"
        head = str(number).ljust(40, "a")
        one = cards.pull(number, cards.AGENT, f"Refs #{issue} ({what})\n", (f"b{number}", head),
                         self.at(100))  # fmt: skip
        path = f"work/{issue}/card.md" if card else plans.path_of(issue)
        self.data["pulls"][str(number)] = one | {"changed_files": 1} | more
        self.data["files"][str(number)] = [{"filename": path, "status": "added"}]
        tree = dict(self.data["trees"][self.data["main"][0]])
        self.data["trees"][head] = tree | {path: plans.asks(issue)}
        said = cards.review(cards.AGENT, "COMMENTED", "9" * 40, self.at(200),
                            cards.verdict("ready", "9" * 40))  # fmt: skip
        self.data["reviews"][str(number)] = [said] if card else []
        return self.data["pulls"][str(number)]

    def shut(self, number: int, issue: int, by: str, card: bool = False) -> dict:
        """One that was closed and not merged."""
        gone = {"state": "closed", "closed_at": self.at(300)}
        self.data.setdefault("closed_by", {})[str(number)] = cards.user(by)
        return self.opened(number, issue, card, **gone)

    def runs(self, seconds: float = 30) -> dict:
        """Both records of the plan for #360."""
        for role in ("planner", "challenger"):
            one = self.record(role, seconds=seconds, merge=cards.MERGE)
            one["body"] = one["body"].replace("merge:", f"request: {plans.ASK}\nmerge:")
        return one


@plans.posix_only
class CardTests(unittest.TestCase):
    run_it, start = cards.CardTests.run_it, plans.CardTests.start
    says, refused = plans.CardTests.says, plans.CardTests.refused
    started, keep = plans.CardTests.started, plans.CardTests.keep

    def folder(self, world: World) -> Path:
        folder = plans.CardTests.folder(self, world)
        code = f"sys.exit(it.gh(it.Path({str(folder)!r}), sys.argv[1:]))"
        plans.warm_gh.write(folder / "gh", __file__, code)
        (folder / "gh").chmod(0o755)
        return folder

    def next(self, line: str, answer: str, world: World, *words: str) -> str:
        """`next` gives this answer and its exit code, and writes nothing. Returns all it said."""
        said = self.run_it(world, "next", *words)
        self.assertTrue(said.lines[0].startswith(answer), f"card, {line}: {said.text[-900:]}")
        self.assertEqual(EXITS[answer], said.exit, f"card, {line}: the exit code")
        self.assertEqual([], said.wrong, f"card, {line}: a call the stand-in does not know")
        self.assertEqual([], said.posted, f"card, {line}: it writes nothing")
        return said.text

    def offers(self, line: str, issue: int, world: World) -> str:
        text = self.next(line, NEXT, world)
        self.assertRegex(text, rf"^{NEXT} #{issue}: \S", f"card, {line}: which, and why")
        return text

    def passes(self, line: str, issue: int, words: str, text: str) -> None:
        self.assertRegex(text, rf"(?m)^- #{issue}: .*{words}", f"card, {line}: passed over, said")

    def test_n1_only_his_order_counts_and_a_broken_one_is_never_an_empty_one(self):
        world = World(f"order = [{THIRD}, {SECOND}]\n")
        issue = world.data["issues"][str(SECOND)]
        issue |= {"labels": [{"name": "next"}], "assignees": [cards.user(cards.OWNER)]}
        world.comment(cards.OWNER, f"Do #{SECOND} first.", on=THIRD)
        self.offers("N1, the file's order, whatever a label or comment says", THIRD, world)
        self.next("N1, an empty order", NOTHING, World("order = []\n"))
        self.next("N1, no order", NOTHING, World(""))
        for broken in ("order = [501, 501]\n", 'order = ["501"]\n', "order = [\n", "other = 1\n",
                       "order = [501]\n[after]\n777 = [501]\n", "order = [true]\n"):  # fmt: skip
            with self.subTest(broken):
                self.next("N1, a broken order", COULD_NOT, World(broken))
        world = World("order = [\n")
        said = self.start(world)
        self.says_unread("N1, nothing starts on a broken order", said)

    def says_unread(self, line: str, said: cards.Said) -> None:
        self.assertTrue(said.lines[0].startswith(COULD_NOT), f"card, {line}: {said.text[-900:]}")
        self.assertEqual([], said.posted, f"card, {line}: nothing is posted")

    def test_n2_every_issue_passed_over_is_named_with_its_reason(self):
        world = World(f"order = [{MAIN_ISSUE}, 503, 504, 505, {SECOND}, {THIRD}]\n"
                      f"[after]\n504 = [{THIRD}]\n")  # fmt: skip
        for number in (503, 504, 505):
            world.data["issues"][str(number)] = world.other(number)
        world.data["issues"]["503"] |= {"state": "closed", "state_reason": "completed"}
        world.data["issues"]["505"]["body"] = "a\u200bb"
        world.runs()
        world.main_holds(ORDER, world.data["trees"][world.data["main"][0]][ORDER].replace(
            "503,", "503, 888,"))  # fmt: skip
        text = self.offers("N2", SECOND, world)
        self.passes("N2, a number that is no issue", 888, "", text)
        self.passes("N2, its plan runs", MAIN_ISSUE, "issuecomment-", text)
        self.passes("N2, a closed issue", 503, "", text)
        self.passes("N2, it waits for another", 504, f"#{THIRD}", text)
        self.passes("N2, a text that hides something", 505, "", text)
        self.passes("N2, one that could be offered later", THIRD, "", text)
        gone = world.data["issues"][str(THIRD)]
        gone |= {"state": "closed", "state_reason": "not_planned"}
        self.passes(
            "N2, dropped is not finished", 504, f"#{THIRD}", self.offers("N2", SECOND, world)
        )
        gone["state_reason"] = "completed"
        self.offers("N2, the other is finished", 504, world)

    def test_n3_no_second_request_or_plan_for_what_is_under_way(self):
        only = f"order = [{MAIN_ISSUE}]\n"
        self.next("N3, merged ten minutes ago, no session yet", NOTHING, World(only))
        for what, change in {
            "a build": lambda w: w.loop(400, MAIN_ISSUE),
            "a build with no pull request yet": lambda w: w.record("engineer"),
            "its card waits": lambda w: w.opened(400, MAIN_ISSUE, card=True),
            "its card is merged": lambda w: w.another(400, MAIN_ISSUE, 60, card=True).update(
                body=f"Refs #{MAIN_ISSUE} (the card; nothing is built)\n"
            ),
        }.items():
            with self.subTest(what):
                world = World(only, minutes=7 * 60)
                self.offers("N3, control: it would be offered", MAIN_ISSUE, world)
                change(world)
                self.passes(f"N3, {what}", MAIN_ISSUE, "", self.next("N3", NOTHING, world))
        # Two sessions opened one at the same moment: they get opposite answers.
        world = World()
        world.opened(601, SECOND)
        world.opened(602, SECOND)
        self.next("N3, the first stays", KEEP, world, "--mine", "601")
        self.next("N3, the second goes", CLOSE, world, "--mine", "602")
        world.opened(603, THIRD)
        self.next("N3, one more than the limit goes", CLOSE, world, "--mine", "603")
        world.main_holds(START_FILE, cards.SETTINGS + "loops = 2\nrequests = 2\ncards = 2\n")
        self.next("N3, two are allowed, but not for one issue", CLOSE, world, "--mine", "602")
        world = World()
        double = world.opened(602, MAIN_ISSUE)
        world.data["behind"] = [double["head"]["sha"]]
        self.next("N3, he merged the first already", CLOSE, world, "--mine", "602")
        text = self.offers("N3, the double is not refreshed: it would end the plan", SECOND, world)
        self.assertIn("/pull/602", text, "card, N3: the double is named")

    def test_n4_a_stopped_plan_comes_first_and_what_he_closed_does_not_come_back(self):
        order = f"order = [{SECOND}, {MAIN_ISSUE}]\n"
        world = World(order)
        world.runs()
        self.offers("N4, control: it runs", SECOND, world)
        stop = world.comment(cards.AGENT, "LOOP STOPPED: enough", world.at(90))
        self.offers("N4, it stopped", MAIN_ISSUE, world)
        stop["body"] = "LOOP STOPPED: the owner chose to end"
        self.offers("N4, he ended it", SECOND, world)
        stop["body"] = "LOOP STOPPED: enough"
        ready = world.opened(601, MAIN_ISSUE, card=True)
        world.data["reviews"]["601"][0]["submitted_at"] = world.at(60)
        self.offers("N4, it stopped after its card was ready", MAIN_ISSUE, world)
        ready["body"] = "x"
        stop["user"] = cards.user(cards.OUTSIDER)
        self.offers("N4, an outsider stops nothing", SECOND, world)
        self.offers("N4, no session came in 6 hours", MAIN_ISSUE, World(order, minutes=7 * 60))
        for card in (False, True):
            with self.subTest(card=card):
                world = World()
                world.shut(601, SECOND, cards.OWNER, card)
                text = self.offers("N4, he closed it", THIRD, world)
                self.passes("N4, he closed it", SECOND, "/pull/601", text)
        world = World()
        world.shut(601, SECOND, cards.AGENT)
        self.offers("N4, a session closed its own double", SECOND, world)
        world = World(order)
        world.runs()
        world.shut(601, MAIN_ISSUE, cards.OWNER, card=True)
        text = self.offers("N4, he closed the card of a plan", SECOND, world)
        self.passes("N4, he closed the card of a plan", MAIN_ISSUE, "/pull/601", text)
        world = World(order)
        world.runs()
        world.shut(602, MAIN_ISSUE, cards.OWNER)
        self.offers("N4, control: he closed a double, and the plan runs", SECOND, world)
        world.comment(cards.AGENT, "LOOP STOPPED: enough", world.at(400))
        self.offers("N4, that plan stopped later, so it is offered", MAIN_ISSUE, world)
        world = World()
        world.comment(cards.AGENT, "LOOP STOPPED: the owner chose to end", world.at(90), on=SECOND)
        self.offers("N4, an end on an issue with no plan holds nothing", SECOND, world)
        world = World(order, minutes=7 * 60)
        world.comment(cards.AGENT, "LOOP STOPPED: the owner chose to end", world.at(20))
        world.runs()
        world.comment(cards.AGENT, "LOOP STOPPED: enough", world.at(90))
        self.offers("N4, an end from before this plan began", MAIN_ISSUE, world)

    def test_n5_it_pauses_when_enough_waits_for_him_and_goes_on_by_itself(self):
        world = World()
        first = world.opened(601, SECOND, card=True)
        self.offers("N5, one card waits", THIRD, world)
        world.data["issues"]["777"] = world.other(777)
        world.opened(602, 777, card=True)
        text = self.next("N5, two cards wait, one of them outside the order", NOTHING, world)
        self.assertIn("/pull/602", text.splitlines()[0], "card, N5: which cards")
        world.data["behind"] = [first["head"]["sha"]]
        first["labels"] = []
        self.next("N5, main moved, so no label says ready", NOTHING, world)
        world.data["reviews"]["601"].append(
            cards.review(cards.OWNER, "CHANGES_REQUESTED", "9" * 40, world.at(300))
        )
        self.offers("N5, he asked for changes: the loop's turn", THIRD, world)
        question = "**A question:** x\n\n```loop-question\noptions: a, b\nwords: 1\n```\n"
        world.comment(cards.AGENT, question, world.at(400), on=601)
        self.next("N5, a question to him waits there", NOTHING, world)
        world.data["reviews"]["602"][0]["body"] = cards.verdict("changes", "9" * 40, 2)
        self.offers("N5, a card in review does not wait for him", THIRD, world)
        for what in ("one request", "two cards"):
            with self.subTest(what, stopped=True):
                world = World()
                world.runs()
                world.comment(cards.AGENT, "LOOP STOPPED: enough", world.at(90))
                self.offers("N5, control: a stopped plan", MAIN_ISSUE, world)
                world.opened(601, SECOND, card=what == "two cards")
                if what == "two cards":
                    world.opened(602, THIRD, card=True)
                self.next(f"N5, a stopped plan waits too, {what}", NOTHING, world)
        world = World()
        world.opened(601, SECOND)["user"] = cards.user(cards.OUTSIDER)
        self.offers("N5, an outsider's request takes no place", SECOND, world)
        world = World()
        world.opened(601, SECOND)
        self.next("N5, one request waits", NOTHING, world)
        world.main_holds(START_FILE, cards.SETTINGS + "loops = 2\nrequests = 2\ncards = 2\n")
        self.offers("N5, two are allowed", THIRD, world)
        world.main_holds(START_FILE, cards.SETTINGS + "loops = 2\nrequests = 0\ncards = 2\n")
        self.next("N5, a limit below 1", COULD_NOT, world)
        world = World()
        world.switch["state"] = "closed"
        self.next("N5, starts are switched off", NOTHING, world)

    def test_n6_an_open_request_that_cannot_be_merged_as_it_is_gets_refreshed(self):
        world = World()
        one = world.opened(601, SECOND)
        world.data["behind"] = [one["head"]["sha"]]
        text = self.next("N6, main moved", REFRESH, world)
        self.assertRegex(text, rf"^{REFRESH} #{SECOND}: .*/pull/601", "card, N6: which one")
        world = World()
        world.opened(601, SECOND)
        world.data["issues"][str(SECOND)]["body"] = "Other words."
        self.next("N6, the issue's text changed", REFRESH, world)
        world.data["issues"][str(SECOND)]["body"] = "a\u200bb"
        text = self.offers("N6, one that cannot be refreshed blocks nothing", THIRD, world)
        self.assertIn("/pull/601", text, "card, N6: it is named")

    def test_n7_taking_an_issue_out_withdraws_it_and_he_is_told(self):
        world = World(f"order = [{SECOND}]\n", minutes=40)
        self.refused("N7, merged, then taken out", (OUTSIDE,), self.start(world))
        said = self.run_it(world, "watch", "--post")
        self.assertIn(OUTSIDE, said.comments[0]["body"], "card, N7: he is told why")
        said = self.run_it(world, "request", str(MAIN_ISSUE), "--checkout", str(self.folder(world)))
        self.says("N7, no request that would start nothing", "no request:", said)
        world = World(f"order = [{SECOND}]\n")
        world.opened(601, THIRD)
        text = self.offers("N7, a request outside the order takes no place", SECOND, world)
        self.assertIn("/pull/601", text, "card, N7: it is named")

    def test_n8_no_limit_holds_back_what_he_merged(self):
        world = World()
        for number, issue in ((601, 777), (602, 778)):
            world.data["issues"][str(issue)] = world.other(issue)
            world.opened(number, issue, card=True)
        world.opened(603, SECOND)
        self.next("N8, control: the limits are full", NOTHING, world)
        self.started("N8, his merged request starts", self.start(world))
        record = self.keep(world)
        world.main_holds(ORDER, f"order = [{SECOND}]\n")
        said = self.run_it(world, "still", str(record["id"]))
        self.says("N8, a plan under way goes on", plans.GO_ON, said)
        self.started("N8, and its other role still starts", self.start(world, "challenger"))

    def test_control_without_an_order_a_merged_request_starts_as_before(self):
        """Not marked: it passes today, and has to go on passing."""
        self.started("no order on main", self.start(World("")))


class FileTests(unittest.TestCase):
    def test_the_files_hold_the_order_the_limits_and_the_text_to_copy(self):
        # The card's own list was the first one. Each later one is his too, by his merge.
        order = (ROOT / ORDER).read_text(encoding="utf-8")
        self.assertRegex(order, r"(?m)^order = \[[0-9, ]*\]$", "card, the order on one line")
        held = tomllib.loads(order)
        issues, after = held.pop("order"), held.pop("after", {})
        self.assertEqual(held, {}, "card, no other key")
        for numbers in (issues, *after.values()):
            self.assertTrue(all(type(one) is int and one > 0 for one in numbers), numbers)
            self.assertEqual(len(set(numbers)), len(numbers), "card, an issue twice")
        self.assertLessEqual(set(after), set(map(str, issues)), "card, `[after]` not in the order")
        limits = (ROOT / START_FILE).read_text(encoding="utf-8")
        self.assertRegex(limits, r"(?m)^requests = 1$", "card, the limits")
        self.assertRegex(limits, r"(?m)^cards = 2$", "card, the limits")
        text = (ROOT / "tools/loop/launchers.md").read_text(encoding="utf-8")
        for words in ("tools.loop.start next", "--mine", "`next:`", "`refresh:`"):
            self.assertIn(words, text, "card, the text to copy")
        self.assertIn("order.toml", (ROOT / "tools/loop/settings.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
