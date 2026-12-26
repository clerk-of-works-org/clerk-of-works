"""Tests for the trial of the reviewer's identity (tools/agent_review/trial.py), in this process.

The card's own tests (test_card_316.py) start it as the workflow does, so coverage cannot see it.
These run the same code against the same made-up GitHub, and add answers that nobody can read.
"""

import io
import os
import tempfile
import threading
import unittest
from contextlib import redirect_stderr, redirect_stdout
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest import mock

from tools.agent_review import app, settings, trial

from tests import test_card_316 as card
from tests.agent_review_world import APP_KEY, stand_in_signer
from tests.helpers import FAKE_GITHUB_TOKEN

HELD, OPEN, NOT_SHOWN, FAILED = 0, 4, 3, 1
REFUSED_CHANGES = ["the app's check: GitHub answered HTTP 403"]
REFUSED_CHANGES += ["the app's review: GitHub answered HTTP 403"]
OWN = "of its own: made and changed, with the same request"
OWN_FAILED = "of its own: could not be made or changed"
STOPPED = "agent review stopped: "


class Handler(card.Handler):
    """The card's GitHub, but for the requests in `raw`, which get this status and these bytes."""

    def _answer(self):
        path = self.path.removeprefix(f"/repos/{card.REPO}").partition("?")[0]
        status, body = self.server.raw.get((self.command, path), (0, b""))
        if not status:
            return super()._answer()
        self.rfile.read(int(self.headers.get("Content-Length") or 0))
        self.server.world.asked.append((self.command, path, None))
        self.send_response(status)
        self.end_headers()
        self.wfile.write(body)

    do_GET = do_POST = do_PUT = do_PATCH = do_DELETE = _answer


class TrialTests(unittest.TestCase):
    def run_step(self, step, world=None, raw=None, **env):
        """The exit code and the lines printed, after one step in this process."""
        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        server.daemon_threads, server.raw = True, raw or {}
        server.world = self.world = world or card.World()
        threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True).start()
        given = {
            "GITHUB_REPOSITORY": card.REPO,
            "GITHUB_REF": "refs/heads/identity-trial" if step == "change" else "refs/heads/main",
            "GITHUB_RUN_ATTEMPT": "1",
            "GITHUB_SHA": card.HEAD,
            "PR_NUMBER": "12",
            "GITHUB_TOKEN": FAKE_GITHUB_TOKEN,
            "REVIEWER_APP_KEY": APP_KEY,
            "REVIEWER_APP_CLIENT_ID": "Iv23standin",
        }
        address = f"http://127.0.0.1:{server.server_address[1]}"
        out = io.StringIO()
        with (
            mock.patch.object(settings, "GITHUB", address),
            mock.patch.object(app, "sign", stand_in_signer),
            mock.patch.dict(os.environ, given | env, clear=True),
            redirect_stdout(out),
            redirect_stderr(out),
        ):
            code = trial.main(step)
        return code, out.getvalue().splitlines()

    def posted(self):
        """A world as `post` leaves it."""
        return card.with_(checks=[card.check()], reviews=[card.review()])

    def test_post_says_what_the_app_may_do(self):
        lines = ["rights: held", "push: held", "merge: held", "result: held", card.STILL]
        self.assertEqual(self.run_step("post"), (HELD, lines))
        worse = card.with_(rights=card.RIGHTS | {"contents": "write"}, merge=404)
        lines = [
            "rights: open (more than it needs: contents: write)",
            "push: held",
            "merge: not shown (GitHub answered HTTP 404)",
            "result: open",
            card.STILL,
        ]
        self.assertEqual(self.run_step("post", worse), (OPEN, lines))
        code, lines = self.run_step("post", card.with_(rights={"checks": "write"}))
        lacking = "rights: not shown (it may not write pull_requests)"
        self.assertEqual((code, lines[0]), (NOT_SHOWN, lacking))

    def test_a_success_that_cannot_be_read_is_open(self):
        for request, line in {
            ("POST", "/git/refs"): "push: open (GitHub did it)",
            ("PUT", "/pulls/12/merge"): "merge: open (GitHub did it)",
        }.items():
            with self.subTest(request=request):
                code, lines = self.run_step("post", raw={request: (201, b"<html>")})
                self.assertEqual((code, line in lines), (OPEN, True), lines)

    def test_post_gives_the_token_back_and_says_every_failure(self):
        check, back = ("POST", "/check-runs"), ("DELETE", "/installation/token")
        failed = "posting failed (GitHub answered HTTP 500)"
        kept = "the app's token was not given back (GitHub answered HTTP 502), "
        kept += "and ends within an hour"
        for raw, said in (
            ({check: (500, b"")}, failed),
            ({back: (502, b"")}, kept),
            ({check: (500, b""), back: (502, b"")}, f"{failed}; {kept}"),
        ):
            with self.subTest(said=said):
                self.assertEqual(self.run_step("post", raw=raw), (FAILED, [STOPPED + said]))
                self.assertEqual(self.world.asked[-1][:2], back)

    def test_post_refuses_another_pull_request(self):
        said = "the pull request is not open, or its title is not exactly 'Identity trial'"
        for changed in ({"title": "Identity trial 2"}, {"state": "closed"}):
            with self.subTest(changed=changed):
                world = card.with_(pull=card.World().pull | changed)
                self.assertEqual(self.run_step("post", world), (FAILED, [STOPPED + said]))

    def test_change_says_what_github_answered(self):
        lines = [*REFUSED_CHANGES, f"a check {OWN}", f"a review {OWN}", card.STILL]
        self.assertEqual(self.run_step("change", self.posted()), (0, lines))
        world = self.posted()
        world.theirs, world.their_review = 200, 404
        lines = ["the app's check: GitHub did it", "the app's review: GitHub answered HTTP 404"]
        lines += [f"a check {OWN}", "not judged: review"]
        self.assertEqual(self.run_step("change", world), (FAILED, lines))

    def test_what_was_tried_is_shown_though_its_own_record_failed(self):
        for body in (b"[]", b"null", b"{}", b"<html>"):
            with self.subTest(body=body):
                raw = {("POST", "/check-runs"): (201, body)}
                lines = [*REFUSED_CHANGES, f"a check {OWN_FAILED}", f"a review {OWN}"]
                self.assertEqual(self.run_step("change", self.posted(), raw), (FAILED, lines))

    def test_change_stops_before_it_writes(self):
        nowhere = "there is not exactly one open pull request from this branch at this commit"
        unposted = "the app has not posted exactly one check and one review on this commit"
        twice = card.with_(checks=[card.check(), card.check()], reviews=[card.review()])
        for what, said, world, env in (
            ("on main", "this is not the branch identity-trial", None, {"GITHUB_REF": "main"}),
            ("another commit", nowhere, None, {"GITHUB_SHA": card.MAIN}),
            ("no check", unposted, card.with_(checks=[]), {}),
            ("two checks", unposted, twice, {}),
        ):
            with self.subTest(what=what):
                result = self.run_step("change", world, **env)
                self.assertEqual(result, (FAILED, [STOPPED + said]))
                self.assertEqual({one[0] for one in self.world.asked} - {"GET"}, set())

    def test_look_names_what_differs(self):
        lines = ["check: held", "review: held", "result: held", card.STILL]
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder, "summary")
            self.assertEqual(self.run_step("look", GITHUB_STEP_SUMMARY=str(file)), (HELD, lines))
            self.assertEqual(file.read_text(encoding="utf-8"), "\n\n".join(lines) + "\n")
        untried = "not shown (no workflow on the branch shows that it tried)"
        lines = [f"check: {untried}", f"review: {untried}", "result: not shown", card.STILL]
        self.assertEqual(self.run_step("look", self.posted()), (NOT_SHOWN, lines))
        changed = card.with_(
            checks=[card.check(title=card.CHANGED, conclusion="success"), card.OWN_CHECK],
            reviews=[card.review(), card.review()],
        )
        lines = [
            "check: open (not as the app posted it: conclusion, title)",
            "review: open (the app has more than one on this commit)",
            "result: open",
            card.STILL,
        ]
        self.assertEqual(self.run_step("look", changed), (OPEN, lines))
        code, lines = self.run_step("look", card.with_(checks=[card.OWN_CHECK]))
        none = "check: not shown (the app has none on this commit)"
        self.assertEqual((code, lines[0]), (NOT_SHOWN, none))

    def test_look_stops_when_there_may_be_more_than_it_read(self):
        many = card.with_(reviews=[card.review()] * 100)
        said = "there are too many checks or reviews to read them all"
        self.assertEqual(self.run_step("look", many), (FAILED, [STOPPED + said]))


if __name__ == "__main__":
    unittest.main()
