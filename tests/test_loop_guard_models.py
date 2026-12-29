"""Tests for the loop guard's notes on which models built and reviewed a pull request."""

import contextlib
import io
import unittest
from dataclasses import replace
from datetime import UTC, datetime
from types import SimpleNamespace
from typing import ClassVar
from unittest import mock
from urllib.parse import parse_qsl, unquote

from tools.loop import ask, cli, start, start_watch, story, tokens, wait
from tools.loop import roles as session
from tools.loop_guard import guard, roles, rules, turn
from tools.loop_guard.history import History
from tools.main_check import cards, change, github
from tools.main_check import settings as checked

from tests import test_card_374 as card
from tests import test_card_527 as here
from tests.test_loop_guard_rules import (
    CONFIG,
    HEAD,
    REPO,
    decide,
    main_has_not_moved,
    report_body,
    review_body,
    series,
    without,
)

OPENED = datetime(2026, 12, 23, tzinfo=UTC)
OPUS, OPUS_NAME = "claude-opus-5-6", "Claude Opus 5.6"
FABLE = "claude-fable-5-2"
OPUS_ID, FABLE_ID = f"anthropic/{OPUS}", f"anthropic/{FABLE}"
FORMS = (
    "an id such as `maker/model-1.2` or `model-1-2`, or a name such as `Model 1.2`, with its "
    "number and nothing else"
)


def malformed(kind, key):
    return rules.MALFORMED.format(kind=kind, key=key, want=FORMS)


def report(start=OPUS, model=OPUS):
    return report_body(model_start=start, model=model)


def review(start=FABLE, model=FABLE):
    return review_body("ready", "0", model_start=start, model=model)


class ModelNoteTests(unittest.TestCase):
    def assert_notes(self, expected, body, *reviews, **changes):
        """The notes are exactly these, and the labels and problems are as without the rule."""
        pull = series(*reviews, **({"body": body, "created_at": OPENED} | changes))
        decision = decide(pull)
        self.assertEqual(decision.notes, tuple(expected))
        before = decide(replace(pull, created_at=OPENED.replace(day=22, hour=23)))
        self.assertEqual((decision.labels, decision.problems), (before.labels, before.problems))

    def test_different_models_get_no_note(self):
        self.assert_notes([], report(), review())
        self.assert_notes([], report(OPUS, OPUS_NAME), review("Claude Fable 5.2"))

    def test_same_model_in_either_spelling(self):
        for one in (OPUS, OPUS_NAME):
            for other in (OPUS, OPUS_NAME):
                with self.subTest(report=one, review=other):
                    self.assert_notes([rules.SAME_MODEL], report(one, one), review(other, other))

    def test_versions_and_families_are_told_apart(self):
        for other in ("claude-opus-5", "claude-opus-5-5", "Claude Opus 6.6", "claude-sonnet-5-6"):
            with self.subTest(other):
                self.assert_notes([], report(), review(other, other))

    def test_dated_id_or_1m_suffix_is_the_plain_model(self):
        for written in (f"{OPUS}-20261101", f"{OPUS}[1m]", f"{OPUS}-20261101[1m]"):
            with self.subTest(written):
                self.assert_notes([], report(written, OPUS), review())
                self.assert_notes(
                    [rules.SAME_MODEL], report(written, written), review(OPUS_NAME, OPUS)
                )

    def test_dated_ids_of_different_models_are_told_apart(self):
        self.assert_notes([], report(), review("claude-opus-5-20261101", "claude-opus-5"))
        dated = "claude-opus-4-20250514"
        self.assert_notes([], report(dated, dated), review("claude-opus-4-1", "claude-opus-4-1"))

    def test_provider_and_model_from_any_maker(self):
        same = {
            OPUS: (
                "anthropic/claude-opus-5-6",
                "other-host/anthropic/Claude-Opus-5.6-20261101[1m]",
            ),
            "openai/gpt-6.1": ("other-host/GPT-6-1", "openai/gpt-6.1-2026-11-01", "openai/gpt_6.1"),
        }
        for one, others in same.items():
            for other in others:
                with self.subTest(one=one, other=other):
                    self.assertEqual(rules.model_of(one), rules.model_of(other))
                    self.assert_notes([rules.SAME_MODEL], report(one, one), review(other, one))
        self.assert_notes([], report(), review("openai/gpt-6.1", "openai/gpt-6.1"))
        self.assert_notes(
            [],
            report("openai/gpt-6", "openai/gpt-6"),
            review("openai/gpt-6-mini", "openai/gpt-6-mini"),
        )

    def test_a_dot_before_a_version_is_no_maker(self):
        names = [rules.model_of(f"any/{one}") for one in ("gpt.5", "gemini.5", "maker.gpt-5")]
        self.assertEqual(["gpt-5", "gemini-5", "gpt-5"], names)

    def test_a_name_that_can_become_another_model_or_is_not_whole_is_unreadable(self):
        for value in (
            "anthropic/opus-latest",
            "maker/model-6-latest-20261101",
            "some-host/claude-opus",
            "openai/",
            "/gpt-6.1",
            "a//gpt-6.1",
            "gpt--6",
            "gpt-6-",
            "6-codex",
            "g\u212apt-6",
            "x/" + "a1" * 49 + "a",
        ):
            with self.subTest(value):
                self.assertIsNone(rules.model_of(value))
        self.assertIsNotNone(rules.model_of("x/" + "a1" * 49))

    def test_every_maker_s_name_is_read_without_knowing_the_maker(self):
        for value, name in {
            "gpt-6.1": "gpt-6-1",
            "openai/gpt 6.1": "gpt-6-1",
            "Opus 5.6": "opus-5-6",
            "some-host/opus-5.6": "opus-5-6",
            "claude-opus-5.6": "claude-opus-5-6",
            "some-host/anthropic.claude-opus-5-6-v1:0": "claude-opus-5-6",
            "eu.anthropic.claude-opus-5-6-20261101-v1:0[1M]": "claude-opus-5-6",
            "gpt_6_20261101": "gpt-6",
            "local/llama:70b": "llama-70b",
            "x/a-v3.0": "a-v3",
            "Model 4.0": "model-4",
            "model-10": "model-10",
        }.items():
            with self.subTest(value):
                self.assertEqual(name, rules.model_of(value))

    def test_two_names_that_may_be_one_model(self):
        for one, other, wanted in (
            ("opus-5-6", OPUS, True),
            ("gpt-6-codex", "host/my-gpt-6-codex", True),
            ("gpt-6", "gpt-6-mini", False),
            ("gpt-6", "my-gpt-60", False),
            ("gpt-6", "mygpt-6", False),
            ("gpt-6", "", False),
            ("", "", False),
        ):
            with self.subTest(one=one, other=other):
                self.assertEqual(wanted, rules.may_be_one(one, other))
                self.assertEqual(wanted, rules.may_be_one(other, one))

    def test_model_that_changed_part_way(self):
        in_review, in_report = (
            rules.MODEL_CHANGED.format(kind=kind) for kind in ("loop-review", "loop-report")
        )
        self.assert_notes([in_report], report(OPUS, "Claude Opus 5.5"), review())
        self.assert_notes([in_review], report(), review(FABLE, "claude-fable-5"))
        self.assert_notes([in_review, rules.SAME_MODEL], report(), review(FABLE, OPUS))

    def test_missing_field(self):
        for key in ("model-start", "model"):
            with self.subTest(key):
                body = without(report(), key)
                self.assert_notes([malformed("loop-report", key)], body, review())
                body = without(review(), key)
                self.assert_notes([malformed("loop-review", key)], report(), body)

    def test_report_before_any_review(self):
        self.assert_notes([], report())
        self.assert_notes([malformed("loop-report", "model")], report(model="unknown"))

    def test_anything_else_in_the_value_is_unreadable(self):
        values = (
            "claude-opus-5-6 (started on claude-sonnet-5-6; switched before any code was written)",
            f"`{OPUS}`",
            "claude-opus-5-\u0666",
            f"{OPUS}[2m]",
            f"{OPUS} [1m]",
            f"{OPUS}[1m][1m]",
            f"{OPUS}[1m]-20261101",
            "",
        )
        for value in values:
            with self.subTest(value):
                self.assert_notes(
                    [malformed("loop-review", "model")], report(), review(OPUS, value)
                )

    def test_other_spellings_are_the_same_model(self):
        for value in (
            "Claude Opus 5-6",
            "claude-opus-5.6",
            "CLAUDE-OPUS-5-6",
            f"{OPUS}[1M]",
            f"{OPUS_NAME}[1m]",
            f"{OPUS_NAME}-20261101",
        ):
            with self.subTest(value):
                self.assert_notes([rules.SAME_MODEL], report(), review(OPUS, value))

    def test_a_shorter_name_or_a_broken_date_is_another_name(self):
        changed = rules.MODEL_CHANGED.format(kind="loop-review")
        self.assert_notes([changed, rules.SAME_MODEL], report(), review(OPUS, "Opus 5.6"))
        for value in (
            f"{OPUS}-2026110",
            f"{OPUS}-202611011",
            f"{OPUS}-12345678",
            f"{OPUS}-20261301",
            f"{OPUS}-2026-11-45",
            f"{OPUS}-20261101-20261101",
        ):
            with self.subTest(value):
                self.assert_notes([changed], report(), review(OPUS, value))

    def test_hostile_value_never_reaches_the_comment(self):
        hostile = "claude-opus-5-6 @everyone <img src=x> [ready](https://evil.example)"
        pull = series(review(hostile, hostile), body=report(hostile, hostile), created_at=OPENED)
        decision = decide(pull)
        expected = [
            malformed(kind, key)
            for kind in ("loop-review", "loop-report")
            for key in ("model-start", "model")
        ]
        self.assertEqual(decision.notes, tuple(expected))

    def test_newest_review_is_the_one_compared(self):
        first = review_body(blocking="1", model_start=OPUS, model=OPUS)
        self.assert_notes([], report(), first, review())

    def test_only_pull_requests_opened_after_the_set_time(self):
        self.assertEqual(CONFIG.exempt_before["model"], OPENED)
        early = datetime(2026, 12, 22, 23, 59, 59, tzinfo=UTC)
        self.assert_notes([], report_body(), review_body("ready", "0"), created_at=early)


def settings(apart="model", **models):
    models = (
        dict.fromkeys(roles.PLAN, "a/plan-1") | {"engineer": OPUS_ID, "reviewer": FABLE_ID} | models
    )
    lines = "".join(f'{role} = "{name}"\n' for role, name in models.items())
    return f'apart = "{apart}"\n[roles]\n{lines}'


class SettingsTests(unittest.TestCase):
    """What the card's own tests run as a program, here part by part."""

    def test_what_makes_the_file_unusable(self):
        for text, why in {
            "x": "it is not TOML",
            'apart = "model"': "its keys must be apart and roles",
            settings("off"): "apart must be one of model, maker, none",
            settings(judge="a/b-1"): "its roles must be planner, challenger, engineer, reviewer",
            settings(engineer="b-1"): "the engineer needs a readable maker/model",
            settings(engineer="a/b 1"): "the engineer needs a readable maker/model",
            settings().replace(f'"{OPUS_ID}"', "6"): "the engineer needs a readable maker/model",
        }.items():
            with self.subTest(why), self.assertRaises(roles.Unusable) as caught:
                roles.load(text)
            self.assertEqual(f"the settings cannot be used ({why})", str(caught.exception))

    def test_how_far_apart_a_pair_is(self):
        for apart, reviewer, found in (
            ("model", OPUS_ID, [roles.SAME_MODEL]),
            ("model", FABLE_ID, []),
            ("maker", OPUS_ID, [roles.SAME_MODEL, roles.SAME_MAKER]),
            ("maker", "host/eu.Anthropic.other-1", [roles.SAME_MAKER]),
            ("maker", "host/us-gov.anthropic.other-1-v1:0", [roles.SAME_MAKER]),
            ("maker", "openai/gpt-6", []),
            ("none", OPUS_ID, []),
        ):
            with self.subTest(apart=apart, reviewer=reviewer):
                chosen = roles.load(settings(apart, reviewer=reviewer))
                self.assertEqual(found, chosen.too_close("reviewer"))
        self.assertEqual([roles.SAME_MODEL], roles.load(settings()).too_close("planner"))

    def test_what_a_brief_says(self):
        block = f"\n\n```loop-start\nengineer: {OPUS_ID}\nreviewer: {FABLE_ID}\n```\n"
        pair = {"engineer": OPUS_ID, "reviewer": FABLE_ID}
        for first, role, models in (
            ("**Brief `brief-264-engineer-start-abc`**", "engineer", pair),
            ("**brief-264-engineer-r0**", "engineer", None),
            ("**brief-264-planner-start-abc**", "planner", {"planner": "", "challenger": ""}),
            ("**brief-264-r1**", "", None),
            ("**brief-264-engineering-r1**", "", None),
            ("brief-264-engineer-start-abc", "", None),
        ):
            with self.subTest(first):
                self.assertEqual(role, roles.brief_role(first + block))
                self.assertEqual(models, roles.recorded(first + block))
        self.assertIsNone(roles.recorded("**brief-264-engineer-start-abc**" + block * 2))

    def test_the_guard_s_notes(self):
        chosen, blocks = roles.load(settings()), {"loop-report": {"model": FABLE}}
        blocks["loop-review"] = {"model": "Claude Fable 5.2"}
        wanted = roles.NOT_CHOSEN.format(kind="loop-report", role="engineer", unusable="")
        self.assertEqual([wanted], roles.notes(blocks, chosen, lambda block: ""))
        self.assertEqual([], roles.notes({"loop-report": {"model": "best"}}, chosen, str))
        now = " Now the settings cannot be used (x)."
        wanted = [
            roles.NOT_CHOSEN.format(kind=kind, role=role, unusable=now)
            for kind, role in (("loop-report", "engineer"), ("loop-review", "reviewer"))
        ]
        self.assertEqual(wanted, roles.notes(blocks, roles.Unusable("x"), lambda block: ""))

    def test_a_stranger_s_record_chooses_nothing(self):
        text = "**brief-264-engineer-start-abc**\n\n```loop-start\nengineer: x/other-9\n```\n"
        link = "https://github.com/a/b/issues/264#issuecomment-7"
        blocks = {"loop-report": {"model": "other-9", "brief": link}}
        for author, count in ((CONFIG.agent_authors[0], 0), ("stranger", 1)):
            with self.subTest(author):
                brief = rules.Entry(author, OPENED, text)
                notes = guard.model_notes(blocks, CONFIG, {7: brief}.get)
                self.assertEqual(count, len(notes))

    def test_an_older_pull_request_has_no_models_to_judge(self):
        for opened, kinds in ((OPENED, 2), (OPENED.replace(day=22), 0)):
            with self.subTest(opened):
                pull = series(review(), body=report(), created_at=opened)
                self.assertEqual(kinds, len(decide(pull).blocks))

    def test_a_card_s_own_name_for_either_role_must_be_the_settings_one(self):
        chosen = roles.load(settings())
        plain = {"engineer": "settings", "reviewer": "settings"}
        for named, reasons in (
            ({}, []),
            ({"engineer": OPUS, "reviewer": FABLE}, []),
            ({"engineer": "openai/gpt-7"}, ["not the settings' model"]),
            ({"reviewer": "openai/gpt-7"}, ["not the settings' model"]),
        ):
            with self.subTest(named):
                card = SimpleNamespace(
                    block=plain | named, chosen=lambda chosen=chosen: chosen, pair=roles.BUILD
                )
                found = start.Card.models.func(card)
                self.assertEqual((chosen.pair("engineer"), reasons), found)

    def test_a_session_hears_every_reason(self):
        def ask(own, text="**brief-264-engineer-r0**", **chosen):
            comment = {"user": {"login": CONFIG.agent_authors[0]}, "body": text}
            comment["created_at"] = "2026-12-26T00:00:00Z"
            desk = SimpleNamespace(
                records=SimpleNamespace(one=lambda what, path: comment),
                config=CONFIG,
                roles_as_of=lambda moment: roles.load(settings(**chosen)),
            )
            return session.check(desk, SimpleNamespace(role="engineer", brief=7, model=own))

        self.assertEqual(("yes:", f"engineer {OPUS_ID}, reviewer {FABLE_ID}"), ask(OPUS))
        both = f"not the model chosen for the engineer ({OPUS_ID}); {roles.SAME_MODEL}"
        self.assertEqual(("no:", both), ask(FABLE, reviewer=OPUS_ID))
        half = f"**brief-264-engineer-start-a**\n\n```loop-start\nengineer: {OPUS_ID}\n```\n"
        self.assertEqual(("no:", "the start record does not name both models"), ask(OPUS, half))

    @card.posix_only
    def test_a_record_whose_models_were_changed_stops_the_loop(self):
        case = card.CardTests()
        self.addCleanup(case.doCleanups)
        for role, name in {"engineer": card.ONE, "reviewer": card.TWO}.items():
            with self.subTest(role):
                world = card.World()
                record = case.record(world)
                self.assertIn(f"\n{role}: {name}\n", record["body"])
                kept = world.data["comments"][str(card.cards.ISSUE)][-1]
                self.assertEqual(record["id"], kept["id"])
                kept["body"] = record["body"].replace(f"{role}: {name}", f"{role}: x/other-9")
                said = case.run_it(world, "still", str(record["id"]))
                self.assertEqual("stop: the record is not what the card says", said.lines[0])

    def test_the_note_on_a_card_that_did_not_start_keeps_the_real_reason(self):
        for merged, block in ((True, {}), (False, {"engineer": "settings"})):
            with self.subTest(merged=merged):
                it = SimpleNamespace(
                    pull={"merged": merged, "number": 9},
                    block=block,
                    merge="abc",
                    settled=merged,
                    happened="was merged as abc",
                    only="not only a card",
                    reasons=lambda: ["the card is incomplete"],
                    reasons_to_wait=lambda: [],
                )  # to ask it for its models is an error
                self.assertIn(
                    "Why: the card is incomplete. `tools", start_watch._why(it, "engineer")
                )

    def test_the_count_knows_every_form_of_a_chosen_name(self):
        for name, shown in {
            "acme/zeta-7[1m]": "zeta-7-1m",
            "acme/eu.acme.zeta-7-v1:0": "eu-acme-zeta-7-v1-0",
            "host/acme.zeta-7": "acme-zeta-7",
        }.items():
            chosen = roles.load(settings(engineer=name))
            with (
                self.subTest(name),
                mock.patch.object(guard, "chosen_models", return_value=chosen),
            ):
                self.assertEqual(shown, tokens._chosen()["zeta-7"])
                self.assertIsNotNone(rules.model_of(shown))


class RequestTests(unittest.TestCase):
    """A pull request that only asks for a plan (work/418/card.md)."""

    BODY = "Refs #264 (asks for a plan; nothing is built)\n\nWords.\n"
    FILE: ClassVar = {"filename": "work/plans/264.md", "status": "added"}

    def test_what_is_a_request(self):
        for body, files, wanted in (
            (self.BODY, [self.FILE], True),
            (self.BODY, [self.FILE | {"status": "modified"}], True),
            (self.BODY, [self.FILE | {"status": "removed"}], False),
            (self.BODY, [self.FILE | {"status": "renamed", "previous_filename": "a"}], False),
            (self.BODY, [], False),
            (self.BODY, [self.FILE] * 2, False),
            (self.BODY.replace("264", "265"), [self.FILE], False),
            (f" {self.BODY}", [self.FILE], False),
            (self.BODY.replace("built)", "built) x"), [self.FILE], False),
            ("", [self.FILE], False),
        ):
            with self.subTest(body=body, files=files):
                self.assertIs(wanted, rules.is_request(body, files))

    def test_what_the_guard_says_of_it(self):
        def look(*reviews):
            pull = series(*reviews, body=self.BODY, created_at=OPENED, request=True)
            history = History(main_has_not_moved)
            return pull, rules.decide(pull, CONFIG, REPO, {}.get, history)

        note = rules.PLAN_REQUEST.format(issue=264)
        pull, found = look()
        self.assertEqual((frozenset(), (), (note,), ""),
                         (found.labels, found.problems, found.notes, found.waits_for))  # fmt: skip
        self.assertTrue(rules.is_request_reviewed(pull, CONFIG))
        pull, found = look(review_body("changes", "1"))
        self.assertEqual({"loop:round-1"}, found.labels)
        self.assertEqual(rules.WAITS_FOR_REVIEW, found.waits_for)
        self.assertFalse(rules.is_request_reviewed(pull, CONFIG))
        self.assertTrue(rules.is_request_reviewed(look(review_body("ready", "0"))[0], CONFIG))

    def test_the_owner_s_own_request_for_changes_waits_for_a_new_version(self):
        owner = next(one for one in CONFIG.trusted_authors if one not in CONFIG.agent_authors)
        for commit, wanted in ((HEAD, False), ("b" * 40, True)):
            asked = rules.Entry(owner, OPENED, "", commit, state="CHANGES_REQUESTED")
            pull = series(body=self.BODY, reviews=(asked,))
            self.assertIs(wanted, rules.is_request_reviewed(pull, CONFIG))


class InPlaceTests(unittest.TestCase):
    """#527's cases that its card's own tests leave open. They ask the same made-up GitHub, but in
    this process, so that coverage and mutation see them."""

    def setUp(self):
        self.assigned = []

    def run_in(self, world, main, *words):
        """The exit code and what was said. What is posted stays in the world."""
        data = world.data

        def get(reader, path):
            whole, _, text = f"{reader.repository}/{path}".partition("?")
            query = dict(parse_qsl(text))
            page, size = int(query.pop("page", 1)), int(query.pop("per_page", 30))
            place = unquote(whole).removeprefix(here.cards.REPO).strip("/")
            try:
                found = here.GitHub(data, []).answer(place, query)
            except here.cards.NoAnswer as error:
                raise wait.ReadError(f"HTTP {error.status}") from None
            if isinstance(found, dict) and "whole" in found:
                return found["whole"]
            return found[(page - 1) * size : page * size] if isinstance(found, list) else found

        def call(_, path, method="", given=None):
            if not method:
                return {"login": data["login"]}
            number = int(path.partition("/")[0])
            if path.endswith("/assignees"):
                self.assigned.append((method, number))
                return {}
            at = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
            return world.comment(data["login"], given["body"], at, on=number)

        said = io.StringIO()
        with (
            mock.patch.object(wait.Reader, "get", get),
            mock.patch.object(ask.Desk, "call", call),
            contextlib.redirect_stdout(said),
        ):
            code = main([str(word) for word in words])
        return code, said.getvalue()

    def start(self, world, role="engineer", model=OPUS):
        words = ("card", here.CARD_PULL, "--role", role, "--model", model, "--post")
        return self.run_in(world, start.main, *words)

    def watch(self, world):
        world.data["login"] = CONFIG.comment_author
        before = {number: len(found) for number, found in world.data["comments"].items()}
        said = self.run_in(world, start.main, "watch", "--post")
        notes = [
            one["body"]
            for number, found in world.data["comments"].items()
            for one in found[before.get(number, 0) :]
        ]
        return said, notes

    def started(self, *roles_too):
        world = here.World()
        for role, model in (("engineer", OPUS), ("reviewer", here.cards.FABLE)):
            if role in ("engineer", *roles_too):
                self.assertEqual(0, self.start(world, role, model)[0])
        return world, world.data["comments"][str(here.ISSUE)][0]

    def test_a_build_has_to_close_the_issue_of_its_card(self):
        for line, starts in (
            ("Closes #360", True),
            ("Resolves #360 at last", True),
            ("Closes #12, Refs #360", False),
            ("Closes #3600 not #360", False),
            ("Refs #360", False),
        ):
            with self.subTest(line):
                text = here.CARD_HERE.replace("first-line: Closes #360", f"first-line: {line}")
                code, said = self.start(here.World(text))
                self.assertEqual(0 if starts else 4, code, said)
                if not starts:
                    self.assertEqual("no start: its build leaves the issue open\n", said)

    def test_the_record_names_one_version_and_where_to_build_it(self):
        world, record = self.started()
        block = rules.blocks_in(record["body"], "loop-start")[0]
        self.assertEqual((here.FINAL, here.FINAL), (block["approved"], block["merge"]))
        self.assertEqual(("Ryan", None), (block["approved-by"], block.get("merged-by")))
        self.assertIn(f"Build it in PR #{here.CARD_PULL}, on its own branch.", record["body"])
        again = f"no start: already started ({record['html_url']})\n"
        self.assertEqual((4, again), self.start(world))
        still = self.run_in(world, start.main, "still", record["id"])
        self.assertEqual((0, f"go on: {record['html_url']}\n"), still)

    def test_what_stops_a_start_or_a_build(self):
        def said(change, **files):
            world = here.World()
            if files:
                world.pushed(here.BUILT, 40, **files)
            change(world)
            return self.start(world)

        def fork(world):
            world.pull["head"]["repo"] = {"full_name": "a/b"}

        nothing = (3, "not yet: not approved\n")
        for line, wanted, found in (
            ("no approval", nothing, said(lambda world: world.reviews.pop())),
            ("taken back", nothing, said(lambda world: world.event(world.reviews[-1]))),
            ("dismissed by a push", 0, said(lambda world: world.event(world.reviews[-1], "c"))[0]),
            ("card changed", (4, "no start: changed since the approval\n"),
             said(lambda world: None, card=here.CARD_HERE + "more\n")),
            ("tests changed", (4, "no start: changed since the approval\n"),
             said(lambda world: None, tests="other")),
            ("a cut list", 6, said(lambda world: world.data.update(truncated=True))[0]),
            ("a fork", 6, said(fork)[0]),
        ):  # fmt: skip
            with self.subTest(line):
                self.assertEqual(wanted, found)

    def test_a_build_may_take_the_marks_off_and_not_touch_the_card(self):
        for files, wanted in (
            ({}, "go on: "),
            ({"card": here.CARD_HERE + "more\n"}, "stop: changed since the approval\n"),
        ):
            with self.subTest(files):
                world, record = self.started()
                world.builds(record["html_url"], **files)
                said = self.run_in(world, start.main, "still", record["id"])[1]
                self.assertTrue(said.startswith(wanted), said)

    def test_the_owner_is_told_what_is_missing_and_only_once(self):
        world = here.World()
        world.pull["draft"] = True
        said, notes = self.watch(world)
        self.assertEqual((0, "told: nothing started (#360)\n"), said)
        self.assertIn(f"holds a card that was approved as {here.FINAL}, and has no", notes[0])
        self.assertIn("Why: `Ready for review` is not pressed on it.", notes[0])
        self.assertEqual([("POST", here.ISSUE)], self.assigned)
        self.assertEqual([], self.watch(world)[1])

    def test_an_approval_that_a_push_crossed_is_told_once_on_the_pull_request(self):
        world = here.World()
        world.pushes[0]["after"] = here.BUILT
        said, notes = self.watch(world)
        self.assertEqual((0, f"told: approve again (PR #{here.CARD_PULL})\n"), said)
        self.assertEqual(
            [f"{ask.NOTE}approve again {here.FINAL} -->\n**Approve again.** "
             f"{start_watch.CROSSED}\n"], notes
        )  # fmt: skip
        self.assertEqual([("POST", here.CARD_PULL)], self.assigned)
        self.assertEqual([], self.watch(world)[1])

    def test_a_stopped_build_is_told_with_a_restart_that_works(self):
        for card_text in (here.CARD_HERE, here.CARD_HERE.replace("approved", "merged")):
            with self.subTest(card_text):
                world, record = self.started("reviewer")
                world.builds(record["html_url"], card=card_text)
                words = f"BUILD ENDED {record['id']}: it changed its card"
                world.comment(here.AGENT, words, world.at(7200))
                said, notes = self.watch(world)
                self.assertEqual("told: the loop stopped (#360)\n", said[1])
                again = f"close PR #{here.CARD_PULL}, and approve a new version of the card in"
                self.assertIn(f"To start again, {again} another.", notes[0])

    def test_a_finished_build_is_no_news_and_a_card_merged_alone_is(self):
        for built, wanted in (
            (True, "nothing to tell: every card is as it should be\n"),
            (False, "told: nothing started (#360)\n"),
        ):
            with self.subTest(built=built):
                world = here.World()
                if built:
                    world.builds("x")
                tree = world.data["trees"][world.pull["head"]["sha"]]
                world.data["trees"][here.cards.MERGE] = tree
                world.data["main"].insert(0, here.cards.MERGE)
                world.pull |= {"state": "closed", "merged": True, "merged_at": world.at(600)}
                world.pull |= {"merged_by": here.cards.user(here.OWNER)}
                world.pull |= {"merge_commit_sha": here.cards.MERGE, "closed_at": world.at(600)}
                self.assertEqual(wanted, self.watch(world)[0][1])

    def test_the_story_keeps_the_two_approvals_apart(self):
        world = here.World()
        world.builds("x")
        named = {"number": here.CARD_PULL, "html_url": world.pull["html_url"]}
        named["pull_request"] = {"url": world.pull["url"]}
        event = {"event": "cross-referenced", "actor": here.cards.user(here.AGENT)}
        event |= {"created_at": world.at(-900), "source": {"type": "issue", "issue": named}}
        world.data["timeline"][str(here.ISSUE)] = [event]

        def told():
            lines = self.run_in(world, story.main, here.ISSUE)[1].splitlines()
            return [line for line in lines if line.startswith("Approval to ")][:2]

        plan, merge = told()
        self.assertIn(f"yes, {here.OWNER} approved the card in PR #377 at ", plan)
        self.assertIn(f"commit {here.FINAL[:7]}, which is not approval of its build", plan)
        self.assertTrue(
            merge.startswith("Approval to merge: missing, PR #377, not merged yet, says Closes")
        )
        world.says("CHANGES_REQUESTED", here.BUILT, 250)
        self.assertTrue(
            told()[0].endswith("no version of its card stands approved, says Closes #360")
        )

    def test_the_wait_for_a_build_leaves_out_a_pull_request_of_the_card_alone(self):
        for built, options, wanted in ((False, ("--built",), 3), (False, (), 0),
                                       (True, ("--built",), 0)):  # fmt: skip
            with self.subTest(built=built, options=options):
                world = here.World()
                if built:
                    world.builds("x")
                head = world.pull["head"]["sha"]
                block = f"```loop-report\nissue: 360\nround: 0\nhead: {head}\n```\n"
                world.pull["body"] = f"Refs #360\n\n{block}"
                words = ("head", "--issue", 360, "--since", world.at(0)[:16], "--until")
                words = (*words, world.at(60)[:16], "--round", 0, *options)
                self.assertEqual(wanted, self.run_in(world, cli.main, *words)[0])

    def test_the_owners_next_step_for_a_card_that_is_built_here(self):
        base = turn.Facts(version=HEAD, decider="main-check", said=turn.WAITING, reviewed=True,
                          holds_main=True, checks_passed=True, approved=False, draft=True,
                          question=False, decision=False, plan=True)  # fmt: skip
        press = "press `Ready for review`, which starts its build here; do not merge a card"
        for approved, draft, line in (
            (False, True, f"{turn.HIS} approve this version of the card, then {press}"),
            (True, True, f"{turn.HIS} {press}"),
            (True, False, f"{turn.NOT_HIS} waiting for its build to start"),
        ):
            with self.subTest(approved=approved, draft=draft):
                facts = replace(base, approved=approved, draft=draft)
                now = turn.work_out(facts, datetime.now(UTC))
                self.assertEqual(f"{line} ({HEAD[:7]}).", now.line)
                self.assertEqual((not approved or draft, False), (now.his, now.stuck))

    def test_main_check_holds_a_build_to_the_version_that_a_person_approved(self):
        case = here.CheckTests()
        case.setUp()
        self.addCleanup(case.doCleanups)
        file = case.repo.root / "settings.toml"
        file.write_text(here.base.SETTINGS + case.SETTINGS, encoding="utf-8")
        own = checked.load(file)

        def compared(commit, spoil=lambda host: None):
            host = case.host(commit)
            spoil(host)
            env = {"GITHUB_API_URL": host.address, "GITHUB_REPOSITORY": here.base.REPOSITORY}
            hub = github.GitHub(env | {"GITHUB_TOKEN": here.base.READ_KEY})
            one = change.Change(case.repo.root, case.repo.main, commit)
            pull = hub.pulls(commit, own.branch)[0]
            return cards.compare(own, own.cards, one, pull, hub)

        alone = compared(case.plan)
        words = "only the card of #90, and nothing is built"
        self.assertEqual((words, True, True), (alone.words, alone.waits, alone.unbuilt))
        kept = compared(case.built(code="2\n"))
        by = f"as {here.base.PERSON} approved it here in {case.plan[:7]}"
        title = f"Compared with card #90, {by}: `{here.lists.TITLE}`"
        self.assertEqual(("card #90 names every file", (title,), False, "#90"), kept[:4])
        for files, words, line in (
            ({"checks": "x"}, "card #90 names every file, whose tests changed since",
             f"- not as approved: `{case.CHECKS}` (changed)"),
            ({"card": case.text + "x\n"}, "CARD NOT AS APPROVED #90; card #90 names every file",
             f"- not as approved: `{case.PLAN}` (changed)"),
        ):  # fmt: skip
            with self.subTest(words):
                said = compared(case.built(code="2\n", **files))
                self.assertEqual((words, (title, line), True), said[:3])

        built = case.built(code="2\n")
        none = "no version of #90's card stands approved in this pull request"
        for spoil in (
            lambda host: host.reviews.clear(),
            lambda host: host.reviews[0].update(user={"login": here.base.AGENT}),
            lambda host: host.timeline[0]["dismissed_review"].update(dismissal_commit_id=None),
            lambda host: host.timeline[0]["dismissed_review"].update(state="changes_requested"),
        ):
            self.assertEqual(f"no card to compare with ({none})", compared(built, spoil).words)
        for why, spoil in {
            "GitHub does not say what a dismissed review was": lambda host: host.timeline.clear(),
            "the push log does not go back to the approval": lambda host: host.pushes.clear(),
            "the push log and the approval of the card name different commits": lambda host: (
                host.pushes[0].update(after=built)
            ),
            "the push log of another repository's branch is not read": lambda host: host.pulls[0][
                "head"
            ].update(repo=None),
        }.items():
            with self.subTest(why), self.assertRaises(checked.Trouble) as raised:
                compared(built, spoil)
            self.assertEqual(why, str(raised.exception))

    def test_the_line_for_cards_built_in_place_is_one_exact_line_or_left_out(self):
        case = here.CheckTests()
        case.setUp()
        self.addCleanup(case.doCleanups)
        file = case.repo.root / "settings.toml"
        for value, wanted in (("", ""), (f'in_place = "{here.HERE}"', here.HERE)):
            file.write_text(f"{here.base.SETTINGS}{here.lists.CARDS}{value}\n", encoding="utf-8")
            self.assertEqual(wanted, checked.load(file).cards.in_place)
        for value in ('""', '" x"', "7", '"a\\nb"'):
            text = f"{here.base.SETTINGS}{here.lists.CARDS}in_place = {value}\n"
            file.write_text(text, encoding="utf-8")
            with self.subTest(value), self.assertRaises(checked.Trouble):
                checked.load(file)


if __name__ == "__main__":
    unittest.main()
