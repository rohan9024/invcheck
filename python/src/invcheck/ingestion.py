"""Universal zero-dependency file ingestion for JSON, XML, PDF/A-3, CSV, XLSX and OCR hooks."""

from __future__ import annotations

import csv
import io
import json
import re
import zlib
from pathlib import Path
from typing import Any, BinaryIO, Callable, Iterable
from zipfile import BadZipFile, ZipFile

from .evidence import verify_evidence_grounding
from .normalizer import from_xml_invoice, normalize_invoice
from .repair import repair_invoice
from .types import Severity, VerificationIssue


MAX_FILE_BYTES = 25 * 1024 * 1024


def _read_source(source: Any) -> tuple[bytes, str]:
    if isinstance(source, (str, Path)):
        try:
            path = Path(source)
            if path.exists():
                data = path.read_bytes()
                if len(data) > MAX_FILE_BYTES:
                    raise ValueError("FILE_TOO_LARGE: source exceeds 25 MB safety limit")
                return data, path.suffix.lower()
        except (OSError, ValueError):
            # Long XML/JSON strings and malformed path values are content,
            # not filesystem paths. Fall through to the in-memory branch.
            pass
        return str(source).encode("utf-8"), ""
    if isinstance(source, (bytes, bytearray, memoryview)):
        data = bytes(source)
        return data, ""
    if hasattr(source, "read"):
        data = source.read()
        if isinstance(data, str):
            data = data.encode("utf-8")
        data = bytes(data)
        return data, ""
    raise TypeError("source must be a path, bytes, or readable stream")


def _extract_pdf_xml(data: bytes) -> str | None:
    """Find embedded Factur-X/ZUGFeRD/CII/UBL XML in a PDF byte stream.

    This is deliberately a small PDF object reader: it does not render or
    interpret arbitrary PDF content. It searches named embedded files and
    safely attempts FlateDecode decompression on bounded stream bodies.
    """
    if not data.startswith(b"%PDF"):
        return None
    names = (b"factur-x.xml", b"zugferd-invoice.xml", b"xrechnung.xml", b"invoice.xml")
    candidates: list[bytes] = [data]
    for stream_match in re.finditer(rb"stream\r?\n(.*?)\r?\nendstream", data, re.S):
        body = stream_match.group(1)
        if len(body) > MAX_FILE_BYTES:
            continue
        for wbits in (zlib.MAX_WBITS, -zlib.MAX_WBITS):
            try:
                inflated = zlib.decompress(body, wbits)
                if len(inflated) <= MAX_FILE_BYTES:
                    candidates.append(inflated)
                    break
            except zlib.error:
                continue
    for candidate in candidates:
        lower = candidate.lower()
        if not any(name in lower for name in names) and b"<invoice" not in lower and b"crossindustryinvoice" not in lower and b":invoice" not in lower:
            continue
        xml_match = re.search(rb"(<(?:\?xml[^>]*>\s*)?(?:[A-Za-z_][\w.-]*:)?(?:Invoice|CreditNote|CrossIndustryInvoice)\b[\s\S]*?</(?:[A-Za-z_][\w.-]*:)?(?:Invoice|CreditNote|CrossIndustryInvoice)>)", candidate, re.I)
        if xml_match:
            return xml_match.group(1).decode("utf-8", errors="strict")
    return None


def _parse_xlsx(data: bytes) -> dict[str, Any]:
    try:
        with ZipFile(io.BytesIO(data)) as archive:
            names = set(archive.namelist())
            if "xl/workbook.xml" not in names:
                raise ValueError("XLSX workbook.xml is missing")
            shared: list[str] = []
            if "xl/sharedStrings.xml" in names:
                text = archive.read("xl/sharedStrings.xml").decode("utf-8", errors="strict")
                shared = re.findall(r"<t[^>]*>(.*?)</t>", text, re.S)
            sheet_name = next((name for name in names if re.fullmatch(r"xl/worksheets/sheet\d+\.xml", name)), None)
            if not sheet_name:
                return {"line_items": []}
            xml = archive.read(sheet_name).decode("utf-8", errors="strict")
    except BadZipFile as exc:
        raise ValueError("Invalid XLSX container") from exc
    rows: list[list[str]] = []
    for row in re.findall(r"<row\b[^>]*>(.*?)</row>", xml, re.S):
        cells: list[str] = []
        for cell, body in re.findall(r"<c\b([^>]*)>(.*?)</c>", row, re.S):
            value = re.search(r"<v>(.*?)</v>", body, re.S)
            text = value.group(1) if value else ""
            if 't="s"' in cell and text.isdigit() and int(text) < len(shared):
                text = shared[int(text)]
            cells.append(re.sub(r"<[^>]+>", "", text).strip())
        if cells:
            rows.append(cells)
    if not rows:
        return {"line_items": []}
    headers = [h.strip().casefold() for h in rows[0]]
    items = [dict(zip(headers, row)) for row in rows[1:] if any(row)]
    return {"line_items": items}


def _parse_csv(data: bytes) -> dict[str, Any]:
    text = data.decode("utf-8-sig", errors="strict")
    rows = list(csv.DictReader(io.StringIO(text)))
    return {"line_items": rows}


def _payload_from_bytes(data: bytes, suffix: str, extractor: Callable[[bytes, str], Any] | None) -> Any:
    sniff = data.lstrip()[:32].lower()
    ext = suffix.lower()
    if ext == ".pdf" or data.startswith(b"%PDF"):
        xml = _extract_pdf_xml(data)
        if xml:
            return from_xml_invoice(xml)
        if extractor:
            return extractor(data, "pdf")
        raise ValueError("PDF_EMBEDDED_XML_NOT_FOUND: supply an explicit extractor for visual-only PDFs")
    if ext in {".xml", ".ubl", ".cii"} or sniff.startswith(b"<"):
        return from_xml_invoice(data.decode("utf-8-sig", errors="strict"))
    if ext == ".xlsx" or data[:2] == b"PK":
        return _parse_xlsx(data)
    if ext == ".csv":
        return _parse_csv(data)
    try:
        return json.loads(data.decode("utf-8-sig"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        if b"," in data[:4096]:
            return _parse_csv(data)
        if extractor:
            return extractor(data, "image")
        raise ValueError("UNSUPPORTED_SOURCE: expected JSON, XML, PDF, CSV, XLSX, or an extractor callback")


def check_file(
    source: Any,
    *,
    pack: str | None = None,
    mode: str = "strict",
    known_vendors: Any = None,
    raw_source_text: str | None = None,
    ocr_tokens: Iterable[Any] | None = None,
    extractor: Callable[[bytes, str], Any] | None = None,
    tolerance: float = 0.02,
    **verify_options: Any,
):
    """Auto-detect and verify one invoice-like source.

    ``strict`` never applies a repair. ``normalize`` only returns the
    canonical form. ``repair`` applies guarded patches and re-verifies.
    """
    if mode not in {"strict", "normalize", "repair"}:
        raise ValueError("mode must be 'strict', 'normalize', or 'repair'")
    data, suffix = _read_source(source)
    if len(data) > MAX_FILE_BYTES:
        raise ValueError("FILE_TOO_LARGE: source exceeds 25 MB safety limit")
    payload = _payload_from_bytes(data, suffix, extractor)
    raw_payload = payload.to_dict() if hasattr(payload, "to_dict") else payload
    if hasattr(payload, "line_items"):
        invoice = payload
    else:
        invoice = normalize_invoice(payload)
    if pack:
        invoice.compliance_profile = pack
    if known_vendors is not None:
        verify_options["known_vendors"] = known_vendors

    if mode == "repair":
        raw = invoice.raw_payload or raw_payload
        repaired = repair_invoice(raw, tolerance=tolerance, mode="apply", rounding=verify_options.get("rounding", "half_up"))
        compliance = {"eu-de": "xrechnung", "eu-peppol": "peppol", "eu-fr": "en16931", "in-gst": "en16931", "eu": "en16931"}.get(pack or "", pack or "generic")
        result = __import__("invcheck", fromlist=["verify"]).verify(repaired["repaired"], tolerance=tolerance, compliance=compliance, mode="strict", **{k: v for k, v in verify_options.items() if k != "rounding"})
        result.mode = mode
        result.patches = repaired.get("patches", [])
        result.repaired_invoice = normalize_invoice(repaired["repaired"])
    else:
        compliance = {"eu-de": "xrechnung", "eu-peppol": "peppol", "eu-fr": "en16931", "in-gst": "en16931", "eu": "en16931"}.get(pack or "", pack or "generic")
        result = __import__("invcheck", fromlist=["verify"]).verify(invoice, tolerance=tolerance, compliance=compliance, mode="strict", **verify_options)
        result.mode = mode
        result.normalized_invoice = invoice

    grounding = verify_evidence_grounding(invoice, raw_text=raw_source_text, ocr_tokens=ocr_tokens) if (raw_source_text is not None or ocr_tokens is not None) else []
    for finding in grounding:
        result.issues.append(VerificationIssue(finding["code"], finding.get("field", "evidence"), Severity.CRITICAL, finding.get("message", finding["code"])))
    result.critical_errors = sum(1 for issue in result.issues if issue.severity == Severity.CRITICAL)
    result.warnings = sum(1 for issue in result.issues if issue.severity == Severity.WARNING)
    result.is_valid = result.critical_errors == 0
    indeterminate = any(issue.rule_id == "INDETERMINATE-MISSING-TOTAL" for issue in result.issues)
    result.verdict = "INDETERMINATE" if indeterminate else ("FAIL" if result.critical_errors else "PASS")
    result.risk_verdict = "REVIEW_REQUIRED" if indeterminate else ("BLOCKED" if result.critical_errors else ("WARNING" if result.warnings else "PASS"))
    result.invcheck_score = max(0, min(100, 100 - result.critical_errors * 25 - result.warnings * 5 - (35 if indeterminate else 0)))
    result.provenance = dict(getattr(invoice, "provenance", {}) or {})
    result.triage = "AUTO_APPROVE" if result.is_valid and mode != "repair" else ("AUTO_REPAIRED_REVIEW" if result.is_valid else "HUMAN_ESCALATE")
    return result


checkFile = check_file


__all__ = ["check_file", "checkFile"]
