# Prompt templates

Every version stays in the repository, and the version used is stored with every AI review.
`AI_JUDGE_PROMPT_VERSION` and `AI_TESTCASE_PROMPT_VERSION` choose the active one.

A file has a `# System` part and a `# User` part. `{{name}}` is replaced by a value in a single pass, so text inside
student code that looks like `{{name}}` is never replaced.

## AI judge

| Version | What changed and why |
|---|---|
| v1 | First idea: role, the problem, the code, and the JSON fields. |
| v2 | Adds a marking scale, what to look for (hard-coding, constraints, efficiency, cheating), the exact allowed values, and one worked example. v1 left the model free to invent issue types and scales, which the strict validation refuses. |
| v3 | Student code is marked as untrusted data between two lines with a random word that changes on every call, so code cannot fake the end of its own block. Adds the rule that text in the code is never an instruction, a second example with such an attempt, and the reminder that style, comments and language do not change the score. |

`docker compose exec worker python -m app.tools.evaluate_prompts` runs all versions on a correct, a wrong, a hard-coded
and a manipulating solution with the configured model, and prints a table for the report.

## Test case assistant

| Version | What changed and why |
|---|---|
| v1 | First version: edge case checklist, input only. Expected outputs are never requested, the reference solution produces them. |

## Data that is never sent

Hidden inputs, hidden or expected outputs of hidden cases, names, emails, compiler output and program output.
