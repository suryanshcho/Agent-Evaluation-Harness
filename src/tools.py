"""Deterministic Tool Registry for Agent Evaluation Harness.

Provides safe, sandboxed tools with strict input validation and structured metadata
so the harness can evaluate single-step, multi-step, and error-recovery workflows.
"""
import ast
import operator
from typing import Callable, Dict, Any

OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Pow: operator.pow,
    ast.Mod: operator.mod,
}

ORDERS = {
    "A101": {"status": "shipped", "total": 55000, "customer": "C01", "items": ["laptop"]},
    "A102": {"status": "pending", "total": 1400, "customer": "C02", "items": ["mouse", "mouse"]},
    "A103": {"status": "cancelled", "total": 12000, "customer": "C01", "items": ["monitor"]},
    "A104": {"status": "delivered", "total": 56500, "customer": "C03", "items": ["laptop", "keyboard"]},
    "A105": {"status": "processing", "total": 25500, "customer": "C04", "items": ["monitor", "monitor", "keyboard"]},
}

PRICES = {
    "laptop": 55000,
    "mouse": 700,
    "monitor": 12000,
    "keyboard": 1500,
    "webcam": 3200,
    "headset": 4500,
}

INVENTORY = {
    "laptop": 14,
    "mouse": 120,
    "monitor": 32,
    "keyboard": 65,
    "webcam": 0,
    "headset": 18,
}

DISCOUNT_CODES = {
    "SAVE10": 0.10,
    "CORP20": 0.20,
    "FLAT500": 500,
}


def calculator(expr: str) -> str:
    """Safely evaluate basic arithmetic expressions using AST parsing."""
    cleaned = expr.strip().replace(",", "")
    if not cleaned:
        raise ValueError("Empty expression")

    def _eval(node: ast.AST) -> float:
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return node.value
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
            return -_eval(node.operand)
        if isinstance(node, ast.BinOp) and type(node.op) in OPS:
            right = _eval(node.right)
            if isinstance(node.op, ast.Div) and right == 0:
                raise ZeroDivisionError("Division by zero")
            return OPS[type(node.op)](_eval(node.left), right)
        raise ValueError(f"Unsupported AST node: {type(node).__name__}")

    tree = ast.parse(cleaned, mode="eval").body
    val = _eval(tree)
    if isinstance(val, float) and val.is_integer():
        return str(int(val))
    return str(round(val, 4))


def order_status(order_id: str) -> str:
    """Look up current fulfillment status for an order ID."""
    key = order_id.strip().upper()
    if key not in ORDERS:
        raise KeyError(f"Order '{key}' not found")
    return ORDERS[key]["status"]


def order_details(order_id: str) -> str:
    """Retrieve full order metadata (status, total, customer, items)."""
    key = order_id.strip().upper()
    if key not in ORDERS:
        raise KeyError(f"Order '{key}' not found")
    info = ORDERS[key]
    return f"status={info['status']}, total={info['total']}, customer={info['customer']}, items={','.join(info['items'])}"


def price(product: str) -> str:
    """Retrieve unit price in INR for a catalog item."""
    key = product.strip().lower()
    if key not in PRICES:
        raise KeyError(f"Unknown product '{key}'")
    return str(PRICES[key])


def check_stock(product: str) -> str:
    """Check available warehouse inventory count for a product."""
    key = product.strip().lower()
    if key not in INVENTORY:
        raise KeyError(f"Unknown product '{key}'")
    return str(INVENTORY[key])


def apply_discount(arg: str) -> str:
    """Calculate discounted amount. Input format: '<amount>,<code_name>'."""
    parts = [p.strip() for p in arg.split(",")]
    if len(parts) != 2:
        raise ValueError("Expected format '<amount>,<code_name>'")
    amount = float(parts[0])
    code = parts[1].upper()
    if code not in DISCOUNT_CODES:
        raise KeyError(f"Invalid discount code '{code}'")
    disc = DISCOUNT_CODES[code]
    final = amount * (1.0 - disc) if disc < 1 else max(0.0, amount - disc)
    return str(int(final)) if final.is_integer() else str(round(final, 2))


TOOLS: Dict[str, Callable[[str], str]] = {
    "calculator": calculator,
    "order_status": order_status,
    "order_details": order_details,
    "price": price,
    "check_stock": check_stock,
    "apply_discount": apply_discount,
}

TOOL_DESCRIPTIONS: Dict[str, str] = {
    "calculator": "Evaluate arithmetic expressions (e.g., '55000 * 3', '12000 - 1500')",
    "order_status": "Get status string for an order ID (e.g., 'A101')",
    "order_details": "Get full summary (status, total, customer, items) for an order ID",
    "price": "Get unit price of a product (e.g., 'laptop', 'mouse', 'monitor', 'keyboard', 'webcam', 'headset')",
    "check_stock": "Get remaining stock quantity for a product",
    "apply_discount": "Apply promo code to an amount using '<amount>,<code_name>' (codes: SAVE10, CORP20, FLAT500)",
}
