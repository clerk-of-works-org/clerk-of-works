"""Only for a project with cards: which card a pull request is held to, and whether it kept to
that card's list. A card is an approved plan, and its list names the files its build may change.

The settings say where a card is, never this file. Without their table `cards`, nothing here runs.
The rule is work/398/card.md's, work/438/card.md's for a card with a second list,
work/527/card.md's for a card that is approved, and then built, in one pull request, and
work/569/card.md's for a push that brings main in after that approval.
"""

import re
from collections import Counter
from typing import NamedTuple

from tools.main_check.change import Change, File, quoted
from tools.main_check.github import GitHub, Pull
from tools.main_check.settings import ISSUE, Cards, Settings, Trouble, matches

NEW_TESTS = "whose tests changed since"
NO_CARD = "no card"  # what is recorded when there was none to compare with
_NUMBER = "[1-9][0-9]{0,8}"
_NAMED = re.compile(rf"(?<![^\W_])(?<![/&])#({_NUMBER})(?![0-9])")
# What can hide a block from a reader, or show one that is not read here: after any quote and list
# marks, a tag, a fence of tildes, or a fence that does not start its line.
_HIDES = re.compile(r"(?:\s|>|[-*+]|[0-9]+[.)])*(?:<|~~~|(?!^)```)")
# A line that a reader takes for the list, whatever block it is in, as GitHub shows no block's name.
# A mark is no letter and no digit, or the number of a list, or a ticked box.
_MARKS = r"(?:[\W_]|[0-9]+[.)]|\[[xX]\])*"
_LIST = re.compile(rf"{_MARKS}(?i:files){_MARKS}:")
_LETTER = re.compile(r"[^\W\d_]")  # or a sign such as a half, which `\w` holds and is no letter


class Compared(NamedTuple):
    """What is said of one pull request and its card."""

    words: str = ""  # for the title
    lines: tuple[str, ...] = ()  # for the summary
    waits: bool = False
    card: str = ""  # for the record: `#<n>`, NO_CARD, or nothing when nothing was compared
    unbuilt: bool = False  # a card that is built here later: no person can let it in yet


class Kept(NamedTuple):
    """The card that a build is held to."""

    text: str
    source: str  # where it was read, for the summary
    changed: tuple[File, ...] = ()  # the card's own files that differ from the approved ones
    own: tuple[str, ...] = ()  # path patterns that its build may always change


def compare(
    settings: Settings, cards: Cards, change: Change, pull: Pull, github: GitHub | None = None
) -> Compared:
    if pull.author in settings.people:
        return Compared(lines=("Not compared with a card: a person who decides opened it.",))
    files = change.files()
    if planned := _planning(cards, change, files):
        return planned
    issues = set(_NAMED.findall(pull.first))
    if len(issues) != 1:
        return _none(f"the first line names {'more than one' if issues else 'none'}")
    issue = issues.pop()
    kept = _in_place(settings, change, pull, issue, github)
    if kept is None:
        text = change.text(change.main, cards.card.replace(ISSUE, issue))
        kept = f"#{issue} has none" if text is None else Kept(text, "as main has it")
    return _none(kept) if isinstance(kept, str) else _build(cards, files, f"#{issue}", kept)


def _own(cards: Cards, issue: str) -> list[str]:
    return [pattern.replace(ISSUE, issue) for pattern in cards.own]


def _says_here(cards: Cards, text: str | None) -> bool:
    """Whether a card has the line, in a fence too: where a card's words end is not known here."""
    lines = (text or "").replace("\r\n", "\n").split("\n")
    return bool(cards.in_place) and cards.in_place in lines


def _in_place(
    settings: Settings, change: Change, pull: Pull, issue: str, github: GitHub
) -> Kept | str | None:
    """The approved card of a pull request that brings its own, why there is none, or None when
    the card is main's to give."""
    cards = settings.cards
    if not cards.in_place:
        return None
    path = cards.card.replace(ISSUE, issue)
    brought = change.text(change.commit, path)
    if brought is None or brought == change.text(change.main, path):
        return None
    own = _own(cards, issue)
    approved = _approved(settings.people, change, pull, (path, own), github)
    text = change.text(approved[1], path) if approved else None
    if not _says_here(cards, text):
        why = f"no version of #{issue}'s card stands approved in this pull request"
        return why if _says_here(cards, brought) else None
    who, commit = approved
    changed = [file for file in change.files(commit) if matches(file.path, own)]
    source = f"as {who} approved it here in {commit[:7]}"
    return Kept(text, source, tuple(changed), tuple(own))


def _approved(
    people: list[str], change: Change, pull: Pull, card: tuple[str, list[str]], github: GitHub
) -> tuple[str, str] | None:
    """Who approved the plan, and which commit of it: the newest verdict of a person who decides,
    on a commit that holds the plan and nothing else, if no person took it back."""
    path, own = card
    verdicts = [one for one in github.verdicts(pull.number) if one[0] in people]
    for who, state, commit, at, number in sorted(verdicts, key=lambda one: one[3:], reverse=True):
        if not _alone(change, commit, own) or change.text(commit, path) is None:
            continue
        stands = True
        if state == "DISMISSED":
            state, stands = github.dismissed(pull.number, number)
        if state != "APPROVED" or not stands:
            return None
        held = github.held(pull, at)
        if held != commit and not _only_main_came(change, held, commit, own):
            raise Trouble("the push log and the approval of the card name different commits")
        return who, held
    return None


def _alone(change: Change, commit: str, own: list[str]) -> bool:
    """Whether a commit changes only the card's own files against the main it holds."""
    return all(matches(file.path, own) for file in change.files(change.base(commit), commit))


def _only_main_came(change: Change, held: str, commit: str, own: list[str]) -> bool:
    """Whether a push from the approved commit to this one, which holds a plan alone, only brought
    main in. GitHub then moves the approval along, and the card is still the one that was read."""
    if not change.holds(commit, held) or not _alone(change, held, own):
        return False
    return not any(matches(file.path, own) for file in change.files(held, commit))


def _planning(cards: Cards, change: Change, files: list[File]) -> Compared | None:
    """The answer for a change to one card and to nothing but what may come with that card."""
    first, *rest = map(re.escape, cards.card.split(ISSUE))
    form = re.compile(first + f"({_NUMBER})" + r"\1".join(rest))
    issues = {found[1] for file in files if (found := form.fullmatch(file.path))}
    if len(issues) != 1:
        return None
    issue = issues.pop()
    own = _own(cards, issue)
    if not all(matches(file.path, own) for file in files):
        return None
    path = cards.card.replace(ISSUE, issue)
    text, before = change.text(change.commit, path), change.text(change.main, path)
    words = f"only the card of #{issue}"
    # The guard reads these words, to tell the owner what comes next.
    unbuilt = text != before and _says_here(cards, text)
    words += ", and nothing is built" if unbuilt else ""
    entries = listed(text or "", cards.block)
    if not entries:
        lists = _each_list(f"#{issue}", text or "")
        return Compared(f"{words}, whose list cannot be used", lists, unbuilt, unbuilt=unbuilt)
    old = entries if before is None else listed(before, cards.block) or []
    new = [entry for entry in dict.fromkeys(entries) if entry not in old]
    if new:
        words += ", whose list grew"
    lines = tuple(f"- new on the list: {quoted(entry)}" for entry in new)
    return Compared(words, lines, unbuilt, unbuilt=unbuilt)


def _build(cards: Cards, files: list[File], name: str, kept: Kept) -> Compared:
    """Any other change is held to the card that its description's first line names."""
    text = kept.text
    entries = listed(text, cards.block)
    if entries is None:
        return _none(f"{name}'s list cannot be used", _each_list(name, text))
    if not entries:
        return _none(f"{name} has no list")
    heading = next(line for line in text.replace("\r\n", "\n").split("\n") if line.strip())
    lines = [f"Compared with card {name}, {kept.source}: {quoted(heading)}"]
    lines += [f"- not as approved: {quoted(file.path)} ({file.how})" for file in kept.changed]
    outside, by_folder = [], Counter()
    for file in (file for file in files if not matches(file.path, list(kept.own))):
        folder = next((x for x in entries if x.endswith("/") and file.path.startswith(x)), "")
        if file.path not in entries and folder:
            by_folder[folder] += 1
        elif file.path not in entries:
            outside.append(f"- outside card {name}: {quoted(file.path)} ({file.how})")
    lines += outside
    for folder, count in by_folder.items():
        lines.append(f"- on card {name} by its folder {quoted(folder)}: {_files(count)}")
    words = f"card {name} names every file"
    if outside:
        words = f"OUTSIDE CARD {name} ({_files(len(outside))})"
    if kept.changed:
        path = cards.card.replace(ISSUE, name[1:])
        folder = path[: path.rfind("/") + 1] or path
        other = any(file.path.startswith(folder) for file in kept.changed)
        words = f"CARD NOT AS APPROVED {name}; {words}" if other else f"{words}, {NEW_TESTS}"
    return Compared(words, tuple(lines), bool(outside or kept.changed), name)


def _none(why: str, lists: tuple[str, ...] = ()) -> Compared:
    line = f"No list of files to hold this change to: {why}."
    return Compared(f"no card to compare with ({why})", (line, *lists), True, NO_CARD)


def _each_list(name: str, text: str) -> tuple[str, ...]:
    """Where each list of a card is, when it has more than one."""
    found = _lists(text)
    each = (f"- a list of card {name}, at line {at}: {quoted(line)}" for at, line in found)
    return tuple(each) if len(found) > 1 else ()


def _lists(text: str) -> list[tuple[int, str]]:
    """Every list line of a card, with its number."""
    lines = enumerate(text.replace("\r\n", "\n").split("\n"), 1)
    return [(at, line) for at, line in lines if _LIST.match(_LETTER.sub(_or_mark, line))]


def _or_mark(found: re.Match) -> str:
    return found[0] if found[0].isalpha() else "_"


def _files(count: int) -> str:
    return "1 file" if count == 1 else f"{count} files"


def listed(text: str, block: str) -> list[str] | None:
    """The files a card names. None if its list cannot be used, and empty if it has no list."""
    text = text.replace("\r\n", "\n")
    lines = text.split("\n")  # and nowhere else, as GitHub has it: never `splitlines`
    # GitHub shows what stands between two lines of `---` at the top as a table of its values.
    odd = "\r" in text or "\ufeff" in text or text.startswith("---")
    if odd or any(map(_can_hide, lines)):
        return None
    blocks: list[list[str]] = []
    fence, ours, stray = "", False, False
    for line in lines:
        ticks = line[: len(line) - len(line.lstrip("`"))]
        if fence and line == ticks and len(ticks) >= len(fence):
            fence = ""
        elif fence and ours:
            blocks[-1].append(line)
        elif not fence and len(ticks) >= 3:
            fence, ours = ticks, line == ticks + block
            if ours:
                blocks.append([])
        elif not fence and line.startswith("files:"):
            stray = True  # a list, but in no block
    if not blocks:
        return None if stray else []
    found = [line for line in blocks[0] if line.startswith("files:")]
    if len(blocks) > 1 or len(_lists(text)) > 1 or (fence and ours) or len(found) != 1:
        return None
    entries = [entry.strip() for entry in found[0].removeprefix("files:").split(",")]
    return entries if all(map(_fair, entries)) else None


def _can_hide(line: str) -> bool:
    """Whether GitHub may see a fence, a comment or a tag here where `listed` does not."""
    odd = line.startswith("```") and (line[-1].isspace() or "`" in line.lstrip("`"))
    return odd or _HIDES.match(line) is not None


def _fair(entry: str) -> bool:
    """Whether an entry is one exact path, or a folder more than one deep that ends in `/`."""
    parts = entry.removesuffix("/").split("/")
    plain = not re.search(r"[*?\[\]\\]", entry) and not {"", ".", ".."} & {*parts}
    return plain and (len(parts) > 1 or not entry.endswith("/"))
