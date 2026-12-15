# Decisions

## Design

| Decision | Reason |
|---|---|
| `docs/PBL.docx` is used, although the first prompt named `PBL.pdf` | The file is there, only the format differs |
| Own runner instead of Judge0 or Piston | The PBL document prefers it, and every limit is in one function: `sandbox_options` in `runner/app/sandbox.py` |
| Jobs are rows in PostgreSQL, Redis only signals them | A job is saved in the same transaction as its submission, so nothing is lost if Redis or the worker restarts |
| A job is claimed with one atomic update | A job that is delivered twice is judged once |
| Polling instead of WebSockets for the live status | The PBL document allows it, and it is simpler |
| The web service cannot reach the runner | The worker reports the runner's health through Redis. A bug in the website gives no path to the Docker socket |
| Every route must be listed in `access.py`, otherwise it is refused | A forgotten check leads to an error, not to open access |
| One function builds what a student sees of a result | There is one place to check for leaks of hidden data |
| Marks are calculated by plain functions in `scoring.py` | Easy to test and to explain |
| The mock AI is the default and is named in the interface | Works offline, and nobody mistakes it for a real model |
| Java gets twice the time limit and 128 MB on top of its heap | The Java machine itself needs both |
| A memory limit verdict needs proof from the kernel or the language | Exit code 137 alone only means "killed" |

## A bomb that meets several limits

A fork bomb in a small sandbox can reach the process, time and memory limit at nearly the same moment. Which one wins is
chance, so its verdict can be Runtime Error, Time Limit Exceeded or Memory Limit Exceeded. It is never an Internal Error.

## The risk of the Docker socket

Whoever controls the Docker socket controls the host. The runner needs it to start containers. How the risk is reduced:

- Only the runner has it. The web service and the worker do not.
- The runner has no published port, no internet access and only three settings. It is on a separate internal network, and
  only the worker and the tests can reach it, with a secret token.
- Its API can only compile, run and delete. Language, limits and workspace names are checked against fixed rules.
- Student code never runs in the runner, only in new containers without the socket.

What remains: a bug in the runner itself, or in the Linux kernel, which all containers share. Rootless Docker or gVisor
would reduce this further. They are not used because they need setup on the host, and the assignment allows only Docker.

## Known limits

- The complete journey in the browser test covers the main path. Other pages are covered through their API only.
- The AI judge was tested with one real model, `gemini-3.5-flash-lite`, on eight samples. Its confidence is nearly always
  1 and says nothing. Its score is not stable: the same wrong solution got 20, 70 and 25 points. So the AI has a small
  weight in the marks, and the judge can override them. The mock is not a real AI, and its answers say nothing about a real model.
- The repository got its remote only after phase 8, so the pull requests were opened after the work, not during it.
- Left for the final submission, as section 5 of the assignment allows: CI, ZAP scan, simulation test, coverage report,
  integrity monitoring, hints, leaderboard, analytics and the Responsible AI report.
