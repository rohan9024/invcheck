import { NormalizedInvoice } from './types.js';
import { normalizeInvoice, isNormalizedInvoice } from './normalizer.js';
import { PreciseDecimal } from './decimal.js';

export function validateEInvoice(input: Record<string, unknown> | NormalizedInvoice, pack = 'en16931') {
  const invoice = isNormalizedInvoice(input) ? input as NormalizedInvoice : normalizeInvoice(input as Record<string, unknown>);
  const findings: Array<Record<string, unknown>> = [];
  const add = (ruleId: string, field: string, message: string, btCode?: string, actual?: unknown, expected?: unknown) => findings.push({ ruleId, severity: 'fatal', btCode, path: field, actual, expected, message });
  if (!invoice.invoiceId) add('BR-01', 'invoiceId', 'Invoice identifier is mandatory.', 'BT-1');
  if (!invoice.invoiceDate) add('BR-02', 'invoiceDate', 'Invoice issue date is mandatory.', 'BT-2');
  if (!invoice.currency) add('BR-05', 'currency', 'Invoice currency is mandatory.', 'BT-5');
  if (!invoice.supplierName) add('BR-06', 'supplierName', 'Seller name is mandatory.', 'BT-27');
  if (!invoice.items.length) add('BR-16', 'items', 'At least one invoice line is required.', 'BG-25');
  const lineSum = invoice.items.reduce((sum, item) => sum.add(PreciseDecimal.from(item.lineTotal)), PreciseDecimal.from(0));
  if (invoice.items.length && invoice.subtotal !== undefined && lineSum.sub(PreciseDecimal.from(invoice.subtotal)).abs().compare(PreciseDecimal.from('0.02')) > 0) add('BR-CO-10', 'subtotal', 'Invoice line net amounts do not equal the document net total.', 'BT-106', invoice.subtotal, lineSum.toFixed(2));
  const expectedGrand = PreciseDecimal.from(invoice.subtotal ?? lineSum).add(PreciseDecimal.from(invoice.taxTotal ?? 0)).add(PreciseDecimal.from(invoice.shippingAmount ?? 0)).sub(PreciseDecimal.from(invoice.discountAmount ?? 0));
  if (invoice.grandTotal !== undefined && expectedGrand.sub(PreciseDecimal.from(invoice.grandTotal)).abs().compare(PreciseDecimal.from('0.02')) > 0) add('BR-CO-15', 'grandTotal', 'Tax-inclusive total does not reconcile.', 'BT-112', invoice.grandTotal, expectedGrand.toFixed(2));
  return { isValid: findings.length === 0, profile: pack, findings, ruleset: 'pure-code-en16931-2026.1', officialValidatorInvoked: false };
}

export function toUblPayload(input: Record<string, unknown> | NormalizedInvoice) {
  const invoice = isNormalizedInvoice(input) ? input as NormalizedInvoice : normalizeInvoice(input as Record<string, unknown>);
  const validation = validateEInvoice(invoice);
  return { valid: validation.isValid, invoice, bt: { 'BT-1': invoice.invoiceId, 'BT-2': invoice.invoiceDate, 'BT-5': invoice.currency, 'BT-27': invoice.supplierName, 'BT-106': invoice.subtotal, 'BT-110': invoice.taxTotal, 'BT-112': invoice.grandTotal }, findings: validation.findings };
}
export function toCiiReadyDict(input: Record<string, unknown> | NormalizedInvoice) { const payload = toUblPayload(input); return { CrossIndustryInvoice: payload.invoice, validation: { valid: payload.valid, findings: payload.findings } }; }
export function runOfficialValidator(xml: string, validator?: ((xml: string) => unknown) | undefined) { return validator ? { invoked: true, official: true, result: validator(xml) } : { invoked: false, official: false, reason: 'No external validator configured.' }; }

const UBL = 'urn:oasis:names:specification:ubl:schema:xsd:Invoice-2';
const CAC = 'urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2';
const CBC = 'urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2';
const CII = 'urn:un:unece:uncefact:data:standard:CrossIndustryInvoice:100';
const RAM = 'urn:un:unece:uncefact:data:standard:ReusableAggregateBusinessInformationEntity:100';
const CUSTOMIZATION: Record<string, string> = {
  en16931: 'urn:cen.eu:en16931:2017',
  xrechnung: 'urn:cen.eu:en16931:2017#compliant#urn:xeinkauf.de:kosit:xrechnung_3.0',
  peppol: 'urn:cen.eu:en16931:2017#compliant#urn:fdc:peppol.eu:2017:poacc:billing:3.0',
  'factur-x': 'urn:cen.eu:en16931:2017'
};
const xmlEscape = (value: unknown) => String(value ?? '').replace(/[&<>'"]/g, char => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', "'": '&apos;', '"': '&quot;' }[char] ?? char));
const amount = (value: unknown) => Number(value ?? 0).toFixed(2);
const tag = (namespace: string, name: string, value: unknown, attrs = '') => `<${namespace}:${name}${attrs}>${xmlEscape(value)}</${namespace}:${name}>`;

export function toUblXml(input: Record<string, unknown> | NormalizedInvoice, profile: 'en16931' | 'xrechnung' | 'peppol' = 'en16931', options: { validate?: boolean } = {}): string {
  if (!(profile in CUSTOMIZATION)) throw new Error('profile must be en16931, xrechnung, or peppol');
  const invoice = isNormalizedInvoice(input) ? input as NormalizedInvoice : normalizeInvoice(input as Record<string, unknown>);
  if (options.validate !== false) { const result = validateEInvoice(invoice, profile === 'xrechnung' ? 'eu-de' : profile === 'peppol' ? 'eu-peppol' : 'en16931'); if (!result.isValid) throw new Error(`Cannot serialize invalid invoice: ${result.findings.map(f => `${String(f.ruleId)} (${String(f.path)})`).join(', ')}`); }
  const credit = Number(invoice.grandTotal ?? 0) < 0 || invoice.items.some(item => Number(item.lineTotal) < 0); const root = credit ? 'CreditNote' : 'Invoice'; const rootNamespace = credit ? 'urn:oasis:names:specification:ubl:schema:xsd:CreditNote-2' : UBL;
  const lines = invoice.items.map((item, index) => `<cac:${credit ? 'CreditNoteLine' : 'InvoiceLine'}>${tag('cbc', 'ID', index + 1)}${tag('cbc', credit ? 'CreditedQuantity' : 'InvoicedQuantity', Number(item.quantity).toFixed(4))}${tag('cbc', 'LineExtensionAmount', amount(item.lineTotal), ` currencyID="${xmlEscape(invoice.currency)}"`)}<cac:Item>${tag('cbc', 'Name', item.description)}</cac:Item><cac:Price>${tag('cbc', 'PriceAmount', amount(item.unitPrice), ` currencyID="${xmlEscape(invoice.currency)}"`)}</cac:Price></cac:${credit ? 'CreditNoteLine' : 'InvoiceLine'}>`).join('');
  const rate = invoice.taxBrackets[0]?.rate ?? (Number(invoice.subtotal) ? (Number(invoice.taxTotal ?? 0) / Number(invoice.subtotal) * 100) : 0);
  const tax = `<cac:TaxTotal>${tag('cbc', 'TaxAmount', amount(invoice.taxTotal), ` currencyID="${xmlEscape(invoice.currency)}"`)}<cac:TaxSubtotal>${tag('cbc', 'TaxableAmount', amount(invoice.subtotal), ` currencyID="${xmlEscape(invoice.currency)}"`)}${tag('cbc', 'TaxAmount', amount(invoice.taxTotal), ` currencyID="${xmlEscape(invoice.currency)}"`)}<cac:TaxCategory>${tag('cbc', 'ID', Number(rate) === 0 ? 'Z' : 'S')}${tag('cbc', 'Percent', amount(rate))}<cac:TaxScheme>${tag('cbc', 'ID', 'VAT')}</cac:TaxScheme></cac:TaxCategory></cac:TaxSubtotal></cac:TaxTotal>`;
  return `<?xml version="1.0" encoding="UTF-8"?><${root} xmlns="${rootNamespace}" xmlns:cac="${CAC}" xmlns:cbc="${CBC}">${tag('cbc', 'CustomizationID', CUSTOMIZATION[profile])}${tag('cbc', 'ProfileID', profile)}${tag('cbc', 'ID', invoice.invoiceId)}${tag('cbc', 'IssueDate', invoice.invoiceDate)}${tag('cbc', 'DocumentCurrencyCode', invoice.currency)}<cac:AccountingSupplierParty><cac:Party><cac:PartyName>${tag('cbc', 'Name', invoice.supplierName)}</cac:PartyName>${invoice.identifiers.vatId ? `<cac:PartyTaxScheme>${tag('cbc', 'CompanyID', invoice.identifiers.vatId)}</cac:PartyTaxScheme>` : ''}</cac:Party></cac:AccountingSupplierParty>${invoice.identifiers.iban ? `<cac:PaymentMeans><cac:PayeeFinancialAccount>${tag('cbc', 'ID', invoice.identifiers.iban)}</cac:PayeeFinancialAccount></cac:PaymentMeans>` : ''}${tax}<cac:LegalMonetaryTotal>${tag('cbc', 'LineExtensionAmount', amount(invoice.subtotal), ` currencyID="${xmlEscape(invoice.currency)}"`)}${tag('cbc', 'TaxExclusiveAmount', amount(invoice.subtotal), ` currencyID="${xmlEscape(invoice.currency)}"`)}${tag('cbc', 'TaxInclusiveAmount', amount(invoice.grandTotal), ` currencyID="${xmlEscape(invoice.currency)}"`)}${tag('cbc', 'PayableAmount', amount(invoice.grandTotal), ` currencyID="${xmlEscape(invoice.currency)}"`)}</cac:LegalMonetaryTotal>${lines}</${root}>`;
}

export function toCiiXml(input: Record<string, unknown> | NormalizedInvoice, profile: 'en16931' | 'xrechnung' | 'factur-x' = 'en16931', options: { validate?: boolean } = {}): string {
  if (!(profile in CUSTOMIZATION)) throw new Error('profile must be en16931, xrechnung, or factur-x');
  const invoice = isNormalizedInvoice(input) ? input as NormalizedInvoice : normalizeInvoice(input as Record<string, unknown>);
  if (options.validate !== false) { const result = validateEInvoice(invoice, profile === 'xrechnung' ? 'eu-de' : 'en16931'); if (!result.isValid) throw new Error(`Cannot serialize invalid invoice: ${result.findings.map(f => String(f.ruleId)).join(', ')}`); }
  const lines = invoice.items.map((item, index) => `<ram:IncludedSupplyChainTradeLineItem><ram:AssociatedDocumentLineDocument>${tag('ram', 'LineID', index + 1)}</ram:AssociatedDocumentLineDocument><ram:SpecifiedTradeProduct>${tag('ram', 'Name', item.description)}</ram:SpecifiedTradeProduct><ram:SpecifiedLineTradeAgreement><ram:NetPriceProductTradePrice>${tag('ram', 'ChargeAmount', amount(item.unitPrice))}</ram:NetPriceProductTradePrice></ram:SpecifiedLineTradeAgreement><ram:SpecifiedLineTradeDelivery>${tag('ram', 'BilledQuantity', Number(item.quantity).toFixed(4))}</ram:SpecifiedLineTradeDelivery><ram:SpecifiedLineTradeSettlement>${tag('ram', 'LineTotalAmount', amount(item.lineTotal))}</ram:SpecifiedLineTradeSettlement></ram:IncludedSupplyChainTradeLineItem>`).join('');
  const seller = `<ram:ApplicableHeaderTradeAgreement><ram:SellerTradeParty>${tag('ram', 'Name', invoice.supplierName)}</ram:SellerTradeParty></ram:ApplicableHeaderTradeAgreement>`;
  const payment = invoice.identifiers.iban ? `<ram:SpecifiedTradeSettlementPaymentMeans><ram:PayeePartyCreditorFinancialAccount>${tag('ram', 'IBANID', invoice.identifiers.iban)}</ram:PayeePartyCreditorFinancialAccount></ram:SpecifiedTradeSettlementPaymentMeans>` : '';
  return `<?xml version="1.0" encoding="UTF-8"?><rsm:CrossIndustryInvoice xmlns:rsm="${CII}" xmlns:ram="${RAM}"><ram:ExchangedDocumentContext><ram:GuidelineSpecifiedDocumentContextParameter>${tag('ram', 'ID', CUSTOMIZATION[profile])}</ram:GuidelineSpecifiedDocumentContextParameter></ram:ExchangedDocumentContext><ram:ExchangedDocument>${tag('ram', 'ID', invoice.invoiceId)}<ram:IssueDateTime>${tag('ram', 'DateTimeString', invoice.invoiceDate)}</ram:IssueDateTime></ram:ExchangedDocument><ram:SupplyChainTradeTransaction>${seller}${lines}<ram:ApplicableHeaderTradeSettlement>${tag('ram', 'InvoiceCurrencyCode', invoice.currency)}${payment}<ram:SpecifiedTradeSettlementHeaderMonetarySummation>${tag('ram', 'LineTotalAmount', amount(invoice.subtotal))}${tag('ram', 'TaxBasisTotalAmount', amount(invoice.subtotal))}${tag('ram', 'TaxTotalAmount', amount(invoice.taxTotal))}${tag('ram', 'GrandTotalAmount', amount(invoice.grandTotal))}${tag('ram', 'DuePayableAmount', amount(invoice.grandTotal))}</ram:SpecifiedTradeSettlementHeaderMonetarySummation></ram:ApplicableHeaderTradeSettlement></ram:SupplyChainTradeTransaction></rsm:CrossIndustryInvoice>`;
}

export const to_ubl_xml = toUblXml;
export const to_cii_xml = toCiiXml;
