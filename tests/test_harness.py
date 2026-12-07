"""Automated test suite for tools, AST safety, JSON parsing, and evaluation metrics."""
import json
import os
import unittest

from src.evaluator import build_mock_agent, extract_json_object, normalize_answer, run_task, summarize_runs
from src.tools import apply_discount, calculator, check_stock, order_details, order_status, price


class TestAgentEvalHarness(unittest.TestCase):
    def test_calculator_safety_and_math(self):
        self.assertEqual(calculator("37 * 48"), "1776")
        self.assertEqual(calculator("(55000 - 12000) / 2"), "21500")
        with self.assertRaises(ValueError):
            calculator("__import__('os').system('ls')")
        with self.assertRaises(ZeroDivisionError):
            calculator("10 / 0")

    def test_domain_tools(self):
        self.assertEqual(order_status("a101"), "shipped")
        self.assertIn("customer=C03", order_details("A104"))
        self.assertEqual(price("Laptop"), "55000")
        self.assertEqual(check_stock("webcam"), "0")
        self.assertEqual(apply_discount("55000,SAVE10"), "49500")
        self.assertEqual(apply_discount("2000,FLAT500"), "1500")

    def test_json_extractor(self):
        fenced = '```json\n{"tool": "price", "input": "laptop"}\n```'
        self.assertEqual(extract_json_object(fenced)["tool"], "price")

    def test_ungrounded_success_detection(self):
        task = {
            "id": 99,
            "category": "multi_hop_math",
            "difficulty": "medium",
            "question": "What do 12 units of mouse cost?",
            "expected": "8400",
            "tools": ["price", "calculator"],
            "mock_inputs": ["mouse", "700*12"],
        }
        # Agent skips tools and guesses 8400 directly
        guessing_agent = lambda msgs: ('{"answer": "8400"}', {"total_tokens": 50})
        res = run_task(task, guessing_agent)
        self.assertEqual(res["outcome"], "ungrounded_success")
        self.assertFalse(res["tool_selection_match"])

    def test_full_task_suite_mock(self):
        tasks_path = os.path.join("data", "tasks.json")
        with open(tasks_path, "r", encoding="utf-8") as f:
            tasks = json.load(f)
        self.assertEqual(len(tasks), 36)
        runs = [run_task(t, build_mock_agent(t)) for t in tasks]
        summary = summarize_runs(runs, "mock-oracle", "strict_json")
        self.assertEqual(summary["strict_success_rate"], 1.0)


if __name__ == "__main__":
    unittest.main()
