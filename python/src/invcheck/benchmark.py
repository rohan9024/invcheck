"""Small built-in benchmark corpus that works from an installed wheel."""

from __future__ import annotations

from typing import Any


def benchmark_cases(count: int = 500) -> list[dict[str, Any]]:
    cases: list[dict[str, Any]] = []
    for index in range(count):
        quantity = (index % 5) + 1
        price = f"{(index % 17) + 1}.{index % 100:02d}"
        total = f"{quantity * float(price):.2f}"
        invalid = index % 4 == 0
        declared = f"{float(total) + (0.05 if invalid else 0):.2f}"
        cases.append({
            "invoice_number": f"BUILTIN-{index:04d}",
            "invoice_date": "2026-01-01",
            "currency": "EUR",
            "line_items": [{"description": f"Fixture item {index}", "quantity": str(quantity), "unit_price": price, "line_total": total}],
            "subtotal": declared,
            "tax_total": "0.00",
            "grand_total": declared,
            "expected": {"is_valid": not invalid},
        })
    return cases


def run_builtin_benchmark() -> dict[str, Any]:
    from . import verify
    cases = benchmark_cases()
    counts = {"true_positive": 0, "true_negative": 0, "false_positive": 0, "false_negative": 0}
    for case in cases:
        observed = verify(case).is_valid
        expected = bool(case["expected"]["is_valid"])
        if observed and expected: counts["true_positive"] += 1
        elif not observed and not expected: counts["true_negative"] += 1
        elif observed: counts["false_positive"] += 1
        else: counts["false_negative"] += 1
    correct = counts["true_positive"] + counts["true_negative"]
    total = len(cases)
    return {"cases": total, "correct": correct, **counts, "accuracy": correct / total, "precision": counts["true_positive"] / max(1, counts["true_positive"] + counts["false_positive"]), "recall": counts["true_positive"] / max(1, counts["true_positive"] + counts["false_negative"]), "false_positive_rate": counts["false_positive"] / max(1, counts["false_positive"] + counts["true_negative"]), "benchmark": "observed built-in wheel-safe measurements; not a model accuracy claim"}
