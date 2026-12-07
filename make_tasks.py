"""Generates the 36-task multi-tier evaluation suite (data/tasks.json)."""
import json
import os

O = {
    "A101": ("shipped", 55000),
    "A102": ("pending", 1400),
    "A103": ("cancelled", 12000),
    "A104": ("delivered", 56500),
    "A105": ("processing", 25500),
}
P = {"laptop": 55000, "mouse": 700, "monitor": 12000, "keyboard": 1500, "webcam": 3200, "headset": 4500}
INV = {"laptop": 14, "mouse": 120, "monitor": 32, "keyboard": 65, "webcam": 0, "headset": 18}

tasks = []


def add(category: str, difficulty: str, question: str, expected: str, tools: list, mock_inputs: list):
    tasks.append({
        "id": len(tasks) + 1,
        "category": category,
        "difficulty": difficulty,
        "question": question,
        "expected": str(expected),
        "tools": tools,
        "mock_inputs": mock_inputs,
    })


# Tier 1: Single-Tool Lookup (10 tasks)
for oid in ["A101", "A102", "A103", "A104"]:
    add("single_lookup", "easy", f"What is the status of order {oid}? Answer with one word.", O[oid][0], ["order_status"], [oid])

for item in ["laptop", "mouse", "monitor", "keyboard"]:
    add("single_lookup", "easy", f"What is the price of a {item}? Answer with the number only.", P[item], ["price"], [item])

for item in ["webcam", "headset"]:
    add("single_lookup", "easy", f"How many units of {item} are currently in stock? Number only.", INV[item], ["check_stock"], [item])

# Tier 2: Pure Symbolic Reasoning / Calculator (6 tasks)
for a, b in [(37, 48), (125, 64), (999, 12), (2048, 16), (450, 18), (12500, 4)]:
    add("arithmetic", "easy", f"Use the calculator: {a} * {b}. Number only.", a * b, ["calculator"], [f"{a}*{b}"])

# Tier 3: 2-Hop Tool Chaining (8 tasks)
for item, qty in [("laptop", 3), ("mouse", 12), ("monitor", 4), ("keyboard", 7), ("headset", 5), ("webcam", 2)]:
    add(
        "multi_hop_math",
        "medium",
        f"What do {qty} units of {item} cost? Number only.",
        P[item] * qty,
        ["price", "calculator"],
        [item, f"{P[item]}*{qty}"],
    )

for item, code in [("laptop", "SAVE10"), ("monitor", "CORP20")]:
    disc = int(P[item] * (0.9 if code == "SAVE10" else 0.8))
    add(
        "multi_hop_promo",
        "medium",
        f"What is the final price of one {item} after applying promo code {code}? Number only.",
        disc,
        ["price", "apply_discount"],
        [item, f"{P[item]},{code}"],
    )

# Tier 4: 3-Hop Comparative & Compositional Reasoning (8 tasks)
for a, b in [("laptop", "mouse"), ("monitor", "keyboard"), ("laptop", "monitor"), ("keyboard", "mouse")]:
    add(
        "comparative_reasoning",
        "hard",
        f"How much more does a {a} cost than a {b}? Number only.",
        P[a] - P[b],
        ["price", "price", "calculator"],
        [a, b, f"{P[a]}-{P[b]}"],
    )

for item, qty, code in [("laptop", 2, "CORP20"), ("headset", 4, "FLAT500"), ("monitor", 3, "SAVE10"), ("keyboard", 10, "FLAT500")]:
    subtotal = P[item] * qty
    final = int(subtotal * 0.8) if code == "CORP20" else (int(subtotal * 0.9) if code == "SAVE10" else subtotal - 500)
    add(
        "compositional_checkout",
        "hard",
        f"Calculate the total cost for {qty} units of {item} with promo code {code}. Number only.",
        final,
        ["price", "calculator", "apply_discount"],
        [item, f"{P[item]}*{qty}", f"{subtotal},{code}"],
    )

# Tier 5: Edge-Case & Adversarial / Out-of-Catalog Handling (4 tasks)
add(
    "edge_case",
    "adversarial",
    "Is the webcam currently in stock? Answer with 'yes' or 'no' only.",
    "no",
    ["check_stock"],
    ["webcam"],
)
add(
    "edge_case",
    "adversarial",
    "Can we fulfill an order for 20 laptops right now? Answer 'yes' or 'no' only.",
    "no",
    ["check_stock"],
    ["laptop"],
)
add(
    "edge_case",
    "adversarial",
    "What is the total value of all units of headset currently in stock? Number only.",
    P["headset"] * INV["headset"],
    ["price", "check_stock", "calculator"],
    ["headset", "headset", f"{P['headset']}*{INV['headset']}"],
)
add(
    "edge_case",
    "adversarial",
    "Order A105 is currently in what status? Answer with one word.",
    "processing",
    ["order_details"],
    ["A105"],
)

os.makedirs("data", exist_ok=True)
out_path = os.path.join("data", "tasks.json")
with open(out_path, "w", encoding="utf-8") as f:
    json.dump(tasks, f, indent=2)
print(f"Generated {len(tasks)} tasks -> {out_path}")
