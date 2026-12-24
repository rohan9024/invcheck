import { normalizeInvoice } from './normalizer.js';
import { verifyNormalizedInvoice } from './arithmetic.js';

export interface EvidenceNode {
  field: string;
  value: unknown;
  source: string;
  fileHash?: string;
  page?: number;
  boundingBox?: unknown;
  sourceText?: string;
  extractorName?: string;
  extractorVersion?: string;
  confidence?: number;
}

export interface EvidenceGraph {
  nodes: EvidenceNode[];
  edges: Array<Record<string, unknown>>;
  supportingEvidence: Record<string, string[]>;
  contradictoryEvidence: Record<string, string[]>;
  mathValid: boolean;
  evidenceGrounded: boolean;
}

const FIELDS = ['invoiceId', 'subtotal', 'taxTotal', 'grandTotal', 'supplierName', 'identifiers.iban', 'identifiers.vatId'];

export function buildEvidenceGraph(source: Record<string, unknown>, representations: Array<Record<string, unknown>> = [], sourceName = 'primary'): EvidenceGraph {
  const nodes: EvidenceNode[] = [];
  for (const [name, raw] of [[sourceName, source] as [string, Record<string, unknown>], ...representations.map((value, index) => [`representation_${index + 1}`, value] as [string, Record<string, unknown>])]) {
    const invoice = normalizeInvoice(raw);
    for (const field of FIELDS) {
      const value = field.startsWith('identifiers.') ? invoice.identifiers[field.split('.')[1] as keyof typeof invoice.identifiers] : invoice[field as keyof typeof invoice];
      if (value === undefined || value === null || value === '') continue;
      nodes.push({ field, value, source: name });
    }
  }
  const byField: Record<string, string[]> = {};
  for (const node of nodes) (byField[node.field] ??= []).push(String(node.value));
  const contradictoryEvidence: Record<string, string[]> = {};
  for (const [field, values] of Object.entries(byField)) if (new Set(values).size > 1) contradictoryEvidence[field] = values;
  const mathValid = [source, ...representations].every(value => verifyNormalizedInvoice(normalizeInvoice(value)).verdict === 'PASS');
  return { nodes, edges: [], supportingEvidence: Object.fromEntries(Object.keys(byField).map(field => [field, nodes.filter(node => node.field === field).map((_, index) => String(index))])), contradictoryEvidence, mathValid, evidenceGrounded: nodes.length > 0 && Object.keys(contradictoryEvidence).length === 0 };
}

export function reconcileExtractors(extractA: Record<string, unknown>, extractB: Record<string, unknown>, nameA = 'extractor_a', nameB = 'extractor_b'): Record<string, unknown> {
  const left = normalizeInvoice(extractA);
  const right = normalizeInvoice(extractB);
  const disagreements = FIELDS.flatMap(field => {
    const a = field.startsWith('identifiers.') ? left.identifiers[field.split('.')[1] as keyof typeof left.identifiers] : left[field as keyof typeof left];
    const b = field.startsWith('identifiers.') ? right.identifiers[field.split('.')[1] as keyof typeof right.identifiers] : right[field as keyof typeof right];
    return String(a) === String(b) ? [] : [{ field, a, b }];
  });
  const reportA = verifyNormalizedInvoice(left);
  const reportB = verifyNormalizedInvoice(right);
  return { agreement: disagreements.length === 0, disagreements, candidates: { [nameA]: left, [nameB]: right }, mathValid: { [nameA]: reportA.verdict === 'PASS', [nameB]: reportB.verdict === 'PASS' }, warning: 'Arithmetic agreement alone does not prove ground-truth accuracy.', graph: buildEvidenceGraph(extractA, [extractB], nameA) };
}
