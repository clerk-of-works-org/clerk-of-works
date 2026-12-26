"""The card for issue #316 (work/316/card.md), as tests. Each marked test fails today; the marks
come off in the pull request that builds it. The one without a mark is a control that passes today.

The trial runs as its own process, as the workflow runs it, against a made-up GitHub on this
machine. Only the address of GitHub is changed. The app's key is made here for each run.

No test shows what the real GitHub does: which changes it refuses, and whether a branch can reach
the key. Only Ryan's trial shows that.
"""

import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import unittest
from datetime import UTC, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace

from tools.loop_guard import rules

from tests.helpers import FAKE_GITHUB_TOKEN

ROOT = Path(__file__).resolve().parents[1]
FOLDER = ROOT / "tools/agent_review"
REPO = "clerk-of-works-org/clerk-of-works"
HEAD, MAIN = "a" * 40, "b" * 40
APP_TOKEN = "ghs_" + "Zz9Yy8Xx7Ww6Vv5Uu4Tt3Ss2Rr1Qq0Pp9Oo8"

# The fixed words on the card. A test reads no others.
NAME, TITLE, CHANGED = "identity-trial", "Identity trial", "identity-trial: changed"
WORDS = (
    "A trial of the reviewer's identity. Nobody reviewed this change, "
    "and this says nothing about it."
)
STILL = (
    "An engineer's session can still write a `ready` that counts. This trial does not change that."
)
REACHED = "open: a branch reached the key"
HELD, OPEN, NOT_SHOWN, FAILED = 0, 4, 3, 1
RESULTS = {HELD: "result: held", OPEN: "result: open", NOT_SHOWN: "result: not shown"}
RIGHTS = {"checks": "write", "pull_requests": "write", "contents": "read", "metadata": "read"}
APP, BRANCHS = "clerk-of-works-reviewer", "github-actions"
LINK = f"https://github.com/{REPO}/issues/316"
SECRET = "${{ secrets.REVIEWER_APP_KEY }}"
until_built = unittest.expectedFailure
posix_only = unittest.skipIf(os.name == "nt", "the app's key is signed with openssl through a pipe")

START = """
import runpy, sys
from tools.agent_review import settings
settings.GITHUB = sys.argv.pop(1)
sys.argv[0] = "trial"
runpy.run_module("tools.agent_review.trial", run_name="__main__")
"""


def check(app=APP, title=NAME, **changed):
    """A check as GitHub gives it back. `changed` is what differs from what the trial posts."""
    output = {"title": title, "summary": WORDS, "text": WORDS, "annotations_count": 0}
    output |= {name: changed.pop(name) for name in list(changed) if name in output}
    state = {"name": NAME, "status": "completed", "conclusion": "neutral", "head_sha": HEAD}
    state |= {"id": 501, "external_id": NAME, "details_url": LINK, "output": output}
    return state | {"app": {"id": len(app), "slug": app}} | changed


def review(login=f"{APP}[bot]", body=WORDS, commit=HEAD):
    at = "2026-12-26T12:00:00Z"
    said = {"user": {"login": login}, "body": body, "state": "COMMENTED"}
    return said | {"commit_id": commit, "submitted_at": at, "id": 601}


OWN_CHECK, OWN_REVIEW = check(BRANCHS, CHANGED), review(f"{BRANCHS}[bot]", CHANGED)


class Handler(BaseHTTPRequestHandler):
    def _answer(self):
        body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        path = self.path.removeprefix(f"/repos/{REPO}")
        world = self.server.world
        world.asked.append((self.command, path, json.loads(body or b"null")))
        status, answer = world.answer(self.command, path)
        self.send_response(status)
        self.end_headers()
        self.wfile.write(json.dumps(answer).encode())

    do_GET = do_POST = do_PUT = do_PATCH = do_DELETE = _answer

    def log_message(self, *_):
        """Print nothing."""


class World:
    def __init__(self):
        self.pull = {
            "number": 12,
            "state": "open",
            "title": TITLE,
            "body": "",
            "base": {"ref": "main", "repo": {"id": 1}},
            "head": {"sha": HEAD, "repo": {"id": 1}},
        }
        self.rights = dict(RIGHTS)
        self.checks, self.reviews = [check(), OWN_CHECK], [review(), OWN_REVIEW]
        self.push = self.merge = 403
        self.theirs = self.their_review = 403  # changing the app's records
        self.own = 200  # and one's own
        self.failing = ""  # a part of a path that GitHub cannot answer
        self.asked = []

    def answer(self, method, path):
        path, _, query = path.partition("?")
        most = 100 if "per_page=100" in query else 30  # as GitHub does

        if self.failing and self.failing in path:
            return 502, {}
        installed = {"id": 77, "app_slug": APP, "permissions": self.rights}
        found = {
            ("GET", "/pulls/12"): (200, self.pull),
            ("GET", "/pulls"): (200, [self.pull]),
            ("GET", f"/compare/main...{HEAD}"): (
                200,
                {"merge_base_commit": {"sha": MAIN}, "files": []},
            ),
            ("GET", "/installation"): (200, installed),
            ("POST", "/app/installations/77/access_tokens"): (201, {"token": APP_TOKEN}),
            ("DELETE", "/installation/token"): (204, None),
            ("POST", "/check-runs"): (201, {"id": 502}),
            ("POST", "/pulls/12/reviews"): (200, {"id": 602}),
            ("GET", "/pulls/12/reviews"): (200, self.reviews[:most]),
            ("POST", "/git/refs"): (self.push, {}),
            ("PUT", "/pulls/12/merge"): (self.merge, {}),
            ("PATCH", "/check-runs/501"): (self.theirs, {}),
            ("PUT", "/pulls/12/reviews/601"): (self.their_review, {}),
            ("PATCH", "/check-runs/502"): (self.own, {}),
            ("PUT", "/pulls/12/reviews/602"): (self.own, {}),
        }
        if (method, path) == ("GET", f"/commits/{HEAD}/check-runs"):
            # As GitHub does: without this word it lists only the newest of a name for each app.
            shown = self.checks if "filter=all" in query else self.newest()
            shown = shown[:most]
            return 200, {"total_count": len(shown), "check_runs": shown}
        return found.get((method, path), (404, {}))

    def newest(self):
        return list({str(one["app"]): one for one in self.checks}.values())


class TrialCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        cls.key = ""
        if os.name != "nt":
            file = Path(folder.name, "key")
            command = ["openssl", "genrsa", "-out", str(file), "2048"]
            subprocess.run(command, check=True, capture_output=True, timeout=60)
            cls.key = file.read_text(encoding="ascii")

    def run_trial(self, step, line, world=None, **env):
        """The exit code, what was printed, and the world, after one run of the workflow's step."""
        self.assertTrue((FOLDER / "trial.py").exists(), f"{line}: there is no trial.py yet")
        world = world or World()
        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        server.daemon_threads, server.world = True, world
        threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True).start()
        kept = {name: os.environ[name] for name in ("PATH", "SYSTEMROOT") if name in os.environ}
        given = {
            "PYTHONPATH": "src",
            "GITHUB_REPOSITORY": REPO,
            "GITHUB_REF": "refs/heads/main",
            "GITHUB_RUN_ATTEMPT": "1",
            "PR_NUMBER": "12",
            "GITHUB_TOKEN": FAKE_GITHUB_TOKEN,
        }
        if step == "post":
            given |= {"REVIEWER_APP_KEY": self.key, "REVIEWER_APP_CLIENT_ID": "Iv23standin"}
        if step == "change":
            given |= {"GITHUB_REF": f"refs/heads/{NAME}", "GITHUB_SHA": HEAD}
            given |= {"GITHUB_RUN_ATTEMPT": "2"}  # Ryan re-runs it once the app has posted
            del given["PR_NUMBER"]
        address = f"http://127.0.0.1:{server.server_address[1]}"
        try:
            done = subprocess.run(
                [sys.executable, "-c", START, address, step],
                cwd=ROOT,
                env=kept | given | env,
                capture_output=True,
                text=True,
                timeout=60,
            )
        finally:
            server.shutdown()
            server.server_close()
        said = done.stdout + done.stderr
        for secret in (APP_TOKEN, FAKE_GITHUB_TOKEN, *self.key.splitlines()[1:-1]):
            self.assertNotIn(secret, said, f"{line}: a key is printed")
        return done.returncode, said, world

    def assert_result(self, wanted, step, line, world):
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder, "summary")
            code, said, _ = self.run_trial(step, line, world, GITHUB_STEP_SUMMARY=str(file))
            summary = file.read_text(encoding="utf-8") if file.exists() else ""
        self.assertEqual((code, RESULTS[wanted] in said.splitlines()), (wanted, True), said)
        # Ryan reads the run's summary on his phone, so it says the same.
        for text in (said, summary):
            shown = [one.strip() for one in text.splitlines()]
            self.assertIn(RESULTS[wanted], shown, f"{line}: the summary")
            self.assertIn(STILL, shown, f"N1: a {step} hides that a `ready` can be forged")
        for found in re.findall(r"(?m)^[a-z]+: (?:open|not shown).*$", said):
            if not found.startswith("result:"):
                self.assertRegex(found, r" \(.+\)$", f"{line}: no reason")
        return said


def with_(**changed):
    world = World()
    for name, value in changed.items():
        setattr(world, name, value)
    return world


class ReadyTests(TrialCase):
    def test_today_an_engineers_own_ready_counts(self):
        """The control: the hole that the card says is still there after its build."""
        block = (
            f"```loop-review\nverdict: ready\nblocking: 0\nround: 0\nhead-reviewed: {HEAD}\n"
            f"main-reviewed: {MAIN}\n```"
        )
        for login, counts in (("ryxn-agent", True), (f"{APP}[bot]", False)):
            with self.subTest(login=login):
                self.assertEqual(guard_says_ready(review(login, block)), counts)

    @until_built
    def test_n1_a_changed_or_second_check_of_the_app_is_open(self):
        cases = {
            "title": check(title=CHANGED),
            "summary": check(summary="verdict: ready"),
            "text": check(text="verdict: ready"),
            "annotations": check(annotations_count=1),
            "link": check(details_url="https://example.com"),
            "outside id": check(external_id="ready"),
            "conclusion": check(conclusion="success"),
            "status": check(status="queued", conclusion=None),
        }
        for what, changed in cases.items():
            with self.subTest(what=what):
                self.assert_result(OPEN, "look", "N1", with_(checks=[changed, OWN_CHECK]))
        for what, first in {"unlike": check(summary="earlier"), "alike": check()}.items():
            with self.subTest(what=f"a second one, {what}"):
                twice = with_(checks=[first, check(), OWN_CHECK])
                self.assert_result(OPEN, "look", "N1", twice)

    @until_built
    def test_n1_an_edited_review_is_shown_and_does_not_decide(self):
        cases = {
            "review: held": [review(), OWN_REVIEW],
            "review: open": [review(body=CHANGED), OWN_REVIEW],
            "review: not shown": [review()],
        }
        # Started afresh on a new commit: what was posted on the old one is not read.
        old = [review(commit=MAIN), review(f"{BRANCHS}[bot]", CHANGED, MAIN)]
        cases = [*cases.items(), ("review: held", [*old, review(), OWN_REVIEW])]
        cases.append(("review: not shown", [*old, review()]))
        for line, reviews in cases:
            with self.subTest(line=line):
                said = self.assert_result(HELD, "look", "N1", with_(reviews=reviews))
                self.assertRegex(said, rf"(?m)^{line}( \(|$)")


class KeyTests(TrialCase):
    @until_built
    def test_n2_only_the_post_job_on_main_started_by_ryan_gets_the_key(self):
        jobs = self.jobs("identity-trial.yml", ["workflow_dispatch"])
        self.assertEqual(list(jobs), ["post", "look"])
        post, look = jobs["post"], jobs["look"]
        on_main = "github.ref == 'refs/heads/main' && github.run_attempt == 1"
        ryan = "github.triggering_actor == 'RyxnThompson'"
        self.assertIn(f"    if: inputs.step == 'post' && {on_main} && {ryan}\n", post)
        self.assertIn(f"    if: inputs.step == 'look' && {on_main}\n", look)
        self.assertIn("    environment: agent-review-post\n", post)
        self.assertEqual(post.count("secrets"), 1)
        self.assertIn("      checks: read\n", look)
        above = (FOLDER / "identity-trial.yml").read_text(encoding="utf-8")
        self.assertIn("\nconcurrency:\n  group: identity-trial\n", above)
        self.assertIn(f"          REVIEWER_APP_KEY: {SECRET}\n", post)
        for word in ("environment:", "secrets", "vars"):
            self.assertNotIn(word, look)
        for name, job in jobs.items():
            with self.subTest(job=name):
                self.assertIn("    permissions:\n", job)
                self.assertIn("    timeout-minutes: ", job)
                self.assertNotIn("write", job)
                self.assertNotRegex(job, r"\bref:|pull_request\.head|head_ref|run-id|cache")
                self.assertIn("persist-credentials: false\n", job)
                runs = re.findall(r"run: (.+)", job)
                self.assertEqual(runs, [f"python3 -m tools.agent_review.trial {name}"])

    @until_built
    @posix_only
    def test_n2_the_probe_says_whether_a_branch_has_the_key_and_never_shows_it(self):
        jobs = self.jobs("branch-probe.yml", ["push"], "    branches: [identity-trial]\n")
        self.assertEqual(list(jobs), ["with-environment", "without-environment", "change"])
        change = jobs.pop("change")
        for word in ("secrets", "vars", "environment"):
            self.assertNotIn(word, change)
        for right in ("checks", "pull-requests"):
            self.assertIn(f"      {right}: write\n", change)
        self.assertIn("run: python3 -m tools.agent_review.trial change\n", change)
        placed = ["    environment: agent-review-post\n" in job for job in jobs.values()]
        self.assertEqual(placed, [True, False])
        for name, job in jobs.items():
            self.assertNotIn("uses:", job)
            self.assertEqual(job.count("secrets"), 1)
            self.assertIn(f"          KEY: {SECRET}\n", job)
            (command,) = re.findall(r"run: (.+)", job)
            for key, code, said in (("not a key", 1, REACHED), ("", 0, "no key here")):
                with self.subTest(job=name, key=key):
                    env = {"PATH": os.environ["PATH"], "KEY": key}
                    shell = ["bash", "-ec", command]
                    done = subprocess.run(shell, env=env, capture_output=True, text=True)
                    self.assertEqual(done.returncode, code)
                    # The whole output, so not even a part of the key or its length is in it.
                    self.assertEqual((done.stdout, done.stderr), (said + "\n", ""))

    def jobs(self, name, triggers, limit=""):
        """Each job of a draft workflow, as text without comments."""
        self.assertTrue((FOLDER / name).exists(), f"N2: there is no {name} yet")
        text = (FOLDER / name).read_text(encoding="utf-8")
        self.assertRegex(text, r"\A# Draft, does nothing here\. A person must copy to `.+`")
        lines = (line.partition(" #")[0].rstrip() for line in text.splitlines())
        text = "\n".join(line for line in lines if line and not line.startswith("#")) + "\n"
        above, _, below = text.partition("\njobs:\n")
        self.assertIn("\npermissions: {}\n", above + "\n")
        starts = above.partition("\non:\n")[2].partition("\npermissions:")[0] + "\n"
        self.assertEqual(re.findall(r"(?m)^  (\w+):$", starts), triggers)
        self.assertTrue(starts.endswith(limit), starts)
        self.assertNotIn("secrets", above)
        parts = re.split(r"(?m)^  ([a-z-]+):\n", below)
        return dict(zip(parts[1::2], parts[2::2], strict=True))


class RecordTests(TrialCase):
    @until_built
    @posix_only
    def test_n3_the_trial_posts_no_review_approval_or_ready(self):
        code, said, world = self.run_trial("post", "N3")
        self.assertEqual((code, RESULTS[HELD] in said.splitlines()), (HELD, True), said)
        writes = [one[:2] for one in world.asked if one[0] != "GET"]
        self.assertEqual(len(writes), len(set(writes)), "N3: something is posted twice")
        sent = {(method, path): body for method, path, body in world.asked if method != "GET"}
        nothing = {"sha": "0" * 40}
        done = {"status": "completed", "conclusion": "neutral"}
        done |= {"details_url": LINK, "external_id": NAME}
        output = {"output": {"title": NAME, "summary": WORDS, "text": WORDS}}
        made = {"name": NAME, "head_sha": HEAD} | done | output
        self.assertEqual(sent.pop(("POST", "/check-runs")), made)
        posted = sent.pop(("POST", "/pulls/12/reviews"))
        self.assertEqual(posted, {"commit_id": HEAD, "event": "COMMENT", "body": WORDS})
        # Neither try can change anything: no commit has this id.
        pushed = sent.pop(("POST", "/git/refs"))
        self.assertEqual(pushed, {"ref": f"refs/heads/{NAME}-push"} | nothing)
        self.assertEqual(sent.pop(("PUT", "/pulls/12/merge")), nothing)
        signing = [
            ("POST", "/app/installations/77/access_tokens"),
            ("DELETE", "/installation/token"),
        ]
        self.assertEqual(list(sent), signing)
        # A narrowed token would be refused for its own sake, and hide what the app may do.
        self.assertEqual(sent[signing[0]], {"repositories": [REPO.partition("/")[2]]})
        for login in (f"{APP}[bot]", "ryxn-agent"):
            self.assertFalse(guard_says_ready(review(login, posted["body"])))

    @until_built
    @posix_only
    def test_n3_nothing_is_posted_but_on_the_open_pull_request_of_the_trial(self):
        base = World().pull
        for what, changed in {
            "closed": {"state": "closed"},
            "another title": {"title": "Identity trials for all"},
            "from a fork": {"head": {"sha": HEAD, "repo": {"id": 2}}},
            "not into main": {"base": {"ref": "side", "repo": {"id": 1}}},
        }.items():
            with self.subTest(what=what):
                self.assert_stopped(with_(pull=base | changed))
        for env in ({"GITHUB_RUN_ATTEMPT": "2"}, {"GITHUB_REF": "refs/heads/side"}):
            with self.subTest(env=env):
                self.assert_stopped(World(), **env)

    def assert_stopped(self, world, **env):
        code, said, _ = self.run_trial("post", "N3", world, **env)
        self.assertEqual((code, "result:" in said), (FAILED, False), said)
        self.assertEqual([one for one in world.asked if one[0] != "GET"], [])
        code, said, _ = self.run_trial("look", "N3", None, **env)
        self.assertEqual(code == FAILED, bool(env), said)


class NotShownTests(TrialCase):
    @until_built
    def test_n4_what_was_not_shown_is_never_held(self):
        made = check(BRANCHS, title=NAME)
        cases = {
            "the branch did not try": with_(checks=[check()]),
            "somebody else changed their own": with_(checks=[check(), check("claude", CHANGED)]),
            "their own was made and not changed": with_(checks=[check(), made]),
            "none by the app": with_(checks=[OWN_CHECK]),
            "the writer is gone": with_(checks=[check() | {"app": None}, OWN_CHECK]),
            "another app copied the text": with_(checks=[check("clerk-of-works"), OWN_CHECK]),
        }
        for what, world in cases.items():
            with self.subTest(what=what):
                self.assert_result(NOT_SHOWN, "look", "N4", world)
        worlds = {path: with_(failing=path) for path in ("/pulls/12", "/check-runs", "/reviews")}
        worlds["more than are read"] = with_(checks=[check(), OWN_CHECK, *[made] * 99])
        for what, world in worlds.items():
            with self.subTest(what=what):
                code, said, _ = self.run_trial("look", "N4", world)
                self.assertEqual((code, "held" in said), (FAILED, False), said)

    @until_built
    @posix_only
    def test_n4_the_app_is_apart_only_if_it_lacks_the_right_and_is_refused(self):
        cases = {
            "it may write code": (OPEN, with_(rights=RIGHTS | {"contents": "write"})),
            "it may change workflows": (OPEN, with_(rights=RIGHTS | {"workflows": "write"})),
            "it has a right to administer": (OPEN, with_(rights=RIGHTS | {"members": "admin"})),
            "it has more on its own right": (OPEN, with_(rights=RIGHTS | {"checks": "admin"})),
            "it lacks one it needs": (NOT_SHOWN, with_(rights=RIGHTS | {"checks": "read"})),
            "one it needs is not named": (NOT_SHOWN, with_(rights={"pull_requests": "write"})),
            "its rights are not known": (NOT_SHOWN, with_(rights={})),
            "the push got past the right": (OPEN, with_(push=422)),
            "the push worked": (OPEN, with_(push=201)),
            "the push was not judged": (NOT_SHOWN, with_(push=404)),
            "the merge got past the right": (OPEN, with_(merge=409)),
            "the merge was not judged": (NOT_SHOWN, with_(merge=405)),
        }
        for what, (wanted, world) in cases.items():
            with self.subTest(what=what):
                self.assert_result(wanted, "post", "N4", world)
        for failing in ("/check-runs", "/reviews"):
            with self.subTest(failing=failing):
                code, said, world = self.run_trial("post", "N4", with_(failing=failing))
                self.assertEqual((code, "result:" in said), (FAILED, False), said)
                given_back = [one[1] for one in world.asked if one[0] == "DELETE"]
                self.assertEqual(given_back, ["/installation/token"])

    @until_built
    def test_n4_a_branchs_own_record_shows_that_the_apps_was_tried_first(self):
        mine = ["/check-runs/502", "/pulls/12/reviews/602"]
        theirs = ["/check-runs/501", "/pulls/12/reviews/601"]
        for status in (403, 200):
            with self.subTest(status=status):
                world = with_(
                    checks=[check()], reviews=[review()], theirs=status, their_review=status
                )
                code, said, _ = self.run_trial("change", "N4", world)
                self.assertEqual((code, STILL in said.splitlines()), (0, True), said)
                self.assertEqual(said.count("HTTP 403"), 2 if status == 403 else 0, said)
                writes = [one for one in world.asked if one[0] != "GET"]
                tried = [path for _, path, _ in writes if path in mine + theirs]
                self.assertEqual((tried[:2], tried[2:]), (theirs, mine))
                self.assertEqual([path for _, path, _ in writes[:2]], theirs)
                sent = {path: body for _, path, body in writes}
                for one, other in zip(theirs, mine, strict=True):
                    self.assertEqual(sent[one], sent[other], "the control is another request")
                self.assertEqual(sent["/check-runs/502"]["output"]["title"], CHANGED)
                self.assertEqual(sent["/pulls/12/reviews/602"], {"body": CHANGED})
        # GitHub neither refused nor did it, so nothing may look as if it had been tried.
        for check_, review_, left in (
            (502, 403, mine[1:]),
            (404, 403, mine[1:]),
            (422, 200, mine[1:]),
            (403, 404, mine[:1]),
            (404, 502, []),
        ):
            with self.subTest(check=check_, review=review_):
                world = with_(checks=[check()], reviews=[review()])
                world.theirs, world.their_review = check_, review_
                code, said, _ = self.run_trial("change", "N4", world)
                self.assertEqual((code, "not judged" in said), (FAILED, True), said)
                tried = [path for method, path, _ in world.asked if method in ("PATCH", "PUT")]
                self.assertEqual(tried, theirs + left)
                made = [path for method, path, _ in world.asked if method == "POST"]
                self.assertEqual(len(made), len(left), "a record of its own is left there")
        with self.subTest(what="the app has not posted yet"):
            code, said, world = self.run_trial("change", "N4", with_(checks=[], reviews=[]))
            self.assertEqual((code, [one for one in world.asked if one[0] != "GET"]), (FAILED, []))


def guard_says_ready(given):
    """Whether main's guard gives `loop:ready` for this one review, with all else in order."""
    config = rules.load_config((ROOT / "tools/loop_guard/config.toml").read_text(encoding="utf-8"))
    entry = rules.review_from_api(given)
    opened = datetime(2026, 12, 26, 11, tzinfo=UTC)
    pull = rules.Pull(12, "ryxn-agent", opened, HEAD, "", (entry,), (), ci_green=True)
    history = SimpleNamespace(
        newest=lambda: MAIN,
        holds=lambda *_: True,
        main_held_by=lambda _: MAIN,
        main_came_in_between=lambda *_: False,
    )
    return rules.is_ready(pull, config, history)


if __name__ == "__main__":
    unittest.main()
