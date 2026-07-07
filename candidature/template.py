"""CV document layout — A4 Word format with two-column lines and section headers."""

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

# ---------------------------------------------------------------------------
# Style constants
# ---------------------------------------------------------------------------

FONT_NAME = "Calibri"
FONT_SIZE_NAME = 18
FONT_SIZE_CONTACT = 9
FONT_SIZE_SECTION = 11
FONT_SIZE_BODY = 9.5
FONT_SIZE_BULLET = 9

PAGE_MARGIN_CM = 1.6
ACCENT_COLOR = "1F4E79"
TEXT_COLOR = "000000"


# ---------------------------------------------------------------------------
# Low-level helpers
# ---------------------------------------------------------------------------

def _set_paragraph_border(paragraph, *, color="1F4E79", size=8, position="bottom"):
    p_pr = paragraph._p.get_or_add_pPr()
    p_borders = p_pr.find(qn("w:pBdr"))
    if p_borders is None:
        p_borders = OxmlElement("w:pBdr")
        p_pr.append(p_borders)
    border = OxmlElement(f"w:{position}")
    border.set(qn("w:val"), "single")
    border.set(qn("w:sz"), str(size))
    border.set(qn("w:space"), "1")
    border.set(qn("w:color"), color)
    p_borders.append(border)


def _styled_run(paragraph, text, *, bold=False, size=FONT_SIZE_BODY, color=TEXT_COLOR):
    run = paragraph.add_run(text)
    run.font.name = FONT_NAME
    run.font.size = Pt(size)
    run.bold = bold
    run.font.color.rgb = RGBColor.from_string(color)
    paragraph.paragraph_format.line_spacing = 1.0
    return run


def _add_right_tab_stop(paragraph, position_cm):
    paragraph.paragraph_format.tab_stops.add_tab_stop(
        Cm(position_cm), WD_TAB_ALIGNMENT.RIGHT
    )


# ---------------------------------------------------------------------------
# High-level CV components
# ---------------------------------------------------------------------------

def add_header(doc, name, contact_line):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    _styled_run(p, name, bold=True, size=FONT_SIZE_NAME)
    p.paragraph_format.space_after = Pt(1)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    _styled_run(p, contact_line, size=FONT_SIZE_CONTACT)
    p.paragraph_format.space_after = Pt(4)


def add_section_header(doc, title):
    p = doc.add_paragraph()
    _styled_run(p, title, bold=True, size=FONT_SIZE_SECTION, color=ACCENT_COLOR)
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(2)
    _set_paragraph_border(p, color=ACCENT_COLOR, size=8, position="bottom")


def add_two_column_line(doc, left, right, *, bold_left=True, right_tab_cm=16.6):
    """Left text + right text on the same line via a right-aligned tab stop."""
    p = doc.add_paragraph()
    _add_right_tab_stop(p, right_tab_cm)
    _styled_run(p, left, bold=bold_left, size=FONT_SIZE_BODY)
    _styled_run(p, "\t" + right, bold=False, size=FONT_SIZE_BODY)
    p.paragraph_format.space_after = Pt(0)


def add_subtitle_line(doc, text):
    p = doc.add_paragraph()
    _styled_run(p, text, bold=False, size=FONT_SIZE_BODY)
    p.paragraph_format.space_after = Pt(1)


def add_bullets(doc, items):
    for item in items:
        p = doc.add_paragraph(style="List Bullet")
        _styled_run(p, item, size=FONT_SIZE_BULLET)
        p.paragraph_format.space_after = Pt(1)


def add_spacer(doc, pt=2):
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(pt)


# ---------------------------------------------------------------------------
# Main builder
# ---------------------------------------------------------------------------

def build_cv(data: dict, output_path: str) -> None:
    """Generate a .docx CV file from a structured data dict.

    Expected shape:
        {
            "name": str,
            "contact": str,
            "sections": [
                {
                    "title": str,
                    "entries": [
                        {"kind": "experience", "left": str, "right": str,
                         "subtitle": str, "bullets": [str, ...]},
                        {"kind": "bullets", "items": [str, ...]},
                    ]
                },
                ...
            ]
        }
    """
    doc = Document()

    section = doc.sections[0]
    section.page_height = Cm(29.7)
    section.page_width = Cm(21.0)
    for attr in ("left_margin", "right_margin", "top_margin", "bottom_margin"):
        setattr(section, attr, Cm(PAGE_MARGIN_CM))

    right_tab = 21.0 - 2 * PAGE_MARGIN_CM

    add_header(doc, data["name"], data["contact"])

    for section_data in data["sections"]:
        add_section_header(doc, section_data["title"])
        for entry in section_data["entries"]:
            kind = entry.get("kind", "experience")
            if kind == "experience":
                add_two_column_line(doc, left=entry["left"], right=entry["right"], right_tab_cm=right_tab)
                if entry.get("subtitle"):
                    add_subtitle_line(doc, entry["subtitle"])
                if entry.get("bullets"):
                    add_bullets(doc, entry["bullets"])
            elif kind == "bullets":
                add_bullets(doc, entry["items"])
            elif kind == "text":
                add_subtitle_line(doc, entry["text"])
        add_spacer(doc)

    doc.save(output_path)
    print(f"✅ CV généré : {output_path}")


# ---------------------------------------------------------------------------
# Standalone demo — python -m candidature.template
# ---------------------------------------------------------------------------

_DEMO_DATA = {
    "name": "Your Name",
    "contact": "City, Country | your.email@example.com | +33 6 00 00 00 00 | Nationality",
    "sections": [
        {
            "title": "Education",
            "entries": [
                {
                    "kind": "experience",
                    "left": "2018 - 2023     Your School",
                    "right": "City, Country",
                    "subtitle": "Your Degree — specialisation, honours",
                },
            ],
        },
        {
            "title": "Professional experience",
            "entries": [
                {
                    "kind": "experience",
                    "left": "01/2023 - Present     Your Title",
                    "right": "City, Country",
                    "subtitle": "Company — short description",
                    "bullets": [
                        "Achievement 1 — quantified result",
                        "Achievement 2 — quantified result",
                    ],
                },
            ],
        },
        {
            "title": "Technical skills",
            "entries": [
                {
                    "kind": "bullets",
                    "items": [
                        "Languages: Python, SQL",
                        "Cloud: AWS, Docker, Kubernetes",
                    ],
                },
            ],
        },
    ],
}


if __name__ == "__main__":
    import os
    os.makedirs("output", exist_ok=True)
    build_cv(_DEMO_DATA, "output/cv_template_demo.docx")
