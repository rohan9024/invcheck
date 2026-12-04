"""Optional MarkItDown plugin entry point; imports MarkItDown only when enabled."""
def register_converters(markitdown, **kwargs):
    try:
        from .middleware import validate_extraction
    except Exception:
        return
    # MarkItDown's plugin API is converter-oriented. The hook is intentionally
    # conservative: it exposes the verifier to plugin hosts without altering
    # document conversion semantics.
    setattr(markitdown, "invcheck_validate", validate_extraction)
