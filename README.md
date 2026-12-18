# Online Code Judge Platform

| Group member | Roll number |
|---|---|
| Zaeem Ul Hassan | 48285 |
| Syed Hassan Raza | 65700 |

## What it is

Teachers publish programming problems and timed tests. Students join a test with an access code and write their solution
in the browser. Every program runs in its own locked-down container against public and hidden test cases and gets a
verdict. A second, AI-based judge then reads the code, gives an opinion on its correctness, quality and honesty, and
flags suspicious solutions. The teacher always has the final say.

**Supported languages:** Python 3.12, C++17 and Java 21.

## Start

You only need Docker with Docker Compose 2.24 or newer. Ports 8000 and 8025 must be free.

```
git clone https://github.com/razah3655-alt/online-code-judge.git online-judge
cd online-judge
docker compose up -d --build --wait
```

The first start downloads and builds all images, which takes several minutes. `docker compose up` without options works
too and shows the logs.

| Address | What |
|---|---|
| http://localhost:8000 | The platform, for students and judges |
| http://localhost:8000/admin/login | Separate admin login |
| http://localhost:8000/health | State of the database, queue, worker and runner |
| http://localhost:8025 | Mailpit: every email the platform sends |

Check that everything is healthy with `docker compose ps`.

## Migrate

`docker compose up` runs the migrations before the website starts. To run them yourself:

```
docker compose run --rm migrate
```

## Seed

```
docker compose exec web python -m app.seed --demo
```

This creates the admin, 2 judges, 10 students, 10 problems, one ready test and sample submissions. Every reference
solution and sample is really judged in the sandbox, so it takes a few minutes. It can be run again without creating
duplicates. Without `--demo` it creates only the admin account and the platform settings.

### Demo accounts

These values come from `.env.example`. They are public and only for the demo.

| Role | Email | Password |
|---|---|---|
| Admin (use `/admin/login`) | `admin@example.com` | `demo-only-Admin1` |
| Judges | `judge1@example.com`, `judge2@example.com` | `demo-only-User1` |
| Students | `student1@example.com` to `student10@example.com` | `demo-only-User1` |

`judge1` owns the problems and the test. The access code of the demo test is `DEMO2026`.

## Test

```
docker compose run --rm tests
```

This one command runs everything: unit, API, permission, hidden data leak, execution engine, malicious code, AI (always
with a mocked provider), seed and the complete journey in a real browser. The first run also downloads a browser. The
tests use their own database, so the demo data is not touched. The output of the last full run is in
[docs/test-output.txt](docs/test-output.txt).

## Settings

[.env.example](.env.example) lists every setting with an explanation, and the platform works with it unchanged. To change
something, create a file `.env` with only the lines you want to change. `.env` is never committed. For example:

```
WEB_PORT=8080
APP_BASE_URL=http://localhost:8080
```

Then run `docker compose up -d` again.

**Real AI model.** By default the AI judge is a rule-based stand-in called `mock-rules (no AI)`, so the demo works offline
and costs nothing. For a real model, put this in `.env`, with the address, key and model of any OpenAI-compatible service:

```
LLM_PROVIDER=openai
LLM_BASE_URL=https://api.openai.com/v1
LLM_API_KEY=your-key
LLM_MODEL=gpt-4o-mini
```

Without `LLM_MODEL` or `LLM_API_KEY`, the mock answers instead (for a local server without a key, such as Ollama, set
`LLM_API_KEY=none`). The worker log names the model in use when it starts, and every AI review on the judge's page is
marked "Real AI model", "Rule-based mock, not AI" or "Rule-based fallback, not AI, not counted". The fallback appears
when the real model fails three times: the score then uses the test cases only and the submission is flagged for the
judge. Students are also told whether an AI or the rule-based checker wrote their feedback.

Compare all versions of the AI judge prompt on sample solutions with
`docker compose exec worker python -m app.tools.evaluate_prompts`.

**Production.** Set `APP_ENV=production`, `COOKIE_SECURE=true` and private values for every `demo-only-` setting. The
platform refuses to start, and the seed refuses to run, with the public values.

## How it works

```
browser -> web -> PostgreSQL (data and jobs) + Redis (signal) -> worker -> runner -> one container per compile and run
                                                                   |-> AI provider (or the mock)
                                                                   |-> Mailpit
```

| Folder | Content |
|---|---|
| `backend/app` | API (`routers`), rules (`services`), background worker (`worker.py`) and seed |
| `backend/tests` | All tests |
| `frontend/src` | React pages with the Monaco editor |
| `runner` | The only long-running service with the Docker socket. It has no published port and no internet access |
| `sandbox` | One image per language, and the small launcher that measures each run |
| `prompts` | Versioned prompts of the AI judge and the test case assistant |
| `docs` | [Decisions and risks](docs/decisions.md), [requirements with evidence](docs/requirements.md), [AI usage log](docs/ai-usage-log.md) |

Each program runs without network, as a non-root user, on a read-only filesystem, without Linux capabilities, and with
limits on time, CPU, memory, processes and output. Hidden test data never enters a sandbox as a file: the input arrives
through stdin, and the output is compared outside.

## If something goes wrong

| Problem | What to do |
|---|---|
| "port is already allocated" | Set `WEB_PORT`, `MAILPIT_PORT` and `APP_BASE_URL` in `.env` |
| A download fails during the build | Run the same command again. Finished steps are kept |
| `/health` says `degraded` | `docker compose ps`, then `docker compose logs worker runner` |
| Login says the account is locked | Wait 15 minutes, or reset the password by email (see Mailpit) |
| Start again with empty data | `docker compose down -v`, which deletes all data of this project, then start and seed |
