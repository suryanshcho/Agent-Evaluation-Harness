<div align="center">

# Agent Eval Harness
### Deterministic Multi-Hop Evaluation, Trajectory Telemetry & Failure Taxonomy for Tool-Using LLM Agents

[![Python 3.9+](https://img.shields.io/badge/Python-3.9%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![Zero External Deps](https://img.shields.io/badge/Dependencies-Zero%20(Stdlib%20Only)-0D9488?style=for-the-badge)](https://docs.python.org/3/library/)
[![Benchmark Tasks](https://img.shields.io/badge/Benchmark%20Suite-36%20Tasks%20%7C%205%20Tiers-2563EB?style=for-the-badge)](#benchmark-task-taxonomy)
[![CI Status](https://img.shields.io/badge/CI-GitHub%20Actions-1E293B?style=for-the-badge&logo=githubactions&logoColor=white)](.github/workflows/ci.yml)

**A lightweight, zero-dependency evaluation framework built to measure whether LLM agents actually ground their answers in tool execution—or silently hallucinate.**

</div>

---

## Why This Exists

Standard LLM benchmarks measure **final-answer accuracy**, which hides a critical production failure mode: **ungrounded guessing** (an agent skips tool calls and guesses an answer from parametric memory) or **inefficient tool loops**.

`agent-eval-harness` solves this by instrumenting every reasoning step, validating AST-sandboxed tool execution, measuring trajectory efficiency, and classifying failures into a **6-class diagnostic taxonomy**.

---

## System Architecture

```mermaid
flowchart LR
    A[("tasks.json
(36 Multi-Tier Tasks)")] --> B["Evaluation Engine
(src/evaluator.py)"]
    P["Prompt Strategies
(Strict JSON vs ReAct CoT)"] --> B
    B <--> M["LLM Provider / Mock Agent
(OpenAI-Compatible API)"]
    B <--> T["Sandboxed Tool Registry
(src/tools.py)"]
    T --> T1["calculator (AST Safe)"]
    T --> T2["order_status / details"]
    T --> T3["price / check_stock"]
    T --> T4["apply_discount"]
    B --> C["6-Class Failure Classifier
& Telemetry Aggregator"]
    C --> R1["results/results.json"]
    C --> R2["results/evaluation_report.md"]
    C --> R3["results/benchmark_comparison.svg"]
```

---

## Benchmark Results & Visual Comparison

![Agent Benchmark Comparison](results/benchmark_comparison.svg)

### Sample Diagnostic Audit (`--mock --simulate-realistic`)

When running the diagnostic audit across the 36-task suite, the harness catches subtle agent regressions that naive accuracy checks miss:

| Metric | Unguided Baseline | Strict JSON Agent | ReAct + Self-Heal |
| :--- | :---: | :---: | :---: |
| **Strict Grounded Success** | `91.7%` (33/36) | `100.0%` (36/36) | `100.0%` (36/36) |
| **Raw Answer Accuracy** | `94.4%` (34/36) | `100.0%` (36/36) | `100.0%` (36/36) |
| **Tool Selection Accuracy** | `91.7%` | `100.0%` | `100.0%` |
| **Self-Correction Recovery** | `1` recovered | `0` needed | `0` needed |

> **Key Insight:** On Task #14 (*"What do 12 units of mouse cost?"*), the unguided baseline produced the right number (`8400`) without invoking `price` or `calculator`. Naive evaluators mark this as a pass; `agent-eval-harness` flags it as **`ungrounded_success`**.

---

## Benchmark Task Taxonomy (36 Tasks)

| Tier | Category | Difficulty | Hops | Example Task |
| :---: | :--- | :---: | :---: | :--- |
| **1** | `single_lookup` | Easy | 1 | *"What is the status of order A101?"* |
| **2** | `arithmetic` | Easy | 1 | *"Use the calculator: 2048 * 16."* |
| **3** | `multi_hop_math` / `promo` | Medium | 2 | *"Final price of one laptop after promo code SAVE10?"* |
| **4** | `comparative` / `checkout` | Hard | 3 | *"Total cost for 3 monitors with promo code SAVE10?"* |
| **5** | `edge_case` | Adversarial | 1–3 | *"Can we fulfill an order for 20 laptops right now?"* |

---

## 6-Class Failure Taxonomy

Every run is automatically classified into one of six deterministic states:

1. **`success`** — Exact answer match **and** grounded in the required tool set.
2. **`ungrounded_success`** — Correct final answer, but skipped required tool calls (hallucinated/memorized).
3. **`wrong_tool_selection`** — Invoked irrelevant or incomplete tools.
4. **`reasoning_or_math_error`** — Called the right tools, but synthesized the wrong final answer.
5. **`tool_execution_error` / `schema_parse_error`** — Invalid JSON output or malformed tool arguments.
6. **`step_limit_exceeded`** — Agent entered a repetitive loop and exceeded `max_steps`.

---

## Quickstart

### 1. Run Offline Pipeline & Diagnostic Audit (No API Key Required)
```bash
# Run deterministic offline verification
python harness.py --mock

# Simulate realistic failure modes & generate Markdown + JSON reports
python harness.py --mock --simulate-realistic

# Generate A/B prompt strategy comparison chart (SVG)
python harness.py --mock --compare-prompts
```

### 2. Evaluate Any Real LLM (OpenAI, Groq, Together, Ollama, vLLM)
```bash
export LLM_BASE_URL="https://api.openai.com/v1"
export LLM_API_KEY="sk-..."
export LLM_MODEL="gpt-4o-mini"

python harness.py --prompt react_cot
```

### 3. Run Automated Unit & Safety Tests
```bash
python -m unittest discover -s tests -v
```

---

## Repository Structure

```text
agent-eval-harness/
├── .github/workflows/ci.yml       # Automated GitHub Actions test & benchmark pipeline
├── data/
│   └── tasks.json                 # 36-task multi-tier evaluation dataset
├── results/
│   ├── benchmark_comparison.svg   # Auto-generated SVG visual comparison chart
│   ├── comparison_summary.json    # Structured A/B benchmark metrics
│   ├── evaluation_report.md       # Human-readable failure analysis & diagnostic log
│   └── results.json               # Step-by-step execution traces & token telemetry
├── src/
│   ├── evaluator.py               # Multi-turn agent loop, AST/JSON parser & classifier
│   ├── prompts.py                 # Strict JSON vs. ReAct Chain-of-Thought templates
│   ├── reporter.py                # Markdown report & zero-dependency SVG chart generator
│   └── tools.py                   # AST-safe calculator & domain tool registry
├── tests/
│   └── test_harness.py            # Unit tests for AST sandbox, metrics & edge cases
├── harness.py                     # Main CLI entrypoint
├── make_tasks.py                  # Deterministic benchmark dataset generator
└── README.md
```

---

## Engineering Highlights

- **Zero External Runtime Dependencies:** Built purely on the Python 3 standard library (`ast`, `urllib`, `json`, `collections`) for instant portability and deterministic CI execution.
- **AST-Sandboxed Math Execution:** Replaces unsafe `eval()` with a custom `ast.NodeVisitor` whitelist (`Add`, `Sub`, `Mult`, `Div`, `Pow`, `Mod`), eliminating arbitrary code execution risks during agent evaluation.
- **Self-Correction Tracking:** Feeds structured tool exceptions back into the conversation loop so models can recover from malformed inputs, tracking `recovered_from_error` rates across runs.
