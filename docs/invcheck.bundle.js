var __defProp = Object.defineProperty;
var __getOwnPropNames = Object.getOwnPropertyNames;
var __esm = (fn, res, err) => function __init() {
  if (err) throw err[0];
  try {
    return fn && (res = (0, fn[__getOwnPropNames(fn)[0]])(fn = 0)), res;
  } catch (e) {
    throw err = [e], e;
  }
};
var __export = (target, all) => {
  for (var name in all)
    __defProp(target, name, { get: all[name], enumerable: true });
};

// src/decimal.ts
var PreciseDecimal;
var init_decimal = __esm({
  "src/decimal.ts"() {
    "use strict";
    PreciseDecimal = class _PreciseDecimal {
      constructor(coefficient, scale) {
        this.coefficient = coefficient;
        this.scale = scale;
      }
      coefficient;
      scale;
      static from(val) {
        if (val === void 0 || val === null) return new _PreciseDecimal(0n, 0);
        if (val instanceof _PreciseDecimal) return val;
        if (typeof val === "bigint") return new _PreciseDecimal(val, 0);
        return _PreciseDecimal.fromString(String(val));
      }
      static fromString(raw) {
        let text = raw.trim().replace(/\s/g, "").replace(/[€$£₹]/g, "");
        let negative = false;
        if (text.startsWith("(") && text.endsWith(")")) {
          negative = true;
          text = text.slice(1, -1);
        }
        if (text.endsWith("-")) {
          negative = true;
          text = text.slice(0, -1);
        }
        if (text.startsWith("-")) {
          negative = !negative;
          text = text.slice(1);
        }
        text = text.replace(/'/g, "");
        if (text.includes(",") && text.includes(".")) {
          text = text.lastIndexOf(",") > text.lastIndexOf(".") ? text.replace(/\./g, "").replace(",", ".") : text.replace(/,/g, "");
        } else if (text.includes(",")) {
          const parts = text.split(",");
          text = parts.length === 2 && parts[1].length <= 4 ? `${parts[0]}.${parts[1]}` : text.replace(/,/g, "");
        }
        text = text.replace(/[^0-9.]/g, "");
        if (!text || text === ".") return new _PreciseDecimal(0n, 0);
        const [whole, fraction = ""] = text.split(".");
        const scale = fraction.length;
        const coefficient = BigInt(`${whole || "0"}${fraction}` || "0");
        return new _PreciseDecimal(negative ? -coefficient : coefficient, scale).normalized();
      }
      normalized() {
        let c = this.coefficient;
        let s = this.scale;
        while (s > 0 && c % 10n === 0n) {
          c /= 10n;
          s -= 1;
        }
        return new _PreciseDecimal(c, s);
      }
      align(other) {
        const scale = Math.max(this.scale, other.scale);
        return [this.coefficient * 10n ** BigInt(scale - this.scale), other.coefficient * 10n ** BigInt(scale - other.scale), scale];
      }
      add(other) {
        const [a, b, s] = this.align(other);
        return new _PreciseDecimal(a + b, s).normalized();
      }
      sub(other) {
        const [a, b, s] = this.align(other);
        return new _PreciseDecimal(a - b, s).normalized();
      }
      mul(other) {
        return new _PreciseDecimal(this.coefficient * other.coefficient, this.scale + other.scale).normalized();
      }
      div(other, precision = 18) {
        if (other.coefficient === 0n) throw new RangeError("Division by zero");
        const sign = this.coefficient < 0n === other.coefficient < 0n ? 1n : -1n;
        const a = this.coefficient < 0n ? -this.coefficient : this.coefficient;
        const b = other.coefficient < 0n ? -other.coefficient : other.coefficient;
        return new _PreciseDecimal(sign * (a * 10n ** BigInt(precision) / b), precision + this.scale - other.scale).normalized();
      }
      abs() {
        return new _PreciseDecimal(this.coefficient < 0n ? -this.coefficient : this.coefficient, this.scale);
      }
      compare(other) {
        const [a, b] = this.align(other);
        return a < b ? -1 : a > b ? 1 : 0;
      }
      isZero() {
        return this.coefficient === 0n;
      }
      isPositive() {
        return this.coefficient > 0n;
      }
      round(decimals = 2, mode = "HALF_UP") {
        if (this.scale <= decimals) return this;
        const factor = 10n ** BigInt(this.scale - decimals);
        const negative = this.coefficient < 0n;
        const abs = negative ? -this.coefficient : this.coefficient;
        let q = abs / factor;
        const r = abs % factor;
        const half = factor / 2n;
        const up = mode === "HALF_UP" ? r >= half : r > half || r === half && q % 2n === 1n;
        if (up) q += 1n;
        return new _PreciseDecimal(negative ? -q : q, decimals).normalized();
      }
      toFixed(decimals = 2) {
        const rounded = this.round(decimals, "HALF_UP");
        const negative = rounded.coefficient < 0n;
        let digits = (negative ? -rounded.coefficient : rounded.coefficient).toString().padStart(rounded.scale + 1, "0");
        const split = digits.length - rounded.scale;
        let out = rounded.scale ? `${digits.slice(0, split)}.${digits.slice(split)}` : digits;
        if (decimals > rounded.scale) out += `${out.includes(".") ? "" : "."}${"0".repeat(decimals - rounded.scale)}`;
        return negative ? `-${out}` : out;
      }
      toNumber() {
        return Number(this.toFixed(Math.min(this.scale, 15)));
      }
      diffAbs(other) {
        return Number(this.sub(other).abs().toFixed(15));
      }
    };
  }
});

// src/normalizer.ts
function isNormalizedInvoice(val) {
  if (!val || typeof val !== "object") return false;
  const candidate = val;
  return Array.isArray(candidate.items) && Array.isArray(candidate.taxBrackets) && typeof candidate.identifiers === "object" && candidate.identifiers !== null && "raw" in candidate;
}
function parseCleanNumber(val) {
  if (val === null || val === void 0 || val === "") return void 0;
  if (typeof val === "number") return Number.isNaN(val) ? void 0 : String(val);
  const str = String(val).trim();
  if (!str) return void 0;
  let sanitized = str.replace(/[^0-9.,-]/g, "");
  if (sanitized.includes(",") && sanitized.includes(".")) {
    if (sanitized.lastIndexOf(",") > sanitized.lastIndexOf(".")) {
      sanitized = sanitized.replace(/\./g, "").replace(",", ".");
    } else {
      sanitized = sanitized.replace(/,/g, "");
    }
  } else if (sanitized.includes(",") && !sanitized.includes(".")) {
    sanitized = sanitized.replace(",", ".");
  }
  if (!/^-?(?:\d+\.?\d*|\.\d+)$/.test(sanitized)) return void 0;
  return sanitized;
}
function findValue(obj, aliases) {
  const lowerAliases = aliases.map((a) => a.toLowerCase().replace(/[^a-z0-9]/g, ""));
  for (const [k, v] of Object.entries(obj)) {
    const cleanK = k.toLowerCase().replace(/[^a-z0-9]/g, "");
    if (lowerAliases.includes(cleanK)) {
      if (v !== void 0 && v !== null && v !== "") {
        if (typeof v === "object" && v !== null && !Array.isArray(v) && "value" in v) {
          return v.value;
        }
        return v;
      }
    }
  }
  return void 0;
}
function normalizeInvoice(rawInput) {
  let root = rawInput;
  for (const envelope of ["invoice", "document", "data", "extraction", "result", "body"]) {
    if (root[envelope] && typeof root[envelope] === "object" && !Array.isArray(root[envelope])) {
      root = root[envelope];
      break;
    }
  }
  const itemsRaw = findValue(root, ["items", "line_items", "lineItems", "lines", "LineItem", "table_rows", "expenses", "products"]) || [];
  const normalizedItems = [];
  if (Array.isArray(itemsRaw)) {
    for (const item of itemsRaw) {
      if (typeof item !== "object" || item === null) continue;
      const row = item;
      const quantity = parseCleanNumber(findValue(row, ["quantity", "qty", "count", "units", "Quantity", "QTY"])) ?? "1";
      const unitPrice = parseCleanNumber(findValue(row, ["unit_price", "unitPrice", "price", "rate", "UnitPrice", "unit_cost", "cost"])) ?? "0";
      let lineTotal = parseCleanNumber(findValue(row, ["line_total", "total", "lineTotal", "amount", "TotalPrice", "extended_price", "row_total", "price_total"]));
      if (lineTotal === void 0) {
        lineTotal = PreciseDecimal.from(quantity).mul(PreciseDecimal.from(unitPrice)).toFixed(8);
      }
      normalizedItems.push({
        id: String(findValue(row, ["id", "item_id", "line_number", "sku"]) || ""),
        description: String(findValue(row, ["description", "desc", "name", "item", "title", "Description"]) || ""),
        quantity,
        unitPrice,
        lineTotal,
        discountRate: parseCleanNumber(findValue(row, ["discount_rate", "discount_pct", "discountRate", "discount_percent"])),
        discountAmount: parseCleanNumber(findValue(row, ["discount_amount", "discount", "discountAmount"])),
        taxRate: parseCleanNumber(findValue(row, ["tax_rate", "tax_pct", "vat_rate", "vat_pct", "taxRate"])),
        taxAmount: parseCleanNumber(findValue(row, ["tax_amount", "tax", "vat_amount", "taxAmount"])),
        raw: row
      });
    }
  }
  const subtotal = parseCleanNumber(findValue(root, ["subtotal", "sub_total", "net_amount", "net_total", "taxable_amount", "SubTotal", "total_net"]));
  const taxTotal = parseCleanNumber(findValue(root, ["tax_total", "tax", "total_tax", "vat_total", "vat_amount", "TotalTax", "total_vat"]));
  const grandTotal = parseCleanNumber(findValue(root, ["grand_total", "total", "total_amount", "gross_amount", "gross_total", "amount_due", "InvoiceTotal", "total_gross"]));
  const shippingAmount = parseCleanNumber(findValue(root, ["shipping", "shipping_fee", "freight", "delivery_fee", "postage"]));
  const discountAmount = parseCleanNumber(findValue(root, ["discount", "total_discount", "document_discount", "order_discount"]));
  const amountPaid = parseCleanNumber(findValue(root, ["amount_paid", "paid", "paid_amount", "payment_received"]));
  const amountDue = parseCleanNumber(findValue(root, ["amount_due", "balance_due", "due", "outstanding"]));
  const withholdingTax = parseCleanNumber(findValue(root, ["withholding_tax", "retention_amount", "retention", "withheld_tax"]));
  const taxInclusiveRaw = findValue(root, ["tax_inclusive", "gross_pricing", "prices_include_tax"]);
  const rawTaxes = findValue(root, ["taxes", "tax_breakdown", "tax_details", "vat_breakdown"]) || [];
  const taxBrackets = [];
  if (Array.isArray(rawTaxes)) {
    for (const t of rawTaxes) {
      if (typeof t === "object" && t !== null) {
        const tb = t;
        const rate = parseCleanNumber(findValue(tb, ["rate", "tax_rate", "percentage", "vat_rate"])) ?? "0";
        const basis = parseCleanNumber(findValue(tb, ["basis", "taxable_amount", "base", "net_amount"])) ?? "0";
        const amount = parseCleanNumber(findValue(tb, ["amount", "tax_amount", "vat_amount"])) ?? PreciseDecimal.from(basis).mul(PreciseDecimal.from(rate).div(PreciseDecimal.from("100"))).toFixed(8);
        taxBrackets.push({ rate, basis, amount });
      }
    }
  }
  const iban = String(findValue(root, ["iban", "bank_account", "iban_number", "IBAN", "account_number"]) || "");
  const vatId = String(findValue(root, ["vat_id", "vat_number", "tax_id", "ust_id", "siren", "siret", "VATNumber"]) || "");
  const ein = String(findValue(root, ["ein", "federal_tax_id", "us_ein", "tax_ein"]) || "");
  const abn = String(findValue(root, ["abn", "australian_business_number"]) || "");
  return {
    invoiceId: String(findValue(root, ["invoice_id", "invoice_number", "invoice_no", "number", "InvoiceId"]) || ""),
    supplierName: String(findValue(root, ["supplier_name", "vendor_name", "seller_name", "vendor"]) || ""),
    currency: String(findValue(root, ["currency", "currency_code", "iso_currency"]) || ""),
    subtotal,
    taxTotal,
    grandTotal,
    shippingAmount,
    discountAmount,
    amountPaid,
    amountDue,
    withholdingTax,
    retentionAmount: withholdingTax,
    taxInclusive: taxInclusiveRaw === true || taxInclusiveRaw === "true" ? true : taxInclusiveRaw === "auto" ? "auto" : false,
    items: normalizedItems,
    taxBrackets,
    identifiers: {
      iban: iban || void 0,
      vatId: vatId || void 0,
      ein: ein || void 0,
      abn: abn || void 0
    },
    raw: root
  };
}
var init_normalizer = __esm({
  "src/normalizer.ts"() {
    "use strict";
    init_decimal();
  }
});

// src/checksums.ts
function validateIBAN(ibanStr) {
  const clean = ibanStr.toUpperCase().replace(/[\s-]/g, "");
  if (!/^[A-Z]{2}[0-9]{2}[A-Z0-9]{11,30}$/.test(clean)) {
    return false;
  }
  const rearranged = clean.slice(4) + clean.slice(0, 4);
  let numeric = "";
  for (let i = 0; i < rearranged.length; i++) {
    const code = rearranged.charCodeAt(i);
    if (code >= 65 && code <= 90) {
      numeric += (code - 55).toString();
    } else {
      numeric += rearranged[i];
    }
  }
  try {
    return BigInt(numeric) % 97n === 1n;
  } catch {
    return false;
  }
}
function validateGermanVAT(vatStr) {
  const clean = vatStr.toUpperCase().replace(/[\s-]/g, "");
  if (!/^DE[0-9]{9}$/.test(clean)) return false;
  const digits = clean.slice(2);
  let product = 10;
  for (let i = 0; i < 8; i++) {
    const d = parseInt(digits[i], 10);
    let sum = (d + product) % 10;
    if (sum === 0) sum = 10;
    product = 2 * sum % 11;
  }
  let checkDigit = 11 - product;
  if (checkDigit === 10) checkDigit = 0;
  if (checkDigit === 11) checkDigit = 0;
  return checkDigit === parseInt(digits[8], 10);
}
function validateFrenchVAT(vatStr) {
  const clean = vatStr.toUpperCase().replace(/[\s-]/g, "");
  if (!/^FR[A-Z0-9]{2}[0-9]{9}$/.test(clean)) return false;
  const key = clean.slice(2, 4);
  const siren = clean.slice(4);
  if (/^[0-9]{2}$/.test(key)) {
    const keyNum = parseInt(key, 10);
    const sirenNum = parseInt(siren, 10);
    const expected = (12 + 3 * (sirenNum % 97)) % 97;
    return keyNum === expected;
  }
  return true;
}
function validateUKVAT(vatStr) {
  const clean = vatStr.toUpperCase().replace(/[\s-]/g, "");
  if (!/^GB[0-9]{9}$/.test(clean)) return false;
  const digits = clean.slice(2).split("").map(Number);
  const weights = [8, 7, 6, 5, 4, 3, 2];
  let sum = 0;
  for (let i = 0; i < 7; i++) {
    sum += digits[i] * weights[i];
  }
  const checkDigits = digits[7] * 10 + digits[8];
  let check1 = (97 - sum % 97) % 97;
  let check2 = (check1 + 55) % 97;
  return checkDigits === check1 || checkDigits === check2;
}
function validateUSEIN(einStr) {
  const clean = einStr.replace(/[\s-]/g, "");
  if (!/^[0-9]{9}$/.test(clean)) return false;
  const prefix = clean.slice(0, 2);
  return VALID_EIN_PREFIXES.has(prefix);
}
function validateABN(abnStr) {
  const clean = abnStr.replace(/[\s-]/g, "");
  if (!/^[0-9]{11}$/.test(clean)) return false;
  const digits = clean.split("").map(Number);
  const weights = [10, 1, 3, 5, 7, 9, 11, 13, 15, 17, 19];
  let sum = (digits[0] - 1) * weights[0];
  for (let i = 1; i < 11; i++) {
    sum += digits[i] * weights[i];
  }
  return sum % 89 === 0;
}
var VALID_EIN_PREFIXES;
var init_checksums = __esm({
  "src/checksums.ts"() {
    "use strict";
    VALID_EIN_PREFIXES = /* @__PURE__ */ new Set([
      "01",
      "02",
      "03",
      "04",
      "05",
      "06",
      "10",
      "11",
      "12",
      "13",
      "14",
      "15",
      "16",
      "20",
      "21",
      "22",
      "23",
      "24",
      "25",
      "26",
      "27",
      "30",
      "31",
      "32",
      "33",
      "34",
      "35",
      "36",
      "37",
      "38",
      "39",
      "40",
      "41",
      "42",
      "43",
      "44",
      "45",
      "46",
      "47",
      "48",
      "50",
      "51",
      "52",
      "53",
      "54",
      "55",
      "56",
      "57",
      "58",
      "59",
      "60",
      "61",
      "62",
      "63",
      "64",
      "65",
      "66",
      "67",
      "68",
      "71",
      "72",
      "73",
      "74",
      "75",
      "76",
      "77",
      "80",
      "81",
      "82",
      "83",
      "84",
      "85",
      "86",
      "87",
      "88",
      "90",
      "91",
      "92",
      "93",
      "94",
      "95",
      "98",
      "99"
    ]);
  }
});

// src/currency.ts
function currencyMinorUnits(currency) {
  return MINOR_UNITS[(currency ?? "USD").toUpperCase()] ?? 2;
}
var MINOR_UNITS;
var init_currency = __esm({
  "src/currency.ts"() {
    "use strict";
    MINOR_UNITS = { BHD: 3, KWD: 3, JOD: 3, OMR: 3, TND: 3, JPY: 0, KRW: 0, CLP: 0, VND: 0 };
  }
});

// src/arithmetic.ts
function verifyNormalizedInvoice(inv, options = {}) {
  const tolerance = PreciseDecimal.from(options.tolerance ?? "0.01");
  const rounding = options.roundingMode ?? "HALF_UP";
  const decimals = currencyMinorUnits(options.currency ?? inv.currency);
  const errors = [];
  const warnings = [];
  const items = Array.isArray(inv.items) ? inv.items : [];
  const taxBrackets = Array.isArray(inv.taxBrackets) ? inv.taxBrackets : [];
  const identifiers = inv.identifiers ?? {};
  let computedSubtotal = PreciseDecimal.from(0);
  items.forEach((item, idx) => {
    const qty = PreciseDecimal.from(item.quantity);
    const price = PreciseDecimal.from(item.unitPrice);
    const lineTotal = PreciseDecimal.from(item.lineTotal);
    let expected = qty.mul(price);
    if (item.discountRate && PreciseDecimal.from(item.discountRate).isPositive()) {
      const discFactor = PreciseDecimal.from(1).sub(
        PreciseDecimal.from(item.discountRate).div(PreciseDecimal.from(100))
      );
      expected = expected.mul(discFactor);
    } else if (item.discountAmount && PreciseDecimal.from(item.discountAmount).isPositive()) {
      expected = expected.sub(PreciseDecimal.from(item.discountAmount));
    }
    expected = expected.round(decimals, rounding);
    if (expected.sub(lineTotal).abs().compare(tolerance) > 0) {
      errors.push({
        code: "LINE_ITEM_TOTAL_MISMATCH",
        field: `items[${idx}].lineTotal`,
        severity: "ERROR",
        message: `Line item #${idx + 1} (${item.description || "Item"}) total ${lineTotal.toFixed(2)} does not match qty(${item.quantity}) * price(${item.unitPrice}) = ${expected.toFixed(2)}`,
        expected: expected.toFixed(decimals),
        actual: lineTotal.toFixed(decimals),
        discrepancy: lineTotal.sub(expected).toFixed(decimals)
      });
    }
    computedSubtotal = computedSubtotal.add(lineTotal);
  });
  computedSubtotal = computedSubtotal.round(decimals, rounding);
  if (inv.subtotal !== void 0) {
    const subtotal = PreciseDecimal.from(inv.subtotal).round(decimals, rounding);
    if (computedSubtotal.sub(subtotal).abs().compare(tolerance) > 0) {
      errors.push({
        code: "SUBTOTAL_MISMATCH",
        field: "subtotal",
        severity: "ERROR",
        message: `Extracted subtotal ${subtotal.toFixed(2)} does not equal sum of line totals ${computedSubtotal.toFixed(2)}`,
        expected: computedSubtotal.toFixed(decimals),
        actual: subtotal.toFixed(decimals),
        discrepancy: subtotal.sub(computedSubtotal).toFixed(decimals)
      });
    }
  }
  let computedTaxTotal = PreciseDecimal.from(0);
  if (taxBrackets.length > 0) {
    taxBrackets.forEach((tb, idx) => {
      const basis = PreciseDecimal.from(tb.basis);
      const rate = PreciseDecimal.from(tb.rate);
      const actualTax = PreciseDecimal.from(tb.amount).round(decimals, rounding);
      const expectedTax = basis.mul(rate.div(PreciseDecimal.from(100))).round(decimals, rounding);
      if (expectedTax.sub(actualTax).abs().compare(tolerance) > 0) {
        errors.push({
          code: "TAX_BRACKET_MISMATCH",
          field: `taxBrackets[${idx}].amount`,
          severity: "ERROR",
          message: `Tax bracket #${idx + 1} (${tb.rate}%) amount ${actualTax.toFixed(2)} does not match basis(${tb.basis}) * rate = ${expectedTax.toFixed(2)}`,
          expected: expectedTax.toFixed(decimals),
          actual: actualTax.toFixed(decimals),
          discrepancy: actualTax.sub(expectedTax).toFixed(decimals)
        });
      }
      computedTaxTotal = computedTaxTotal.add(actualTax);
    });
  } else if (inv.taxTotal !== void 0) {
    computedTaxTotal = PreciseDecimal.from(inv.taxTotal).round(decimals, rounding);
  }
  computedTaxTotal = computedTaxTotal.round(decimals, rounding);
  let computedGrandTotal = (inv.subtotal !== void 0 ? PreciseDecimal.from(inv.subtotal) : computedSubtotal).add(computedTaxTotal);
  if (inv.shippingAmount) {
    computedGrandTotal = computedGrandTotal.add(PreciseDecimal.from(inv.shippingAmount));
  }
  if (inv.discountAmount) {
    computedGrandTotal = computedGrandTotal.sub(PreciseDecimal.from(inv.discountAmount));
  }
  computedGrandTotal = computedGrandTotal.round(decimals, rounding);
  if (inv.grandTotal !== void 0) {
    const extractedGrandTotal = PreciseDecimal.from(inv.grandTotal).round(decimals, rounding);
    if (computedGrandTotal.sub(extractedGrandTotal).abs().compare(tolerance) > 0) {
      errors.push({
        code: "GRAND_TOTAL_MISMATCH",
        field: "grandTotal",
        severity: "ERROR",
        message: `Extracted grand total ${extractedGrandTotal.toFixed(2)} does not equal computed total ${computedGrandTotal.toFixed(2)} (subtotal + tax + shipping - discounts)`,
        expected: computedGrandTotal.toFixed(decimals),
        actual: extractedGrandTotal.toFixed(decimals),
        discrepancy: extractedGrandTotal.sub(computedGrandTotal).toFixed(decimals)
      });
    }
  }
  if (inv.amountPaid !== void 0 && inv.amountDue !== void 0 && inv.grandTotal !== void 0) {
    const paid = PreciseDecimal.from(inv.amountPaid);
    const due = PreciseDecimal.from(inv.amountDue);
    const total = PreciseDecimal.from(inv.grandTotal);
    const withholding = PreciseDecimal.from(inv.withholdingTax ?? "0").add(PreciseDecimal.from(inv.retentionAmount ?? "0"));
    const paymentSum = paid.add(due).add(withholding).round(decimals, rounding);
    if (paymentSum.sub(total).abs().compare(tolerance) > 0) {
      warnings.push({
        code: "PAYMENT_BALANCE_MISMATCH",
        field: "amountDue",
        severity: "WARNING",
        message: `Amount paid (${paid.toFixed(decimals)}) + withholding (${withholding.toFixed(decimals)}) + amount due (${due.toFixed(decimals)}) does not equal total (${total.toFixed(decimals)})`,
        expected: total.sub(paid).sub(withholding).toFixed(decimals),
        actual: due.toFixed(decimals)
      });
    }
  }
  if (options.strictIdentifiers !== false && identifiers) {
    const { iban, vatId, ein, abn } = identifiers;
    if (iban && !validateIBAN(iban)) {
      errors.push({
        code: "INVALID_IBAN_CHECKSUM",
        field: "identifiers.iban",
        severity: "ERROR",
        message: `IBAN '${iban}' failed ISO 7064 Mod 97-10 checksum verification`,
        actual: iban
      });
    }
    if (vatId) {
      const cleanVat = vatId.toUpperCase().replace(/[\s-]/g, "");
      if (cleanVat.startsWith("DE") && !validateGermanVAT(cleanVat)) {
        errors.push({
          code: "INVALID_GERMAN_VAT",
          field: "identifiers.vatId",
          severity: "ERROR",
          message: `German VAT '${vatId}' failed ISO 7064 Mod 11, 10 checksum`,
          actual: vatId
        });
      } else if (cleanVat.startsWith("GB") && !validateUKVAT(cleanVat)) {
        errors.push({
          code: "INVALID_UK_VAT",
          field: "identifiers.vatId",
          severity: "ERROR",
          message: `UK VAT '${vatId}' failed Modulo 97 checksum`,
          actual: vatId
        });
      }
    }
    if (ein && !validateUSEIN(ein)) {
      warnings.push({
        code: "INVALID_US_EIN_PREFIX",
        field: "identifiers.ein",
        severity: "WARNING",
        message: `US EIN '${ein}' contains an unrecognized IRS campus prefix`,
        actual: ein
      });
    }
    if (abn && !validateABN(abn)) {
      errors.push({
        code: "INVALID_ABN_CHECKSUM",
        field: "identifiers.abn",
        severity: "ERROR",
        message: `Australian ABN '${abn}' failed Modulo 89 checksum verification`,
        actual: abn
      });
    }
  }
  const totalChecks = items.length + 3 + (identifiers.iban ? 1 : 0);
  const penalty = errors.length * 25 + warnings.length * 5;
  const score = Math.max(0, Math.min(100, 100 - penalty / Math.max(1, totalChecks) * 10));
  return {
    isValid: errors.length === 0,
    score: Math.round(score),
    errors,
    warnings,
    summary: {
      computedSubtotal: computedSubtotal.toFixed(decimals),
      computedTaxTotal: computedTaxTotal.toFixed(decimals),
      computedGrandTotal: computedGrandTotal.toFixed(decimals),
      extractedGrandTotal: inv.grandTotal,
      reconciled: errors.length === 0
    }
  };
}
var init_arithmetic = __esm({
  "src/arithmetic.ts"() {
    "use strict";
    init_decimal();
    init_checksums();
    init_currency();
  }
});

// src/reconciliation.ts
var reconciliation_exports = {};
__export(reconciliation_exports, {
  matchDocuments: () => matchDocuments,
  solveTaxInclusive: () => solveTaxInclusive,
  verifyQrPayload: () => verifyQrPayload
});
function solveTaxInclusive(gross, rate, decimals = 2) {
  const net = PreciseDecimal.from(gross).div(PreciseDecimal.from(1).add(PreciseDecimal.from(rate).div(PreciseDecimal.from(100)))).round(decimals, "HALF_UP");
  return { net: net.toFixed(decimals), tax: PreciseDecimal.from(gross).sub(net).toFixed(decimals) };
}
function matchDocuments(invoice, purchaseOrder, goodsReceipt, tolerance = "0.01") {
  const inv = normalizeInvoice(invoice), po = normalizeInvoice(purchaseOrder), tol = PreciseDecimal.from(tolerance);
  const discrepancies = [];
  if (inv.supplierName && po.supplierName && inv.supplierName !== po.supplierName) discrepancies.push({ code: "SUPPLIER_MISMATCH", field: "supplierName" });
  inv.items.forEach((item, index) => {
    const expected = po.items[index];
    if (!expected) {
      discrepancies.push({ code: "PO_LINE_MISSING", field: `items[${index}]` });
      return;
    }
    if (PreciseDecimal.from(item.quantity).sub(PreciseDecimal.from(expected.quantity)).abs().compare(tol) > 0) discrepancies.push({ code: "QUANTITY_VARIANCE", field: `items[${index}].quantity` });
    if (PreciseDecimal.from(item.unitPrice).sub(PreciseDecimal.from(expected.unitPrice)).abs().compare(tol) > 0) discrepancies.push({ code: "UNIT_PRICE_VARIANCE", field: `items[${index}].unitPrice` });
  });
  return { matched: discrepancies.length === 0, discrepancies, overbilledAmount: "0.00" };
}
function verifyQrPayload(payload, invoice) {
  const inv = "items" in invoice ? invoice : normalizeInvoice(invoice);
  const text = payload.replace(/\r\n/g, "\n").replace(/\r/g, "\n");
  const parts = text.split("\n");
  const epc = parts[0] === "BCD" && parts[1] === "002";
  const swiss = text.startsWith("SPC\n0200");
  if (!epc && !swiss) return { valid: false, issues: [{ code: "QR_FORMAT_UNSUPPORTED" }] };
  const iban = parts.find((p) => /^[A-Z]{2}\d{2}[A-Z0-9 ]+$/.test(p.replace(/ /g, "")))?.replace(/ /g, "");
  const amount = parts.find((p) => /^\d+\.\d{2,3}$/.test(p));
  const issues = [];
  if (iban && inv.identifiers.iban && iban.toUpperCase() !== inv.identifiers.iban.replace(/ /g, "").toUpperCase()) issues.push({ code: "QR_IBAN_MISMATCH", severity: "CRITICAL" });
  if (amount && inv.grandTotal && PreciseDecimal.from(amount).compare(PreciseDecimal.from(inv.grandTotal)) !== 0) issues.push({ code: "QR_AMOUNT_MISMATCH", severity: "CRITICAL" });
  return { valid: issues.length === 0, issues, format: epc ? "EPC" : "SWISS" };
}
var init_reconciliation = __esm({
  "src/reconciliation.ts"() {
    "use strict";
    init_normalizer();
    init_decimal();
  }
});

// src/middleware.ts
var middleware_exports = {};
__export(middleware_exports, {
  toLLMFeedback: () => toLLMFeedback,
  validateExtraction: () => validateExtraction,
  zodMiddleware: () => zodMiddleware
});
function toLLMFeedback(report) {
  if (report.isValid && report.errors.length === 0) return "The extracted financial document passed deterministic verification.";
  return [...report.errors, ...report.warnings].map((e) => `${e.field}: ${e.message}`).join("\n");
}
function validateExtraction(input, options) {
  const report = verifyNormalizedInvoice(normalizeInvoice(input), options);
  return { report, feedback: toLLMFeedback(report) };
}
function zodMiddleware(options) {
  return (value) => {
    const report = verifyNormalizedInvoice(normalizeInvoice(value), options);
    if (!report.isValid) throw new Error(toLLMFeedback(report));
    return value;
  };
}
var init_middleware = __esm({
  "src/middleware.ts"() {
    "use strict";
    init_normalizer();
    init_arithmetic();
  }
});

// src/index.ts
init_normalizer();
init_arithmetic();
init_decimal();
init_checksums();
init_normalizer();
init_arithmetic();

// src/repair.ts
init_decimal();
init_normalizer();
function repairInvoice(rawInput, options = {}) {
  const norm = normalizeInvoice(rawInput);
  const changes = [];
  const rounding = options.roundingMode ?? "HALF_UP";
  const tolerance = PreciseDecimal.from(options.tolerance ?? "0.01");
  const repaired = JSON.parse(JSON.stringify(rawInput));
  const items = Array.isArray(norm.items) ? norm.items : [];
  const identifiers = norm.identifiers ?? {};
  let runningSubtotal = PreciseDecimal.from(0);
  items.forEach((item, idx) => {
    const qty = PreciseDecimal.from(item.quantity);
    const price = PreciseDecimal.from(item.unitPrice);
    const currentLineTotal = PreciseDecimal.from(item.lineTotal);
    let expected = qty.mul(price);
    if (item.discountRate && PreciseDecimal.from(item.discountRate).isPositive()) {
      expected = expected.mul(
        PreciseDecimal.from(1).sub(PreciseDecimal.from(item.discountRate).div(PreciseDecimal.from(100)))
      );
    } else if (item.discountAmount) {
      expected = expected.sub(PreciseDecimal.from(item.discountAmount));
    }
    expected = expected.round(2, rounding);
    if (expected.sub(currentLineTotal).abs().compare(tolerance) > 0) {
      const diff = expected.sub(currentLineTotal).abs();
      const confidence = diff.compare(PreciseDecimal.from("0.03")) <= 0 ? 0.99 : 0.85;
      changes.push({
        field: `items[${idx}].lineTotal`,
        oldValue: item.lineTotal,
        newValue: expected.toFixed(2),
        reason: `Reconciled line_total = qty (${item.quantity}) * price (${item.unitPrice})`,
        confidence
      });
      item.lineTotal = expected.toFixed(2);
      updateFieldInPayload(repaired, ["items", "line_items", "lines"], idx, ["total", "line_total", "amount", "lineTotal"], expected.toFixed(2));
    }
    runningSubtotal = runningSubtotal.add(PreciseDecimal.from(item.lineTotal));
  });
  runningSubtotal = runningSubtotal.round(2, rounding);
  if (norm.subtotal !== void 0) {
    const currentSub = PreciseDecimal.from(norm.subtotal).round(2, rounding);
    if (currentSub.sub(runningSubtotal).abs().compare(tolerance) > 0) {
      changes.push({
        field: "subtotal",
        oldValue: norm.subtotal,
        newValue: runningSubtotal.toFixed(2),
        reason: "Recalculated subtotal as exact sum of line items",
        confidence: 0.98
      });
      norm.subtotal = runningSubtotal.toFixed(2);
      setFieldInPayload(repaired, ["subtotal", "sub_total", "net_amount", "SubTotal"], runningSubtotal.toFixed(2));
    }
  } else {
    norm.subtotal = runningSubtotal.toFixed(2);
    setFieldInPayload(repaired, ["subtotal"], runningSubtotal.toFixed(2));
  }
  let runningGrandTotal = PreciseDecimal.from(norm.subtotal);
  if (norm.taxTotal !== void 0) {
    runningGrandTotal = runningGrandTotal.add(PreciseDecimal.from(norm.taxTotal));
  }
  if (norm.shippingAmount !== void 0) {
    runningGrandTotal = runningGrandTotal.add(PreciseDecimal.from(norm.shippingAmount));
  }
  if (norm.discountAmount !== void 0) {
    runningGrandTotal = runningGrandTotal.sub(PreciseDecimal.from(norm.discountAmount));
  }
  runningGrandTotal = runningGrandTotal.round(2, rounding);
  if (norm.grandTotal !== void 0) {
    const currentGrand = PreciseDecimal.from(norm.grandTotal).round(2, rounding);
    if (currentGrand.sub(runningGrandTotal).abs().compare(tolerance) > 0) {
      changes.push({
        field: "grandTotal",
        oldValue: norm.grandTotal,
        newValue: runningGrandTotal.toFixed(2),
        reason: "Reconciled grand total = subtotal + tax + shipping - discounts",
        confidence: 0.99
      });
      norm.grandTotal = runningGrandTotal.toFixed(2);
      setFieldInPayload(repaired, ["grand_total", "total", "total_amount", "gross_amount", "InvoiceTotal"], runningGrandTotal.toFixed(2));
    }
  } else {
    norm.grandTotal = runningGrandTotal.toFixed(2);
    setFieldInPayload(repaired, ["total", "grand_total"], runningGrandTotal.toFixed(2));
  }
  if (identifiers.iban) {
    const cleanIban = identifiers.iban.toUpperCase().replace(/[\s-]/g, "");
    if (cleanIban !== identifiers.iban) {
      changes.push({
        field: "identifiers.iban",
        oldValue: identifiers.iban,
        newValue: cleanIban,
        reason: "Standardized IBAN formatting (removed spaces and dashes)",
        confidence: 1
      });
      norm.identifiers.iban = cleanIban;
      setFieldInPayload(repaired, ["iban", "bank_account", "IBAN"], cleanIban);
    }
  }
  return {
    repaired,
    normalized: norm,
    changes,
    wasRepaired: changes.length > 0
  };
}
function updateFieldInPayload(root, arrayKeys, index, fieldKeys, newVal) {
  for (const ak of arrayKeys) {
    if (Array.isArray(root[ak]) && root[ak][index]) {
      const target = root[ak][index];
      for (const fk of fieldKeys) {
        if (fk in target) {
          target[fk] = newVal;
          return;
        }
      }
      target[fieldKeys[0]] = newVal;
      return;
    }
  }
}
function setFieldInPayload(root, keys, newVal) {
  for (const k of keys) {
    if (k in root) {
      root[k] = newVal;
      return;
    }
  }
  root[keys[0]] = newVal;
}

// src/mcp.ts
init_arithmetic();
init_normalizer();
init_checksums();
var MCP_TOOLS = [
  {
    name: "invcheck_verify",
    description: "Verifies invoice extraction JSON for arithmetic correctness, VAT/tax calculations, and IBAN/EIN checksums.",
    annotations: { readOnlyHint: true },
    inputSchema: {
      type: "object",
      properties: {
        invoice_json: {
          type: "object",
          description: "The raw JSON extracted from Docling, MarkItDown, or LLM vision models."
        },
        tolerance: {
          type: "number",
          description: "Allowed rounding discrepancy in currency units (default 0.01)."
        }
      },
      required: ["invoice_json"]
    }
  },
  {
    name: "invcheck_repair",
    description: "Suggests or applies guarded JSON patches for invoice data.",
    annotations: { readOnlyHint: false },
    inputSchema: {
      type: "object",
      properties: {
        invoice_json: {
          type: "object",
          description: "The raw extracted invoice JSON payload to heal."
        },
        mode: { type: "string", enum: ["suggest", "apply"] }
      },
      required: ["invoice_json"]
    }
  },
  { name: "invcheck_match_documents", description: "Stateless invoice/PO/receipt matching.", annotations: { readOnlyHint: true }, inputSchema: { type: "object", properties: { invoice: { type: "object" }, purchase_order: { type: "object" }, goods_receipt: { type: "object" } }, required: ["invoice", "purchase_order"] } },
  { name: "invcheck_verify_qr", description: "Cross-check EPC or Swiss payment QR payload.", annotations: { readOnlyHint: true }, inputSchema: { type: "object", properties: { payload: { type: "string" }, invoice_json: { type: "object" } }, required: ["payload", "invoice_json"] } },
  { name: "invcheck_check_tax_id", description: "Offline-first identifier status.", annotations: { readOnlyHint: true }, inputSchema: { type: "object", properties: { value: { type: "string" }, kind: { type: "string" } }, required: ["value"] } },
  { name: "invcheck_feedback", description: "Build surgical LLM retry feedback.", annotations: { readOnlyHint: true }, inputSchema: { type: "object", properties: { invoice_json: { type: "object" } }, required: ["invoice_json"] } }
];
async function handleMcpCall(toolName, args) {
  const invoiceData = args.invoice_json || {};
  const tolerance = args.tolerance || 0.01;
  if (toolName === "invcheck_verify") {
    const norm = normalizeInvoice(invoiceData);
    return verifyNormalizedInvoice(norm, { tolerance });
  }
  if (toolName === "invcheck_repair") {
    return repairInvoice(invoiceData, { tolerance });
  }
  if (toolName === "invcheck_match_documents") {
    const { matchDocuments: matchDocuments2 } = await Promise.resolve().then(() => (init_reconciliation(), reconciliation_exports));
    return matchDocuments2(args.invoice, args.purchase_order, args.goods_receipt, tolerance);
  }
  if (toolName === "invcheck_verify_qr") {
    const { verifyQrPayload: verifyQrPayload2 } = await Promise.resolve().then(() => (init_reconciliation(), reconciliation_exports));
    return verifyQrPayload2(String(args.payload ?? ""), invoiceData);
  }
  if (toolName === "invcheck_feedback") {
    const { toLLMFeedback: toLLMFeedback2 } = await Promise.resolve().then(() => (init_middleware(), middleware_exports));
    return { feedback: toLLMFeedback2(verifyNormalizedInvoice(normalizeInvoice(invoiceData), { tolerance })) };
  }
  if (toolName === "invcheck_check_tax_id") {
    const value = String(args.value ?? "").toUpperCase().replace(/[\s-]/g, "");
    const kind = String(args.kind ?? "vat");
    const ok = kind === "iban" ? validateIBAN(value) : /^[A-Z]{2}[A-Z0-9]{2,14}$/.test(value);
    return { format_ok: ok, checksum_ok: kind === "iban" ? ok : null, registered: "unknown", status: ok ? "VALID" : "INVALID" };
  }
  throw new Error(`Unknown MCP tool: ${toolName}`);
}
async function serveMcp() {
  let input = "";
  process.stdin.setEncoding("utf8");
  for await (const chunk of process.stdin) input += String(chunk);
  for (const line of input.split(/\r?\n/).filter(Boolean)) {
    try {
      if (Buffer.byteLength(line, "utf8") > 1e6) throw new Error("MCP payload exceeds 1 MB safety limit");
      const request = JSON.parse(line);
      let result = {};
      if (request.method === "initialize") result = { protocolVersion: "2025-06-18", capabilities: { tools: {} }, serverInfo: { name: "invcheck", version: "1.3.0" } };
      else if (request.method === "tools/list") result = { tools: MCP_TOOLS };
      else if (request.method === "tools/call") result = await handleMcpCall(String(request.params?.name), request.params?.arguments ?? {});
      console.log(JSON.stringify({ jsonrpc: "2.0", id: request.id ?? null, result }));
    } catch (error) {
      console.log(JSON.stringify({ jsonrpc: "2.0", id: null, error: { code: -32603, message: String(error) } }));
    }
  }
}

// src/adapters.ts
init_normalizer();
function fromDocling(payload) {
  const root = payload.invoice ?? payload.data ?? payload;
  return normalizeInvoice(root);
}
function fromMarkItDown(payload) {
  return normalizeInvoice(typeof payload === "string" ? JSON.parse(payload) : payload);
}
function fromTextract(payload) {
  return normalizeInvoice(payload);
}
function fromAzure(payload) {
  return normalizeInvoice(payload);
}
function fromGoogleDocumentAI(payload) {
  const entities = Array.isArray(payload.entities) ? payload.entities : [];
  const flat = {};
  for (const entity of entities) {
    if (typeof entity === "object" && entity) {
      const e = entity;
      flat[String(e.type ?? "")] = e.mentionText ?? e.normalizedValue ?? "";
    }
  }
  return normalizeInvoice(flat);
}
function fromLLM(payload) {
  return normalizeInvoice(payload);
}

// src/index.ts
init_middleware();
init_currency();

// src/xml.ts
function parseXmlInvoice(xml) {
  if (new TextEncoder().encode(xml).length > 5e6) throw new Error("XML payload exceeds 5 MB safety limit");
  if (/<!\s*(DOCTYPE|ENTITY)\b/i.test(xml)) throw new Error("DOCTYPE and ENTITY declarations are rejected");
  let depth = 0;
  let max = 0;
  for (const token of xml.matchAll(/<\/?[A-Za-z_][^>]*?>/g)) {
    if (token[0].startsWith("</")) depth -= 1;
    else if (!token[0].endsWith("/>")) {
      depth += 1;
      max = Math.max(max, depth);
    }
    if (max > 64) throw new Error("XML nesting exceeds safety limit");
  }
  const text = (names) => {
    for (const name of names) {
      const m = xml.match(new RegExp(`<[^>]*:?${name}[^>]*>([^<]*)<\\/[^>]*:?${name}>`, "i"));
      if (m) return m[1].trim();
    }
    return void 0;
  };
  const lines = [...xml.matchAll(/<(?:[A-Za-z0-9_]+:)?(?:InvoiceLine|CreditNoteLine)[^>]*>([\s\S]*?)<\/(?:[A-Za-z0-9_]+:)?(?:InvoiceLine|CreditNoteLine)>/gi)].map((m) => {
    const body = m[1];
    const get = (n) => n.map((x) => body.match(new RegExp(`<[^>]*:?${x}[^>]*>([^<]*)<\\/[^>]*:?${x}>`, "i"))?.[1]).find(Boolean);
    return { description: get(["Name"]) ?? "Item", quantity: get(["InvoicedQuantity", "CreditedQuantity"]) ?? "1", unit_price: get(["PriceAmount"]) ?? "0", line_total: get(["LineExtensionAmount", "LineTotalAmount"]) ?? "0" };
  });
  const normalizedLines = lines.map((line) => ({ description: line.description, quantity: line.quantity, unitPrice: line.unit_price, lineTotal: line.line_total, raw: line }));
  return {
    invoiceId: text(["ID", "InvoiceNumber"]),
    currency: text(["DocumentCurrencyCode", "CurrencyCode"]),
    subtotal: text(["TaxExclusiveAmount", "LineExtensionAmount"]),
    taxTotal: text(["TaxTotalAmount"]),
    grandTotal: text(["PayableAmount", "GrandTotalAmount"]),
    items: normalizedLines,
    taxBrackets: [],
    identifiers: { iban: text(["IBANID", "IBAN"]), vatId: text(["CompanyID", "VATRegistration"]) },
    raw: { xml }
  };
}

// src/index.ts
init_reconciliation();

// src/patches.ts
init_normalizer();
init_decimal();
function suggestPatches(raw, options = {}) {
  const inv = normalizeInvoice(raw);
  const tolerance = PreciseDecimal.from(options.tolerance ?? "0.01");
  const out = [];
  const add = (path, oldValue, value, reason, classification) => {
    out.push({ op: "test", path, value: oldValue }, { op: "replace", path, value, ruleId: "MATH-REPAIR", reason, classification, confidence: classification === "EXACT" ? "1.0" : "0.8", evidenceRef: path });
  };
  let subtotal = PreciseDecimal.from("0");
  inv.items.forEach((item, index) => {
    let expected = PreciseDecimal.from(item.quantity).mul(PreciseDecimal.from(item.unitPrice));
    if (item.discountAmount) expected = expected.sub(PreciseDecimal.from(item.discountAmount));
    expected = expected.round(2, options.roundingMode ?? "HALF_UP");
    subtotal = subtotal.add(expected);
    const current = PreciseDecimal.from(item.lineTotal);
    if (expected.sub(current).abs().compare(tolerance) > 0) add(`/items/${index}/lineTotal`, item.lineTotal, expected.toFixed(2), "Recalculated quantity \xD7 unit price \u2212 discount", "EXACT");
  });
  if (inv.subtotal !== void 0 && subtotal.sub(PreciseDecimal.from(inv.subtotal)).abs().compare(tolerance) > 0) add("/subtotal", inv.subtotal, subtotal.toFixed(2), "Summed verified line totals", "DERIVED");
  return out;
}
function applyPatches(input, patches) {
  const out = structuredClone(input);
  for (const patch of patches) {
    const parts = patch.path.slice(1).split("/").map((p) => p.replace(/~1/g, "/").replace(/~0/g, "~"));
    let target = out;
    for (const part of parts.slice(0, -1)) target = Array.isArray(target) ? target[Number(part)] : target[part];
    const key = parts[parts.length - 1];
    if (patch.op === "test") {
      const current = Array.isArray(target) ? target[Number(key)] : target[key];
      if (String(current) !== String(patch.value)) throw new Error(`Stale patch rejected at ${patch.path}`);
    } else if (Array.isArray(target)) target[Number(key)] = patch.value;
    else target[key] = patch.value;
  }
  return out;
}

// src/profiles.ts
var PROFILES = {
  invoice: { requiresNumber: true, requiresDate: true },
  receipt: { requiresNumber: false, requiresDate: true },
  purchase_order: { requiresNumber: true, requiresDate: true },
  credit_note: { requiresNumber: true, requiresDate: true },
  expense_report: { requiresNumber: false, requiresDate: true },
  goods_receipt: { requiresNumber: false, requiresDate: true }
};
function getProfile(name) {
  if (!(name in PROFILES)) throw new Error(`Unknown document profile: ${name}`);
  return PROFILES[name];
}

// src/index.ts
function verifyInvoice(input, options) {
  const normalized = isNormalizedInvoice(input) ? input : normalizeInvoice(input);
  return verifyNormalizedInvoice(normalized, options);
}
export {
  MCP_TOOLS,
  PROFILES,
  PreciseDecimal,
  applyPatches,
  currencyMinorUnits,
  fromAzure,
  fromDocling,
  fromGoogleDocumentAI,
  fromLLM,
  fromMarkItDown,
  fromTextract,
  getProfile,
  handleMcpCall,
  isNormalizedInvoice,
  matchDocuments,
  normalizeInvoice,
  parseCleanNumber,
  parseXmlInvoice,
  repairInvoice,
  serveMcp,
  solveTaxInclusive,
  suggestPatches,
  toLLMFeedback,
  validateABN,
  validateExtraction,
  validateFrenchVAT,
  validateGermanVAT,
  validateIBAN,
  validateUKVAT,
  validateUSEIN,
  verifyInvoice,
  verifyNormalizedInvoice,
  verifyQrPayload,
  zodMiddleware
};
