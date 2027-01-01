"""The card for issue #579 (work/579/card.md), as tests. The marked ones fail today, because no
page says where to keep a project's secrets, and neither `clerk init` nor `clerk doctor` says that
Clerk cannot see it. The marks come off in the pull request that builds it.

What the pages say is fixed here word for word, and not by phrases: a sentence beside a phrase can
turn it round. Clerk runs in a process of its own. Only the test that runs the page's own shell
line needs a POSIX shell, so it does not run on Windows. No test reaches a code host."""

import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path

from tests.helpers import SH, TempRepo

HERE = Path(__file__).parent.parent
PAGE, MODEL = "docs/how-to/keep-secrets-from-branches.md", "docs/explanation/threat-model.md"
URL = "https://clerk-of-works-org.github.io/clerk-of-works/how-to/keep-secrets-from-branches/"
CANNOT_SEE = "Clerk cannot see how your code host stores them"
WHERE = f"read where to keep them: {URL}"
POINT = f"  - Secrets may be read by a branch: {CANNOT_SEE}. Next: {WHERE}"
LINE = f"info secrets that a branch can read: {CANNOT_SEE}; {WHERE}"
# ruff: noqa: E501
# The whole page, front matter and all. Line ends and the width of a table's columns are free.
BODY = """\
---
title: "Keep secrets from branches"
description: "Keep a project's secrets where an agent's branch cannot read them, and see that it holds."
icon: lucide/key-round
---

**An agent that can push a branch can read a repository secret.** A workflow on that branch runs at the push, before anybody approves or merges it. Clerk names the changed workflow, and cannot stop the run. Do this before you let an agent push.

Clerk cannot see how your code host stores secrets, so no check of Clerk's covers this page.

## GitHub

Keep each secret in an environment that only your main branch may use. In [a trial](https://github.com/clerk-of-works-org/clerk-of-works/issues/579) on 30 December 2026, on a public repository, a person set this up and an agent's branch got nothing. Nobody had clicked through the steps as they are written here when this page was written, and names in the menus may differ.

You need to be an administrator of the repository. No agent may be one, and an agent that works with your own login is one.

1. Open **Settings**, **Environments**, **New environment**, and name it, such as `production`.
2. Under **Deployment branches and tags**, choose **Selected branches and tags** and add one branch rule, with the name of your main branch, such as `main`. Do not choose **Protected branches only**: while no branch has a protection rule, it lets every branch in.
3. Where the secret was issued, make a new value. Add it under **Environment secrets**. Any branch could read the old value.
4. In the workflow, add `environment: production` to the job that needs the secret. Let that job run on your main branch only, such as with `if: github.ref == 'refs/heads/main'`, as GitHub refuses it on any other. Merge this, and see that the job works.
5. Open **Settings**, **Secrets and variables**, **Actions**, and delete the repository secret. Look at the organisation's secrets there too: a branch can read each one that is shared with this repository.
6. Where the secret was issued, cancel the old value. Until then, whoever read it can still use it.
7. Protect your main branch: a pull request and a person's approval for every change. Whoever can push to it can read the secret.

If tests on branches need a secret, give them one of their own that opens nothing of value, and treat it as read.

Which repositories have this, as a web search quoted GitHub's documentation on 1 January 2027. The pages themselves could not be opened.

| Repository | Plan                    | Environments with a branch rule |
| ---------- | ----------------------- | ------------------------------- |
| Public     | Every current plan      | Yes                             |
| Private    | Free                    | No                              |
| Private    | Pro, Team or Enterprise | Yes                             |

If yours has none, keep the secret out of GitHub, and run the job that needs it where no branch's workflow can.

## See that it holds

Use a made-up secret, never a real one. First add `TRY_SECRET` to the environment, with any made-up value.

1. On a new branch, add `.github/workflows/secret-try.yml` and push it:

    ```yaml
    name: secret-try
    on: push
    permissions: {}
    jobs:
      asks:
        runs-on: ubuntu-latest
        environment: production
        env:
          VALUE: ${{ secrets.TRY_SECRET }}
        steps:
          - run: if [ -n "$VALUE" ]; then echo "there"; else echo "empty"; fi
      does-not-ask:
        runs-on: ubuntu-latest
        env:
          VALUE: ${{ secrets.TRY_SECRET }}
        steps:
          - run: if [ -n "$VALUE" ]; then echo "there"; else echo "empty"; fi
    ```

2. On the branch, GitHub must refuse to start `asks`, and `does-not-ask` must say `empty`. If either says `there`, a branch can read the secret.
3. **The control:** merge it. On your main branch, `asks` must say `there`. If it says `empty`, the secret is not in the environment, and the second step showed nothing. GitHub may list this run as a deployment.
4. Delete the file, the branch and `TRY_SECRET`.

This shows that the environment holds. It says nothing of your real secrets: under **Settings**, **Secrets and variables**, **Actions**, none of their names may be left among the repository's or the organisation's secrets.

## GitLab

Not tried. As a web search quoted GitLab's documentation: a CI/CD variable marked **Protect variable** reaches only pipelines on protected branches and tags. Merge request pipelines can be allowed to read it too, if the source and the target branch are both protected. **Masked** only hides a value in the log, and keeps it from no branch.

## Azure DevOps

Not tried. As a web search quoted Microsoft's documentation: put the secret in a variable group, and add the check **Branch control** to that group, with your main branch as the only one allowed. The pipeline then has to name the group. Such a check is set on the website and not in the pipeline's file, so a branch cannot take it out.

## Clerk's own key

Only a pipeline that installs Clerk from a private copy has `CLERK_SSH_KEY`. It has to run on branches, so leave the key where they can read it: in no environment for the main branch, not with **Protect variable** on GitLab, and not behind **Branch control** on Azure DevOps. Where the key comes empty, as for a pull request from a fork, the pipeline that Clerk wrote installs the public Clerk and does not say so. Treat the key as read by every branch:

- Let it read that one copy, and write nothing. A deploy key without write access does both.
- Keep nothing in that copy but Clerk.
- Or use no key: point pip at a package mirror, as [Work on a restricted network](work-on-a-restricted-network.md#install-the-clerk-in-ci-from-a-private-mirror) says.

## What this does not do

- **It does not hold once a change is merged.** A workflow on your main branch can use the secret, so review every change to a workflow.
- **It does not cover a workflow on your main branch that runs a branch's code,** such as one on `pull_request_target` or `workflow_run`. That code runs beside the secret.
- **It does not cover access without a stored secret,** such as a cloud role that trusts the whole repository, or a key that lies on your own runner. Limit the role to your main branch, and keep keys off such a runner.
- **It does not cover the `GITHUB_TOKEN` that each run gets.** A branch's workflow can ask for more rights for it.
- **It does not stop an agent sending out what it can already read,** such as a key on its own machine.
"""
CHANGELOG = "- **A page on where to keep a project's secrets, because an agent that can push a branch can read a repository secret.** [Keep secrets from branches](https://clerk-of-works-org.github.io/clerk-of-works/how-to/keep-secrets-from-branches/) gives the steps on GitHub and a try that shows whether they hold. `clerk init --ci` and `clerk doctor` now say that Clerk cannot see how secrets are stored, and link to it (#579)."
# The lines that change on the page on what Clerk protects, whole. Every other line stays as it was
# when the card was written: OTHERS is their SHA-256, so that no limit is cut to make room.
HELD = (
    "- **(tried)**: run with Clerk from main, on 27 and 28 December 2026, on Linux; the repository secret, in a trial on 30 December 2026 (#579).",
    "- **Keep secrets away from branch jobs.** [Let only main read them](../how-to/keep-secrets-from-branches.md). Clerk's key stays readable: make it read-only, and let it open nothing else. (not tried)",
    "How it is known:",
    'description: "What the clerk protects, trusts and does not claim."',
    "- **Make the clerk a required check.** Without that, a failing check is [only a report](../how-to/make-the-check-required.md). (read)",
    "| **Secrets** | A commit that adds a key it recognises is refused. If the hook did not run, the check of the branch fails. | A key that a later commit took out passes. So does a line with a comment that allows it, which is named. An agent that can push a branch can read a repository secret. (tried) |",
)
OTHERS = "7652598e8563338b6c43c7679928f088a12a1bc266f692acf834b597909fbfdd"
# Each line that changes on the other pages, whole, and the new entry of the list.
LINES = (
    (
        "docs/how-to/work-on-a-restricted-network.md",
        "3. In your project, add the contents of `clerk-ci` as a secret called `CLERK_SSH_KEY`: a repository secret on GitHub, a masked CI/CD variable on GitLab, or a secret pipeline variable on Azure DevOps. Every branch can read it, so let it open nothing but that copy, and do not limit it to your main branch: see [Clerk's own key](keep-secrets-from-branches.md#clerks-own-key).",
    ),
    (
        "docs/how-to/set-up-a-project.md",
        "The GitLab and Azure templates have not yet been run on those platforms by this project. Their tests run each check script under the platform's shell, but check the result of your first run. The pipeline stays on the version of Clerk that wrote it: [Your pipeline](install.md#your-pipeline) says how to move to a newer one. Then [make the check required](make-the-check-required.md), or a failing check does not stop a merge. Before an agent pushes a branch, [keep your project's secrets from branches](keep-secrets-from-branches.md): Clerk cannot see how they are stored. See [Show findings in CI](show-findings-in-ci.md) for what each platform displays.",
    ),
    (
        "docs/reference/commands.md",
        "| `clerk init --ci github` | Also adds a pipeline: `github`, `gitlab` or `azure`. The GitHub and Azure files name your main branch, or `main` if Clerk cannot tell, and `clerk init` then says so. It also says that Clerk cannot see how secrets are stored. The GitLab and Azure templates have not yet been run on those platforms by this project |",
    ),
    (
        "docs/reference/commands.md",
        "| `clerk doctor` | Shows what is set up or missing: whether commits are checked, a pipeline runs the clerk, hooks find it, and a new release is out. It cannot see how secrets are stored, and says where to keep them |",
    ),
)
ENTRY = "- :lucide-key-round:{ .lg .middle } **[Keep secrets from branches](keep-secrets-from-branches.md)** --- Where to store a project's secrets, because an agent's branch can read a repository secret."
PROMISES = re.compile(
    r"\bclerk (?:\w+ )?(?:protects|keeps|makes|secures|guards) [^.|]*\bsecrets?\b|"
    r"\bsecrets? (?:is|are|stays?) (?:now )?(?:safe|secure|protected)\b",
    re.I,
)


def read(name: str) -> str:
    path = HERE / name
    return path.read_text(encoding="utf-8") if path.is_file() else ""


def flat(text: str) -> str:
    """The words with their marks. A line end is a space, and a table's columns have no width."""
    text = re.sub(r"-{3,}", "---", text)
    return re.sub(r"\s+", " ", text).strip()


def part(text: str, heading: str) -> str:
    found = re.search(rf"^## {re.escape(heading)}\n(.*?)(?=^## |\Z)", text, re.M | re.S)
    return flat(found[1]) if found else f"no part called {heading}"


class Card(unittest.TestCase):
    maxDiff = None

    def clerk(self, root: Path, *words: str) -> list[str]:
        """What a person sees, without what says that an agent or CI started it."""
        ours = ("CLAUDE", "CLERK", "GITHUB", "CI", "GIT_", "AI_AGENT")
        env = {k: v for k, v in os.environ.items() if not k.startswith(ours)}
        env |= {"PYTHONPATH": str(HERE / "src"), "CLERK_NO_UPDATE_CHECK": "1", "PYTHONUTF8": "1"}
        done = subprocess.run(
            (sys.executable, "-m", "clerk_of_works", *words),
            cwd=root, env=env, stdin=subprocess.DEVNULL, capture_output=True, timeout=120,
        )  # fmt: skip
        said = done.stdout.decode() + done.stderr.decode()
        self.assertEqual(done.returncode, 0, said)
        return said.splitlines()

    def project(self) -> Path:
        repo = TempRepo()
        self.addCleanup(repo.__exit__)
        return repo.root

    def on_secrets(self, said: list[str]) -> list[str]:
        """Each line that names secrets, but for the one of today on gitleaks."""
        return [ln for ln in said if "secret" in ln.lower() and not ln.startswith("info gitleaks")]

    def same_part(self, heading: str, why: str) -> None:
        self.assertEqual(part(read(PAGE), heading), part(BODY, heading), why)


class CommandTests(Card):
    @unittest.expectedFailure
    def test_init_with_a_pipeline_says_that_clerk_cannot_see_the_secrets(self):
        for host in ("github", "gitlab", "azure"):
            with self.subTest(host):
                root = self.project()
                for time in ("first", "second"):
                    said = self.clerk(root, "init", "--agents", "claude", "--ci", host)
                    last = "\n".join(said).partition("\nNot protected yet:\n")[2].splitlines()
                    self.assertEqual(last[-1:], [POINT], f"card, What Clerk says: {time} run")
                    self.assertEqual(said.count(POINT), 1, "card, What Clerk says: once")
        for more in ((), ("--dry-run", "--ci", "github")):
            with self.subTest(more):
                said = self.clerk(self.project(), "init", "--agents", "claude", *more)
                self.assertNotIn("ecrets may be", "\n".join(said), "card, What Clerk says")

    @unittest.expectedFailure
    def test_n1_doctor_says_it_as_information_with_or_without_a_pipeline(self):
        flow = ".github/workflows/ci.yml"
        for setup, text in (
            ((), ""),
            (("init", "--agents", "claude"), ""),
            (("init", "--ci", "github"), ""),
            ((), "jobs: {deploy: {environment: production, steps: [{run: clerk check}]}}\n"),
        ):
            with self.subTest(setup=setup, text=text):
                root = self.project()
                if setup:
                    self.clerk(root, *setup)
                if text:
                    (root / flow).parent.mkdir(parents=True)
                    (root / flow).write_text(text, encoding="utf-8")
                said = self.clerk(root, "doctor")
                self.assertEqual(self.on_secrets(said), [LINE], "N1 and card, What Clerk says")
                [pipeline] = [n for n, ln in enumerate(said) if "a pipeline runs clerk" in ln]
                self.assertGreater(said.index(LINE), pipeline, "card, What Clerk says: its place")
        with tempfile.TemporaryDirectory() as folder, self.subTest("no git repository"):
            said = self.clerk(Path(folder), "doctor")
            self.assertEqual(self.on_secrets(said), [], "N1 and card, What Clerk says: silent")


class PageTests(Card):
    @unittest.expectedFailure
    def test_n1_the_steps_on_github(self):
        self.same_part("GitHub", "N1, N3 and card, The page: word for word")

    @unittest.expectedFailure
    def test_n2_the_try_and_its_control(self):
        self.same_part("See that it holds", "N2 and card, The page: word for word")

    @unittest.expectedFailure
    @unittest.skipUnless(SH, "needs a POSIX shell")
    def test_n2_the_try_tells_without_telling_the_value(self):
        lines = re.findall(r"^ +- run: (.*)$", read(PAGE), re.M)
        self.assertEqual(len(lines), 2, "N2 and card, The page: two jobs")
        for line in lines:
            for value, says in (("made up", "there\n"), ("", "empty\n")):
                with self.subTest(value=value):
                    done = subprocess.run(
                        [SH, "-c", line], env={"VALUE": value}, capture_output=True, timeout=30
                    )
                    self.assertEqual(done.stdout.decode(), says, "N2")

    @unittest.expectedFailure
    def test_n3_the_other_hosts(self):
        for host in ("GitLab", "Azure DevOps"):
            with self.subTest(host):
                self.same_part(host, "N3 and card, The page: word for word")

    @unittest.expectedFailure
    def test_n4_clerks_own_key(self):
        self.same_part("Clerk's own key", "N4 and card, The page: word for word")

    @unittest.expectedFailure
    def test_n1_the_page_holds_this_and_nothing_else(self):
        self.assertEqual(flat(read(PAGE)), flat(BODY), "N1 to N4 and card, The page: nothing added")

    @unittest.expectedFailure
    def test_n3_the_page_on_what_clerk_protects_says_it_plainly(self):
        lines = [flat(ln) for ln in read(MODEL).splitlines() if ln.strip()]
        for held in HELD:
            with self.subTest(held=held[:50]):
                self.assertEqual(lines.count(held), 1, "N1, N3 and card, The other pages")
        others = "\n".join(ln for ln in lines if ln not in HELD)
        digest = hashlib.sha256(others.encode()).hexdigest()
        self.assertEqual(digest, OTHERS, "card, The other pages: another line changed")

    @unittest.expectedFailure
    def test_n1_the_other_pages_lead_there_and_promise_nothing(self):
        for name, line in LINES:
            with self.subTest(name=name, line=line[:40]):
                lines = [flat(ln) for ln in read(name).splitlines()]
                self.assertEqual(lines.count(line), 1, "N1, N4 and card, The other pages")
        listed = re.split(r"(?m)^(?=-   :|</div>)", read("docs/how-to/index.md"))
        self.assertIn(ENTRY, [flat(item) for item in listed], "N1 and card, The other pages")
        for name in (*(name for name, _ in LINES), "docs/how-to/index.md", MODEL):
            with self.subTest(name):
                found = [m[0] for m in PROMISES.finditer(read(name))]
                self.assertEqual(found, [], "N1: this promises too much")
        self.assertEqual(read("changelog.d/579.added.md").strip(), CHANGELOG, "N3: the changelog")
        nav = json.dumps(tomllib.loads(read("zensical.toml"))["project"]["nav"])
        self.assertIn(PAGE.removeprefix("docs/"), nav, "card: not in the site's menu")


if __name__ == "__main__":
    unittest.main()
