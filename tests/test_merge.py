import io

import pytest
from pypdf import PdfReader, PdfWriter

from sed_report_engine.merge import UnmergeablePdf, merge_pdfs


def blank_pdf(pages: int) -> bytes:
    writer = PdfWriter()
    for _ in range(pages):
        writer.add_blank_page(595, 842)
    out = io.BytesIO()
    writer.write(out)
    return out.getvalue()


def link_targets(reader: PdfReader, page: int) -> list[int]:
    targets = []
    for ref in reader.pages[page].get("/Annots") or []:
        annot = ref.get_object()
        if annot.get("/Subtype") == "/Link":
            targets.append(reader.get_page_number(annot["/Dest"][0].get_object()))
    return targets


def test_contents_page_lists_each_part_with_its_page():
    merged = merge_pdfs([("B1 – Ridge beam", blank_pdf(3)), ("C1 – Post", blank_pdf(2))])
    reader = PdfReader(io.BytesIO(merged))

    assert len(reader.pages) == 1 + 3 + 2
    text = reader.pages[0].extract_text()
    assert "Contents" in text
    assert "B1 – Ridge beam" in text and "C1 – Post" in text
    # Printed page numbers: B1 starts on page 2, C1 on page 5.
    lines = [line.strip() for line in text.splitlines()]
    assert lines[1:5] == ["B1 – Ridge beam", "2", "C1 – Post", "5"]
    assert link_targets(reader, 0) == [1, 4]
    assert [item.title for item in reader.outline] == ["Contents", "B1 – Ridge beam", "C1 – Post"]


def test_long_lists_continue_onto_more_contents_pages():
    parts = [(f"E{i}", blank_pdf(1)) for i in range(60)]
    reader = PdfReader(io.BytesIO(merge_pdfs(parts)))

    contents_pages = len(reader.pages) - 60
    assert contents_pages >= 2
    targets = [t for page in range(contents_pages) for t in link_targets(reader, page)]
    assert targets == list(range(contents_pages, contents_pages + 60))


def test_unreadable_part_is_named():
    with pytest.raises(UnmergeablePdf, match="E2 could not be read"):
        merge_pdfs([("E1", blank_pdf(1)), ("E2", b"not a pdf")])
