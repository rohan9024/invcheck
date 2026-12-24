"""Explainable evidence graph and dual-extractor reconciliation.

The graph is deliberately a plain-data structure: it can be serialized,
reviewed, and stored without a graph database or an AI runtime.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field as dataclass_field
from typing import Any, Iterable, Mapping

from .normalizer import normalize_invoice


@dataclass
class EvidenceNode:
    field: str
    value: Any
    source: str
    file_hash: str | None = None
    page: int | None = None
    bounding_box: Any = None
    source_text: str | None = None
    extractor_name: str | None = None
    extractor_version: str | None = None
    confidence: float | None = None
    transformation_history: list[dict[str, Any]] = dataclass_field(default_factory=list)


@dataclass
class EvidenceGraph:
    nodes: list[EvidenceNode] = dataclass_field(default_factory=list)
    edges: list[dict[str, Any]] = dataclass_field(default_factory=list)
    supporting_evidence: dict[str, list[str]] = dataclass_field(default_factory=dict)
    contradictory_evidence: dict[str, list[str]] = dataclass_field(default_factory=dict)
    math_valid: bool = True
    evidence_grounded: bool = False

    def add(self, node: EvidenceNode) -> None:
        index = len(self.nodes)
        self.nodes.append(node)
        self.supporting_evidence.setdefault(node.field, []).append(str(index))

    def compare(self) -> "EvidenceGraph":
        by_field: dict[str, list[tuple[int, Any]]] = {}
        for index, node in enumerate(self.nodes):
            by_field.setdefault(node.field, []).append((index, node.value))
        for field_name, values in by_field.items():
            distinct = {str(value) for _, value in values}
            if len(distinct) > 1:
                self.contradictory_evidence[field_name] = [str(index) for index, _ in values]
        return self

    def to_dict(self) -> dict[str, Any]:
        return {
            "nodes": [asdict(node) for node in self.nodes],
            "edges": list(self.edges),
            "supporting_evidence": self.supporting_evidence,
            "contradictory_evidence": self.contradictory_evidence,
            "math_valid": self.math_valid,
            "evidence_grounded": self.evidence_grounded,
        }


_FIELDS = ("invoice_number", "subtotal", "tax_total", "grand_total", "supplier_iban", "supplier_vat", "line_items")


def build_evidence_graph(source: Any, representations: Iterable[Mapping[str, Any]] | None = None, *, source_name: str = "primary") -> EvidenceGraph:
    """Build a graph from one invoice plus optional representation snapshots."""
    graph = EvidenceGraph()
    sources = [(source_name, source)] + [(f"representation_{i}", value) for i, value in enumerate(representations or [], 1)]
    for name, value in sources:
        invoice = normalize_invoice(value)
        evidence = invoice.field_evidence or {}
        for field_name in _FIELDS:
            field_value = getattr(invoice, field_name, None)
            if field_value in (None, ""):
                continue
            metadata = evidence.get(field_name, {}) if isinstance(evidence, Mapping) else {}
            graph.add(EvidenceNode(
                field=field_name,
                value=str(field_value),
                source=name,
                file_hash=metadata.get("file_hash"),
                page=metadata.get("page") or metadata.get("PageNumber"),
                bounding_box=metadata.get("bounding_box") or metadata.get("Geometry"),
                source_text=metadata.get("source_text") or metadata.get("text"),
                extractor_name=metadata.get("extractor") or metadata.get("extractor_name"),
                extractor_version=metadata.get("extractor_version"),
                confidence=metadata.get("confidence") or metadata.get("Confidence"),
                transformation_history=list(metadata.get("transformation_history", [])),
            ))
    graph.compare()
    from . import verify
    reports = [verify(value) for _, value in sources]
    graph.math_valid = all(report.verdict == "PASS" for report in reports)
    graph.evidence_grounded = bool(graph.nodes) and not bool(graph.contradictory_evidence)
    return graph


def reconcile_extractors(
    extract_a: Mapping[str, Any],
    extract_b: Mapping[str, Any],
    *,
    name_a: str = "extractor_a",
    name_b: str = "extractor_b",
) -> dict[str, Any]:
    """Compare two independent extractions with arithmetic as referee.

    Agreement is useful evidence, not proof of ground truth. The returned
    warning is intentionally explicit so callers cannot mistake consensus for
    a source-of-truth guarantee.
    """
    from . import verify

    left = normalize_invoice(dict(extract_a))
    right = normalize_invoice(dict(extract_b))
    disagreements: list[dict[str, Any]] = []
    for field_name in _FIELDS:
        left_value = getattr(left, field_name, None)
        right_value = getattr(right, field_name, None)
        if str(left_value) != str(right_value):
            disagreements.append({"field": field_name, "a": left_value, "b": right_value})
    left_report = verify(dict(extract_a))
    right_report = verify(dict(extract_b))
    graph = build_evidence_graph(extract_a, [extract_b], source_name=name_a)
    return {
        "agreement": not disagreements,
        "disagreements": disagreements,
        "candidates": {name_a: left.to_dict(), name_b: right.to_dict()},
        "math_valid": {name_a: left_report.verdict == "PASS", name_b: right_report.verdict == "PASS"},
        "evidence_grounded": graph.to_dict()["evidence_grounded"],
        "recommended_candidate": name_a if left_report.verdict == "PASS" and right_report.verdict != "PASS" else name_b if right_report.verdict == "PASS" and left_report.verdict != "PASS" else None,
        "warning": "Arithmetic agreement alone does not prove ground-truth accuracy.",
        "graph": graph.to_dict(),
    }


__all__ = ["EvidenceNode", "EvidenceGraph", "build_evidence_graph", "reconcile_extractors"]
