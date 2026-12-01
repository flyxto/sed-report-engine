"""Turn an issued report into a PDF Firma can read.

Issued PS1, SIR, RFI and PS4 files are permission-locked: an empty user
password and a discarded owner password. The bytes still start with %PDF,
but Firma rejects that encryption as "not a readable PDF".
"""

from __future__ import annotations

import io

from pypdf import PdfReader, PdfWriter
from pypdf.errors import PdfReadError


class UnreadablePdf(Exception):
    """The file cannot be opened as a PDF for signing."""


def readable_pdf(data: bytes) -> bytes:
    if not data.startswith(b"%PDF"):
        raise UnreadablePdf("The issued file is not a PDF.")
    try:
        reader = PdfReader(io.BytesIO(data))
    except PdfReadError as exc:
        raise UnreadablePdf("The issued PDF could not be opened.") from exc
    if not reader.is_encrypted:
        return data
    try:
        opened = reader.decrypt("")
    except Exception as exc:
        raise UnreadablePdf("The issued PDF is locked and could not be opened for signing.") from exc
    if not opened:
        raise UnreadablePdf("The issued PDF is locked and could not be opened for signing.")
    writer = PdfWriter()
    writer.append(reader)
    out = io.BytesIO()
    writer.write(out)
    result = out.getvalue()
    if not result.startswith(b"%PDF"):
        raise UnreadablePdf("The issued PDF could not be prepared for signing.")
    return result
