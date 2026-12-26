# 277: feat: a hidden-Unicode rule: bidi controls, zero-width and tag characters in code and agent instruction files

- 2026-12-26 17:45 UTC: Rule code is in checks/hidden.py and the 10 card tests pass. Next: evals, pages, changelog, full suite, faults, fresh reviewer, draft pull request.
- 2026-12-26 18:04 UTC: A fresh reviewer found four ways round (a link that is an agents' folder, names that are not UTF-8, a late NUL byte, a new file that cannot be opened); all mended with tests in test_worktree_reader.py. Next: evidence steps and the draft pull request.
- 2026-12-26 19:56 UTC: Round 1: tests for the four false beliefs that the reviewer planted, and for messages in JSON. No source changed.
