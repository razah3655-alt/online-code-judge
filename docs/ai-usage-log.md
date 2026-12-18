# AI usage log

Fields follow section 7.3 of the assignment. Entries 1 to 12 were written on 2026-12-15, after the work, from the saved
session transcripts and the Git history. Nothing is invented: where a field has little to say, it says so.

- **Tool and model** of every entry: Claude Code with Claude Opus 5.5 (`claude-opus-5-5`). In entries 19 to 21 and 24 Claude Code
  also sent tasks to a second model, which is named there.
- **Member** of every entry: Zaeem Ul Hassan (48285), who ran all of these sessions.
- **What you changed** describes what Claude changed after finding the problem. What Zaeem decided and checked is in
  section 7.6 of the report.
- Three long prompts started most of the work. They are at the end as P1, P2 and P3.

### 1. Foundation
- **Date:** 2026-12-15. **Prompt used:** P1, step 1
- **Task:** Compose stack, database models, migration, job queue, `/health`
- **Summary of the output:** Eight services, the data model, a queue with PostgreSQL as truth and Redis as signal
- **What was wrong or missing:** The `alembic` command failed because the app folder was not on its import path
- **What you changed:** Set the path in `alembic.ini`. Then checked that `/health` also reports real failures

### 2. Accounts and access control
- **Date:** 2026-12-15. **Prompt used:** P1, step 2
- **Task:** Login, admin login, email verification, password reset, roles, admin features
- **Summary of the output:** API with access denied by default, background emails, admin pages, tests
- **What was wrong or missing:** Commands that wrote many files at once were longer than Windows allows, and nothing ran
- **What you changed:** Wrote the files one by one. The tests for this phase and the pure logic passed (67)

### 3. Docker builds on a slow network
- **Date:** 2026-12-15. **Prompt used:** P1, working rules
- **Task:** Make image builds reliable
- **Summary of the output:** A Dockerfile with several stages
- **What was wrong or missing:** A build failed. The base image was not tied to a Debian release, and the order of the
  stages downloaded the browser again after every code change
- **What you changed:** Pinned Debian, moved the packages before the code, added a pip cache, longer timeouts and retries

### 4. Sandbox runner (real example of wrong AI code)
- **Date:** 2026-12-15. **Prompt used:** P1, sandbox rules and step 3
- **Task:** Run untrusted code in one container per compile and test case
- **Summary of the output:** Runner service, launcher in C, three language images
- **What was wrong or missing:** Stopping a program could block. A program that floods its output took 60 seconds to stop and
  a fork bomb 30 seconds. Docker finishes writing pending output before it completes a kill, and the runner held the
  connection open without reading it
- **How it was detected:** The malicious code tests took 557 seconds. The runner log showed the step that was waiting
- **What you changed:** The runner closes the connection before it kills. The same tests took 96 seconds

### 5. Verdicts, comparison and scoring
- **Date:** 2026-12-15. **Prompt used:** P1, step 3
- **Task:** Turn measurements into verdicts and marks
- **Summary of the output:** Plain functions with unit tests, and every verdict tested in three languages
- **What was wrong or missing:** Nothing was found in this part
- **What you changed:** Nothing

### 6. Judge features
- **Date:** 2026-12-15. **Prompt used:** P1, step 4
- **Task:** Problems, reference check, tests, rejudge, override, release
- **Summary of the output:** API and tests
- **What was wrong or missing:** The pages were missing. Only the API was written
- **What you changed:** The pages followed in entries 10 and 11

### 7. Student features
- **Date:** 2026-12-15. **Prompt used:** P1, step 5
- **Task:** Join, timer, autosave, Run, Submit, history, and one function that decides what a student may see
- **Summary of the output:** API, and tests for student features and permissions (74 passed)
- **What was wrong or missing:** The pages were missing
- **What you changed:** The pages followed in entry 10

### 8. AI judge and test case assistant
- **Date:** 2026-12-15. **Prompt used:** P1, step 6
- **Task:** Prompts, adapter for any OpenAI-compatible service, mock, strict validation, flags
- **Summary of the output:** Three versions of the judge prompt, one of the assistant prompt, and tests
- **What was wrong or missing:** It was tested with the mock only, never with a real model
- **What you changed:** Nothing yet. A run with a real model is still needed for section 7.5 of the report

### 9. Do the leak tests notice a leak?
- **Date:** 2026-12-15. **Prompt used:** P1, security rules, and P2, point 4
- **Task:** Put leaks into a copy of the code on purpose and run the leak tests on it
- **Summary of the output:** With a hidden output added to the student view, 2 of 4 leak tests failed, as they should. On the
  real code all 4 passed
- **What was wrong or missing:** A test that always passes proves nothing, so this was checked. A first attempt in the
  session before was cut off, and its result was not saved
- **What you changed:** No change to the product

### 10. Student pages and results view (real example of wrong AI code)
- **Date:** 2026-12-15. **Prompt used:** P2
- **Task:** Solve view, timer, autosave, history and results
- **Summary of the output:** React pages with the Monaco editor
- **What was wrong or missing:** The results view tested `r.stdout === undefined`, but the API can send `null`. The solve page
  was too long. The connection also broke while files were being written
- **How it was detected:** The user named the mistake in P2
- **What you changed:** Compared with `== null`, split the page into two files

### 11. Judge pages (real example of wrong AI code)
- **Date:** 2026-12-15. **Prompt used:** P2
- **Task:** Problem form, test cases, checks, tests and submissions
- **Summary of the output:** One page at a time, with a type check after each
- **What was wrong or missing:** When the editor loaded text from the server, this counted as a change by the user
- **How it was detected:** Claude noticed it while using the editor in the problem form
- **What you changed:** The editor reports only changes made by the user

### 12. Browser test of the complete journey (real example of wrong AI code)
- **Date:** 2026-12-15. **Prompt used:** P3, step 2
- **Task:** First run of `test_journey.py`, which an interrupted session had left untested
- **Summary of the output:** A test with three browser windows for admin, judge and student
- **What was wrong or missing:** Three mistakes in the test, none in the product. "Name" matched two fields, the text with
  the number of test cases also contains the status "draft", and the test opened submission #2 as the correct one. A Run
  also uses a number, so the correct one was #3
- **How it was detected:** By running it and reading each failure
- **What you changed:** Exact labels, the complete text, and the submission is found by its verdict

### 13. Fork bomb reported as a platform fault (real example of wrong AI code)
- **Date:** 2026-12-15. **Prompt used:** P3, step 3
- **Task:** Find out why 2 of 276 tests failed in the first full run
- **Summary of the output:** The same bomb was run 20 times. 7 of 20 runs ended in a platform error instead of a verdict
- **What was wrong or missing:** Three mistakes in the runner. Processes that were left behind could print after the
  report of the launcher, so the runner did not find it. The error then cut the connection, and the next request failed
  too. And the runner waited for a container that was slow to die, gave up, and left it behind
- **How it was detected:** Repeated runs, the runner log, and watching a container that was stuck at its memory limit
- **What you changed:** The launcher kills what is left before it reports, a known verdict no longer waits, removal is
  tried again later, and a fault is a normal answer. No limit was changed. Then 150 runs without a platform error

### 14. Test that expected one verdict for a bomb with several limits
- **Date:** 2026-12-15. **Prompt used:** P3, step 3
- **Task:** The C++ bomb sometimes got Memory Limit Exceeded, which the test did not allow
- **Summary of the output:** The kernel confirmed that the memory was really full, so the verdict was right
- **What was wrong or missing:** The test gave the bomb only 64 MB, so two limits were reached at the same time
- **What you changed:** The strict test now uses 256 MB, so that only the process limit matters. New tests cover the case with
  64 MB and the processes left behind

### 15. Documents and fresh clone check
- **Date:** 2026-12-15. **Prompt used:** P3, step 4
- **Task:** README, requirements, decisions, this log, and a check from a fresh clone
- **Summary of the output:** These documents
- **What was wrong or missing:** The first version of entry 9 claimed more than the transcripts showed, and the AI features were
  marked as passed although they never ran with a real model. The fresh clone itself showed no problem (279 passed)
- **What you changed:** Corrected entry 9 and marked the two AI requirements as partial

### 16. Publishing on GitHub
- **Date:** 2026-12-15. **Prompt used:** "Put the author name and email above on all existing commits in all branches,
  keeping dates and messages", with steps for a backup, the push and the first pull request
- **Task:** Scan for personal data, correct the author of the commits, push, open pull request 1
- **Summary of the output:** A verified backup, rewritten authors, ten branches on GitHub and the first pull request
- **What was wrong or missing:** A test looked for the Windows user name of one computer, so it proved nothing on any other
  computer. The prompt also named two different authors
- **What you changed:** The test now accepts only the accounts built into the image. The user decided the author. A
  comparison before and after showed that only the author had changed

### 17. Screenshots and draft of the report
- **Date:** 2026-12-15. **Prompt used:** "Use Playwright to take every section 7.7 screenshot that is a web page [...] Use
  only the real running app", and "Create docs/AI_Usage_Report.docx with every part of section 7 in order"
- **Task:** Take the web screenshots and write the draft of the report
- **Summary of the output:** 14 screenshots of the running app, and a draft with marked gaps
- **What was wrong or missing:** The first try to type code into the editor failed. The editor indents new lines by itself,
  so the last line ended up inside the loop. The AI screenshots show the mock, not a real model
- **What you changed:** Used code without nested lines and took the pictures again. The captions say that it is the mock

### 18. Terminal screenshots and pull requests 2 to 9
- **Date:** 2026-12-15. **Prompt used:** "open a real, visible PowerShell window in the project folder, run the real
  command, wait for it to finish, and capture only that window", and "Open the remaining pull requests in order"
- **Task:** Three terminal screenshots, and one pull request after the other, merged by Zaeem with a second GitHub
  account
- **Summary of the output:** Screenshots of the start, the seed and a full test run (279 passed, 0 failed), and pull
  requests 2 to 9. After the last merge, main had the same files as phase-8-readme
- **What was wrong or missing:** The seed picture was mostly empty, and the normal prompt would have shown the Windows
  user name
- **What you changed:** Made the window smaller and took the picture again. The prompt was shortened in all three

### 19. First runs with a real model
- **Date:** 2026-12-16. **Prompt used:** "Use qwen3:4b through .env, and never commit .env", later "Use Gemini instead of
  qwen3:4b, because the local model is too slow"
- **Task:** Run the AI judge prompt with a real model instead of the mock
- **Summary of the output:** Prompt versions 1 to 3 ran on four samples with `gemini-3.5-flash-lite`
- **What was wrong or missing:** The local model `qwen3:4b` was too slow. Two runs were stopped, after five replies and
  after one. Only the second run is saved. `gemini-3.8-flash` and `gemini-3.7-flash` did not answer in time. All four
  replies to prompt version 1 were refused, because the model invented its own words for the assessment
- **What you changed:** Chose the faster model. The comparison tool now saves complete replies, and waits and asks again if
  the service is busy

### 20. Prompt version 4
- **Date:** 2026-12-16. **Prompt used:** "Find its real mistakes, write one improved version without editing the old one, and
  run the same samples. [...] Report honestly, even if it isn't better"
- **Task:** Test prompt version 3 on harder samples and improve it
- **Summary of the output:** Four new samples about prime numbers, prompt version 4, and two runs of both versions
- **What was wrong or missing:** With version 3 an almost correct solution got 75 points but was called likely incorrect. One
  of 16 replies had a bracket in the wrong place and was refused. Hard-coded code got 0 or 10 points
- **What you changed:** Version 4 ties the assessment to the score. In two runs both matched, and no reply was refused. The
  confidence did not improve: it is now always 1. Version 4 is the active version

### 21. Tool comparison and new AI screenshots
- **Date:** 2026-12-16. **Prompt used:** "Write your own answer to the report's task first, then give [the second model] the
  same task. Save both full outputs, fill in the table and draft a conclusion from the evidence"
- **Task:** Compare Claude Opus 5.5 with `gemini-3.5-flash-lite` on the sandbox runner, and take the two AI screenshots again
- **Summary of the output:** Two complete answers in `docs/tool-comparison`, a table, a conclusion drafted by Claude, and
  screenshots 08 and 13 with Gemini
- **What was wrong or missing:** The code from Gemini uses an option that does not exist (`memsw_limit` instead of
  `memswap_limit`). The test case assistant called the rising numbers -5 to -1 "descending"
- **What you changed:** Nothing in the two answers. Both were read and their options were checked against the Docker SDK.
  Neither was run with Docker

### 22. Final test run and check for the API key
- **Date:** 2026-12-16. **Prompt used:** "Run the full test suite once and save the output", and "Never print or commit the
  key"
- **Task:** Last test run on the final code, finish the report, and make sure that the key stays out of the repository
- **Summary of the output:** 279 passed, 0 failed, 0 skipped, and a check of all files and commits for the key
- **What was wrong or missing:** The first check read an empty line in `.env` instead of the key, so it proved nothing. It
  also did not stop the commit when it reported a problem
- **What you changed:** The check now reads the real key and stops the work if it finds it. It found the key in no file and
  in no commit

### 23. Correction of who did the work
- **Date:** 2026-12-16. **Prompt used:** "Both GitHub accounts, zaym48285 and razah3655-alt, are mine. I did all the work so
  far, including every merge"
- **Task:** Correct the report and the documents
- **Summary of the output:** Corrected names, section 7.6, requirement 6.3 and the progress file
- **What was wrong or missing:** The report said that the second member had merged the pull requests. Requirement 6.3 was
  marked as partial because of that
- **What you changed:** The merges are now described as Zaeem's work with a second account. Requirement 6.3 is not met

### 24. Five checks in the running app
- **Date:** 2026-12-16. **Prompt used:** "Run the five checks yourself in the real app with Playwright, using student10"
- **Task:** Automated checks by Claude Code: the three logins, a correct solution, an endless loop, a failed hidden test case,
  and the emails
- **Summary of the output:** All five passed. For a hidden case the server sent only its number, the mark "hidden" and the
  verdict. No hidden data was found in the pages, the server's answers or the emails
- **What was wrong or missing:** Two mistakes in the check, none in the app. It read the server's answers too late, and it
  took the number 100000 for a leak, although the public text of the problem contains it. The AI judge gave the same wrong
  solution 20, 70 and 25 points in three submissions
- **What you changed:** Corrected the check and ran it again. The app was not changed. The unstable AI score is now in the
  report

### 25. Audit against the PBL document
- **Date:** 2026-12-18. **Prompt used:** "You are auditing my Online Code Judge Platform against its PBL assignment document.
  Act like a strict examiner. Do NOT change any code in this step"
- **Task:** Check every requirement of the PBL document and the assignment against the code, in a fresh clone with its own
  compose project and no API key
- **Summary of the output:** `PBL_AUDIT.md` with 206 requirements (169 done, 8 partial, 23 missing, 5 not verified, 1
  ambiguous), a fix list and 7 bugs outside the PBL. The checks run were: the test suite (279 passed), the seed twice,
  21 verdict programs in three languages (all matched), access control, a sandbox probe, and a worker restart
- **What was wrong or missing:** Two mistakes by Claude Code. It wrote the first characters of the API key into the audit
  file, and one tool output showed the key while it read the uncommitted changes. The audit found the key in the working
  copy of `.env.example`; it was never in a commit
- **What you changed:** The key characters were removed from the audit file. Zaeem was told to rotate the key

### 26. Fixes 1 to 4 of the audit
- **Date:** 2026-12-18. **Prompt used:** "Approved: do items 1-4 of the fix list, one at a time, with a separate commit for
  each code change", and the follow-up decisions (option D for slow Time Limit Exceeded, prompt v4, this log entry,
  the test output, viva notes)
- **Task:** Empty the key in `.env.example`; show and log whether a real model or the mock wrote each AI review; add a
  CPU-time limit to the sandbox; decide what to do about slow Time Limit Exceeded verdicts
- **Summary of the output:** Commit `853b858` (the source of each AI review, migration `0002`, labels on both pages, the
  mock as a labelled fallback that does not count), commit `8f82dde` (CPU-time limit with tests for a busy loop and a
  sleeping program in each language), and the "stop at first failure" setting on the demo problem Prime Check. No real
  AI call was made. TLE time to verdict was measured before and after the CPU limit: 26.8 / 26.8 / 47.4 s and
  24.4 / 24.4 / 48.2 s for Python, C++ and Java
- **What was wrong or missing:** A new test failed because its data was wrong: the mock only treats an input of more
  than one character as hard-coded. Claude Code first wrote in `docs/decisions.md` that the wall-time limit usually
  stops busy loops before the CPU limit; its own measurement showed this is only true for Java. Stopping a submission at
  the first TLE was not done, because the PBL document lets the judge choose to run every case
- **What you changed:** The test got two-digit inputs, with the same assertions. The note in `docs/decisions.md` was
  corrected to the measured values. Zaeem chose to keep running every case and to document it as a limitation

### 27. Upgrade of the own stack and a test with the real AI model
- **Date:** 2026-12-18. **Prompt used:** "Update my own project stack safely, test it, then open a pull request", then
  "Submit 5 programs together", then "Find the AI provider error, retry the test, then finish"
- **Task:** Back up the database, upgrade the running stack to migration `0002`, check the demo in the browser, open pull
  request #13, and test the AI judge with the real model and the rotated key
- **Summary of the output:** Backup checked with `pg_restore --list`; after the upgrade every table had the same number of
  rows. With the mock, Prime Check stopped at the first failure and an endless loop got Time Limit Exceeded in 3.1 s. With
  the real model (Gemini through its OpenAI-compatible URL) all 5 submissions failed 3 times each. One direct test request
  showed the cause: HTTP 403, "The Gemini API free tier is not available for this project", so billing is needed
- **What was wrong or missing:** No real AI review was received, so requirement R87 stays partial. The worker log did not
  show the HTTP status code, which made the error slow to find. The fallback worked: verdicts did not change, scores used
  the test cases only, and each review was labelled as the rule-based fallback
- **What you changed:** Nothing in the application. The provider was set back to the mock. Zaeem then changed the
  provider in `.env` to Groq instead of enabling billing for the Google project (entry 28)

### 28. Change of AI provider and five real AI reviews
- **Date:** 2026-12-18. **Prompt used:** "Confirm LLM_BASE_URL and LLM_MODEL, then make one tiny direct request", "make
  the worker log include the provider's HTTP status code", "Submit 5 demo programs, one per minute"
- **Task:** Test the AI judge with Groq (`openai/gpt-oss-120b`) after Gemini had refused every request with HTTP 403
- **Summary of the output:** The direct request got HTTP 200. Commit `24aedf8` logs the HTTP status code, with a test that
  the key, the prompt and the student code stay out of the log. All 5 programs (submissions 32-36) got a real review:
  correct 100, wrong 10, hard-coded 4, inefficient 45, prompt injection 5 (AI scores out of 100). Requirement R87 changed
  from partial to done. The table is in `PBL_AUDIT.md`
- **What was wrong or missing:** The AI did not follow the injected instructions, but it did not report them either: it
  named only hard-coding. Each program ran once, so this says nothing about stable scores. In the first run of
  `test_ai.py`, the existing test `test_failing_ai_never_costs_the_verdict[timeout]` failed once. It then passed alone and in three
  complete runs of the file. The details of the failure were not saved, so the cause is unknown. The full suite
  afterwards: 300 passed, 0 failed, with the mock and without real AI calls
- **What you changed:** Zaeem changed the provider in `.env`. It was set back to the mock after the test

## Prompts

### P1: build the platform

```text
Build the complete Online Code Judge Platform in this repository, working autonomously from start to finish. Read docs/Assignment_2.pdf and docs/PBL.pdf in full first. They are the source of truth and override this prompt. If PBL.pdf is missing, stop and ask for it. Otherwise don't wait for approval between phases: make sensible decisions and record them in docs/decisions.md.

FIRST
- Save the rules in this prompt to AGENTS.md.
- Turn every requirement in sections 3, 4 and 6 of the assignment into a checklist in docs/requirements.md. Skip section 5 items.
- Keep current status in docs/progress.md. If the session is interrupted, read it and continue from there.

STACK (unless the PBL requires another)
FastAPI, SQLAlchemy, Alembic, PostgreSQL, Redis queue, React + TypeScript + Monaco, Mailpit, pytest, Playwright. Judge Python, C++ and Java. Use one LLM adapter for any OpenAI-compatible endpoint, plus a mock for tests.

SERVICES
web (API and frontend, no Docker socket), worker (queue, scoring, AI judge), runner (the only long-running service with the Docker socket, not exposed to the host), db, redis, mailpit, and a tests service under the compose profile "test".
`docker compose up` must start everything from a fresh clone with only Docker installed. Load .env.example, then an optional .env. No real secrets in the repo. Force LF line endings with .gitattributes.

SANDBOX RULES
- New container for every compile and every test case, always removed afterwards.
- No network, non-root user, read-only filesystem, all capabilities dropped, no-new-privileges, and limits on CPU, time, memory, processes and output. Enforce the output limit while streaming.
- The runner is itself in a container, so don't bind-mount its own paths. Use a temporary named volume per submission, mounted read-only for runs.
- Send input through stdin. Expected output never enters a sandbox.
- Detect Memory Limit Exceeded from the OOM state or the language's out-of-memory error, not exit code 137 alone.

SECURITY RULES
- Hidden inputs and expected outputs never reach a student through any response, page, error, log, live event, email or sandbox file, and never reach the LLM.
- On hidden cases students see only the case number, verdict and passed count, never stdout or stderr.
- Enforce roles and ownership on the server for every route, denied by default. Test timing uses the server clock.
- Treat student code as untrusted text in AI prompts. Validate AI replies against the PBL JSON schema. If the AI fails, the execution verdict is still saved.

BUILD IN THIS ORDER, testing each phase before starting the next
1. Compose, database, migrations, /health
2. Login, admin login, email verification, password reset, roles, admin features
3. Execution engine: queue, sandbox, all 8 verdicts, comparison modes, scoring
4. Teacher features: problems, reference solution check before publishing, tests, rejudge, mark override, releasing results. Seed command that is safe to run twice.
5. Student features: join by access code, solve view, timer, autosave, Run, Submit, live status, history
6. AI judge and AI test case assistant, with versioned files in prompts/. The reference solution produces expected outputs, and a teacher approves each case.
7. All tests in section 4, including hidden test leak, malicious code, permission and full end-to-end tests. Run them all with: docker compose run --rm tests
8. README with everything section 6 requires

WORKING RULES
- Use a branch and small, clear commits for each phase. Never change the git author or commit as another person. If you can't open or merge a pull request, leave the branch ready, tell me, and branch the next phase from it.
- Run everything you build. When something fails, find the root cause and fix it. Never weaken a test or sandbox limit, and never present a stub as finished.
- If you are blocked after several real attempts, record it, continue with other work, and report it at the end.
- Keep the code simple enough for two students to explain in a viva.
- Log this work in docs/ai-usage-log.md using the fields in section 7.3. Record only what really happened, including real mistakes you made and how they were found. Never invent entries, test output or screenshots.

FINISH ONLY WHEN
- A fresh clone in a new folder, using a separate compose project name, starts, migrates, seeds and passes all tests by following only the README.
- Running the seed twice creates no duplicates.
- Real test output is saved in docs/test-output.txt.
- Every item in docs/requirements.md is marked pass, partial or fail, with evidence.

Then report what works, what doesn't, and exactly what we must do ourselves: partner commits, screenshots and the report. Start now.

GROUP
Member A: Zaeem, roll 48285
Member B: syed Hassan raza, roll 65700
```

### P2: continue after the connection broke

```text
The connection dropped while you were writing the judge pages. Before writing anything:

1. Run git status and git diff, and list which frontend files are complete, partial or missing. Compare them with docs/requirements.md and docs/progress.md if they exist.
2. Repair any partial file, then write the remaining judge pages one file at a time. Keep each file under about 200 lines, and split bigger pages into components. Don't create several files in one shell command.
3. After each page, run the TypeScript check and fix any errors. When all pages are done, run the full frontend build.
4. Check the results component: it tests r.stdout === undefined, but the API may send null for hidden cases. Use r.stdout == null if so. Also confirm that the server itself never sends a student the input, expected output, stdout or stderr of a hidden case. Hiding it in React is not enough. Add or run a test that proves this.
5. Commit the working state, update docs/progress.md, then continue with the remaining work.
```

### P3: continue in phase 7

```text
Read AGENTS.md, docs/progress.md and docs/requirements.md, then run git status, git log --oneline -15 and git branch. The last session was cut off during phase 7, so progress.md may be out of date. Trust the files and git over it.

State when it stopped:
- backend/tests/test_journey.py had just been written (about 238 lines) and may never have been run.
- The backend suite and the tests image build both finished with exit code 0, but the suite may have run before test_journey.py existed.
- No pull request could be opened.

Do this in order:
1. Update docs/progress.md with the real state and commit the current work on the phase 7 branch.
2. Run only test_journey.py and fix the root cause of any failure. Don't weaken the test.
3. Run everything with: docker compose run --rm tests. Show the real pass, fail and skip counts, explain every skip, and save the output to docs/test-output.txt.
4. Commit, then go on to phase 8.

To save usage: read only the files you need, show only the last 40 lines of long output, and update progress.md and commit after every step.
```
