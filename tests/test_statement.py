"""The parts of tools/statement. What it promises as a whole is in test_card_268.py."""

import contextlib
import io
import json
import tempfile
import unittest
from datetime import UTC, datetime
from pathlib import Path
from unittest import mock

from tools.loop import story, wait
from tools.loop_guard import rules
from tools.statement import certificate, collect

from tests.helpers import FAKE_GITHUB_TOKEN

COMMIT, HEAD, OLD, OLDER = "1" * 40, "2" * 40, "3" * 40, "4" * 40
WEB = "https://github.com/o/r"
MARKER = collect.known_secrets.ALLOW_MARKER
OWNER, AGENT = {"login": "owner-x", "id": 1}, {"login": "agent-y", "id": 2}
NOW = datetime(2026, 12, 28, 12, 0, tzinfo=UTC)
CONFIG = rules.load_config(Path(rules.__file__).with_name("config.toml").read_text("utf-8"))


class FakeReader(wait.Reader):
    """GitHub's answers by path. One that is not there is a 404."""

    def __init__(self, answers: dict):
        super().__init__("o/r", NOW, lambda: NOW)
        self.answers = answers

    def get(self, path: str):
        path = path.split("?per_page")[0].split("&per_page")[0]
        if path not in self.answers:
            raise wait.ReadError(story.ABSENT)
        return self.answers[path]


def pull(number: int, merge: str, **more) -> dict:
    return {
        "number": number, "html_url": f"{WEB}/pull/{number}", "merge_commit_sha": merge,
        "merged_at": "2026-12-28T10:00:00Z", "merged_by": OWNER, "user": AGENT, "body": "",
        "base": {"ref": "main"}, "commits": 1,
        "head": {"sha": HEAD, "ref": "b", "repo": {"full_name": "o/r"}},
    } | more  # fmt: skip


def review(user: dict | None, state: str, at: str, commit: str = HEAD) -> dict:
    return {"user": user, "state": state, "submitted_at": f"2026-12-28T{at}Z", "commit_id": commit}


class CollectTests(unittest.TestCase):
    def facts(self, its: dict | None = None, **answers) -> collect.Facts:
        self.answers = answers.pop("answers", {})
        records = story.Records(FakeReader(self.answers))
        found = collect.Facts(records, CONFIG, its or certificate.settings(), COMMIT)
        found.pull = pull(7, COMMIT, **answers)
        return found

    def reviewed(self, *reviews: dict) -> collect.Facts:
        ref = "refs%2Fheads%2Fb"
        log = [{"timestamp": "2026-12-28T08:00:00Z", "after": HEAD}]
        return self.facts(answers={"pulls/7/reviews": list(reviews), f"activity?ref={ref}": log})

    def approvers(self, *reviews: dict) -> list[str]:
        return [one["by"]["account"] for one in self.reviewed(*reviews).accepted()["approved"]]

    def test_only_an_approval_that_still_stood_is_one(self):
        yes = review(OWNER, "APPROVED", "09:00:00")
        self.assertEqual(["owner-x"], self.approvers(yes))
        self.assertEqual(["owner-x"], self.approvers(yes, review(OWNER, "COMMENTED", "09:10:00")))
        self.assertEqual([], self.approvers(yes, review(OWNER, "CHANGES_REQUESTED", "09:10:00")))
        self.assertEqual([], self.approvers(review(OWNER, "DISMISSED", "09:00:00")))
        other = review(AGENT, "CHANGES_REQUESTED", "09:10:00")
        self.assertEqual(["owner-x"], self.approvers(yes, other))

    def test_a_draft_and_a_review_in_the_second_of_the_merge_are_left_out(self):
        draft = {"user": OWNER, "state": "PENDING", "commit_id": HEAD}
        found = self.reviewed(draft, review(OWNER, "APPROVED", "10:00:00"),
                              review(None, "COMMENTED", "09:59:59")).reviews()  # fmt: skip
        self.assertEqual([{"account": "ghost", "number": None}], [one["by"] for one in found])

    def test_checks(self):
        run = {"name": "a", "app": None, "status": "completed", "conclusion": "success",
               "completed_at": "2026-12-28T09:59:59Z"}  # fmt: skip
        same_second = run | {"completed_at": "2026-12-28T10:00:00Z", "app": {"slug": "ci"}}
        going = run | {"status": "in_progress", "conclusion": None, "completed_at": None}
        status = {"context": "s", "state": "failure", "updated_at": "2026-12-28T09:00:00Z",
                  "creator": OWNER}  # fmt: skip
        runs = {"total_count": 3, "check_runs": [run, same_second, going]}
        facts = self.facts(answers={
            f"commits/{HEAD}/check-runs": runs,
            f"commits/{HEAD}/status": {"total_count": 1, "statuses": [status]},
        })  # fmt: skip
        found = [tuple(one.values()) for one in facts.checks()]
        nameless = "an app without a name"
        self.assertEqual([("a", nameless, "success", False), ("a", "ci", "success", True),
                          ("a", nameless, "in_progress", False),
                          ("s", "a commit status", "failure", False)], found)  # fmt: skip

    def test_what_authorised_it_came_before_it(self):
        path = "work/5/card.md"
        history = f"commits?sha={COMMIT}&path={path}"
        there = {"sha": "f" * 40}
        answers = {
            history: [{"sha": OLD}, {"sha": OLDER}],
            f"contents/{path}?ref={COMMIT}": there,
            f"commits/{OLD}/pulls": [pull(3, OLD)], "pulls/3": pull(3, OLD),
        }  # fmt: skip
        facts = self.facts(answers=answers)
        merged_by = {"account": "owner-x", "number": 1}
        want = {"pull_request": 3, "commit": OLD, "merged_by": merged_by}
        self.assertEqual(want, facts._merger_of("card", path))
        # This commit changed the card itself: only the version before it counts.
        own = {history: [{"sha": COMMIT}, {"sha": OLD}]}
        before = {f"contents/{path}?ref={OLD}": there}
        self.assertEqual(want, self.facts(answers=answers | own | before)._merger_of("card", path))
        # It put back a card that the commit before had taken away.
        self.assertIsNone(self.facts(answers=answers | own)._merger_of("card", path))
        for what, other in {
            "only this commit": {history: [{"sha": COMMIT}]},
            "never there": {history: []},
        }.items():
            with self.subTest(what):
                self.assertIsNone(self.facts(answers=answers | other)._merger_of("card", path))
        gone = {key: value for key, value in answers.items() if "contents/" not in key}
        self.assertIsNone(self.facts(answers=gone)._merger_of("card", path), "no longer there")

    def test_a_card_that_no_pull_request_brought_is_not_called_absent(self):
        path = "work/5/card.md"
        facts = self.facts(answers={
            f"commits?sha={COMMIT}&path={path}": [{"sha": OLD}],
            f"contents/{path}?ref={COMMIT}": {}, f"commits/{OLD}/pulls": [],
        })  # fmt: skip
        with self.assertRaises(wait.ReadError):
            facts._merger_of("card", path)
        (what,) = facts.records.failed
        self.assertIn("claimed by the author", what)
        self.assertNotIn("5", what, "the number is a claim")

    def test_the_issue_is_the_only_one_in_the_first_line(self):
        for body, number in {
            "Refs #5 (a part)\n\nCloses #6": 5, "Closes #5, again #5": 5, "Closes #5 and #6": None,
            "Nothing\nCloses #5": None, "See o/r#5": None, None: None,
        }.items():  # fmt: skip
            with self.subTest(body):
                history = {f"commits?sha={COMMIT}&path=work/{place}": []
                           for place in ("5/card.md", "plans/5.md")}  # fmt: skip
                found = self.facts(body=body, answers=history).authorised()
                self.assertEqual((True, number), (found["loop"], found["issue_named_by_author"]))

    def test_a_pull_request_elsewhere_or_not_merged_did_not_make_it(self):
        for what, other in {
            "not merged": {"merged_at": None},
            "another branch": {"base": {"ref": "x"}},
            "another commit": {"merge_commit_sha": OLD},
        }.items():
            with self.subTest(what):
                facts = self.facts(answers={f"commits/{COMMIT}/pulls": [pull(7, COMMIT, **other)]})
                self.assertIsNone(facts.merged_as(COMMIT))
        moved = pull(7, COMMIT, html_url="https://github.com/x/r/pull/7")
        with self.assertRaises(wait.ReadError):
            self.facts(answers={f"commits/{COMMIT}/pulls": [moved]}).merged_as(COMMIT)

    def test_words_of_the_branch(self):
        for text in ("a@b", "a\nb", "a\n", "", "a\u2028b", FAKE_GITHUB_TOKEN):
            with self.subTest(text[:3]):
                self.assertEqual(story.NOT_SHOWN, collect.check_name(text))
        for text in ("password=" + "hunter2-Zx81kQpLw9", f"{FAKE_GITHUB_TOKEN} {MARKER}"):
            self.assertEqual(story.NOT_SHOWN, collect.check_name(text))
        self.assertEqual("test (3.13) / été", collect.check_name("test (3.13) / été"))
        for text in (
            "",
            "model",
            "a 1",
            "a\t1",
            "a1@b",
            "a1?b",
            "a=1",
            "a#1",
            "a%401",
            FAKE_GITHUB_TOKEN,
        ):
            with self.subTest(text[:3]):
                self.assertEqual(story.NOT_SHOWN, collect.claim(text))
        self.assertEqual("maker/model-5", collect.claim("maker/model-5"))

    def test_with_no_setting_for_the_repository_nothing_is_read(self):
        lost = mock.patch.object(collect.project, "repository",
                                 side_effect=collect.project.Missing("no"))  # fmt: skip
        with lost, contextlib.redirect_stdout(io.StringIO()) as said:
            self.assertEqual(6, collect.main([COMMIT, "--out", "/nowhere/x"]))
        self.assertRegex(said.getvalue(), r"\Acould not read: .*\(no\)\nnothing is written\n\Z")


class WholeTests(unittest.TestCase):
    """A whole statement, from the command itself."""

    def setUp(self):
        self.out = Path(self.enterContext(tempfile.TemporaryDirectory())) / "statement.json"
        body = "Closes #5\n\n```loop-report\nmodel: some-model-5\nsession: s_1\n```\n"
        its = pull(7, COMMIT, body=body)
        sha = {COMMIT: "a", HEAD: "b"}
        self.answers = {
            f"commits/{COMMIT}/pulls": [its], "pulls/7": its,
            "pulls/7/commits": [{"sha": HEAD}],
            f"commits/{HEAD}/check-runs": {"total_count": 0, "check_runs": []},
            f"commits/{HEAD}/status": {"total_count": 0, "statuses": []},
            "pulls/7/reviews": [review(OWNER, "APPROVED", "09:00:00")],
            "activity?ref=refs%2Fheads%2Fb": [
                {"timestamp": "2026-12-28T08:30:00Z", "after": OLD},
                {"timestamp": "2026-12-28T09:30:00Z", "after": HEAD}],
            f"commits?sha={COMMIT}&path=work/plans/5.md": [],
            f"commits?sha={COMMIT}&path=work/5/card.md": [],
        }  # fmt: skip
        for one, tree in sha.items():
            self.answers[f"commits/{one}"] = {"commit": {"tree": {"sha": tree}}}

    def collected(self, *more: str) -> tuple[int, dict]:
        reader = mock.patch.object(collect.wait, "Reader", lambda *_: FakeReader(self.answers))
        with reader, contextlib.redirect_stdout(io.StringIO()):
            code = collect.main([COMMIT, "--out", str(self.out), "--repo", "o/r", *more])
        return code, json.loads(self.out.read_text())

    def test_every_part(self):
        code, found = self.collected()
        inside = found.pop("predicate")
        kind = "https://github.com/clerk-of-works-org/clerk-of-works/commit-statement/v1"
        self.assertEqual({"_type": "https://in-toto.io/Statement/v1", "predicateType": kind,
                          "subject": [{"digest": {"gitCommit": COMMIT}}]}, found)  # fmt: skip
        owner, agent = {"account": "owner-x", "number": 1}, {"account": "agent-y", "number": 2}
        # The review names the newest commit, but the branch held another one at the time.
        yes = {"by": owner, "said": "approved", "commit": OLD, "at": "2026-12-28T09:00:00Z"}
        self.assertRegex(inside.pop("collected_at"), r"\A[0-9-]{10}T[0-9:]{8}Z\Z")
        self.assertEqual({
            "made": "after the merge",
            "pull_request": {"number": 7, "commit": HEAD, "commits": [HEAD]},
            "files": {"merged_tree": "a", "last_commit_tree": "b", "same": False},
            "checks": [],
            "authorised": {"loop": True, "issue_named_by_author": 5, "request": None, "card": None},
            "accounts": {"opened_by": agent, "merged_by": owner,
                         "merged_at": "2026-12-28T10:00:00Z"},
            "reviews": [yes],
            "accepted": {"merged_by": owner, "approved": [yes]},
            "claimed_by_author": {"model": ["some-model-5"], "session": ["s_1"]},
            "not_read": [],
        }, inside)  # fmt: skip
        self.assertEqual(0, code)
        self.assertEqual("afterwards", self.collected("--afterwards")[1]["predicate"]["made"])

    def test_what_was_not_read_is_named_and_its_part_is_empty(self):
        whole = dict(self.answers)
        short = {"total_count": 1, "check_runs": [], "statuses": []}
        for path, part, other in (
            ("pulls/7/commits", "pull_request", None),
            ("pulls/7/commits", "pull_request", []),
            (f"commits/{HEAD}", "files", None),
            (f"commits/{HEAD}/check-runs", "checks", None),
            (f"commits/{HEAD}/check-runs", "checks", short),
            (f"commits/{HEAD}/status", "checks", short),
            ("pulls/7/reviews", "reviews", None),
            ("activity?ref=refs%2Fheads%2Fb", "accepted", None),
            ("activity?ref=refs%2Fheads%2Fb", "accepted", []),
            (f"commits?sha={COMMIT}&path=work/5/card.md", "authorised", None),
        ):
            with self.subTest(path, other=other):
                self.answers = {key: one for key, one in whole.items() if key != path}
                self.answers |= {} if other is None else {path: other}
                code, found = self.collected()
                self.assertEqual((6, None), (code, found["predicate"][part]))
                self.assertTrue(found["predicate"]["not_read"])

    def test_no_pull_request_or_two(self):
        path = f"commits/{COMMIT}/pulls"
        two = [pull(7, COMMIT), pull(8, COMMIT)]
        self.answers[path] = []
        code, found = self.collected()
        self.assertEqual((0, {"made", "collected_at", "not_read"}), (code, {*found["predicate"]}))
        self.answers[path] = two
        code, found = self.collected()
        self.assertEqual((6, None), (code, found["predicate"]["pull_request"]))
        self.assertEqual(1, len(found["predicate"]["not_read"]))

    def test_a_project_with_no_loop(self):
        its = {key: one for key, one in certificate.settings().items() if key != "authorised"}
        with mock.patch.object(certificate, "settings", return_value=its):
            _, found = self.collected()
        self.assertEqual({"loop": False, "issue_named_by_author": None, "request": None,
                          "card": None}, found["predicate"]["authorised"])  # fmt: skip

    def test_only_a_full_id_and_a_repositorys_name(self):
        for words in ([COMMIT[:7]], ["main"], [COMMIT, "--repo", "o"], [COMMIT, "--repo", "o/r/x"]):
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as end:
                collect.main([*words, "--out", str(self.out)])
            self.assertEqual(2, end.exception.code)


if __name__ == "__main__":
    unittest.main()
