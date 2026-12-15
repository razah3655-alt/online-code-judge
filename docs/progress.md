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
| Report and screenshots | docs-report | done |
| Real AI model, prompt version 4, final report | real-model-and-report | done |

All branches are on GitHub: https://github.com/razah3655-alt/online-code-judge. Pull requests 1
to 11 were merged into main in the order of the table, with merge commits.

The AI judge and the test case assistant ran with the real model `gemini-3.5-flash-lite`, see `prompt-results`.

Zaeem Ul Hassan (48285) did all of this work. The commits come from the account `zaym48285`, the merges from Zaeem's second account
`razah3655-alt`. There was no review by another person.

Still open: requirement 6.3 is not met, because all commits and merges are from one member. A check on another computer is
also missing. Everything that is not "pass" is in `requirements.md`.
