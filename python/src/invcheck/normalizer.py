"""Universal smart ingestion engine supporting AWS Textract, Azure Doc AI, LLMs, and XML."""

import json
import re
import xml.etree.ElementTree as ET
import copy
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

from invcheck.types import CanonicalInvoice, LineItem

ALIASES = {
    "invoice_number": ["invoice_number", "invoice_id", "number", "inv_no", "inv_num", "bill_no", "facture_no", "document_id"],
    "invoice_date": ["invoice_date", "inv_date", "bill_date", "issue_date", "date"],
    "due_date": ["due_date", "payment_due_date", "payment_date", "payable_by"],
    "currency": ["currency", "curr", "currency_code", "doc_currency"],
    "supplier_name": ["supplier_name", "vendor_name", "seller_name", "biller", "company_name", "vendor", "supplier", "seller"],
    "supplier_vat": ["supplier_vat", "vendor_vat", "vat_number", "tax_id", "gstin", "vat_id"],
    "supplier_iban": ["supplier_iban", "iban", "bank_account", "account_number"],
    "customer_name": ["customer_name", "buyer_name", "client_name", "bill_to_name", "customer", "client", "buyer"],
    "customer_vat": ["customer_vat", "buyer_vat", "client_vat", "customer_tax_id"],
    "subtotal": ["subtotal", "sub_total", "net_amount", "net_total", "taxable_amount", "base_amount"],
    "tax_total": ["tax_total", "tax", "tax_amount", "vat", "vat_amount", "total_tax", "vat_total", "taxes"],
    "discount_total": ["discount_total", "discount", "rebate", "allowance"],
    "shipping_amount": ["shipping_amount", "shipping", "freight", "delivery_fee"],
    "grand_total": ["grand_total", "total", "total_amount", "gross_amount", "invoice_total", "amount_due_total"],
    "amount_paid": ["amount_paid", "paid_amount", "deposit"],
    "amount_due": ["amount_due", "balance_due", "net_payable", "due_amount"],
    "withholding_tax": ["withholding_tax", "retention_amount", "retention", "withheld_tax"],
    "line_items": ["line_items", "items", "lines", "invoice_items", "products"]
}


def clean_decimal(val: Any, default: str = "0.0") -> Decimal:
    """Robust string to Decimal converter handling currency symbols, spaces, and EU commas."""
    if val is None:
        return Decimal(default)
    if isinstance(val, (int, float)):
        return Decimal(str(val))
    if isinstance(val, Decimal):
        return val

    s = str(val).strip()
    if not s:
        return Decimal(default)

    # Strip currency signs & non-numeric noise
    s = re.sub(r"[^\d,\.\-]", "", s)
    if not s or s == "-":
        return Decimal(default)

    if "," in s and "." in s:
        if s.rfind(",") > s.rfind("."):  # German/EU format: 1.250,50
            s = s.replace(".", "").replace(",", ".")
        else:  # US/UK format: 1,250.50
            s = s.replace(",", "")
    elif "," in s and "." not in s:
        parts = s.split(",")
        if len(parts) == 2 and len(parts[1]) in (2, 3):
            s = s.replace(",", ".")
        else:
            s = s.replace(",", "")

    try:
        return Decimal(s)
    except InvalidOperation:
        return Decimal(default)


def _find_key(data: Dict[str, Any], candidates: List[str]) -> Optional[str]:
    for c in candidates:
        if c in data:
            return c
    clean_map = {re.sub(r"[\s\-_]+", "", k.lower()): k for k in data.keys()}
    for c in candidates:
        norm = re.sub(r"[\s\-_]+", "", c.lower())
        if norm in clean_map:
            return clean_map[norm]
    return None


def from_aws_textract(expense_json: Dict[str, Any]) -> CanonicalInvoice:
    """Zero-code adapter for AWS Textract AnalyzeExpense JSON output."""
    inv = CanonicalInvoice()
    docs = expense_json.get("ExpenseDocuments", [])
    if not docs:
        return inv
    doc = docs[0]

    for field in doc.get("SummaryFields", []):
        type_name = field.get("Type", {}).get("Text", "").upper()
        val_str = field.get("ValueDetection", {}).get("Text", "")
        evidence = field.get("ValueDetection", {})
        evidence_value = {key: evidence[key] for key in ("Confidence", "Geometry", "PageNumber") if key in evidence}
        if "INVOICE_RECEIPT_ID" in type_name or "INVOICE_NUMBER" in type_name:
            inv.invoice_number = val_str
        elif "INVOICE_RECEIPT_DATE" in type_name:
            inv.invoice_date = val_str
        elif "DUE_DATE" in type_name:
            inv.due_date = val_str
        elif "VENDOR_NAME" in type_name:
            inv.supplier_name = val_str
        elif "SUBTOTAL" in type_name:
            inv.subtotal = clean_decimal(val_str)
        elif "TAX" in type_name:
            inv.tax_total = clean_decimal(val_str)
        elif "TOTAL" in type_name and "SUBTOTAL" not in type_name:
            inv.grand_total = clean_decimal(val_str)
        if evidence_value:
            inv.field_evidence[type_name.casefold()] = {"text": val_str, **evidence_value, "extractor": "aws_textract"}

    for group in doc.get("LineItemGroups", []):
        for line in group.get("LineItems", []):
            item = LineItem()
            for expense_field in line.get("LineItemExpenseFields", []):
                ftype = expense_field.get("Type", {}).get("Text", "").upper()
                fval = expense_field.get("ValueDetection", {}).get("Text", "")
                if "ITEM" in ftype or "DESCRIPTION" in ftype:
                    item.description = fval
                elif "QUANTITY" in ftype:
                    item.quantity = clean_decimal(fval, default="1.0")
                elif "UNIT_PRICE" in ftype or "PRICE" in ftype:
                    item.unit_price = clean_decimal(fval)
                elif "EXPENSE_ROW" in ftype or "TOTAL" in ftype:
                    item.line_total = clean_decimal(fval)
            if item.line_total == Decimal("0.0") and item.quantity and item.unit_price:
                item.line_total = item.quantity * item.unit_price
            inv.line_items.append(item)

    inv.raw_payload = expense_json
    return inv


def from_azure_doc_ai(azure_json: Dict[str, Any]) -> CanonicalInvoice:
    """Zero-code adapter for Azure Document Intelligence / Form Recognizer Invoice model."""
    inv = CanonicalInvoice()
    documents = azure_json.get("documents", [])
    fields = documents[0].get("fields", {}) if documents else azure_json.get("fields", {})

    def get_val(key: str) -> Any:
        f = fields.get(key, {})
        return f.get("value") or f.get("content")

    for evidence_name, evidence_field in fields.items():
        if isinstance(evidence_field, dict) and any(key in evidence_field for key in ("confidence", "boundingBox", "spans", "content")):
            inv.field_evidence[evidence_name] = {key: evidence_field[key] for key in ("confidence", "boundingBox", "spans", "content") if key in evidence_field} | {"extractor": "azure_document_intelligence"}

    inv.invoice_number = str(get_val("InvoiceId") or "") or None
    inv.invoice_date = str(get_val("InvoiceDate") or "") or None
    inv.due_date = str(get_val("DueDate") or "") or None
    inv.supplier_name = str(get_val("VendorName") or "") or None
    inv.supplier_vat = str(get_val("VendorTaxId") or "") or None
    inv.customer_name = str(get_val("CustomerName") or "") or None
    inv.subtotal = clean_decimal(get_val("SubTotal"))
    inv.tax_total = clean_decimal(get_val("TotalTax"))
    inv.grand_total = clean_decimal(get_val("InvoiceTotal"))

    raw_items = fields.get("Items", {}).get("value", [])
    for itm in raw_items:
        itm_f = itm.get("value", {}) if isinstance(itm, dict) else {}
        desc = itm_f.get("Description", {}).get("content", "Line Item")
        qty = clean_decimal(itm_f.get("Quantity", {}).get("content", "1.0"), default="1.0")
        price = clean_decimal(itm_f.get("UnitPrice", {}).get("content", "0.0"))
        total = clean_decimal(itm_f.get("Amount", {}).get("content", "0.0"))
        if total == Decimal("0.0"):
            total = qty * price
        inv.line_items.append(LineItem(description=desc, quantity=qty, unit_price=price, line_total=total))

    inv.raw_payload = azure_json
    return inv


def from_xml_invoice(xml_str: str) -> CanonicalInvoice:
    """Zero-dependency parser for European Factur-X, ZUGFeRD, and Peppol UBL XML invoices."""
    if len(xml_str.encode("utf-8")) > 5_000_000:
        raise ValueError("XML_SECURITY_PAYLOAD_TOO_LARGE")
    if re.search(r"<!\s*(DOCTYPE|ENTITY)\b", xml_str, re.IGNORECASE):
        raise ValueError("XML_SECURITY_DTD_OR_ENTITY_REJECTED")
    if re.search(r"<!\s*\[\s*ENTITY", xml_str, re.IGNORECASE):
        raise ValueError("XML_SECURITY_ENTITY_REJECTED")
    depth = 0
    max_depth = 0
    for token_match in re.finditer(r"<\s*(/?)\s*[A-Za-z_][^>]*?>", xml_str):
        token = token_match.group(0)
        if token_match.group(1) == "/":
            depth -= 1
        elif not re.search(r"/\s*>$", token):
            depth += 1
            max_depth = max(max_depth, depth)
        if depth > 64:
            raise ValueError("XML_SECURITY_NESTING_TOO_DEEP")
    inv = CanonicalInvoice()
    try:
        root = ET.fromstring(xml_str)
    except ET.ParseError as exc:
        raise ValueError(f"XML_SYNTAX_ERROR: {exc}") from exc

    def local_name(tag: str) -> str:
        return tag.rsplit("}", 1)[-1].split(":")[-1]

    def find_text_in(parent: ET.Element, *tags: str) -> Optional[str]:
        wanted = {tag.casefold() for tag in tags}
        for elem in parent.iter():
            if local_name(elem.tag).casefold() in wanted and elem.text:
                return elem.text.strip()
        for tag in tags:
            candidate = parent.find(f".//{tag}")
            if candidate is not None and candidate.text:
                return candidate.text.strip()
        return None

    def find_text(*tags: str) -> Optional[str]:
        return find_text_in(root, *tags)

    exchanged_document = next((element for element in root.iter() if local_name(element.tag) == "ExchangedDocument"), None)
    inv.invoice_number = find_text_in(exchanged_document, "ID") if exchanged_document is not None else find_text("ID", "InvoiceNumber")
    inv.invoice_number = inv.invoice_number or find_text("ID", "InvoiceNumber")
    inv.invoice_date = find_text_in(exchanged_document, "DateTimeString", "IssueDate") if exchanged_document is not None else find_text("IssueDate", "DateTimeString")
    inv.invoice_date = inv.invoice_date or find_text("IssueDate", "DateTimeString")
    inv.due_date = find_text("DueDate")
    inv.currency = find_text("DocumentCurrencyCode", "InvoiceCurrencyCode", "CurrencyCode") or inv.currency
    inv.supplier_name = find_text("RegistrationName", "Name")
    inv.supplier_vat = find_text("CompanyID", "VATRegistration")
    inv.supplier_iban = find_text("IBANID")
    for financial_account in root.iter():
        if local_name(financial_account.tag) == "PayeeFinancialAccount":
            account_id = find_text_in(financial_account, "ID", "IBANID")
            if account_id:
                inv.supplier_iban = account_id
                break

    inv.subtotal = clean_decimal(find_text("LineExtensionAmount", "TaxBasisTotalAmount"))
    inv.tax_total = clean_decimal(find_text("TaxTotalAmount", "TaxTotal", "TaxAmount"))
    inv.grand_total = clean_decimal(find_text("GrandTotalAmount", "PayableAmount"))

    lines = [elem for elem in root.iter() if local_name(elem.tag) in {"InvoiceLine", "CreditNoteLine", "IncludedSupplyChainTradeLineItem"}]
    for line in lines:
        desc = find_text_in(line, "Name", "Item/Name", "SpecifiedTradeProduct/Name") or "Item"
        qty = clean_decimal(find_text_in(line, "InvoicedQuantity", "BilledQuantity"), default="1.0")
        price = clean_decimal(find_text_in(line, "PriceAmount", "Price/PriceAmount", "ChargeAmount"))
        total = clean_decimal(find_text_in(line, "LineExtensionAmount", "LineTotalAmount"))

        if total == Decimal("0.0") and qty and price:
            total = qty * price

        inv.line_items.append(LineItem(description=desc, quantity=qty, unit_price=price, line_total=total))

    return inv

def normalize_invoice(payload: Union[Dict[str, Any], str, Path]) -> CanonicalInvoice:
    """Universal parser that ingests Textract, Azure, raw LLM strings, XML, or standard dicts."""
    if isinstance(payload, CanonicalInvoice):
        return copy.deepcopy(payload)
    original_data: Dict[str, Any] | None = None
    if isinstance(payload, Path) or (isinstance(payload, str) and (payload.endswith(".json") or payload.endswith(".xml"))):
        p = Path(payload)
        try:
            if p.exists():
                text = p.read_text(encoding="utf-8-sig")
                if p.suffix.lower() == ".xml":
                    return from_xml_invoice(text)
                data = json.loads(text.lstrip("\ufeff"))
            else:
                data = json.loads(str(payload).lstrip("\ufeff"))
        except (OSError, ValueError):
            # A long JSON/XML string can look path-like to pathlib. Treat it
            # as content when the filesystem rejects the path probe.
            data = json.loads(str(payload).lstrip("\ufeff"))
    elif isinstance(payload, str):
        trimmed = payload.strip().lstrip("\ufeff")
        if trimmed.startswith("<"):
            return from_xml_invoice(trimmed)
        if "```" in trimmed:
            # Strip markdown code blocks from LLM responses
            match = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", trimmed)
            if match:
                trimmed = match.group(1).strip().lstrip("\ufeff")
        data = json.loads(trimmed)
    elif isinstance(payload, dict):
        data = payload
    elif hasattr(payload, "model_dump"):
        data = payload.model_dump()
    elif hasattr(payload, "dict"):
        data = payload.dict()
    else:
        raise ValueError(f"Unsupported payload type: {type(payload)}")

    if not isinstance(data, dict):
        raise ValueError("Invoice payload must be a JSON object")
    original_data = copy.deepcopy(data)

    # Transparently unwrap common extraction envelopes, while retaining every
    # outer field as provenance instead of silently discarding metadata.
    envelope_metadata: Dict[str, Any] = {}
    while True:
        envelope_key = next((key for key in ("invoice", "data", "document", "extraction", "result", "body") if isinstance(data.get(key), dict)), None)
        if envelope_key is None:
            break
        envelope_metadata.update({key: value for key, value in data.items() if key != envelope_key})
        data = data[envelope_key]

    # Check for vendor-specific schemas
    if "ExpenseDocuments" in data:
        return from_aws_textract(data)
    if "documents" in data and isinstance(data["documents"], list) and "fields" in data["documents"][0]:
        return from_azure_doc_ai(data)

    # Standard fuzzy normalization
    inv = CanonicalInvoice(raw_payload=original_data)
    for canonical, candidate_names in ALIASES.items():
        found = _find_key(data, candidate_names)
        if found is not None:
            setattr(inv, canonical, data[found])
            inv.provided_fields.add(canonical)

    raw_items = inv.line_items if isinstance(inv.line_items, list) else []
    normalized_items: List[LineItem] = []
    for item in raw_items:
        if isinstance(item, dict):
            d_key = _find_key(item, ["description", "desc", "name", "item"])
            q_key = _find_key(item, ["quantity", "qty", "count"])
            p_key = _find_key(item, ["unit_price", "price", "rate"])
            t_key = _find_key(item, ["line_total", "total", "amount", "total_price"])
            disc_key = _find_key(item, ["discount"])

            desc = str(item[d_key]) if d_key else "Item"
            qty = clean_decimal(item.get(q_key), default="1.0") if q_key else Decimal("1.0")
            price = clean_decimal(item.get(p_key), default="0.0") if p_key else Decimal("0.0")
            disc = clean_decimal(item.get(disc_key), default="0.0") if disc_key else Decimal("0.0")
            total = clean_decimal(item.get(t_key), default="0.0") if t_key else (qty * price - disc)
            normalized_items.append(LineItem(description=desc, quantity=qty, unit_price=price, line_total=total, discount=disc))
        elif isinstance(item, LineItem):
            normalized_items.append(item)

    inv.line_items = normalized_items
    raw_taxes = _find_key(data, ["tax_brackets", "tax_breakdown", "tax_details", "taxes"])
    if raw_taxes and isinstance(data.get(raw_taxes), list):
        for bracket in data[raw_taxes]:
            if not isinstance(bracket, dict):
                continue
            rate_key = _find_key(bracket, ["rate", "tax_rate", "percentage", "vat_rate"])
            basis_key = _find_key(bracket, ["basis", "taxable_amount", "base", "net_amount"])
            amount_key = _find_key(bracket, ["amount", "tax_amount", "vat_amount"])
            rate = clean_decimal(bracket.get(rate_key), default="0") if rate_key else Decimal("0")
            basis = clean_decimal(bracket.get(basis_key), default="0") if basis_key else Decimal("0")
            amount = clean_decimal(bracket.get(amount_key), default=str(_round_tax(basis * rate / Decimal("100")))) if amount_key else _round_tax(basis * rate / Decimal("100"))
            inv.tax_brackets.append({"rate": rate, "basis": basis, "amount": amount})
    for numeric_field in ["subtotal", "tax_total", "shipping_amount", "discount_total", "grand_total", "amount_paid", "withholding_tax", "retention_amount"]:
        setattr(inv, numeric_field, clean_decimal(getattr(inv, numeric_field, "0.0")))

    if inv.amount_due is not None:
        inv.amount_due = clean_decimal(inv.amount_due)

    if isinstance(data.get("tax_inclusive"), bool):
        inv.tax_inclusive = data["tax_inclusive"]
    elif str(data.get("tax_inclusive", "")).lower() in {"true", "false"}:
        inv.tax_inclusive = str(data["tax_inclusive"]).lower() == "true"
    provenance = dict(data.get("provenance", {})) if isinstance(data.get("provenance", {}), dict) else {}
    outer_provenance = envelope_metadata.get("provenance")
    if isinstance(outer_provenance, dict):
        provenance = {**outer_provenance, **provenance}
    if envelope_metadata:
        provenance["wrapper_metadata"] = {key: value for key, value in envelope_metadata.items() if key != "provenance"}
    inv.provenance = provenance
    supplied_evidence = data.get("field_evidence")
    if isinstance(supplied_evidence, dict):
        inv.field_evidence = copy.deepcopy(supplied_evidence)

    return inv


def _round_tax(value: Decimal) -> Decimal:
    return value.quantize(Decimal("0.01"))
