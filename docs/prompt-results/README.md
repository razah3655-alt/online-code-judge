# Results of the AI judge prompt with real models

Every file is the unchanged output of `docker compose exec worker python -m app.tools.evaluate_prompts` with a table and
all complete replies. The first line names the model and the time.

| File | Content |
|---|---|
| `gemini-3.5-flash-lite-v1-v2-v3.md` | Versions 1 to 3 on four samples of one problem |
| `gemini-3.5-flash-lite-v3-run1.md`, `...-v3-run2.md` | Version 3 on eight samples of two problems, twice |
| `gemini-3.5-flash-lite-v4-run1.md`, `...-v4-run2.md` | Version 4 on the same eight samples, twice |
| `qwen3-4b-v1-v2-v3.md` | Incomplete. Stopped after one reply because the local model was too slow |

The models `gemini-3.8-flash` and `gemini-3.7-flash` were tried first, but did not answer in time. The service said that
the demand was high. Status 503 also came up during the runs. The tool then waited and asked again.
