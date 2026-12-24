import * as fs from 'node:fs';
import { checkFile } from './ingestion.js';
import { normalizeInvoice } from './normalizer.js';
import { verifyNormalizedInvoice } from './arithmetic.js';
import { NormalizedInvoice, VerificationReport } from './types.js';

const esc = (value: unknown) => String(value ?? '').replace(/[&<>"']/g, char => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[char] ?? char));

export function renderHtml(source: Record<string, unknown> | NormalizedInvoice | VerificationReport | string | Uint8Array, options: { hybridReport?: Record<string, unknown>; title?: string; privacyMode?: boolean; redact?: boolean } = {}): string {
  let report: VerificationReport;
  if (typeof source === 'object' && source !== null && 'isValid' in source && 'errors' in source) report = source as VerificationReport;
  else if (typeof source === 'string' && fs.existsSync(source)) report = checkFile(source);
  else { const invoice = typeof source === 'string' ? normalizeInvoice(JSON.parse(source)) : normalizeInvoice(source as Record<string, unknown>); report = verifyNormalizedInvoice(invoice); report.normalizedInvoice = invoice; }
  const invoice = report.normalizedInvoice ?? normalizeInvoice({});
  const privacy = Boolean(options.privacyMode || options.redact);
  const privateValue = (value: unknown) => privacy ? (value ? '[REDACTED]' : '') : String(value ?? '');
  const status = report.isValid ? 'VALID' : report.triage === 'AUTO_REPAIRED_REVIEW' ? 'REVIEW' : 'FAILED';
  const color = status === 'VALID' ? '#166534' : status === 'REVIEW' ? '#92400e' : '#991b1b';
  const rows = invoice.items.map(item => `<tr><td>${esc(item.description)}</td><td>${esc(item.quantity)}</td><td>${esc(item.unitPrice)}</td><td>${esc(item.lineTotal)}</td></tr>`).join('') || '<tr><td colspan="4">No line items supplied.</td></tr>';
  const issues = [...report.errors, ...report.warnings].map(issue => `<li><b>${esc(issue.severity)}</b> <code>${esc(issue.code)}</code> — ${esc(issue.field)}: ${esc(issue.message)}</li>`).join('') || '<li class="good">All deterministic checks passed.</li>';
  const taxRows = invoice.taxBrackets.map(bucket => `<tr><td>${esc(bucket.rate)}%</td><td>${esc(bucket.basis)}</td><td>${esc(bucket.amount)}</td></tr>`).join('') || '<tr><td colspan="3">No grouped tax buckets supplied.</td></tr>';
  const patches = (report.patches ?? []).filter(patch => typeof patch === 'object' && patch !== null) as Array<Record<string, unknown>>;
  const patchRows = patches.map(patch => `<tr><td>${esc(patch.op)}</td><td><code>${esc(patch.path)}</code></td><td>${esc(patch.oldValue ?? patch.old_value)}</td><td>${esc(patch.value ?? patch.newValue ?? patch.new_value)}</td><td>${esc(patch.confidence)}</td></tr>`).join('') || '<tr><td colspan="5">No RFC 6902 repair proposals.</td></tr>';
  const hybrid = options.hybridReport ? `<h2>Hybrid PDF ↔ Embedded XML diff</h2><table><tr><th>Field</th><th>Embedded XML</th><th>Visual PDF</th><th>Finding</th></tr>${((options.hybridReport.issues as Array<Record<string, unknown>> ?? []).map(issue => `<tr><td>${esc(issue.field ?? issue.code)}</td><td class="bad">${esc(issue.embedded)}</td><td class="bad">${esc(issue.visual)}</td><td>${esc(issue.code)}</td></tr>`).join('') || '<tr><td colspan="4" class="good">No mismatches.</td></tr>')}</table>` : '';
  return `<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>${esc(options.title ?? 'invcheck invoice report')}</title><style>body{font:15px system-ui,sans-serif;background:#f8fafc;color:#172033;margin:0;padding:2rem}main{max-width:980px;margin:auto;background:#fff;padding:2rem;box-shadow:0 2px 12px #0001}.banner{background:${color};color:#fff;padding:1rem;border-radius:.5rem}table{border-collapse:collapse;width:100%;margin:1rem 0}td,th{border-bottom:1px solid #e2e8f0;text-align:left;padding:.55rem}code{background:#f1f5f9;padding:.1rem .3rem}.bad{color:#991b1b}.good{color:#166534}</style></head><body><main><div class="banner"><strong>${status}</strong> · triage: ${esc(report.triage)} · score: ${report.score}/100${privacy ? ' · privacy mode enabled' : ''}</div><h1>Invoice ${esc(invoice.invoiceId || 'unknown')}</h1><p>Supplier: <b>${esc(privateValue(invoice.supplierName))}</b> · Currency: ${esc(invoice.currency)}</p><p>IBAN: <code>${esc(privateValue(invoice.identifiers.iban || 'not supplied'))}</code> · Tax ID: <code>${esc(privateValue(invoice.identifiers.vatId || 'not supplied'))}</code></p><h2>Line items</h2><table><tr><th>Description</th><th>Qty</th><th>Unit price</th><th>Total</th></tr>${rows}</table><h2>Tax and totals</h2><p>Subtotal: ${esc(invoice.subtotal)} · Tax: ${esc(invoice.taxTotal)} · Grand total: <b>${esc(invoice.grandTotal)}</b></p><table><tr><th>Tax rate</th><th>Basis</th><th>Amount</th></tr>${taxRows}</table><h2>Findings</h2><ul>${issues}</ul><h2>Repair diffs</h2><table><tr><th>Operation</th><th>Path</th><th>Old</th><th>Proposed</th><th>Confidence</th></tr>${patchRows}</table><p>Audit receipt SHA-256: <code>${esc((report.auditReceipt?.outputHash ?? report.auditReceipt?.output_hash) as unknown)}</code></p>${hybrid}</main></body></html>`;
}
