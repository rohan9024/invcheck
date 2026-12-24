"""Invoice-to-payment graph and safe SEPA pain.001 preflight verifier."""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any, Iterable, Mapping

from .normalizer import normalize_invoice


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1].casefold()


@dataclass
class TransactionGraph:
    nodes: dict[str, dict[str, Any]] = field(default_factory=dict)
    edges: list[dict[str, str]] = field(default_factory=list)

    def add_node(self, node_id: str, kind: str, **attributes: Any) -> None:
        self.nodes[node_id] = {"id": node_id, "kind": kind, **attributes}

    def link(self, source: str, target: str, relation: str) -> None:
        self.edges.append({"source": source, "target": target, "relation": relation})

    def to_dict(self) -> dict[str, Any]:
        return {"nodes": list(self.nodes.values()), "edges": self.edges}


def build_transaction_graph(invoice: Any, *, purchase_order: Any = None, goods_receipt: Any = None, payment: Any = None) -> TransactionGraph:
    normalized = normalize_invoice(invoice)
    graph = TransactionGraph()
    invoice_id = normalized.invoice_number or "invoice"
    graph.add_node(invoice_id, "invoice", total=str(normalized.grand_total), currency=normalized.currency, iban=normalized.supplier_iban)
    for kind, value in (("purchase_order", purchase_order), ("goods_receipt", goods_receipt), ("payment", payment)):
        if value is not None:
            node_id = f"{kind}:1"
            graph.add_node(node_id, kind, payload=value)
            graph.link(node_id, invoice_id, "reconciles_to")
    return graph


def verify_sepa_pain001(payment_xml: str | bytes, invoice: Any | Iterable[Any]) -> dict[str, Any]:
    """Verify pain.001 amount, EndToEndId, and creditor IBAN against invoices."""
    text = payment_xml.decode("utf-8", "strict") if isinstance(payment_xml, bytes) else payment_xml
    if re.search(r"<!\s*(DOCTYPE|ENTITY)\b", text, re.I):
        raise ValueError("XML_SECURITY_DTD_OR_ENTITY_REJECTED")
    root = ET.fromstring(text)
    invoices = list(invoice) if isinstance(invoice, (list, tuple, set)) else [invoice]
    normalized = [normalize_invoice(dict(item)) if isinstance(item, Mapping) else normalize_invoice(str(item)) for item in invoices]
    invoice_by_id = {str(item.invoice_number): item for item in normalized if item.invoice_number}
    findings: list[dict[str, Any]] = []
    transactions = [elem for elem in root.iter() if _local(elem.tag) in {"cdttrftxinf", "credittransfertransactioninformation"}]
    if not transactions:
        transactions = [root]
    checked = 0
    for transaction in transactions:
        values = { _local(elem.tag): (elem.text or "").strip() for elem in transaction.iter() if elem.text and (elem.text or "").strip() }
        end_to_end = values.get("endtoendid") or values.get("instructionid")
        iban = values.get("iban")
        amount_text = next((value for key, value in values.items() if key in {"instdamt", "amount"}), None)
        amount = Decimal(re.sub(r"[^0-9.\-]", "", amount_text or "0") or "0")
        target = invoice_by_id.get(end_to_end) if end_to_end else None
        if target is None and len(normalized) == 1:
            target = normalized[0]
        checked += 1
        if target is None:
            findings.append({"code": "PAYMENT_INVOICE_NOT_FOUND", "field": "EndToEndId", "actual": end_to_end})
            continue
        if iban and target.supplier_iban and iban.replace(" ", "").upper() != target.supplier_iban.replace(" ", "").upper():
            findings.append({"code": "PAYMENT_IBAN_SUBSTITUTION", "field": "CdtrAcct.IBAN", "expected": target.supplier_iban, "actual": iban})
        if amount and abs(amount - target.grand_total) > Decimal("0.01"):
            findings.append({"code": "PAYMENT_AMOUNT_MISMATCH", "field": "InstdAmt", "expected": str(target.grand_total), "actual": str(amount)})
    return {"valid": not findings, "transactions_checked": checked, "findings": findings, "graph": build_transaction_graph(normalized[0]).to_dict() if normalized else {}}


__all__ = ["TransactionGraph", "build_transaction_graph", "verify_sepa_pain001"]
