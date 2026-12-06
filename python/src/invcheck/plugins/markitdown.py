"""Microsoft MarkItDown plugin contract with lazy optional imports."""

from __future__ import annotations

import io
import json
from typing import Any

from .. import verify
from ..adapters import from_markitdown

__plugin_interface_version__ = 1


def _markitdown_types() -> tuple[type[Any], type[Any]]:
    try:
        from markitdown import DocumentConverter, DocumentConverterResult  # type: ignore
        return DocumentConverter, DocumentConverterResult
    except ImportError:
        try:
            from markitdown.converter import DocumentConverter, DocumentConverterResult  # type: ignore
            return DocumentConverter, DocumentConverterResult
        except ImportError as exc:
            raise ImportError("MarkItDown is not installed. Install invcheck[markitdown].") from exc


def _stream_name(stream_info: Any) -> str:
    if stream_info is None:
        return ""
    for attribute in ("filename", "file_name", "extension", "mime_type"):
        value = getattr(stream_info, attribute, None)
        if value:
            return str(value).casefold()
    if isinstance(stream_info, dict):
        return str(stream_info.get("filename", stream_info.get("extension", stream_info.get("mime_type", "")))).casefold()
    return ""


def _build_converter() -> Any:
    DocumentConverter, DocumentConverterResult = _markitdown_types()

    class InvCheckDocumentConverter(DocumentConverter):  # type: ignore[misc, valid-type]
        """Converter that verifies JSON/CSV/XML extracted by MarkItDown."""

        def accepts(self, file_stream: Any, stream_info: Any, **_: Any) -> bool:
            position = file_stream.tell() if hasattr(file_stream, "tell") else None
            try:
                sample = file_stream.read(4096)
                if isinstance(sample, str):
                    sample_bytes = sample.encode("utf-8", errors="ignore")
                else:
                    sample_bytes = bytes(sample)
                name = _stream_name(stream_info)
                return name.endswith((".json", ".xml", ".csv", ".txt")) or sample_bytes.lstrip().startswith((b"{", b"[", b"<"))
            finally:
                if position is not None and hasattr(file_stream, "seek"):
                    file_stream.seek(position)

        def convert(self, file_stream: Any, stream_info: Any, **_: Any) -> Any:
            position = file_stream.tell() if hasattr(file_stream, "tell") else None
            try:
                data = file_stream.read()
                text = data.decode("utf-8-sig") if isinstance(data, (bytes, bytearray)) else str(data)
                try:
                    payload: Any = json.loads(text)
                except json.JSONDecodeError:
                    payload = text
                report = verify(from_markitdown(payload))
                markdown = "# invcheck verification\n\n" + report.to_llm_feedback() + "\n\n```json\n" + json.dumps(report.to_dict(), default=str, indent=2) + "\n```\n"
                return DocumentConverterResult(markdown=markdown)
            finally:
                if position is not None and hasattr(file_stream, "seek"):
                    file_stream.seek(position)

    return InvCheckDocumentConverter()


def register_converters(markitdown: Any, **_: Any) -> Any:
    """Register an actual ``DocumentConverter`` with MarkItDown's host."""
    converter = _build_converter()
    register = getattr(markitdown, "register_converter", None)
    if register is None:
        raise TypeError("MarkItDown host does not expose register_converter")
    try:
        register(converter)
    except TypeError:
        register("invcheck", converter)
    return converter


def post_process(payload: Any) -> dict[str, Any]:
    return verify(from_markitdown(payload)).to_dict()
