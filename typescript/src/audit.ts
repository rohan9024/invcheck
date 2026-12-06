import { createHash } from 'node:crypto';

export function canonicalJson(value: unknown): string {
  if (value === undefined) return 'null';
  if (value === null || typeof value !== 'object') return JSON.stringify(value);
  if (Array.isArray(value)) return `[${value.map(canonicalJson).join(',')}]`;
  const record = value as Record<string, unknown>;
  return `{${Object.keys(record).sort().map(key => `${JSON.stringify(key)}:${canonicalJson(record[key])}`).join(',')}}`;
}

export function sha256(value: unknown): string {
  return createHash('sha256').update(canonicalJson(value), 'utf8').digest('hex');
}

export function makeAuditReceipt(input: unknown, output: unknown, rulesPassed: string[], rulesFailed: string[], patchesApplied: unknown[] = []): Record<string, unknown> {
  return { algorithm: 'SHA-256', inputHash: sha256(input), outputHash: sha256(output), rulesetVersion: 'invcheck-en16931-2026.1', policyVersion: 'strict-1', rulesPassed: [...new Set(rulesPassed)].sort(), rulesFailed: [...new Set(rulesFailed)].sort(), patchesApplied };
}
