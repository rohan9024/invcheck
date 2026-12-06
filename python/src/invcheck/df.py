"""Optional dataframe and DuckDB bridges with a dependency-free sequence path."""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from typing import Any


def _records(frame: Any) -> list[Mapping[str, Any]]:
    if isinstance(frame, Sequence) and not isinstance(frame, (str, bytes, bytearray)):
        return [row for row in frame if isinstance(row, Mapping)]
    if hasattr(frame, "collect") and frame.__class__.__module__.startswith("polars"):
        frame = frame.collect()
    if hasattr(frame, "to_dict"):
        try:
            rows = frame.to_dict(orient="records")
        except TypeError:
            rows = frame.to_dicts()
        return [row for row in rows if isinstance(row, Mapping)]
    if hasattr(frame, "fetchall") and hasattr(frame, "columns"):
        columns = list(frame.columns)
        return [dict(zip(columns, row)) for row in frame.fetchall()]
    raise TypeError("verify_dataframe expects a sequence of mappings, pandas/polars frame, or DuckDB relation")


def verify_dataframe(df: Any, column_map: Mapping[str, str] | None = None, mode: str = "strict", **kwargs: Any) -> dict[str, Any]:
    from . import verify
    rows = _records(df)
    mapping = dict(column_map or {})
    results: list[dict[str, Any]] = []
    for index, row in enumerate(rows):
        payload = dict(row)
        if mapping:
            payload.update({canonical: row[source] for canonical, source in mapping.items() if source in row})
        report = verify(payload, mode=mode, **kwargs)
        results.append({"index": index, "is_valid": report.is_valid, "triage": report.triage, "reason_codes": [issue.rule_id for issue in report.issues], "receipt_sha256": report.audit_receipt.get("output_hash")})
    valid = sum(int(item["is_valid"]) for item in results)
    return {"rows": len(results), "valid": valid, "invalid": len(results) - valid, "accuracy": valid / len(results) if results else 1.0, "anomalies": [item for item in results if not item["is_valid"]], "results": results}


def register_duckdb_udfs(con: Any) -> Any:
    """Register scalar functions on an existing DuckDB connection.

    DuckDB itself remains optional; the import is deliberately absent from
    this module's import path.
    """
    from .ids import validate_bic, validate_iban
    from .compliance import validate_eu_vat, validate_gstin
    from .tax import is_known_rate
    from . import verify

    con.create_function("invcheck_iban", lambda value: bool(validate_iban(value)), ["VARCHAR"], "BOOLEAN")
    con.create_function("invcheck_bic", lambda value: bool(validate_bic(value or "")), ["VARCHAR"], "BOOLEAN")
    con.create_function("invcheck_vat", lambda value, country: bool(validate_eu_vat(value)), ["VARCHAR", "VARCHAR"], "BOOLEAN")
    con.create_function("invcheck_gstin", lambda value: bool(validate_gstin(value)), ["VARCHAR"], "BOOLEAN")
    con.create_function("invcheck_tax_rate", lambda country, rate: bool(is_known_rate(country, rate)), ["VARCHAR", "DOUBLE"], "BOOLEAN")
    con.create_function("invcheck_verify_json", lambda value: bool(verify(json.loads(value)).is_valid), ["VARCHAR"], "BOOLEAN")
    return con


__all__ = ["verify_dataframe", "register_duckdb_udfs"]
