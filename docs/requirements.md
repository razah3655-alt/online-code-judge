# Requirements of assignment sections 3, 4 and 6

Evidence names a test in `backend/tests` (all results are in `test-output.txt`) or a file. "Journey" is
`test_journey.py::test_complete_journey`, which runs in a real browser. Section 5 items are not part of this list.

## Section 3: what must be working

| # | Requirement | Status | Evidence |
|---|---|---|---|
| 3.1 | `docker compose up` starts web, database, worker, runner and mail catcher | pass | `docker-compose.yml`, fresh clone check below |
| 3.2 | `.env.example` lists every setting, no secrets in the repository | pass | `.env.example` has only public demo values, `test_seed_refuses_public_passwords_in_production` |
| 3.3 | Migrations and seed run from the container | pass | fresh clone check below |
| 3.4 | Seed: admin, 2 judges, 10 students, 10 problems (2 public, 8 hidden, starter code, reference), test, samples | pass | `test_seed_creates_everything_and_twice_changes_nothing` |
| 3.5 | Seeding twice creates no duplicates | pass | same test, and the fresh clone check below |
| 3.6 | Hashed passwords, separate admin login | pass | `test_passwords_are_hashed_with_argon2`, `test_admin_and_normal_login_are_separate` |
| 3.7 | Email verification and password reset | pass | `test_register_verify_login`, `test_password_reset_ends_old_sessions` |
| 3.8 | Three roles, enforced on the server | pass | `test_permissions.py` tries every route with every wrong role |
| 3.9 | Admin: create, edit, deactivate, delete accounts | pass | `test_admin_creates_edits_deactivates_and_deletes`. Creating is also in the journey |
| 3.10 | Admin: queue status | pass | `GET /api/admin/status`, page opened in the journey |
| 3.11 | Judge: create and publish problems with public and hidden cases | pass | journey, `test_cases_from_csv_and_zip` |
| 3.12 | Judge: reference check before publishing | pass | journey, `test_publishing_needs_a_passing_reference_solution` |
| 3.13 | Judge: test with problems, time window, duration, access code | pass | journey, `test_create_test_and_assign_students`, `test_test_rules` |
| 3.14 | Judge: view submissions, rejudge, override marks, release results | pass | journey (view, release), `test_rejudge_after_fixing_a_case`, `test_override_survives_rejudge_and_can_be_removed` |
| 3.15 | Student: join with access code | pass | journey, `test_join_with_code_and_password` |
| 3.16 | Solve view: problem and editor side by side, language selector, starter code | pass | journey, `test_language_rules`. Layout: `Solve.tsx`, not checked by a test |
| 3.17 | Countdown timer | pass | journey, `test_timing.py`. The server clock decides |
| 3.18 | Run on public cases, Submit on all cases, live status | pass | journey, `test_run_uses_public_cases_and_custom_input`, `test_submit_counts_all_cases_and_sends_an_email` |
| 3.19 | Autosave and own submission history | pass | journey (autosave after reload), `test_autosave_is_restored_per_language`, `test_other_students_work_is_out_of_reach` |
| 3.20 | Three languages, queue with worker | pass | Python, C++, Java in `test_every_verdict_in_every_language` |
| 3.21 | Fresh sandbox: no network, non-root, read-only, time, memory, process and output limits | pass | `test_malicious.py` |
| 3.22 | All 8 verdicts | pass | `test_every_verdict_in_every_language`, `test_internal_error_is_retried_and_never_blames_the_student` |
| 3.23 | Hidden data never reaches a student | pass | `test_hidden_leak.py`, journey |
| 3.24 | Partial and all-or-nothing scoring, weights for test cases and AI | pass | `test_scoring.py` |
| 3.25 | AI judge: structured JSON, flags, no hidden data, works without AI | pass | `test_ai.py`, journey. Run with the real model `gemini-3.5-flash-lite`: `docs/prompt-results`, screenshot 13 |
| 3.26 | AI test case assistant, outputs from the reference solution, approval | pass | journey, `test_assistant_uses_the_reference_solution_and_needs_approval`. Run with the real model `gemini-3.5-flash-lite`: screenshot 08 |
| 3.27 | Emails: invitation or welcome, verification, reset, results released, in the mail catcher | pass | journey reads invitation and release emails from Mailpit, `test_accounts.py` checks the others |
| 3.28 | `/health` with database, queue and runner | pass | `test_running_stack_is_healthy` |
| 3.29 | README is enough to set up, run, seed and test | pass | fresh clone check below |

## Section 4: tests

| # | Requirement | Status | Evidence |
|---|---|---|---|
| 4.1 | Comparison modes, verdict mapping, scoring | pass | `test_compare.py`, `test_verdicts.py`, `test_scoring.py` |
| 4.2 | Permission checks | pass | `test_permissions.py`, `test_other_students_work_is_out_of_reach` |
| 4.3 | AI response validation with a mocked LLM | pass | `test_ai.py` |
| 4.4 | Hidden test case leak test | pass | `test_hidden_leak.py` |
| 4.5 | Each verdict in at least two languages | pass | `test_every_verdict_in_every_language`: seven verdicts in three languages. Internal Error does not depend on the language |
| 4.6 | Malicious code: loop, fork bomb, memory bomb, output, host files, network | pass | `test_malicious.py` |
| 4.7 | End-to-end test of the complete journey | pass | `test_journey.py` |
| 4.8 | One command inside the container | pass | `docker compose run --rm tests` |
| 4.9 | Test output in the repository | pass | `docs/test-output.txt` |

## Section 6: repository

| # | Requirement | Status | Evidence |
|---|---|---|---|
| 6.1 | Public GitHub repository | pass | https://github.com/razah3655-alt/online-code-judge |
| 6.2 | Source, compose file, Dockerfiles, seed, tests, versioned prompts, README | pass | in this repository |
| 6.3 | Branches and pull requests, commits from both members | fail | Not met. There is one branch per phase, and pull requests 1 to 11 are merged. But all commits and all merges are from one member, Zaeem, who merged with a second GitHub account (`razah3655-alt`) |
| 6.4 | README content | pass | `README.md` |
| 6.5 | Works from a fresh clone on another computer with only Docker | partial | Works from a fresh clone on the same computer, see below. Another computer is not tested |

## Fresh clone check

Done on 2026-12-15 with commit `7d51f76`, cloned into a new folder with its own compose project name, next to the running
development copy.

| Step from the README | Result |
|---|---|
| `docker compose up -d --build --wait` | All services healthy, `/health` reports `ok` for every part |
| `docker compose run --rm migrate` | Finished without errors |
| Seed with `--demo` | 1 admin, 2 judges, 10 students, 10 problems, 100 test cases, 1 test, 8 submissions |
| Same seed again | The same numbers, no duplicates |
| Log in with demo accounts | Worked for the admin, both judges, `student1` and `student10` |
| `docker compose run --rm tests` | 279 passed, 0 failed, 0 skipped, in 9 minutes 20 seconds |

Two limits of this check: a `.env` changed the ports, because the development copy used the normal ones, and Docker reused
downloads that were already on this computer.
