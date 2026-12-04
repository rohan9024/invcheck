"""Provider-neutral adapters. SDKs remain optional: callers pass exported dicts."""
from typing import Any, Dict
from .normalizer import normalize_invoice, from_aws_textract, from_azure_doc_ai, from_xml_invoice

def from_docling(payload: Dict[str, Any]):
    return normalize_invoice(payload.get("invoice", payload.get("data", payload)))

def from_markitdown(payload: Any):
    if isinstance(payload, str):
        text = payload.strip()
        try:
            return normalize_invoice(text)
        except Exception:
            # MarkItDown commonly returns Markdown rather than JSON. Preserve
            # the zero-dependency contract with a conservative table mapper.
            rows = []
            for line in text.splitlines():
                if "|" in line and "---" not in line:
                    cells = [c.strip() for c in line.strip("|").split("|")]
                    if len(cells) >= 4 and cells[0].lower() not in {"item", "description", "product"}:
                        rows.append({"description": cells[0], "quantity": cells[1], "unit_price": cells[2], "line_total": cells[3]})
            return normalize_invoice({"line_items": rows})
    return normalize_invoice(payload)

def from_textract(payload: Dict[str, Any]):
    return from_aws_textract(payload)

def from_azure(payload: Dict[str, Any]):
    return from_azure_doc_ai(payload)

def from_google_docai(payload: Dict[str, Any]):
    """Normalize Document AI's entities/pages without importing google-cloud."""
    entities = payload.get("entities", [])
    flat = {str(e.get("type", "")): e.get("mentionText", e.get("normalizedValue", "")) for e in entities if isinstance(e, dict)}
    items = []
    for e in entities:
        props = e.get("properties", []) if isinstance(e, dict) else []
        if props:
            items.append({str(p.get("type", "")): p.get("mentionText", "") for p in props if isinstance(p, dict)})
    flat["line_items"] = items
    return normalize_invoice(flat)

def from_llm(payload: Any):
    return normalize_invoice(payload)

def normalize_document(payload: Any, profile: str = "invoice"):
    invoice = normalize_invoice(payload)
    invoice.compliance_profile = profile
    return invoice
