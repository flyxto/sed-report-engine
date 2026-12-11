"""The SIR's "Structural element inspected" card, for checks from an element's
inspection plan and for observations the inspector added by hand."""

import io
import json
import re
from pathlib import Path

from pypdf import PdfReader

from sed_reporting.project_data import Project, ProjectData, load_library
from sed_reporting.sir import build_sir_pdf

SAMPLE = Path(__file__).resolve().parents[1] / "vendor" / "sed_reporting" / "data" / "project_sample.json"


def _placeholder(url):
    from sed_reporting.dev.server import placeholder_fetch
    return placeholder_fetch(url)


def _text(project_json):
    pd = ProjectData(Project.model_validate(project_json), load_library())
    pdf = build_sir_pdf(pd, 1, _placeholder)
    return re.sub(r"\s+", " ", " ".join(p.extract_text() for p in PdfReader(io.BytesIO(pdf)).pages))


def test_each_section_shows_only_its_element_and_checklist_item():
    project = json.loads(SAMPLE.read_text(encoding="utf-8"))
    sir = project["reports"]["sir"]
    sir["additionalInspections"] = [{"item": "Lintel bearing"}]
    sir["visits"][0]["items"].append({
        "inspection": "Lintel bearing",
        "element": "Lintel L2",
        "observations": [{"id": "l2-1", "text": "Bearing is 150 mm each side.", "result": "Pass"}],
    })
    text = _text(project)
    # Every section shows only its element and checklist item: no elements covered, no drawing reference.
    assert "2. Lintel bearing" in text                 # the heading is the checklist item
    assert "Element Lintel L2 Checklist item Lintel bearing Observations:" in text
    assert "Elements covered" not in text and "Drawing reference" not in text
