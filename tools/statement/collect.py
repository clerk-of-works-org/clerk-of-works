"""Write down what GitHub shows about one commit on main: who decided what, and what was checked.

It reads GitHub through `gh`, signs nothing and writes one file. What the author of the change says
of it stands in that file as a claim, and nowhere else. The card: work/268/card.md. Run it with:
python3 -m tools.statement.collect <commit> --out <file>
"""

import argparse
import json
import re
import sys
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import quote

from tools.loop import project, story, wait
from tools.loop_guard import rules
from tools.statement import certificate

from clerk_of_works.checks import secrets as known_secrets

ISSUE = re.compile(r"(?<![\w/&])#([1-9][0-9]{0,8})(?![0-9])")
SAID = {"APPROVED": "approved", "CHANGES_REQUESTED": "asked for changes", "COMMENTED": "commented"}
LETTERS = 200  # the most in a word that the author or the branch chose
SAID |= {"DISMISSED": "gave a verdict, since dismissed"}


def person(user: dict | None) -> dict:
    return {"account": story.account(user), "number": user["id"] if user else None}


def at(text: str) -> str:
    return f"{story.moment(text):%Y-%m-%dT%H:%M:%SZ}"


def _copied(text: str) -> bool:
    """Whether someone else's words can stand in a statement, which is shown and kept for good."""
    return text.isprintable() and 0 < len(text) <= LETTERS and not _secret(text)


def _secret(text: str) -> bool:
    """Clerk's own scan, without the marker and the examples that it lets through in code."""
    known = any(pattern.search(text) for _, pattern in known_secrets.PATTERNS)
    unmarked = text.replace(known_secrets.ALLOW_MARKER, " ")
    # Read as a settings file, a value without quotes counts too.
    return known or bool(known_secrets.scan_text(".env", [(1, unmarked)]))


def check_name(text: str) -> str:
    """The branch chose it, so it can hold anything."""
    return text if "@" not in text and _copied(text) else story.NOT_SHOWN


def claim(text: str) -> str:
    """A model or a session, if it has the form of one. A person's name can look like a model."""
    form = re.fullmatch(r"[^\s@?=#%]*[0-9][^\s@?=#%]*", text)
    return text if form and _copied(text) else story.NOT_SHOWN


class Facts:
    """What the records show of one commit. Whatever cannot be read is named in `records`."""

    def __init__(self, records: story.Records, config: rules.Config, its: dict, commit: str):
        self.records, self.its, self.commit = records, its, commit
        self.web = f"{its['host']}/{records.reader.repository}"
        self.story = story.Story(records, config, 0)
        self.story.web = self.web
        self.pull: dict = {}

    def predicate(self, made: str, now: datetime) -> dict:
        found = {"made": made, "collected_at": at(now.isoformat())}
        attempt = self.records.attempt
        # None: no pull request made it. An empty one: that could not be read, so no part can.
        pull = attempt("the pull request", lambda: self.merged_as(self.commit), {})
        if pull is not None:
            self.pull = pull
            for part in (self.pull_request, self.files, self.checks, self.authorised,
                         self.accounts, self.reviews, self.accepted,
                         self.claimed_by_author):  # fmt: skip
                name = part.__name__
                found[name] = attempt(name, part, None) if pull else None
        failed = self.records.failed.items()
        return found | {"not_read": [f"{what} ({why})" for what, why in failed]}

    def merged_as(self, commit: str) -> dict | None:
        """The pull request whose merge into main made this commit. GitHub also gives others for a
        commit, such as one whose branch held it. Those say nothing of it."""
        what = f"the pull requests of commit {commit[:7]}"
        fitting = [
            one
            for one in self.records.every(what, f"commits/{commit}/pulls")
            if one["base"]["ref"] == self.its["branch"]
            and one["merge_commit_sha"] == commit
            and one["merged_at"]
        ]
        if len(fitting) > 1:
            raise self.records.fail(what, "more than one says that it made this commit")
        if not fitting:
            return None
        number = fitting[0]["number"]
        if fitting[0]["html_url"].lower() != f"{self.web}/pull/{number}".lower():
            raise self.records.fail(what, "the one that made it is of another repository")
        return self.story.pull(number)

    def _whole(self, what: str, found: list, count: int) -> list:
        if len(found) < count:
            raise self.records.fail(what, "GitHub gave only part of the list")
        return found

    # --- the parts, each under its own name ---

    def pull_request(self) -> dict:
        number = self.pull["number"]
        what = f"the commits of PR #{number}"
        commits = self.records.every(what, f"pulls/{number}/commits")
        commits = self._whole(what, commits, self.pull["commits"])
        shas = [one["sha"] for one in commits]
        return {"number": number, "commit": self.pull["head"]["sha"], "commits": shas}

    def files(self) -> dict:
        merged, last = (
            self.records.one(f"commit {sha[:7]}", f"commits/{sha}")["commit"]["tree"]["sha"]
            for sha in (self.commit, self.pull["head"]["sha"])
        )
        return {"merged_tree": merged, "last_commit_tree": last, "same": merged == last}

    def checks(self) -> list[dict]:
        found = []
        for run in self._reported("check-runs", "check_runs"):
            ended = run["status"] == "completed"
            app = (run["app"] or {}).get("slug") or "an app without a name"
            result = run["conclusion"] if ended else run["status"]
            found.append(self._check(run["name"], app, result, ended and run["completed_at"]))
        for one in self._reported("status", "statuses"):
            whose = "a commit status"
            found.append(self._check(one["context"], whose, one["state"], one["updated_at"]))
        return found

    def _reported(self, kind: str, key: str) -> list[dict]:
        path = f"commits/{self.pull['head']['sha']}/{kind}"
        what = f"the {key.replace('_', ' ')} of the last commit"
        found = self.records.every(what, path, key)
        # `Records` keeps one answer for each path, so the count is asked for by another.
        count = self.records.one(f"how many {what[4:]}", f"{path}?per_page=1")["total_count"]
        return self._whole(what, found, count)

    def _check(self, name: str, by: str, result: str, ended: str | bool) -> dict:
        late = bool(ended) and story.moment(ended) >= story.moment(self.pull["merged_at"])
        return {"name": check_name(name), "by": by, "result": result,
                "finished_after_the_merge": late}  # fmt: skip

    def authorised(self) -> dict:
        """Who merged the newest request and card. That they belong to this change is a claim."""
        places = self.its.get("authorised")
        found = {"loop": bool(places), "issue_named_by_author": None, "request": None, "card": None}
        first = (self.pull["body"] or "").partition("\n")[0]
        named = set(ISSUE.findall(first))
        if places and len(named) == 1:
            number = found["issue_named_by_author"] = int(named.pop())
            for kind in ("request", "card"):
                found[kind] = self._merger_of(kind, places[kind].format(issue=number))
        return found

    def _merger_of(self, kind: str, path: str) -> dict | None:
        """From main's history up to this commit, without the commit itself: nothing can authorise
        itself, and nothing later authorised it. The history was read, so a 404 is no refusal."""
        # What is named here can be shown later, and which issue it is for is only a claim.
        name = f"the {kind} of the issue claimed by the author"
        place = f"commits?sha={self.commit}&path={quote(path)}"
        history = [one["sha"] for one in self.records.every(f"the history of {name}", place)]
        before = [sha for sha in history if sha != self.commit]
        if not before:
            return None
        # If this commit put the file back, the newest one before it may have taken it away.
        for ref in [self.commit] if before == history else [self.commit, before[0]]:
            what, place = f"{name}, at {ref[:7]}", f"contents/{quote(path)}?ref={ref}"
            if self.records.one(what, place, may_be_absent=True) is None:
                return None
        pull = self.merged_as(before[0])
        if pull is None:
            raise self.records.fail(f"who merged {name}", "no pull request made its commit")
        return {"pull_request": pull["number"], "commit": before[0],
                "merged_by": person(pull["merged_by"])}  # fmt: skip

    def accounts(self) -> dict:
        return {"opened_by": person(self.pull["user"]), "merged_by": person(self.pull["merged_by"]),
                "merged_at": at(self.pull["merged_at"])}  # fmt: skip

    def reviews(self) -> list[dict]:
        number, found = self.pull["number"], []
        end = story.moment(self.pull["merged_at"])
        for one in self.records.every(f"the reviews of PR #{number}", f"pulls/{number}/reviews"):
            if one["state"] == "PENDING" or story.moment(one["submitted_at"]) >= end:
                continue
            commit = self._approved(one) if one["state"] == "APPROVED" else one["commit_id"]
            found.append({"by": person(one["user"]), "said": SAID[one["state"]], "commit": commit,
                          "at": at(one["submitted_at"])})  # fmt: skip
        return sorted(found, key=lambda review: review["at"])

    def _approved(self, review: dict) -> str:
        """The commit that the branch held at the time. GitHub moves the one a review names."""
        approval = story.Verdict(story.APPROVAL, story.moment(review["submitted_at"]), review)
        _, commit = self.story.gates.seen(self.pull, approval)
        if not commit:
            what = f"which commit of PR #{self.pull['number']} was approved"
            raise self.records.fail(what, "no push record says")
        return commit

    def accepted(self) -> dict:
        """Who merged, and the approvals that stood: a person's newest verdict counts. Deleted
        accounts count as one. That can leave out an approval, and never adds one taken back."""
        newest = {one["by"]["account"]: one for one in self.reviews()
                  if one["said"] != SAID["COMMENTED"]}  # fmt: skip
        approved = [one for one in newest.values() if one["said"] == SAID["APPROVED"]]
        return {"merged_by": person(self.pull["merged_by"]), "approved": approved}

    def claimed_by_author(self) -> dict:
        blocks = rules.blocks_in(self.pull["body"] or "", "loop-report")
        return {
            key: list(dict.fromkeys(claim(block[key]) for block in blocks if key in block))
            for key in ("model", "session")
        }


def repository_name(text: str) -> str:
    if not re.fullmatch(r"[\w-]+/[\w.-]+", text, re.ASCII):
        raise ValueError("not owner/name")
    return text


def _now() -> datetime:
    return datetime.now(UTC)


def write(commit: str, made: str, repository: str, out: Path) -> dict[str, str]:
    """Writes the statement, and returns each read that failed, and why."""
    records = story.Records(wait.Reader(repository, _now() + story.LONGEST, _now))
    guard = Path(rules.__file__).with_name("config.toml").read_text(encoding="utf-8")
    facts = Facts(records, rules.load_config(guard), certificate.settings(), commit)
    statement = {
        "_type": certificate.FRAME,
        "subject": [{"digest": {"gitCommit": commit}}],
        "predicateType": certificate.KIND,
        "predicate": facts.predicate(made, _now()),
    }
    out.write_text(json.dumps(statement) + "\n", encoding="utf-8")
    return records.failed


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python3 -m tools.statement.collect",
        description="Write down what GitHub shows about one commit on main. It signs nothing.",
        epilog="Exit codes: 0 everything was read, 6 something was not, and the file names it.",
    )
    parser.add_argument("commit", type=certificate.full_commit, help="the commit's full id")
    parser.add_argument("--out", type=Path, required=True, help="the file to write")
    parser.add_argument("--repo", type=repository_name, help="default: project.toml's")
    parser.add_argument("--afterwards", action="store_true", help="it is for an old commit")
    options = parser.parse_args(arguments)
    made = certificate.MADE_AFTERWARDS if options.afterwards else certificate.MADE_THEN
    try:
        failed = write(options.commit, made, project.repository(options.repo), options.out)
        last = f"written, not signed: {options.out}"
    except project.Missing as error:
        failed, last = {"which repository it is": str(error)}, "nothing is written"
    lines = [f"could not read: {what} ({why})" for what, why in failed.items()]
    sys.stdout.write("\n".join([*lines, last]) + "\n")
    return wait.COULD_NOT_READ if failed else wait.FOUND


if __name__ == "__main__":
    sys.stdout.reconfigure(errors="replace")
    sys.exit(main())
