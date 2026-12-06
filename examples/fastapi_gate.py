from fastapi import FastAPI
from invcheck.integrations.fastapi import verify_invoice_dependency

app = FastAPI()

@app.post("/verify")
def verify(invoice: dict):
    return verify_invoice_dependency(invoice).to_dict()
