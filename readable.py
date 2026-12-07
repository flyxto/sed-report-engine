"""Turn an issued report into a PDF Firma can read.

Issued PS1, SIR, RFI and PS4 files are permission-locked: an empty user
password and a discarded owner password. The bytes still start with %PDF,
but Firma rejects that encryption as "not a readable PDF".
"""

from __future__ import annotations

import io

from pypdf import PdfReader, PdfWriter
from pypdf.errors import PdfReadError
from reportlab.pdfgen import canvas


class UnreadablePdf(Exception):
    """The file cannot be opened as a PDF for signing."""


def _text_rows(page) -> list[tuple[float, float, str]]:
    rows: list[tuple[float, float, str]] = []

    def visit(text, cm, tm, font_dict, font_size):
        if not text or not str(text).strip():
            return
        x = cm[0] * tm[4] + cm[2] * tm[5] + cm[4]
        y = cm[1] * tm[4] + cm[3] * tm[5] + cm[5]
        rows.append((y, x, str(text)))

    page.extract_text(visitor_text=visit)
    return rows


def _signature_anchor_target(reader: PdfReader) -> tuple[int, float] | None:
    """The document-control page of a calculation report that has no signature line."""
    texts = [page.extract_text() or "" for page in reader.pages]
    if any("Date:" in text for text in texts):
        return None
    opening = "\n".join(texts[:4])
    if "Structural Calculations Report" not in opening or "Document Control" not in opening:
        return None
    index = next(i for i, text in enumerate(texts) if "Document Control" in text)
    body = [y for y, _x, _text in _text_rows(reader.pages[index]) if y > 90]
    y = min(body) - 28 if body else 470
    return index, 120 if y < 90 else y


def _stamp_signature_anchor(writer: PdfWriter, index: int, y: float) -> None:
    page = writer.pages[index]
    packet = io.BytesIO()
    drawn = canvas.Canvas(packet, pagesize=(float(page.mediabox.width), float(page.mediabox.height)))
    drawn.setFont("Helvetica-Bold", 10)
    drawn.drawString(42.5, y, "Date:")
    drawn.save()
    packet.seek(0)
    page.merge_page(PdfReader(packet).pages[0])


def readable_pdf(data: bytes) -> bytes:
    if not data.startswith(b"%PDF"):
        raise UnreadablePdf("The issued file is not a PDF.")
    try:
        reader = PdfReader(io.BytesIO(data))
    except PdfReadError as exc:
        raise UnreadablePdf("The issued PDF could not be opened.") from exc
    encrypted = reader.is_encrypted
    if encrypted:
        try:
            opened = reader.decrypt("")
        except Exception as exc:
            raise UnreadablePdf("The issued PDF is locked and could not be opened for signing.") from exc
        if not opened:
            raise UnreadablePdf("The issued PDF is locked and could not be opened for signing.")
    anchor = _signature_anchor_target(reader)
    if not encrypted and anchor is None:
        return data
    writer = PdfWriter()
    writer.append(reader)
    if anchor is not None:
        _stamp_signature_anchor(writer, *anchor)
    out = io.BytesIO()
    writer.write(out)
    result = out.getvalue()
    if not result.startswith(b"%PDF"):
        raise UnreadablePdf("The issued PDF could not be prepared for signing.")
    return result
