"""Composable pipeline shape; redact0/sheet-unmess stay optional integrations."""
from invcheck import verify

def pipeline(redacted_text: str, extracted_invoice: dict, ledger_rows: list[dict]) -> dict:
    del redacted_text, ledger_rows
    result = verify(extracted_invoice)
    return {"verified": result.is_valid, "audit_receipt": result.audit_receipt, "feedback": result.to_llm_feedback()}
