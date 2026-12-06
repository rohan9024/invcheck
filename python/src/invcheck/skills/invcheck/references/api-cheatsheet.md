# invcheck API cheatsheet

```python
from invcheck import check_file, verify_with_healing, verify_hybrid_pdf
from invcheck.export_xml import to_ubl_xml, to_cii_xml
from invcheck.html_report import render_html

report = check_file("invoice.json", pack="eu-peppol", mode="strict")
xml = to_ubl_xml(report.normalized_invoice, profile="peppol")
html = render_html(report)
```

```ts
import { checkFile, toUblXml, renderHtml } from 'invcheck';
const report = checkFile('invoice.json', { mode: 'strict', pack: 'eu-peppol' });
const xml = toUblXml(report.normalizedInvoice!, 'peppol');
const page = renderHtml(report);
```

Use `invcheck serve` for the stdlib HTTP API, `verify_dataframe` for batch rows,
`to_datev_extf` for DATEV export, and `analyze_invoice_batch` for review-only
fraud signals.
