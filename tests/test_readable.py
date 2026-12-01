import io
import secrets

from pypdf import PdfReader, PdfWriter
from pypdf.constants import UserAccessPermissions as Allow

from sed_report_engine.readable import UnreadablePdf, readable_pdf


def _locked() -> bytes:
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    writer.encrypt(
        user_password="",
        owner_password=secrets.token_urlsafe(32),
        algorithm="RC4-128",
        permissions_flag=Allow.PRINT | Allow.EXTRACT,
    )
    out = io.BytesIO()
    writer.write(out)
    return out.getvalue()


def test_a_permission_locked_pdf_is_rewritten_without_encryption():
    locked = _locked()
    assert PdfReader(io.BytesIO(locked)).is_encrypted
    opened = readable_pdf(locked)
    assert opened.startswith(b"%PDF")
    assert not PdfReader(io.BytesIO(opened)).is_encrypted


def test_a_plain_pdf_is_unchanged():
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    out = io.BytesIO()
    writer.write(out)
    plain = out.getvalue()
    assert readable_pdf(plain) == plain


def test_a_non_pdf_is_refused():
    try:
        readable_pdf(b"<html>not a pdf</html>")
    except UnreadablePdf as exc:
        assert "not a PDF" in str(exc)
    else:
        raise AssertionError("expected UnreadablePdf")
