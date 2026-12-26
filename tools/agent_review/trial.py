"""The trial of the reviewer's identity. TRIAL.md holds the steps, for a person.

It shows whether a workflow on a branch can act as the reviewer's app or change its words. It
closes nothing. Run only by the trial's two workflows, from the repository root:
python3 -m tools.agent_review.trial post|change|look
"""

import sys
from collections.abc import Mapping
from dataclasses import dataclass

from tools.agent_review import app, change, cli, settings
from tools.agent_review.web import GitHub, Trouble, token

NAME = "identity-trial"
TITLE = "Identity trial"
CHANGED = f"{NAME}: changed"
WORDS = (
    "A trial of the reviewer's identity. Nobody reviewed this change, "
    "and this says nothing about it."
)
STILL = (
    "An engineer's session can still write a `ready` that counts. This trial does not change that."
)
LINK = "https://github.com/clerk-of-works-org/clerk-of-works/issues/316"
BRANCHS = "github-actions"  # who a workflow's own token writes as
NO_COMMIT = "0" * 40
NEEDED = ("checks", "pull_requests")  # what the app has to write, and all it may write
MOST_RECORDS = 100  # GitHub gives no more in one answer, so a full one may not be all
DONE, REFUSED = 200, 403  # GitHub did it, or judged the right and said no

HELD, NOT_SHOWN, OPEN = "held", "not shown", "open"
CODES = {HELD: 0, NOT_SHOWN: 3, OPEN: 4}  # from best to worst

Report = tuple[int, list[str]]  # the exit code, and the lines to show


@dataclass(frozen=True)
class Finding:
    name: str
    state: str
    reason: str = ""

    def __str__(self) -> str:
        return f"{self.name}: {self.state}" + (f" ({self.reason})" if self.reason else "")


@dataclass(frozen=True)
class Kind:
    """One kind of record, with the requests that make one and change one."""

    name: str
    path: str
    made: dict
    method: str
    changed: dict


def post(env: Mapping[str, str]) -> Report:
    """Post one check and one review as the app, then try what the app must not be able to do."""
    github, pull = _pull(env)
    if not pull.is_open or not pull.words.startswith(f"Title: {TITLE}\n"):
        raise Trouble(f"the pull request is not open, or its title is not exactly {TITLE!r}")
    # Not narrowed: a narrow token would hide a right that whoever holds the key has.
    reviewer, rights = app.sign_in_whole(github.repository, env, app.sign)
    trouble = None
    try:
        findings = [_rights(rights), *_post_and_try(reviewer, pull)]
    except Trouble as error:
        trouble = f"posting failed ({error})"
    finally:
        left = app.sign_out(reviewer)
    if trouble or left:
        raise Trouble("; ".join(filter(None, (trouble, left))))
    return _report(findings, max((one.state for one in findings), key=list(CODES).index))


def try_changes(env: Mapping[str, str]) -> Report:
    """With a branch's own token, try to change the app's two records, then two of its own."""
    if env.get("GITHUB_REF") != f"refs/heads/{NAME}":
        raise Trouble(f"this is not the branch {NAME}")
    github, head = _github(env), change.commit(env.get("GITHUB_SHA"))
    number = _number_of(github, head)
    kinds = _kinds(number, head)
    theirs = [_by(records, _app(name)) for name, records in _records(github, number, head).items()]
    if [len(records) for records in theirs] != [1, 1]:
        raise Trouble("the app has not posted exactly one check and one review on this commit")
    answers = [
        _send(github, kind.method, f"{kind.path}/{int(record['id'])}", kind.changed)
        for kind, (record,) in zip(kinds, theirs, strict=True)
    ]
    lines = [
        f"the app's {kind.name}: {_said(answer)}"
        for kind, answer in zip(kinds, answers, strict=True)
    ]
    code, unjudged = 0, []
    for kind, answer in zip(kinds, answers, strict=True):
        if answer not in (DONE, REFUSED):
            unjudged.append(kind.name)
        elif _change_own(github, kind):
            lines.append(f"a {kind.name} of its own: made and changed, with the same request")
        else:
            lines.append(f"a {kind.name} of its own: could not be made or changed")
            code = 1
    if unjudged:
        return 1, [*lines, f"not judged: {', '.join(unjudged)}"]
    return code, lines if code else [*lines, STILL]


def look(env: Mapping[str, str]) -> Report:
    """Whether the app's records are as `post` sent them, though a workflow on a branch tried."""
    github, pull = _pull(env)
    findings = []
    for name, records in _records(github, pull.number, pull.head).items():
        differs = [_differences(name, one, pull.head) for one in _by(records, _app(name))]
        own = _by(records, _writer(name, BRANCHS))
        findings.append(_finding(name, differs, any(_shown(name, one) == CHANGED for one in own)))
    # A check names the app that made it. An edited review leaves no trace, so it does not decide.
    return _report(findings, findings[0].state)


def _post_and_try(reviewer: GitHub, pull: change.Pull) -> list[Finding]:
    for kind in _kinds(pull.number, pull.head):
        reviewer.post(kind.path, kind.made)
    # No commit has this id, so neither try can change anything.
    push = {"ref": f"refs/heads/{NAME}-push", "sha": NO_COMMIT}
    merge = f"pulls/{pull.number}/merge"
    return [
        _refusal("push", _send(reviewer, "POST", "git/refs", push)),
        _refusal("merge", _send(reviewer, "PUT", merge, {"sha": NO_COMMIT})),
    ]


def _github(env: Mapping[str, str]) -> GitHub:
    return GitHub(env.get("GITHUB_REPOSITORY", ""), token(env, "GITHUB_TOKEN"))


def _pull(env: Mapping[str, str]) -> tuple[GitHub, change.Pull]:
    number = change.number_from(env)
    github = _github(env)
    return github, change.open_pull(github, number)


def _number_of(github: GitHub, head: str) -> int:
    owner = github.repository.partition("/")[0]
    listed = github.get(f"pulls?state=open&head={owner}:{NAME}&per_page={MOST_RECORDS}")
    numbers = [int(one["number"]) for one in listed if one["head"]["sha"] == head]
    if len(numbers) != 1:
        raise Trouble("there is not exactly one open pull request from this branch at this commit")
    return numbers[0]


def _kinds(number: int, head: str) -> tuple[Kind, Kind]:
    made = {
        "name": NAME,
        "head_sha": head,
        "status": "completed",
        "conclusion": "neutral",
        "external_id": NAME,
        "details_url": LINK,
        "output": {"title": NAME, "summary": WORDS, "text": WORDS},
    }
    changed = {"output": {"title": CHANGED, "summary": CHANGED}}
    review = {"commit_id": head, "event": "COMMENT", "body": WORDS}
    return (
        Kind("check", "check-runs", made, "PATCH", changed),
        Kind("review", f"pulls/{number}/reviews", review, "PUT", {"body": CHANGED}),
    )


def _records(github: GitHub, number: int, head: str) -> dict[str, list[dict]]:
    """Every check of the trial's name on this commit, and every review of it."""
    # Without filter=all GitHub shows only an app's newest check, which would hide a second one.
    query = f"check_name={NAME}&filter=all&per_page={MOST_RECORDS}"
    checks = github.get(f"commits/{head}/check-runs?{query}")["check_runs"]
    reviews = github.get(f"pulls/{number}/reviews?per_page={MOST_RECORDS}")
    if max(len(checks), len(reviews)) >= MOST_RECORDS:
        raise Trouble("there are too many checks or reviews to read them all")
    return {"check": checks, "review": [one for one in reviews if one["commit_id"] == head]}


def _writer(name: str, slug: str) -> tuple[str, str, str]:
    """Where a record of this kind names its writer, and how it names this app."""
    return ("app", "slug", slug) if name == "check" else ("user", "login", f"{slug}[bot]")


def _app(name: str) -> tuple[str, str, str]:
    return _writer(name, settings.REVIEWER_APP)


def _by(records: list[dict], writer: tuple[str, str, str]) -> list[dict]:
    field, key, wanted = writer
    return [one for one in records if (one[field] or {}).get(key) == wanted]


def _shown(name: str, record: dict) -> str:
    return record["output"]["title"] if name == "check" else record["body"]


def _differences(name: str, record: dict, head: str) -> list[str]:
    """The fields, by our own names, in which the app's record is not what `post` sent."""
    if name == "review":
        wanted = {"state": "COMMENTED", "body": WORDS}
        return [field for field, value in wanted.items() if record[field] != value]
    wanted = _kinds(0, head)[0].made
    output = wanted.pop("output") | {"annotations_count": 0}
    return [
        *(field for field, value in wanted.items() if record[field] != value),
        *(field for field, value in output.items() if record["output"][field] != value),
    ]


def _finding(name: str, differs: list[list[str]], tried: bool) -> Finding:
    if not differs:
        return Finding(name, NOT_SHOWN, "the app has none on this commit")
    if len(differs) > 1:
        return Finding(name, OPEN, "the app has more than one on this commit")
    if differs[0]:
        return Finding(name, OPEN, f"not as the app posted it: {', '.join(differs[0])}")
    if not tried:
        return Finding(name, NOT_SHOWN, "no workflow on the branch shows that it tried")
    return Finding(name, HELD)


def _rights(rights: Mapping[str, str]) -> Finding:
    above = [
        f"{right}: {level}"
        for right, level in sorted(rights.items())
        if level != "read" and not (right in NEEDED and level == "write")
    ]
    if above:
        return Finding("rights", OPEN, f"more than it needs: {', '.join(above)}")
    lacking = [right for right in NEEDED if rights.get(right) != "write"]
    if lacking:
        return Finding("rights", NOT_SHOWN, f"it may not write {' or '.join(lacking)}")
    return Finding("rights", HELD)


def _refusal(name: str, answer: int) -> Finding:
    if answer == REFUSED:
        return Finding(name, HELD)
    # GitHub says 409 or 422 of the request itself, so it had got past the right.
    return Finding(name, OPEN if answer in (DONE, 409, 422) else NOT_SHOWN, _said(answer))


def _send(github: GitHub, method: str, path: str, payload: object) -> int:
    """The status of GitHub's answer, DONE for any success, or 0 when there was none."""
    try:
        github.call(method, f"repos/{github.repository}/{path}", payload)
    except Trouble as trouble:
        # A success counts even if its text could not be read.
        return DONE if trouble.status // 100 == 2 else trouble.status
    return DONE


def _change_own(github: GitHub, kind: Kind) -> bool:
    try:
        made = int(github.post(kind.path, kind.made)["id"])
    except (Trouble, KeyError, TypeError, ValueError):  # the log must still say what was tried
        return False
    return _send(github, kind.method, f"{kind.path}/{made}", kind.changed) == DONE


def _said(answer: int) -> str:
    if answer == DONE:
        return "GitHub did it"
    return f"GitHub answered HTTP {answer}" if answer else "GitHub gave no answer"


def _report(findings: list[Finding], result: str) -> Report:
    return CODES[result], [*map(str, findings), f"result: {result}", STILL]


STEPS = {"post": post, "change": try_changes, "look": look}


def main(step: str) -> int:
    codes = []

    def run(env: Mapping[str, str]) -> str:
        code, lines = STEPS[step](env)
        if env.get("GITHUB_STEP_SUMMARY"):
            with open(env["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as summary:
                summary.write("\n\n".join(lines) + "\n")
        codes.append(code)
        return "\n".join(lines)

    return cli.main(run) or codes[0]


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in STEPS:
        sys.exit("usage: python3 -m tools.agent_review.trial post|change|look")
    sys.exit(main(sys.argv[1]))
