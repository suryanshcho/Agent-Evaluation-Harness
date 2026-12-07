"""CLI Entrypoint for the Tool-Using LLM Agent Evaluation Harness.

Examples:
  python harness.py --mock
  python harness.py --mock --simulate-realistic
  python harness.py --compare-prompts
  LLM_BASE_URL=... LLM_API_KEY=... LLM_MODEL=gpt-4o-mini python harness.py --prompt react_cot
"""
import argparse
import json
import os
from typing import List, Dict, Any

from src.evaluator import build_mock_agent, openai_compatible_llm, run_task, summarize_runs
from src.reporter import generate_benchmark_svg, generate_markdown_report


def load_tasks(tasks_path: str) -> List[Dict[str, Any]]:
    with open(tasks_path, "r", encoding="utf-8") as f:
        return json.load(f)


def execute_suite(
    tasks: List[Dict[str, Any]],
    use_mock: bool,
    simulate_realistic: bool,
    prompt_style: str,
    max_steps: int,
    model_override: str = None,
) -> Dict[str, Any]:
    runs = []
    model_label = (
        ("mock-diagnostic" if simulate_realistic else "mock-oracle")
        if use_mock
        else (model_override or os.environ["LLM_MODEL"])
    )

    for task in tasks:
        if use_mock:
            agent_fn = build_mock_agent(task, simulate_failures=simulate_realistic)
        else:
            agent_fn = lambda msgs, m=model_override: openai_compatible_llm(msgs, model_name=m)
        runs.append(run_task(task, agent_fn, prompt_style=prompt_style, max_steps=max_steps))

    summary = summarize_runs(runs, model_label=model_label, prompt_style=prompt_style)
    return {"summary": summary, "runs": runs}


def main():
    parser = argparse.ArgumentParser(description="Deterministic Evaluation Harness for Tool-Using LLM Agents")
    parser.add_argument("--mock", action="store_true", help="Run offline without external LLM API calls")
    parser.add_argument("--simulate-realistic", action="store_true", help="Inject realistic agent failure modes in mock mode")
    parser.add_argument("--prompt", default="strict_json", choices=["strict_json", "react_cot"], help="Prompting strategy")
    parser.add_argument("--compare-prompts", action="store_true", help="Run A/B comparison across prompt strategies & generate SVG chart")
    parser.add_argument("--max-steps", type=int, default=6, help="Max reasoning/tool steps per task")
    parser.add_argument("--tasks", default=os.path.join("data", "tasks.json"), help="Path to tasks JSON file")
    parser.add_argument("--out-dir", default="results", help="Output directory for JSON/Markdown/SVG artifacts")
    args = parser.parse_args()

    os.makedirs(args.out_dir, exist_ok=True)
    tasks = load_tasks(args.tasks)

    if args.compare_prompts:
        # Compare baseline mock-diagnostic vs strict_json vs react_cot
        res_diag = execute_suite(tasks, use_mock=True, simulate_realistic=True, prompt_style="strict_json", max_steps=args.max_steps)
        res_strict = execute_suite(tasks, use_mock=args.mock, simulate_realistic=False, prompt_style="strict_json", max_steps=args.max_steps)
        res_react = execute_suite(tasks, use_mock=args.mock, simulate_realistic=False, prompt_style="react_cot", max_steps=args.max_steps)

        chart_rows = [
            {
                "label": "Unguided Baseline",
                "sublabel": "No self-correction / ungrounded",
                "strict_success": res_diag["summary"]["strict_success_rate"],
                "tool_accuracy": res_diag["summary"]["tool_selection_accuracy"],
                "seq_accuracy": res_diag["summary"]["exact_sequence_accuracy"],
            },
            {
                "label": "Strict JSON Agent",
                "sublabel": "prompt=strict_json",
                "strict_success": res_strict["summary"]["strict_success_rate"],
                "tool_accuracy": res_strict["summary"]["tool_selection_accuracy"],
                "seq_accuracy": res_strict["summary"]["exact_sequence_accuracy"],
            },
            {
                "label": "ReAct + Self-Heal",
                "sublabel": "prompt=react_cot",
                "strict_success": res_react["summary"]["strict_success_rate"],
                "tool_accuracy": res_react["summary"]["tool_selection_accuracy"],
                "seq_accuracy": res_react["summary"]["exact_sequence_accuracy"],
            },
        ]
        svg_path = os.path.join(args.out_dir, "benchmark_comparison.svg")
        generate_benchmark_svg(chart_rows, svg_path)
        with open(os.path.join(args.out_dir, "comparison_summary.json"), "w", encoding="utf-8") as f:
            json.dump(chart_rows, f, indent=2)
        print(f"Saved comparative benchmark chart -> {svg_path}")
        return

    report = execute_suite(
        tasks=tasks,
        use_mock=args.mock,
        simulate_realistic=args.simulate_realistic,
        prompt_style=args.prompt,
        max_steps=args.max_steps,
    )

    json_path = os.path.join(args.out_dir, "results.json")
    md_path = os.path.join(args.out_dir, "evaluation_report.md")
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)
    generate_markdown_report(report, md_path)

    print(json.dumps(report["summary"], indent=2))
    print(f"\nArtifacts written to: {json_path} and {md_path}")


if __name__ == "__main__":
    main()
