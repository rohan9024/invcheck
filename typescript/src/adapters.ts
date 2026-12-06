import { normalizeInvoice } from './normalizer.js';
import { NormalizedInvoice } from './types.js';

export function fromDocling(payload: Record<string, unknown>): NormalizedInvoice {
  const root = (payload.invoice ?? payload.data ?? payload) as Record<string, unknown>;
  return normalizeInvoice(root);
}
export function fromMarkItDown(payload: string | Record<string, unknown>): NormalizedInvoice {
  return normalizeInvoice(typeof payload === 'string' ? JSON.parse(payload) : payload);
}
export function fromTextract(payload: Record<string, unknown>): NormalizedInvoice {
  const document = Array.isArray(payload.ExpenseDocuments) ? payload.ExpenseDocuments[0] as Record<string, unknown> : undefined;
  if (!document) return normalizeInvoice(payload);
  const flat: Record<string, unknown> = {}; const summary = Array.isArray(document.SummaryFields) ? document.SummaryFields : [];
  for (const field of summary) {
    const row = field as Record<string, unknown>; const type = String((row.Type as Record<string, unknown> | undefined)?.Text ?? '').toUpperCase(); const value = String((row.ValueDetection as Record<string, unknown> | undefined)?.Text ?? '');
    if (type.includes('INVOICE_RECEIPT_ID') || type.includes('INVOICE_NUMBER')) flat.invoice_number = value;
    else if (type.includes('INVOICE_RECEIPT_DATE')) flat.invoice_date = value;
    else if (type.includes('VENDOR_NAME')) flat.supplier_name = value;
    else if (type.includes('SUBTOTAL')) flat.subtotal = value;
    else if (type.includes('TAX')) flat.tax_total = value;
    else if (type.includes('TOTAL')) flat.grand_total = value;
  }
  const items: Record<string, unknown>[] = [];
  for (const group of (Array.isArray(document.LineItemGroups) ? document.LineItemGroups : [])) for (const line of ((group as Record<string, unknown>).LineItems as unknown[] ?? [])) {
    const item: Record<string, unknown> = {}; for (const field of (((line as Record<string, unknown>).LineItemExpenseFields as unknown[]) ?? [])) { const row = field as Record<string, unknown>; const type = String((row.Type as Record<string, unknown> | undefined)?.Text ?? '').toUpperCase(); const value = String((row.ValueDetection as Record<string, unknown> | undefined)?.Text ?? ''); if (type.includes('ITEM') || type.includes('DESCRIPTION')) item.description = value; else if (type.includes('QUANTITY')) item.quantity = value; else if (type.includes('UNIT_PRICE') || type === 'PRICE') item.unit_price = value; else if (type.includes('TOTAL') || type.includes('EXPENSE_ROW')) item.line_total = value; } items.push(item);
  }
  flat.line_items = items; return normalizeInvoice(flat);
}
export function fromAzure(payload: Record<string, unknown>): NormalizedInvoice {
  const document = Array.isArray(payload.documents) ? payload.documents[0] as Record<string, unknown> : payload; const fields = (document.fields ?? payload.fields ?? {}) as Record<string, unknown>; const value = (name: string) => { const field = fields[name] as Record<string, unknown> | undefined; return field?.value ?? field?.content; };
  if (Object.keys(fields).length === 0) return normalizeInvoice(payload);
  return normalizeInvoice({ invoice_number: value('InvoiceId'), invoice_date: value('InvoiceDate'), due_date: value('DueDate'), supplier_name: value('VendorName'), supplier_vat: value('VendorTaxId'), customer_name: value('CustomerName'), subtotal: value('SubTotal'), tax_total: value('TotalTax'), grand_total: value('InvoiceTotal'), line_items: Array.isArray((fields.Items as Record<string, unknown> | undefined)?.value) ? ((fields.Items as Record<string, unknown>).value as unknown[]).map(row => { const item = (row as Record<string, unknown>).value as Record<string, unknown>; return { description: (item.Description as Record<string, unknown> | undefined)?.content, quantity: (item.Quantity as Record<string, unknown> | undefined)?.content, unit_price: (item.UnitPrice as Record<string, unknown> | undefined)?.content, line_total: (item.Amount as Record<string, unknown> | undefined)?.content }; }) : [] });
}
export function fromGoogleDocumentAI(payload: Record<string, unknown>): NormalizedInvoice {
  const entities = Array.isArray(payload.entities) ? payload.entities : [];
  const flat: Record<string, unknown> = {};
  for (const entity of entities) {
    if (typeof entity === 'object' && entity) {
      const e = entity as Record<string, unknown>;
      flat[String(e.type ?? '')] = e.mentionText ?? e.normalizedValue ?? '';
    }
  }
  return normalizeInvoice(flat);
}
export function fromLLM(payload: Record<string, unknown>): NormalizedInvoice { return normalizeInvoice(payload); }

export function fromReducto(payload: Record<string, unknown>): NormalizedInvoice { return normalizeInvoice((payload.result ?? payload.document ?? payload.invoice ?? payload) as Record<string, unknown>); }
export function fromVeryfi(payload: Record<string, unknown>): NormalizedInvoice { return normalizeInvoice(payload); }
export function fromMistralOCR(payload: Record<string, unknown> | string): NormalizedInvoice { return normalizeInvoice(typeof payload === 'string' ? JSON.parse(payload) : payload); }

const EXTRACTOR_ADAPTERS = new Map<string, (payload: any) => NormalizedInvoice>([
  ['docling', fromDocling], ['markitdown', fromMarkItDown], ['textract', fromTextract], ['azure', fromAzure], ['google_docai', fromGoogleDocumentAI], ['reducto', fromReducto], ['veryfi', fromVeryfi], ['mistral_ocr', fromMistralOCR]
]);
export function registerExtractorAdapter(name: string, adapter: (payload: any) => NormalizedInvoice): void { EXTRACTOR_ADAPTERS.set(name.toLowerCase(), adapter); }
export function fromExtractor(name: string, payload: unknown): NormalizedInvoice { const adapter = EXTRACTOR_ADAPTERS.get(name.toLowerCase()); if (!adapter) throw new Error(`Unknown extractor adapter: ${name}`); return adapter(payload); }
