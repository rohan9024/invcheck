import { validateABN, validateIBAN, validateUSEIN } from './checksums.js';

export const IBAN_LENGTHS: Record<string, number> = { AT: 20, BE: 16, BG: 22, CH: 21, CY: 28, CZ: 24, DE: 22, DK: 18, EE: 20, ES: 24, FI: 18, FR: 27, GB: 22, GR: 27, HR: 21, HU: 28, IE: 22, IS: 26, IT: 27, LT: 20, LU: 20, LV: 21, MC: 27, MT: 31, NL: 18, NO: 15, PL: 28, PT: 25, RO: 24, SE: 24, SI: 19, SK: 24, SA: 24 };

export function validateBIC(value: string): boolean { return /^[A-Z]{6}[A-Z0-9]{2}([A-Z0-9]{3})?$/.test(value.replace(/\s/g, '').toUpperCase()); }
export function validateSIREN(value: string): boolean { return /^\d{9}$/.test(value.replace(/\s/g, '')) && validateLuhn(value); }
export function validateSIRET(value: string): boolean { return /^\d{14}$/.test(value.replace(/\s/g, '')) && validateLuhn(value); }
export function validateCNPJ(value: string): boolean {
  const clean = value.replace(/\D/g, ''); if (clean.length !== 14 || new Set(clean).size === 1) return false;
  const digit = (body: string, weights: number[]) => { const rem = body.split('').reduce((sum, n, i) => sum + Number(n) * weights[i], 0) % 11; return rem < 2 ? 0 : 11 - rem; };
  return Number(clean[12]) === digit(clean.slice(0, 12), [5,4,3,2,9,8,7,6,5,4,3,2]) && Number(clean[13]) === digit(clean.slice(0, 13), [6,5,4,3,2,9,8,7,6,5,4,3,2]);
}
export function validateGSTPAN(value: string): boolean { return /^[A-Z]{5}\d{4}[A-Z]$/.test(value.replace(/\s/g, '').toUpperCase()); }
export function validateJapanTNumber(value: string): boolean { return /^T\d{13}$/.test(value.replace(/\s/g, '').toUpperCase()); }

function validateLuhn(value: string): boolean { const digits = value.replace(/\D/g, '').split('').map(Number); if (!digits.length) return false; const parity = digits.length % 2; let total = 0; digits.forEach((digit, index) => { const n = index % 2 === parity ? digit * 2 : digit; total += n > 9 ? n - 9 : n; }); return total % 10 === 0; }

export function checkTaxId(value: string | undefined, kind = 'vat', country?: string): Record<string, unknown> {
  const clean = (value ?? '').replace(/[\s-]/g, '').toUpperCase(); let formatOk = false; let checksumOk: boolean | null = null;
  switch (kind.toLowerCase()) {
    case 'iban': formatOk = /^[A-Z]{2}[A-Z0-9]+$/.test(clean) && (!country || clean.startsWith(country.toUpperCase())); checksumOk = formatOk && validateIBAN(clean); break;
    case 'bic': case 'swift': formatOk = validateBIC(clean); break;
    case 'ein': formatOk = /^\d{9}$/.test(clean); checksumOk = validateUSEIN(clean); break;
    case 'abn': formatOk = /^\d{11}$/.test(clean); checksumOk = validateABN(clean); break;
    case 'gstin': case 'gst': formatOk = /^\d{2}[A-Z]{5}\d{4}[A-Z][1-9A-Z]Z[0-9A-Z]$/.test(clean); break;
    case 'siren': formatOk = /^\d{9}$/.test(clean); checksumOk = validateSIREN(clean); break;
    case 'siret': formatOk = /^\d{14}$/.test(clean); checksumOk = validateSIRET(clean); break;
    default: formatOk = /^[A-Z]{2}[A-Z0-9]{2,14}$/.test(clean);
  }
  return { value: clean, formatOk, checksumOk, registered: 'unknown', status: formatOk && checksumOk !== false ? 'VALID' : 'INVALID' };
}
