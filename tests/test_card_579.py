"""The card for issue #579 (work/579/card.md), as tests. The marked ones fail today, because no
page says where to keep a project's secrets, and neither `clerk init` nor `clerk doctor` says that
Clerk cannot see it. The marks come off in the pull request that builds it.

What the pages say is fixed here word for word, and not by phrases: a sentence beside a phrase can
turn it round. Clerk runs in a process of its own. Only the test that runs the page's own shell
line needs a POSIX shell, so it does not run on Windows. No test reaches a code host."""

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
WHERE = f"keep them where only your main branch can use them: {URL}"
POINT = f"  - Secrets may be read by a branch: {CANNOT_SEE}. Next: {WHERE}"
LINE = f"info secrets that a branch can read: {CANNOT_SEE}; {WHERE}"
# ruff: noqa: E501
# The whole page below its front matter. Line ends and the width of a table's columns are free.
BODY = """\
**An agent that can push a branch can read a repository secret.** A workflow on that branch runs at the push, before anybody approves or merges it. Clerk names the changed workflow, and cannot stop the run. Do this before you let an agent push.

Clerk cannot see how your code host stores secrets, so no check of Clerk's covers this page.

## GitHub

Keep each secret in an environment that only your main branch may use. In a trial on 30 December 2026, on a public repository, a person set this up and an agent's branch got nothing. Nobody had clicked through the steps as they are written here when this page was written, and names in the menus may differ.

You need to be an administrator of the repository. No agent may be one, and an agent that works with your own login is one.

1. Open **Settings**, **Environments**, **New environment**, and name it, such as `production`.
2. Under **Deployment branches and tags**, choose **Selected branches and tags** and add one branch rule, with the name of your main branch, such as `main`. Do not choose **Protected branches only**: while no branch has a protection rule, it lets every branch in.
3. Where the secret was issued, make a new value. Add it under **Environment secrets**. Any branch could read the old value.
4. In the workflow, add `environment: production` to the job that needs the secret. Let that job run on your main branch only, as GitHub refuses it on any other. Merge this, and see that the job works.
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

Not tried. As a web search quoted Microsoft's documentation: put the secret in a variable group, and add the check **Branch control** to that group, with your main branch as the only one allowed. Such a check is set on the website and not in the pipeline's file, so a branch cannot take it out.

## Clerk's own key

Only a pipeline that installs Clerk from a private copy has `CLERK_SSH_KEY`. It has to run on branches, so leave the key where they can read it: in no environment for the main branch, not with **Protect variable** on GitLab, and not behind **Branch control** on Azure DevOps. Without the key, the pipeline that Clerk wrote installs the public Clerk and does not say so. Treat the key as read by every branch:

- Let it read that one copy, and write nothing. A deploy key without write access does both.
- Keep nothing in that copy but Clerk.
- Or use no key: point pip at a package mirror, as [Work on a restricted network](work-on-a-restricted-network.md#install-the-clerk-in-ci-from-a-private-mirror) says.

## What this does not do

- **It does not hold once a change is merged.** A workflow on your main branch can use the secret, so review every change to a workflow.
- **It does not cover a workflow on your main branch that runs a branch's code,** such as one on `pull_request_target` or `workflow_run`. That code runs beside the secret.
- **It does not cover access without a stored secret,** such as a cloud role that trusts the whole repository, or a key that lies on your own runner. Limit the role to your main branch, and keep keys off such a runner.
- **It does not stop an agent sending out what it can already read,** such as a key on its own machine.
"""
# Whole lines, or the end of one: the page on what Clerk protects, and the changelog.
MARK_LINE = "- **(tried)**: run with Clerk from main, on 27 and 28 December 2026, or 0.11.0, on 30 December, on Linux."
ROW_END = "So does a line with a comment that allows it, which is named. An agent that can push a branch can read a repository secret, before anything is merged. (tried) |"
ITEM = "- **Keep secrets away from branch jobs.** [Store them](../how-to/keep-secrets-from-branches.md) for the main branch only. Clerk's key stays readable: make it read-only, and let it open nothing else. (not tried)"
CHANGELOG = "- **A page on where to keep a project's secrets, because an agent that can push a branch can read a repository secret.** [Keep secrets from branches](https://clerk-of-works-org.github.io/clerk-of-works/how-to/keep-secrets-from-branches/) gives the steps on GitHub and a try that shows whether they hold. `clerk init --ci` and `clerk doctor` now say that Clerk cannot see how secrets are stored, and link to it (#579)."
# The sentence that each other page adds.
ADDED = {
    "docs/how-to/work-on-a-restricted-network.md": "Every branch can read it, so let it open nothing but that copy, and do not limit it to your main branch: see [Clerk's own key](keep-secrets-from-branches.md#clerks-own-key).",
    "docs/how-to/set-up-a-project.md": "Before an agent pushes a branch, [keep your project's secrets from branches](keep-secrets-from-branches.md): Clerk cannot see how they are stored.",
    "docs/how-to/index.md": "Store a project's secrets where an agent's branch cannot read them.",
    "docs/reference/commands.md": "It cannot see how secrets are stored, and says where to keep them",
}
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


def body() -> str:
    """The page without its front matter."""
    return re.sub(r"\A---\n.*?\n---\n", "", read(PAGE), flags=re.S)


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
        for setup in ((), ("init", "--agents", "claude"), ("init", "--ci", "github")):
            with self.subTest(setup):
                root = self.project()
                if setup:
                    self.clerk(root, *setup)
                found = [ln for ln in self.clerk(root, "doctor") if "ecrets that" in ln]
                self.assertEqual(found, [LINE], "N1 and card, What Clerk says")
        with tempfile.TemporaryDirectory() as folder, self.subTest("no git repository"):
            self.assertNotIn(LINE, self.clerk(Path(folder), "doctor"), "card, What Clerk says")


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
        self.assertEqual(flat(body()), flat(BODY), "N1 to N4 and card, The page: nothing added")

    @unittest.expectedFailure
    def test_n3_the_page_on_what_clerk_protects_says_it_plainly(self):
        lines = read(MODEL).splitlines()
        self.assertIn(MARK_LINE, lines, "N3: when, and with what, it was tried")
        self.assertIn(ITEM, lines, "card, The other pages: the link, and Clerk's key")
        [row] = [flat(ln) for ln in lines if ln.startswith("| **Secrets**")]
        self.assertTrue(row.endswith(ROW_END), f"N1 and card, The other pages: {row}")

    @unittest.expectedFailure
    def test_n1_the_other_pages_lead_there_and_promise_nothing(self):
        for name, sentence in ADDED.items():
            with self.subTest(name):
                self.assertIn(sentence, flat(read(name)), "N1, N4 and card, The other pages")
        for name in (*ADDED, MODEL):
            with self.subTest(name):
                found = [m[0] for m in PROMISES.finditer(read(name))]
                self.assertEqual(found, [], "N1: this promises too much")
        self.assertEqual(read("changelog.d/579.added.md").strip(), CHANGELOG, "N3: the changelog")
        self.assertIn(f"({Path(PAGE).name})", read("docs/how-to/index.md"), "card: the list")
        nav = json.dumps(tomllib.loads(read("zensical.toml"))["project"]["nav"])
        self.assertIn(PAGE.removeprefix("docs/"), nav, "card: not in the site's menu")


if __name__ == "__main__":
    unittest.main()
