"""Zero-dependency HTTP API for self-hosted invcheck deployments."""

from __future__ import annotations

import base64
import hashlib
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import urlparse

OPENAPI = {
    "openapi": "3.0.3", "info": {"title": "invcheck", "version": "2.1.0"},
    "paths": {path: {"post": {"responses": {"200": {"description": "invcheck result"}, "413": {"description": "payload too large"}}}} for path in ("/v1/verify", "/v1/repair", "/v1/check-file", "/v1/convert", "/v1/match", "/v1/ids/check")},
}


def _receipt(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, default=str, separators=(",", ":")).encode()).hexdigest()


def _problem(status: int, detail: str, *, type_name: str = "about:blank") -> dict[str, Any]:
    return {"type": type_name, "title": "invcheck request failed", "status": status, "detail": detail}


def _dispatch(path: str, body: dict[str, Any]) -> Any:
    from . import check_file, check_tax_id, match_documents, repair_invoice, verify
    if path == "/v1/verify":
        return verify(body.get("invoice", body), compliance=body.get("pack", "generic"), mode=body.get("mode", "strict")).to_dict()
    if path == "/v1/repair":
        return repair_invoice(body.get("invoice", body), mode="suggest")
    if path == "/v1/check-file":
        source: Any = base64.b64decode(body["data_base64"]) if body.get("data_base64") else body.get("source", "")
        if isinstance(source, dict): source = json.dumps(source)
        return check_file(source, pack=body.get("pack"), mode=body.get("mode", "strict")).to_dict()
    if path == "/v1/convert":
        from .export_xml import to_cii_xml, to_ubl_xml
        invoice = body.get("invoice", body); target = body.get("to", "ubl"); profile = body.get("profile", "en16931")
        if target == "ubl": return {"xml": to_ubl_xml(invoice, profile=profile, validate=body.get("validate", True)), "format": "ubl"}
        if target == "cii": return {"xml": to_cii_xml(invoice, profile=profile, validate=body.get("validate", True)), "format": "cii"}
        return invoice
    if path == "/v1/match":
        return match_documents(body.get("invoice", {}), body.get("purchase_order", {}), body.get("goods_receipt"))
    if path == "/v1/ids/check":
        return check_tax_id(body.get("value"), body.get("kind", "vat"), country=body.get("country"))
    raise KeyError(path)


class _Handler(BaseHTTPRequestHandler):
    server_version = "invcheck/2.1.0"

    def _send(self, status: int, payload: Any, content_type: str = "application/json") -> None:
        if isinstance(payload, dict) and "type" in payload and "status" in payload:
            content_type = "application/problem+json"
        data = payload if isinstance(payload, bytes) else json.dumps(payload, default=str, ensure_ascii=False).encode("utf-8")
        self.send_response(status); self.send_header("Content-Type", content_type); self.send_header("Content-Length", str(len(data)))
        self.send_header("X-InvCheck-Receipt", _receipt(payload)); self.end_headers(); self.wfile.write(data)

    def do_GET(self) -> None:  # noqa: N802
        path = urlparse(self.path).path
        if path == "/health": self._send(200, {"status": "ok", "version": "2.1.0", "zero_runtime_dependencies": True})
        elif path == "/openapi.json": self._send(200, OPENAPI)
        elif path == "/docs": self._send(200, b"<!doctype html><meta charset='utf-8'><title>invcheck API</title><h1>invcheck API</h1><p>POST JSON to /v1/verify, /v1/repair, /v1/check-file, /v1/convert, /v1/match, or /v1/ids/check.</p>", "text/html; charset=utf-8")
        else: self._send(404, _problem(404, "unknown endpoint"))

    def do_POST(self) -> None:  # noqa: N802
        limit = self.server.max_bytes  # type: ignore[attr-defined]
        try: length = int(self.headers.get("Content-Length", "0"))
        except ValueError: length = 0
        if length > limit:
            self._send(413, _problem(413, f"payload exceeds {limit} bytes")); return
        try:
            raw = self.rfile.read(length); body = json.loads(raw.decode("utf-8")) if raw else {}
            if not isinstance(body, dict): raise ValueError("request body must be a JSON object")
            self._send(200, _dispatch(urlparse(self.path).path, body))
        except (json.JSONDecodeError, UnicodeDecodeError, ValueError, KeyError) as exc:
            self._send(400, _problem(400, str(exc), type_name="https://invcheck.dev/problems/invalid-request"))
        except Exception as exc:  # never leak a traceback or HTML error page
            self._send(422, _problem(422, str(exc), type_name="https://invcheck.dev/problems/verification-failed"))

    def log_message(self, *_: Any) -> None:
        return


def serve(host: str = "127.0.0.1", port: int = 8000, max_bytes: int = 5 * 1024 * 1024) -> None:
    server = ThreadingHTTPServer((host, port), _Handler); server.max_bytes = max_bytes  # type: ignore[attr-defined]
    try: server.serve_forever()
    except KeyboardInterrupt: pass
    finally: server.server_close()


__all__ = ["serve", "OPENAPI"]
