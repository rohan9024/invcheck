"""Deterministic invoice corruption helpers for extractor and CI testing."""

from __future__ import annotations

import copy
import random
from typing import Any


MUTATIONS = ("ocr_digit_swap", "decimal_shift", "rounding_drift", "net_gross_swap", "vlm_digit_fudge", "duplicate_row", "iban_tamper", "wrong_vat_rate", "missing_br_de_field", "credit_note_sign_flip", "xxe_payload")


def corrupt_invoice(invoice: Any, mutation: str = "ocr_digit_swap", seed: int = 42) -> tuple[Any, dict[str, Any]]:
    if mutation not in MUTATIONS: raise ValueError(f"unknown mutation: {mutation}")
    random.Random(seed)  # pin the API's deterministic seed even for fixed mutations
    payload = copy.deepcopy(invoice); item = payload.get("line_items", payload.get("items", [])) if isinstance(payload, dict) else []
    if mutation == "ocr_digit_swap" and item:
        value = str(item[0].get("line_total", "0")); item[0]["line_total"] = value.replace("8", "3", 1) if "8" in value else value[:-1] + "8"
    elif mutation == "decimal_shift" and item: item[0]["line_total"] = str(float(item[0].get("line_total", 0)) * 10)
    elif mutation == "rounding_drift": payload["grand_total"] = str(float(payload.get("grand_total", 0)) + 0.01)
    elif mutation == "net_gross_swap": payload["subtotal"], payload["grand_total"] = payload.get("grand_total"), payload.get("subtotal")
    elif mutation == "vlm_digit_fudge": payload["invoice_number"] = str(payload.get("invoice_number", "INV")).replace("0", "8", 1)
    elif mutation == "duplicate_row" and item: item.append(copy.deepcopy(item[0]))
    elif mutation == "iban_tamper": payload["supplier_iban"] = str(payload.get("supplier_iban", "DE89370400440532013000"))[:-1] + "1"
    elif mutation == "wrong_vat_rate": payload["tax_total"] = str(float(payload.get("tax_total", 0)) + 1)
    elif mutation == "missing_br_de_field": payload.pop("invoice_number", None)
    elif mutation == "credit_note_sign_flip":
        for key in ("subtotal", "tax_total", "grand_total"):
            if key in payload: payload[key] = str(-float(payload[key]))
    elif mutation == "xxe_payload": return '<!DOCTYPE Invoice [<!ENTITY xxe "boom">]><Invoice>&xxe;</Invoice>', {"mutation": mutation, "expected_fault": "XML_SECURITY_DTD_OR_ENTITY_REJECTED"}
    return payload, {"mutation": mutation, "expected_fault": "deterministic_verification_failure"}


def generate_fuzz_suite(base_invoice: Any, count: int = 20, seed: int = 42) -> list[dict[str, Any]]:
    return [{"case": index, "mutation": MUTATIONS[index % len(MUTATIONS)], "payload": (result := corrupt_invoice(base_invoice, MUTATIONS[index % len(MUTATIONS)], seed + index))[0], "expected": result[1]} for index in range(count)]


__all__ = ["MUTATIONS", "corrupt_invoice", "generate_fuzz_suite"]
