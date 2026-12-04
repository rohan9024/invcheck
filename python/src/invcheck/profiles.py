"""Named document profiles share the same canonical math engine."""
PROFILES = {
    "invoice": {"requires_number": True, "requires_date": True},
    "receipt": {"requires_number": False, "requires_date": True},
    "purchase_order": {"requires_number": True, "requires_date": True},
    "credit_note": {"requires_number": True, "requires_date": True},
    "expense_report": {"requires_number": False, "requires_date": True},
    "goods_receipt": {"requires_number": False, "requires_date": True},
}

def get_profile(name: str):
    if name not in PROFILES:
        raise ValueError(f"Unknown document profile: {name}")
    return PROFILES[name].copy()
