# Agent Evaluation Harness (in progress)

Runs a tool-using LLM agent over 20 tasks and reports task success,
tool-selection accuracy and failure modes.

    python harness.py --mock      # checks the pipeline, no API key
    export LLM_BASE_URL=... LLM_API_KEY=... LLM_MODEL=...
    python harness.py             # evaluates a real model, writes results.json

## Next
- [ ] Run on a real model and record results
- [ ] Write up the failures
- [ ] Add harder multi-step and ambiguous tasks
- [ ] Compare two models or prompts
