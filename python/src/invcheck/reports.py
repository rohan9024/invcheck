"""Zero-dependency ASCII, Markdown, and HTML report generators."""

import html
from invcheck.types import CanonicalInvoice, VerificationResult


def render_ascii_table(result: VerificationResult, invoice: CanonicalInvoice) -> str:
    """Zero-dependency terminal table formatter."""
    out = [
        "=" * 72,
        f"  INVCHECK AUDIT REPORT: {invoice.invoice_number or 'UNKNOWN'}",
        "=" * 72,
        f"  Status: {'PASSED' if result.is_valid else 'FAILED'} | Risk Score: {result.risk_score}/100",
        f"  Supplier: {invoice.supplier_name or 'N/A'}",
        f"  Total: {invoice.grand_total} {invoice.currency}",
        "-" * 72
    ]
    if result.issues:
        out.append(f"  {'SEVERITY':<10} | {'RULE ID':<20} | {'FIELD':<15} | MESSAGE")
        out.append("  " + "-" * 68)
        for iss in result.issues:
            msg = iss.message if len(iss.message) < 25 else iss.message[:22] + "..."
            out.append(f"  {iss.severity.value:<10} | {iss.rule_id:<20} | {iss.field:<15} | {msg}")
    else:
        out.append("  ✨ No mathematical discrepancies or compliance violations found.")

    if result.fixes_applied:
        out.append("-" * 72)
        out.append("  Repairs Applied:")
        for fix in result.fixes_applied:
            out.append(f"   * {fix}")
    out.append("=" * 72)
    return "\n".join(out)


def generate_markdown_report(result: VerificationResult, invoice: CanonicalInvoice) -> str:
    """Generate GitHub-Flavored Markdown report for CI/CD comments."""
    badge = "![PASSED](https://img.shields.io/badge/invcheck-PASSED-brightgreen)" if result.is_valid else "![FAILED](https://img.shields.io/badge/invcheck-FAILED-red)"
    lines = [
        f"## {badge} Invoice Audit: `{invoice.invoice_number or 'UNKNOWN'}`",
        f"\n**Risk Score:** `{result.risk_score}/100` | **Total:** `{invoice.grand_total} {invoice.currency}`\n",
        "| Rule ID | Severity | Field | Discrepancy / Details |",
        "|---|---|---|---|"
    ]
    for iss in result.issues:
        lines.append(f"| `{iss.rule_id}` | **{iss.severity.value}** | `{iss.field}` | {iss.message} |")
    if not result.issues:
        lines.append("| - | - | - | ✨ All mathematical and compliance checks passed |")

    if result.fixes_applied:
        lines.append("\n### 🔧 Self-Healing Corrections")
        for fix in result.fixes_applied:
            lines.append(f"- {fix}")
    return "\n".join(lines)


def generate_html_report(result: VerificationResult, invoice: CanonicalInvoice) -> str:
    """Generate self-contained HTML audit certificate."""
    status_color = "#10b981" if result.is_valid else "#ef4444"
    status_text = "PASSED" if result.is_valid else "FAILED"

    rows = "".join([
        f"<tr><td><span style='color:{'#ef4444' if i.severity.value=='CRITICAL' else '#f59e0b'};font-weight:bold;'>{i.severity.value}</span></td>"
        f"<td><code>{html.escape(i.rule_id)}</code></td>"
        f"<td><code>{html.escape(i.field)}</code></td>"
        f"<td>{html.escape(i.message)}</td></tr>"
        for i in result.issues
    ]) or "<tr><td colspan='4' style='text-align:center;color:#10b981;'>All verification rules passed.</td></tr>"

    fixes = "".join([f"<li>🔧 {html.escape(f)}</li>" for f in result.fixes_applied])

    return f"""<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <title>invcheck Audit Certificate</title>
    <style>
        body {{ font-family: system-ui, -apple-system, sans-serif; background: #0f172a; color: #f8fafc; padding: 2rem; }}
        .card {{ max-width: 800px; margin: 0 auto; background: #1e293b; padding: 2rem; border-radius: 8px; }}
        .badge {{ background: {status_color}; color: white; padding: 4px 12px; border-radius: 9999px; font-weight: bold; }}
        table {{ width: 100%; border-collapse: collapse; margin-top: 1.5rem; }}
        th, td {{ padding: 10px; border-bottom: 1px solid #334155; text-align: left; }}
        code {{ background: #0f172a; padding: 2px 6px; border-radius: 4px; color: #38bdf8; }}
    </style>
</head>
<body>
    <div class="card">
        <div style="display:flex; justify-content:space-between; align-items:center;">
            <h2>Invoice Audit: {html.escape(str(invoice.invoice_number))}</h2>
            <span class="badge">{status_text}</span>
        </div>
        <p><strong>Supplier:</strong> {html.escape(str(invoice.supplier_name))} | <strong>Risk Score:</strong> {result.risk_score}/100</p>
        <table>
            <thead><tr><th>Severity</th><th>Rule</th><th>Field</th><th>Message</th></tr></thead>
            <tbody>{rows}</tbody>
        </table>
        {f"<h3>AutoFix Corrections:</h3><ul>{fixes}</ul>" if fixes else ""}
    </div>
</body>
</html>"""