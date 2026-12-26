# 199: Retire skip-hooks command matching (step 3)

- 2026-12-20 15:49 UTC: Step 3 code, tests, evals, docs and changelog fragment written; tests, lint, evals pass. Next: commit, throwaway-repo evidence, check:branch, coverage, self-review, PR.
- 2026-12-20 16:09 UTC: Step 3 PR being opened from 8277b7d. Open question for a person: this repo's config leaves require_checked off, so nothing here reports a hookless commit after merge.
- 2026-12-20 22:04 UTC: Step 5 on hold: precondition fails on main. tests/test_red_lines_stay.py pins which findings an acceptance clears; 10 cases marked expected failures (#133, #138 step 3). Markers come off when those land. No matching removed.
- 2026-12-26 16:33 UTC: Step 2 (card work/199, brief comment 8097715282, branch claude/stoic-meitner-h17bak): source done in hooks, outcome, session, shell, checks/files; the failing older tests are exactly those the card lists. Next: docs, older tests, evals, fragment, sub-agent review, evidence, draft PR.
- 2026-12-26 16:58 UTC: Step 2 built, reviewed by a fresh sub-agent and its findings fixed (a worktree lost to two calls at once). Next: evidence, draft PR, then the review loop of tools/loop/engineer.md.
