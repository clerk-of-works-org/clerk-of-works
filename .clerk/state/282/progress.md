# 282: A test that is switched off is reported

- 2026-12-28 16:32 UTC: Read the card and code. Plan: new checks/switched_off.py (renames, settings, skips), quality.py calls it. Next: write it, then evals, docs, changelog.
- 2026-12-28 16:34 UTC: Built the check, evals, docs, changelog. Next: lint, whole suite, planted faults, sub-agent review, then PR.
- 2026-12-28 16:59 UTC: Built and self-reviewed. A fresh review found a crash, two patterns that could hang and false alarms; fixed with tests. Where the card's wording made N1 happen (<rootDir>, testpaths, --deselect, --ignore), N1 won. Next: evidence, draft PR, review.
