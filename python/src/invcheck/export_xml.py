"""Deterministic, dependency-free UBL 2.1 and UN/CEFACT CII serializers."""

from __future__ import annotations

import xml.etree.ElementTree as ET
from decimal import Decimal
from typing import Any

from .en16931 import validate_einvoice
from .normalizer import normalize_invoice
from .types import CanonicalInvoice

UBL_NS = "urn:oasis:names:specification:ubl:schema:xsd:Invoice-2"
UBL_CREDIT_NS = "urn:oasis:names:specification:ubl:schema:xsd:CreditNote-2"
UBL_CAC = "urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2"
UBL_CBC = "urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2"
CII_NS = "urn:un:unece:uncefact:data:standard:CrossIndustryInvoice:100"
CII_RAM = "urn:un:unece:uncefact:data:standard:ReusableAggregateBusinessInformationEntity:100"

_CUSTOMIZATION = {
    "en16931": "urn:cen.eu:en16931:2017",
    "xrechnung": "urn:cen.eu:en16931:2017#compliant#urn:xeinkauf.de:kosit:xrechnung_3.0",
    "peppol": "urn:cen.eu:en16931:2017#compliant#urn:fdc:peppol.eu:2017:poacc:billing:3.0",
    "factur-x": "urn:cen.eu:en16931:2017",
}


def _invoice(value: Any) -> CanonicalInvoice:
    return value if isinstance(value, CanonicalInvoice) else normalize_invoice(value)


def _preflight(invoice: CanonicalInvoice, profile: str, validate: bool) -> None:
    if not validate:
        return
    result = validate_einvoice(invoice, pack={"xrechnung": "eu-de", "peppol": "eu-peppol"}.get(profile, profile))
    if not result["is_valid"]:
        diagnostics = "; ".join(f"{f['rule_id']} ({f['path']}): {f['message']}" for f in result["findings"])
        raise ValueError(f"Cannot serialize invalid {profile} invoice: {diagnostics}")


def _money(parent: ET.Element, tag: str, value: Any, currency: str | None = None) -> ET.Element:
    element = ET.SubElement(parent, f"{{{UBL_CBC}}}{tag}")
    if currency:
        element.set("currencyID", currency)
    element.text = f"{Decimal(str(value or 0)):.2f}"
    return element


def to_ubl_xml(invoice: Any, profile: str = "en16931", *, validate: bool = True) -> str:
    if profile not in {"en16931", "xrechnung", "peppol"}:
        raise ValueError("profile must be en16931, xrechnung, or peppol")
    inv = _invoice(invoice)
    _preflight(inv, profile, validate)
    is_credit = inv.grand_total < 0 or any(item.line_total < 0 for item in inv.line_items)
    root_namespace = UBL_CREDIT_NS if is_credit else UBL_NS
    root = ET.Element(f"{{{root_namespace}}}{'CreditNote' if is_credit else 'Invoice'}")
    ET.SubElement(root, f"{{{UBL_CBC}}}CustomizationID").text = _CUSTOMIZATION[profile]
    ET.SubElement(root, f"{{{UBL_CBC}}}ProfileID").text = profile
    ET.SubElement(root, f"{{{UBL_CBC}}}ID").text = inv.invoice_number or ""
    ET.SubElement(root, f"{{{UBL_CBC}}}IssueDate").text = inv.invoice_date or ""
    ET.SubElement(root, f"{{{UBL_CBC}}}DocumentCurrencyCode").text = inv.currency

    supplier = ET.SubElement(root, f"{{{UBL_CAC}}}AccountingSupplierParty")
    supplier_party = ET.SubElement(supplier, f"{{{UBL_CAC}}}Party")
    supplier_name = ET.SubElement(ET.SubElement(supplier_party, f"{{{UBL_CAC}}}PartyName"), f"{{{UBL_CBC}}}Name")
    supplier_name.text = inv.supplier_name or ""
    if inv.supplier_vat:
        tax_scheme = ET.SubElement(ET.SubElement(supplier_party, f"{{{UBL_CAC}}}PartyTaxScheme"), f"{{{UBL_CBC}}}CompanyID")
        tax_scheme.text = inv.supplier_vat
    if inv.supplier_iban:
        account = ET.SubElement(ET.SubElement(root, f"{{{UBL_CAC}}}PaymentMeans"), f"{{{UBL_CAC}}}PayeeFinancialAccount")
        ET.SubElement(account, f"{{{UBL_CBC}}}ID").text = inv.supplier_iban

    tax_total = ET.SubElement(root, f"{{{UBL_CAC}}}TaxTotal")
    _money(tax_total, "TaxAmount", inv.tax_total, inv.currency)
    brackets = inv.tax_brackets or [{"rate": (inv.tax_total / inv.subtotal * 100 if inv.subtotal else Decimal("0")), "basis": inv.subtotal, "amount": inv.tax_total}]
    for bracket in brackets:
        subtotal = ET.SubElement(tax_total, f"{{{UBL_CAC}}}TaxSubtotal")
        _money(subtotal, "TaxableAmount", bracket.get("basis", 0), inv.currency)
        _money(subtotal, "TaxAmount", bracket.get("amount", 0), inv.currency)
        category = ET.SubElement(subtotal, f"{{{UBL_CAC}}}TaxCategory")
        rate = Decimal(str(bracket.get("rate", 0)))
        ET.SubElement(category, f"{{{UBL_CBC}}}ID").text = "Z" if rate == 0 else "S"
        _money(category, "Percent", rate)
        ET.SubElement(ET.SubElement(category, f"{{{UBL_CAC}}}TaxScheme"), f"{{{UBL_CBC}}}ID").text = "VAT"

    monetary = ET.SubElement(root, f"{{{UBL_CAC}}}LegalMonetaryTotal")
    _money(monetary, "LineExtensionAmount", inv.subtotal, inv.currency)
    _money(monetary, "TaxExclusiveAmount", inv.subtotal, inv.currency)
    _money(monetary, "TaxInclusiveAmount", inv.grand_total, inv.currency)
    _money(monetary, "PayableAmount", inv.grand_total, inv.currency)
    line_tag = "CreditNoteLine" if is_credit else "InvoiceLine"
    for index, item in enumerate(inv.line_items, 1):
        line = ET.SubElement(root, f"{{{UBL_CAC}}}{line_tag}")
        ET.SubElement(line, f"{{{UBL_CBC}}}ID").text = str(index)
        ET.SubElement(line, f"{{{UBL_CBC}}}{'CreditedQuantity' if is_credit else 'InvoicedQuantity'}").text = f"{item.quantity:.4f}"
        _money(line, "LineExtensionAmount", item.line_total, inv.currency)
        item_node = ET.SubElement(ET.SubElement(line, f"{{{UBL_CAC}}}Item"), f"{{{UBL_CBC}}}Name")
        item_node.text = item.description
        price = ET.SubElement(ET.SubElement(line, f"{{{UBL_CAC}}}Price"), f"{{{UBL_CBC}}}PriceAmount")
        price.set("currencyID", inv.currency); price.text = f"{item.unit_price:.2f}"
    ET.register_namespace("", root_namespace); ET.register_namespace("cac", UBL_CAC); ET.register_namespace("cbc", UBL_CBC)
    return ET.tostring(root, encoding="unicode", xml_declaration=True)


def to_cii_xml(invoice: Any, profile: str = "en16931", *, validate: bool = True) -> str:
    if profile not in {"en16931", "xrechnung", "factur-x"}:
        raise ValueError("profile must be en16931, xrechnung, or factur-x")
    inv = _invoice(invoice); _preflight(inv, "eu-de" if profile == "xrechnung" else "en16931", validate)
    root = ET.Element(f"{{{CII_NS}}}CrossIndustryInvoice")
    context = ET.SubElement(root, f"{{{CII_RAM}}}ExchangedDocumentContext")
    ET.SubElement(ET.SubElement(context, f"{{{CII_RAM}}}GuidelineSpecifiedDocumentContextParameter"), f"{{{CII_RAM}}}ID").text = _CUSTOMIZATION[profile]
    document = ET.SubElement(root, f"{{{CII_RAM}}}ExchangedDocument"); ET.SubElement(document, f"{{{CII_RAM}}}ID").text = inv.invoice_number or ""; issue_date = ET.SubElement(document, f"{{{CII_RAM}}}IssueDateTime"); ET.SubElement(issue_date, f"{{{CII_RAM}}}DateTimeString").text = inv.invoice_date or ""
    transaction = ET.SubElement(root, f"{{{CII_RAM}}}SupplyChainTradeTransaction")
    agreement = ET.SubElement(transaction, f"{{{CII_RAM}}}ApplicableHeaderTradeAgreement")
    seller = ET.SubElement(ET.SubElement(agreement, f"{{{CII_RAM}}}SellerTradeParty"), f"{{{CII_RAM}}}Name"); seller.text = inv.supplier_name or ""
    if inv.supplier_iban:
        account = ET.SubElement(ET.SubElement(transaction, f"{{{CII_RAM}}}ApplicableHeaderTradeSettlement"), f"{{{CII_RAM}}}SpecifiedTradeSettlementPaymentMeans")
        ET.SubElement(ET.SubElement(account, f"{{{CII_RAM}}}PayeePartyCreditorFinancialAccount"), f"{{{CII_RAM}}}IBANID").text = inv.supplier_iban
    for index, item in enumerate(inv.line_items, 1):
        line = ET.SubElement(transaction, f"{{{CII_RAM}}}IncludedSupplyChainTradeLineItem")
        ET.SubElement(ET.SubElement(line, f"{{{CII_RAM}}}AssociatedDocumentLineDocument"), f"{{{CII_RAM}}}LineID").text = str(index)
        product = ET.SubElement(ET.SubElement(line, f"{{{CII_RAM}}}SpecifiedTradeProduct"), f"{{{CII_RAM}}}Name"); product.text = item.description
        agreement = ET.SubElement(line, f"{{{CII_RAM}}}SpecifiedLineTradeAgreement"); _cii_amount(ET.SubElement(agreement, f"{{{CII_RAM}}}NetPriceProductTradePrice"), "ChargeAmount", item.unit_price)
        delivery = ET.SubElement(line, f"{{{CII_RAM}}}SpecifiedLineTradeDelivery"); ET.SubElement(delivery, f"{{{CII_RAM}}}BilledQuantity").text = f"{item.quantity:.4f}"
        settlement = ET.SubElement(line, f"{{{CII_RAM}}}SpecifiedLineTradeSettlement"); _cii_amount(settlement, "LineTotalAmount", item.line_total)
    settlement = ET.SubElement(transaction, f"{{{CII_RAM}}}ApplicableHeaderTradeSettlement"); ET.SubElement(settlement, f"{{{CII_RAM}}}InvoiceCurrencyCode").text = inv.currency
    monetary = ET.SubElement(settlement, f"{{{CII_RAM}}}SpecifiedTradeSettlementHeaderMonetarySummation")
    for tag, value in (("LineTotalAmount", inv.subtotal), ("TaxBasisTotalAmount", inv.subtotal), ("TaxTotalAmount", inv.tax_total), ("GrandTotalAmount", inv.grand_total), ("DuePayableAmount", inv.grand_total)):
        _cii_amount(monetary, tag, value)
    ET.register_namespace("", CII_NS); ET.register_namespace("ram", CII_RAM)
    return ET.tostring(root, encoding="unicode", xml_declaration=True)


def _cii_amount(parent: ET.Element, tag: str, value: Any) -> ET.Element:
    element = ET.SubElement(parent, f"{{{CII_RAM}}}{tag}"); element.text = f"{Decimal(str(value or 0)):.2f}"; return element


__all__ = ["to_ubl_xml", "to_cii_xml"]
