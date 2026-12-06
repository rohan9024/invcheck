export const MUTATIONS = ['ocr_digit_swap', 'decimal_shift', 'rounding_drift', 'net_gross_swap', 'vlm_digit_fudge', 'duplicate_row', 'iban_tamper', 'wrong_vat_rate', 'missing_br_de_field', 'credit_note_sign_flip', 'xxe_payload'] as const;
export type FuzzMutation = typeof MUTATIONS[number];

export function corruptInvoice(invoice: Record<string, unknown>, mutation: FuzzMutation = 'ocr_digit_swap', seed = 42): [unknown, Record<string, unknown>] {
  void seed; const payload = JSON.parse(JSON.stringify(invoice)) as Record<string, unknown>; const items = (payload.line_items ?? payload.items ?? []) as Array<Record<string, unknown>>;
  if (mutation === 'xxe_payload') return ['<!DOCTYPE Invoice [<!ENTITY xxe "boom">]><Invoice>&xxe;</Invoice>', { mutation, expected_fault: 'XML_SECURITY_DTD_OR_ENTITY_REJECTED' }];
  if (mutation === 'ocr_digit_swap' && items[0]) { const value = String(items[0].line_total ?? '0'); items[0].line_total = value.includes('8') ? value.replace('8', '3') : `${value.slice(0, -1)}8`; }
  else if (mutation === 'decimal_shift' && items[0]) items[0].line_total = String(Number(items[0].line_total ?? 0) * 10);
  else if (mutation === 'rounding_drift') payload.grand_total = String(Number(payload.grand_total ?? 0) + 0.01);
  else if (mutation === 'net_gross_swap') [payload.subtotal, payload.grand_total] = [payload.grand_total, payload.subtotal];
  else if (mutation === 'vlm_digit_fudge') payload.invoice_number = String(payload.invoice_number ?? 'INV').replace('0', '8');
  else if (mutation === 'duplicate_row' && items[0]) items.push({ ...items[0] });
  else if (mutation === 'iban_tamper') payload.supplier_iban = `${String(payload.supplier_iban ?? 'DE89370400440532013000').slice(0, -1)}1`;
  else if (mutation === 'wrong_vat_rate') payload.tax_total = String(Number(payload.tax_total ?? 0) + 1);
  else if (mutation === 'missing_br_de_field') delete payload.invoice_number;
  else if (mutation === 'credit_note_sign_flip') for (const key of ['subtotal', 'tax_total', 'grand_total']) if (key in payload) payload[key] = String(-Number(payload[key]));
  return [payload, { mutation, expected_fault: 'deterministic_verification_failure' }];
}

export function generateFuzzSuite(baseInvoice: Record<string, unknown>, count = 20, seed = 42) { return Array.from({ length: count }, (_, index) => { const mutation = MUTATIONS[index % MUTATIONS.length]; const [payload, expected] = corruptInvoice(baseInvoice, mutation, seed + index); return { case: index, mutation, payload, expected }; }); }
