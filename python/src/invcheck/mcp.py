"""Minimal MCP stdio server with no runtime dependencies."""
import json
import sys
from typing import Any, Dict
from .repair import repair_invoice

MCP_TOOLS = [
    {"name": "invcheck_verify", "description": "Verify invoice arithmetic and compliance.", "annotations": {"readOnlyHint": True, "idempotentHint": True}, "inputSchema": {"type": "object", "properties": {"invoice_json": {"type": "object"}, "mode": {"enum": ["strict", "normalize", "repair"]}}, "required": ["invoice_json"]}},
    {"name": "invcheck_repair", "description": "Suggest safe RFC-6902 invoice patches.", "annotations": {"readOnlyHint": False}, "inputSchema": {"type": "object", "properties": {"invoice_json": {"type": "object"}, "mode": {"enum": ["suggest", "apply"]}}, "required": ["invoice_json"]}},
    {"name": "invcheck_match_documents", "description": "Stateless invoice, PO, and goods receipt matching.", "annotations": {"readOnlyHint": True}, "inputSchema": {"type": "object", "properties": {"invoice": {"type": "object"}, "purchase_order": {"type": "object"}, "goods_receipt": {"type": "object"}}, "required": ["invoice", "purchase_order"]}},
    {"name": "invcheck_verify_qr", "description": "Cross-check EPC or Swiss payment QR data.", "annotations": {"readOnlyHint": True}, "inputSchema": {"type": "object", "properties": {"payload": {"type": "string"}, "invoice_json": {"type": "object"}}, "required": ["payload", "invoice_json"]}},
    {"name": "invcheck_check_tax_id", "description": "Offline-first identifier format/checksum status.", "annotations": {"readOnlyHint": True}, "inputSchema": {"type": "object", "properties": {"value": {"type": "string"}, "kind": {"type": "string"}}, "required": ["value"]}},
    {"name": "invcheck_feedback", "description": "Build surgical LLM retry feedback from an invoice result.", "annotations": {"readOnlyHint": True}, "inputSchema": {"type": "object", "properties": {"invoice_json": {"type": "object"}}, "required": ["invoice_json"]}},
    {"name": "invcheck_check_file", "description": "Auto-detect and verify JSON/XML/PDF/CSV/XLSX input.", "annotations": {"readOnlyHint": True, "idempotentHint": True}, "inputSchema": {"type": "object", "properties": {"source": {}, "pack": {"type": "string"}, "mode": {"enum": ["strict", "normalize", "repair"]}}, "required": ["source"]}},
    {"name": "invcheck_validate_einvoice", "description": "Run pure-code EN 16931 pre-flight rules.", "annotations": {"readOnlyHint": True, "idempotentHint": True}, "inputSchema": {"type": "object", "properties": {"invoice_json": {"type": "object"}, "pack": {"type": "string"}}, "required": ["invoice_json"]}},
    {"name": "invcheck_audit_hybrid_pdf", "description": "Cross-audit embedded legal XML against visual extraction.", "annotations": {"readOnlyHint": True, "idempotentHint": True}, "inputSchema": {"type": "object", "properties": {"pdf": {"type": "string"}, "visual_invoice": {"type": "object"}}, "required": ["pdf"]}},
    {"name": "invcheck_match", "description": "Deterministic invoice/PO/GRN reconciliation.", "annotations": {"readOnlyHint": True, "idempotentHint": True}, "inputSchema": {"type": "object", "properties": {"invoice": {"type": "object"}, "purchase_order": {"type": "object"}, "goods_receipt": {"type": "object"}}, "required": ["invoice", "purchase_order"]}},
    {"name": "invcheck_check_id", "description": "Offline identifier format and checksum check.", "annotations": {"readOnlyHint": True, "idempotentHint": True}, "inputSchema": {"type": "object", "properties": {"value": {"type": "string"}, "kind": {"type": "string"}}, "required": ["value"]}},
    {"name": "invcheck_score", "description": "Return an offline invcheck score and money-at-risk summary.", "annotations": {"readOnlyHint": True, "idempotentHint": True}, "inputSchema": {"type": "object", "properties": {"invoice_json": {"type": "object"}}, "required": ["invoice_json"]}},
    {"name": "invcheck_evidence_graph", "description": "Build an explainable evidence graph for an invoice.", "annotations": {"readOnlyHint": True, "idempotentHint": True}, "inputSchema": {"type": "object", "properties": {"invoice_json": {"type": "object"}, "representations": {"type": "array"}}, "required": ["invoice_json"]}},
    {"name": "invcheck_validate_compliance", "description": "Run a version-pinned preflight or explicitly configured official bridge.", "annotations": {"readOnlyHint": True, "idempotentHint": True}, "inputSchema": {"type": "object", "properties": {"invoice_json": {"type": "object"}, "standard": {"type": "string"}, "validator": {"type": "string"}}, "required": ["invoice_json"]}},
]

def handle_mcp_call(name: str, args: Dict[str, Any]) -> Any:
    from . import verify
    from .reconciliation import match_documents, verify_qr_payload
    from .identifiers import check_tax_id
    from .ingestion import check_file
    from .en16931 import validate_einvoice
    payload = args.get("invoice_json", {})
    if name == "invcheck_verify": return verify(payload, mode=args.get("mode", "strict")).to_dict()
    if name == "invcheck_repair": return repair_invoice(payload, mode=args.get("mode", "suggest"))
    if name == "invcheck_match_documents": return match_documents(args.get("invoice", {}), args.get("purchase_order", {}), args.get("goods_receipt"))
    if name == "invcheck_verify_qr": return verify_qr_payload(args.get("payload", ""), payload)
    if name == "invcheck_check_tax_id": return check_tax_id(args.get("value"), args.get("kind", "vat"))
    if name == "invcheck_feedback": return {"feedback": verify(payload).to_llm_feedback()}
    if name == "invcheck_check_file":
        source = args.get("source", "")
        if isinstance(source, str) and source.startswith("{"):
            source = json.loads(source)
        return check_file(source, pack=args.get("pack"), mode=args.get("mode", "strict")).to_dict()
    if name == "invcheck_validate_einvoice": return validate_einvoice(payload, pack=args.get("pack", "en16931"))
    if name == "invcheck_match": return match_documents(args.get("invoice", {}), args.get("purchase_order", {}), args.get("goods_receipt"))
    if name == "invcheck_check_id": return check_tax_id(args.get("value"), args.get("kind", "vat"))
    if name == "invcheck_score":
        reports = [verify(item) for item in (payload if isinstance(payload, list) else [payload])]
        return {"cases": len(reports), "average_invcheck_score": sum(item.invcheck_score for item in reports) / max(1, len(reports)), "money_at_risk": {currency: amount for report in reports for currency, amount in report.money_at_risk.items()}, "verdicts": {verdict: sum(item.verdict == verdict for item in reports) for verdict in ("PASS", "FAIL", "INDETERMINATE")}}
    if name == "invcheck_evidence_graph":
        from .evidence_graph import build_evidence_graph
        return build_evidence_graph(payload, args.get("representations", [])).to_dict()
    if name == "invcheck_validate_compliance":
        from .packs import validate_compliance
        return validate_compliance(payload, standard=args.get("standard"), validator=args.get("validator", "auto"))
    if name == "invcheck_audit_hybrid_pdf":
        from .hybrid import verify_hybrid_pdf
        return verify_hybrid_pdf(args.get("pdf"), args.get("visual_invoice"))
    raise ValueError(f"Unknown MCP tool: {name}")

def serve_stdio() -> None:
    for line in sys.stdin:
        try:
            if len(line.encode("utf-8")) > 1_000_000: raise ValueError("MCP payload exceeds 1 MB safety limit")
            req = json.loads(line)
            result: Any = {}
            method = req.get("method")
            if method == "initialize": result = {"protocolVersion": "2025-06-18", "capabilities": {"tools": {}}, "serverInfo": {"name": "invcheck", "version": "3.0.0"}}
            elif method == "tools/list": result = {"tools": MCP_TOOLS}
            elif method == "tools/call": result = handle_mcp_call(req["params"]["name"], req["params"].get("arguments", {}))
            else: result = {}
            print(json.dumps({"jsonrpc": "2.0", "id": req.get("id"), "result": result}, default=str), flush=True)
        except Exception as exc:
            print(json.dumps({"jsonrpc": "2.0", "id": None, "error": {"code": -32603, "message": str(exc)}}), flush=True)


def main() -> None:
    if "--help" in sys.argv:
        print("usage: invcheck-mcp [--help]\n\nStart the invcheck MCP server over JSON-RPC stdio.")
        return
    serve_stdio()


if __name__ == "__main__":
    main()
