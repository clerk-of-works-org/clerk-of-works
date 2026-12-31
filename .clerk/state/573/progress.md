# 573: With a main branch not called main, the checks before a push are skipped and clerk doctor says ok

- 2026-12-31 10:34 UTC: Built from the card: main_branch.py (asks git, finds the base, words the fix), init writes base, doctor and init say when push checks are skipped, five small points. Next: review by a fresh sub-agent, planted faults, evidence, pull request.
- 2026-12-31 10:40 UTC: A fresh sub-agent reviewed: fixed a pushed branch replacing a base such as remotes/origin/main, and doctor saying ok in a clone of a tag. Known limits for the pull request: a remote not called origin, a shallow clone told to set base. Next: evidence, draft pull request.
