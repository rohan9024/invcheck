"""Generate the deterministic shared conformance corpus used by both runtimes."""
import json
from pathlib import Path

root = Path(__file__).parent / "cases"
root.mkdir(parents=True, exist_ok=True)
for i in range(200):
    qty = (i % 5) + 1
    price = f"{(i % 17) + 1}.{i % 100:02d}"
    total = f"{qty * float(price):.2f}"
    bad = i % 4 == 0
    declared = f"{float(total) + (0.05 if bad else 0):.2f}"
    payload = {
        "invoice_number": f"FIX-{i:04d}", "invoice_date": "2026-01-01", "currency": "EUR",
        "line_items": [{"description": f"Fixture item {i}", "quantity": str(qty), "unit_price": price, "line_total": total}],
        "subtotal": declared, "tax_total": "0.00", "grand_total": declared,
        "fixture_provenance": "synthetic deterministic conformance fixture",
        "expected": {"is_valid": not bad, "rule_ids": [] if not bad else ["MATH-02-SUBTOTAL-SUM"]}
    }
    (root / f"case_{i:04d}.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
