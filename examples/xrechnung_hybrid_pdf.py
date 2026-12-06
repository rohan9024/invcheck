import json
import sys
from invcheck import verify_hybrid_pdf

if len(sys.argv) < 2:
    raise SystemExit("usage: python xrechnung_hybrid_pdf.py invoice.pdf [visual.json]")
visual = json.loads(open(sys.argv[2], encoding="utf-8").read()) if len(sys.argv) > 2 else None
print(verify_hybrid_pdf(sys.argv[1], visual_invoice=visual))
