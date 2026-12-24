"""Local-first supplier memory backed only by Python's sqlite3 module."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean, pstdev
from typing import Any, Mapping

from .normalizer import normalize_invoice


class SupplierMemory:
    """Append-only supplier event log with deterministic, explainable checks."""

    def __init__(self, db_path: str | Path = ":memory:") -> None:
        self.db_path = str(db_path)
        self.connection = sqlite3.connect(self.db_path)
        self.connection.row_factory = sqlite3.Row
        self.connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS supplier_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                supplier_id TEXT NOT NULL,
                invoice_id TEXT,
                iban TEXT,
                tax_id TEXT,
                currency TEXT,
                total REAL,
                submitted_at TEXT NOT NULL,
                payload_json TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_supplier_events_supplier ON supplier_events(supplier_id);
            """
        )
        self.connection.commit()

    @staticmethod
    def supplier_id(invoice: Any) -> str:
        normalized = normalize_invoice(invoice)
        return str(normalized.supplier_name or normalized.supplier_vat or "unknown").strip().casefold()

    def record(self, invoice: Any, *, submitted_at: str | None = None) -> dict[str, Any]:
        normalized = normalize_invoice(invoice)
        supplier_id = self.supplier_id(normalized)
        timestamp = submitted_at or datetime.now(timezone.utc).isoformat()
        self.connection.execute(
            "INSERT INTO supplier_events(supplier_id, invoice_id, iban, tax_id, currency, total, submitted_at, payload_json) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (supplier_id, normalized.invoice_number, normalized.supplier_iban, normalized.supplier_vat, normalized.currency, float(normalized.grand_total), timestamp, json.dumps(normalized.to_dict(), default=str, sort_keys=True)),
        )
        self.connection.commit()
        return {"supplier_id": supplier_id, "recorded_at": timestamp}

    def events(self, supplier_id: str) -> list[dict[str, Any]]:
        rows = self.connection.execute("SELECT * FROM supplier_events WHERE supplier_id = ? ORDER BY id", (supplier_id.casefold(),)).fetchall()
        return [dict(row) for row in rows]

    def profile(self, supplier_id: str) -> dict[str, Any]:
        events = self.events(supplier_id)
        totals = [float(row["total"]) for row in events]
        return {
            "supplier_id": supplier_id.casefold(),
            "sample_size": len(events),
            "known_ibans": sorted({row["iban"] for row in events if row["iban"]}),
            "known_tax_ids": sorted({row["tax_id"] for row in events if row["tax_id"]}),
            "currencies": sorted({row["currency"] for row in events if row["currency"]}),
            "invoice_totals": totals,
            "total_mean": mean(totals) if totals else None,
            "total_stddev": pstdev(totals) if len(totals) > 1 else None,
            "invoice_numbers": [row["invoice_id"] for row in events if row["invoice_id"]],
            "last_submitted_at": events[-1]["submitted_at"] if events else None,
            "benford": {"status": "insufficient_sample" if len(events) < 20 else "available", "sample_size": len(events)},
        }

    def assess(self, invoice: Any) -> dict[str, Any]:
        normalized = normalize_invoice(invoice)
        supplier_id = self.supplier_id(normalized)
        profile = self.profile(supplier_id)
        reasons: list[dict[str, Any]] = []
        if normalized.supplier_iban and profile["known_ibans"] and normalized.supplier_iban not in profile["known_ibans"]:
            reasons.append({"code": "SUPPLIER_IBAN_CHANGED", "field": "supplier_iban", "message": "IBAN is not present in the supplier's local history."})
        if normalized.supplier_vat and profile["known_tax_ids"] and normalized.supplier_vat not in profile["known_tax_ids"]:
            reasons.append({"code": "SUPPLIER_IDENTITY_DRIFT", "field": "supplier_vat", "message": "Tax identity is not present in the supplier's local history."})
        if profile["invoice_totals"] and normalized.grand_total > max(profile["invoice_totals"]) * 3:
            reasons.append({"code": "AMOUNT_HISTORICAL_OUTLIER", "field": "grand_total", "message": "Amount exceeds three times the historical maximum.", "historical_max": max(profile["invoice_totals"])})
        if normalized.currency and profile["currencies"] and normalized.currency not in profile["currencies"]:
            reasons.append({"code": "CROSS_CURRENCY_DUPLICATE", "field": "currency", "message": "Currency has not appeared in local supplier history."})
        if normalized.invoice_number and any(row["invoice_id"] == normalized.invoice_number for row in self.events(supplier_id)):
            reasons.append({"code": "FUZZY_DUPLICATE_INVOICE", "field": "invoice_number", "message": "Invoice number already exists in local supplier history."})
        if len(profile["invoice_totals"]) >= 3:
            recent = self.events(supplier_id)[-3:]
            try:
                dates = [datetime.fromisoformat(str(row["submitted_at"]).replace("Z", "+00:00")) for row in recent]
                if (dates[-1] - dates[0]).total_seconds() <= 86400:
                    reasons.append({"code": "INVOICE_VELOCITY_BURST", "field": "submitted_at", "message": "Three or more supplier submissions occurred within 24 hours."})
            except ValueError:
                pass
        if profile["benford"]["status"] == "insufficient_sample":
            reasons.append({"code": "BENFORD_ANOMALY", "field": "grand_total", "status": "insufficient_sample", "message": "Benford analysis is not statistically meaningful below 20 invoices."})
        return {"supplier_id": supplier_id, "profile": profile, "reasons": reasons, "risk": "REVIEW_REQUIRED" if reasons else "PASS"}

    def export_json(self) -> str:
        rows = self.connection.execute("SELECT * FROM supplier_events ORDER BY id").fetchall()
        return json.dumps([dict(row) for row in rows], default=str, sort_keys=True, indent=2)

    def close(self) -> None:
        self.connection.close()


__all__ = ["SupplierMemory"]
