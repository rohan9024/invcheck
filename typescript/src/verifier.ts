import { createHmac, randomBytes, timingSafeEqual } from 'node:crypto';
import { normalizeInvoice } from './normalizer.js';
import { verifyNormalizedInvoice } from './arithmetic.js';

export class PaymentBlocked extends Error {}

function b64(value: Buffer): string { return value.toString('base64url'); }
function canonical(value: unknown): string { return JSON.stringify(value, Object.keys((value ?? {}) as object).sort()); }

export class InvoiceVerifier {
  private readonly secretKey: Buffer;
  private readonly replayStore = new Set<string>();

  constructor(secretKey: string | Buffer) { this.secretKey = Buffer.isBuffer(secretKey) ? secretKey : Buffer.from(secretKey); }

  verify(invoice: Record<string, unknown>, options = {}) { return verifyNormalizedInvoice(normalizeInvoice(invoice), options); }

  authorize(invoice: Record<string, unknown>, options: { requireHumanOver?: number; humanApproved?: boolean; expiresIn?: number } = {}): { decision: 'APPROVED'; token: string; expiresAt: number } {
    const normalized = normalizeInvoice(invoice);
    const report = this.verify(invoice);
    if (report.verdict !== 'PASS' || report.riskVerdict === 'BLOCKED' || report.riskVerdict === 'REVIEW_REQUIRED') throw new PaymentBlocked(`VERIFICATION_${report.verdict}`);
    if (options.requireHumanOver !== undefined && Number(normalized.grandTotal ?? 0) > options.requireHumanOver && !options.humanApproved) throw new PaymentBlocked('HUMAN_APPROVAL_REQUIRED');
    const now = Math.floor(Date.now() / 1000);
    const claims = { invoiceHash: createHmac('sha256', this.secretKey).update(canonical(normalized)).digest('hex'), supplierId: normalized.supplierName, iban: normalized.identifiers.iban, amountMinorUnits: String(Math.round(Number(normalized.grandTotal ?? 0) * 100)), currency: normalized.currency, policyVersion: 'none', complianceStatus: 'generic', issuedAt: now, expiresAt: now + (options.expiresIn ?? 900), nonce: b64(randomBytes(18)), humanApproved: Boolean(options.humanApproved) };
    const body = b64(Buffer.from(canonical(claims)));
    const signature = b64(createHmac('sha256', this.secretKey).update(body).digest());
    return { decision: 'APPROVED', token: `v1.${body}.${signature}`, expiresAt: claims.expiresAt };
  }

  verifyAuthorizationToken(token: string, invoice: Record<string, unknown>): { valid: true; claims: Record<string, unknown> } {
    const parts = token.split('.');
    if (parts.length !== 3) throw new PaymentBlocked('INVALID_TOKEN');
    const [, body, signature] = parts;
    const expected = createHmac('sha256', this.secretKey).update(body).digest();
    const actual = Buffer.from(signature, 'base64url');
    if (actual.length !== expected.length || !timingSafeEqual(actual, expected)) throw new PaymentBlocked('INVALID_SIGNATURE');
    let claims: Record<string, unknown>;
    try { claims = JSON.parse(Buffer.from(body, 'base64url').toString('utf8')) as Record<string, unknown>; } catch { throw new PaymentBlocked('INVALID_TOKEN'); }
    if (this.replayStore.has(String(claims.nonce))) throw new PaymentBlocked('TOKEN_REPLAY_DETECTED');
    if (Math.floor(Date.now() / 1000) >= Number(claims.expiresAt)) throw new PaymentBlocked('TOKEN_EXPIRED');
    const normalized = normalizeInvoice(invoice);
    const actualHash = createHmac('sha256', this.secretKey).update(canonical(normalized)).digest('hex');
    if (actualHash !== claims.invoiceHash) throw new PaymentBlocked('TOKEN_BINDING_MISMATCH');
    this.replayStore.add(String(claims.nonce));
    return { valid: true, claims };
  }
}
