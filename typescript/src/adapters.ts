import { normalizeInvoice } from './normalizer.js';
import { NormalizedInvoice } from './types.js';

export function fromDocling(payload: Record<string, unknown>): NormalizedInvoice {
  const root = (payload.invoice ?? payload.data ?? payload) as Record<string, unknown>;
  return normalizeInvoice(root);
}
export function fromMarkItDown(payload: string | Record<string, unknown>): NormalizedInvoice {
  return normalizeInvoice(typeof payload === 'string' ? JSON.parse(payload) : payload);
}
export function fromTextract(payload: Record<string, unknown>): NormalizedInvoice { return normalizeInvoice(payload); }
export function fromAzure(payload: Record<string, unknown>): NormalizedInvoice { return normalizeInvoice(payload); }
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
