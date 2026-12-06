"""Hybrid legal XML versus visual/OCR PDF fraud cross-audit."""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path
from typing import Any, Callable

from .en16931 import validate_einvoice
from .ingestion import _extract_pdf_xml, _read_source
from .normalizer import from_xml_invoice, normalize_invoice


def verify_hybrid_pdf(pdf_source: Any, visual_invoice: Any = None, extractor: Callable[[bytes], Any] | None = None) -> dict[str, Any]:
    data, _ = _read_source(pdf_source)
    xml = _extract_pdf_xml(data)
    if not xml:
        if extractor is None:
            return {"is_valid": False, "embedded_xml_found": False, "issues": [{"code": "PDF_EMBEDDED_XML_NOT_FOUND"}], "official_validator_invoked": False}
        visual_invoice = extractor(data)
        return {"is_valid": False, "embedded_xml_found": False, "visual_invoice": visual_invoice, "issues": [{"code": "PDF_EMBEDDED_XML_NOT_FOUND"}], "official_validator_invoked": False}
    embedded = from_xml_invoice(xml)
    compliance = validate_einvoice(embedded, pack="en16931")
    discrepancies: list[dict[str, Any]] = list(compliance["findings"])
    if visual_invoice is not None:
        visual = normalize_invoice(visual_invoice)
        checks = (("invoice_number", embedded.invoice_number, visual.invoice_number), ("supplier_iban", embedded.supplier_iban, visual.supplier_iban), ("grand_total", embedded.grand_total, visual.grand_total), ("tax_total", embedded.tax_total, visual.tax_total), ("subtotal", embedded.subtotal, visual.subtotal))
        for field, legal, extracted in checks:
            if legal not in (None, "") and extracted not in (None, "") and (str(legal).replace(" ", "").casefold() != str(extracted).replace(" ", "").casefold() if field in {"invoice_number", "supplier_iban"} else abs(Decimal(str(legal)) - Decimal(str(extracted))) > Decimal("0.02")):
                discrepancies.append({"code": "HYBRID_" + field.upper() + "_MISMATCH", "field": field, "embedded": str(legal), "visual": str(extracted)})
        if len(embedded.line_items) != len(visual.line_items):
            discrepancies.append({"code": "HYBRID_LINE_COUNT_MISMATCH", "embedded": len(embedded.line_items), "visual": len(visual.line_items)})
        else:
            for idx, (legal_line, visual_line) in enumerate(zip(embedded.line_items, visual.line_items)):
                if abs(legal_line.line_total - visual_line.line_total) > Decimal("0.02"):
                    discrepancies.append({"code": "HYBRID_LINE_TOTAL_MISMATCH", "field": f"line_items[{idx}].line_total", "embedded": str(legal_line.line_total), "visual": str(visual_line.line_total)})
    return {"is_valid": not discrepancies, "embedded_xml_found": True, "embedded_invoice": embedded.to_dict(), "visual_invoice": normalize_invoice(visual_invoice).to_dict() if visual_invoice is not None else None, "issues": discrepancies, "official_validator_invoked": False}


__all__ = ["verify_hybrid_pdf"]
