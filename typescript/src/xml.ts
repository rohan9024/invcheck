import { NormalizedInvoice, NormalizedLineItem } from './types.js';

/** Small, defensive UBL/CII pre-flight reader. It is not a Schematron engine. */
export function parseXmlInvoice(xml: string): NormalizedInvoice {
  if (new TextEncoder().encode(xml).length > 5_000_000) throw new Error('XML payload exceeds 5 MB safety limit');
  if (/<!\s*(DOCTYPE|ENTITY)\b/i.test(xml)) throw new Error('DOCTYPE and ENTITY declarations are rejected');
  let depth = 0; let max = 0;
  for (const token of xml.matchAll(/<\/?[A-Za-z_][^>]*?>/g)) {
    if (token[0].startsWith('</')) depth -= 1; else if (!token[0].endsWith('/>')) { depth += 1; max = Math.max(max, depth); }
    if (max > 64) throw new Error('XML nesting exceeds safety limit');
  }
  const text = (names: string[]): string | undefined => {
    for (const name of names) { const m = xml.match(new RegExp(`<[^>]*:?${name}[^>]*>([^<]*)<\\/[^>]*:?${name}>`, 'i')); if (m) return m[1].trim(); }
    return undefined;
  };
  const lines = [...xml.matchAll(/<(?:[A-Za-z0-9_]+:)?(?:InvoiceLine|CreditNoteLine)[^>]*>([\s\S]*?)<\/(?:[A-Za-z0-9_]+:)?(?:InvoiceLine|CreditNoteLine)>/gi)].map(m => {
    const body = m[1]; const get = (n: string[]) => n.map(x => body.match(new RegExp(`<[^>]*:?${x}[^>]*>([^<]*)<\\/[^>]*:?${x}>`, 'i'))?.[1]).find(Boolean);
    return { description: get(['Name']) ?? 'Item', quantity: get(['InvoicedQuantity', 'CreditedQuantity']) ?? '1', unit_price: get(['PriceAmount']) ?? '0', line_total: get(['LineExtensionAmount', 'LineTotalAmount']) ?? '0' };
  });
  const normalizedLines: NormalizedLineItem[] = lines.map(line => ({ description: line.description, quantity: line.quantity, unitPrice: line.unit_price, lineTotal: line.line_total, raw: line }));
  return {
    invoiceId: text(['ID', 'InvoiceNumber']), currency: text(['DocumentCurrencyCode', 'CurrencyCode']),
    subtotal: text(['TaxExclusiveAmount', 'LineExtensionAmount']), taxTotal: text(['TaxTotalAmount']), grandTotal: text(['PayableAmount', 'GrandTotalAmount']),
    items: normalizedLines, taxBrackets: [], identifiers: { iban: text(['IBANID', 'IBAN']), vatId: text(['CompanyID', 'VATRegistration']) }, raw: { xml }
  };
}
