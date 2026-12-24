"""Offline extraction evaluation and correction-to-regression helpers."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Iterable, Mapping

from . import verify
from .normalizer import normalize_invoice


def _records(dataset: str | Path | Iterable[Mapping[str, Any]]) -> list[dict[str, Any]]:
    if isinstance(dataset, (str, Path)):
        path = Path(dataset)
        if path.is_file() and path.suffix.lower() == ".jsonl":
            return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
        if path.is_file():
            value = json.loads(path.read_text(encoding="utf-8"))
            return value if isinstance(value, list) else [value]
        return [json.loads(item.read_text(encoding="utf-8")) for item in sorted(path.glob("*.json"))]
    return [dict(item) for item in dataset]


def evaluate_dataset(dataset: str | Path | Iterable[Mapping[str, Any]], *, baseline: Any = None, candidate: Any = None) -> dict[str, Any]:
    rows = _records(dataset)
    exact = 0
    field_total = 0
    field_correct = 0
    scores: list[int] = []
    failures: list[dict[str, Any]] = []
    for row in rows:
        extracted = row.get("extracted", row.get("prediction", row)) if isinstance(row, Mapping) else row
        golden = row.get("golden", row.get("expected", row)) if isinstance(row, Mapping) else row
        actual = normalize_invoice(extracted)
        expected = normalize_invoice(golden)
        fields = ("invoice_number", "invoice_date", "supplier_iban", "subtotal", "tax_total", "grand_total")
        mismatches = []
        for field in fields:
            field_total += 1
            if str(getattr(actual, field, None)) == str(getattr(expected, field, None)):
                field_correct += 1
            else:
                mismatches.append(field)
        report = verify(extracted)
        scores.append(report.invcheck_score)
        exact += int(not mismatches)
        if mismatches:
            failures.append({"fields": mismatches, "actual": actual.to_dict(), "expected": expected.to_dict()})
    accuracy = field_correct / max(1, field_total)
    result: dict[str, Any] = {"cases": len(rows), "field_accuracy": accuracy, "exact_invoice_accuracy": exact / max(1, len(rows)), "mean_invcheck_score": sum(scores) / max(1, len(scores)), "failures": failures, "metrics": {"tax_accuracy": accuracy, "line_item_f1": None, "iban_accuracy": None, "evidence_coverage": None, "confidence_calibration": None, "latency_ms": None, "cost_per_invoice": None}}
    if baseline is not None and candidate is not None:
        baseline_result = evaluate_dataset(baseline)
        candidate_result = evaluate_dataset(candidate)
        result["comparison"] = {
            "baseline": baseline_result,
            "candidate": candidate_result,
            "regression": {key: candidate_result[key] - baseline_result[key] for key in ("field_accuracy", "exact_invoice_accuracy", "mean_invcheck_score")},
            "status": "REGRESSION" if any(candidate_result[key] < baseline_result[key] for key in ("field_accuracy", "exact_invoice_accuracy", "mean_invcheck_score")) else "NO_REGRESSION",
        }
    return result


def generate_regression_test(original: Any, corrected: Any, *, output: str | Path | None = None, test_name: str = "test_learned_case") -> str:
    source = json.dumps(original, sort_keys=True, default=str)
    fixed = json.dumps(corrected, sort_keys=True, default=str)
    body = f'''import invcheck\n\n\ndef {test_name}():\n    original = {source}\n    corrected = {fixed}\n    assert not invcheck.verify(original).is_valid\n    assert invcheck.verify(corrected).verdict == "PASS"\n'''
    if output is not None:
        Path(output).write_text(body, encoding="utf-8")
    return body


learn = generate_regression_test


__all__ = ["evaluate_dataset", "generate_regression_test", "learn"]
