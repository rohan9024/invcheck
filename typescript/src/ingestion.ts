import { existsSync, readFileSync } from 'node:fs';
import { inflateSync } from 'node:zlib';
import { normalizeInvoice, isNormalizedInvoice } from './normalizer.js';
import { parseXmlInvoice } from './xml.js';
import { verifyNormalizedInvoice } from './arithmetic.js';
import { applyPatches, suggestPatches } from './patches.js';
import { InvCheckOptions, NormalizedInvoice, VerificationReport } from './types.js';

const MAX_FILE_BYTES = 25 * 1024 * 1024;

function bytesOf(source: string | Uint8Array | { read?: () => unknown }): { bytes: Uint8Array; suffix: string } {
  if (typeof source === 'string') {
    if (existsSync(source)) { const bytes = readFileSync(source); return { bytes: new Uint8Array(bytes), suffix: source.toLowerCase().match(/\.[a-z0-9]+$/)?.[0] ?? '' }; }
    return { bytes: new TextEncoder().encode(source), suffix: source.trimStart().startsWith('<') ? '.xml' : '.json' };
  }
  if (source instanceof Uint8Array) return { bytes: source, suffix: '' };
  const read = source.read?.(); if (read instanceof Uint8Array) return { bytes: read, suffix: '' };
  throw new TypeError('source must be a path, Uint8Array, or readable object');
}

function embeddedPdfXml(bytes: Uint8Array): string | undefined {
  const raw = Buffer.from(bytes); if (!raw.subarray(0, 4).equals(Buffer.from('%PDF'))) return undefined;
  const candidates: Buffer[] = [raw];
  for (const match of raw.toString('latin1').matchAll(/stream\r?\n([\s\S]*?)\r?\nendstream/g)) {
    const body = Buffer.from(match[1], 'latin1');
    for (const windowBits of [zlibWindowBits(), -15]) { try { const inflated = inflateSync(body, { windowBits }); if (inflated.length <= MAX_FILE_BYTES) { candidates.push(inflated); break; } } catch { /* not a Flate stream */ } }
  }
  for (const candidate of candidates) {
    const text = candidate.toString('utf8');
    if (!/factur-x\.xml|zugferd-invoice\.xml|xrechnung\.xml|<\s*(?:[\w.-]+:)?(?:Invoice|CreditNote|CrossIndustryInvoice)\b/i.test(text)) continue;
    const match = text.match(/(<\s*(?:[\w.-]+:)?(?:Invoice|CreditNote|CrossIndustryInvoice)\b[\s\S]*?<\/\s*(?:[\w.-]+:)?(?:Invoice|CreditNote|CrossIndustryInvoice)\s*>)/i);
    if (match) return match[1];
  }
  return undefined;
}
function zlibWindowBits(): number { return 15; }

function parseCsv(bytes: Uint8Array): Record<string, unknown> { const text = Buffer.from(bytes).toString('utf8').replace(/^\uFEFF/, ''); const rows = text.split(/\r?\n/).filter(Boolean).map(row => row.split(',')); const headers = rows.shift() ?? []; return { items: rows.map(row => Object.fromEntries(headers.map((header, index) => [header.trim(), (row[index] ?? '').trim()])) ) }; }

function parsePayload(bytes: Uint8Array, suffix: string): Record<string, unknown> | NormalizedInvoice {
  if (bytes.length > MAX_FILE_BYTES) throw new Error('FILE_TOO_LARGE: source exceeds 25 MB safety limit');
  const text = Buffer.from(bytes).toString('utf8').replace(/^\uFEFF/, ''); const trimmed = text.trim();
  if (suffix === '.pdf' || Buffer.from(bytes).subarray(0, 4).toString() === '%PDF') { const xml = embeddedPdfXml(bytes); if (!xml) throw new Error('PDF_EMBEDDED_XML_NOT_FOUND'); return parseXmlInvoice(xml); }
  if (suffix === '.xml' || trimmed.startsWith('<')) return parseXmlInvoice(text);
  if (suffix === '.csv') return parseCsv(bytes);
  try { return JSON.parse(text) as Record<string, unknown>; } catch { if (text.includes(',') && text.includes('\n')) return parseCsv(bytes); throw new Error('UNSUPPORTED_SOURCE: expected JSON, XML, PDF or CSV'); }
}

function evidenceErrors(invoice: NormalizedInvoice, source: string): Array<{ code: string; field: string; severity: 'ERROR'; message: string; actual?: string }> {
  const compact = source.replace(/[^0-9A-Za-z]/g, '').toLowerCase(); const values: Array<[string, unknown]> = [['invoiceId', invoice.invoiceId], ['subtotal', invoice.subtotal], ['taxTotal', invoice.taxTotal], ['grandTotal', invoice.grandTotal], ['iban', invoice.identifiers.iban]];
  return values.filter(([, value]) => value !== undefined && value !== null && String(value) !== '0').filter(([, value]) => !compact.includes(String(value).replace(/[^0-9A-Za-z]/g, '').toLowerCase())).map(([field, value]) => ({ code: 'DIGIT_FUDGING_SUSPECTED', field, severity: 'ERROR' as const, message: 'Extracted critical value was not found in supplied OCR evidence.', actual: String(value) }));
}

export function checkFile(source: string | Uint8Array | { read?: () => unknown }, options: InvCheckOptions & { extractor?: (bytes: Uint8Array, kind: string) => Record<string, unknown> } = {}): VerificationReport {
  const { bytes, suffix } = bytesOf(source); const payload = parsePayload(bytes, suffix); const invoice = isNormalizedInvoice(payload) ? payload as NormalizedInvoice : normalizeInvoice(payload as Record<string, unknown>); const mode = options.mode ?? 'strict';
  if (!['strict', 'normalize', 'repair'].includes(mode)) throw new Error("mode must be 'strict', 'normalize', or 'repair'");
  let report: VerificationReport; let finalInvoice = invoice;
  if (mode === 'repair') { const raw = invoice.raw; const patches = suggestPatches(raw, options); const repaired = applyPatches(raw, patches); finalInvoice = normalizeInvoice(repaired); report = verifyNormalizedInvoice(finalInvoice, { ...options, mode: 'strict' }); (report as VerificationReport & { patches?: unknown[] }).patches = patches; }
  else report = verifyNormalizedInvoice(invoice, options);
  report.mode = mode; report.status = report.isValid ? 'VALID' : 'INVALID'; report.normalizedInvoice = finalInvoice; report.provenance = finalInvoice.provenance ?? {};
  if (options.rawSourceText) report.errors.push(...evidenceErrors(finalInvoice, options.rawSourceText));
  report.findings = [...report.errors, ...report.warnings]; report.isValid = report.errors.length === 0; report.status = report.isValid ? 'VALID' : 'INVALID'; report.triage = report.isValid ? (mode === 'repair' ? 'AUTO_REPAIRED_REVIEW' : 'AUTO_APPROVE') : 'HUMAN_ESCALATE';
  return report;
}

export const check_file = checkFile;

export function verifyHybridPdf(source: string | Uint8Array, visualInvoice?: Record<string, unknown>) {
  const report = checkFile(source, { mode: 'strict' }); const issues: Array<Record<string, unknown>> = report.errors.map(error => ({ ...error }));
  if (visualInvoice && report.normalizedInvoice) {
    const visual = normalizeInvoice(visualInvoice); const embedded = report.normalizedInvoice;
    const comparisons: Array<[string, unknown, unknown]> = [['invoiceId', embedded.invoiceId, visual.invoiceId], ['grandTotal', embedded.grandTotal, visual.grandTotal], ['taxTotal', embedded.taxTotal, visual.taxTotal], ['subtotal', embedded.subtotal, visual.subtotal], ['iban', embedded.identifiers.iban, visual.identifiers.iban]];
    for (const [field, embeddedValue, visualValue] of comparisons) {
      if (embeddedValue && visualValue && String(embeddedValue).replace(/\s/g, '').toLowerCase() !== String(visualValue).replace(/\s/g, '').toLowerCase()) issues.push({ code: `HYBRID_${field.toUpperCase()}_MISMATCH`, field, embedded: embeddedValue, visual: visualValue });
    }
  }
  return { isValid: issues.length === 0, embeddedXmlFound: true, report, issues };
}
