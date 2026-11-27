"""Minimal MCP stdio server with no runtime dependencies."""
import json
import sys
from typing import Any, Dict
from .repair import repair_invoice

MCP_TOOLS = [
    {"name": "invcheck_verify", "description": "Verify invoice arithmetic and compliance.", "inputSchema": {"type": "object", "properties": {"invoice_json": {"type": "object"}}, "required": ["invoice_json"]}},
    {"name": "invcheck_repair", "description": "Suggest safe RFC-6902 invoice patches.", "inputSchema": {"type": "object", "properties": {"invoice_json": {"type": "object"}, "mode": {"enum": ["suggest", "apply"]}}, "required": ["invoice_json"]}},
]

def handle_mcp_call(name: str, args: Dict[str, Any]) -> Any:
    from . import verify
    payload = args.get("invoice_json", {})
    if name == "invcheck_verify": return verify(payload).to_dict()
    if name == "invcheck_repair": return repair_invoice(payload, mode=args.get("mode", "suggest"))
    raise ValueError(f"Unknown MCP tool: {name}")

def serve_stdio() -> None:
    for line in sys.stdin:
        try:
            req = json.loads(line)
            method = req.get("method")
            if method == "initialize": result = {"protocolVersion": "2025-06-18", "capabilities": {"tools": {}}, "serverInfo": {"name": "invcheck", "version": "1.1.0"}}
            elif method == "tools/list": result = {"tools": MCP_TOOLS}
            elif method == "tools/call": result = handle_mcp_call(req["params"]["name"], req["params"].get("arguments", {}))
            else: result = {}
            print(json.dumps({"jsonrpc": "2.0", "id": req.get("id"), "result": result}, default=str), flush=True)
        except Exception as exc:
            print(json.dumps({"jsonrpc": "2.0", "id": None, "error": {"code": -32603, "message": str(exc)}}), flush=True)
