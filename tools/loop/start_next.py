"""What the order of work on main offers next, and why. It only reads, and only the order decides.

The card says what each answer means and what must never happen: work/369/card.md. No title, body
or label is ever printed: only numbers, links and this file's own words.
"""

import argparse
import re
from collections import defaultdict
from datetime import UTC, datetime
from functools import cached_property

from tools.loop import ask, wait
from tools.loop.ask import Desk, when
from tools.loop.in_place import builds_in_place
from tools.loop.start import record_in
from tools.loop.start_plan import (
    OUTSIDE,
    WEEK,
    Order,
    builds_of,
    count_in,
    hidden,
    is_over,
    limit,
    merge_order,
    order,
    text_of,
    under_way,
)
from tools.loop.start_watch import HOURS, TRIES
from tools.loop.story import moment
from tools.loop_guard import roles, rules

CARD_LINE = re.compile(r"Refs #([1-9][0-9]{0,8}) \(the card; nothing is built\)")
HIS_END = f"{wait.STOP}: the owner chose to end"
GONE = "HTTP 410"  # what GitHub says of a deleted issue


def offer(desk: Desk, options: argparse.Namespace) -> tuple[str, str]:
    """`next`: the one thing to do now, then why each other issue and request is passed over."""
    kept = order(desk)
    if kept is None:
        return "nothing next:", "main keeps no order"
    most, most_cards = limit(desk, "requests"), limit(desk, "cards")
    work = Backlog(desk, kept)
    unneeded = {pull["number"]: work.not_needed(issue, pull) for issue, pull in work.asked}
    needed = [(issue, pull) for issue, pull in work.asked if not unneeded[pull["number"]]]
    if options.mine:
        return _mine(options.mine, [pull for _, pull in needed][:most], unneeded)

    passed = {issue: work.passed_over(issue) for issue in kept.issues}
    ready = [issue for issue in kept.issues if not passed[issue]]
    # One whose plan ended goes before those that never had one.
    ready.sort(key=lambda issue: work.request(issue) is None)
    stale = [(issue, why) for issue, pull in needed if (why := work.stale(issue, pull))]
    word, named = "nothing next:", 0
    if not desk.switch()[0]:
        text = "starts are switched off"
    elif stale:
        named, why = min(stale, key=lambda one: kept.issues.index(one[0]))
        word, text = "refresh:", f"#{named}: {why}"
    elif len(needed) >= most:
        text = f"{len(needed)} open, and {most} allowed: {_links([pull for _, pull in needed])}"
    elif len(work.waiting) >= most_cards:
        cards = _links(list(work.waiting.values()))
        text = f"{len(work.waiting)} cards wait for the owner, and {most_cards} pause it: {cards}"
    elif ready:
        word, named = "next:", ready[0]
        text = f"#{named}: {work.why(named)}"
    else:
        text = "no issue in the order can be offered now"
    lines = [f"- #{issue}: {why or f'it can be offered later: {work.why(issue)}'}"
             for issue, why in passed.items() if issue != named]  # fmt: skip
    lines += [f"- {pull['html_url']} is not needed: {unneeded[pull['number']]}"
              for _, pull in work.asked if unneeded[pull["number"]]]  # fmt: skip
    return word, "\n".join([text, *lines])


def _mine(number: int, first: list[dict], unneeded: dict[int, str]) -> tuple[str, str]:
    if number in [pull["number"] for pull in first]:
        return "keep:", f"#{number}"
    why = unneeded.get(number, "it is not an open request of the loop's")
    return "close:", f"#{number}: {why or f'enough came before it: {_links(first)}'}"


def _links(pulls: list[dict]) -> str:
    return ", ".join(pull["html_url"] for pull in pulls)


class Backlog:
    """The issues in the order, and the loop's requests and cards for any issue."""

    def __init__(self, desk: Desk, kept: Order):
        self.desk, self.kept, self.now = desk, kept, datetime.now(UTC)
        # Oldest first, so one that is opened while the pages are read moves none of them.
        path = "pulls?state=all&sort=created&direction=asc"
        self.pulls = desk.records.every("the pull requests", path)
        self.requests: dict[int, list[dict]] = defaultdict(list)
        self.cards: dict[int, list[dict]] = defaultdict(list)
        for pull in sorted(filter(desk.by_loop, self.pulls), key=lambda pull: pull["number"]):
            card = CARD_LINE.fullmatch(_first_line(pull))
            if pull["base"]["ref"] != "main":
                continue
            if card:
                self.cards[int(card[1])].append(pull)
            elif issue := rules.asked_issue(pull["body"] or ""):
                self.requests[issue].append(pull)

    # --- the open requests ---

    @cached_property
    def asked(self) -> list[tuple[int, dict]]:
        """Every open request with its issue, by number."""
        found = [(issue, pull) for issue, pulls in self.requests.items() for pull in _open(pulls)]
        return sorted(found, key=lambda one: one[1]["number"])

    def not_needed(self, issue: int, pull: dict) -> str:
        """Why this open request does not count, or nothing. Merging it could end a plan."""
        if issue not in self.kept.issues:
            return f"#{issue} is {OUTSIDE}"
        first = _open(self.requests[issue])[0]
        double = f"{first['html_url']} asks for #{issue} too" if first is not pull else ""
        return (
            self._closed(issue) or self._bad_text(issue) or double
            or self._build(issue) or self._card_waits(issue) or self._runs(issue)
        )  # fmt: skip

    def stale(self, issue: int, pull: dict) -> str:
        """Why this request cannot be merged as it is, or nothing."""
        head, link = pull["head"]["sha"], pull["html_url"]
        what = f"whether PR #{pull['number']} holds main"
        if self.desk.records.one(what, f"compare/main...{head}?per_page=1")["behind_by"]:
            return f"main has moved since {link}"
        path = rules.request_path(issue)
        file = f"contents/{path}?ref={head}"
        held = self.desk.records.one(f"the text of PR #{pull['number']}", file, may_be_absent=True)
        text = self.desk.text(path, head)[1] if held else ""
        same = text == text_of(self._issue(issue), count_in(text))
        return "" if same else f"the issue's text is not the one in {link}"

    # --- the cards ---

    @cached_property
    def waiting(self) -> dict[int, dict]:
        """The open cards that wait for the owner, in the order or not, by number."""
        found = [pull for issue, pulls in self.cards.items() for pull in _open(pulls)
                 if self._waits(issue, pull)]  # fmt: skip
        return {pull["number"]: pull for pull in sorted(found, key=lambda pull: pull["number"])}

    def _waits(self, issue: int, pull: dict) -> bool:
        """By its reviews. The label goes off whenever main moves, which is when this runs."""
        desk, number = self.desk, pull["number"]
        comments = desk.comments(number)
        if ask.waiting(desk, comments):
            return True
        reviews = desk.records.every(f"the reviews of PR #{number}", f"pulls/{number}/reviews")
        reviews = [one for one in reviews if one["state"] != "PENDING"]
        entries = [*map(rules.review_from_api, reviews), *map(rules.comment_from_api, comments)]
        newest = rules.counted_reviews(entries, desk.config.agent_authors)[-1:]
        if not newest or not newest[0].stands:
            return False
        since = [one["submitted_at"] for one in reviews
                 if one["state"] == "CHANGES_REQUESTED" and desk.is_owner(one["user"])]  # fmt: skip
        since += [one["created_at"] for one in self._said(issue, wait.STOP)]
        return all(moment(at) < newest[0].at for at in since)

    # --- why an issue is passed over ---

    def passed_over(self, issue: int) -> str:
        """The first reason not to offer it, or nothing."""
        return (
            self._closed(issue)
            or _named("its request is open", _open(self.requests[issue]))
            or self._build(issue)
            or self._card_waits(issue)
            or self._card_merged(issue)
            or self._his_no(issue)
            or self._after(issue)
            or self._bad_text(issue)
            or self._runs(issue)
            or ("" if self.request(issue)
                else _named("its card is in work", _open(self.cards[issue])))
        )  # fmt: skip

    def why(self, issue: int) -> str:
        """Why one that is not passed over can be offered."""
        request = self.request(issue)
        if not request:
            return "it is in the order, and nothing is under way for it"
        if records := self._records(issue):
            return f"its last plan ended without a merged card ({records[0]['html_url']})"
        return f"its last request started no plan that still runs ({request['html_url']})"

    def _issue(self, number: int) -> dict | None:
        """The issue, or None when that number is no issue of this repository."""
        try:
            path = f"issues/{number}"
            found = self.desk.records.one(f"issue #{number}", path, may_be_absent=True)
        except wait.ReadError as error:
            if str(error) != GONE:
                raise
            return None
        # One that was moved to another repository is answered with its new record.
        ours = found and found["html_url"].endswith(f"/issues/{number}")
        return found if ours and "pull_request" not in found else None

    def _closed(self, issue: int) -> str:
        found = self._issue(issue)
        if not found:
            return "that number is no issue here"
        return "" if found["state"] == "open" else "it is closed"

    def _bad_text(self, issue: int) -> str:
        found = self._issue(issue)
        if not (found["body"] or "").strip():
            return "it has no text"
        sign = hidden(text_of(found, 1))
        return f"its text hides something ({sign})" if sign else ""

    def _build(self, issue: int) -> str:
        for pull in _open(filter(self.desk.by_loop, self.pulls)):
            reports = rules.blocks_in(pull["body"] or "", "loop-report")
            named = any(one.get("issue") == str(issue) for one in reports)
            if named and pull not in self.cards[issue] and pull not in self.requests[issue]:
                return f"a build is under way ({pull['html_url']})"
        link = under_way(self.desk, issue, roles.BUILD[0], self.pulls)
        return f"a build is under way ({link})" if link else ""

    def _card_waits(self, issue: int) -> str:
        cards = [pull for pull in self.cards[issue] if pull["number"] in self.waiting]
        return _named("its card waits for the owner", cards)

    def _card_merged(self, issue: int) -> str:
        request = self.request(issue)
        cards = [pull for pull in self.cards[issue] if pull["merged_at"]
                 and (not request or merge_order(pull) > merge_order(request))]  # fmt: skip
        return _named("its card is merged", cards)

    def _his_no(self, issue: int) -> str:
        """What a person closed or ended since the newest merged request."""
        request, ended = self.request(issue), self._ended(issue)
        for record in self._records(issue)[:1]:
            for one in self._said(issue, HIS_END):
                if when(one) > when(record):
                    return f"the owner chose to end its plan ({one['html_url']})"
        for pull in self.requests[issue] + self.cards[issue] + self._built(issue):
            if pull["state"] == "open" or pull["merged_at"]:
                continue
            closed, number = moment(pull["closed_at"]), pull["number"]
            if request and closed <= moment(request["merged_at"]):
                continue
            # One that was closed while the plan ran was a double of it.
            if request and pull in self.requests[issue] and not (ended and closed > ended):
                continue
            by = self.desk.records.one(f"who closed PR #{number}", f"issues/{number}")["closed_by"]
            if not self.desk.by_loop({"user": by}):
                return f"a person closed {pull['html_url']} unmerged"
        return ""

    def _built(self, issue: int) -> list[dict]:
        """The pull requests that held its card, until its engineer took them over. Their first
        line is then the build's."""
        found = builds_in_place(self.desk, issue, self.pulls)
        return [pull for pull in found if pull not in self.cards[issue]]

    def _after(self, issue: int) -> str:
        others = []
        for number in self.kept.after.get(issue, []):
            other = self._issue(number) or {}
            if (other.get("state"), other.get("state_reason")) != ("closed", "completed"):
                others.append(f"#{number}")
        return f"it waits until these are completed: {', '.join(others)}" if others else ""

    def _runs(self, issue: int) -> str:
        request = self.request(issue)
        if not request or self._ended(issue):
            return ""
        if records := self._records(issue):
            return f"its plan runs ({records[0]['html_url']})"
        return f"its request was merged under {HOURS} hours ago ({request['html_url']})"

    # --- its newest plan ---

    def request(self, issue: int) -> dict | None:
        """Its newest merged request."""
        merged = [pull for pull in self.requests[issue] if pull["merged_at"]]
        return max(merged, key=merge_order, default=None)

    def _records(self, issue: int) -> list[dict]:
        """The start records of its newest merged request, oldest first."""
        request, found = self.request(issue), []
        for one in filter(self.desk.by_loop, self.desk.comments(issue) if request else []):
            block = record_in(one)
            same = block.get("request") == str(request["number"])
            if same and block.get("role") in roles.PLAN:
                found.append(one)
        return found

    def _ended(self, issue: int) -> datetime | None:
        """When the plan of its newest merged request ended, or None if it may still run."""
        request, records = self.request(issue), self._records(issue)
        if not request:
            return None
        merged, comments = moment(request["merged_at"]), self.desk.comments(issue)
        # A card from before the merge is an older plan's, unless a record's pull request is it.
        shut = [pull for pull in self.cards[issue] + self._built(issue)
                if pull["state"] != "open" and moment(pull["created_at"]) > merged]  # fmt: skip
        if records:
            if not shut and not any(
                is_over(self.desk, one, comments, self.pulls) for one in records
            ):
                return None
            begun, ends = when(records[0]), [when(records[0])[0] + WEEK]
            words = (wait.STOP, *(f"BUILD ENDED {one['id']}:" for one in records))
            ends += [when(one)[0] for one in self._said(issue, words) if when(one) > begun]
            shut += [pull for one in records for pull in builds_of(self.desk, one, self.pulls)
                     if pull["state"] != "open"]  # fmt: skip
        else:
            ends = [merged + TRIES]
        end = min(ends + [moment(pull["closed_at"]) for pull in shut])
        return end if end <= self.now else None

    def _said(self, issue: int, words: str | tuple[str, ...]) -> list[dict]:
        """The loop's comments on the issue that start with these words."""
        return [one for one in filter(self.desk.by_loop, self.desk.comments(issue))
                if (one["body"] or "").startswith(words)]  # fmt: skip


def _first_line(pull: dict) -> str:
    return "".join((pull["body"] or "").splitlines()[:1])


def _open(pulls) -> list[dict]:
    return [pull for pull in pulls if pull["state"] == "open"]


def _named(why: str, pulls: list[dict]) -> str:
    return f"{why} ({pulls[-1]['html_url']})" if pulls else ""
