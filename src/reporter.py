"""Generates Markdown Evaluation Reports and Clean SVG Benchmark Charts."""
import json
from typing import Dict, Any, List


def generate_markdown_report(report_data: Dict[str, Any], output_path: str) -> None:
    """Write a comprehensive human-readable failure & performance analysis report."""
    s = report_data["summary"]
    runs = report_data["runs"]
    failures = [r for r in runs if r["outcome"] != "success"]

    lines = [
        f"# Agent Evaluation Report — `{s['model']}` (`{s['prompt_style']}`)",
        "",
        "## Executive Summary",
        "",
        "| Metric | Value |",
        "| :--- | :--- |",
        f"| **Strict Grounded Success Rate** | `{s['strict_success_rate']*100:.1f}%` ({s['outcome_breakdown'].get('success', 0)}/{s['total_tasks']}) |",
        f"| **Raw Answer Accuracy** | `{s['raw_answer_accuracy']*100:.1f}%` |",
        f"| **Tool Selection Accuracy** | `{s['tool_selection_accuracy']*100:.1f}%` |",
        f"| **Exact Tool Sequence Match** | `{s['exact_sequence_accuracy']*100:.1f}%` |",
        f"| **Avg Trajectory Efficiency** | `{s['avg_trajectory_efficiency']*100:.1f}%` |",
        f"| **Self-Correction Recoveries** | `{s['error_recovery_count']}` |",
        f"| **Avg End-to-End Latency** | `{s['avg_latency_ms']} ms` |",
        f"| **Total Tokens Consumed** | `{s['total_tokens']}` |",
        "",
        "## Performance by Task Category",
        "",
        "| Category | Tasks | Strict Success | Tool Accuracy | Avg Steps |",
        "| :--- | :---: | :---: | :---: | :---: |",
    ]

    for cat, stats in s["by_category"].items():
        lines.append(
            f"| `{cat}` | {stats['count']} | {stats['success_rate']*100:.1f}% | {stats['tool_accuracy']*100:.1f}% | {stats['avg_steps']} |"
        )

    lines.extend([
        "",
        "## Outcome & Failure Taxonomy Breakdown",
        "",
        "| Outcome Class | Count | Share |",
        "| :--- | :---: | :---: |",
    ])
    for outcome, cnt in sorted(s["outcome_breakdown"].items(), key=lambda x: -x[1]):
        lines.append(f"| `{outcome}` | {cnt} | {(cnt / s['total_tasks'])*100:.1f}% |")

    lines.extend(["", "## Diagnostic Failure Log", ""])
    if not failures:
        lines.append("All tasks passed with grounded tool execution.")
    else:
        for f_run in failures:
            lines.extend([
                f"### Task #{f_run['id']} — `{f_run['outcome']}` ({f_run['category']} / {f_run['difficulty']})",
                f"- **Question:** {f_run['question']}",
                f"- **Expected Answer:** `{f_run['expected']}` | **Model Answer:** `{f_run['answer']}`",
                f"- **Expected Tools:** `{f_run['expected_tools']}` | **Tools Used:** `{f_run['tools_used']}`",
                "",
            ])

    with open(output_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))


def generate_benchmark_svg(comparison_rows: List[Dict[str, Any]], output_path: str) -> None:
    """Render a crisp, zero-dependency SVG grouped bar chart comparing agent configurations."""
    width, height = 760, 340
    left_pad, top_pad = 190, 65
    bar_height = 18
    group_gap = 64
    max_bar_w = 480

    colors = {
        "strict_success": "#2563eb",
        "tool_accuracy": "#0d9488",
        "seq_accuracy": "#7c3aed",
    }

    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        '<rect width="100%" height="100%" fill="#0f172a" rx="12"/>',
        '<text x="28" y="36" fill="#f8fafc" font-family="system-ui, -apple-system, sans-serif" font-size="18" font-weight="700">Agent Benchmark Comparison (36-Task Multi-Hop Suite)</text>',
        # Legend
        f'<rect x="440" y="23" width="12" height="12" rx="2" fill="{colors["strict_success"]}"/>',
        '<text x="457" y="33" fill="#cbd5e1" font-family="system-ui, sans-serif" font-size="11">Strict Success</text>',
        f'<rect x="545" y="23" width="12" height="12" rx="2" fill="{colors["tool_accuracy"]}"/>',
        '<text x="562" y="33" fill="#cbd5e1" font-family="system-ui, sans-serif" font-size="11">Tool Acc</text>',
        f'<rect x="625" y="23" width="12" height="12" rx="2" fill="{colors["seq_accuracy"]}"/>',
        '<text x="642" y="33" fill="#cbd5e1" font-family="system-ui, sans-serif" font-size="11">Seq Match</text>',
    ]

    # Grid lines
    for pct in [0, 25, 50, 75, 100]:
        gx = left_pad + int((pct / 100.0) * max_bar_w)
        svg.append(f'<line x1="{gx}" y1="{top_pad - 10}" x2="{gx}" y2="{height - 30}" stroke="#1e293b" stroke-width="1"/>')
        svg.append(f'<text x="{gx}" y="{height - 12}" fill="#64748b" font-family="system-ui, sans-serif" font-size="11" text-anchor="middle">{pct}%</text>')

    for idx, row in enumerate(comparison_rows):
        gy = top_pad + idx * group_gap
        svg.append(f'<text x="28" y="{gy + 22}" fill="#f1f5f9" font-family="system-ui, sans-serif" font-size="13" font-weight="600">{row["label"]}</text>')
        svg.append(f'<text x="28" y="{gy + 38}" fill="#94a3b8" font-family="system-ui, sans-serif" font-size="11">{row["sublabel"]}</text>')

        metrics = [
            (row["strict_success"], colors["strict_success"], 0),
            (row["tool_accuracy"], colors["tool_accuracy"], 20),
            (row["seq_accuracy"], colors["seq_accuracy"], 40),
        ]
        for val, col, y_off in metrics:
            bw = max(4, int(val * max_bar_w))
            svg.append(f'<rect x="{left_pad}" y="{gy + y_off}" width="{bw}" height="{bar_height - 3}" rx="3" fill="{col}"/>')
            svg.append(f'<text x="{left_pad + bw + 8}" y="{gy + y_off + 12}" fill="#e2e8f0" font-family="monospace" font-size="11">{val*100:.1f}%</text>')

    svg.append("</svg>")
    with open(output_path, "w", encoding="utf-8") as f:
        f.write("\n".join(svg))
