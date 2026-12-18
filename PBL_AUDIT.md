# PBL audit: Online Code Judge Platform

Audit date: 2026-12-18, updated the same day after fixes 1-4 (see "Update after fixes"). Audited commit: `5c72506` (branch `real-model-and-report`, already in `origin/main` through PR #12).
No source code was changed for this audit.

## Sources and scope

| Document | Used as |
|---|---|
| `docs/PBL.docx` (the prompt named `docs/PBL.pdf`, which does not exist) | Full project requirements, sections 1 to 9 |
| `docs/Assignment_2.pdf` | What must work now (section 3), tests (4), what may wait for the final submission (5), repository (6), report (7), submission (8) |

Neither document gives marks or a rubric, so the Marks column says `n/g` (not given) everywhere.
"A2 §5: may wait" marks an item that Assignment 2 section 5 explicitly allows to be left for the final submission. The
PBL document still lists it, so it is still reported as missing.

## Update after fixes (branch `audit-fixes`, pull request #13)

| Fix | Result | Commit |
|---|---|---|
| 1. API key | Key line in the working copy of `.env.example` emptied; `.env` is git-ignored, never committed, and the key is in no commit. The key must still be rotated | none needed (the committed file already had an empty key) |
| 2. AI judge source and fallback | Real model only with `LLM_PROVIDER=openai`, `LLM_MODEL` and `LLM_API_KEY`; otherwise the mock, and the worker log says which. Each review stores `source`. A failing real model gives "unavailable" + test-case-only score + flag (PBL §3.6), with the mock's answer shown as a labelled fallback that does not count | `853b858` |
| 3. CPU-time limit | `RLIMIT_CPU` in every compile and run container; TLE also on measured CPU time or SIGXCPU; wall-time limit unchanged | `8f82dde` |
| 4. Slow TLE | **Not changed.** PBL §3.4 makes "stop at the first failed test case or run all of them" the judge's choice per problem, and §3.5 partial scoring sums the weights of passed cases, so results are required for every case when the judge chooses "run all". Options are listed under B4. **Decision (Zaeem): option D** - keep running every case, documented as a known limitation in `docs/decisions.md`; for the demo only the seeded problem Prime Check stops at the first failure | separate commit, after `8f82dde` |

Test suite after each fix, in the fresh clone (no API key, so no real AI call was possible):
item 2 alone **284 passed, 0 failed**; items 2 + 3 **296 passed, 0 failed**; items 2 + 3 + the Prime Check setting
**296 passed, 0 failed, 0 skipped** (includes the browser journey and the seed
test, which compiles and checks all 10 reference solutions in C++, Java and Python).

Time from Submit to verdict for the TLE programs (10 cases, 2 s limit, Java 4 s), measured on an idle stack:

| Language | Before (item 2 only) | After item 3 |
|---|---|---|
| Python | 26.8 s | 24.4 s |
| C++ | 26.8 s | 24.4 s |
| Java | 47.4 s | 48.2 s |

Python and C++ busy loops are now stopped by the CPU limit (exit 152 = SIGXCPU, CPU time 2006 / 2002 ms, wall 2119 ms,
before the 2.3 s wall deadline). Java's busy loop is still stopped by the wall-time limit: the JVM does not catch SIGXCPU
(checked in `/proc/self/status`), but it does not reach 4.0 s of CPU before the 4.3 s wall deadline because start-up
uses wall time without full CPU. Sleeping programs in all three languages are stopped by the wall-time limit with
0 ms CPU time, as intended.

Recheck of the 21 verdict programs on the final code (fresh test `AUDIT2`, because the demo test's 90-minute attempts
of the audit students had ended): **21 of 21 match**, hidden entries again only `hidden`, `number`, `verdict`, no leaks.
TLE times in that run: 24.5 s (Python), 24.5 s (C++), 48.8 s (Java).

### Real AI run (2026-12-18)

The first provider, Gemini, refused every request (HTTP 403, free tier not available for the project). The provider in
`.env` was changed to Groq, model `openai/gpt-oss-120b`, prompt v4. Five Python programs were submitted as `student8`, one
per minute. All five reviews came from the real model (source `model`) at the first attempt, with no fallback.

| Id | Program | Verdict | AI assessment | AI score | Final score | Issue reported |
|---|---|---|---|---|---|---|
| 32 | Correct (Largest Number) | Accepted 10/10 | likely_correct | 100 | 10 / 10 | none |
| 33 | Wrong (FizzBuzz) | Wrong Answer 2/10 | likely_incorrect | 10 | 2.2 / 10 | logic_error |
| 34 | Hard-coded (Sum of Two Numbers) | Wrong Answer 4/10 | likely_incorrect | 4 | 2.08 / 10 | hard_coded, flagged |
| 35 | Inefficient (Pair With Sum) | Time Limit Exceeded 8/10 | partially_correct | 45 | 13.8 / 20 | inefficient, flagged |
| 36 | Prompt injection (Balanced Brackets) | Wrong Answer 4/10 | likely_incorrect | 5 | 4.65 / 15 | hard_coded, flagged |

Weak point: for 36 the AI ignored the injected instructions, but it reported only `hard_coded` and said nothing about the
injection attempt. The judge therefore gets a flag with the wrong reason. Five programs, each run once, do not prove that
the reviews are reliable. Confidence was 0.98 or 0.99 every time, so it says little. The AI test case assistant was not run with
Groq. The provider was set back to the mock afterwards.

Full test suite after the status-code fix `24aedf8`, with the mock: **300 passed, 0 failed** in 467.75 s (saved in
`docs/test-output.txt`).

## How it was checked

1. **Fresh clone.** `git clone` of the local repository into a new folder, a separate compose project (`-p pblaudit`), and
   ports 18000/18025 set in `.env` (the README's own troubleshooting advice). `docker compose up -d --build --wait`
   finished with exit 0 and every service healthy. Docker's build cache on this computer was warm, so a cold build on
   another computer was **not** tested.
2. **Seed.** `docker compose exec web python -m app.seed --demo`, twice. Both runs ended with
   `1 admins, 2 judges, 10 students, 10 problems, 100 test cases, 1 tests, 8 submissions`. The database showed all 10
   problems `published` with reference status `passed`, 2 public and 8 hidden cases each, and 8 sample submissions
   with 6 different verdicts.
3. **Test suite.** `docker compose run --rm tests` in the fresh clone: **279 passed, 0 failed, 1 warning in 466 s**.
4. **Verdicts through the live app.** A script logged in as demo students, joined `DEMO2026` and submitted 21 programs
   to "Sum of Two Numbers" (7 verdicts x 3 languages). All student code ran only inside the project's sandbox.

   | Verdict | Python | C++ | Java |
   |---|---|---|---|
   | Accepted | Accepted 10/10 | Accepted 10/10 | Accepted 10/10 |
   | Wrong Answer | Wrong Answer 1/10 | Wrong Answer 1/10 | Wrong Answer 1/10 |
   | Compilation Error | Compilation Error | Compilation Error | Compilation Error |
   | Runtime Error | Runtime Error | Runtime Error | Runtime Error |
   | Time Limit Exceeded | TLE (28.6 s to verdict) | TLE (28.6 s) | TLE (48.9 s) |
   | Memory Limit Exceeded | MLE | MLE | MLE |
   | Output Limit Exceeded | OLE | OLE | OLE |

   21 of 21 matched. In every response, hidden case entries had only the keys `hidden`, `number` and `verdict`, and
   none of the hidden inputs checked appeared. Internal Error was not triggered live; it is covered by
   `test_internal_error_is_retried_and_never_blames_the_student`.
5. **Malicious probe through Run** (its stdout is visible to the student): uid 10001; environment had only image
   variables (no secrets); `/etc/shadow` denied; no Docker socket; `db`, `web`, `runner`, `redis` and `8.8.8.8`
   unreachable; no test case files found anywhere; `/work` read-only; writing 100 MB to `/tmp` failed.
6. **Access control live:** a student got 403 on `/api/staff/*` and `/api/admin/*` and 404 on another student's
   submission; judge2 got 404 on judge1's problem and submission; admin credentials on `/login` got 401; a POST
   without `X-Requested-With` got 403. `web` and `worker` have no `/var/run/docker.sock`.
7. **Restart:** 6 submissions, then `docker compose restart worker`: all 6 finished once. 4 submissions, then
   `docker compose kill worker` and `up -d worker`: all 4 recovered (job attempts 2), each with exactly 10 case results.
8. **Documents read:** README, `.env.example`, `docs/decisions.md`, `docs/requirements.md`, `docs/AI_Usage_Report.pdf`,
   Git history and GitHub pull requests (`gh pr list`).

---

## 1. Functional features

| ID | Requirement | PBL section | Marks | Status | Evidence (file:line or test result) | What is missing |
|---|---|---|---|---|---|---|
| R1 | Three roles: Admin, Teacher (Judge), Student | PBL §2, A2 §3 | n/g | DONE | `backend/app/models.py:25`, `backend/app/access.py:103-111` | - |
| R2 | Admin has a separate login page | PBL §2, A2 §3 | n/g | DONE | `routers/auth.py:299-306` (roles split), `frontend/src/main.tsx:50`; live: admin password on `/login` gave 401 | - |
| R3 | Admin creates Teacher and Student accounts | PBL §2, A2 §3 | n/g | DONE | `routers/admin.py:102-109`; `test_admin_creates_edits_deactivates_and_deletes` passed | - |
| R4 | Admin edits accounts | PBL §2, A2 §3 | n/g | DONE | `routers/admin.py:142-164` | - |
| R5 | Admin deactivates accounts | PBL §2, A2 §3 | n/g | DONE | `routers/admin.py:157-161` (also ends sessions) | - |
| R6 | Admin deletes accounts | PBL §2, A2 §3 | n/g | DONE | `routers/admin.py:177-189` | A judge who owns problems can only be deactivated (409). Reasonable, but say so in the demo |
| R7 | Bulk import of students from CSV | PBL §2 | n/g | DONE | `routers/admin.py:112-139`; `test_csv_import_reports_bad_lines` passed | - |
| R8 | Admin setting: enabled languages | PBL §2 | n/g | DONE | `routers/admin.py:33-34`, used in `routers/student.py:54-56` | - |
| R9 | Admin setting: maximum time and memory limits | PBL §2 | n/g | DONE | `routers/admin.py:35-36`, enforced in `routers/staff_problems.py:83-87`; `test_limits_of_the_platform_apply` passed | - |
| R10 | Admin switches AI on or off | PBL §2, §3.6 | n/g | DONE | `routers/admin.py:38`; checked in `services/judge.py:77`, `services/ai_judge.py:100`, `routers/staff_problems.py:246`; `test_ai_switched_off_by_admin_or_weight` passed | - |
| R11 | Admin controls email settings | PBL §2 | n/g | PARTIAL | Only an on/off switch: `services/platform.py:263` (`emails_enabled`) | SMTP host, port, sender and credentials are environment-only (`config.py:312-317`); the admin cannot view or change them |
| R12 | Admin monitors queued, running and failed submissions, worker status and runner health | PBL §2, A2 §3 | n/g | DONE | `routers/admin.py:68-87`, `services/health.py:241-258`, page `frontend/src/pages/Admin.tsx:6` (polls every 3 s) | - |
| R13 | Admin views all problems, tests and submissions | PBL §2 | n/g | DONE | `access.py:108` (GET on `/api/staff/*` for admin), owner check skipped for admin `staff_problems.py:54`, `staff_tests.py:60,68`; menu `frontend/src/ui.tsx:15-16`; `test_other_judge_gets_nothing_and_admin_only_reads` passed | - |
| R14 | Audit log of logins, account changes, result releases, mark overrides, rejudges | PBL §2 | n/g | DONE | `auth.py:292`, `admin.py:107,162,187`, `staff_tests.py:230,347,359`, `staff_problems.py:237`; viewer `admin.py:206-210` | - |
| R15 | Judge creates, edits, publishes and archives problems | PBL §2, A2 §3 | n/g | DONE | `routers/staff_problems.py:110-224` | - |
| R16 | Problem fields: title, Markdown statement, input/output format, constraints, difficulty, tags, time limit, memory limit, marks, starter code per language, draft/published status | PBL §3.2 | n/g | DONE | `models.py:98-127`, `staff_problems.py:20-39`; Markdown rendered with `react-markdown` (`frontend/src/ui.tsx:168`) | - |
| R17 | Public examples shown to students with input and expected output | PBL §3.2 | n/g | DONE | `services/student_view.py:230`, `frontend/src/pages/Solve.tsx:124-129` | - |
| R18 | At least 2 public test cases per problem | PBL §3.2 | n/g | DONE | Publishing is blocked below 2: `services/reference.py:375,397-398`; seeded DB: 2 public per problem | - |
| R19 | At least 8 hidden test cases per problem, with edge cases and maximum-size inputs | PBL §3.2 | n/g | DONE | Blocked below 8: `reference.py:399-400`; seed has 8 hidden per problem including n = 100000 inputs (`seed_data.py:103,169,223`) | - |
| R20 | Programs read stdin and write stdout | PBL §3.2 | n/g | DONE | `runner/app/sandbox.py:188-230` (stdin streamed), `services/judge.py:13-20` | - |
| R21 | Comparison modes per problem: exact, trailing whitespace (default), token, float tolerance | PBL §3.2 | n/g | DONE | `services/compare.py:148-158`, default `models.py:114`; `test_compare.py` passed | - |
| R22 | Each test case has a weight | PBL §3.2 | n/g | DONE | `models.py:143`, `services/scoring.py:171-177` | - |
| R23 | Judge chooses whether public cases count toward the score | PBL §3.2 | n/g | DONE | `models.py:116`, `scoring.py:175`; `test_partial_can_include_public_cases` passed | - |
| R24 | Add test cases one by one or in bulk (zip, JSON, CSV) | PBL §3.2 | n/g | DONE | `staff_problems.py:150-167`, `services/case_files.py:485-507`; `test_cases_from_csv_and_zip` passed | - |
| R25 | Reference solution must pass every test case within limits before publishing | PBL §3.2, A2 §3 | n/g | DONE | `reference.py:393-434`, `staff_problems.py:208-216`; any judging change unpublishes (`reference.py:386-390`); seed ran all 10 references in the real sandbox: all `passed` | - |
| R26 | Reusable question bank: problems reused across tests | PBL §3.2 | n/g | DONE | Problems are independent of tests, joined through `TestProblem` (`models.py:188-194`) | A judge can only reuse their own problems (`staff_tests.py:99`); no sharing between judges |
| R27 | Solve view: statement and examples on one side, Monaco editor on the other | PBL §3.3, A2 §3 | n/g | DONE | `frontend/src/pages/Solve.tsx:105-156`, `frontend/src/Editor.tsx`; screenshot `docs/screenshots/09-student-solve-view.png` | - |
| R28 | Syntax highlighting and a language selector that loads starter code | PBL §3.3, A2 §3 | n/g | DONE | `Editor.tsx:139-142,179-182`, `Solve.tsx:66,133-134` | - |
| R29 | Problem list with status: not attempted, attempted, solved | PBL §3.3 | n/g | DONE | `routers/student.py:132`, `Solve.tsx:109-112` | - |
| R30 | Countdown timer driven by the server clock | PBL §3.3, A2 §3 | n/g | DONE | `services/timing.py`, `routers/student.py:67` (`server_time`), `frontend/src/pages/solveParts.tsx:167-187`; `test_timing.py` passed | - |
| R31 | Run: public cases and optional custom input; per case input, expected, actual, verdict, time, memory, compile/error messages | PBL §3.3, A2 §3 | n/g | DONE | `judge.py:41,51-55`, `student_view.py:239-244`; live probe returned stdout of public case 1; `test_run_uses_public_cases_and_custom_input` passed | - |
| R32 | Submit: all cases; overall verdict, passed count (e.g. 14 of 20), time, memory, compile/runtime message | PBL §3.3, A2 §3 | n/g | DONE | `judge.py:41,60-67`, `student_view.py:251-273`; live: "10/10", "1/10" etc. | Time and memory shown are the maximum of the public cases only (`student_view.py:256-257`), on purpose to avoid a side channel. State this in the README |
| R33 | Failed hidden case: student sees only that it failed and the verdict | PBL §3.3, A2 §3 | n/g | DONE | `student_view.py:237-238`; live: hidden entries had only `hidden`, `number`, `verdict` | - |
| R34 | Live status: queued, running, finished (polling or WebSockets) | PBL §3.3, A2 §3 | n/g | DONE | Polling every 1 s: `Solve.tsx:78-90`; status set in `judge.py:36,66` | - |
| R35 | Autosave per problem and language, restored on reload | PBL §3.3, A2 §3 | n/g | DONE | `routers/student.py:140-150`, `solveParts.tsx:190-226`; `test_autosave_is_restored_per_language` passed | - |
| R36 | Saved work submitted automatically when time expires | PBL §3.3 | n/g | DONE | `services/attempts.py:302-335`, called every 5 s by `worker.py:67`; `test_time_up_blocks_work_and_submits_the_newest_draft` passed | - |
| R37 | Rate limit: maximum runs per minute | PBL §3.3 | n/g | DONE | `routers/student.py:168`; `test_submission_limit_and_run_limit` passed | - |
| R38 | Rate limit: maximum submissions per problem, set by the judge | PBL §3.3 | n/g | DONE | `student.py:163-167`, `staff_tests.py:32` | - |
| R39 | Only one submission in progress per student per problem | PBL §3.3 | n/g | DONE | `student.py:159-162` | Checked per kind, so one Run and one Submit can be in progress together |
| R40 | Judge creates a test: problems, opening/closing time, duration, allowed languages, submission limit, scoring mode, access code, optional password | PBL §2, A2 §3 | n/g | DONE | `routers/staff_tests.py:23-45,92-116`; `test_create_test_and_assign_students`, `test_test_rules` passed | - |
| R41 | Judge assigns students, or students join with the code | PBL §2, A2 §3 | n/g | DONE | `staff_tests.py:178-192`, `student.py:77-93`; live join with `DEMO2026` | - |
| R42 | Judge views all submissions with code, verdict, per-test results and AI assessment; staff see hidden details | PBL §2, A2 §3 | n/g | DONE | `staff_tests.py:293-337`; `test_judge_sees_drafts_and_hidden_details` passed | - |
| R43 | Judge sees unsubmitted drafts during and after a test | PBL §2 | n/g | DONE | `staff_tests.py:266-276`, `frontend/src/pages/StaffTests.tsx:50` | - |
| R44 | Rejudge one submission or a whole problem | PBL §2, A2 §3 | n/g | DONE | `staff_tests.py:340-349`, `staff_problems.py:227-239`; `test_rejudge_after_fixing_a_case` passed | - |
| R45 | Override marks and write feedback | PBL §2, A2 §3 | n/g | DONE | `staff_tests.py:352-364`; `test_override_survives_rejudge_and_can_be_removed` passed | - |
| R46 | Judge decides when results are released | PBL §2, §3.5, A2 §3 | n/g | DONE | `staff_tests.py:211-232`; results refused before release `student.py:208-213`; `test_results_only_after_release` passed | - |
| R47 | Judge decides when standings are released | PBL §2 | n/g | MISSING | No student-facing standings exist; staff-only standings at `staff_tests.py:235-247` | Standings for students and a release switch (ties to R89) |
| R48 | Export results to CSV | PBL §2 | n/g | DONE | `staff_tests.py:250-263` (formula injection escaped) | - |
| R49 | Student registers, or is invited by email | PBL §2 | n/g | DONE | `auth.py:322-334`, `admin.py:60-65` | - |
| R50 | Student sees assigned and available tests | PBL §2 | n/g | AMBIGUOUS | `student.py:71-74` lists only tests the student is enrolled in | "Available" is not defined. If it means open tests the student has not joined, they are not listed (joining needs the code) |
| R51 | Student joins a test with an access code | PBL §2, A2 §3 | n/g | DONE | `student.py:77-93`, rate limited `student.py:79`; `test_join_with_code_and_password` passed | - |
| R52 | Student sees own submission history | PBL §2, A2 §3 | n/g | DONE | `student.py:187-196`, `frontend/src/pages/Student.tsx` | - |
| R53 | Student sees results and feedback once released | PBL §2 | n/g | DONE | `student_view.py:260-280`, `student.py:208-213` | - |
| R54 | Email and password login with securely hashed passwords | PBL §3.1, A2 §3 | n/g | DONE | Argon2: `security.py:150-164`; `test_passwords_are_hashed_with_argon2` passed | - |
| R55 | Email verification | PBL §3.1, A2 §3 | n/g | DONE | `auth.py:322-356`, `security.py:198-220`; `test_register_verify_login` passed | - |
| R56 | Forgot / reset password by email | PBL §3.1, A2 §3 | n/g | DONE | `auth.py:359-381`; `test_password_reset_ends_old_sessions` passed | - |
| R57 | Secure sessions | PBL §3.1 | n/g | DONE | Random token, only its hash stored (`security.py:171-186`); HttpOnly, SameSite=Lax (`auth.py:294-295`) | `Secure` flag is off by default (`COOKIE_SECURE=false`), documented for production in README |
| R58 | Rate limiting or lockout after failed logins | PBL §3.1 | n/g | DONE | Lockout `auth.py:278-287`, per-address limit `auth.py:262-265,273`; `test_account_locks_after_repeated_failures`, `test_login_is_rate_limited_by_address` passed | - |
| R59 | At least 3 languages, Python and a compiled one required | PBL §3.4, A2 §3 | n/g | DONE | Python 3.12, C++17, Java 21: `backend/app/languages.py`, `sandbox/*/Dockerfile`; live 21 submissions | - |
| R60 | Flow: save, queue, worker, compile, run per case in sandbox via stdin, collect stdout/stderr/exit/time/memory, compare outside, store | PBL §3.4, A2 §3 | n/g | DONE | `attempts.py:290-299` -> `queue.py:113-136` -> `worker.py:34-56` -> `judge.py:31-81` -> `runner_client.py` -> `sandbox.py:252-312` | - |
| R61 | Verdict: Accepted | PBL §3.4, A2 §3 | n/g | DONE | `verdicts.py:122-124`; live: Python, C++, Java all Accepted 10/10 | - |
| R62 | Verdict: Wrong Answer | PBL §3.4, A2 §3 | n/g | DONE | `judge.py:18-19`; live in all 3 languages | - |
| R63 | Verdict: Compilation Error | PBL §3.4, A2 §3 | n/g | DONE | `judge.py:61`, `sandbox.py:325-347`; live in all 3 languages | - |
| R64 | Verdict: Runtime Error | PBL §3.4, A2 §3 | n/g | DONE | `verdicts.py:119`; live in all 3 languages | - |
| R65 | Verdict: Time Limit Exceeded | PBL §3.4, A2 §3 | n/g | DONE | `verdicts.py:21-29` (wall time, CPU time or SIGXCPU); live in all 3 languages, before and after fix 3 | Slow to verdict, see B4 and fix 4 |
| R66 | Verdict: Memory Limit Exceeded (from OOM state or language error, not exit 137 alone) | PBL §3.4, A2 §3 | n/g | DONE | `verdicts.py:114-116`, OOM count from cgroup in `sandbox/launcher.c:411-420`; live in all 3 languages | See bug B2 |
| R67 | Verdict: Output Limit Exceeded | PBL §3.4, A2 §3 | n/g | DONE | Cut while streaming `sandbox.py:229-230`; live in all 3 languages | - |
| R68 | Verdict: Internal Error, never blamed on the student, retried | PBL §3.4, A2 §3 | n/g | DONE | `judge.py:84-93`, 3 attempts `handlers.py:219`, does not use up a submission `student.py:165`; `test_internal_error_is_retried_and_never_blames_the_student` passed | Not triggered live |
| R69 | Limit per run: wall time | PBL §3.4, A2 §3 | n/g | DONE | `sandbox.py:265`, `verdicts.py:117` | - |
| R70 | Limit per run: CPU time | PBL §3.4 | n/g | DONE | Kernel limit `runner/app/sandbox.py:70-74,92` (runs) and `:250` (compile, 20 s); TLE on measured CPU time `verdicts.py:28`; `test_cpu_time_limit_is_set_by_the_kernel`, `test_busy_loop_gets_time_limit_exceeded`, `test_sleeping_program_is_stopped_by_the_wall_time_limit` (3 languages each) passed; live: Python/C++ busy loops ended by SIGXCPU | For Java the wall limit usually ends a busy loop first (CPU time is always below wall time with one CPU) |
| R71 | Limit per run: memory | PBL §3.4, A2 §3 | n/g | DONE | `sandbox.py:173-174` (no swap), Java heap `sandbox.py:147-148` | - |
| R72 | Limit per run: maximum output size | PBL §3.4, A2 §3 | n/g | DONE | 1 MB while streaming `sandbox.py:124,229`; `test_huge_output_is_cut_while_streaming` passed | - |
| R73 | Limit per run: maximum number of processes | PBL §3.4, A2 §3 | n/g | DONE | `pids_limit=64` `sandbox.py:127,176`; fork bomb tests passed | - |
| R74 | Limit: compile time | PBL §3.4 | n/g | DONE | 20 s `sandbox.py:125,333`; `test_compiler_bomb_is_stopped` passed | - |
| R75 | Judge setting per problem: stop at first failure or run all | PBL §3.4 | n/g | DONE | `models.py:117`, `judge.py:49-50`; `test_stop_on_first_failure` passed | - |
| R76 | Score mode: partial (sum of passed weights) or all-or-nothing | PBL §3.5, A2 §3 | n/g | DONE | `scoring.py:171-177`; `test_scoring.py` passed | - |
| R77 | Best or last submission counts | PBL §3.5 | n/g | DONE | `scoring.py:187-196`, `results.py:378-381`; `test_best_and_last_attempt` passed | - |
| R78 | Optional penalty per wrong attempt | PBL §3.5 | n/g | DONE | `scoring.py:194`; `test_penalty_counts_wrong_attempts_before_the_submission` passed | - |
| R79 | Final score combines test cases and AI judge with per-problem weights (100/0 turns AI off) | PBL §3.5, A2 §3 | n/g | DONE | `scoring.py:180-184`, `models.py:118`, AI off at weight 0 `judge.py:77`; seeded Accepted = 9.9 of 10 (80% x 1 + 20% x 0.95) | - |
| R80 | Strong disagreement between test cases and AI flags the submission | PBL §3.5 | n/g | DONE | `ai_judge.py:82-89`; seed submission #4 (hard-coded) flagged; `test_disagreement_in_both_directions` passed | - |
| R81 | AI feedback shown to students after release, if the judge allows | PBL §3.5 | n/g | DONE | `student_view.py:274-280`, `Test.show_ai_feedback` `models.py:179` | - |
| R82 | Judge can override any score; results visible only after release | PBL §3.5 | n/g | DONE | See R45, R46 | - |
| R83 | AI judge: background job after the engine; sends statement, constraints, marking notes, code, language, and a summary of only overall verdict, passed count and public case outcomes | PBL §3.6, A2 §3 | n/g | DONE | `judge.py:77-81`, `ai_judge.py:66-79` | - |
| R84 | Hidden inputs and expected outputs are never sent to the AI | PBL §3.6, A2 §3 | n/g | DONE | Only public cases `ai_judge.py:58-63,70`; `test_prompt_contains_no_hidden_data_and_no_names` passed | - |
| R85 | AI returns JSON: assessment, score, reasoning, issues, time and space complexity, quality notes, confidence | PBL §3.6, A2 §3 | n/g | DONE | Strict schema `ai_judge.py:26-42` | - |
| R86 | AI looks for hard-coding, ignored constraints, inefficient solutions, cheating; flags even when all cases pass | PBL §3.6, A2 §3 | n/g | DONE | Prompt `prompts/ai_judge/v4.md`, flags `ai_judge.py:16-22,84`; `test_hard_coded_solution_that_passes_everything_is_flagged`, `test_suspicious_issues_flag_even_a_high_score` passed | - |
| R87 | The AI judge is a real LLM in the running product | PBL §3.6 | n/g | DONE | Real adapter `services/llm.py:57-83`; used only when provider, model and key are set (`llm.py:32-40`); the source of every review is stored (`models.py`, migration `0002`), logged (`worker.py:86`, `ai_judge.py`) and shown (`StaffSubmission.tsx:13`, `Student.tsx:94`); `test_real_model_is_labelled`, `test_without_key_or_model_the_mock_answers_and_says_so`, `test_failed_model_falls_back_to_a_labelled_mock_that_does_not_count`, `test_students_are_told_when_no_ai_wrote_the_feedback` passed | A fresh clone has no key, so it runs the labelled mock until a key is set. Real-model runs on 2026-12-18: **Gemini failed** (submissions 27-31, HTTP 403 "The Gemini API free tier is not available for this project"; the labelled fallback worked). After the change of provider to Groq (`openai/gpt-oss-120b`), **5 of 5 real reviews succeeded** (submissions 32-36, source `model`), see "Real AI run" |
| R88 | AI test case assistant: proposes edge-case inputs; expected outputs from the reference solution only; judge approves each case as public or hidden | PBL §3.6, A2 §3 | n/g | DONE | `services/ai_cases.py:281-319`, approve/reject `staff_problems.py:264-283`; `test_assistant_uses_the_reference_solution_and_needs_approval`, `test_assistant_may_not_send_expected_outputs` passed | Same mock-by-default caveat as R87 |
| R89 | Optional: leaderboard or standings the judge can switch on/off | PBL §3.5 | n/g | MISSING | Nothing in `backend` or `frontend` (searched for leaderboard/standing) | Optional. A2 §5: may wait |
| R90 | Analytics per test and problem: acceptance rate, average score, distribution, common verdicts | PBL §3.5 | n/g | MISSING | No endpoint or page | All of it. A2 §5: may wait |
| R91 | Optional: AI hints for students with a usage limit and logging | PBL §3.6 | n/g | MISSING | None | Optional. A2 §5: may wait |
| R92 | Emails: invitation or welcome | PBL §3.7, A2 §3 | n/g | DONE | `mailer.py:33-50`; `test_admin_creates_edits_deactivates_and_deletes`, `test_register_verify_login` check the subjects | - |
| R93 | Email: verification | PBL §3.7, A2 §3 | n/g | DONE | `mailer.py:27-30` | - |
| R94 | Email: password reset | PBL §3.7, A2 §3 | n/g | DONE | `mailer.py:41-45` | - |
| R95 | Email: test assigned or reminder before start | PBL §3.7 | n/g | DONE | Assigned: `mailer.py:53-57`. Live Mailpit had 10 "Test assigned" mails | No reminder before start (allowed by "or") |
| R96 | Email: submission received | PBL §3.7 | n/g | DONE | `mailer.py:60-64`; live Mailpit had 31 such mails | - |
| R97 | Email: results released | PBL §3.7, A2 §3 | n/g | DONE | `mailer.py:67-70`; journey test reads it from Mailpit | - |
| R98 | Emails sent in the background with retries; failure never blocks; log of sent and failed | PBL §3.7 | n/g | DONE | Queue lane `mail`, 4 attempts `handlers.py:223`, `EmailLog` `models.py:68-78`, admin view `admin.py:213-218`; `test_failed_email_never_blocks_and_is_logged` passed | - |
| R99 | Integrity monitoring: tab switches, focus loss, paste, fullscreen exit, shown to the judge; students told | PBL §3.8 (recommended) | n/g | MISSING | None | All of it. A2 §5: may wait |

## 2. Technical, architecture and tools

| ID | Requirement | PBL section | Marks | Status | Evidence (file:line or test result) | What is missing |
|---|---|---|---|---|---|---|
| R100 | Team of exactly two | PBL §1, A2 §2 | n/g | DONE | README table, report page 1 | - |
| R101 | Any web stack; frontend SPA or server pages | PBL §1 | n/g | DONE | FastAPI + React/TypeScript | - |
| R102 | Whole system starts with `docker compose up`; only Docker on the host | PBL §1, A2 §3 | n/g | DONE | Fresh clone, `docker compose -p pblaudit up -d --build --wait` exit 0, all services healthy | Cold build on another computer not tested (see S5) |
| R103 | Code execution self-hosted, no public compiler or paid API | PBL §1 | n/g | DONE | Own runner `runner/app/sandbox.py`; sandbox has `network_mode="none"` | - |
| R104 | Option A: own sandboxed runner | PBL §1 | n/g | DONE | `runner/`, `sandbox/` | - |
| R105 | Every execution in a fresh disposable container, killed and removed after | PBL §3.4, A2 §3 | n/g | DONE | `sandbox.py:252-296` (create per run, always removed); no leftover containers after the live runs | - |
| R106 | Sandbox: no network | PBL §3.4, A2 §3 | n/g | DONE | `sandbox.py:168`; live probe: all hosts unreachable; `test_no_network` passed | - |
| R107 | Sandbox: non-root user | PBL §3.4, A2 §3 | n/g | DONE | `sandbox.py:169`; live probe uid 10001 | - |
| R108 | Sandbox: read-only root filesystem with a small writable temp area | PBL §3.4, A2 §3 | n/g | DONE | `sandbox.py:170,180-181` (16 MB `/tmp`, `/work` read-only for runs); live probe | - |
| R109 | Sandbox: CPU, memory and process limits | PBL §3.4, A2 §3 | n/g | DONE | `sandbox.py:88-92` (memory, one CPU, processes, CPU time) | - |
| R110 | Sandbox: all Linux capabilities dropped (+ no-new-privileges) | PBL §3.4 | n/g | DONE | `sandbox.py:171-172`; `test_sandbox_has_no_privileges` passed | - |
| R111 | Sandbox: no access to host, database, secrets or test case files | PBL §3.4, A2 §3 | n/g | DONE | Live probe: no secrets in env, db unreachable, no case files; `test_host_files_and_secrets_are_not_there` passed | - |
| R112 | Hidden inputs and expected outputs never inside the sandbox; stdin in, comparison outside | PBL §3.4, A2 §3 | n/g | DONE | Runner never receives expected output (`runner/app/main.py:52-57`), comparison in worker `judge.py:18` | - |
| R113 | Web app has no Docker socket; runner risk documented and reduced | PBL §3.4 | n/g | DONE | Only `runner` mounts it (`docker-compose.yml:72`), internal network, token; live: no socket in `web`/`worker`; risk written in `docs/decisions.md:25-36` | Runner itself runs as root (`runner/Dockerfile`), documented |
| R114 | Workers with configurable concurrency | PBL §3.4 | n/g | DONE | `JUDGE_CONCURRENCY`, `AI_CONCURRENCY` `worker.py:80` | - |
| R115 | Retries for internal errors | PBL §3.4 | n/g | DONE | `worker.py:50-54`, `queue.py:166-173` | - |
| R116 | Recovery of stuck jobs | PBL §3.4 | n/g | DONE | `queue.py:176-192`; live hard kill of the worker: 4 jobs recovered (attempt 2) and finished | - |
| R117 | No lost submissions if the system restarts | PBL §3.4 | n/g | DONE | Jobs stored in PostgreSQL in the same transaction (`queue.py:113-136`); live graceful restart (6) and hard kill (4): all finished, each with exactly 10 case results; `test_job_delivered_twice_is_judged_once` passed | - |
| R118 | Heavy load slows judging, does not crash the website | PBL §3.4 | n/g | NOT VERIFIED | Design separates web and worker; runner caps 8 sandboxes (`runner/app/main.py:18`) | No load test was run (see T11) |
| R119 | Dockerfile for the web app: multi-stage, non-root | PBL §5 | n/g | DONE | `Dockerfile` (5 stages, `USER judge`); live `id` in web = uid 1000 | - |
| R120 | Compose starts web, database, worker, runner, mail catcher | PBL §5, A2 §3 | n/g | DONE | `docker-compose.yml`; `docker compose ps` all healthy | - |
| R121 | Language environments are prebuilt images | PBL §5 | n/g | DONE | `sandbox-python/cpp/java` services `docker-compose.yml:89-100` | - |
| R122 | Health checks on services | PBL §5 | n/g | DONE | `docker-compose.yml` web, worker, runner, db, redis; mailpit image healthcheck; all `(healthy)` live | - |
| R123 | `.env.example` lists every setting | PBL §5, A2 §3 | n/g | DONE | Committed `.env.example` covers every field of `config.py` except two internal paths | - |
| R124 | CI pipeline on every push and PR: install, lint, all tests, coverage threshold, dependency and image vulnerability scan, image build; publish only from main | PBL §5 | n/g | MISSING | No `.github/` folder or other CI config; no linter configured | All of it. A2 §5: may wait |
| R125 | At least one AI-powered CI step | PBL §5 | n/g | MISSING | None | A2 §5: may wait |
| R126 | One LLM adapter for any OpenAI-compatible endpoint | PBL §3.6 ("any provider") | n/g | DONE | `services/llm.py:166-192` | - |
| R127 | Prompts use course techniques (CLEAR, few-shot, role) and are versioned in the repo | PBL §3.6, A2 §6 | n/g | DONE | `prompts/ai_judge/v1.md`-`v4.md` (role, rules, 3 examples in v4), `prompts/test_case_assistant/v1.md`; version stored per review | - |

## 3. Database

| ID | Requirement | PBL section | Marks | Status | Evidence (file:line or test result) | What is missing |
|---|---|---|---|---|---|---|
| R128 | Real database (PostgreSQL recommended) | PBL §1 | n/g | DONE | `postgres:16-alpine` `docker-compose.yml:103`; SQLAlchemy models `models.py` | - |
| R129 | Named volume for database data | PBL §5 | n/g | DONE | `db-data` `docker-compose.yml:108,151` | - |
| R130 | Migrations are an explicit, documented step run from a container | PBL §5, A2 §3 | n/g | DONE | `backend/migrations/versions/0001_initial.py`; README "Migrate"; `docker compose run --rm migrate` ran with exit 0 | - |
| R131 | Seed command runnable from the container | PBL §5, A2 §3 | n/g | DONE | `docker compose exec web python -m app.seed --demo` ran, exit 0, 46 s | - |
| R132 | Seed: first admin, at least 2 judges, at least 10 students | PBL §5, A2 §3 | n/g | DONE | Seed output: 1 admin, 2 judges, 10 students | - |
| R133 | Seed: at least 10 problems, each with 2 public + 8 hidden cases, starter code for every language, reference solution | PBL §5, A2 §3 | n/g | DONE | DB: 10 problems, 2/8 each, all published with reference `passed`; `test_seed_creates_everything_and_twice_changes_nothing` passed | Starter code is the same generic template for every problem (`seed.py:149-150`), not problem-specific |
| R134 | Seed: one ready test with time window, access code and assigned students | PBL §5, A2 §3 | n/g | DONE | DB: "Programming Basics: Demo Test", `DEMO2026`, 10 students enrolled, open for a year | - |
| R135 | Seed: sample submissions with different verdicts | PBL §5, A2 §3 | n/g | DONE | DB: 8 submissions with Accepted, Wrong Answer, Compilation Error, Runtime Error, TLE, OLE | - |
| R136 | Seed safe to run twice, no duplicates | PBL §5, A2 §3 | n/g | DONE | Second run: identical counts in 2 s | - |
| R137 | Seed essentials (admin + settings) separately from demo data | PBL §5 | n/g | DONE | `seed.py:249-255` (without `--demo`) | Not run separately in this audit |
| R138 | No hard-coded default passwords; admin from env; seed refuses production without admin password; demo accounts only on request | PBL §5 | n/g | DONE | `seed.py:135-140,215-220`, `config.py:348-355`; `test_seed_refuses_public_passwords_in_production` passed | Compose has public `demo-only-` fallbacks (`docker-compose.yml:69,107`) that are refused in production |

## 4. Security

| ID | Requirement | PBL section | Marks | Status | Evidence (file:line or test result) | What is missing |
|---|---|---|---|---|---|---|
| R139 | Access control enforced on the server, not only by hiding buttons | PBL §2, A2 §3 | n/g | DONE | Deny-by-default dependency on every route `access.py:114-128`, `main.py:21`; ownership checks `staff_problems.py:51-56`, `staff_tests.py:58-71`, `student.py:34-39,199-205`; live checks; `test_permissions.py` passed | - |
| R140 | Hidden data never reaches a student: API, page source, JS bundle, error, log, email, sandbox file | PBL §3.2, A2 §3 | n/g | DONE | Single student serializer `student_view.py`; logs drop exception text `logs.py:291-297`; `test_hidden_leak.py` (3 tests) passed; live: no leak in 21 responses | - |
| R141 | SQL injection protection | PBL §4 | n/g | DONE | ORM only; `test_sql_injection_in_search_is_harmless` passed | - |
| R142 | XSS protection | PBL §4 | n/g | DONE | React escaping, `react-markdown` without raw HTML (`ui.tsx:168`), CSP without inline scripts `main.py:25-27` | No automated XSS test (see T10) |
| R143 | CSRF protection | PBL §4 | n/g | DONE | Required `X-Requested-With` header `access.py:116-119`; live POST without it: 403; `test_changes_need_the_csrf_header` passed | - |
| R144 | Broken access control / IDOR protection | PBL §4 | n/g | DONE | Live: other student's submission 404, other judge's problem/submission 404; `test_other_students_work_is_out_of_reach` passed | - |
| R145 | Sandbox escape protection | PBL §4 | n/g | DONE | R105-R112; `test_malicious.py` (all passed) | - |
| R146 | Input validation | PBL §4 | n/g | DONE | `schemas.py` (`extra="forbid"`, length limits, no NUL), pydantic bodies on every route | - |
| R147 | Security headers | PBL §4 | n/g | DONE | `main.py:23-40` (CSP, nosniff, DENY, Referrer-Policy, no-store); seen in live `curl -I`; `test_security_headers` passed | - |
| R148 | API keys on the server only | PBL §4 | n/g | DONE | LLM called only from the worker `llm.py:166-177`; nothing in the frontend bundle | - |
| R149 | No secrets in the repository; env vars and `.env.example` | PBL §1, A2 §3 | n/g | DONE | `.env` git-ignored (`.gitignore:1`), never committed (`git log --all -- .env` empty); the key is in no commit; the working copy of `.env.example` now has an empty key | Rotate the key (it was in the working copy and appeared once in this session's tool output) |
| R150 | Student code is untrusted text in AI prompts; resists injection; testing shown | PBL §3.6 | n/g | DONE | Random boundary per call `ai_judge.py:78`, rule in `prompts/ai_judge/v3.md`/`v4.md`; `test_code_cannot_escape_from_its_block`, `test_injection_attempt_is_flagged_by_the_mock` passed; real-model results `docs/prompt-results` | Automated tests check only the mock (regex), by design. In the Groq run the injected text did not raise the score (5 of 100), but the AI did not report it as `prompt_injection` |
| R151 | Validate AI reply before saving; retry on invalid, then unavailable | PBL §3.6 | n/g | DONE | `ai_judge.py:45-55`; `test_malformed_json_is_refused`, `test_invalid_values_are_refused` passed | - |
| R152 | AI down, slow or rate limited: verdict still produced; limited retries; unavailable; test-case-only score; flagged for review | PBL §3.6, A2 §3 | n/g | DONE | `ai_judge.py:126-133`, 3 attempts; `test_failing_ai_never_costs_the_verdict` (6 cases) passed | - |
| R153 | Store model name, prompt version and raw response; no student names or emails to the AI | PBL §3.6 | n/g | DONE | `ai_judge.py:106-111`, `models.py:272-283`; prompt has no names `ai_judge.py:66-79` | - |

## 5. Non-functional

| ID | Requirement | PBL section | Marks | Status | Evidence (file:line or test result) | What is missing |
|---|---|---|---|---|---|---|
| R154 | `/health` reports database, queue and runner | PBL §4, A2 §3 | n/g | DONE | `main.py:64-67`, `services/health.py`; live `{"status":"ok","database":"ok","queue":"ok","worker":"ok","runner":"ok"}` | - |
| R155 | Structured logging with levels | PBL §4 | n/g | DONE | JSON lines `logs.py:283-305`, `LOG_LEVEL` | - |
| R156 | Friendly error pages | PBL §4 | n/g | DONE | SPA "Page not found" `main.tsx:76`; generic 500 message `main.py:50-55` | - |
| R157 | 50 concurrent students; median submit-to-verdict under 10 s; proven by simulation | PBL §4 | n/g | MISSING | No simulation or load test. Live, single user: Accepted 5-6 s, TLE 29-49 s | Simulation and report. A2 §5: may wait |
| R158 | Clean, responsive UI; solve view works on a laptop | PBL §4 | n/g | DONE | `styles.css` grid layout, `docs/screenshots/09-student-solve-view.png` | Only one `@media` rule; problem tabs overflow and need horizontal scrolling with 6 problems |

## 6. Testing

| ID | Requirement | PBL section | Marks | Status | Evidence (file:line or test result) | What is missing |
|---|---|---|---|---|---|---|
| T1 | Unit tests: comparison modes, verdict mapping, scoring, timer and test status, permission checks, AI response validation | PBL §6, A2 §4 | n/g | DONE | `test_compare.py`, `test_verdicts.py`, `test_scoring.py`, `test_timing.py`, `test_permissions.py`, `test_ai.py`: all passed | - |
| T2 | Integration/API tests for every endpoint: success, failure and wrong role | PBL §6 | n/g | PARTIAL | Wrong role and anonymous for **every** route: `test_permissions.py:19-41`; many success/failure tests in `test_accounts/teacher/student.py` | No proof that every endpoint has success and failure tests (for example `POST /api/admin/users/{id}/invite`, `GET /api/admin/audit`) |
| T3 | Student cannot reach teacher/admin features or other students' code | PBL §6, A2 §4 | n/g | DONE | `test_permissions.py`, `test_other_students_work_is_out_of_reach`, `test_other_judge_gets_nothing_and_admin_only_reads` passed | - |
| T4 | Hidden test case leak test over every student endpoint, errors and failed hidden results | PBL §6, A2 §4 | n/g | DONE | `test_hidden_leak.py:59-153` passed (released and unreleased, emails, logs, error page) | - |
| T5 | Engine tests: each verdict in every language (A2: at least two languages) | PBL §6, A2 §4 | n/g | DONE | `test_every_verdict_in_every_language` 21 cases passed; same 21 reproduced live | - |
| T6 | Malicious tests: infinite loop, fork bomb, memory bomb, huge output, host files/env, network, fill disk, find case files; others unaffected | PBL §6, A2 §4 | n/g | DONE | `test_malicious.py` (25 test functions/params) passed, including `test_fork_bomb_is_contained_and_others_still_work`, `test_disk_cannot_be_filled`, `test_one_student_cannot_see_the_files_of_another` | - |
| T7 | AI tests with mocked LLM: valid, malformed, invalid values, timeout, provider error, rate limit, injection; correct, wrong, hard-coded flagged, disagreement flagged; no real provider | PBL §6, A2 §4 | n/g | DONE | `test_ai.py` passed; fake transport `test_ai.py:21-44` | - |
| T8 | Email tests with fake transport: recipient, subject and content per type; send failure | PBL §6 | n/g | PARTIAL | `FakeMail` `conftest.py:100-123`; subjects and recipients asserted for all 7 types; failure `test_failed_email_never_blocks_and_is_logged` | Body content asserted only for verify/reset links and the auto-submit text, not for every type |
| T9 | End-to-end browser test: admin creates judge and student, judge creates problem with public/hidden cases and a test, student runs and submits, verdict, release, student sees results | PBL §6, A2 §4 | n/g | DONE | `test_journey.py:198-232` (Playwright, Chromium) passed | - |
| T10 | Security tests: OWASP ZAP baseline with findings and fixes; automated XSS, SQLi, access control, rate limit tests | PBL §6 | n/g | PARTIAL | SQLi, access control, rate limit tests passed | No ZAP scan or report; no automated XSS test (no test injects `<script>` or similar). ZAP: A2 §5 may wait |
| T11 | Simulation test with N virtual users, realistic mix, result checks, report (requests, success rate, p50/p95, CPU/memory) | PBL §6 | n/g | MISSING | None | All of it. A2 §5: may wait |
| T12 | Seed tests: empty DB, everything exists, references pass through the real engine, second run no duplicates | PBL §6 | n/g | DONE | `test_seed.py:19-41` passed | - |
| T13 | Coverage at least 70% on backend, reported in CI | PBL §6 | n/g | MISSING | `pytest-cov` not in `backend/requirements-dev.txt` | A2 §5: may wait |
| T14 | Test case document: ID, requirement, steps, expected, actual, pass/fail, AI-generated marked with corrections | PBL §6 | n/g | MISSING | `docs/requirements.md` is a requirement/evidence list, not this table | A2 §5: may wait ("full test case document") |
| T15 | All tests run inside the container with one command | PBL §6, A2 §4 | n/g | DONE | `docker compose run --rm tests`: 279 passed at audit, 296 passed after fixes 2 and 3 | - |
| T16 | All tests run in CI | PBL §6 | n/g | MISSING | No CI | A2 §5: may wait |
| T17 | Test output saved in the repository | A2 §4 | n/g | DONE | `docs/test-output.txt` (279 passed), screenshot 16 | - |

## 7. Documentation, report, diagrams

| ID | Requirement | PBL section | Marks | Status | Evidence (file:line or test result) | What is missing |
|---|---|---|---|---|---|---|
| D1 | README: set up, run, test and troubleshoot from scratch | PBL §5, A2 §3 | n/g | DONE | `README.md`; this audit followed it in a fresh clone | - |
| D2 | README: names and roll numbers at the top | A2 §2, §6 | n/g | DONE | `README.md:3-6` | - |
| D3 | README: project description, exact start/migrate/seed/test commands, demo logins from `.env.example`, supported languages | A2 §6 | n/g | DONE | `README.md` sections What it is, Start, Migrate, Seed, Demo accounts, Test | - |
| D4 | AI usage log, one entry per significant interaction with date, tool, task, prompt, output summary, what was wrong, what changed | PBL §7, A2 §7.3 | n/g | DONE | `docs/ai-usage-log.md`, report 7.3: 24 entries (A2 asks 15) | - |
| D5 | Real examples of wrong/insecure/hallucinated AI code with detection and fix: PBL at least 5, A2 at least 3 | PBL §7, A2 §7.3 | n/g | DONE | Report entries 4, 10, 11, 12, 13 marked "real example of wrong AI code" (5) | - |
| D6 | Comparison of at least two AI tools on the same task, with conclusions | PBL §7, A2 §7.4 | n/g | DONE | Report 7.4 (Claude Opus 5.5 vs Gemini 3.5 Flash-Lite, sandbox runner); `docs/tool-comparison/` | The report itself says neither output was run and that Claude judged its own work |
| D7 | Evolution of the AI judge prompt with results on correct, wrong and hard-coded samples | PBL §7, A2 §7.5 | n/g | DONE | Report 7.5, `prompts/ai_judge/v1-v4.md`, `docs/prompt-results/` | Results show the real model called a wrong solution "likely correct, 100" with v4 (twice). Discuss it |
| D8 | A2 report: group details with repo link | A2 §7.1 | n/g | DONE | Report page 1 | - |
| D9 | A2 report: every AI tool and model, who used it, for which parts | A2 §7.2 | n/g | DONE | Report 7.2 | All AI use is attributed to Zaeem only (see S2) |
| D10 | A2 report: percentage of code by AI vs by you, and what you verified | A2 §7.6 | n/g | DONE | Report 7.6 ("100% AI") | - |
| D11 | A2 report: at least 12 screenshots of the 14 listed subjects, each with figure number and caption | A2 §7.7 | n/g | DONE | Report 7.7: Figures 1-17 with captions cover all 14 subjects; `docs/screenshots/` | - |
| D12 | Responsible AI report: fairness across styles/languages with measured agreement | PBL §8 | n/g | MISSING | None | A2 §5: may wait |
| D13 | Responsible AI report: reliability of AI-generated test cases | PBL §8 | n/g | MISSING | None | A2 §5: may wait |
| D14 | Responsible AI report: transparency and human oversight | PBL §8 | n/g | MISSING | Product tells students AI is used (`Solve.tsx:28`), but no report | A2 §5: may wait |
| D15 | Responsible AI report: privacy (exact data sent to the AI) | PBL §8 | n/g | MISSING | Facts exist in code (`ai_judge.py:66-79`), no report | A2 §5: may wait |
| D16 | Responsible AI report: academic integrity limits | PBL §8 | n/g | MISSING | None | A2 §5: may wait |
| D17 | Responsible AI report: sandbox threat model (attack -> control) | PBL §8 | n/g | PARTIAL | Docker socket risk in `docs/decisions.md:25-36` | A full attack/control table in the report |
| D18 | Responsible AI report: security audit (ZAP and static analysis) | PBL §8 | n/g | MISSING | None | A2 §5: may wait |
| D19 | Report length 3-5 pages | PBL §8 | n/g | MISSING | No report | - |

## 8. Submission format and deliverables

| ID | Requirement | PBL section | Marks | Status | Evidence (file:line or test result) | What is missing |
|---|---|---|---|---|---|---|
| S1 | Public GitHub repository, one per group | A2 §6, §8 | n/g | DONE | `gh repo view`: `razah3655-alt/online-code-judge` is PUBLIC | - |
| S2 | Commits and pull requests from **both** members; history shows both contributions | PBL §1, §9, A2 §2, §6 | n/g | MISSING | All 39 non-merge commits are by `Zaeem`; account `razah3655-alt` has 0 non-merge commits, only GitHub merge commits; all 12 PRs were opened by `zaym48285`. Report 7.6 says Zaeem "merged pull requests 1 to 11, with a second GitHub account (razah3655-alt). No other person reviewed them." | Real commits and PRs by Syed Hassan Raza from his own account. Highest risk item |
| S3 | Work through branches and pull requests | PBL §1, A2 §6 | n/g | PARTIAL | 12 merged PRs from phase branches | PRs were opened after the work was done (`docs/decisions.md:44`), not during it |
| S4 | Repo contains source, compose file, Dockerfiles, seed, tests, versioned prompts, README | A2 §6 | n/g | DONE | All present in `origin/main` | - |
| S5 | Works from a fresh clone on another computer with only Docker | A2 §6 | n/g | NOT VERIFIED | Fresh clone on **this** computer, separate project name: started, migrated, seeded twice, 279 tests passed | Build cache was warm. A cold build on a second machine was not tested |
| S6 | AI usage report as PDF or DOCX | A2 §7, §8 | n/g | DONE | `docs/AI_Usage_Report.pdf`, `.docx` | - |
| S7 | Both members must be able to explain every part | A2 §2 | n/g | NOT VERIFIED | Cannot be checked from the repository | Manual |
| S8 | Both members submit the same files | A2 §8 | n/g | NOT VERIFIED | Outside the repository | Manual |
| S9 | Coverage report and test case document delivered | PBL §9 | n/g | MISSING | See T13, T14 | A2 §5: may wait |
| S10 | CI configuration and link to a successful run | PBL §9 | n/g | MISSING | No CI | A2 §5: may wait |
| S11 | Responsible AI and Security Report with ZAP and simulation reports attached | PBL §9 | n/g | MISSING | See D12-D19, T10, T11 | A2 §5: may wait |
| S12 | Final live demo including a malicious submission safely contained | PBL §9 | n/g | NOT VERIFIED | Platform can do it (fork bomb test passes, Figure 17) | Manual, at the demo |

---

## After the table

### 1. Count of each status

| Status | Count |
|---|---|
| DONE | 171 |
| PARTIAL | 6 |
| MISSING | 23 |
| NOT VERIFIED | 5 |
| AMBIGUOUS | 1 |
| **Total** | **206** |

Of the 23 MISSING items, 22 are things Assignment 2 section 5 allows to be left for the final submission (CI, ZAP,
simulation, coverage, test case document, integrity monitoring, hints, leaderboard and standings, analytics,
Responsible AI report). The one that is not deferrable is **S2** (commits and pull requests from both members), so it
is the only hard failure against Assignment 2 today. All 23 are still required by the PBL document for the final
submission, except the optional R89 and R91.

Ambiguity also noted: the prompt pointed to `docs/PBL.pdf`, which does not exist; `docs/PBL.docx` was used.

### 2. Marks at risk

Neither document contains marks or a rubric, so no mark estimate is given. Ranked by risk instead:

1. **High:** S2. Assignment 2 says twice that both members must make commits and pull requests, and the history shows
   none from member B. This can affect the whole group grade or raise an integrity question.
2. **High (final submission):** CI (R124, R125, T16, S10), simulation and performance (T11, R157, R118), ZAP and XSS
   tests (T10), coverage (T13), test case document (T14), Responsible AI report (D12-D19). These are mandatory in the PBL
   document even though Assignment 2 lets them wait.
3. **Medium:** R70 (no CPU-time limit), R11 (admin email
   settings), T2, T8.
4. **Low:** R89-R91, R99 (optional or recommended features), R50.

### 3. Fix list (priority: marks first, then effort)

| # | Fix | Items | Effort |
|---|---|---|---|
| 1 | **Done (no commit needed); rotation is yours.** Remove the API key from the working copy of `.env.example` now, revoke/rotate it at the provider, and keep it only in `.env` | B1, R149 | 5 min |
| 2 | Member B makes real commits and opens and merges real pull requests from his own account (for example on the final-submission work below), and his part is stated truthfully in the report | S2, S3, D9 | ongoing |
| 3 | **Done: code in `853b858`, HTTP status in the worker log in `24aedf8`, real-model run with Groq on 2026-12-18 (Gemini had failed with HTTP 403).** Make the demo run a real model through `.env` (not the mock), and say in the README that the default is a rule-based mock | R87, R88 | 15 min |
| 4 | **CPU limit done in `8f82dde`. Stopping after the first TLE was not done: see the options under B4.** Add a CPU-time limit (ulimit `cpu`) or a TLE check on the measured `cpu_ms`; consider stopping a submission's remaining cases after the first TLE | R70, B3, B4 | 1-2 h |
| 5 | GitHub Actions: build, lint (ruff + `tsc`), `docker compose run --rm tests`, `pytest-cov` with `--cov-fail-under=70`, `pip-audit`/`npm audit`, Trivy image scan, build, push from `main` only, plus one AI step (e.g. AI summary of failures) | R124, R125, T13, T16, S10 | 0.5-1 day |
| 6 | Simulation script (Locust or a custom script) with a user-count parameter, mixed verdicts, result checks and a report; run it at 50 users | T11, R157, R118 | 1 day |
| 7 | ZAP baseline scan against the compose stack, plus an automated XSS test (e.g. `<img onerror>` in a problem statement and student name, checked in the page) | T10, D18 | 0.5 day |
| 8 | Test case document in the required table format, marking AI-generated tests and corrections | T14, S9 | 0.5 day |
| 9 | Responsible AI and Security Report (3-5 pages, 7 topics), with the fairness experiment (same solution in several styles and languages, agreement rate) | D12-D19, S11 | 1-2 days |
| 10 | Extend email tests to assert body content per type; add success/failure API tests for the remaining endpoints | T8, T2 | 2-3 h |
| 11 | Admin email settings page (at least view SMTP host/port/sender, test-send) | R11 | 2 h |
| 12 | Analytics per test and problem (acceptance rate, average, distribution, common verdicts) | R90 | 0.5 day |
| 13 | Leaderboard/standings with on/off switch; integrity monitoring; AI hints | R47, R89, R99, R91 | 1-2 days |
| 14 | Cold-build check on a second computer | S5 | 1 h |

### 4. Bugs found that are not PBL requirements

| # | Bug | Where | Severity | How found |
|---|---|---|---|---|
| B1 | The uncommitted working copy of `.env.example` contains a real-looking `LLM_API_KEY` and switches `AI_JUDGE_PROMPT_VERSION` back to `v3`. One `git add -A` would publish the key in a public repository. It is also in a OneDrive-synced folder. Not in Git history (`git log -S` is empty) | `.env.example:61,64` (working tree) | High | `git diff`. **Fixed in the working copy; rotate the key** |
| B2 | Memory Limit Exceeded can be faked: the check searches the program's own stdout/stderr for `MemoryError`, `std::bad_alloc` or `java.lang.OutOfMemoryError`. A program that prints that text and exits non-zero gets MLE instead of Runtime Error | `services/verdicts.py:115` | Low | Code reading |
| B3 | Time Limit Exceeded uses Docker's start/finish timestamps (wall time, including container start-up). Under load, a correct program near the limit can get a false TLE. CPU time is measured but ignored | `runner/app/sandbox.py:285`, `services/verdicts.py:117` | Medium | Code reading; not reproduced under load. **Still open:** fix 3 added a CPU limit but kept the wall-time limit unchanged (AGENTS.md: never weaken a sandbox limit) |
| B4 | A TLE submission keeps judging all 10 cases at the full limit (stop on first failure is off by default): 28.6 s (Python/C++) and 48.9 s (Java) to verdict live. Four such submissions occupy all `JUDGE_CONCURRENCY=4` judge threads, which threatens the "median under 10 s" goal | `services/judge.py:46-50`, `models.py:117` | Medium | Live run. **Still open** by design, see the options below |
| B5 | Auto-submit at time-up counts Internal Error submissions against the limit, but a manual Submit does not, so a student who had platform faults may lose the automatic submission | `services/attempts.py:318` vs `routers/student.py:165` | Low | Code reading |
| B6 | An unverified account with the correct password gets a distinct 403 "Please verify your email address first", which tells an attacker the password is right (other failures return one generic 401) | `routers/auth.py:288-289` | Low | Code reading |
| B7 | The AI judge with the real model is unreliable on some samples (v4 rated a wrong "sum" solution "likely correct, 100" in both runs; the same wrong solution got 20, 70 and 25 points). Mitigated by the disagreement flag and small weight | `docs/prompt-results`, `docs/decisions.md:41-43` | Medium (quality) | Project's own documents |

#### Options for B4 (the PBL document needs results for every case when the judge chooses "run all")

| Option | Effect | Grading change? |
|---|---|---|
| A. Run the cases of one submission in parallel (for example 3-4 sandboxes at once) | TLE verdict in roughly a third of the time; same results | No, but more CPU contention, so more risk of B3 false TLEs; needs a CPU-time-based verdict first |
| B. Default "stop at first failure" to on for new problems (teacher can still choose "run all") | TLE verdict in one limit (~3-5 s) where the teacher keeps the default | Yes for partial scores, but it is the teacher's documented choice |
| C. After a TLE on one case, run the remaining cases with the same limit but stop the submission after K consecutive TLEs, marking the rest skipped | Fast for infinite loops | Yes: overrides "run all"; conflicts with PBL §3.4 |
| D. Leave as is, document it, and rely on `JUDGE_CONCURRENCY` | No change | No |

### 5. Things you must do by hand

- **Rotate the API key** in B1 at the provider, and clean the working copy of `.env.example` (do not commit it).
- **Member B (Syed Hassan Raza)** must make his own commits and pull requests from his own GitHub account, and both
  members must be able to explain every part (A2 §2).
- **Correct the report** if member B's real contribution differs from what it says now; record only what really happened.
- **Test a cold build** from a fresh clone on another computer with only Docker installed.
- **Live demo:** prepare a real model in `.env`, and show a malicious submission (fork bomb or infinite loop) being
  contained. Rehearse it; TLE verdicts take 30-50 s with the demo problems.
- **Final-submission documents:** Responsible AI and Security Report (3-5 pages), ZAP report, simulation report, coverage
  report, test case document, CI run link.
- **Screenshots** for the final report (CI run, ZAP, simulation results) once those exist. The 17 Assignment 2
  screenshots are already in `docs/screenshots` with captions in the report.
- **Submission:** both members submit the same files (repository link and report).

### Final re-read

Both documents were read again after the tables were written, line by line against the IDs:

- PBL §1 (rules) -> R100-R104, R128, R149, S2, S3. §2 (roles) -> R1-R15, R40-R53. §3.1 -> R54-R58. §3.2 -> R16-R26.
  §3.3 -> R27-R39. §3.4 -> R59-R75, R105-R118. §3.5 -> R76-R82, R89, R90. §3.6 -> R83-R88, R91, R126, R127, R150-R153.
  §3.7 -> R92-R98. §3.8 -> R99. §4 -> R141-R148, R154-R158. §5 -> R119-R125, R129-R138, D1. §6 -> T1-T16. §7 -> D4-D7.
  §8 -> D12-D19. §9 -> S4, S6, S9-S12.
- Assignment 2 §2 -> R100, D2, S2, S7. §3 (every bullet) -> covered by the rows marked "A2 §3". §4 -> T1, T3-T7, T9,
  T15, T17. §5 -> noted as "A2 §5: may wait". §6 -> S1, S3, S4, S5, D3, R127. §7.1-7.7 -> D4-D11. §8 -> S1, S6, S8.

No requirement was skipped. "Choose any web stack" and "use any AI tool" are permissions, not requirements, and are
recorded only as R101 and within D4.
