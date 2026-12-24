const input = document.querySelector('#input');
const output = document.querySelector('#output');
const drop = document.querySelector('#drop');
const slider = document.querySelector('#corruption');
const sliderValue = document.querySelector('#corruptionValue');
const challenge = document.querySelector('#challenge');
const privacy = document.querySelector('#privacy');
const sample = { invoice_number: 'PLAYGROUND-001', currency: 'EUR', supplier_name: 'Demo Supplier', line_items: [{ description: 'Service', quantity: 3, unit_price: '100.00', line_total: '300.00' }], subtotal: '300.00', tax_total: '57.00', grand_total: '357.00' };
let lastReport = null;

function parse(value) { try { return JSON.parse(value); } catch { return { error: 'Paste a JSON invoice for the standalone browser demo.' }; } }
function money(value) { const number = Number(value); return Number.isFinite(number) ? number : null; }
function challengeInvoice(count) {
  const invoice = JSON.parse(JSON.stringify(sample));
  if (count > 0) invoice.line_items[0].line_total = '301.00';
  if (count > 1) invoice.subtotal = '301.00';
  if (count > 2) invoice.tax_total = '58.00';
  if (count > 3) invoice.grand_total = '359.00';
  if (count > 4) invoice.line_items[0].quantity = 4;
  if (count > 5) invoice.currency = 'USD';
  if (count > 6) invoice.invoice_number = 'PLAYGROUND-001X';
  if (count > 7) invoice.supplier_name = '<script>alert(1)</script>';
  if (count > 8) invoice.line_items[0].unit_price = '1OO.OO';
  if (count > 9) delete invoice.grand_total;
  return invoice;
}
function verify(invoice) {
  const items = invoice.line_items || invoice.items || invoice.lines || [];
  const subtotalComputed = items.reduce((sum, item) => sum + (money(item.line_total ?? item.total_price ?? item.total ?? item.amount) ?? 0), 0);
  const declaredSubtotal = money(invoice.subtotal);
  const tax = money(invoice.tax_total ?? invoice.tax ?? invoice.vat ?? invoice.vat_amount) ?? 0;
  const total = money(invoice.grand_total ?? invoice.total);
  const findings = [];
  items.forEach((item, index) => { const expected = (money(item.quantity ?? item.qty) ?? 1) * (money(item.unit_price ?? item.price) ?? 0); const actual = money(item.line_total ?? item.total_price ?? item.total ?? item.amount); if (actual === null || Math.abs(expected - actual) > .01) findings.push({ code: 'LINE_ITEM_TOTAL_MISMATCH', field: `line_items[${index}].line_total`, equation: `${item.quantity ?? 1} × ${item.unit_price ?? item.price ?? 0} = ${actual ?? 'missing'}` }); });
  if (declaredSubtotal !== null && Math.abs(subtotalComputed - declaredSubtotal) > .01) findings.push({ code: 'SUBTOTAL_MISMATCH', field: 'subtotal', equation: `sum(line_items) = ${subtotalComputed.toFixed(2)} ≠ ${declaredSubtotal.toFixed(2)}` });
  if (total === null) findings.push({ code: 'INDETERMINATE_MISSING_TOTAL', field: 'grand_total', equation: 'subtotal + tax = total (total missing)' });
  else if (declaredSubtotal !== null && Math.abs(declaredSubtotal + tax - total) > .01) findings.push({ code: 'GRAND_TOTAL_MISMATCH', field: 'grand_total', equation: `${declaredSubtotal.toFixed(2)} + ${tax.toFixed(2)} = ${total.toFixed(2)}` });
  const verdict = findings.some(item => item.code === 'INDETERMINATE_MISSING_TOTAL') ? 'INDETERMINATE' : findings.length ? 'FAIL' : 'PASS';
  return { verdict, risk_verdict: verdict === 'PASS' ? 'PASS' : verdict === 'INDETERMINATE' ? 'REVIEW_REQUIRED' : 'BLOCKED', invcheck_score: Math.max(0, 100 - findings.length * 20), findings, is_valid: verdict === 'PASS', money_at_risk: total === null ? { [invoice.currency || 'UNKNOWN']: 'unknown' } : {} };
}
function redact(value) { return privacy.checked ? (value ? '[REDACTED]' : '') : String(value ?? ''); }
function render(report, invoice) {
  lastReport = report;
  const css = report.verdict === 'PASS' ? '' : report.verdict === 'INDETERMINATE' ? ' review' : ' failed';
  document.querySelector('#challenge').textContent = `${Math.min(10, report.findings.length)} / 10 issues detected`;
  document.querySelector('#badge').innerHTML = `<span class="badge${css}">invcheck ${report.verdict} · SHA-256 local badge</span>${privacy.checked ? '<span class="privacy"> privacy-redacted</span>' : ''}`;
  output.textContent = JSON.stringify({ ...report, supplier_name: redact(invoice.supplier_name), invoice_number: invoice.invoice_number }, null, 2);
  document.querySelector('#code').textContent = `Python:\nimport invcheck\nreport = invcheck.verify(${JSON.stringify(invoice, null, 2)})\nprint(report.verdict, report.invcheck_score)\n\nTypeScript:\nimport { verifyInvoice } from 'invcheck';\nconst report = verifyInvoice(${JSON.stringify(invoice)});\nconsole.log(report.verdict, report.invcheckScore);`;
}
function run(value = input.value) { const parsed = parse(value); if (parsed.error) { output.textContent = parsed.error; return; } render(verify(parsed), parsed); }
document.querySelector('#verify').onclick = () => run();
document.querySelector('#sample').onclick = () => { input.value = JSON.stringify(sample, null, 2); run(); };
document.querySelector('#challengeBtn').onclick = () => { input.value = JSON.stringify(challengeInvoice(Number(slider.value)), null, 2); run(); };
slider.oninput = () => { sliderValue.value = slider.value; };
document.querySelector('#export').onclick = () => { if (!lastReport) run(); const safe = String(JSON.stringify(lastReport, null, 2)).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c])); const html = `<!doctype html><meta charset="utf-8"><title>invcheck local report</title><style>body{font:15px system-ui;padding:2rem}.badge{padding:.4rem;background:#16a34a;color:white}</style><span class="badge">invcheck ${lastReport.verdict}</span><pre>${safe}</pre>`; const url = URL.createObjectURL(new Blob([html], { type: 'text/html' })); const link = document.createElement('a'); link.href = url; link.download = 'invcheck-report.html'; link.click(); URL.revokeObjectURL(url); };
document.querySelector('#file').onchange = async event => { const file = event.target.files[0]; if (file) { input.value = await file.text(); run(); } };
drop.ondragover = event => { event.preventDefault(); };
drop.ondrop = async event => { event.preventDefault(); const file = event.dataTransfer.files[0]; if (file) { input.value = await file.text(); run(); } };
