"""Join PDFs into one file behind a contents page.

The contents page lists each part by its label with the page it starts on.
Each line links to that page, and each part is also bookmarked.
"""

from __future__ import annotations

import io
import math

from pypdf import PdfReader, PdfWriter
from pypdf.annotations import Link
from pypdf.generic import Fit
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen import canvas

from reporting.core.fonts import register_fonts
from reporting.core.theme import BASE_THEME as THEME

CONTENTS_TITLE = "Contents"
MARGIN_X = 56.0
TOP = 72.0
BOTTOM = 64.0
TITLE_GAP = 44.0
LINE_HEIGHT = 22.0
FONT_SIZE = 10.5


class UnmergeablePdf(Exception):
    """A part cannot be opened as a PDF."""


def _open(label: str, raw: bytes) -> PdfReader:
    try:
        reader = PdfReader(io.BytesIO(raw))
        if reader.is_encrypted and not reader.decrypt(""):
            raise UnmergeablePdf(f"{label} needs a password to open")
        if not reader.pages:
            raise UnmergeablePdf(f"{label} has no pages")
        return reader
    except UnmergeablePdf:
        raise
    except Exception as exc:  # noqa: BLE001 - name the part that failed
        raise UnmergeablePdf(f"{label} could not be read ({type(exc).__name__})") from exc


def _lines_per_page(height: float, first: bool) -> int:
    usable = height - TOP - BOTTOM - (TITLE_GAP if first else 0)
    return max(1, int(usable // LINE_HEIGHT))


def _contents_page_count(count: int, height: float) -> int:
    first = _lines_per_page(height, True)
    if count <= first:
        return 1
    return 1 + math.ceil((count - first) / _lines_per_page(height, False))


def _fit(text: str, font: str, width: float) -> str:
    if stringWidth(text, font, FONT_SIZE) <= width:
        return text
    while text and stringWidth(text + "…", font, FONT_SIZE) > width:
        text = text[:-1]
    return text.rstrip() + "…"


def _contents_pdf(
    entries: list[tuple[str, int]], size: tuple[float, float]
) -> tuple[bytes, list[tuple[int, tuple[float, float, float, float], int]]]:
    """Draw the contents pages.

    Returns the PDF and, for each entry, (contents page index, link rectangle,
    entry index) so the caller can link each line to its page.
    """
    register_fonts()
    font, bold = THEME.pdf_font, THEME.pdf_font_bold
    width, height = size
    out = io.BytesIO()
    c = canvas.Canvas(out, pagesize=size)
    c.setTitle(CONTENTS_TITLE)

    links: list[tuple[int, tuple[float, float, float, float], int]] = []
    page = 0
    remaining = list(enumerate(entries))
    while remaining:
        first = page == 0
        y = height - TOP
        if first:
            c.setFont(bold, 18)
            c.setFillColor(HexColor(THEME.primary))
            c.drawString(MARGIN_X, y, CONTENTS_TITLE)
            c.setStrokeColor(HexColor(THEME.border))
            c.setLineWidth(0.8)
            c.line(MARGIN_X, y - 12, width - MARGIN_X, y - 12)
            y -= TITLE_GAP
        take = _lines_per_page(height, first)
        for index, (label, number) in remaining[:take]:
            page_text = str(number)
            page_x = width - MARGIN_X
            number_width = stringWidth(page_text, font, FONT_SIZE)
            label_space = page_x - MARGIN_X - number_width - 24
            shown = _fit(label, font, label_space)

            c.setFont(font, FONT_SIZE)
            c.setFillColor(HexColor(THEME.text))
            c.drawString(MARGIN_X, y, shown)
            c.drawRightString(page_x, y, page_text)

            # Dotted leader between the label and its page number.
            start = MARGIN_X + stringWidth(shown, font, FONT_SIZE) + 6
            end = page_x - number_width - 6
            if end > start:
                c.setStrokeColor(HexColor(THEME.muted))
                c.setLineWidth(0.6)
                c.setDash(0.8, 2.4)
                c.line(start, y + 1, end, y + 1)
                c.setDash()

            links.append((page, (MARGIN_X, y - 5, page_x, y + FONT_SIZE + 2), index))
            y -= LINE_HEIGHT
        remaining = remaining[take:]

        c.setFont(font, 8)
        c.setFillColor(HexColor(THEME.muted))
        c.drawRightString(width - MARGIN_X, BOTTOM / 2, f"{CONTENTS_TITLE} {page + 1}")
        c.showPage()
        page += 1

    c.save()
    return out.getvalue(), links


def merge_pdfs(parts: list[tuple[str, bytes]]) -> bytes:
    if not parts:
        raise UnmergeablePdf("there are no PDFs to merge")
    readers = [(label, _open(label, raw)) for label, raw in parts]

    # The contents page matches the first report's page size.
    box = readers[0][1].pages[0].mediabox
    size = (float(box.width), float(box.height)) if box.width and box.height else A4
    contents_pages = _contents_page_count(len(readers), size[1])

    # Page numbers are as printed: page 1 is the first contents page.
    starts: list[int] = []
    next_index = contents_pages
    for _, reader in readers:
        starts.append(next_index)
        next_index += len(reader.pages)
    entries = [(label, start + 1) for (label, _), start in zip(readers, starts)]

    contents, links = _contents_pdf(entries, size)
    writer = PdfWriter()
    writer.append(PdfReader(io.BytesIO(contents)), import_outline=False)
    if len(writer.pages) != contents_pages:
        raise UnmergeablePdf("the contents page could not be laid out")

    for (label, reader), start in zip(readers, starts):
        writer.append(reader, import_outline=False)

    writer.add_outline_item(CONTENTS_TITLE, 0)
    for (label, _), start in zip(readers, starts):
        writer.add_outline_item(label, start)

    for page, rect, index in links:
        writer.add_annotation(page, Link(rect=rect, target_page_index=starts[index], fit=Fit.fit()))

    out = io.BytesIO()
    writer.write(out)
    return out.getvalue()
