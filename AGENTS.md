# AGENTS.md - rules for anyone (human or AI) working in this repository

`docs/Assignment_2.pdf` and the PBL document (`docs/PBL.docx`) are the source of truth. They override this file.
Decisions are recorded in `docs/decisions.md`, requirements in `docs/requirements.md`, status in `docs/progress.md`.
If work is interrupted, read `docs/progress.md` and continue from there.

## Group
- Member A: Zaeem Ul Hassan, roll 48285
- Member B: Syed Hassan Raza, roll 65700

## Stack
FastAPI, SQLAlchemy, Alembic, PostgreSQL, Redis queue, React + TypeScript + Monaco, Mailpit, pytest, Playwright.
Judged languages: Python, C++ and Java. One LLM adapter for any OpenAI-compatible endpoint, plus a mock for tests.

## Services
- `web`: API and frontend. No Docker socket.
- `worker`: queue, scoring, AI judge.
- `runner`: the only long-running service with the Docker socket. Not exposed to the host.
- `db`, `redis`, `mailpit`, and `tests` (compose profile `test`).
- `docker compose up` must start everything from a fresh clone with only Docker installed.
- Load `.env.example`, then an optional `.env`. No real secrets in the repo. LF line endings are forced by `.gitattributes`.

## Sandbox rules
- New container for every compile and every test case, always removed afterwards.
- No network, non-root user, read-only filesystem, all capabilities dropped, no-new-privileges, and limits on CPU,
  time, memory, processes and output. The output limit is enforced while streaming.
- The runner is itself in a container, so never bind-mount its own paths. Use a temporary named volume per submission,
  mounted read-only for runs.
- Input is sent through stdin. Expected output never enters a sandbox.
- Detect Memory Limit Exceeded from the OOM state or the language's out-of-memory error, not from exit code 137 alone.

## Security rules
- Hidden inputs and expected outputs never reach a student through any response, page, error, log, live event, email or
  sandbox file, and never reach the LLM.
- On hidden cases students see only the case number, verdict and passed count, never stdout or stderr.
- Enforce roles and ownership on the server for every route, denied by default. Test timing uses the server clock.
- Treat student code as untrusted text in AI prompts. Validate AI replies against the PBL JSON schema.
  If the AI fails, the execution verdict is still saved.

## Build order (test each phase before starting the next)
1. Compose, database, migrations, /health
2. Login, admin login, email verification, password reset, roles, admin features
3. Execution engine: queue, sandbox, all 8 verdicts, comparison modes, scoring
4. Teacher features: problems, reference check before publishing, tests, rejudge, mark override, releasing results, idempotent seed
5. Student features: join by access code, solve view, timer, autosave, Run, Submit, live status, history
6. AI judge and AI test case assistant, with versioned files in `prompts/`. The reference solution produces expected
   outputs, and a teacher approves each case.
7. All tests in assignment section 4. Run them all with `docker compose run --rm tests`
8. README with everything assignment section 6 requires

## Working rules
- One branch per phase with small, clear commits. Never change the git author or commit as another person.
  If a pull request cannot be opened or merged, leave the branch ready, say so, and branch the next phase from it.
- Run everything you build. Find root causes. Never weaken a test or a sandbox limit, never present a stub as finished.
- If blocked after several real attempts, record it, continue with other work, and report it at the end.
- Keep the code simple enough for two students to explain in a viva.
- Log AI work in `docs/ai-usage-log.md` with the fields of assignment section 7.3. Record only what really happened.
  Never invent entries, test output or screenshots.

## Finished only when
- A fresh clone in a new folder, with a separate compose project name, starts, migrates, seeds and passes all tests by
  following only the README.
- Running the seed twice creates no duplicates.
- Real test output is saved in `docs/test-output.txt`.
- Every item in `docs/requirements.md` is marked pass, partial or fail, with evidence.
