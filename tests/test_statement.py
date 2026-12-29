"""The parts of tools/statement. What it promises as a whole is in test_card_268.py."""

import base64
import contextlib
import hashlib
import io
import json
import os
import platform
import subprocess
import sys
import tempfile
import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest import mock

from tools.loop import story, wait
from tools.loop_guard import rules
from tools.statement import certificate, check, collect

from tests.helpers import FAKE_GITHUB_TOKEN, quiet_git

posix_only = unittest.skipIf(os.name == "nt", "the stand-in needs a POSIX shell")
COMMIT, HEAD, OLD, OLDER = "1" * 40, "2" * 40, "3" * 40, "4" * 40
WEB = "https://github.com/o/r"
MARKER = collect.known_secrets.ALLOW_MARKER
OWNER, AGENT = {"login": "owner-x", "id": 1}, {"login": "agent-y", "id": 2}
NOW = datetime(2026, 12, 28, 12, 0, tzinfo=UTC)
CONFIG = rules.load_config(Path(rules.__file__).with_name("config.toml").read_text("utf-8"))
# A terminal code, a NUL, a mark that turns the text round, and a word without end.
UNSEEN = ("1\x1b[2J", "1\0", "1\u202e2", "1" * 201)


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

    def test_deleted_accounts_never_add_an_approval(self):
        yes = review(None, "APPROVED", "09:00:00")
        self.assertEqual(["ghost"], self.approvers(yes))
        # Nothing says whether this is the same person. If it is, the approval was taken back.
        self.assertEqual([], self.approvers(yes, review(None, "CHANGES_REQUESTED", "09:10:00")))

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
        with self.assertRaisesRegex(wait.ReadError, "of another repository"):
            self.facts(answers={f"commits/{COMMIT}/pulls": [moved]}).merged_as(COMMIT)

    def test_words_of_the_branch(self):
        for text in ("a@b", "a\nb", "a\n", "", "a\u2028b", *UNSEEN, FAKE_GITHUB_TOKEN):
            with self.subTest(text[:3]):
                self.assertEqual(story.NOT_SHOWN, collect.check_name(text))
        for text in ("password=" + "hunter2-Zx81kQpLw9", f"{FAKE_GITHUB_TOKEN} {MARKER}"):
            self.assertEqual(story.NOT_SHOWN, collect.check_name(text))
        self.assertEqual("1" * 200, collect.check_name("1" * 200))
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
            *UNSEEN,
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


# region Certificates, written byte by byte


def der(kind: int, *inside: bytes) -> bytes:
    body = b"".join(inside)
    size = len(body)
    if size < 0x80:
        return bytes([kind, size]) + body
    long = size.to_bytes((size.bit_length() + 7) // 8)
    return bytes([kind, 0x80 + len(long)]) + long + body


def extension(number: int, text: str, critical: bool = False) -> bytes:
    name = der(0x06, bytes.fromhex("2b0601040183bf3001") + bytes([number]))
    flag = [der(0x01, b"\xff")] if critical else []
    return der(0x30, name, *flag, der(0x04, der(0x0C, text.encode())))


def written(*extensions: bytes, start: bytes = der(0x17, b"261228100000Z")) -> bytes:
    empty = der(0x30)
    times = der(0x30, start, start)
    more = der(0xA3, der(0x30, *extensions))
    body = der(0x30, der(0xA0, der(0x02, b"\x02")), der(0x02, b"\x01"), empty, empty, times, empty,
               empty, more)  # fmt: skip
    return der(0x30, body, empty, der(0x03, b"\0"))


class CertificateTests(unittest.TestCase):
    def test_its_fields_and_its_start(self):
        ten = datetime(2026, 12, 28, 10, 0, tzinfo=UTC)
        long = "x" * 300
        found = certificate.read(written(extension(8, "issuer"), extension(20, long, True)))
        self.assertEqual(certificate.Certificate({8: "issuer", 20: long}, ten), found)
        other = certificate.read(written(start=der(0x18, b"20261228100000Z")))
        self.assertEqual(certificate.Certificate({}, ten), other)

    def test_the_older_and_other_fields_are_left_alone(self):
        bare = der(0x30, der(0x06, bytes.fromhex("2b0601040183bf300101")), der(0x04, b"bare"))
        name = der(0x30, der(0x06, b"\x55\x1d\x11"), der(0x04, b"any"))
        self.assertEqual({}, certificate.read(written(bare, name)).fields)

    def test_anything_unusual_is_an_error(self):
        good = written(extension(8, "issuer"))
        number = der(0x06, bytes.fromhex("2b0601040183bf300108"))
        for what, data in {
            "nothing": b"",
            "cut off": good[:-1],
            "more after it": good + b"\x30\x00",
            "a field twice": written(extension(8, "a"), extension(8, "a")),
            "no value": written(der(0x30, number)),
            "not text": written(der(0x30, number, der(0x04, der(0x13, b"issuer")))),
            "text and more": written(der(0x30, number, der(0x04, der(0x0C, b"a"), b"\x0c\x00"))),
            "not utf-8": written(der(0x30, number, der(0x04, der(0x0C, b"\xff")))),
            "an empty extension": written(der(0x30)),
            "no body": der(0x30),
            "an empty body": der(0x30, der(0x30)),
            "a time of another kind": written(start=der(0x0C, b"261228100000Z")),
            "a long kind": der(0x30, b"\x1f\x00"),
            "a length left open": b"\x30\x80" + good,
        }.items():
            with self.subTest(what), self.assertRaises(ValueError):
                certificate.read(data)

    def test_a_length_is_written_one_way(self):
        with self.assertRaisesRegex(ValueError, "left open"):
            list(certificate._parts(b"\x30\x80\0\0"))
        for what, size in {"long": b"\x81\x02", "in two bytes": b"\x81\x7f", "a zero in front":
                           b"\x82\x00\x80"}.items():  # fmt: skip
            data = b"\x04" + size + b"\0" * 128
            with self.subTest(what), self.assertRaisesRegex(ValueError, "the short way"):
                list(certificate._parts(data))
        self.assertEqual(
            [(4, b"\0" * 128)], list(certificate._parts(b"\x04\x81\x80" + b"\0" * 128))
        )


# endregion


def part(predicate: dict | None = None, **more) -> dict:
    """What a whole statement holds."""
    by = {"account": "owner-x", "number": 1}
    empty = {"pull_request": {}, "files": {"same": True}, "checks": [], "reviews": [],
             "authorised": {"loop": False}, "accounts": {"opened_by": by, "merged_by": by},
             "accepted": {"merged_by": by, "approved": []},
             "claimed_by_author": {"model": [], "session": []}, "not_read": []}  # fmt: skip
    return empty | (predicate or {}) | more


class CheckTests(unittest.TestCase):
    def bundle(self, **more) -> dict:
        coded = base64.b64encode(b"x").decode()
        return {"mediaType": "m", "verificationMaterial": {"certificate": {"rawBytes": coded},
                "tlogEntries": [1], "publicKey": "p"}, "dsseEnvelope": {"payload": coded,
                "payloadType": "t", "signatures": [{"sig": coded,
                "keyid": "k"}]}} | more  # fmt: skip

    def test_cosign_is_handed_only_the_parts_that_were_read(self):
        read = check.Bundle.read(json.dumps(self.bundle(other=1)))
        want = self.bundle()
        del want["verificationMaterial"]["publicKey"]
        del want["dsseEnvelope"]["signatures"][0]["keyid"]
        self.assertEqual(want, json.loads(read.anew()))

    def test_a_line_of_another_shape_is_wrong(self):
        two = self.bundle()
        two["dsseEnvelope"]["signatures"] *= 2
        odd = self.bundle()
        odd["dsseEnvelope"]["payload"] = "eA*=="  # lax reading drops the star
        for line in (json.dumps(two), json.dumps(odd), "{}", "null", "[" * 100_000):
            with self.subTest(line[:9]), self.assertRaises(check.Wrong):
                check.Bundle.read(line)

    def judge(self) -> check.Judge:
        return check.Judge(certificate.settings(), "o/r", COMMIT, mock.Mock(), None)

    def test_a_day_is_the_limit(self):
        day, second = timedelta(hours=24), timedelta(seconds=1)
        late = self.judge()._late
        clocks = timedelta(minutes=5)
        for start in (NOW, NOW + day, NOW - clocks):
            self.assertEqual([], late(certificate.MADE_THEN, start, NOW))
        self.assertIn("made afterwards", late(certificate.MADE_THEN, NOW + day + second, NOW)[0])
        self.assertIn("later date", late(certificate.MADE_THEN, NOW - clocks - second, NOW)[0])
        self.assertIn("made afterwards", late(certificate.MADE_AFTERWARDS, NOW, NOW)[0])
        self.assertIn("does not say when", late(None, NOW, NOW)[0])

    def test_a_fault_in_one_line_is_not_the_end(self):
        with mock.patch.object(check.Bundle, "read", side_effect=RuntimeError("secret words")):
            best, others = self.judge().best("one\n\n two \n")
        self.assertEqual((check.INCOMPLETE, 1), (best.word, len(others)))
        self.assertNotIn("secret words", best.why)

    def test_lines_that_only_cost_time(self):
        judge = self.judge()
        with mock.patch.object(judge, "one", return_value=check.Answer(check.INVALID, "x")) as one:
            judge.best("a\nb\na\n")
        self.assertEqual(2, one.call_count, "the same line is judged once")
        fields = certificate.expected(certificate.settings(), "o/r", COMMIT, "push")
        judge.until = 0
        with self.assertRaisesRegex(check.Trouble, "too many"):
            judge._signed(mock.Mock(), certificate.Certificate(fields, NOW), None)

    def test_what_could_not_be_looked_at_goes_before_what_is_wrong(self):
        judge, wrong = self.judge(), check.Answer(check.INVALID, "x", start=NOW)
        with mock.patch.object(judge, "one", side_effect=[wrong, check.Answer("incomplete", "")]):
            self.assertEqual("incomplete", judge.best("a\nb")[0].word)

    def test_only_one_made_afterwards_is_started_by_hand_and_only_by_hand(self):
        for made, trigger, right in (
            (certificate.MADE_THEN, "push", True),
            (certificate.MADE_THEN, "workflow_dispatch", False),
            (certificate.MADE_AFTERWARDS, "workflow_dispatch", True),
            (certificate.MADE_AFTERWARDS, "push", False),
        ):
            judge = self.judge()
            judge.code = b"cosign"
            fields = certificate.expected(certificate.settings(), "o/r", COMMIT, trigger)
            signer = certificate.Certificate(fields, NOW)
            with (
                self.subTest(made, trigger=trigger),
                mock.patch.object(check, "check_signature") as asked,
                contextlib.nullcontext() if right else self.assertRaises(check.Wrong),
            ):
                judge._signed(mock.Mock(), signer, made)
            self.assertEqual(right, asked.called)

    def test_the_text_is_of_the_right_frame_and_kind(self):
        good = {"_type": certificate.FRAME, "predicateType": certificate.KIND,
                "subject": [{"digest": {"gitCommit": COMMIT}}]}  # fmt: skip
        judge = self.judge()
        judge.checkout.commit.return_value = ("t", NOW)
        whole = part(made=certificate.MADE_THEN, files={"merged_tree": "t", "same": True})
        self.assertEqual("verified", judge._signed_answer(good, whole, NOW).word)
        twice = {"subject": good["subject"] * 2}
        for files in ({"same": True}, {"merged_tree": None}, {}, [], False):
            with self.assertRaisesRegex(check.Trouble, "which files were merged"):
                judge._signed_answer(good, whole | {"files": files}, NOW)
        for other in ({"_type": "x"}, {"predicateType": "x"}, twice, {"subject": []}):
            with self.subTest(other), self.assertRaises(check.Wrong):
                judge._signed_answer(good | other, whole, NOW)

    def test_the_facts_stand_below_whatever_else_is_wrong(self):
        text = json.dumps({"predicate": part(made=certificate.MADE_THEN)}).encode()
        bundle = mock.Mock(payload=text)
        signer = certificate.Certificate({}, NOW)
        for error, word in ((check.Wrong, "invalid"), (check.Trouble, "incomplete")):
            judge = self.judge()
            with (
                mock.patch.object(check.Bundle, "read", return_value=bundle),
                mock.patch.object(certificate, "read", return_value=signer),
                mock.patch.object(judge, "_signed"),
                mock.patch.object(judge, "_signed_answer", side_effect=error("x")),
            ):
                found = judge.one("x")
            self.assertEqual((word, NOW), (found.word, found.start))
            self.assertIn("4. reviewed by: nobody", found.lines)

    def test_a_long_word_hides_nothing_after_it(self):
        long = {"name": "t" * 5000, "by": "ci", "result": "failure",
                "finished_after_the_merge": True}  # fmt: skip
        claims = {"model": ["m1" * 5000], "session": ["s1"]}
        lines = check.facts(part(checks=[long], claimed_by_author=claims))
        self.assertTrue(lines[-1].endswith('", by ci: failure, finished after the merge'))
        self.assertTrue(any(line.endswith("…, session s1") for line in lines))

    def test_gaps(self):
        self.assertEqual([], check._gaps(part()))
        self.assertEqual(1, len(check._gaps(part(checks=None))))
        self.assertEqual(1, len(check._gaps(part(not_read=["x"]))))
        self.assertEqual(["no pull request made this commit"], check._gaps({"not_read": []}))
        self.assertEqual(2, len(check._gaps({"not_read": ["x"]})))

    def test_the_lines_when_nobody_did_it(self):
        lines = check.facts(part())
        for line in (
            "4. reviewed by: nobody",
            f"3. {check.CLAIMED}: model none, session none",
            "5. accepted by: owner-x (account 1) merged it; approved by nobody",
        ):
            self.assertIn(line, lines)
        none = {"loop": True, "issue_named_by_author": None, "request": None, "card": None}
        line = "1. no single issue is claimed by the author: request: none; card: none;"
        self.assertIn(line, check.facts(part(authorised=none)))
        one = none | {"issue_named_by_author": 5}
        line = "1. if it is for #5, as claimed by the author: request: none; card: none;"
        self.assertIn(line, check.facts(part(authorised=one)))
        self.assertEqual(["could not be read: x"], check.facts({"not_read": ["x"]}))

    def test_a_check_cannot_close_its_own_quotes(self):
        forged = {"name": 'x", by me: success', "by": "ci", "result": "failure",
                  "finished_after_the_merge": False}  # fmt: skip
        line = 'check named by the branch "x\', by me: success", by ci: failure'
        self.assertIn(line, check.facts(part(checks=[forged])))

    def test_a_review_by_a_deleted_account(self):
        said = {"by": {"account": "ghost", "number": None}, "said": "commented", "commit": None}
        line = "4. ghost (account unknown): commented, no commit"
        self.assertIn(line, check.facts(part(reviews=[said])))


@posix_only
class CosignTests(unittest.TestCase):
    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.file = self.folder / "cosign"

    def its(self, code: str) -> dict:
        self.file.write_text(f"#!{sys.executable}\nimport os, sys\n{code}\n")
        self.file.chmod(0o755)
        here = f"{platform.system()}-{platform.machine()}".lower()
        digest = hashlib.sha256(self.file.read_bytes()).hexdigest()
        return {"cosign": {"version": "1", here: digest}}

    def ask(self, its: dict, given: Path | None = None) -> None:
        bundle = check.Bundle("m", b"", b"", "t", b"", {})
        check.check_signature(check.pinned(its, given or self.file), bundle, {})

    def test_only_exit_0_is_a_yes(self):
        self.ask(self.its("sys.exit(0)"))
        with self.assertRaises(check.Wrong):
            self.ask(self.its("sys.exit(1)"))
        for code in (2, 3):
            with self.assertRaises(check.Trouble):
                self.ask(self.its(f"sys.exit({code})"))
        with mock.patch.object(check, "LONGEST", 0.2), self.assertRaises(check.Trouble):
            self.ask(self.its("import time; time.sleep(5)"))

    def test_its_flags(self):
        out = self.folder / "said"
        its = self.its(f"open({str(out)!r}, 'w').write('|'.join(sys.argv[1:]))")
        self.ask(its)
        word, bundle, *flags = out.read_text().split("|")
        self.assertEqual("verify-blob-attestation", word)
        self.assertTrue(bundle.startswith("--bundle="))
        self.assertEqual([f"--trusted-root={certificate.HERE / 'trusted_root.json'}",
                          f"--type={certificate.KIND}", "--check-claims=false"], flags)  # fmt: skip

    def test_what_it_can_see(self):
        its = self.its(f"bad = {{'SIGSTORE_X', 'COSIGN_X'}} & {{*os.environ}}\n"
                       f"sys.exit(3 if bad or __file__ == {str(self.file)!r} else 0)")  # fmt: skip
        with mock.patch.dict(os.environ, {"SIGSTORE_X": "1", "COSIGN_X": "1"}):
            self.ask(its)

    def test_one_that_is_not_pinned_never_runs(self):
        its = self.its(f"open({str(self.folder / 'ran')!r}, 'w')")
        with self.assertRaisesRegex(check.Trouble, "not there"):
            self.ask(its, self.folder / "none")
        other = mock.patch.object(platform, "machine", return_value="other")
        with other, self.assertRaisesRegex(check.Trouble, "name no cosign 1 for"):
            self.ask(its)
        self.file.write_text(self.file.read_text() + "\n")
        with self.assertRaisesRegex(check.Trouble, "was not run"):
            self.ask(its)
        self.assertFalse((self.folder / "ran").exists())

    def test_the_one_on_path_is_the_default(self):
        self.its("")
        with mock.patch.dict(os.environ, {"PATH": str(self.folder)}):
            digest = hashlib.sha256(self.file.read_bytes()).hexdigest()
            here = f"{platform.system()}-{platform.machine()}".lower()
            its = {"cosign": {"version": "1", here: digest}}
            self.assertEqual(self.file.read_bytes(), check.pinned(its, None))


class Unread(io.StringIO):
    """An output that nobody reads any more."""

    def write(self, text: str) -> int:
        raise BrokenPipeError


class CheckoutTests(unittest.TestCase):
    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.git("init", "-q", "-b", "statements")
        quiet_git(self.folder)
        self.checkout = check.Checkout(self.folder, "statements")

    def git(self, *words: str, folder: Path | None = None) -> str:
        who = ("-c", "user.name=x", "-c", "user.email=x@example.org")
        clean = {name: value for name, value in os.environ.items() if not name.startswith("GIT_")}
        done = subprocess.run(["git", "-C", str(folder or self.folder), *who, *words], env=clean,
                              check=True, capture_output=True, text=True)  # fmt: skip
        return done.stdout.strip()

    def keep(self, text: str) -> str:
        (self.folder / f"{COMMIT}.jsonl").write_text(text)
        self.git("add", ".")
        self.git("commit", "-q", "-m", "Keep")
        return self.git("rev-parse", "HEAD")

    def test_origins_branch_goes_first(self):
        first = self.keep("one")
        self.keep("two")
        self.assertEqual("two", self.checkout.kept(COMMIT)[0])
        self.git("update-ref", "refs/remotes/origin/statements", first)
        self.assertEqual(("one", [first]), self.checkout.kept(COMMIT)[:2])
        self.git("rm", "-q", f"{COMMIT}.jsonl")
        self.git("commit", "-q", "-m", "Gone")
        gone = self.git("rev-parse", "HEAD")
        self.git("update-ref", "refs/remotes/origin/statements", gone)
        self.git("reset", "-q", "--hard", first)
        text, touched, why = self.checkout.kept(COMMIT)
        self.assertEqual((None, gone), (text, touched[0]))
        self.assertIn(f"deleted in {gone}", why)

    def test_a_folder_in_its_place_is_an_overwrite(self):
        self.keep("one")
        name = f"{COMMIT}.jsonl"
        (self.folder / name).unlink()
        (self.folder / name).mkdir()
        (self.folder / name / "x").write_text("x")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "Over it")
        code, text = self.said()
        self.assertEqual(4, code)
        last = self.git("rev-parse", "HEAD")
        self.assertRegex(text, rf"(?m)^look at an earlier one: 2 commits .* {last}$")

    def test_a_true_one_needs_no_earlier_one(self):
        self.keep("one")
        self.keep("two")
        good = check.Answer(check.VERIFIED, "x")
        with mock.patch.object(check.Judge, "one", return_value=good):
            self.assertEqual((0, f"verified: {COMMIT}: x\n"), self.said())

    def test_a_graft_cuts_nothing_out(self):
        self.keep("one")
        self.git("rm", "-q", f"{COMMIT}.jsonl")
        self.git("commit", "-q", "-m", "Gone")
        self.git("commit", "-q", "--allow-empty", "-m", "More")
        grafts = self.folder / ".git/info/grafts"
        grafts.parent.mkdir(exist_ok=True)
        grafts.write_text(self.git("rev-parse", "HEAD") + "\n")
        self.assertEqual(2, len(self.checkout.kept(COMMIT)[1]))

    def test_a_clone_with_part_of_the_history_says_so(self):
        self.keep("one")
        self.git("rm", "-q", f"{COMMIT}.jsonl")
        self.git("commit", "-q", "-m", "Gone")
        self.git("commit", "-q", "--allow-empty", "-m", "More")
        self.assertNotIn("only part", self.said()[1])
        with tempfile.TemporaryDirectory() as name:
            self.git("clone", "-q", "--depth", "1", self.folder.as_uri(), name)
            cut = check.Checkout(Path(name), "statements")
            self.assertEqual((None, []), cut.kept(COMMIT)[:2])
            code, text = self.said("--checkout", name)
        self.assertEqual(3, code)
        self.assertRegex(text, r"(?m)^this clone holds only part of the history")
        self.assertIn("none is in the part of the history that is here", text)

    def test_a_replaced_commit_does_not_lend_its_files(self):
        one, two = self.keep("one"), self.keep("two")
        tree, _ = self.checkout.commit(one)
        self.git("replace", one, two)
        self.assertEqual(tree, self.checkout.commit(one)[0])

    def said(self, *words: str) -> tuple[int, str]:
        with contextlib.redirect_stdout(io.StringIO()) as said:
            code = check.main([COMMIT, "--checkout", str(self.folder), *words])
        return code, said.getvalue()

    def test_a_failure_of_its_own_is_incomplete(self):
        code, text = self.said("--statement", str(self.folder / "none"))
        self.assertEqual(5, code)
        self.assertIn("cannot be read", text)
        with mock.patch.object(certificate, "settings", side_effect=RuntimeError("words")):
            code, text = self.said()
        self.assertEqual((5, True, False), (code, "RuntimeError" in text, "words" in text))
        with tempfile.TemporaryDirectory() as name:
            code, text = self.said("--checkout", name)
        self.assertEqual(5, code, "no repository there")
        self.assertRegex(text, rf"\Aincomplete: {COMMIT}: git could not read")

    def test_it_asks_no_host_for_a_file_the_clone_lacks(self):
        self.keep("one")
        self.git("config", "uploadpack.allowFilter", "true")
        with tempfile.TemporaryDirectory() as name:
            lacks = ("clone", "-q", "--no-checkout", "--filter=blob:none")
            self.git(*lacks, self.folder.as_uri(), name)
            with self.assertRaises(check.Trouble):
                check.Checkout(Path(name), "statements").kept(COMMIT)
            self.assertEqual("one", self.git("show", f"HEAD:{COMMIT}.jsonl", folder=Path(name)))

    def test_gits_own_names_point_nowhere_else(self):
        first = self.keep("one")
        with mock.patch.dict(os.environ, {"GIT_DIR": str(self.folder / "none")}):
            self.assertEqual([first], self.checkout.kept(COMMIT)[1])

    def test_an_answer_that_nobody_got_does_not_count(self):
        good = check.Answer(check.VERIFIED, "x\ny")
        with mock.patch.object(check, "answer", return_value=good):
            self.assertEqual((0, f"verified: {COMMIT}: x y\n"), self.said())
            for out in (None, Unread()):
                with mock.patch.object(sys, "stdout", out):
                    self.assertEqual(5, check.main([COMMIT]))

    def test_a_commit_that_is_not_there(self):
        self.keep("one")
        with self.assertRaisesRegex(check.Trouble, "does not hold this commit"):
            self.checkout.commit(HEAD)

    def test_only_a_full_id_is_a_commit(self):
        for words in (["1234567"], ["HEAD"], [COMMIT.upper() + "A"]):
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as end:
                check.main(words)
            self.assertEqual(2, end.exception.code)


if __name__ == "__main__":
    unittest.main()
