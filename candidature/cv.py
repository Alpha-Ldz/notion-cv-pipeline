"""CV generation — fetches a Notion candidature and builds FR + EN .docx files."""

from __future__ import annotations

import os
from datetime import datetime
from pathlib import Path

import requests
from notion_client import Client

from .notion import (
    NOTION_API_VERSION,
    _files_after_upsert,
    normalize_notion_id,
    prop_value,
    query_database,
)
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

# Mapping from Notion profile labels (lowercased) → internal keys.
PROFIL_INFO_LABELS = {
    "nom complet":         "name",
    "nom":                 "name",
    "titre professionnel": "title",
    "email":               "email",
    "téléphone":           "phone",
    "telephone":           "phone",
    "localisation":        "city",
    "ville":               "city",
    "linkedin":            "linkedin",
    "github":              "github",
    "nationalité":         "nationality_fr",
    "nationalite":         "nationality_fr",
    "nationalité fr":      "nationality_fr",
    "nationalite fr":      "nationality_fr",
    "nationalité en":      "nationality_en",
    "nationalite en":      "nationality_en",
}

# Fallback FR→EN translation for common nationality strings. Used only when
# `Nationalité EN` isn't set in the Notion profile.
_FR_TO_EN_NATIONALITY = {
    "nationalité française":  "French nationality",
    "française":              "French",
    "français":               "French",
    "nationalité belge":      "Belgian nationality",
    "belge":                  "Belgian",
    "nationalité suisse":     "Swiss nationality",
    "suisse":                 "Swiss",
    "nationalité canadienne": "Canadian nationality",
    "canadienne":             "Canadian",
    "canadien":               "Canadian",
}

EMPTY_PROFIL = {
    "name": "", "email": "", "phone": "", "city": "",
    "linkedin": "", "github": "",
    "nationality_fr": "", "nationality_en": "",
    "hobbies": {"FR": [], "EN": []},
}


def _clean_url(url: str) -> str:
    """Strip scheme and www. for a compact CV/lettre display."""
    if not url:
        return ""
    return url.replace("https://", "").replace("http://", "").removeprefix("www.").rstrip("/")


def _nationality_for(profil: dict, lang: str) -> str:
    """Return the nationality string for a given language.

    For EN, prefers `nationality_en` when set; otherwise looks up the FR value
    in `_FR_TO_EN_NATIONALITY`. Falls back to empty (nationality dropped from
    the EN contact line) when no translation is available.
    """
    if lang == "EN":
        en = profil.get("nationality_en", "")
        if en:
            return en
        fr = profil.get("nationality_fr", "").strip()
        return _FR_TO_EN_NATIONALITY.get(fr.lower(), "")
    return profil.get("nationality_fr", "")


def build_contact_line(
        profil: dict,
        lang: str = "FR",
        city_override: str | None = None,
) -> str:
    """Assemble the contact line: city | email | phone | linkedin | github | nationality."""
    parts = [
        city_override or profil.get("city", ""),
        profil.get("email", ""),
        profil.get("phone", ""),
        _clean_url(profil.get("linkedin", "")),
        _clean_url(profil.get("github", "")),
        _nationality_for(profil, lang),
    ]
    return " | ".join(p for p in parts if p)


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
    """Read personal info + hobbies from the Mon Profil Notion page.

    Recognized sections (case-insensitive):
      • "Informations personnelles" — one field per block, formatted as ``Label : value``.
        Labels: Nom complet, Titre professionnel, Email, Téléphone, Localisation,
        LinkedIn, Github.
      • "Hobbies FR" / "Hobbies EN" — bulleted lists.

    Returns EMPTY_PROFIL on any error.
    """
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

        info: dict[str, str] = {}
        hobbies: dict[str, list[str]] = {"FR": [], "EN": []}
        section: str | None = None

        for b in blocks:
            btype = b["type"]
            text = "".join(r["plain_text"] for r in b.get(btype, {}).get("rich_text", []))
            if btype in ("heading_1", "heading_2", "heading_3"):
                low = text.lower()
                if "informations personnelles" in low:
                    section = "info"
                elif "hobbies fr" in low:
                    section = "FR"
                elif "hobbies en" in low:
                    section = "EN"
                else:
                    section = None
                continue

            if section == "info" and ":" in text:
                label, value = text.split(":", 1)
                key = PROFIL_INFO_LABELS.get(label.strip().lower())
                if key and value.strip():
                    info[key] = value.strip()
            elif section in ("FR", "EN") and btype == "bulleted_list_item" and text.strip():
                hobbies[section].append(text.strip())

        return {
            "name":            info.get("name", ""),
            "email":           info.get("email", ""),
            "phone":           info.get("phone", ""),
            "city":            info.get("city", ""),
            "linkedin":        info.get("linkedin", ""),
            "github":          info.get("github", ""),
            "nationality_fr":  info.get("nationality_fr", ""),
            "nationality_en":  info.get("nationality_en", ""),
            "hobbies":         hobbies,
        }

    except Exception as e:
        print(f"   ⚠️  fetch_profil: {e} → fallback")
        return dict(EMPTY_PROFIL)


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


_CATEGORY_TRANSLATIONS: dict[str, dict[str, str]] = {
    "EN": {
        "Technique": "Technical",
        "Outils": "Tools",
        "IA & LLM": "AI & LLM",
        "DevOps": "DevOps",
        "Langues": "Languages",
        "Soft Skills": "Soft Skills",
        "Autres": "Other",
    },
    "FR": {},  # identity — keep Notion names as-is
}

# Skill names stored in Notion are French; translate to English for EN CVs.
_SKILL_NAME_TRANSLATIONS: dict[str, str] = {
    "Workflows multi-agents / Agentic AI": "Multi-agent Workflows / Agentic AI",
    "API Claude / Anthropic SDK":          "Claude API / Anthropic SDK",
    "Ollama / LLM local":                  "Ollama / Local LLM",
    "Architecture de systèmes":            "Systems Architecture",
    "Refactorisation / Optimisation":      "Refactoring / Optimisation",
    "Ingéniosité / Innovation":            "Resourcefulness / Innovation",
    "Esprit critique / Challengeant":      "Critical Thinking",
    "Esprit d'équipe":                     "Teamwork",
    "Anglais":                             "English",
    "Français":                            "French",
}


def fetch_competences(notion: Client, filter_ids: list[str] | None = None, lang: str = "FR") -> list[dict]:
    """Return skills grouped by category as bullet strings."""
    pages = query_database(notion, DB_COMPETENCES, DS_COMPETENCES)
    if filter_ids:
        pages = [p for p in pages if p["id"] in filter_ids]

    s = SCHEMA["competence"]
    cat_tr = _CATEGORY_TRANSLATIONS.get(lang, {})
    name_tr = _SKILL_NAME_TRANSLATIONS if lang == "EN" else {}
    by_category: dict[str, list[str]] = {}
    for p in pages:
        props = p["properties"]
        nom       = prop_value(props, s["nom"]) or ""
        categorie = prop_value(props, s["categorie"]) or "Autres"
        label = cat_tr.get(categorie, categorie)
        display_nom = name_tr.get(nom, nom)
        by_category.setdefault(label, []).append(display_nom)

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
        prune_other_lang: bool = False,
) -> None:
    """Upload a .docx to the Files property of a Notion candidature page.

    When ``replace=True``, all existing files on the property are dropped.
    When ``replace=False``, the same-named file is replaced in place; if
    ``prune_other_lang`` is also True and the file name matches
    ``<PREFIX>_<LANG>.<EXT>``, the sibling ``<PREFIX>_<OTHER_LANG>.<EXT>``
    entry is removed as well.
    """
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
        files_list = _files_after_upsert(existing, new_entry, prune_other_lang=prune_other_lang)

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
        cand: dict,
        profil: dict,
        lang: str,
        output_dir: str,
) -> Path | None:
    """Generate a CV for one language. Returns None if no experiences exist in that language.

    Uploading is intentionally handled by the caller so it can control the
    ``prune_other_lang`` flag based on how many languages ended up being
    produced for this candidature.
    """
    print(f"\n🌐 Génération {lang}…")

    contact = build_contact_line(profil, lang=lang, city_override=cand["localisation_cv"] or None)

    experiences = fetch_experiences(notion, filter_ids=cand["experiences_ids"] or None, lang=lang)
    if not experiences:
        print(f"   ⏭️  aucune expérience en {lang}, skip")
        return None
    print(f"   → {len(experiences)} expérience(s)")

    formations  = fetch_formations(notion, lang=lang)
    print(f"   → {len(formations)} formation(s)")
    competences = fetch_competences(notion, filter_ids=cand["competences_ids"] or None, lang=lang)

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

    return output_path


def generate_cv_from_candidature(
        notion_token: str,
        candidature_id: str,
        output_dir: str = "output",
        upload: bool = True,
) -> list[Path]:
    """Generate FR + EN CVs for a given Notion candidature page.

    Returns the list of generated file paths (1 or 2 depending on available translations).
    Upload happens after both languages have been built so we can prune the
    other language's file when only a single language was produced.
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
            notion=notion, cand=cand, profil=profil, lang=lang, output_dir=output_dir,
        )
        if path is not None:
            generated.append(path)

    if upload and generated:
        # Prune the other-language sibling only when exactly one CV was produced
        # this run — otherwise pruning during the loop would delete the sibling
        # we just uploaded.
        prune = len(generated) == 1
        for path in generated:
            upload_to_notion(
                notion_token, candidature_id, path,
                replace=False, prune_other_lang=prune,
            )

    print(f"\n✅ {len(generated)} CV généré(s)")
    return generated
