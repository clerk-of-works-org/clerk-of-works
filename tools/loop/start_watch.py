"""Tell the owner, on the issue, when a merged card or request needs them.

loop-watch.yml runs it every half hour, as the workflow's own account, so it does not depend on
the sessions it watches. Each thing is told once. The cards say what: work/368/card.md,
work/418/card.md, work/527/card.md and work/569/card.md.
"""

import argparse
from datetime import UTC, datetime, timedelta

from tools.loop import ask, story, wait
from tools.loop.ask import Desk, when
from tools.loop.in_place import Crossed, InPlace, is_built, is_open_one, issue_of
from tools.loop.start import NOT_READ, START_LINE, Card
from tools.loop.start_plan import FULL, WEEK, Request, builds_of, newest_merged, recent
from tools.loop_guard import roles, rules, turn

QUIET, HOURS = timedelta(hours=4), 6  # for so long a plan tries to get a place: launchers.md
TRIES = timedelta(hours=HOURS)
UNREAD = "GitHub's records of it could not all be read"
NEVER, LOST = "nothing started", "no pull request"
STOPPED, TURN = "the loop stopped", "your turn"
AGAIN, CLOSE = "approve again", "close this pull request"
UNPRESSED = "`Ready for review` is not pressed on it"
CROSSED = (
    "A push crossed your approval, so nothing shows which version of the card you read. Read the "
    "card as it is now, and approve it. Then make this pull request a draft and press "
    "`Ready for review` anew, as the sessions that it started have ended."
)
USELESS = (
    "A push crossed your approval, and no approval here can start a build any more. Approve a new "
    "version of the card in another pull request: the same card would start nothing."
)
Kind = tuple[str, str, str]  # which, what tells this one from the next of its kind, and the words
Found = dict[int, dict[type[Card], int]]  # each issue's pull requests to look at, by their kind


def watch(desk: Desk, options: argparse.Namespace) -> tuple[str, str]:
    if not desk.settings()[0]:
        return "nothing to tell:", "there is no switch"
    since, told, failed = desk.switch()[1], [], []
    pulls, found = recent(desk), {}
    if since:  # only what was merged or approved since the owner turned the switch on
        since = max(since, datetime.now(UTC) - WEEK)
        found = newest_merged(desk, pulls, since, failed)
        for pull in pulls:
            try:
                told += _approved(desk, pull, since, found, options.post)
            except NOT_READ as error:
                failed.append(f"PR #{pull['number']} ({error})")
    for issue, kinds in sorted(found.items()):
        try:  # one card that cannot be read must not hide what is true of the others
            told += _look(desk, issue, kinds, pulls, options.post)
        except NOT_READ as error:
            failed.append(f"#{issue} ({error})")
    words = ", ".join(told)
    if failed:
        raise wait.ReadError(", ".join(failed) + (f"; told: {words}" if told else ""))
    if not told:
        return "nothing to tell:", "every card is as it should be"
    return ("told:" if options.post else "would tell:"), words


def _approved(desk: Desk, pull: dict, since: datetime, found: Found, post: bool) -> list[str]:
    """Add an open pull request whose card the owner approved there to what is looked at. Where
    nothing shows which version that was, they are told on the pull request what helps."""
    if not is_open_one(desk, pull):
        return []
    number, issue = pull["number"], issue_of(pull)
    try:
        card = InPlace(desk, number)
    except Crossed as crossed:
        # The push log can be behind for a moment, so this waits as long as a start does.
        wait_for = timedelta(minutes=desk.settings()[1])
        if since <= crossed.at <= datetime.now(UTC) - wait_for:
            return _tell_crossed(desk, pull, crossed, post)
        return []
    if card.approval and card.decided >= since:
        found.setdefault(issue, {})[InPlace] = number
    return []


def _tell_crossed(desk: Desk, pull: dict, crossed: Crossed, post: bool) -> list[str]:
    """Once for each commit and each advice. A new approval is asked for only if a start would then
    work: nothing but the card is there, and none has started from it as it was or is now."""
    number, commit, begun = pull["number"], crossed.commit, False
    for version in (commit, pull["head"]["sha"]):
        card = Card(desk, number, issue_of(pull))
        card.head = card.merge = version
        comments = desk.comments(card.issue)
        begun = begun or any(card.started(role, comments) for role in card.pair)
    advice = AGAIN if card.is_card(card.pull) and not begun else CLOSE
    if advice == CLOSE and not crossed.in_log:  # the log is behind, and the build may be healthy
        raise desk.records.fail("the push log", f"it does not show {commit[:7]} yet")
    mark = f"{ask.NOTE}{advice} {commit} -->"
    if mark in ask.notes(desk, desk.comments(number)):
        return []
    if post:
        desk.assign(number)
        words = CROSSED if advice == AGAIN else USELESS
        desk.comment(number, f"{mark}\n**{advice.capitalize()}.** {words}\n")
    return [f"{advice} (PR #{number})"]


def _look(
    desk: Desk, issue: int, kinds: dict[type[Card], int], pulls: list[dict], post: bool
) -> list[str]:
    """What is told now of one issue's newest card and newest request, looked at together."""
    holds, looked, failed = _held(desk, issue, kinds, pulls)
    if failed and not holds:
        raise failed
    if not looked:
        return []
    thread = desk.records.one(f"issue #{issue}", f"issues/{issue}")
    comments = desk.comments(issue)
    before, told = ask.notes(desk, comments), []
    is_open = thread["state"] == "open"
    seen = list(before)
    for kind, key, words in holds:
        mark = f"{ask.NOTE}{kind} {key} -->"
        # Closing the issue ends the rest. That nothing ever started is still told, once.
        if mark in seen or not (is_open or kind == NEVER):
            continue
        seen.append(mark)
        told.append(f"{kind} (#{issue})")
        if post:
            desk.assign(issue)
            desk.comment(issue, f"{mark}\n**{kind[0].upper()}{kind[1:]}.** {words}\n")
    if failed:
        raise wait.ReadError(f"{failed}" + (f"; told: {', '.join(told)}" if told else ""))
    over = before and not told and not (holds and is_open)
    over = over and any(map(desk.is_owner, thread["assignees"]))
    if post and over and not ask.waiting(desk, comments):
        desk.assign(issue, "DELETE")
    return told


def _held(
    desk: Desk, issue: int, kinds: dict[type[Card], int], pulls: list[dict]
) -> tuple[list[Kind], bool, Exception | None]:
    """Everything that is so now of both, whether there is one to tell of, and a failed read."""
    holds, looked, failed = [], False, None
    # The request first: when one comment stops both, a new request is what starts a plan again.
    for kind in [one for one in (Request, Card, InPlace) if one in kinds]:
        try:  # what cannot be read of a card must not hide its issue's request, nor the reverse
            card = kind(desk, kinds[kind], issue)
            if kind is Card and is_built(card):
                continue
            # However it is written: one that starts nothing by mistake is told.
            if kind is Request or _may_start(card.text):
                looked = True
                holds += _kinds(card, desk.comments(issue), pulls)
        except NOT_READ as error:
            failed = error
    return holds, looked, failed


def _may_start(text: str) -> bool:
    return any(line.lower() != "by hand" for line in START_LINE.findall(text))


def _kinds(card: Card, comments: list[dict], pulls: list[dict]) -> list[Kind]:
    """Everything that is so now, told before or not."""
    now, found = datetime.now(UTC), []
    records = {role: card.started(role, comments)[:1] for role in card.pair}
    first = records[card.pair[0]]  # its pull request names this one
    builds = builds_of(card.desk, first[0], pulls) if first else []
    if card.key == "request" and any(pull["state"] != "open" for pull in builds):
        return []  # that plan is over
    missing = [role for role in card.pair if not records[role]]
    wait_for = timedelta(minutes=card.desk.settings()[1])
    # The other role of a plan may have waited for a place, so its time runs from the first record.
    began = [when(one)[0] for some in records.values() for one in some if card.key == "request"]
    if missing and now - max([card.decided, *began]) >= wait_for:
        found.append(_never(card, missing, ask.notes(card.desk, comments)))
    if not first:
        return found
    record = first[0]
    link, begun = record["html_url"], when(record)[0]
    if not builds and now - begun >= QUIET:
        words = f"4 hours after {link} no pull request names it. Look at that session."
        found.append((LOST, str(record["id"]), words))
    for one in comments:
        ended = one["body"] or ""
        ended = ended.startswith((wait.STOP, f"BUILD ENDED {record['id']}:"))
        if ended and card.desk.by_loop(one) and when(one)[0] >= begun:
            words = f"{one['html_url']} says why. To start again, {_again(card)}."
            found.append((STOPPED, str(one["id"]), words))
    ready = card.desk.config.labels["ready"]
    for pull in builds:
        labels = [label["name"] for label in pull["labels"]] if pull["state"] == "open" else []
        if ready in labels and not _is_told(card.desk, pull["number"]):
            words = f"{pull['html_url']} is ready for you to read and merge."
            found.append((TURN, f"{pull['number']} {pull['head']['sha']}", words))
    return found


def _again(card: Card) -> str:
    if card.key == "request":
        return "merge a new request"
    if isinstance(card, InPlace):
        return f"close PR #{card.pull['number']}, and approve a new version of the card in another"
    return "merge a new version of the card"


def _never(card: Card, missing: list[str], before: list[str]) -> Kind:
    """That nothing started. What waits for a place is told as that, and once more when it no
    longer does: its time is over, or something else stands in the way."""
    found = _reasons(card)
    words, key, why = _why(card, " and no ".join(missing), found), card.merge, "".join(found[0])
    if card.key != "request":
        return NEVER, key, words
    waited = any(one.startswith(f"{ask.NOTE}{NEVER} {key} waits") for one in before)
    if why == UNREAD:
        return NEVER, f"{key} unread", words
    if len(missing) == 1:
        return NEVER, f"{key} {missing[0]}", words
    late = datetime.now(UTC) - story.moment(card.pull["merged_at"]) >= TRIES
    if late:
        words += f" {HOURS} hours after the merge no session tries any more."
    elif why.startswith(FULL) or (waited and not why):
        words += (
            f" Its sessions try again for {HOURS} hours after the merge. Closing a dead loop's "
            "pull request, or its issue, frees its place."
        )
        return NEVER, f"{key} waits", words
    return NEVER, f"{key} again" if waited else key, words


def _is_told(desk: Desk, number: int) -> bool:
    """Whether the guard shows on the pull request that it is the owner's turn. It told them."""
    bodies = [
        one["body"] or ""
        for one in desk.comments(number)
        if (one["user"] or {}).get("login") == desk.config.comment_author
    ]
    lines = [body.splitlines() for body in bodies if body.startswith(rules.MARKER)]
    return any(line.startswith(turn.HIS) for body in lines for line in body)


def _reasons(card: Card) -> tuple[list[str], roles.Pair]:
    """Every reason why it does not start now, and the models that its sessions need."""
    try:
        reasons = card.reasons()
        reasons += card.reasons_to_wait() if reasons != [card.only] else []
        if not reasons and (full := card.waits_for()):
            reasons = [full]
        if not reasons and isinstance(card, InPlace) and card.pull["draft"] and not card.begun:
            reasons = [UNPRESSED]
        return reasons, card.models[0] if card.settled and card.block else {}
    except NOT_READ:
        return [UNREAD], {}


def _why(card: Card, missing: str, found: tuple[list[str], roles.Pair] | None = None) -> str:
    """Why a card did not start, in this file's words and no one else's."""
    reasons, models = found or _reasons(card)
    why = "; ".join(reasons) or "no rule stands in the way, so no session came"
    done = "holds a card that was approved as" if isinstance(card, InPlace) else "was merged as"
    names = " and ".join(f"{role} {name}" for role, name in models.items())
    names = f" The models are {names}. Is each one's saved task set to the same?" if names else ""
    if "build is open" in why:
        names += " Close that build's pull request first."
    return (
        f"PR #{card.pull['number']} {done} {card.merge}, and has no {missing} record. "
        f"Why: {why}.{names} `tools/loop/launchers.md` says how to start one by hand."
    )
