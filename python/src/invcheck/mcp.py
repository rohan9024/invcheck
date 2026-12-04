"""Minimal MCP stdio server with no runtime dependencies."""
import json
import sys
from typing import Any, Dict
from .repair import repair_invoice

MCP_TOOLS = [
    {"name": "invcheck_verify", "description": "Verify invoice arithmetic and compliance.", "inputSchema": {"type": "object", "properties": {"invoice_json": {"type": "object"}}, "required": ["invoice_json"]}},
    {"name": "invcheck_repair", "description": "Suggest safe RFC-6902 invoice patches.", "annotations": {"readOnlyHint": False}, "inputSchema": {"type": "object", "properties": {"invoice_json": {"type": "object"}, "mode": {"enum": ["suggest", "apply"]}}, "required": ["invoice_json"]}},
    {"name": "invcheck_match_documents", "description": "Stateless invoice, PO, and goods receipt matching.", "annotations": {"readOnlyHint": True}, "inputSchema": {"type": "object", "properties": {"invoice": {"type": "object"}, "purchase_order": {"type": "object"}, "goods_receipt": {"type": "object"}}, "required": ["invoice", "purchase_order"]}},
    {"name": "invcheck_verify_qr", "description": "Cross-check EPC or Swiss payment QR data.", "annotations": {"readOnlyHint": True}, "inputSchema": {"type": "object", "properties": {"payload": {"type": "string"}, "invoice_json": {"type": "object"}}, "required": ["payload", "invoice_json"]}},
    {"name": "invcheck_check_tax_id", "description": "Offline-first identifier format/checksum status.", "annotations": {"readOnlyHint": True}, "inputSchema": {"type": "object", "properties": {"value": {"type": "string"}, "kind": {"type": "string"}}, "required": ["value"]}},
    {"name": "invcheck_feedback", "description": "Build surgical LLM retry feedback from an invoice result.", "annotations": {"readOnlyHint": True}, "inputSchema": {"type": "object", "properties": {"invoice_json": {"type": "object"}}, "required": ["invoice_json"]}},
]

def handle_mcp_call(name: str, args: Dict[str, Any]) -> Any:
    from . import verify
    from .reconciliation import match_documents, verify_qr_payload
    from .identifiers import check_tax_id
    payload = args.get("invoice_json", {})
    if name == "invcheck_verify": return verify(payload).to_dict()
    if name == "invcheck_repair": return repair_invoice(payload, mode=args.get("mode", "suggest"))
    if name == "invcheck_match_documents": return match_documents(args.get("invoice", {}), args.get("purchase_order", {}), args.get("goods_receipt"))
    if name == "invcheck_verify_qr": return verify_qr_payload(args.get("payload", ""), payload)
    if name == "invcheck_check_tax_id": return check_tax_id(args.get("value"), args.get("kind", "vat"))
    if name == "invcheck_feedback": return {"feedback": verify(payload).to_llm_feedback()}
    raise ValueError(f"Unknown MCP tool: {name}")

def serve_stdio() -> None:
    for line in sys.stdin:
        try:
            if len(line.encode("utf-8")) > 1_000_000: raise ValueError("MCP payload exceeds 1 MB safety limit")
            req = json.loads(line)
            method = req.get("method")
            if method == "initialize": result = {"protocolVersion": "2025-06-18", "capabilities": {"tools": {}}, "serverInfo": {"name": "invcheck", "version": "1.3.0"}}
            elif method == "tools/list": result = {"tools": MCP_TOOLS}
            elif method == "tools/call": result = handle_mcp_call(req["params"]["name"], req["params"].get("arguments", {}))
            else: result = {}
            print(json.dumps({"jsonrpc": "2.0", "id": req.get("id"), "result": result}, default=str), flush=True)
        except Exception as exc:
            print(json.dumps({"jsonrpc": "2.0", "id": None, "error": {"code": -32603, "message": str(exc)}}), flush=True)
