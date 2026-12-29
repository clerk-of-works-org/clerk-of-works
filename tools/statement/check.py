"""Say whether a signed statement about one commit on main is true, and what it holds.

It asks git and cosign, and never GitHub. There are four answers and no other: `verified`,
`missing`, `invalid` and `incomplete`. Whatever could not be looked at is `incomplete`.
The card says what each means: work/268/card.md. Run it with:
python3 -m tools.statement.check <commit>
"""

import argparse
import base64
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime, timedelta
from pathlib import Path

from tools.loop import project, story
from tools.statement import certificate

VERIFIED, MISSING, INVALID, INCOMPLETE = "verified", "missing", "invalid", "incomplete"
EXITS = {VERIFIED: 0, MISSING: 3, INVALID: 4, INCOMPLETE: 5}
BEST = (VERIFIED, INCOMPLETE, INVALID)
CLAIMED = "claimed by the author"
PARTS = ("pull_request", "files", "checks", "authorised", "accounts", "reviews", "accepted",
         "claimed_by_author")  # fmt: skip
LONGEST = 60  # seconds that git or cosign may take
TOGETHER = 120  # seconds after which no further line of a kept file is judged
SKEW = timedelta(minutes=5)  # by which two clocks may differ
NEVER = datetime.max.replace(tzinfo=UTC)
FIELDS = {
    certificate.ISSUER: "who issued it",
    certificate.SIGNER: "the workflow that signed",
    certificate.REPOSITORY: "the repository",
    certificate.COMMIT: "the commit",
    certificate.REF: "the branch",
    certificate.CALLER: "the workflow that started it",
    certificate.TRIGGER: "what started the run",
}


@dataclass(frozen=True)
class Answer:
    word: str
    why: str
    lines: list[str] = field(default_factory=list)
    start: datetime = NEVER  # of the certificate


class Trouble(Exception):
    """It could not be looked at, so the answer is `incomplete`."""


class Wrong(Exception):
    """It is not a statement that main's own workflow signed for this commit."""


# region The signature


@dataclass(frozen=True)
class Bundle:
    """One line of a kept file, taken apart. Nothing else on the line is looked at or handed on."""

    kind: str
    der: bytes
    payload: bytes
    payload_kind: str
    signature: bytes
    beside: dict  # the log's entries and the times, which only cosign reads

    @classmethod
    def read(cls, line: str) -> "Bundle":
        try:
            whole = json.loads(line)
            material, envelope = whole["verificationMaterial"], whole["dsseEnvelope"]
            (signature,) = envelope["signatures"]
            der, payload, signed = (
                base64.b64decode(text, validate=True)
                for text in (material["certificate"]["rawBytes"], envelope["payload"],
                             signature["sig"])
            )  # fmt: skip
            names = ("tlogEntries", "timestampVerificationData")
            beside = {name: material[name] for name in names if name in material}
            return cls(whole["mediaType"], der, payload, envelope["payloadType"], signed, beside)
        except (LookupError, TypeError, ValueError, RecursionError):
            raise Wrong("it is not a signed statement") from None

    def anew(self) -> str:
        """Written from what was read, so that cosign judges the same certificate and text."""
        der, payload, signature = (
            base64.b64encode(value).decode() for value in (self.der, self.payload, self.signature)
        )
        return json.dumps({
            "mediaType": self.kind,
            "verificationMaterial": {"certificate": {"rawBytes": der}} | self.beside,
            "dsseEnvelope": {"payload": payload, "payloadType": self.payload_kind,
                             "signatures": [{"sig": signature}]},
        })  # fmt: skip


def check_signature(code: bytes, bundle: Bundle, asked: dict[str, str]) -> None:
    """Returns only if cosign, whose own bytes these are, says yes."""
    with tempfile.TemporaryDirectory(prefix="statement-", ignore_cleanup_errors=True) as name:
        folder = Path(name)
        cosign, file = folder / "cosign.exe", folder / "bundle.json"
        cosign.write_bytes(code)
        cosign.chmod(0o700)
        file.write_text(bundle.anew(), encoding="utf-8")
        flags = {"bundle": file, "trusted-root": certificate.HERE / "trusted_root.json",
                 "type": certificate.KIND, "check-claims": "false"} | asked  # fmt: skip
        words = [f"--{flag}={value}" for flag, value in flags.items()]
        clean = {name: value for name, value in os.environ.items()
                 if not name.upper().startswith(("COSIGN_", "SIGSTORE_"))}  # fmt: skip
        try:
            done = subprocess.run([cosign, "verify-blob-attestation", *words], env=clean,
                                  stdin=subprocess.DEVNULL, capture_output=True,
                                  timeout=LONGEST)  # fmt: skip
        except (OSError, subprocess.TimeoutExpired) as error:
            raise Trouble(f"cosign did not finish ({type(error).__name__})") from None
    if done.returncode == 1:
        raise Wrong("cosign refuses its signature")
    if done.returncode:
        raise Trouble(f"cosign broke off with exit code {done.returncode}")


def pinned(its: dict, given: Path | None) -> bytes:
    """The one cosign that the settings name. These very bytes are run, and not the file."""
    here = f"{platform.system()}-{platform.machine()}".lower()
    release = f"cosign {its['cosign']['version']}"
    found = given or shutil.which("cosign")
    if here not in its["cosign"]:
        raise Trouble(f"the settings name no {release} for {here}, so no signature was checked")
    try:
        code = Path(found or "cosign").read_bytes()
    except OSError:
        raise Trouble(f"{release} is not there, so no signature was checked") from None
    if hashlib.sha256(code).hexdigest() != its["cosign"][here]:
        raise Trouble(f"this cosign is not the {release} of the settings, so it was not run")
    return code


# endregion
# region The checkout


class Checkout:
    def __init__(self, folder: Path, kept_on: str):
        self.folder, self.kept_on = folder, kept_on
        self.origins = f"refs/remotes/origin/{kept_on}"

    def git(self, *words: str) -> str:
        # Without the first flag, a ref in the checkout could show another commit in this one's
        # place.
        command = ["git", "--no-replace-objects", "-c", "log.showSignature=false", "-C",
                   str(self.folder), *words]  # fmt: skip
        # Inside a hook, git's own names would point it at another repository.
        clean = {name: value for name, value in os.environ.items() if not name.startswith("GIT_")}
        clean["GIT_GRAFT_FILE"] = os.devnull  # this one could cut a deletion out of the history
        clean["GIT_ALLOW_PROTOCOL"] = "none"  # or a clone without every file asks its host for one
        try:
            done = subprocess.run(command, env=clean, capture_output=True, timeout=LONGEST)
        except (OSError, subprocess.TimeoutExpired):
            raise Trouble("git did not finish") from None
        if done.returncode:
            raise Trouble(f"git could not read the checkout (`git {words[0]}`)")
        return done.stdout.decode("utf-8", "replace")

    def commit(self, commit: str) -> tuple[str, datetime]:
        """Its tree, and when it was made."""
        try:
            tree, at = self.git("log", "-1", "--format=%T %ct", commit, "--").split()
        except Trouble:
            raise Trouble("the checkout does not hold this commit") from None
        return tree, datetime.fromtimestamp(int(at), UTC)

    def kept(self, commit: str) -> tuple[str | None, list[str], str]:
        """What is kept for the commit, or None, the commits that touched it, newest first, and
        what to say if it is missing. Origin's branch goes first: what was deleted there is not
        there, whatever an older branch beside it still holds."""
        name = f"{commit}.jsonl"
        fetch = f"to fetch them: git fetch origin {self.kept_on}:{self.origins}"
        places = (self.origins, f"refs/heads/{self.kept_on}")
        there = self.git("for-each-ref", "--format=%(refname)", *places).split()
        ref = next((place for place in places if place in there), None)
        if ref is None:
            return None, [], f"there is no branch `{self.kept_on}` here; {fetch}"
        # `-m` with the full history: a merge can take a file away too.
        log = self.git("log", "--full-history", "-m", "--no-patch", "--format=%H", ref, "--",
                       f":(top){name}").split()  # fmt: skip
        touched = list(dict.fromkeys(log))
        is_there = self.git("ls-tree", "--full-tree", ref, "--", name)
        text = "a folder, or something else that is no file" if is_there else None
        if is_there.split()[1:2] == ["blob"]:
            text = self.git("cat-file", "blob", f"{ref}:{name}")
        if touched:
            how = "is empty since" if is_there else "was deleted in"
            return text, touched, f"the one that was kept {how} {touched[0]}"
        none = (
            "none is in the part of the history that is here" if self.is_cut() else "none was kept"
        )
        return text, touched, f"{none}, on {ref}; {fetch}"

    def is_cut(self) -> bool:
        return self.git("rev-parse", "--is-shallow-repository").strip() != "false"


# endregion
# region The answer


class Judge:
    """Judges each statement about one commit."""

    def __init__(self, its: dict, repository: str, commit: str, checkout: Checkout,
                 cosign: Path | None):  # fmt: skip
        self.its, self.repository, self.commit = its, repository, commit
        self.checkout, self.cosign = checkout, cosign
        self.code = b""  # cosign itself, read once
        self.until = time.monotonic() + TOGETHER

    def best(self, text: str) -> tuple[Answer, list[Answer]]:
        """The best answer and the others. Anyone who can push could add a line, so one that is
        not true spoils nothing. Of equals, the earliest saw the least of what came later."""
        lines = dict.fromkeys(line for line in text.split("\n") if line.strip())
        found = [self.one(line) for line in lines]
        found.sort(key=lambda one: (BEST.index(one.word), one.start))
        return found[0], found[1:]

    def one(self, line: str) -> Answer:
        start, lines = NEVER, []
        try:
            bundle = Bundle.read(line)
            try:
                signer = certificate.read(bundle.der)
                statement = json.loads(bundle.payload)
                predicate = statement["predicate"]
                made = predicate.get("made")
            except (LookupError, TypeError, ValueError, AttributeError, RecursionError):
                raise Wrong("its certificate or its text cannot be read") from None
            start = signer.start
            self._signed(bundle, signer, made)
            lines = facts(predicate)
            return replace(self._signed_answer(statement, predicate, start), lines=lines)
        except Wrong as error:
            return Answer(INVALID, str(error), lines, start)
        except Trouble as error:
            return Answer(INCOMPLETE, str(error), lines, start)
        except Exception as error:  # a fault here must not hide a true one beside it
            return Answer(INCOMPLETE, f"it could not be judged ({type(error).__name__})")

    def _signed(self, bundle: Bundle, signer: certificate.Certificate, made: object) -> None:
        """The certificate says who signed, never the statement. Only one that says itself that it
        was made afterwards may have been started by hand, and from a later commit."""
        by_hand = made == certificate.MADE_AFTERWARDS
        commit = signer.fields.get(certificate.COMMIT, "") if by_hand else self.commit
        trigger = "workflow_dispatch" if by_hand else "push"
        wanted = certificate.expected(self.its, self.repository, commit, trigger)
        wrong = [FIELDS[one] for one, text in wanted.items() if signer.fields.get(one) != text]
        if wrong:
            raise Wrong(f"its certificate is for something else: {', '.join(wrong)}")
        if time.monotonic() > self.until:
            raise Trouble("there were too many others to check, so it was not looked at")
        self.code = self.code or pinned(self.its, self.cosign)
        check_signature(self.code, bundle, {
            "certificate-oidc-issuer": wanted[certificate.ISSUER],
            "certificate-identity": wanted[certificate.SIGNER],
            "certificate-github-workflow-ref": wanted[certificate.REF],
            "certificate-github-workflow-trigger": trigger,
            "certificate-github-workflow-repository": self.repository,
            "certificate-github-workflow-sha": commit,
        })  # fmt: skip

    def _signed_answer(self, statement: dict, predicate: dict, start: datetime) -> Answer:
        subject = [one["digest"] for one in statement["subject"]]
        kinds = statement["_type"], statement["predicateType"]
        if kinds != (certificate.FRAME, certificate.KIND):
            raise Wrong("it is a statement of another kind")
        if subject != [{"gitCommit": self.commit}]:
            raise Wrong("it is about another commit")
        tree, committed = self.checkout.commit(self.commit)
        files = predicate.get("files")
        if files is not None:  # if it is, that is one of the gaps below
            if not isinstance(files, dict) or not files.get("merged_tree"):
                raise Trouble("it does not say which files were merged")
            if files["merged_tree"] != tree:
                raise Wrong("its files are not those of this commit")
        reasons = self._late(predicate.get("made"), start, committed) + _gaps(predicate)
        if reasons:
            return Answer(INCOMPLETE, "; ".join(reasons), start=start)
        ours = f"{self.its['host']}/{self.repository}"
        why = (f"signed for {ours} by its own workflow on {self.its['branch']}, which says "
               "nothing of whether the change is good")  # fmt: skip
        return Answer(VERIFIED, why, start=start)

    def _late(self, made: object, start: datetime, committed: datetime) -> list[str]:
        """The true run can be started again days later, with every field the same but the time."""
        if made == certificate.MADE_AFTERWARDS:
            return ["made afterwards, as it says itself"]
        if made != certificate.MADE_THEN:
            return ["it does not say when it was made"]
        late = timedelta(hours=self.its["late_hours"])
        if start - committed > late:
            return [f"made afterwards, at {story.shown(start)}"]
        if committed - start > SKEW:
            return ["the commit gives itself a later date than the certificate has"]
        return []


def _gaps(predicate: dict) -> list[str]:
    if "pull_request" not in predicate and predicate.get("not_read") == []:
        return ["no pull request made this commit"]
    gaps = [part for part in PARTS if predicate.get(part) is None]
    reasons = [f"it does not hold: {', '.join(gaps)}"] if gaps else []
    if predicate.get("not_read") != []:
        reasons.append("not everything could be read when it was made")
    return reasons


# endregion
# region What it holds


def copied(text: str) -> str:
    """Someone else's words. They are cut here, so that a long one hides nothing after it."""
    return story.plain(text, 200)


def who(person: dict) -> str:
    return f"{person['account']} (account {person['number'] or 'unknown'})"


def facts(predicate: dict) -> list[str]:
    """One line for each fact. A part that is not there has none."""
    lines = []
    for part, tell in {
        "authorised": _authorised,
        "accounts": _accounts,
        "claimed_by_author": _claimed,
        "reviews": lambda reviews: _reviews(reviews, predicate.get("accounts")),
        "accepted": _accepted,
        "files": _files,
        "checks": _checks,
    }.items():
        if predicate.get(part) is not None:
            lines += tell(predicate[part])
    return lines + [f"could not be read: {what}" for what in predicate.get("not_read") or []]


def _authorised(found: dict) -> list[str]:
    if not found["loop"]:
        return ["1. authorised by: no loop here"]
    number = found["issue_named_by_author"]
    if number is None:
        return [f"1. no single issue is {CLAIMED}: request: none; card: none;"]
    merged = {}
    for kind in ("request", "card"):
        one = found[kind]
        merged[kind] = f"{who(one['merged_by'])} merged #{one['pull_request']}" if one else "none"
    return [f"1. if it is for #{number}, as {CLAIMED}: request: {merged['request']}; "
            f"card: {merged['card']};"]  # fmt: skip


def _accounts(found: dict) -> list[str]:
    return [f"2. opened by {who(found['opened_by'])}, merged by {who(found['merged_by'])}"]


def _claimed(found: dict) -> list[str]:
    model, session = (
        " and ".join(map(copied, found[key])) or "none" for key in ("model", "session")
    )
    return [f"3. {CLAIMED}: model {model}, session {session}"]


def _reviews(found: list[dict], accounts: dict | None) -> list[str]:
    opener = accounts and accounts["opened_by"]
    lines = []
    for one in found:
        own = ", who also opened it" if one["by"] == opener else ""
        lines.append(f"4. {who(one['by'])}{own}: {one['said']}, {one['commit'] or 'no commit'}")
    return lines or ["4. reviewed by: nobody"]


def _accepted(found: dict) -> list[str]:
    approved = [f"{who(one['by'])} of {one['commit'][:7]}" for one in found["approved"]]
    by = ", ".join(approved) or "nobody"
    return [f"5. accepted by: {who(found['merged_by'])} merged it; approved by {by}"]


def _files(found: dict) -> list[str]:
    same = "yes" if found["same"] else "NO"
    return [f"merged files are those of the pull request's last commit: {same}"]


def _checks(found: list[dict]) -> list[str]:
    lines = []
    for one in found:
        name = copied(one["name"]).replace('"', "'")  # so that it cannot close its own quotes
        late = ", finished after the merge" if one["finished_after_the_merge"] else ""
        lines.append(f'check named by the branch "{name}", by {one["by"]}: {one["result"]}{late}')
    return lines


# endregion


def answer(options: argparse.Namespace) -> Answer:
    its, commit = certificate.settings(), options.commit
    checkout = Checkout(options.checkout, its["kept_on"])
    touched: list[str] = []
    if options.statement:
        try:
            text = options.statement.read_text(encoding="utf-8", errors="replace")
        except OSError:
            raise Trouble("the file with the statement cannot be read") from None
        why = "the file with the statement is empty"
    else:
        text, touched, why = checkout.kept(commit)
    if text and text.strip():
        judge = Judge(its, project.repository(), commit, checkout, options.cosign)
        best, others = judge.best(text)
    else:
        best, others = Answer(MISSING, why), []
    lines = best.lines + [f"another statement is {one.word}: {one.why}" for one in others]
    if best.word != VERIFIED and len(touched) > 1:
        lines.append(f"look at an earlier one: {len(touched)} commits touched it, the newest is "
                     f"{touched[0]}")  # fmt: skip
    if best.word != VERIFIED and not options.statement and checkout.is_cut():
        lines.append("this clone holds only part of the history, so one may have been deleted or "
                     "written over unseen: git fetch --unshallow")  # fmt: skip
    return Answer(best.word, best.why, lines)


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python3 -m tools.statement.check",
        description="Say whether a signed statement about a commit on main is true. Asks no host.",
        epilog="Exit codes: 0 verified, 3 missing, 4 invalid, 5 incomplete.",
        allow_abbrev=False,
    )
    parser.add_argument("commit", type=certificate.full_commit, help="the commit's full id")
    parser.add_argument("--checkout", type=Path, default=Path(), help="default: this folder")
    parser.add_argument("--statement", type=Path, help="default: the one that is kept")
    parser.add_argument("--cosign", type=Path, help="default: the one on PATH")
    options = parser.parse_args(arguments)
    try:
        found = answer(options)
    except (Trouble, project.Missing) as error:
        found = Answer(INCOMPLETE, str(error))
    except Exception as error:  # never a traceback: its exit code would be none of the four
        found = Answer(INCOMPLETE, f"it could not be checked ({type(error).__name__})")
    lines = [f"{found.word}: {options.commit}: {found.why}", *found.lines]
    try:
        sys.stdout.write("\n".join(story.plain(line, len(line)) for line in lines) + "\n")
        sys.stdout.flush()
    except (OSError, AttributeError):  # nobody was told, so it does not count as an answer
        sys.stdout = None
        return EXITS[INCOMPLETE]
    return EXITS[found.word]


if __name__ == "__main__":
    if sys.stdout:  # none if it was closed
        sys.stdout.reconfigure(errors="replace")
    sys.exit(main())
