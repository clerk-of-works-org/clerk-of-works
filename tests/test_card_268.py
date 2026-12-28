"""The card for issue #268 (work/268/card.md), as tests. Each marked test fails today; the marks
come off in the pull request that builds it.

Every command runs as its own process, from a copy of `tools/` as main would hold it. GitHub is a
stand-in `gh` that only reads. Certificates are made up here with OpenSSL, by a made-up authority.
The stand-in for cosign does check them: the authority, the identity, each flag and the signature.

What none shows: a certificate from a real push to main, the real cosign and Sigstore's real keys.
All but the last skip Windows, as those before them do.
"""

import base64
import functools
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import time
import tomllib
import unittest
from datetime import UTC, datetime
from pathlib import Path
from typing import NamedTuple

from tests.helpers import FAKE_GITHUB_TOKEN, quiet_git

until_built = unittest.expectedFailure  # every mark comes off when it is built
posix_only = unittest.skipIf(os.name == "nt", "the stand-ins need a POSIX shell")
ROOT = Path(__file__).resolve().parents[1]
HOST, REPO = "https://github.com", "clerk-of-works-org/clerk-of-works"
WORKFLOW, KEPT_ON = ".github/workflows/commit-statement.yml", "statements"
ISSUER = "https://token.actions.githubusercontent.com"
KIND = f"{HOST}/{REPO}/commit-statement/v1"
SIGNER = f"{HOST}/{REPO}/{WORKFLOW}@refs/heads/main"

# The fixed words on the card. A test reads no others.
EXITS = {"verified": 0, "missing": 3, "invalid": 4, "incomplete": 5}
CLAIMED, NOT_GOOD = "claimed by the author", "nothing of whether the change is good"
OWNER, AGENT = {"login": "owner-x", "id": 4711}, {"login": "agent-y", "id": 4712}
HEAD, PULL, ISSUE = "a" * 40, 77, 55
REQUEST, CARD, LATER = "b" * 40, "c" * 40, "8" * 40
# What is trusted, as the card gives it: cosign's own release, and Sigstore's keys as sorted JSON.
DIGESTS = {
    "linux-x86_64": "51c91de4d1a42872db0067b48518175e8cb08f6c1d53c21bdc8cb1c552f53afe",
    "linux-aarch64": "c84ae4e7cf6e53144927a255cc74f160d737d916332d2e78eec681ec33b90977",
    "darwin-arm64": "b631fe3891235e5359c0564b789b958862b36cb16ef476954caac7e57c150522",
    "windows-amd64": "be12bfd0f59136ea1c044edbca976a15b448a931239c58e020edc90dd6721695",
}
KEYS = "2d3d1c0f3bef09777ec628921a56847ddb6a1660bd832240433d5ea98488203d"


class Said(NamedTuple):
    exit: int
    text: str


# region The stand-ins

GH = """#!{python}
import json, re, sys
from pathlib import Path
from urllib.parse import parse_qs, unquote
here = Path({folder!r})
with (here / "calls").open("a") as calls:
    calls.write(json.dumps(sys.argv[1:]) + "\\n")
world = json.loads((here / "world.json").read_text())
if sys.argv[1] != "api" or len(sys.argv) != 3:
    sys.exit("only reads")
path, _, query = sys.argv[2].partition("?")
path, query = path.removeprefix("repos/" + world["repo"] + "/"), parse_qs(query)
if any(re.search(one, path) for one in world["refused"]):
    sys.exit("gh: HTTP 403")
key = path + "?" + unquote(query["path"][0]) if "path" in query else path
if "path" in query and query.get("sha") != [world["commit"]]:
    key += " now"  # main's newest state, in which there is a later one
if path.startswith("contents/") and query.get("ref") != [world["commit"]]:
    sys.exit("gh: HTTP 404")
if key not in world["answers"]:
    if "path" in query:
        print("[]")
        sys.exit()
    sys.exit("gh: HTTP 404")
answer = world["answers"][key]
if isinstance(answer, list) and query.get("page", ["1"])[0] != "1":
    answer = []
print(json.dumps(answer))
"""

COSIGN = """#!{python}
import base64, json, os, subprocess, sys
from pathlib import Path
here = Path({folder!r})
if (here / "breaks").exists() or any(name.startswith("COSIGN_") for name in os.environ):
    sys.exit(2)
words = sys.argv[1:]
flags = dict(word.removeprefix("--").split("=", 1) for word in words[1:])
with (here / "flags").open("a") as said:
    said.write(json.dumps(flags) + "\\n")
fields = "ref trigger repository sha".split()
known = {{"bundle", "trusted-root", "type", "check-claims", "certificate-oidc-issuer",
          "certificate-identity"}} | {{"certificate-github-workflow-" + one for one in fields}}
if words[0] != "verify-blob-attestation" or not set(flags) <= known:
    sys.exit(3)
json.loads(Path(flags["trusted-root"]).read_text())
bundle = json.loads(Path(flags["bundle"]).read_text())
if set(bundle) != {{"mediaType", "verificationMaterial", "dsseEnvelope"}}:
    sys.exit(3)
kept = {{name: bundle["verificationMaterial"].get(name) for name in
        ("tlogEntries", "timestampVerificationData")}}
if kept != {{"tlogEntries": [{{"logIndex": "1"}}], "timestampVerificationData": {{"x": 1}}}}:
    sys.exit(3)  # the real one needs both, to know when it was signed
der = base64.b64decode(bundle["verificationMaterial"]["certificate"]["rawBytes"])
envelope = bundle["dsseEnvelope"]
body, kind = base64.b64decode(envelope["payload"]), envelope["payloadType"].encode()
work = Path(flags["bundle"]).parent
def openssl(*args, given=None):
    return subprocess.run(["openssl", *args], input=given, capture_output=True, cwd=work)
(work / "c.pem").write_bytes(openssl("x509", "-inform", "DER", given=der).stdout)
chain = openssl("verify", "-ignore_critical", "-CAfile", str(here / "ca.pem"), "c.pem")
(work / "key.pem").write_bytes(openssl("x509", "-in", "c.pem", "-pubkey", "-noout").stdout)
(work / "sig").write_bytes(base64.b64decode(envelope["signatures"][0]["sig"]))
signed = b"DSSEv1 %d %b %d %b" % (len(kind), kind, len(body), body)
right = openssl("dgst", "-sha256", "-verify", "key.pem", "-signature", "sig", given=signed)
name = openssl("x509", "-in", "c.pem", "-noout", "-ext", "subjectAltName").stdout.decode()
same = "URI:" + flags["certificate-identity"] == name.splitlines()[-1].strip()
ok = chain.returncode == 0 and right.returncode == 0 and same
ok = ok and json.loads(body)["predicateType"] == flags["type"]
sys.exit(0 if ok else 1)
"""


def run(*words: object, given: bytes | None = None, **more) -> bytes:
    return subprocess.run([str(word) for word in words], input=given, check=True,
                          capture_output=True, **more).stdout  # fmt: skip


@functools.cache
def authority(name: str) -> Path:
    """A made-up authority, whose keys last as long as this test run."""
    folder = Path(tempfile.mkdtemp(prefix="card-268-"))
    unittest.addModuleCleanup(shutil.rmtree, folder, ignore_errors=True)
    new = ("-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:P-256", "-nodes")
    run("openssl", "req", "-x509", *new, "-keyout", "ca.key", "-out", "ca.pem", "-subj",
        f"/O={name}", "-days", 2, cwd=folder)  # fmt: skip
    run("openssl", "ecparam", "-name", "prime256v1", "-genkey", "-noout", "-out", "leaf.key",
        cwd=folder)  # fmt: skip
    return folder


def certificate(by: str, fields: dict[int, str], identity: str) -> bytes:
    """One with Fulcio's own fields, as GitHub has them filled in."""
    folder = authority(by)
    lines = [f"1.3.6.1.4.1.57264.1.{number}=ASN1:UTF8String:{text}"
             for number, text in fields.items()]  # fmt: skip
    config = ["[req]", "distinguished_name=dn", "[dn]", "[ext]",
              f"subjectAltName=critical,URI:{identity}", *lines]  # fmt: skip
    (folder / "leaf.cnf").write_text("\n".join(config) + "\n")
    return run("openssl", "req", "-x509", "-new", "-key", "leaf.key", "-CA", "ca.pem", "-CAkey",
               "ca.key", "-subj", "/", "-config", "leaf.cnf", "-extensions", "ext", "-days", 1,
               "-outform", "DER", cwd=folder)  # fmt: skip


def signed(text: bytes, commit: str, by: str = "right", **other: str) -> dict:
    """A bundle around this text. `other` changes what the certificate says."""
    said = {"issuer": ISSUER, "signer": SIGNER, "repository": f"{HOST}/{REPO}", "commit": commit,
            "ref": "refs/heads/main", "caller": SIGNER, "trigger": "push"} | other  # fmt: skip
    numbers = {"issuer": 8, "signer": 9, "repository": 12, "commit": 13, "ref": 14, "caller": 18,
               "trigger": 20}  # fmt: skip
    fields = {numbers[name]: value for name, value in said.items() if name in numbers}
    fields[21] = f"{HOST}/{REPO}/actions/runs/1/attempts/1"
    der = certificate(by, fields, said["signer"])
    kind = b"application/vnd.in-toto+json"
    whole = b"DSSEv1 %d %b %d %b" % (len(kind), kind, len(text), text)
    sign = ("openssl", "dgst", "-sha256", "-sign", authority(by) / "leaf.key")
    coded = {name: base64.b64encode(value).decode() for name, value in
             (("der", der), ("text", text), ("sig", run(*sign, given=whole)))}  # fmt: skip
    return {
        "mediaType": "application/vnd.dev.sigstore.bundle.v0.3+json",
        "verificationMaterial": {"certificate": {"rawBytes": coded["der"]},
                                 "tlogEntries": [{"logIndex": "1"}],
                                 "timestampVerificationData": {"x": 1}},
        "dsseEnvelope": {"payload": coded["text"], "payloadType": kind.decode(),
                         "signatures": [{"sig": coded["sig"]}]},
    }  # fmt: skip


# endregion


@posix_only
class CardTests(unittest.TestCase):
    def setUp(self):
        self.folder = Path(tempfile.mkdtemp(prefix="card-268-"))
        self.addCleanup(shutil.rmtree, self.folder, ignore_errors=True)
        shutil.copytree(ROOT / "tools", self.folder / "main" / "tools",
                        ignore=shutil.ignore_patterns("__pycache__"))  # fmt: skip
        (self.folder / "bin").mkdir()
        self.stand_in("bin/gh", GH)
        shutil.copy(authority("right") / "ca.pem", self.folder / "ca.pem")
        self.cosign = self.stand_in("cosign", COSIGN)
        self.checkout = self.folder / "checkout"
        self.checkout.mkdir()
        self.git("init", "-q", "-b", "main")
        quiet_git(self.checkout)
        self.commit = self.committed("A change")
        self.world = self.github(self.commit)

    # --- the world ---

    def stand_in(self, name: str, code: str) -> Path:
        file = self.folder / name
        file.write_text(code.format(python=sys.executable, folder=str(self.folder)))
        file.chmod(0o755)
        return file

    def git(self, *words: str, **env: str) -> str:
        who = {f"GIT_{role}_{what}": "x@example.org" if what == "EMAIL" else "x"
               for role in ("AUTHOR", "COMMITTER") for what in ("NAME", "EMAIL")}  # fmt: skip
        clean = {name: value for name, value in os.environ.items() if not name.startswith("GIT_")}
        return run("git", *words, cwd=self.checkout, env=clean | who | env).decode().strip()

    def committed(self, text: str, days_ago: int = 0) -> str:
        (self.checkout / "file").write_text(text)
        self.git("add", "file")
        at = f"{int(time.time()) - 86400 * days_ago} +0000"
        self.git("commit", "-q", "-m", text, GIT_COMMITTER_DATE=at, GIT_AUTHOR_DATE=at)
        return self.git("rev-parse", "HEAD")

    @staticmethod
    def at(minutes: int) -> str:
        """Minutes after the merge, which was an hour ago."""
        when = datetime.fromtimestamp(time.time() - 3600 + 60 * minutes, UTC)
        return f"{when:%Y-%m-%dT%H:%M:%SZ}"

    def pull(self, number: int, merge: str, by: dict, body: str = "") -> dict:
        repo = {"full_name": REPO}
        return {
            "number": number, "html_url": f"{HOST}/{REPO}/pull/{number}", "body": body,
            "title": "A title", "user": by, "merged_by": OWNER, "merged": True, "commits": 1,
            "merged_at": self.at(0), "merge_commit_sha": merge, "changed_files": 1,
            "state": "closed", "head": {"sha": HEAD, "ref": "a-branch", "repo": repo},
            "base": {"ref": "main", "repo": repo},
        }  # fmt: skip

    def github(self, commit: str) -> dict:
        tree = {"commit": {"tree": {"sha": self.git("rev-parse", f"{commit}^{{tree}}")},
                           "message": "m"}, "files": [], "parents": []}  # fmt: skip
        body = (f"Closes #{ISSUE}\n\n```loop-report\nrole: engineer\nissue: {ISSUE}\n"
                "model: some-model-5\nsession: session_1a2b\n```\n")  # fmt: skip
        pull = self.pull(PULL, commit, AGENT, body)
        review = {"html_url": f"{HOST}/x", "commit_id": HEAD, "body": ""}
        check = {"status": "completed", "head_sha": HEAD, "started_at": self.at(-50)}
        answers = {
            f"commits/{commit}/pulls": [pull], f"pulls/{PULL}": pull,
            f"commits/{commit}": tree | {"sha": commit}, f"commits/{HEAD}": tree | {"sha": HEAD},
            f"commits/{HEAD}/check-runs": {"total_count": 2, "check_runs": [
                check | {"id": 1, "name": "test (3.13)", "app": {"slug": "github-actions", "id": 1},
                         "conclusion": "failure", "completed_at": self.at(-40)},
                check | {"id": 2, "name": "lint-run", "app": {"slug": "github-actions", "id": 1},
                         "conclusion": "success", "completed_at": self.at(30)}]},
            f"commits/{HEAD}/status": {"state": "pending", "statuses": [], "total_count": 0},
            f"pulls/{PULL}/reviews": [
                review | {"id": 1, "user": AGENT, "state": "COMMENTED",
                          "submitted_at": self.at(-30)},
                review | {"id": 2, "user": OWNER, "state": "APPROVED",
                          "submitted_at": self.at(-20)}],
            f"pulls/{PULL}/commits": [{"sha": HEAD, "commit": {"message": "m\n\n"
                "Accountable-Human: Jo Bloggs <jo.bloggs@example.org>"}}],
            f"pulls/{PULL}/files": [{"filename": "file", "status": "modified"}],
            f"issues/{PULL}/timeline": [],
            "activity": [{"timestamp": self.at(-55), "after": HEAD, "before": "0" * 40,
                          "ref": "refs/heads/a-branch", "activity_type": "push"}],
        }  # fmt: skip
        for number, sha, path in ((60, REQUEST, f"work/plans/{ISSUE}.md"),
                                  (61, CARD, f"work/{ISSUE}/card.md")):  # fmt: skip
            its = self.pull(number, sha, AGENT)
            answers |= {f"contents/{path}": {"sha": "f" * 40}, f"commits?{path}": [{"sha": sha}],
                        f"commits/{sha}/pulls": [its],
                        f"pulls/{number}": its, f"commits/{sha}": tree | {"sha": sha}}  # fmt: skip
            answers[f"commits?{path} now"] = [{"sha": LATER}, {"sha": sha}]
        answers[f"commits/{LATER}/pulls"] = [self.pull(62, LATER, AGENT)]
        answers["pulls/62"] = self.pull(62, LATER, AGENT)
        return {"repo": REPO, "commit": commit, "refused": [], "answers": answers}

    # --- the commands ---

    def tool(self, name: str, *words: object) -> Said:
        (self.folder / "world.json").write_text(json.dumps(self.world))
        env = {name: value for name, value in os.environ.items() if not name.startswith("GIT_")}
        env |= {"PATH": f"{self.folder / 'bin'}{os.pathsep}{os.environ['PATH']}",
                "PYTHONPATH": str(ROOT / "src"), "PYTHONDONTWRITEBYTECODE": "1",
                "COSIGN_INSECURE_IGNORE_TLOG": "true"}  # fmt: skip
        command = [sys.executable, "-m", f"tools.statement.{name}", *map(str, words)]
        done = subprocess.run(command, cwd=self.folder / "main", env=env, capture_output=True,
                              text=True, timeout=60)  # fmt: skip
        return Said(done.returncode, done.stdout + done.stderr)

    def collected(self, line: str, *more: str, exit: int = 0, commit: str = "") -> dict:
        out = self.folder / "statement.json"
        out.unlink(missing_ok=True)
        said = self.tool("collect", commit or self.commit, "--out", out, *more)
        self.assertEqual(exit, said.exit, f"card, {line}: `collect`: {said.text[-700:]}")
        self.text = out.read_text(encoding="utf-8")
        return json.loads(self.text)

    def without(self, table: str, new: str = "") -> None:
        """The settings with this table gone, or another in its place."""
        file = self.folder / "main/tools/statement/settings.toml"
        self.assertTrue(file.is_file(), "card, the settings: tools/statement/settings.toml")
        whole = rf"(?ms)^\[{table}\]$.*?(?=^\[|\Z)"
        text, found = re.subn(whole, new, file.read_text())
        self.assertEqual(1, found, f"card, the settings: one table [{table}]")
        file.write_text(text)

    def pin(self, file: Path) -> None:
        """The settings name this file as the one cosign for this computer."""
        here = f"{platform.system()}-{platform.machine()}".lower()
        digest = hashlib.sha256(file.read_bytes()).hexdigest()
        self.without("cosign", f'[cosign]\nversion = "3.1.7"\n{here} = "{digest}"\n')

    def checked(self, line: str, answer: str, bundles: list | None, *more: object,
                commit: str = "") -> str:  # fmt: skip
        """`check` gives this answer, its exit code and nothing else. Returns all it said."""
        self.pin(self.cosign)
        words = [commit or self.commit, "--checkout", self.checkout]
        if bundles is not None:
            file = self.folder / "statement.jsonl"
            file.write_text("".join(json.dumps(one) + "\n" for one in bundles))
            words += ["--statement", file]
        said = self.tool("check", *words, "--cosign", self.cosign, *more)
        self.assertRegex(said.text, rf"\A{answer}: ", f"card, {line}: {said.text[-700:]}")
        self.assertEqual(EXITS[answer], said.exit, f"card, {line}: the exit code")
        return said.text

    def sign(self, statement: dict, **other: str) -> dict:
        return signed(json.dumps(statement).encode(), other.pop("commit", self.commit), **other)

    # --- the card's lines ---

    @until_built
    def test_p1_it_holds_what_github_shows_and_answers_the_five_questions(self):
        found = self.collected("P1")
        self.assertEqual({"gitCommit": self.commit}, found["subject"][0]["digest"], "card, P1")
        self.assertEqual(KIND, found["predicateType"], "card, P1: its kind")
        calls = (self.folder / "calls").read_text().splitlines()
        self.assertTrue(all(json.loads(one)[0] == "api" for one in calls), "card, P1: only reads")
        text = self.checked("P1", "verified", [self.sign(found)])
        self.assertIn(NOT_GOOD, text.splitlines()[0], "card, P1: verified is not good")
        self.assertIn(f"{HOST}/{REPO} ", text.splitlines()[0], "card, P1: whose main signed it")
        merged = r".*owner-x.*#60.*owner-x.*#61"
        for what, words in {
            "who merged both": rf"1\. if it is for #{ISSUE}, as {CLAIMED}:{merged}",
            "which account did what": r"2\. .*agent-y.*owner-x",
            "who claims to have written it": rf"3\. {CLAIMED}: .*some-model-5.*session_1a2b",
            "who reviewed": r"4\. agent-y.*who also opened it.*commented",
            "who accepted, and which commit": rf"5\. .*owner-x.*approved.*owner-x.*{HEAD[:7]}",
            "the files": r"merged files are those of the pull request's last commit: yes",
            "a failed check": r'check named by the branch "test \(3\.13\)".*failure',
            "one that ended too late": r'check named by the branch "lint-run".*after the merge',
        }.items():
            with self.subTest(what):
                self.assertRegex(text, rf"(?m)^{words}", f"card, P1: {what}")
        pushed = self.world["answers"]["activity"]
        pushed.append(pushed[0] | {"timestamp": self.at(-10), "before": "9" * 40})
        pushed[0]["after"] = "9" * 40  # so he approved this one, whatever the review says now
        text = self.checked("P1", "verified", [self.sign(self.collected("P1"))])
        self.assertRegex(text, r"(?m)^5\. .*of 9999999", "card, P1: the commit he approved")
        self.world["answers"][f"commits/{HEAD}"]["commit"] = {"tree": {"sha": "d" * 40}}
        reviews = self.world["answers"][f"pulls/{PULL}/reviews"]
        reviews[1]["submitted_at"] = self.at(5)
        text = self.checked("P1", "verified", [self.sign(self.collected("P1"))])
        self.assertIn("last commit: NO", text, "card, P1: other files were merged")
        self.assertRegex(text, r"(?m)^5\. .*nobody", "card, P1: approved only after the merge")

    @until_built
    def test_p2_a_project_with_no_loop_gets_its_facts_too(self):
        self.without("authorised")
        self.world["answers"][f"pulls/{PULL}"]["body"] = None
        text = self.checked("P2", "verified", [self.sign(self.collected("P2"))])
        self.assertRegex(text, r"(?m)^1\. .*no loop here", "card, P2")
        self.assertRegex(text, r"(?m)^5\. .*owner-x.*approved.*owner-x", "card, P2")

    @until_built
    def test_n1_only_mains_own_workflow_on_a_push_of_this_commit_counts(self):
        good = self.collected("N1")
        tools = self.folder / "main/tools/statement"
        pins = tomllib.loads((tools / "settings.toml").read_text())["cosign"]
        self.assertEqual(DIGESTS | {"version": "3.1.7"}, pins, "card, N1: cosign's own digests")
        keys = json.loads((tools / "trusted_root.json").read_text())
        keys = json.dumps(keys, sort_keys=True, separators=(",", ":")).encode()
        self.assertEqual(KEYS, hashlib.sha256(keys).hexdigest(), "card, N1: Sigstore's own keys")
        self.checked("N1, control", "verified", [self.sign(good)])
        flags = json.loads((self.folder / "flags").read_text().splitlines()[-1])
        asked = {name.removeprefix("certificate-"): text for name, text in flags.items()
                 if name.startswith("certificate-")}  # fmt: skip
        self.assertEqual({"oidc-issuer": ISSUER, "identity": SIGNER, "github-workflow-ref":
                          "refs/heads/main", "github-workflow-trigger": "push",
                          "github-workflow-repository": REPO, "github-workflow-sha": self.commit},
                         asked, "card, N1: what cosign is asked")  # fmt: skip
        for what, other in {
            "another issuer": {"issuer": "https://example.org"},
            "an agent's branch": {"ref": "refs/heads/x", "signer": SIGNER.replace("main", "x"),
                                  "caller": SIGNER.replace("main", "x")},
            "only the ref is a branch": {"ref": "refs/heads/x"},
            "another workflow signed": {"signer": SIGNER.replace("commit-", "other-")},
            "another workflow started it": {"caller": SIGNER.replace("commit-", "other-")},
            "a longer name": {"caller": SIGNER + "x"},
            "another repository": {"repository": f"{HOST}/{REPO}-2"},
            "started by hand": {"trigger": "workflow_dispatch"},
            "another commit": {"commit": HEAD},
        }.items():  # fmt: skip
            with self.subTest(what):
                self.checked(f"N1, {what}", "invalid", [self.sign(good, **other)])
        name = f"{HOST}/{REPO}-2"
        theirs = {one: SIGNER.replace(f"{HOST}/{REPO}", name) for one in ("signer", "caller")}
        theirs = self.sign(good, repository=name, **theirs)
        self.checked("N1, another repository's own workflow", "invalid", [theirs])
        file = self.folder / "statement.jsonl"
        said = self.tool("check", self.commit, "--checkout", self.checkout, "--statement", file,
                         "--cosign", self.cosign, "--repo", f"{REPO}-2")  # fmt: skip
        self.assertEqual(2, said.exit, f"card, N1: nobody chooses whom to trust: {said.text}")
        with self.subTest("somebody else's authority"):
            self.checked("N1, another authority", "invalid", [self.sign(good, by="wrong")])

    @until_built
    def test_n2_a_changed_unsigned_or_moved_statement_is_invalid(self):
        good = self.collected("N2")
        true = self.sign(good)
        changed = json.loads(json.dumps(true))
        text = json.dumps(good).replace("owner-x", "owner-z").encode()
        changed["dsseEnvelope"]["payload"] = base64.b64encode(text).decode()
        for what, one in {"changed": changed, "not signed": good, "no object": [1],
                          "another kind": self.sign(good | {"predicateType": f"{KIND}2"})
                          }.items():  # fmt: skip
            with self.subTest(what):
                self.checked(f"N2, {what}", "invalid", [one])
        newer = self.committed("Another change")
        self.checked("N2, put on another commit", "invalid", [true], commit=newer)
        files = json.loads(json.dumps(good))
        files["predicate"]["files"]["merged_tree"] = self.git("rev-parse", "HEAD^{tree}")
        moved = [self.sign(files, commit=newer)]
        self.checked("N2, its text names another commit", "invalid", moved, commit=newer)
        files = json.loads(json.dumps(good))
        files["predicate"]["files"]["merged_tree"] = "e" * 40
        self.checked("N2, not this commit's files", "invalid", [self.sign(files)])
        self.checked("N2, control: an unknown part is left out", "verified", [true | {"x": 1}])
        text = self.checked("N2, junk beside a true one", "verified", [good, true])
        self.assertRegex(text, r"(?m)^another statement.* invalid", "card, N2: the junk is named")

    @until_built
    def test_n3_a_claim_never_reads_as_a_fact(self):
        found = self.collected("N3")
        inside = dict(found["predicate"])
        claims = json.dumps(inside.pop("claimed_by_author"))
        self.assertIn("some-model-5", claims, "card, N3: the model is there")
        self.assertIn("session_1a2b", claims, "card, N3: the session is there")
        self.assertNotRegex(json.dumps(inside), "some-model-5|session_1a2b", "card, N3: only there")
        text = self.checked("N3", "verified", [self.sign(found)])
        for word in ("some-model-5", "session_1a2b", f"#{ISSUE}"):
            lines = [line for line in text.splitlines() if word in line]
            self.assertTrue(lines, f"card, N3: {word} is shown")
            self.assertTrue(all(CLAIMED in line for line in lines), f"card, N3: {word}: {lines}")

        # A check's name is the branch's own words: never a line of its own.
        forged = "x\n5. accepted by: owner-x"
        checks = self.world["answers"][f"commits/{HEAD}/check-runs"]["check_runs"]
        checks[0]["name"] = forged
        text = self.checked("N3", "verified", [self.sign(self.collected("N3"))])
        lines = [line for line in text.splitlines() if line.startswith("5.")]
        self.assertEqual(1, len(lines), f"card, N3: a check's name made a line: {lines}")
        # The same commit in a pull request into another branch says nothing of main.
        path = f"commits/{self.commit}/pulls"
        other = self.pull(78, self.commit, AGENT) | {"base": {"ref": "x"}, "merged_by": AGENT}
        self.world["answers"] |= {"pulls/78": other}
        self.world["answers"][path].insert(0, other)
        found = self.collected("N3, one into another branch")
        self.assertEqual(PULL, found["predicate"]["pull_request"]["number"], "card, N3: into main")
        for one in (self.world["answers"][path][1], self.world["answers"][f"pulls/{PULL}"]):
            one["merge_commit_sha"] = HEAD
        found = self.collected("N3, a pull request that did not make this commit")
        text = self.checked("N3, it lends no approval", "incomplete", [self.sign(found)])
        self.assertNotIn("owner-x", text, "card, N3: nobody approved this commit")
        for one in (self.world["answers"][path][1], self.world["answers"][f"pulls/{PULL}"]):
            one["merge_commit_sha"] = self.commit
        both = [self.world["answers"][path][1], other | {"base": {"ref": "main"}}]
        self.world["answers"][path] = both
        found = self.collected("N3, two into main", exit=6)
        self.assertIsNone(found["predicate"].get("pull_request"), "card, N3: neither is chosen")

    @until_built
    def test_n4_it_is_never_verified_when_something_was_not_read_or_not_checked(self):
        for path in (r"/check-runs$", r"/reviews$", r"^activity", rf"^commits/{HEAD}$",
                     rf"/{PULL}/commits$", r"/status$", rf"^commits/{CARD}/pulls$"):  # fmt: skip
            with self.subTest(path):
                self.world["refused"] = [path]
                found = self.collected(f"N4, {path}", exit=6)
                self.assertTrue(found["predicate"]["not_read"], f"card, N4: {path} is named")
                text = self.checked(f"N4, {path}", "incomplete", [self.sign(found)])
                self.assertIn("could not be read", text, "card, N4: and shown")
        self.world["refused"] = []
        whole = json.dumps(self.world)
        for what, path, key in (("check runs", f"commits/{HEAD}/check-runs", "total_count"),
                                ("statuses", f"commits/{HEAD}/status", "total_count"),
                                ("its commits", f"pulls/{PULL}", "commits")):  # fmt: skip
            with self.subTest(what, short=True):
                self.world["answers"][path][key] = 9
                self.collected(f"N4, only part of the {what}", exit=6)
                self.world = json.loads(whole)
        self.world["answers"]["activity"] = []
        self.collected("N4, no push record says which commit he approved", exit=6)
        self.world = json.loads(whole)
        good = self.collected("N4")
        true = [self.sign(good)]
        (self.folder / "breaks").touch()
        self.checked("N4, cosign broke off", "incomplete", true)
        (self.folder / "breaks").unlink()
        yes = self.stand_in("yes", "#!{python}\n")
        self.checked("N4, another cosign", "incomplete", true, "--cosign", yes)
        self.checked("N4, no cosign", "incomplete", true, "--cosign", self.folder / "none")
        for name in (
            "pull_request",
            "files",
            "checks",
            "authorised",
            "accounts",
            "reviews",
            "accepted",
            "claimed_by_author",
            "not_read",
        ):
            with self.subTest(name):
                part = {key: value for key, value in good["predicate"].items() if key != name}
                self.checked(f"N4, without {name}", "incomplete",
                             [self.sign(good | {"predicate": part})])  # fmt: skip
        self.world["answers"][f"commits/{self.commit}/pulls"] = []
        found = self.collected("N4, pushed with no pull request")
        self.checked("N4, no pull request", "incomplete", [self.sign(found)])

    @until_built
    def test_n5_made_afterwards_is_said_and_never_verified(self):
        found = self.collected("N5", "--afterwards")
        hand = {"trigger": "workflow_dispatch", "commit": HEAD}
        text = self.checked("N5, by hand", "incomplete", [self.sign(found, **hand)])
        self.assertIn("made afterwards", text.splitlines()[0], "card, N5: it says so")
        self.checked("N5, it hides it", "invalid", [self.sign(self.collected("N5"), **hand)])
        branch = self.sign(found, trigger="workflow_dispatch", ref="refs/heads/x")
        self.checked("N5, a branch", "invalid", [branch])
        old = self.committed("Two days old", days_ago=2)
        self.world = self.github(old)
        again = self.sign(self.collected("N5, run again", commit=old), commit=old)
        text = self.checked("N5, the true run, again", "incomplete", [again], commit=old)
        self.assertIn("made afterwards", text.splitlines()[0], "card, N5: a second run")

        # Two true ones: the earlier counts, wherever it stands.
        self.world = self.github(self.commit)
        first = self.sign(self.collected("N5"))
        time.sleep(1.1)  # a certificate's time has whole seconds
        self.world["answers"][f"pulls/{PULL}/reviews"].pop()
        later = self.sign(self.collected("N5"))
        text = self.checked("N5, two true ones", "verified", [later, first])
        self.assertRegex(text, r"(?m)^5\. .*approved by owner-x", "card, N5: the earlier counts")

    @until_built
    def test_n6_a_missing_one_says_whether_it_was_deleted_or_not_fetched(self):
        text = self.checked("N6, not fetched", "missing", None)
        fetch = f"git fetch origin {KEPT_ON}:refs/remotes/origin/{KEPT_ON}"
        self.assertIn(fetch, text, "card, N6: how to fetch them")
        self.git("switch", "-q", "--orphan", KEPT_ON)
        file = self.checkout / f"{self.commit}.jsonl"
        file.write_text(json.dumps(self.sign(self.collected("N6"))) + "\n")
        self.git("add", file.name)
        self.git("commit", "-q", "-m", "Keep a statement")
        self.checked("N6, control: it is there", "verified", None)
        self.git("rm", "-q", file.name)
        self.git("commit", "-q", "-m", "Delete it")
        gone = self.git("rev-parse", "HEAD")
        self.assertIn(gone, self.checked("N6, deleted", "missing", None), "card, N6: in which")
        for text, answer in ((" \n", "missing"), ("junk\n", "invalid")):
            file.write_text(text)
            self.git("add", file.name)
            self.git("commit", "-q", "-m", "Write over it")
            now = self.git("rev-parse", "HEAD")
            said = self.checked("N6, written over", answer, None)
            self.assertIn(now, said, "card, N6: in which")
        self.assertRegex(said, rf"(?m)^look at an earlier one: .*{now}", "card, N6: what to do")
        # A merge that keeps only a side which never had the file: git's plain log leaves it out.
        self.git("switch", "-q", "--orphan", "side")
        self.git("commit", "-q", "--allow-empty", "-m", "Aside")
        self.git("merge", "-q", "-s", "ours", "--allow-unrelated-histories", KEPT_ON, "-m", "Join")
        self.git("branch", "-f", KEPT_ON, "side")
        now = self.git("rev-parse", "HEAD")
        self.assertIn(now, self.checked("N6, in a merge", "missing", None), "card, N6: in which")
        text = self.checked("N6, never there", "missing", None, commit=HEAD)
        self.assertNotIn(gone, text, "card, N6: nobody deleted that one")

    @until_built
    def test_n7_nobody_is_named_beyond_an_account_and_no_secret_is_copied(self):
        report = "```loop-report\nmodel: {}\nsession: {}\n```\n"
        for model, session in (("jo.bloggs1@example.org", "https://x.org/a?key=1"),
                               (FAKE_GITHUB_TOKEN, FAKE_GITHUB_TOKEN),
                               ("Jo Bloggs 1970", "Jo Bloggs 1970")):  # fmt: skip
            body = f"Closes #{ISSUE}, for Jo Bloggs\n\n" + report.format(model, session)
            answers = self.world["answers"]
            answers[f"pulls/{PULL}"]["body"] = body
            checks = answers[f"commits/{HEAD}/check-runs"]["check_runs"]
            checks[0]["name"], checks[1]["name"] = "jo.bloggs@example.org", FAKE_GITHUB_TOKEN
            self.collected("N7")
            for word in ("Bloggs", "bloggs", "@", FAKE_GITHUB_TOKEN, "key=1", "A title"):
                self.assertNotIn(word, self.text, "card, N7: that was copied")
            self.assertIn("4711", self.text, "card, N7: the account's number is there")

    def test_n8_the_card_starts_a_build_and_nothing_here_signs(self):
        """A control: it passes as soon as the card is there, and goes on passing."""
        card = (ROOT / "work/268/card.md").read_text(encoding="utf-8")
        above, _, below = card.partition("\n## For the engineer\n")
        for line in ("Start: when merged", "Merge: Ryan"):
            self.assertIn(line, above.splitlines())
        self.assertIn("\nfirst-line: Refs #268\n", below)
        for file in (ROOT / ".github/workflows").glob("*.yml"):
            self.assertNotIn("tools.statement", file.read_text(encoding="utf-8"), file.name)


if __name__ == "__main__":
    unittest.main()
