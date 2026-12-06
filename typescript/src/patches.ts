import { normalizeInvoice } from './normalizer.js';
import { PreciseDecimal } from './decimal.js';
import { InvCheckOptions } from './types.js';
import { sha256 } from './audit.js';

export type JsonPatch = { op: 'test' | 'replace'; path: string; value: unknown; ruleId?: string; reason?: string; classification?: 'EXACT' | 'DERIVED' | 'HYPOTHESIS' | 'AMBIGUOUS' | 'REVIEW'; confidence?: number; evidenceRef?: string; inputHash?: string };

export function suggestPatches(raw: Record<string, unknown>, options: InvCheckOptions = {}): JsonPatch[] {
  const inv = normalizeInvoice(raw); const tolerance = PreciseDecimal.from(options.tolerance ?? '0.01'); const out: JsonPatch[] = []; const inputHash = sha256(raw);
  const add = (path: string, oldValue: unknown, value: string, reason: string, classification: 'EXACT' | 'DERIVED') => {
    out.push({ op: 'test', path, value: oldValue }, { op: 'replace', path, value, ruleId: 'MATH-REPAIR', reason, classification, confidence: classification === 'EXACT' ? 1.0 : 0.8, inputHash, evidenceRef: path });
  };
  const payloadRoot = findEnvelopeRoot(raw);
  const arrayKey = findKey(payloadRoot.value, ['items', 'line_items', 'lineItems', 'lines']) ?? 'items';
  const lineItems = Array.isArray(payloadRoot.value[arrayKey]) ? payloadRoot.value[arrayKey] as Array<Record<string, unknown>> : [];
  const lineField = (index: number): string => findKey(lineItems[index] ?? {}, ['line_total', 'lineTotal', 'total', 'amount']) ?? 'line_total';
  const subtotalKey = findKey(payloadRoot.value, ['subtotal', 'sub_total', 'net_amount', 'net_total']) ?? 'subtotal';
  const grandTotalKey = findKey(payloadRoot.value, ['grand_total', 'total', 'total_amount', 'gross_amount']) ?? 'grand_total';
  const amountDueKey = findKey(payloadRoot.value, ['amount_due', 'balance_due', 'due']) ?? 'amount_due';
  let subtotal = PreciseDecimal.from('0');
  inv.items.forEach((item, index) => {
    let expected = PreciseDecimal.from(item.quantity).mul(PreciseDecimal.from(item.unitPrice));
    if (item.discountAmount) expected = expected.sub(PreciseDecimal.from(item.discountAmount));
    expected = expected.round(2, options.roundingMode ?? 'HALF_UP'); subtotal = subtotal.add(expected);
    const current = PreciseDecimal.from(item.lineTotal);
    if (expected.sub(current).abs().compare(tolerance) > 0) add(`${payloadRoot.path}/${escapePointer(arrayKey)}/${index}/${escapePointer(lineField(index))}`, item.lineTotal, expected.toFixed(2), 'Recalculated quantity × unit price − discount', 'EXACT');
  });
  if (inv.subtotal !== undefined && subtotal.sub(PreciseDecimal.from(inv.subtotal)).abs().compare(tolerance) > 0) add(`${payloadRoot.path}/${escapePointer(subtotalKey)}`, inv.subtotal, subtotal.toFixed(2), 'Summed verified line totals', 'DERIVED');
  let expectedGrand = subtotal.add(PreciseDecimal.from(inv.taxTotal ?? '0'));
  if (inv.shippingAmount !== undefined) expectedGrand = expectedGrand.add(PreciseDecimal.from(inv.shippingAmount));
  if (inv.discountAmount !== undefined) expectedGrand = expectedGrand.sub(PreciseDecimal.from(inv.discountAmount));
  expectedGrand = expectedGrand.round(2, options.roundingMode ?? 'HALF_UP');
  if (inv.grandTotal !== undefined && expectedGrand.sub(PreciseDecimal.from(inv.grandTotal)).abs().compare(tolerance) > 0) add(`${payloadRoot.path}/${escapePointer(grandTotalKey)}`, inv.grandTotal, expectedGrand.toFixed(2), 'Reconciled subtotal + tax + shipping − discount', 'DERIVED');
  if (inv.amountDue !== undefined && inv.grandTotal !== undefined) {
    const expectedDue = PreciseDecimal.from(inv.grandTotal).sub(PreciseDecimal.from(inv.amountPaid ?? '0')).sub(PreciseDecimal.from(inv.withholdingTax ?? '0')).sub(PreciseDecimal.from(inv.retentionAmount ?? '0')).round(2, options.roundingMode ?? 'HALF_UP');
    if (expectedDue.sub(PreciseDecimal.from(inv.amountDue)).abs().compare(tolerance) > 0) add(`${payloadRoot.path}/${escapePointer(amountDueKey)}`, inv.amountDue, expectedDue.toFixed(2), 'Reconciled total − paid − withholding − retention', 'DERIVED');
  }
  return out;
}

export function applyPatches<T extends Record<string, unknown>>(input: T, patches: JsonPatch[]): T {
  const declaredHashes = new Set(patches.map(patch => patch.inputHash).filter((hash): hash is string => Boolean(hash)));
  if (declaredHashes.size && (declaredHashes.size !== 1 || !declaredHashes.has(sha256(input)))) throw new Error('Stale patch rejected: inputHash mismatch');
  const out = structuredClone(input) as T;
  for (const patch of patches) {
    const parts = patch.path.slice(1).split('/').map(p => p.replace(/~1/g, '/').replace(/~0/g, '~'));
    let target: any = out; for (const part of parts.slice(0, -1)) target = Array.isArray(target) ? target[Number(part)] : target[part];
    const key = parts[parts.length - 1];
    if (patch.op === 'test') { const current = Array.isArray(target) ? target[Number(key)] : target[key]; if (String(current) !== String(patch.value)) throw new Error(`Stale patch rejected at ${patch.path}`); }
    else if (Array.isArray(target)) target[Number(key)] = patch.value; else target[key] = patch.value;
  }
  return out;
}

function findKey(value: Record<string, unknown>, candidates: string[]): string | undefined {
  const normalized = new Map(Object.keys(value).map((key) => [key.toLowerCase().replace(/[^a-z0-9]/g, ''), key]));
  for (const candidate of candidates) {
    const key = normalized.get(candidate.toLowerCase().replace(/[^a-z0-9]/g, ''));
    if (key) return key;
  }
  return undefined;
}

function findEnvelopeRoot(raw: Record<string, unknown>): { value: Record<string, unknown>; path: string } {
  for (const envelope of ['invoice', 'document', 'data', 'extraction', 'result', 'body']) {
    const value = raw[envelope];
    if (value && typeof value === 'object' && !Array.isArray(value)) return { value: value as Record<string, unknown>, path: `/${escapePointer(envelope)}` };
  }
  return { value: raw, path: '' };
}

function escapePointer(value: string): string {
  return value.replace(/~/g, '~0').replace(/\//g, '~1');
}
