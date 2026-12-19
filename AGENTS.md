# AGENTS.md

## Project Overview

`boatrace_agent` generates verified, structured explanations for boatrace trifecta predictions produced by `predictor`.
See `document/boatrace_agent_design.md` for the full architecture and specification.

## Key Principles

- Deterministic rule-based generation is the default; external LLM calls are disabled by default.
- Never leak post-cutoff data (e.g. actual ST, race results, post-cutoff odds) into explanations.
- Only publish validated JSON payloads; all numeric values and boat numbers must be populated by Python from verified source data.
- `agent` manages migrations only for its own table (`race_analyses`); tables owned by `crawler` and `predictor` are read-only.

## Common Commands (via Docker Compose)

```bash
docker compose build
docker compose run --rm agent analyze --prediction-id pred_001 --dry-run
docker compose run --rm agent process-pending --limit 10
docker compose run --rm --entrypoint python agent -m pytest
```
