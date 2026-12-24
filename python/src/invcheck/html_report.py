"""XSS-safe, self-contained HTML5 invoice and hybrid audit renderer."""

from __future__ import annotations

import html
from pathlib import Path
from typing import Any, Mapping

from .types import CanonicalInvoice, VerificationResult


def _esc(value: Any) -> str:
    return html.escape(str(value if value is not None else ""), quote=True)


def _redacted(value: Any, enabled: bool) -> str:
    if not enabled:
        return _esc(value)
    return "[REDACTED]" if value not in (None, "") else ""


def _red_circle_overlay(invoice: CanonicalInvoice) -> str:
    circles: list[str] = []
    for field_name, metadata in (invoice.field_evidence or {}).items():
        if not isinstance(metadata, Mapping):
            continue
        bbox = metadata.get("bounding_box") or metadata.get("bbox") or metadata.get("Geometry")
        if isinstance(bbox, Mapping):
            left = bbox.get("left", bbox.get("x"))
            top = bbox.get("top", bbox.get("y"))
            width = bbox.get("width", bbox.get("w"))
            height = bbox.get("height", bbox.get("h"))
        elif isinstance(bbox, (list, tuple)) and len(bbox) >= 4:
            left, top, width, height = bbox[:4]
        else:
            continue
        try:
            x, y, w, h = (float(value) for value in (left, top, width, height))
        except (TypeError, ValueError):
            continue
        circles.append(f'<ellipse cx="{x:g}" cy="{y:g}" rx="{max(w / 2, 1):g}" ry="{max(h / 2, 1):g}" data-field="{_esc(field_name)}" />')
    if not circles:
        return ""
    return '<section class="evidence-highlights"><h2>Red-circle evidence highlights</h2><svg viewBox="0 0 1000 1000" role="img" aria-label="Evidence bounding-box highlights">' + "".join(circles) + '</svg></section>'


def render_html(source_or_report: Any, *, hybrid_report: Any = None, title: str | None = None, privacy_mode: bool = False, redact: bool = False) -> str:
    """Render an invoice/report without loading external CSS or JavaScript."""
    if isinstance(source_or_report, VerificationResult):
        report = source_or_report
        invoice = report.normalized_invoice or CanonicalInvoice()
    else:
        from . import check_file, verify
        if isinstance(source_or_report, (str, Path, bytes, bytearray)) and not isinstance(source_or_report, dict):
            try:
                report = check_file(source_or_report)
            except (ValueError, OSError):
                report = verify(source_or_report.decode() if isinstance(source_or_report, (bytes, bytearray)) else source_or_report)
        else:
            report = verify(source_or_report)
        invoice = report.normalized_invoice or CanonicalInvoice()

    privacy = privacy_mode or redact
    status = "VALID" if report.is_valid else ("REVIEW" if report.triage == "AUTO_REPAIRED_REVIEW" else "FAILED")
    color = {"VALID": "#166534", "REVIEW": "#92400e", "FAILED": "#991b1b"}[status]
    rows = "".join(
        f"<tr><td>{_esc(item.description)}</td><td>{_esc(item.quantity)}</td><td>{_esc(item.unit_price)}</td><td>{_esc(item.line_total)}</td></tr>"
        for item in invoice.line_items
    ) or '<tr><td colspan="4">No line items supplied.</td></tr>'
    issues = "".join(f"<li><b>{_esc(issue.severity.value)}</b> <code>{_esc(issue.rule_id)}</code> — {_esc(issue.field)}: {_esc(issue.message)}</li>" for issue in report.issues)
    fixes = "".join(f"<li>{_esc(fix)}</li>" for fix in report.fixes_applied) or "<li>None</li>"
    tax_rows = "".join(f"<tr><td>{_esc(bucket.get('rate'))}%</td><td>{_esc(bucket.get('basis'))}</td><td>{_esc(bucket.get('amount'))}</td></tr>" for bucket in invoice.tax_brackets) or '<tr><td colspan="3">No grouped tax buckets supplied.</td></tr>'
    patch_rows = "".join(f"<tr><td>{_esc(patch.get('op'))}</td><td><code>{_esc(patch.get('path'))}</code></td><td>{_esc(patch.get('old_value', patch.get('from', '')))}</td><td>{_esc(patch.get('value', patch.get('new_value', '')))}</td><td>{_esc(patch.get('confidence', ''))}</td></tr>" for patch in report.patches if isinstance(patch, dict)) or '<tr><td colspan="5">No RFC 6902 repair proposals.</td></tr>'
    receipt = report.audit_receipt.get("output_hash", "") if report.audit_receipt else ""
    supplier = _redacted(invoice.supplier_name, privacy)
    buyer = _redacted(invoice.customer_name, privacy)
    iban = _redacted(invoice.supplier_iban or "not supplied", privacy)
    tax_id = _redacted(invoice.supplier_vat or "not supplied", privacy)
    from .badge import to_badge_svg
    badge = to_badge_svg(report, privacy_mode=privacy)
    highlights = _red_circle_overlay(invoice)
    hybrid = ""
    if hybrid_report is not None:
        hybrid_rows = "".join(
            f"<tr><td>{_esc(issue.get('field', issue.get('code')))}</td><td class=bad>{_esc(issue.get('embedded'))}</td><td class=bad>{_esc(issue.get('visual'))}</td><td>{_esc(issue.get('code'))}</td></tr>"
            for issue in hybrid_report.get("issues", [])
            if isinstance(issue, dict)
        ) or '<tr><td colspan="4" class=good>No visual/embedded mismatches.</td></tr>'
        hybrid = f'<section><h2>Hybrid PDF ↔ Embedded XML diff</h2><table><tr><th>Field</th><th>Embedded XML</th><th>Visual PDF</th><th>Finding</th></tr>{hybrid_rows}</table></section>'
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{_esc(title or 'invcheck invoice report')}</title>
<style>body{{font:15px system-ui,sans-serif;background:#f8fafc;color:#172033;margin:0;padding:2rem}}main{{max-width:980px;margin:auto;background:white;padding:2rem;box-shadow:0 2px 12px #0001}}.banner{{background:{color};color:white;padding:1rem;border-radius:.5rem}}table{{border-collapse:collapse;width:100%;margin:1rem 0}}td,th{{border-bottom:1px solid #e2e8f0;text-align:left;padding:.55rem}}code{{background:#f1f5f9;padding:.1rem .3rem}}.bad{{color:#991b1b}}.good{{color:#166534}}.evidence-highlights svg{{width:100%;height:220px;background:#fff7f7;border:1px solid #fecaca}}.evidence-highlights ellipse{{fill:none;stroke:#dc2626;stroke-width:4}}</style></head>
<body><main><div class="banner"><strong>{status}</strong> · triage: {_esc(report.triage)} · score: {_esc(report.risk_score)}/100 · invcheck score: {_esc(report.invcheck_score)}</div>
<p>{badge}</p><h1>Invoice {_esc(invoice.invoice_number or 'unknown')}</h1><p>Supplier: <b>{supplier}</b> · Buyer: {buyer} · Currency: {_esc(invoice.currency)}</p>
<p>IBAN: <code>{iban}</code> · Tax ID: <code>{tax_id}</code>{' · privacy mode enabled' if privacy else ''}</p>
<h2>Line items</h2><table><tr><th>Description</th><th>Qty</th><th>Unit price</th><th>Total</th></tr>{rows}</table>
<h2>Tax and totals</h2><p>Subtotal: {_esc(invoice.subtotal)} · Tax: {_esc(invoice.tax_total)} · Grand total: <b>{_esc(invoice.grand_total)}</b></p><table><tr><th>Tax rate</th><th>Basis</th><th>Amount</th></tr>{tax_rows}</table>
<h2>Findings</h2><ul>{issues or '<li class=good>All deterministic checks passed.</li>'}</ul>
<h2>Repair diffs</h2><table><tr><th>Operation</th><th>Path</th><th>Old</th><th>Proposed</th><th>Confidence</th></tr>{patch_rows}</table><ul>{fixes}</ul><p>Audit receipt SHA-256: <code>{_esc(receipt)}</code></p>{highlights}{hybrid}</main></body></html>"""


__all__ = ["render_html"]
