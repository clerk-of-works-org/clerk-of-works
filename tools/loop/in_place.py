"""A card that is approved, and then built, in one pull request.

Its owner's approval is the yes, and it is of one version. Which one is asked of GitHub's own
records here, for start.py, start_watch.py and story.py alike, and never of a label or a text that
an agent can write. The cards say what must never happen: work/527/card.md, and work/569/card.md
for a push that brings main in after the approval.
"""

import re
import tomllib
from collections.abc import Callable
from datetime import UTC, datetime
from functools import cached_property
from typing import ClassVar, NamedTuple

from tools.loop import project, story, wait
from tools.loop.ask import Desk
from tools.loop.start import START_LINE, Card, record_in, start_and_merge
from tools.loop.start_plan import builds_of
from tools.loop_guard import roles, rules
from tools.loop_guard.history import History, Unreadable

HERE = "Start: when approved"
NOT_OPEN, LEAVES_OPEN = "its pull request is not open", "its build leaves the issue open"
NOT_COMPARED, CHECKER = "main-check does not compare it", "tools/main_check/config.toml"
UNAPPROVED = "not approved"
MOST_FILES = 300  # that GitHub names when it compares two commits
CLOSING = "Closes|Fixes|Resolves"
FIRST = re.compile(rf"(?:Refs|{CLOSING}) #([1-9][0-9]{{0,8}})(?![0-9])")


class Crossed(wait.ReadError):
    """The push log and the approval name two commits, and nothing shows that only main came in
    between, so nothing shows what was approved."""

    def __init__(self, commit: str, at: datetime, in_log: bool):
        super().__init__(f"the push log and the approval of {commit[:7]} name different commits")
        self.commit, self.at, self.in_log = commit, at, in_log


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
    return story.text_at(records, f"work/{issue}/card.md", pull["head"]["sha"])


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


class Approved(NamedTuple):
    """The first and the newest yes to the files of the version that counts, and its commit."""

    first: story.Verdict
    newest: story.Verdict
    commit: str  # that the branch held at the first, which its review need not name any more


class Verdicts:
    """What the owner said of the plan in one pull request, oldest first."""

    def __init__(self, of: story.Story, pull: dict):
        self.story, self.records, self.pull = of, of.records, pull
        self.history = History(lambda path: self.records.one(path, path))
        of.find_issue()  # the push log is read only for a branch of the same repository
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
            raise Crossed(_commit(newest), newest.at, self._in_log(_commit(newest)))
        files = self.files(_commit(newest))
        first, commit = next((one, held) for one in plans if self.files(_commit(one)) == files
                             and self._is_yes(one) and (held := self._held(one)))  # fmt: skip
        later = self.all[self.all.index(newest) + 1 :]
        # Until a build began, the last word must be a yes, whatever commit it is about.
        if not all(map(self._is_yes, later)) and not self.began(commit):
            return None
        return Approved(first, newest, commit)

    def began(self, commit: str) -> bool:
        """Whether either role has started on this version."""
        what, path = f"the comments on #{self.story.number}", f"issues/{self.story.number}/comments"
        ours = [one for one in self.records.every(what, path)
                if story.account(one["user"]).lower() in self.story.agents]  # fmt: skip
        blocks = [block for one in ours if is_new_kind(block := record_in(one))]
        return any(block["merge"] == commit for block in blocks)

    def files(self, commit: str) -> dict[str, tuple[str, str]]:
        """The card's files at a commit, each with its mode and its content's id."""
        # The same use of the history as in start.py.
        found = self._ask(f"the files of {commit[:7]}", lambda: self.history._files(commit))
        return {path: found[path] for path in found if is_the_cards(path, self.story.number)}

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

    def _is_plan(self, commit: str, may_be_absent: bool = False) -> bool:
        """Whether a commit adds only the card and its tests to the main it holds."""
        what, path = f"what {commit[:7]} changes", f"compare/main...{commit}?per_page=1"
        found = self.records.one(what, path, may_be_absent)
        if found is None:
            return False
        files = found["files"]
        if holds_more(files, self.story.number):
            return False
        if len(files) >= MOST_FILES:
            raise self.records.fail(what, "GitHub gave only part of the list")
        return self.story.card in self.files(commit)

    def _held(self, one: story.Verdict) -> str:
        """The commit that the branch held when it was reviewed, or nothing when that is another
        version than the review names. The platform can move the commit that a review names, so
        its push log is asked too."""
        named = _commit(one)
        then = self.pull | {"head": self.pull["head"] | {"sha": named}}
        state, held = self.story.gates.seen(then, one)
        if state not in (story.YES, story.MISSING):
            raise self.records.fail("the push log", "it does not show what was approved")
        return held if held == named or (held and self._only_main_came(held, named)) else ""

    def _only_main_came(self, held: str, named: str) -> bool:
        """Whether a later push took the branch from one commit to the other, and brought only
        main in. ``named`` is known to be a plan."""
        if not self._in_log(named):
            return False  # the log can be behind, and then he may have approved `named` itself
        # First, as only this read says plainly that GitHub no longer has the commit.
        if not self._is_plan(held, may_be_absent=True):
            return False
        what = f"whether {named[:7]} holds {held[:7]}"
        return self.files(held) == self.files(named) and self._ask(
            what, lambda: self.history.holds(named, held)
        )

    def _in_log(self, commit: str) -> bool:
        return any(one["after"] == commit for one in self.story.gates.log(self.pull))

    def _ask(self, what: str, find: Callable):
        """The history's answer. What it cannot read is a failed read here, as the story needs."""
        try:
            return find()
        except Unreadable as error:
            raise self.records.fail(what, str(error)) from None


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
            self.begun = bool(self.approval) and verdicts.began(self._version())
        # With no yes yet, the newest version is looked at, so that every other reason is found.
        self.head = self.merge = self._version() if self.approval else self.newest_commit

    @property
    def settled(self) -> bool:
        return bool(self.issue) and self.path in self.files(self.merge)

    @property
    def decided(self) -> datetime:
        return self.approval.newest.at if self.approval else datetime.now(UTC)

    def _version(self) -> str:
        return self.approval.commit

    @cached_property
    def text(self) -> str:
        return super().text if self.settled else ""

    def chosen(self) -> roles.Settings | None:
        """Main's when the owner first approved this version. The branch's copy may be older."""
        if not self.desk._had_roles("main"):
            return None
        first = self.approval.first.at if self.approval else datetime.now(UTC)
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
        cards = tomllib.loads(story.text_at(self.records, CHECKER, "main")).get("cards")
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
    found = []
    for one in filter(desk.by_loop, desk.comments(issue)):
        block = record_in(one)
        if block.get("role") == roles.BUILD[0] and is_new_kind(block):
            found += builds_of(desk, one, pulls)
    return found


def is_both(of: story.Story, pull: dict) -> bool:
    """Whether a pull request is an issue's plan and its build. Its text is read only when the rest
    already says so."""
    if not of.closing(pull) or not of.holds_card(pull):
        return False
    if not holds_more(of.files(pull), of.number):
        return False
    return start_and_merge(card_at(of.records, pull, of.number), HERE)[0]
