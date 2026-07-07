"""Cover letter generation — fetches Notion text and builds FR + EN .docx files."""

from __future__ import annotations

import os
from pathlib import Path

import requests
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Cm, Pt, RGBColor
from notion_client import Client

from .notion import NOTION_API_VERSION, normalize_notion_id, prop_value

DB_CANDIDATURES = "e6324116eac342a5aa66d022affc63bd"

FONT      = "Calibri"
ACCENT    = RGBColor(0x1F, 0x4E, 0x79)
GREY      = RGBColor(0x55, 0x55, 0x55)
MIME_DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


# ===========================================================================
# Notion fetch
# ===========================================================================

def fetch_candidature(notion: Client, cand_id: str) -> dict:
    page  = notion.pages.retrieve(page_id=cand_id)
    props = page["properties"]
    return {
        "entreprise":   prop_value(props, "Entreprise") or "Entreprise",
        "poste":        prop_value(props, "Poste") or "Poste",
        "lettre_fr":    prop_value(props, "Lettre de motivation") or "",
        "lettre_en":    prop_value(props, "Lettre EN") or "",
        "localisation": prop_value(props, "Localisation CV") or "",
    }


def fetch_profil(notion: Client) -> dict:
    return {
        "name":  os.environ.get("CV_NAME",  "Pierre-Louis LANDOUZI"),
        "email": os.environ.get("CV_EMAIL", "your.email@example.com"),
        "tel":   os.environ.get("CV_PHONE", "+33 6 00 00 00 00"),
    }


# ===========================================================================
# DOCX generation
# ===========================================================================

def _parse_paragraphs(lettre_text: str, name: str) -> tuple[list[str], str]:
    """Split letter text into paragraphs and extract the signature."""
    lines = lettre_text.strip().split("\n")
    body_lines: list[str] = []
    signature_name = ""

    for line in lines:
        stripped = line.strip()
        if not stripped:
            continue
        if stripped in (name, name.upper()):
            signature_name = stripped
            continue
        body_lines.append(stripped)

    current: list[str] = []
    paragraphs: list[str] = []
    for line in body_lines:
        low = line.lower()
        if low.startswith(("madame", "dear ", "bonjour,", "bonjour\n", "monsieur")):
            if current:
                paragraphs.append(" ".join(current))
                current = []
            paragraphs.append(line)
        elif low.startswith(("cordialement", "best regards")):
            if current:
                paragraphs.append(" ".join(current))
                current = []
            paragraphs.append(line)
        else:
            current.append(line)
    if current:
        paragraphs.append(" ".join(current))

    return paragraphs, signature_name or name


def build_lettre_docx(
        name: str,
        contact_info: str,
        entreprise: str,
        poste: str,
        lettre_text: str,
        output_path: str,
        lang: str = "FR",
) -> None:
    """Build an A4 cover letter .docx with styling consistent with the CV."""
    doc = Document()

    section = doc.sections[0]
    section.page_width  = Cm(21)
    section.page_height = Cm(29.7)
    for attr in ("left_margin", "right_margin", "top_margin", "bottom_margin"):
        setattr(section, attr, Cm(2.5))

    normal = doc.styles["Normal"]
    normal.font.name = FONT
    normal.font.size = Pt(10)

    def para(text, *, bold=False, color=None, size=10, align=WD_ALIGN_PARAGRAPH.LEFT,
             space_before=0, space_after=6):
        p = doc.add_paragraph()
        p.alignment = align
        p.paragraph_format.space_before = Pt(space_before)
        p.paragraph_format.space_after  = Pt(space_after)
        run = p.add_run(text)
        run.font.name = FONT
        run.font.size = Pt(size)
        run.bold = bold
        if color:
            run.font.color.rgb = color

    para(name, bold=True, color=ACCENT, size=14, space_after=2)
    if contact_info:
        for part in contact_info.split(" | "):
            para(part.strip(), size=9, color=GREY, space_after=2)

    obj_label = "Re: Application" if lang == "EN" else "Objet : Candidature"
    para(f"{obj_label} — {poste}", bold=True, color=ACCENT, size=10, space_before=16, space_after=16)

    paragraphs, sig = _parse_paragraphs(lettre_text, name)
    for text in paragraphs:
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        p.paragraph_format.space_after = Pt(8)
        run = p.add_run(text)
        run.font.name = FONT
        run.font.size = Pt(10)

    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(20)
    run = p.add_run(sig)
    run.font.name = FONT
    run.font.size = Pt(10)
    run.bold = True

    doc.save(output_path)


# ===========================================================================
# Notion file upload
# ===========================================================================

def upload_to_notion(
        notion_token: str,
        candidature_id: str,
        file_path: Path,
        file_property: str = "CV",
) -> None:
    """Upload a .docx to the Files property of a Notion candidature page (append mode)."""
    headers = {
        "Authorization": f"Bearer {notion_token}",
        "Notion-Version": NOTION_API_VERSION,
    }
    base    = "https://api.notion.com/v1"
    page_id = candidature_id.replace("-", "")

    print(f"   ☁️  upload {file_path.name} ({file_path.stat().st_size // 1024} KB)")
    r = requests.post(f"{base}/file_uploads",
                      headers={**headers, "Content-Type": "application/json"}, json={})
    r.raise_for_status()
    upload_id = r.json()["id"]

    with open(file_path, "rb") as f:
        r = requests.post(f"{base}/file_uploads/{upload_id}/send",
                          headers=headers,
                          files={"file": (file_path.name, f, MIME_DOCX)})
    r.raise_for_status()

    new_entry = {"type": "file_upload", "name": file_path.name, "file_upload": {"id": upload_id}}
    r = requests.get(f"{base}/pages/{page_id}", headers=headers)
    r.raise_for_status()
    existing   = r.json()["properties"].get(file_property, {}).get("files", [])
    files_list = [f for f in existing if f.get("name") != file_path.name] + [new_entry]

    r = requests.patch(
        f"{base}/pages/{page_id}",
        headers={**headers, "Content-Type": "application/json"},
        json={"properties": {
            file_property:    {"files": files_list},
            "Lettre générée": {"checkbox": True},
        }},
    )
    r.raise_for_status()
    print("   📎 attaché à Notion")


def _safe_filename(s: str) -> str:
    return "".join(c if c.isalnum() else "_" for c in s)


# ===========================================================================
# Public API
# ===========================================================================

def generate_lettre(
        notion_token: str,
        candidature_id: str,
        output_dir: str = "output",
        upload: bool = True,
) -> list[Path]:
    """Generate FR and/or EN cover letter .docx files from a Notion candidature page."""
    notion = Client(auth=notion_token)
    candidature_id = normalize_notion_id(candidature_id)

    print(f"📥 Candidature {candidature_id[:8]}…")
    cand = fetch_candidature(notion, candidature_id)
    print(f"   → {cand['entreprise']} | {cand['poste']}")

    texts = [("FR", cand["lettre_fr"]), ("EN", cand["lettre_en"])]
    if not any(t for _, t in texts):
        raise SystemExit("❌ Pas de lettre de motivation (FR ni EN) dans cette candidature.")

    print("📥 Profil…")
    profil = fetch_profil(notion)

    contact_parts = [p for p in [cand["localisation"], profil.get("email"), profil.get("tel")] if p]
    contact_info  = " | ".join(contact_parts)

    middle = f"{_safe_filename(cand['entreprise'])}_{_safe_filename(cand['poste'])}"
    if len(middle) > 72:
        middle = middle[:72].rstrip("_")

    Path(output_dir).mkdir(parents=True, exist_ok=True)
    generated: list[Path] = []

    for lang, text in texts:
        if not text:
            print(f"⏭️  Lettre {lang} — vide, skip")
            continue
        output_path = Path(output_dir) / f"Lettre_PierreLouis_{middle}_{lang}.docx"
        print(f"📝 Génération {lang} → {output_path}")
        build_lettre_docx(
            name=profil["name"], contact_info=contact_info,
            entreprise=cand["entreprise"], poste=cand["poste"],
            lettre_text=text, output_path=str(output_path), lang=lang,
        )
        if upload:
            upload_to_notion(notion_token, candidature_id, output_path)
        generated.append(output_path)

    print(f"✅ {'  '.join(str(p.name) for p in generated)}")
    return generated
