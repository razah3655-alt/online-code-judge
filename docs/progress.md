# Progress

| Phase | Branch | Status |
|---|---|---|
| 1 Compose, database, migrations, /health | phase-1-foundation | done |
| 2 Accounts and admin | phase-2-accounts | done |
| 3 Execution engine | phase-3-engine | done |
| 4 Teacher features and seed | phase-4-teacher | done, the seed is in phase-6-ai |
| 5 Student features | phase-5-student | done |
| 6 AI judge and test case assistant | phase-6-ai | done |
| 6b Judge and student pages | phase-6-pages | done, covered by the browser test |
| 7 Browser test and full suite | phase-7-tests | done: 279 passed, 0 failed, 0 skipped, see test-output.txt |
| 8 README, requirements, decisions, final check | phase-8-readme | done: fresh clone starts, migrates, seeds twice and passes 279 tests, 0 failed, 0 skipped |

All branches are on GitHub: https://github.com/razah3655-alt/online-code-judge. Each phase branches from the previous one. Merge them in the
order of the table, with merge commits. Pull request 1 (phase 1) is open and waits for a review.

Still open: the other pull requests, commits by the second member, a run with a real AI model, a check on another
computer, and the report with screenshots. Everything that is not "pass" is in `requirements.md`.
