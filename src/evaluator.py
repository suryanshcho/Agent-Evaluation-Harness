"""Core Agent Evaluation Engine with Step-Level Telemetry & Failure Taxonomy."""
import collections
import json
import os
import re
import time
import urllib.request
from typing import Any, Callable, Dict, List, Optional, Tuple

from src.prompts import PROMPTS
from src.tools import TOOLS


def extract_json_object(raw_text: str) -> Dict[str, Any]:
    """Robustly parse JSON from LLM output even if wrapped in markdown fences or prose."""
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        match = re.search(r"\{[^{}]*\}", cleaned, re.DOTALL)
        if match:
            return json.loads(match.group(0))
        raise


def openai_compatible_llm(messages: List[Dict[str, str]], model_name: Optional[str] = None) -> Tuple[str, Dict[str, int]]:
    """Call any OpenAI-compatible /chat/completions endpoint and return (content, token_usage)."""
    base_url = os.environ["LLM_BASE_URL"].rstrip("/")
    api_key = os.environ["LLM_API_KEY"]
    model = model_name or os.environ["LLM_MODEL"]

    payload = json.dumps({
        "model": model,
        "messages": messages,
        "temperature": 0.0,
    }).encode("utf-8")

    req = urllib.request.Request(
        f"{base_url}/chat/completions",
        data=payload,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        body = json.load(resp)
        content = body["choices"][0]["message"]["content"]
        usage = body.get("usage", {})
        tokens = {
            "prompt_tokens": usage.get("prompt_tokens", 0),
            "completion_tokens": usage.get("completion_tokens", 0),
            "total_tokens": usage.get("total_tokens", 0),
        }
        return content, tokens


def build_mock_agent(task: Dict[str, Any], simulate_failures: bool = False) -> Callable[[List[Dict[str, str]]], Tuple[str, Dict[str, int]]]:
    """Deterministic scripted agent for CI/CD pipeline verification and realistic failure simulation."""
    queue = list(task["tools"])
    inputs = list(task["mock_inputs"])
    tid = task["id"]

    def reply(messages: List[Dict[str, str]]) -> Tuple[str, Dict[str, int]]:
        fake_tokens = {"prompt_tokens": 110 + len(messages) * 25, "completion_tokens": 22, "total_tokens": 132 + len(messages) * 25}
        # Simulate realistic failure modes on specific task IDs when --simulate-realistic is passed
        if simulate_failures:
            if tid == 14 and len(queue) == 2:
                # Hallucinated arithmetic without calculator
                return json.dumps({"answer": "8400"}), fake_tokens
            if tid == 26 and len(queue) == 2:
                # Wrong tool selected
                queue.pop(0)
                return json.dumps({"tool": "order_status", "input": "monitor"}), fake_tokens
            if tid == 31 and len(queue) == 3:
                # Malformed tool input on first try, followed by self-recovery
                if len(messages) == 2:
                    return json.dumps({"tool": "apply_discount", "input": "110000"}), fake_tokens
            if tid == 35 and len(queue) == 3:
                # Off-by-one arithmetic error
                return json.dumps({"answer": "80000"}), fake_tokens

        if queue:
            tool_name = queue.pop(0)
            tool_in = inputs.pop(0)
            return json.dumps({"tool": tool_name, "input": tool_in}), fake_tokens
        return json.dumps({"answer": str(task["expected"])}), fake_tokens

    return reply


def normalize_answer(ans: Optional[str]) -> str:
    """Normalize numeric and text outputs for fair exact-match comparison."""
    if ans is None:
        return ""
    s = str(ans).strip().lower().rstrip(".")
    # Strip currency symbols or commas on pure numbers (e.g., "55,000" -> "55000")
    numeric_candidate = s.replace(",", "").replace("₹", "").replace("$", "").strip()
    if re.fullmatch(r"-?\d+(\.0+)?", numeric_candidate):
        return str(int(float(numeric_candidate)))
    return s


def classify_outcome(task: Dict[str, Any], used: List[str], answer: Optional[str], error: Optional[str]) -> str:
    """Granular 6-class taxonomy for diagnosing agent failure modes."""
    is_correct = normalize_answer(answer) == normalize_answer(task["expected"])
    expected_tools = task["tools"]

    if is_correct and set(used) == set(expected_tools):
        return "success"
    if is_correct and set(used) != set(expected_tools):
        return "ungrounded_success"  # Right answer without required tool grounding
    if error:
        if error.startswith("api_error"):
            return "api_error"
        if error == "step_limit":
            return "step_limit_exceeded"
        if error == "bad_json":
            return "schema_parse_error"
        return "tool_execution_error"
    if not used:
        return "no_tool_used"
    if set(used) != set(expected_tools):
        return "wrong_tool_selection"
    return "reasoning_or_math_error"


def run_task(
    task: Dict[str, Any],
    model_fn: Callable[[List[Dict[str, str]]], Tuple[str, Dict[str, int]]],
    prompt_style: str = "strict_json",
    max_steps: int = 6,
) -> Dict[str, Any]:
    """Execute a single evaluation task and capture full trace telemetry."""
    system_prompt = PROMPTS.get(prompt_style, PROMPTS["strict_json"])
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": task["question"]},
    ]
    used_tools: List[str] = []
    trace: List[Dict[str, Any]] = []
    error: Optional[str] = None
    recovered_from_error = False
    had_tool_error = False
    total_tokens = 0

    t0 = time.perf_counter()

    for step_idx in range(1, max_steps + 1):
        try:
            raw_reply, usage = model_fn(messages)
            total_tokens += usage.get("total_tokens", 0)
        except Exception as exc:
            error = f"api_error: {exc}"
            break

        try:
            parsed = extract_json_object(raw_reply)
        except Exception as exc:
            error = "bad_json"
            trace.append({"step": step_idx, "raw": raw_reply, "error": f"JSON parse failed: {exc}"})
            messages.append({"role": "assistant", "content": raw_reply})
            messages.append({"role": "user", "content": "Error: Reply with ONE valid JSON object only."})
            continue

        if "answer" in parsed:
            ans_str = str(parsed["answer"])
            latency_ms = round((time.perf_counter() - t0) * 1000, 2)
            outcome = classify_outcome(task, used_tools, ans_str, error if not had_tool_error else None)
            if outcome == "success" and had_tool_error:
                recovered_from_error = True
            expected_len = len(task["tools"])
            actual_len = len(used_tools)
            efficiency = round(min(1.0, expected_len / actual_len), 3) if actual_len > 0 else (1.0 if expected_len == 0 else 0.0)

            return {
                "id": task["id"],
                "category": task.get("category", "general"),
                "difficulty": task.get("difficulty", "medium"),
                "question": task["question"],
                "expected": task["expected"],
                "answer": ans_str,
                "expected_tools": task["tools"],
                "tools_used": used_tools,
                "outcome": outcome,
                "tool_selection_match": set(used_tools) == set(task["tools"]),
                "sequence_exact_match": used_tools == task["tools"],
                "trajectory_efficiency": efficiency,
                "recovered_from_error": recovered_from_error,
                "steps_taken": step_idx,
                "latency_ms": latency_ms,
                "total_tokens": total_tokens,
                "trace": trace,
            }

        tool_name = parsed.get("tool", "")
        tool_input = str(parsed.get("input", ""))
        used_tools.append(tool_name)

        try:
            if tool_name not in TOOLS:
                raise KeyError(f"Unknown tool '{tool_name}'")
            observation = TOOLS[tool_name](tool_input)
            trace.append({"step": step_idx, "tool": tool_name, "input": tool_input, "output": observation})
        except Exception as exc:
            had_tool_error = True
            error = "tool_execution_error"
            observation = f"error: {type(exc).__name__}: {exc}"
            trace.append({"step": step_idx, "tool": tool_name, "input": tool_input, "error": observation})

        messages.append({"role": "assistant", "content": raw_reply})
        messages.append({"role": "user", "content": f"Result: {observation}"})

    latency_ms = round((time.perf_counter() - t0) * 1000, 2)
    return {
        "id": task["id"],
        "category": task.get("category", "general"),
        "difficulty": task.get("difficulty", "medium"),
        "question": task["question"],
        "expected": task["expected"],
        "answer": None,
        "expected_tools": task["tools"],
        "tools_used": used_tools,
        "outcome": classify_outcome(task, used_tools, None, error or "step_limit"),
        "tool_selection_match": set(used_tools) == set(task["tools"]),
        "sequence_exact_match": used_tools == task["tools"],
        "trajectory_efficiency": 0.0,
        "recovered_from_error": False,
        "steps_taken": max_steps,
        "latency_ms": latency_ms,
        "total_tokens": total_tokens,
        "trace": trace,
    }


def summarize_runs(runs: List[Dict[str, Any]], model_label: str, prompt_style: str) -> Dict[str, Any]:
    """Aggregate benchmark metrics across categories, difficulties, and failure modes."""
    n = len(runs)
    if n == 0:
        return {}

    outcomes = collections.Counter(r["outcome"] for r in runs)
    by_category: Dict[str, Dict[str, Any]] = {}
    by_difficulty: Dict[str, Dict[str, Any]] = {}

    for group_key, target in [("category", by_category), ("difficulty", by_difficulty)]:
        grouped = collections.defaultdict(list)
        for r in runs:
            grouped[r[group_key]].append(r)
        for k, items in grouped.items():
            target[k] = {
                "count": len(items),
                "success_rate": round(sum(x["outcome"] == "success" for x in items) / len(items), 4),
                "tool_accuracy": round(sum(x["tool_selection_match"] for x in items) / len(items), 4),
                "avg_steps": round(sum(x["steps_taken"] for x in items) / len(items), 2),
            }

    return {
        "model": model_label,
        "prompt_style": prompt_style,
        "total_tasks": n,
        "strict_success_rate": round(outcomes["success"] / n, 4),
        "raw_answer_accuracy": round(sum(normalize_answer(r["answer"]) == normalize_answer(r["expected"]) for r in runs) / n, 4),
        "tool_selection_accuracy": round(sum(r["tool_selection_match"] for r in runs) / n, 4),
        "exact_sequence_accuracy": round(sum(r["sequence_exact_match"] for r in runs) / n, 4),
        "avg_trajectory_efficiency": round(sum(r["trajectory_efficiency"] for r in runs) / n, 4),
        "error_recovery_count": sum(1 for r in runs if r["recovered_from_error"]),
        "avg_latency_ms": round(sum(r["latency_ms"] for r in runs) / n, 2),
        "total_tokens": sum(r["total_tokens"] for r in runs),
        "outcome_breakdown": dict(outcomes),
        "by_category": by_category,
        "by_difficulty": by_difficulty,
    }
