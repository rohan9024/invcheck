import { NormalizedInvoice } from './types.js';
import { normalizeInvoice } from './normalizer.js';
import { PreciseDecimal } from './decimal.js';

export function solveTaxInclusive(gross: string | number, rate: string | number, decimals = 2): { net: string; tax: string } {
  const net = PreciseDecimal.from(gross).div(PreciseDecimal.from(1).add(PreciseDecimal.from(rate).div(PreciseDecimal.from(100)))).round(decimals, 'HALF_UP');
  return { net: net.toFixed(decimals), tax: PreciseDecimal.from(gross).sub(net).toFixed(decimals) };
}

export function matchDocuments(invoice: Record<string, unknown>, purchaseOrder: Record<string, unknown>, goodsReceipt?: Record<string, unknown>, tolerance: string | number = '0.01') {
  const inv = normalizeInvoice(invoice), po = normalizeInvoice(purchaseOrder), tol = PreciseDecimal.from(tolerance);
  const discrepancies: Array<Record<string, unknown>> = [];
  if (inv.supplierName && po.supplierName && inv.supplierName !== po.supplierName) discrepancies.push({ code: 'SUPPLIER_MISMATCH', field: 'supplierName' });
  inv.items.forEach((item, index) => {
    const expected = po.items[index]; if (!expected) { discrepancies.push({ code: 'PO_LINE_MISSING', field: `items[${index}]` }); return; }
    if (PreciseDecimal.from(item.quantity).sub(PreciseDecimal.from(expected.quantity)).abs().compare(tol) > 0) discrepancies.push({ code: 'QUANTITY_VARIANCE', field: `items[${index}].quantity` });
    if (PreciseDecimal.from(item.unitPrice).sub(PreciseDecimal.from(expected.unitPrice)).abs().compare(tol) > 0) discrepancies.push({ code: 'UNIT_PRICE_VARIANCE', field: `items[${index}].unitPrice` });
  });
  return { matched: discrepancies.length === 0, discrepancies, overbilledAmount: '0.00' };
}

export function verifyQrPayload(payload: string, invoice: Record<string, unknown> | NormalizedInvoice) {
  const inv = 'items' in invoice ? invoice as NormalizedInvoice : normalizeInvoice(invoice as Record<string, unknown>);
  const text = payload.replace(/\r\n/g, '\n').replace(/\r/g, '\n');
  const parts = text.split('\n'); const epc = parts[0] === 'BCD' && parts[1] === '002'; const swiss = text.startsWith('SPC\n0200');
  if (!epc && !swiss) return { valid: false, issues: [{ code: 'QR_FORMAT_UNSUPPORTED' }] };
  const iban = parts.find(p => /^[A-Z]{2}\d{2}[A-Z0-9 ]+$/.test(p.replace(/ /g, '')))?.replace(/ /g, '');
  const amount = parts.find(p => /^\d+\.\d{2,3}$/.test(p)); const issues: Array<Record<string, unknown>> = [];
  if (iban && inv.identifiers.iban && iban.toUpperCase() !== inv.identifiers.iban.replace(/ /g, '').toUpperCase()) issues.push({ code: 'QR_IBAN_MISMATCH', severity: 'CRITICAL' });
  if (amount && inv.grandTotal && PreciseDecimal.from(amount).compare(PreciseDecimal.from(inv.grandTotal)) !== 0) issues.push({ code: 'QR_AMOUNT_MISMATCH', severity: 'CRITICAL' });
  return { valid: issues.length === 0, issues, format: epc ? 'EPC' : 'SWISS' };
}
