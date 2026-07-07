"""CV generation — fetches a Notion candidature and builds FR + EN .docx files."""

from __future__ import annotations

import os
from datetime import datetime
from pathlib import Path

import requests
from notion_client import Client

from .notion import NOTION_API_VERSION, normalize_notion_id, prop_value, query_database
from .template import build_cv

# ===========================================================================
# CONFIGURATION
# ===========================================================================

DB_CANDIDATURES = os.environ.get("NOTION_DB_CANDIDATURES", "e6324116eac342a5aa66d022affc63bd")
DB_EXPERIENCES  = os.environ.get("NOTION_DB_EXPERIENCES",  "c2e4f454f7d64578bf5b8a90ed5089e9")
DB_COMPETENCES  = os.environ.get("NOTION_DB_COMPETENCES",  "1bd22b2fd79047089f1db0f86f9c1f98")
DB_FORMATIONS   = os.environ.get("NOTION_DB_FORMATIONS",   "8d83cdd6c5a946618e0a5c5711092681")
PAGE_PROFIL     = os.environ.get("NOTION_PAGE_PROFIL",     "2cae3c6f2d7c8144a882e034e5bbf2b3")

DS_CANDIDATURES = os.environ.get("NOTION_DS_CANDIDATURES", "cc1a6a605a5c4934a394209215a9e4ab")
DS_EXPERIENCES  = os.environ.get("NOTION_DS_EXPERIENCES",  "48346005bf664ebebd1fe9281626d0b6")
DS_COMPETENCES  = os.environ.get("NOTION_DS_COMPETENCES",  "64a64362726f420a84455d9713f66848")
DS_FORMATIONS   = os.environ.get("NOTION_DS_FORMATIONS",   "78ba31b74b5b443a9b15c693c41e09bb")

SCHEMA = {
    "experience": {
        "poste":        "Poste",
        "entreprise":   "Entreprise",
        "lieu":         "Lieu",
        "date_debut":   "Début",
        "date_fin":     "Fin",
        "sous_titre":   "Description courte",
        "bullets":      "Missions et réalisations",
        "ordre":        "Ordre",
        "langue":       "Langue",
    },
    "formation": {
        "ecole":        "École/Organisme",
        "diplome":      "Formation",
        "lieu":         "Lieu",
        "annee_debut":  "Année",
        "annee_fin":    "Année",
        "description":  "Description",
        "langue":       "Langue",
    },
    "competence": {
        "nom":          "Compétence",
        "categorie":    "Catégorie",
        "niveau":       "Niveau",
        "annees_xp":    "Années d'expérience",
    },
    "candidature": {
        "entreprise":         "Entreprise",
        "poste":              "Poste",
        "url_offre":          "URL de l'offre",
        "experiences_ids":    "Expériences sélectionnées",
        "competences_ids":    "Compétences sélectionnées",
        "localisation_cv":    "Localisation CV",
        "langue_cv":          "Langue CV",
    },
}

I18N = {
    "FR": {
        "section_formation":     "Formation",
        "section_experience":    "Expérience professionnelle",
        "section_competences":   "Compétences techniques & informations complémentaires",
        "section_hobbies":       "Loisirs",
        "present":               "Présent",
    },
    "EN": {
        "section_formation":     "Education",
        "section_experience":    "Professional experience",
        "section_competences":   "Technical skills & additional information",
        "section_hobbies":       "Hobbies",
        "present":               "Present",
    },
}

_CV_NAME           = os.environ.get("CV_NAME",           "Pierre-Louis LANDOUZI")
_CV_EMAIL          = os.environ.get("CV_EMAIL",          "your.email@example.com")
_CV_PHONE          = os.environ.get("CV_PHONE",          "+33 6 00 00 00 00")
_CV_CITY           = os.environ.get("CV_CITY",           "Lille, France")
_CV_NATIONALITY_FR = os.environ.get("CV_NATIONALITY_FR", "Nationalité française")
_CV_NATIONALITY_EN = os.environ.get("CV_NATIONALITY_EN", "French nationality")

PROFIL_FALLBACK = {
    "name": _CV_NAME,
    "contact": {
        "FR": f"{_CV_CITY} | {_CV_EMAIL} | {_CV_PHONE} | {_CV_NATIONALITY_FR}",
        "EN": f"{_CV_CITY} | {_CV_EMAIL} | {_CV_PHONE} | {_CV_NATIONALITY_EN}",
    },
    "hobbies": {
        "FR": [
            "Endurance et plein air : Triathlon (préparation d'un semi), randonnée, musculation",
            "Pilotage tout-terrain : Enduro sur ma KTM",
            "Projets maker : Claviers split custom fabriqués depuis le PCB, impression 3D, homelab Raspberry Pi auto-hébergé, et modification d'une machine à expresso pour le shot parfait.",
            "Hors-écran : Longues balades avec mon chien.",
        ],
        "EN": [
            "Endurance and outdoors : Triathlon (training for a middle-distance race), hiking, strength training",
            "Off-road riding : Enduro on my KTM",
            "Maker projects : Designing custom split keyboards from the PCB up, 3D printing, a self-hosted Raspberry Pi homelab, and modding an espresso machine for the perfect shot.",
            "Off-screen : Long walks with my dog.",
        ],
    },
}


# ===========================================================================
# Helpers
# ===========================================================================

def format_date(iso_date: str | None, lang: str = "FR") -> str:
    """ISO 8601 → MM/YYYY (or 'Présent'/'Present' when None)."""
    if not iso_date:
        return I18N[lang]["present"]
    try:
        return datetime.fromisoformat(iso_date).strftime("%m/%Y")
    except (ValueError, TypeError):
        return str(iso_date)


# ===========================================================================
# Notion fetchers
# ===========================================================================

def fetch_candidature(notion: Client, candidature_id: str) -> dict:
    page = notion.pages.retrieve(page_id=candidature_id)
    props = page["properties"]
    s = SCHEMA["candidature"]
    return {
        "entreprise":      prop_value(props, s["entreprise"]) or "Inconnu",
        "poste":           prop_value(props, s["poste"]) or "Poste",
        "url_offre":       prop_value(props, s["url_offre"]),
        "experiences_ids": prop_value(props, s["experiences_ids"]) or [],
        "competences_ids": prop_value(props, s["competences_ids"]) or [],
        "localisation_cv": prop_value(props, s["localisation_cv"]),
        "langue_cv":       prop_value(props, s["langue_cv"]) or "FR",
    }


def fetch_profil(notion: Client) -> dict:
    """Read hobbies from the Mon Profil Notion page. Falls back to PROFIL_FALLBACK on error."""
    try:
        blocks, cursor = [], None
        while True:
            kwargs = {"block_id": PAGE_PROFIL}
            if cursor:
                kwargs["start_cursor"] = cursor
            resp = notion.blocks.children.list(**kwargs)
            blocks.extend(resp["results"])
            if not resp.get("has_more"):
                break
            cursor = resp["next_cursor"]

        hobbies: dict[str, list[str]] = {"FR": [], "EN": []}
        current_lang: str | None = None
        for b in blocks:
            btype = b["type"]
            text = "".join(r["plain_text"] for r in b.get(btype, {}).get("rich_text", []))
            if btype in ("heading_2", "heading_3"):
                if "Hobbies FR" in text:
                    current_lang = "FR"
                elif "Hobbies EN" in text:
                    current_lang = "EN"
                else:
                    current_lang = None
            elif btype == "bulleted_list_item" and current_lang and text.strip():
                hobbies[current_lang].append(text.strip())

        result = dict(PROFIL_FALLBACK)
        if hobbies["FR"] or hobbies["EN"]:
            result["hobbies"] = hobbies
        return result

    except Exception as e:
        print(f"   ⚠️  fetch_profil: {e} → fallback")
        return PROFIL_FALLBACK


def fetch_experiences(
        notion: Client,
        filter_ids: list[str] | None = None,
        lang: str = "FR",
) -> list[dict]:
    """Fetch experiences filtered by language (FR or EN)."""
    pages = query_database(notion, DB_EXPERIENCES, DS_EXPERIENCES)
    if filter_ids:
        pages = [p for p in pages if p["id"] in filter_ids]

    s = SCHEMA["experience"]
    entries = []
    for p in pages:
        props = p["properties"]
        if (prop_value(props, s["langue"]) or "FR") != lang:
            continue

        poste      = prop_value(props, s["poste"]) or ""
        entreprise = prop_value(props, s["entreprise"]) or ""
        lieu       = prop_value(props, s["lieu"]) or ""
        date_debut_raw = prop_value(props, s["date_debut"]) or ""
        date_fin   = format_date(prop_value(props, s["date_fin"]), lang)
        sous_titre = prop_value(props, s["sous_titre"]) or ""
        bullets_raw = (prop_value(props, s["bullets"]) or "").replace("<br>", "\n")
        bullets = [b.strip().lstrip("•").strip() for b in bullets_raw.split("\n") if b.strip()]

        entries.append({
            "kind":     "experience",
            "left":     f"{format_date(date_debut_raw, lang)} - {date_fin}     {poste}",
            "right":    lieu,
            "subtitle": f"{entreprise} - {sous_titre}" if sous_titre else entreprise,
            "bullets":  bullets,
            "_sort":    date_debut_raw,
        })

    entries.sort(key=lambda e: e["_sort"] or "", reverse=True)
    for e in entries:
        e.pop("_sort", None)
    return entries


def fetch_formations(notion: Client, lang: str = "FR") -> list[dict]:
    pages = query_database(notion, DB_FORMATIONS, DS_FORMATIONS)
    s = SCHEMA["formation"]
    entries = []
    for p in pages:
        props = p["properties"]
        if (prop_value(props, s["langue"]) or "FR") != lang:
            continue

        ecole       = prop_value(props, s["ecole"]) or ""
        lieu        = prop_value(props, s["lieu"]) or ""
        description = prop_value(props, s["description"]) or prop_value(props, s["diplome"]) or ""

        date_obj  = (props.get(s["annee_debut"], {}).get("date") or {})
        start     = (date_obj.get("start") or "")
        end       = (date_obj.get("end") or "")
        date_str  = f"{start[:4]} - {end[:4]}" if end else start[:4]

        entries.append({
            "kind":    "experience",
            "left":    f"{date_str}     {ecole}",
            "right":   lieu,
            "subtitle": description,
            "_sort":   start[:4],
        })

    entries.sort(key=lambda e: e["_sort"], reverse=True)
    for e in entries:
        e.pop("_sort", None)
    return entries


def fetch_competences(notion: Client, filter_ids: list[str] | None = None) -> list[dict]:
    """Return skills grouped by category as bullet strings."""
    pages = query_database(notion, DB_COMPETENCES, DS_COMPETENCES)
    if filter_ids:
        pages = [p for p in pages if p["id"] in filter_ids]

    s = SCHEMA["competence"]
    by_category: dict[str, list[str]] = {}
    for p in pages:
        props = p["properties"]
        nom       = prop_value(props, s["nom"]) or ""
        categorie = prop_value(props, s["categorie"]) or "Autres"
        by_category.setdefault(categorie, []).append(nom)

    bullets = [f"{cat} : {', '.join(items)}" for cat, items in by_category.items()]
    return [{"kind": "bullets", "items": bullets}]


# ===========================================================================
# Notion file upload
# ===========================================================================

def upload_to_notion(
        notion_token: str,
        candidature_id: str,
        file_path: Path,
        file_property: str = "CV",
        cv_generated_property: str = "CV généré",
        replace: bool = True,
) -> None:
    """Upload a .docx to the Files property of a Notion candidature page."""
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
        r = requests.post(
            f"{base}/file_uploads/{upload_id}/send",
            headers=headers,
            files={"file": (file_path.name, f,
                            "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
        )
    r.raise_for_status()

    new_entry = {"type": "file_upload", "name": file_path.name, "file_upload": {"id": upload_id}}

    if replace:
        files_list = [new_entry]
    else:
        r = requests.get(f"{base}/pages/{page_id}", headers=headers)
        r.raise_for_status()
        existing = r.json()["properties"].get(file_property, {}).get("files", [])
        files_list = [f for f in existing if f.get("name") != file_path.name] + [new_entry]

    r = requests.patch(
        f"{base}/pages/{page_id}",
        headers={**headers, "Content-Type": "application/json"},
        json={"properties": {
            file_property:            {"files": files_list},
            cv_generated_property:    {"checkbox": True},
        }},
    )
    r.raise_for_status()
    print("   📎 attaché à Notion")


def _safe_filename(s: str) -> str:
    return "".join(c if c.isalnum() else "_" for c in s)


# ===========================================================================
# Orchestration
# ===========================================================================

def _build_cv_for_language(
        notion: Client,
        notion_token: str,
        cand: dict,
        profil: dict,
        lang: str,
        output_dir: str,
        upload: bool,
) -> Path | None:
    """Generate a CV for one language. Returns None if no experiences exist in that language."""
    print(f"\n🌐 Génération {lang}…")

    contact = profil["contact"][lang] if isinstance(profil["contact"], dict) else profil["contact"]
    if cand["localisation_cv"]:
        parts = contact.split(" | ", 1)
        contact = f"{cand['localisation_cv']} | {parts[1]}" if len(parts) == 2 else cand["localisation_cv"]

    experiences = fetch_experiences(notion, filter_ids=cand["experiences_ids"] or None, lang=lang)
    if not experiences:
        print(f"   ⏭️  aucune expérience en {lang}, skip")
        return None
    print(f"   → {len(experiences)} expérience(s)")

    formations  = fetch_formations(notion, lang=lang)
    print(f"   → {len(formations)} formation(s)")
    competences = fetch_competences(notion, filter_ids=cand["competences_ids"] or None)

    t = I18N[lang]
    sections = [
        {"title": t["section_formation"],   "entries": formations},
        {"title": t["section_experience"],  "entries": experiences},
        {"title": t["section_competences"], "entries": competences},
    ]
    hobbies_items = profil.get("hobbies", {}).get(lang, [])
    if hobbies_items:
        sections.append({"title": t["section_hobbies"], "entries": [{"kind": "bullets", "items": hobbies_items}]})

    middle = f"{_safe_filename(cand['entreprise'])}_{_safe_filename(cand['poste'])}"
    if len(middle) > 77:
        middle = middle[:77].rstrip("_")

    output_path = Path(output_dir) / f"CV_PierreLouis_{middle}_{lang}.docx"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    print(f"   📝 → {output_path}")

    build_cv({
        "name":     profil["name"],
        "contact":  contact,
        "sections": sections,
    }, str(output_path))

    if upload:
        upload_to_notion(notion_token, cand["_id"], output_path, replace=False)

    return output_path


def generate_cv_from_candidature(
        notion_token: str,
        candidature_id: str,
        output_dir: str = "output",
        upload: bool = True,
) -> list[Path]:
    """Generate FR + EN CVs for a given Notion candidature page.

    Returns the list of generated file paths (1 or 2 depending on available translations).
    """
    notion = Client(auth=notion_token)
    candidature_id = normalize_notion_id(candidature_id)

    print(f"📥 Candidature {candidature_id[:8]}…")
    cand = fetch_candidature(notion, candidature_id)
    cand["_id"] = candidature_id
    print(f"   → {cand['entreprise']} | {cand['poste']}")
    if cand["localisation_cv"]:
        print(f"   → localisation CV : {cand['localisation_cv']}")

    print("📥 Profil…")
    profil = fetch_profil(notion)

    generated: list[Path] = []
    for lang in ("FR", "EN"):
        path = _build_cv_for_language(
            notion=notion, notion_token=notion_token, cand=cand,
            profil=profil, lang=lang, output_dir=output_dir, upload=upload,
        )
        if path is not None:
            generated.append(path)

    print(f"\n✅ {len(generated)} CV généré(s)")
    return generated
