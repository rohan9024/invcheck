import { verifyNormalizedInvoice } from './arithmetic.js';
import { normalizeInvoice } from './normalizer.js';
import { repairInvoice } from './repair.js';
import { validateIBAN } from './checksums.js';

/**
 * Model Context Protocol (MCP) Standard Tool Definitions.
 * Allows Claude Code, Cursor, and agent frameworks to run invcheck natively.
 */
export const MCP_TOOLS = [
  {
    name: 'invcheck_verify',
    description: 'Verifies invoice extraction JSON for arithmetic correctness, VAT/tax calculations, and IBAN/EIN checksums.',
    annotations: { readOnlyHint: true },
    inputSchema: {
      type: 'object',
      properties: {
        invoice_json: {
          type: 'object',
          description: 'The raw JSON extracted from Docling, MarkItDown, or LLM vision models.'
        },
        tolerance: {
          type: 'number',
          description: 'Allowed rounding discrepancy in currency units (default 0.01).'
        }
      },
      required: ['invoice_json']
    }
  },
  {
    name: 'invcheck_repair',
    description: 'Suggests or applies guarded JSON patches for invoice data.',
    annotations: { readOnlyHint: false },
    inputSchema: {
      type: 'object',
      properties: {
        invoice_json: {
          type: 'object',
          description: 'The raw extracted invoice JSON payload to heal.'
        },
        mode: { type: 'string', enum: ['suggest', 'apply'] }
      },
      required: ['invoice_json']
    }
  },
  { name: 'invcheck_match_documents', description: 'Stateless invoice/PO/receipt matching.', annotations: { readOnlyHint: true }, inputSchema: { type: 'object', properties: { invoice: { type: 'object' }, purchase_order: { type: 'object' }, goods_receipt: { type: 'object' } }, required: ['invoice', 'purchase_order'] } },
  { name: 'invcheck_verify_qr', description: 'Cross-check EPC or Swiss payment QR payload.', annotations: { readOnlyHint: true }, inputSchema: { type: 'object', properties: { payload: { type: 'string' }, invoice_json: { type: 'object' } }, required: ['payload', 'invoice_json'] } },
  { name: 'invcheck_check_tax_id', description: 'Offline-first identifier status.', annotations: { readOnlyHint: true }, inputSchema: { type: 'object', properties: { value: { type: 'string' }, kind: { type: 'string' } }, required: ['value'] } },
  { name: 'invcheck_feedback', description: 'Build surgical LLM retry feedback.', annotations: { readOnlyHint: true }, inputSchema: { type: 'object', properties: { invoice_json: { type: 'object' } }, required: ['invoice_json'] } }
  ,{ name: 'invcheck_check_file', description: 'Auto-detect and verify JSON/XML/PDF/CSV input.', annotations: { readOnlyHint: true, idempotentHint: true }, inputSchema: { type: 'object', properties: { source: {}, pack: { type: 'string' }, mode: { enum: ['strict', 'normalize', 'repair'] } }, required: ['source'] } }
  ,{ name: 'invcheck_validate_einvoice', description: 'Run pure-code EN 16931 pre-flight rules.', annotations: { readOnlyHint: true, idempotentHint: true }, inputSchema: { type: 'object', properties: { invoice_json: { type: 'object' }, pack: { type: 'string' } }, required: ['invoice_json'] } }
  ,{ name: 'invcheck_match', description: 'Deterministic invoice/PO/GRN reconciliation.', annotations: { readOnlyHint: true, idempotentHint: true }, inputSchema: { type: 'object', properties: { invoice: { type: 'object' }, purchase_order: { type: 'object' }, goods_receipt: { type: 'object' } }, required: ['invoice', 'purchase_order'] } }
  ,{ name: 'invcheck_check_id', description: 'Offline identifier format and checksum check.', annotations: { readOnlyHint: true, idempotentHint: true }, inputSchema: { type: 'object', properties: { value: { type: 'string' }, kind: { type: 'string' } }, required: ['value'] } }
  ,{ name: 'invcheck_audit_hybrid_pdf', description: 'Cross-audit embedded legal XML against visual extraction.', annotations: { readOnlyHint: true, idempotentHint: true }, inputSchema: { type: 'object', properties: { pdf: { type: 'string' }, visual_invoice: { type: 'object' } }, required: ['pdf'] } }
];

export async function handleMcpCall(toolName: string, args: Record<string, unknown>): Promise<unknown> {
  const invoiceData = (args.invoice_json || {}) as Record<string, unknown>;
  const tolerance = (args.tolerance as number) || 0.01;

  if (toolName === 'invcheck_verify') {
    const norm = normalizeInvoice(invoiceData);
    return verifyNormalizedInvoice(norm, { tolerance });
  }

  if (toolName === 'invcheck_repair') {
    return repairInvoice(invoiceData, { tolerance });
  }
  if (toolName === 'invcheck_match_documents') {
    const { matchDocuments } = await import('./reconciliation.js');
    return matchDocuments(args.invoice as Record<string, unknown>, args.purchase_order as Record<string, unknown>, args.goods_receipt as Record<string, unknown> | undefined, tolerance);
  }
  if (toolName === 'invcheck_verify_qr') {
    const { verifyQrPayload } = await import('./reconciliation.js');
    return verifyQrPayload(String(args.payload ?? ''), invoiceData);
  }
  if (toolName === 'invcheck_feedback') {
    const { toLLMFeedback } = await import('./middleware.js');
    return { feedback: toLLMFeedback(verifyNormalizedInvoice(normalizeInvoice(invoiceData), { tolerance })) };
  }
  if (toolName === 'invcheck_check_tax_id') {
    const value = String(args.value ?? '').toUpperCase().replace(/[\s-]/g, '');
    const kind = String(args.kind ?? 'vat');
    const ok = kind === 'iban' ? validateIBAN(value) : /^[A-Z]{2}[A-Z0-9]{2,14}$/.test(value);
    return { format_ok: ok, checksum_ok: kind === 'iban' ? ok : null, registered: 'unknown', status: ok ? 'VALID' : 'INVALID' };
  }
  if (toolName === 'invcheck_validate_einvoice') {
    const { validateEInvoice } = await import('./en16931.js');
    return validateEInvoice(invoiceData, String(args.pack ?? 'en16931'));
  }
  if (toolName === 'invcheck_check_id') {
    const { checkTaxId } = await import('./ids.js');
    return checkTaxId(String(args.value ?? ''), String(args.kind ?? 'vat'));
  }
  if (toolName === 'invcheck_match') {
    const { matchDocuments } = await import('./reconciliation.js');
    return matchDocuments(args.invoice as Record<string, unknown>, args.purchase_order as Record<string, unknown>, args.goods_receipt as Record<string, unknown> | undefined);
  }
  if (toolName === 'invcheck_check_file') {
    const { checkFile } = await import('./ingestion.js');
    const source = typeof args.source === 'string' ? args.source : new Uint8Array(Buffer.from(String(args.source ?? ''), 'base64'));
    return checkFile(source, { mode: (args.mode as 'strict' | 'normalize' | 'repair') ?? 'strict', pack: String(args.pack ?? '') });
  }
  if (toolName === 'invcheck_audit_hybrid_pdf') {
    const { verifyHybridPdf } = await import('./ingestion.js');
    return verifyHybridPdf(String(args.pdf ?? ''), args.visual_invoice as Record<string, unknown> | undefined);
  }

  throw new Error(`Unknown MCP tool: ${toolName}`);
}

export async function serveMcp(): Promise<void> {
  let input = '';
  process.stdin.setEncoding('utf8');
  for await (const chunk of process.stdin) input += String(chunk);
  for (const line of input.split(/\r?\n/).filter(Boolean)) {
    try {
      if (Buffer.byteLength(line, 'utf8') > 1_000_000) throw new Error('MCP payload exceeds 1 MB safety limit');
      const request = JSON.parse(line) as { id?: unknown; method?: string; params?: Record<string, unknown> };
      let result: unknown = {};
      if (request.method === 'initialize') result = { protocolVersion: '2025-06-18', capabilities: { tools: {} }, serverInfo: { name: 'invcheck', version: '2.0.0' } };
      else if (request.method === 'tools/list') result = { tools: MCP_TOOLS };
      else if (request.method === 'tools/call') result = await handleMcpCall(String(request.params?.name), (request.params?.arguments ?? {}) as Record<string, unknown>);
      console.log(JSON.stringify({ jsonrpc: '2.0', id: request.id ?? null, result }));
    } catch (error) { console.log(JSON.stringify({ jsonrpc: '2.0', id: null, error: { code: -32603, message: String(error) } })); }
  }
}
