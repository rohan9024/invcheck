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
  const documentBlock = xml.match(/<(?:[A-Za-z0-9_]+:)?ExchangedDocument\b[^>]*>([\s\S]*?)<\/(?:[A-Za-z0-9_]+:)?ExchangedDocument>/i)?.[1];
  const documentText = (names: string[]) => documentBlock ? names.map(name => documentBlock.match(new RegExp(`<[^>]*:?${name}[^>]*>([^<]*)<\\/[^>]*:?${name}>`, 'i'))?.[1]).find(Boolean) : undefined;
  const lines = [...xml.matchAll(/<(?:[A-Za-z0-9_]+:)?(?:InvoiceLine|CreditNoteLine|IncludedSupplyChainTradeLineItem)[^>]*>([\s\S]*?)<\/(?:[A-Za-z0-9_]+:)?(?:InvoiceLine|CreditNoteLine|IncludedSupplyChainTradeLineItem)>/gi)].map(m => {
    const body = m[1]; const get = (n: string[]) => n.map(x => body.match(new RegExp(`<[^>]*:?${x}[^>]*>([^<]*)<\\/[^>]*:?${x}>`, 'i'))?.[1]).find(Boolean);
    return { description: get(['Name']) ?? 'Item', quantity: get(['InvoicedQuantity', 'CreditedQuantity', 'BilledQuantity']) ?? '1', unit_price: get(['PriceAmount', 'ChargeAmount']) ?? '0', line_total: get(['LineExtensionAmount', 'LineTotalAmount']) ?? '0' };
  });
  const normalizedLines: NormalizedLineItem[] = lines.map(line => ({ description: line.description, quantity: line.quantity, unitPrice: line.unit_price, lineTotal: line.line_total, raw: line }));
  const account = xml.match(/<(?:[A-Za-z0-9_]+:)?(?:PayeeFinancialAccount|PayeePartyCreditorFinancialAccount)\b[^>]*>[\s\S]*?<(?:[A-Za-z0-9_]+:)?(?:ID|IBANID)[^>]*>([^<]*)<\/(?:[A-Za-z0-9_]+:)?(?:ID|IBANID)>/i)?.[1];
  const sellerName = xml.match(/<(?:[A-Za-z0-9_]+:)?SellerTradeParty\b[^>]*>[\s\S]*?<(?:[A-Za-z0-9_]+:)?Name[^>]*>([^<]*)<\/(?:[A-Za-z0-9_]+:)?Name>/i)?.[1];
  return {
    invoiceId: documentText(['ID']) ?? text(['InvoiceNumber', 'ID']), invoiceDate: documentText(['DateTimeString']) ?? text(['IssueDate']), supplierName: sellerName ?? text(['RegistrationName', 'PartyName', 'Name']), currency: text(['DocumentCurrencyCode', 'InvoiceCurrencyCode', 'CurrencyCode']),
    subtotal: text(['TaxExclusiveAmount', 'LineExtensionAmount', 'TaxBasisTotalAmount']), taxTotal: text(['TaxTotalAmount', 'TaxAmount']), grandTotal: text(['PayableAmount', 'GrandTotalAmount']),
    items: normalizedLines, taxBrackets: [], identifiers: { iban: text(['IBANID', 'IBAN']) ?? account, vatId: text(['CompanyID', 'VATRegistration']) }, raw: { xml }
  };
}
