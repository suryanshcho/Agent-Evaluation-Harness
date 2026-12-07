# Agent Evaluation Report — `mock-diagnostic` (`strict_json`)

## Executive Summary

| Metric | Value |
| :--- | :--- |
| **Strict Grounded Success Rate** | `94.4%` (34/36) |
| **Raw Answer Accuracy** | `97.2%` |
| **Tool Selection Accuracy** | `94.4%` |
| **Exact Tool Sequence Match** | `91.7%` |
| **Avg Trajectory Efficiency** | `96.5%` |
| **Self-Correction Recoveries** | `1` |
| **Avg End-to-End Latency** | `0.06 ms` |
| **Total Tokens Consumed** | `22222` |

## Performance by Task Category

| Category | Tasks | Strict Success | Tool Accuracy | Avg Steps |
| :--- | :---: | :---: | :---: | :---: |
| `single_lookup` | 10 | 100.0% | 100.0% | 2.0 |
| `arithmetic` | 6 | 100.0% | 100.0% | 2.0 |
| `multi_hop_math` | 6 | 100.0% | 100.0% | 3.0 |
| `multi_hop_promo` | 2 | 100.0% | 100.0% | 3.0 |
| `comparative_reasoning` | 4 | 75.0% | 75.0% | 4.0 |
| `compositional_checkout` | 4 | 100.0% | 100.0% | 4.25 |
| `edge_case` | 4 | 75.0% | 75.0% | 1.75 |

## Outcome & Failure Taxonomy Breakdown

| Outcome Class | Count | Share |
| :--- | :---: | :---: |
| `success` | 34 | 94.4% |
| `ungrounded_success` | 1 | 2.8% |
| `no_tool_used` | 1 | 2.8% |

## Diagnostic Failure Log

### Task #26 — `ungrounded_success` (comparative_reasoning / hard)
- **Question:** How much more does a monitor cost than a keyboard? Number only.
- **Expected Answer:** `10500` | **Model Answer:** `10500`
- **Expected Tools:** `['price', 'price', 'calculator']` | **Tools Used:** `['price', 'order_status', 'calculator']`

### Task #35 — `no_tool_used` (edge_case / adversarial)
- **Question:** What is the total value of all units of headset currently in stock? Number only.
- **Expected Answer:** `81000` | **Model Answer:** `80000`
- **Expected Tools:** `['price', 'check_stock', 'calculator']` | **Tools Used:** `[]`
