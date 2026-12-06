"""Provider-neutral adapters. SDKs remain optional: callers pass exported dicts."""
from typing import Any, Callable, Dict
from .normalizer import normalize_invoice, from_aws_textract, from_azure_doc_ai, from_xml_invoice

_EXTRACTOR_ADAPTERS: Dict[str, Callable[[Any], Any]] = {}


def register_extractor_adapter(name: str, adapter_fn: Callable[[Any], Any]) -> Callable[[Any], Any]:
    if not name or not callable(adapter_fn):
        raise ValueError("adapter name and callable are required")
    _EXTRACTOR_ADAPTERS[name.casefold()] = adapter_fn
    return adapter_fn


def from_extractor(name: str, payload: Any):
    try:
        adapter = _EXTRACTOR_ADAPTERS[name.casefold()]
    except KeyError as exc:
        raise ValueError(f"Unknown extractor adapter: {name}") from exc
    return adapter(payload)


def _with_provenance(invoice: Any, payload: Any):
    if isinstance(payload, dict) and isinstance(payload.get("provenance"), dict):
        invoice.provenance = dict(payload["provenance"])
    return invoice

def from_docling(payload: Dict[str, Any]):
    return _with_provenance(normalize_invoice(payload.get("invoice", payload.get("data", payload))), payload)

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
            return _with_provenance(normalize_invoice({"line_items": rows}), payload)
    return _with_provenance(normalize_invoice(payload), payload if isinstance(payload, dict) else {})

def from_textract(payload: Dict[str, Any]):
    return _with_provenance(from_aws_textract(payload), payload)

def from_azure(payload: Dict[str, Any]):
    return _with_provenance(from_azure_doc_ai(payload), payload)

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
    return _with_provenance(normalize_invoice(flat), payload)


def from_reducto(payload: Dict[str, Any]):
    """Normalize Reducto's document/blocks JSON without importing its SDK."""
    root = payload.get("result", payload.get("document", payload))
    if isinstance(root, dict) and "invoice" in root:
        root = root["invoice"]
    return _with_provenance(normalize_invoice(root), payload)


def from_veryfi(payload: Dict[str, Any]):
    """Normalize Veryfi's exported invoice JSON."""
    return _with_provenance(normalize_invoice(payload), payload)


def from_mistral_ocr(payload: Dict[str, Any] | str):
    """Normalize Mistral OCR markdown/JSON output through the safe mapper."""
    return _with_provenance(normalize_invoice(payload), payload if isinstance(payload, dict) else {})

def from_llm(payload: Any):
    return normalize_invoice(payload)

def normalize_document(payload: Any, profile: str = "invoice"):
    invoice = normalize_invoice(payload)
    invoice.compliance_profile = profile
    return invoice


register_extractor_adapter("docling", from_docling)
register_extractor_adapter("markitdown", from_markitdown)
register_extractor_adapter("textract", from_textract)
register_extractor_adapter("azure", from_azure)
register_extractor_adapter("google_docai", from_google_docai)
register_extractor_adapter("reducto", from_reducto)
register_extractor_adapter("veryfi", from_veryfi)
register_extractor_adapter("mistral_ocr", from_mistral_ocr)
