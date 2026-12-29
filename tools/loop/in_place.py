"""A card that is approved, and then built, in one pull request.

Its owner's approval is the yes, and it is of one version. Which one is asked of GitHub's own
records here, for start.py, start_watch.py and story.py alike, and never of a label or a text that
an agent can write. The card says what must never happen: work/527/card.md.
"""

import re
import tomllib
from dataclasses import dataclass
from datetime import UTC, datetime
from functools import cached_property
from typing import ClassVar

from tools.loop import project, story, wait
from tools.loop.ask import Desk, when
from tools.loop.start import START_LINE, UNAPPROVED, Card, record_in, start_and_merge
from tools.loop_guard import roles, rules

HERE = "Start: when approved"
NOT_OPEN, LEAVES_OPEN = "its pull request is not open", "its build leaves the issue open"
NOT_COMPARED, CHECKER = "main-check does not compare it", "tools/main_check/config.toml"
MOST_FILES = 300  # that GitHub names when it compares two commits
CLOSING = "Closes|Fixes|Resolves"
FIRST = re.compile(rf"(?:Refs|{CLOSING}) #([1-9][0-9]{{0,8}})(?![0-9])")


class Crossed(wait.ReadError):
    """The push log and the approval name two commits, so nothing shows what was approved."""

    def __init__(self, commit: str, at: datetime):
        super().__init__(f"the push log and the approval of {commit[:7]} name different commits")
        self.commit, self.at = commit, at


def issue_of(pull: dict) -> int:
    """The issue that the first line of the description names, before a build began or since."""
    found = FIRST.match(pull["body"] or "")
    return int(found[1]) if found else 0


def says_here(text: str) -> bool:
    """Whether a card means to start in this way, however the line is written. A card that says so
    in the wrong form is of this kind too: it is refused with that reason, and its owner is told."""
    return any(line.lower() == "when approved" for line in START_LINE.findall(text))


def is_new_kind(block: rules.Fields) -> bool:
    """Whether a start record is of a card that was approved in its pull request, not merged."""
    return bool(block.get("approved")) and block["approved"] == block.get("merge")


def card_at(records: story.Records, pull: dict, issue: int) -> str:
    """The issue's card in the newest commit of a pull request, or nothing."""
    path, head = f"work/{issue}/card.md", pull["head"]["sha"]
    what = f"the card in PR #{pull['number']}"
    file = records.one(what, f"contents/{path}?ref={head}", may_be_absent=True)
    if file is None:
        return ""
    return story.text_in(records, what, file)


def is_in_place(records: story.Records, pull: dict) -> bool:
    issue = issue_of(pull)
    return bool(issue) and says_here(card_at(records, pull, issue))


def card_of(desk: Desk, number: int) -> Card:
    """The pull request as the kind of card that it is."""
    project.owner_name()  # first, so that nothing is read without it
    pull = desk.records.one(f"PR #{number}", f"pulls/{number}")
    if not pull["merged"] and is_in_place(desk.records, pull):
        return InPlace(desk, number)
    return Card(desk, number)


def is_the_cards(path: str, issue: int) -> bool:
    return path.startswith(f"work/{issue}/") or path == f"tests/test_card_{issue}.py"


def holds_more(files: list[dict], issue: int) -> bool:
    """Whether a pull request's files are more than the card's own."""
    names = {file[key] for file in files for key in ("filename", "previous_filename")
             if file.get(key)}  # fmt: skip
    return not all(is_the_cards(name, issue) for name in names)


# --- which version was approved ------------------------------------------------------------------


@dataclass(frozen=True)
class Approved:
    """The version that counts: its first commit, and the first and newest yes to its files."""

    commit: str
    first: datetime
    newest: datetime
    review: dict  # the first yes


class Verdicts:
    """What the owner said of the plan in one pull request, oldest first."""

    def __init__(self, of: story.Story, pull: dict):
        self.story, self.records, self.pull = of, of.records, pull
        self.all = of.gates.verdicts(pull, of.gates.policy().owner)
        if not all(one.kind and one.review["commit_id"] for one in self.all):
            raise self.records.fail(f"a review of PR #{pull['number']}", "no record says what of")

    def version(self) -> Approved | None:
        """The one that the owner's newest verdict on the plan approves, if it does."""
        plans = [one for one in self.all if self._is_plan(_commit(one))]
        if not plans or not self._is_yes(plans[-1]):
            return None
        newest = plans[-1]
        if not self._held(newest):
            raise Crossed(_commit(newest), newest.at)
        files = self.files(_commit(newest))
        first = next(one for one in plans if self.files(_commit(one)) == files
                     and self._is_yes(one) and self._held(one))  # fmt: skip
        later = self.all[self.all.index(newest) + 1 :]
        # Until a build began, the last word must be a yes, whatever commit it is about.
        if not all(map(self._is_yes, later)) and not self.began(_commit(first)):
            return None
        return Approved(_commit(first), first.at, newest.at, first.review)

    def began(self, commit: str) -> bool:
        """Whether either role has started on this version."""
        what, path = f"the comments on #{self.story.number}", f"issues/{self.story.number}/comments"
        ours = [one for one in self.records.every(what, path)
                if story.account(one["user"]).lower() in self.story.agents]  # fmt: skip
        blocks = [block for one in ours if is_new_kind(block := record_in(one))]
        return any(block["merge"] == commit for block in blocks)

    def files(self, commit: str) -> dict[str, tuple[str, str]]:
        """The card's files at a commit, each with its mode and its content's id."""
        what = f"the files of {commit[:7]}"
        found = self.records.one(what, f"git/trees/{commit}?recursive=1")
        if found["truncated"] is not False:
            raise self.records.fail(what, "GitHub gave only part of the list")
        entries = [one for one in found["tree"] if one["type"] != "tree"]
        return {
            one["path"]: (one["mode"], one["sha"])
            for one in entries
            if is_the_cards(one["path"], self.story.number)
        }

    def _is_yes(self, one: story.Verdict) -> bool:
        """Whether it is an approval that stands. One that a push dismissed does, as the build's
        first push does that. One that a person dismissed does not."""
        if one.kind != story.APPROVAL or story.early(one.at):
            return False
        path = f"issues/{self.pull['number']}/timeline"
        events = self.records.every("the timeline", path) if one.dismissed else []
        was = [event.get("dismissed_review") or {} for event in events]
        was = [event for event in was if event.get("review_id") == one.review["id"]]
        return all(event.get("dismissal_commit_id") for event in was)

    def _is_plan(self, commit: str) -> bool:
        """Whether a commit adds only the card and its tests to the main it holds."""
        what = f"what {commit[:7]} changes"
        files = self.records.one(what, f"compare/main...{commit}?per_page=1")["files"]
        if holds_more(files, self.story.number):
            return False
        if len(files) >= MOST_FILES:
            raise self.records.fail(what, "GitHub gave only part of the list")
        return self.story.card in self.files(commit)

    def _held(self, one: story.Verdict) -> bool:
        """Whether the branch held that commit when it was reviewed. The platform can move the
        commit that a review names, so its push log is asked too."""
        return self.story.gates.held(self.pull, one.at) == _commit(one)


def _commit(one: story.Verdict) -> str:
    return one.review["commit_id"]


# --- the card, as something to start --------------------------------------------------------------


class InPlace(Card):
    """An open pull request with a card that its owner approves there."""

    way, by = HERE, "approved-by"
    awaited: ClassVar = [UNAPPROVED]  # the owner may press the button before approving

    def __init__(self, desk: Desk, number: int, issue: int = 0):
        super().__init__(desk, number, issue)
        self.newest_commit = self.head
        if not issue and (named := issue_of(self.pull)):
            self.issue = named
            self.story = story.Story(self.records, desk.config, named)
            self.path = self.story.card
        self.approval, self.begun = None, False
        if self.issue:
            verdicts = Verdicts(self.story, self.pull)
            self.approval = verdicts.version()
            self.begun = bool(self.approval) and verdicts.began(self.approval.commit)
        # With no yes yet, the newest version is looked at, so that every other reason is found.
        self.head = self.merge = self.approval.commit if self.approval else self.newest_commit

    @property
    def settled(self) -> bool:
        return bool(self.issue) and self.path in self.files(self.merge)

    @property
    def decided(self) -> datetime:
        return self.approval.newest if self.approval else datetime.now(UTC)

    @property
    def happened(self) -> str:
        return f"holds a card that was approved as {self.merge}"

    @cached_property
    def text(self) -> str:
        return super().text if self.settled else ""

    def chosen(self) -> roles.Settings | None:
        """Main's when the owner first approved this version. The branch's copy may be older."""
        if not self.desk._had_roles("main"):
            return None
        first = self.approval.first if self.approval else datetime.now(UTC)
        return self.desk.roles_as_of(first.strftime("%Y-%m-%dT%H:%M:%SZ"))

    def reasons(self, running: bool = False) -> list[str]:
        if not self.issue:
            return [self.only]
        self.story.find_issue()
        found = {
            "the issue is not open": self.story.issue["state"] != "open",
            NOT_OPEN: not self.story.is_open(self.pull),
            UNAPPROVED: not self.approval,
            "the loop asked for changes": self.loop_said_no(later=not self.begun),
        }
        if self.approval:
            more = not self.begun and not self.is_card(self.pull)
            found |= {self.only: more, "changed since the approval": self.changed(running)}
        found |= dict.fromkeys(self.own_reasons() + (self.models[1] if self.block else []), True)
        return [reason for reason, holds in found.items() if holds]

    def own_reasons(self) -> list[str]:
        found = super().own_reasons()
        first = FIRST.match(self.block.get("first-line", ""))
        closes = first and re.match(CLOSING, first[0]) and int(first[1]) == self.issue
        if self.block and not closes:
            found.append(LEAVES_OPEN)
        return found + ([] if self._is_compared() else [NOT_COMPARED])

    def _is_compared(self) -> bool:
        """Whether main's own settings hold a build to the card that was approved like this."""
        what, path = f"{CHECKER} on main", f"contents/{CHECKER}?ref=main"
        file = self.records.one(what, path, may_be_absent=True)
        if file is None:
            return False
        try:
            cards = tomllib.loads(story.text_in(self.records, what, file)).get("cards")
        except ValueError:
            raise self.records.fail(what, "it is not a TOML file") from None
        return isinstance(cards, dict) and cards.get("in_place") == HERE

    def changed(self, running: bool) -> bool:
        """Whether the branch holds another card now. Its build takes the marks off the tests."""
        was, now = self.files(self.merge), self.files(self.newest_commit)
        return any(was.get(path) != now.get(path) for path in was.keys() | now.keys()
                   if not self.begun or path != f"tests/test_card_{self.issue}.py")  # fmt: skip

    def instructions(self) -> str:
        """Which commit is the card, and where it is built."""
        return f"{super().instructions()} Build it in PR #{self.pull['number']}, on its own branch."


# --- which of them there are ----------------------------------------------------------------------


def is_open_one(desk: Desk, pull: dict) -> bool:
    """Whether this is an open pull request of the loop's with such a card. A build that changed
    its card's line is still one."""
    ours = pull["state"] == "open" and pull["base"]["ref"] == "main" and desk.by_loop(pull)
    if not ours or not (issue := issue_of(pull)):
        return False
    return is_in_place(desk.records, pull) or bool(builds_in_place(desk, issue, [pull]))


def is_built(card: Card) -> bool:
    """Whether a merged pull request held such a card and its build too. That is a finished piece
    of work, and not a card that nothing started."""
    return says_here(card.text) and holds_more(card.story.files(card.pull), card.issue)


def builds_in_place(desk: Desk, issue: int, pulls: list[dict]) -> list[dict]:
    """The loop's pull requests that an engineer's record of this kind started on the issue."""
    links = set()
    for one in sorted(filter(desk.by_loop, desk.comments(issue)), key=when):
        block = record_in(one)
        if block.get("role") == roles.BUILD[0] and is_new_kind(block):
            links.add(one["html_url"])
    found = []
    for pull in filter(desk.by_loop, pulls if links else []):
        reports = rules.blocks_in(pull["body"] or "", "loop-report")
        if pull["base"]["ref"] == "main" and any(one.get("brief") in links for one in reports):
            found.append(pull)
    return found


def approved_plan(of: story.Story, pull: dict) -> Approved | None:
    """For the story: the version of the plan that was approved in this pull request."""
    return Verdicts(of, pull).version()


def is_both(of: story.Story, pull: dict) -> bool:
    """Whether a pull request is an issue's plan and its build. Its text is read only when the rest
    already says so."""
    if not of.closing(pull) or not of.holds_card(pull):
        return False
    if not holds_more(of.files(pull), of.number):
        return False
    return start_and_merge(card_at(of.records, pull, of.number), HERE)[0]
