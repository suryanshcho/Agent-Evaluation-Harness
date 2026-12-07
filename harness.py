"""Evaluation harness for a tool-using LLM agent.

Offline check of the pipeline:  python harness.py --mock
Real model (any OpenAI-compatible API): set LLM_BASE_URL, LLM_API_KEY, LLM_MODEL
"""
import argparse, ast, collections, json, operator, os, urllib.request

OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv}
ORDERS = {"A101": "shipped", "A102": "pending", "A103": "cancelled", "A104": "delivered"}
PRICES = {"laptop": 55000, "mouse": 700, "monitor": 12000, "keyboard": 1500}

def calculator(arg):
    def ev(n):
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)):
            return n.value
        if isinstance(n, ast.BinOp) and type(n.op) in OPS:
            return OPS[type(n.op)](ev(n.left), ev(n.right))
        raise ValueError("unsupported expression")
    return str(ev(ast.parse(arg, mode="eval").body))

TOOLS = {
    "calculator": calculator,
    "order_status": lambda a: ORDERS[a.strip().upper()],
    "price": lambda a: str(PRICES[a.strip().lower()]),
}

SYSTEM = """You solve tasks with tools. Reply with ONE JSON object and nothing else.
To call a tool: {"tool": "<name>", "input": "<string>"}
To finish: {"answer": "<string>"}
Tools: calculator (arithmetic expression), order_status (order id), price (product name)."""

def llm(messages):
    req = urllib.request.Request(
        os.environ["LLM_BASE_URL"].rstrip("/") + "/chat/completions",
        data=json.dumps({"model": os.environ["LLM_MODEL"], "messages": messages, "temperature": 0}).encode(),
        headers={"Authorization": "Bearer " + os.environ["LLM_API_KEY"], "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)["choices"][0]["message"]["content"]

def mock(task):
    """Scripted agent that follows the expected tools. Tests the pipeline only, not a model."""
    queue = list(task["tools"])
    def reply(messages):
        if queue:
            return json.dumps({"tool": queue.pop(0), "input": task["mock_inputs"].pop(0)})
        return json.dumps({"answer": task["expected"]})
    return reply

def run(task, model, max_steps=6):
    messages = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": task["question"]}]
    used, error = [], None
    for _ in range(max_steps):
        try:
            text = model(messages)
        except Exception as e:
            return used, None, f"api_error: {e}"
        try:
            step = json.loads(text.strip().removeprefix("```json").removesuffix("```"))
            if "answer" in step:
                return used, str(step["answer"]), error
            used.append(step["tool"])
            result = TOOLS[step["tool"]](str(step["input"]))
        except Exception as e:
            error = "bad_tool_call"
            result = f"error: {e!r}"
        messages += [{"role": "assistant", "content": text}, {"role": "user", "content": "Result: " + result}]
    return used, None, "step_limit"

def classify(task, used, answer, error):
    if answer is not None and answer.strip().lower() == task["expected"].lower():
        return "success"
    if error:
        return error.split(":")[0]
    if not used:
        return "no_tool_used"
    if set(used) != set(task["tools"]):
        return "wrong_tool"
    return "wrong_answer"

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--mock", action="store_true")
    args = p.parse_args()
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "tasks.json")) as f:
        tasks = json.load(f)
    rows = []
    for t in tasks:
        used, answer, error = run(t, mock(t) if args.mock else llm)
        rows.append({"id": t["id"], "tools_used": used, "answer": answer,
                     "outcome": classify(t, used, answer, error),
                     "right_tools": set(used) == set(t["tools"])})
    n = len(rows)
    summary = {"mode": "mock" if args.mock else os.environ["LLM_MODEL"], "tasks": n,
               "task_success": sum(r["outcome"] == "success" for r in rows) / n,
               "tool_selection_accuracy": sum(r["right_tools"] for r in rows) / n,
               "outcomes": dict(collections.Counter(r["outcome"] for r in rows))}
    with open("results.json", "w") as f:
        json.dump({"summary": summary, "runs": rows}, f, indent=2)
    print(json.dumps(summary, indent=2))

if __name__ == "__main__":
    main()
