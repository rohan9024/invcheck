import { RoundingMode } from './types.js';

/** Exact decimal arithmetic backed only by BigInt. */
export class PreciseDecimal {
  private constructor(private readonly coefficient: bigint, private readonly scale: number) {}

  public static from(val: number | string | bigint | PreciseDecimal | undefined | null): PreciseDecimal {
    if (val === undefined || val === null) return new PreciseDecimal(0n, 0);
    if (val instanceof PreciseDecimal) return val;
    if (typeof val === 'bigint') return new PreciseDecimal(val, 0);
    return PreciseDecimal.fromString(String(val));
  }

  private static fromString(raw: string): PreciseDecimal {
    let text = raw.trim().replace(/\s/g, '').replace(/[€$£₹]/g, '');
    let negative = false;
    if (text.startsWith('(') && text.endsWith(')')) { negative = true; text = text.slice(1, -1); }
    if (text.endsWith('-')) { negative = true; text = text.slice(0, -1); }
    if (text.startsWith('-')) { negative = !negative; text = text.slice(1); }
    text = text.replace(/'/g, '');
    if (text.includes(',') && text.includes('.')) {
      text = text.lastIndexOf(',') > text.lastIndexOf('.') ? text.replace(/\./g, '').replace(',', '.') : text.replace(/,/g, '');
    } else if (text.includes(',')) {
      const parts = text.split(',');
      text = parts.length === 2 && parts[1].length <= 4 ? `${parts[0]}.${parts[1]}` : text.replace(/,/g, '');
    }
    text = text.replace(/[^0-9.]/g, '');
    if (!text || text === '.') return new PreciseDecimal(0n, 0);
    const [whole, fraction = ''] = text.split('.');
    const scale = fraction.length;
    const coefficient = BigInt(`${whole || '0'}${fraction}` || '0');
    return new PreciseDecimal(negative ? -coefficient : coefficient, scale).normalized();
  }

  private normalized(): PreciseDecimal {
    let c = this.coefficient; let s = this.scale;
    while (s > 0 && c % 10n === 0n) { c /= 10n; s -= 1; }
    return new PreciseDecimal(c, s);
  }

  private align(other: PreciseDecimal): [bigint, bigint, number] {
    const scale = Math.max(this.scale, other.scale);
    return [this.coefficient * 10n ** BigInt(scale - this.scale), other.coefficient * 10n ** BigInt(scale - other.scale), scale];
  }

  public add(other: PreciseDecimal): PreciseDecimal { const [a, b, s] = this.align(other); return new PreciseDecimal(a + b, s).normalized(); }
  public sub(other: PreciseDecimal): PreciseDecimal { const [a, b, s] = this.align(other); return new PreciseDecimal(a - b, s).normalized(); }
  public mul(other: PreciseDecimal): PreciseDecimal { return new PreciseDecimal(this.coefficient * other.coefficient, this.scale + other.scale).normalized(); }
  public div(other: PreciseDecimal, precision = 18): PreciseDecimal {
    if (other.coefficient === 0n) throw new RangeError('Division by zero');
    const sign = (this.coefficient < 0n) === (other.coefficient < 0n) ? 1n : -1n;
    const a = this.coefficient < 0n ? -this.coefficient : this.coefficient;
    const b = other.coefficient < 0n ? -other.coefficient : other.coefficient;
    return new PreciseDecimal(sign * ((a * 10n ** BigInt(precision)) / b), precision + this.scale - other.scale).normalized();
  }
  public abs(): PreciseDecimal { return new PreciseDecimal(this.coefficient < 0n ? -this.coefficient : this.coefficient, this.scale); }
  public compare(other: PreciseDecimal): number { const [a, b] = this.align(other); return a < b ? -1 : a > b ? 1 : 0; }
  public isZero(): boolean { return this.coefficient === 0n; }
  public isPositive(): boolean { return this.coefficient > 0n; }
  public round(decimals = 2, mode: RoundingMode = 'HALF_UP'): PreciseDecimal {
    if (this.scale <= decimals) return this;
    const factor = 10n ** BigInt(this.scale - decimals);
    const negative = this.coefficient < 0n;
    const abs = negative ? -this.coefficient : this.coefficient;
    let q = abs / factor; const r = abs % factor; const half = factor / 2n;
    const up = mode === 'HALF_UP' ? r >= half : r > half || (r === half && q % 2n === 1n);
    if (up) q += 1n;
    return new PreciseDecimal(negative ? -q : q, decimals).normalized();
  }
  public toFixed(decimals = 2): string {
    const rounded = this.round(decimals, 'HALF_UP'); const negative = rounded.coefficient < 0n;
    let digits = (negative ? -rounded.coefficient : rounded.coefficient).toString().padStart(rounded.scale + 1, '0');
    const split = digits.length - rounded.scale; let out = rounded.scale ? `${digits.slice(0, split)}.${digits.slice(split)}` : digits;
    if (decimals > rounded.scale) out += `${out.includes('.') ? '' : '.'}${'0'.repeat(decimals - rounded.scale)}`;
    return negative ? `-${out}` : out;
  }
  public toNumber(): number { return Number(this.toFixed(Math.min(this.scale, 15))); }
  public diffAbs(other: PreciseDecimal): number { return Number(this.sub(other).abs().toFixed(15)); }
}
