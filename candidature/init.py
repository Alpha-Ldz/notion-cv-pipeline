"""Initialize a fresh Notion workspace for the job application pipeline.

Creates the four databases (Expériences, Compétences, Formations, Candidatures)
and the Mon Profil page inside a given parent page.

Usage:
    python -m candidature init --parent <parent_page_id>
"""

from __future__ import annotations

import argparse
import os
import sys

import requests

from .notion import NOTION_API_VERSION

BASE_URL = "https://api.notion.com/v1"


# ===========================================================================
# Low-level API helpers
# ===========================================================================

def _headers(token: str) -> dict:
    return {
        "Authorization": f"Bearer {token}",
        "Notion-Version": NOTION_API_VERSION,
        "Content-Type": "application/json",
    }


def _post(token: str, path: str, body: dict) -> dict:
    r = requests.post(f"{BASE_URL}{path}", headers=_headers(token), json=body)
    if not r.ok:
        print(f"❌ API error {r.status_code}: {r.text}", file=sys.stderr)
        r.raise_for_status()
    return r.json()


# ===========================================================================
# Database schemas
# ===========================================================================

def _db_experiences() -> dict:
    return {
        "Poste":                   {"title": {}},
        "Entreprise":              {"rich_text": {}},
        "Lieu":                    {"rich_text": {}},
        "Début":                   {"date": {}},
        "Fin":                     {"date": {}},
        "Description courte":      {"rich_text": {}},
        "Missions et réalisations":{"rich_text": {}},
        "Ordre":                   {"number": {"format": "number"}},
        "Langue":                  {"select": {"options": [
            {"name": "FR", "color": "blue"},
            {"name": "EN", "color": "green"},
        ]}},
    }


def _db_competences() -> dict:
    return {
        "Compétence":              {"title": {}},
        "Catégorie":               {"select": {"options": [
            {"name": "Langages",        "color": "blue"},
            {"name": "Cloud & Infra",   "color": "purple"},
            {"name": "Data Engineering","color": "orange"},
            {"name": "IA & LLM",        "color": "red"},
            {"name": "DevOps",          "color": "gray"},
            {"name": "Autres",          "color": "default"},
        ]}},
        "Niveau":                  {"select": {"options": [
            {"name": "Expert",          "color": "red"},
            {"name": "Avancé",          "color": "orange"},
            {"name": "Intermédiaire",   "color": "yellow"},
            {"name": "Débutant",        "color": "gray"},
        ]}},
        "Années d'expérience":     {"number": {"format": "number"}},
    }


def _db_formations() -> dict:
    return {
        "Formation":               {"title": {}},
        "École/Organisme":         {"rich_text": {}},
        "Lieu":                    {"rich_text": {}},
        "Année":                   {"date": {}},
        "Description":             {"rich_text": {}},
        "Langue":                  {"select": {"options": [
            {"name": "FR", "color": "blue"},
            {"name": "EN", "color": "green"},
        ]}},
    }


def _db_candidatures(exp_db_id: str, comp_db_id: str) -> dict:
    return {
        "Entreprise":                  {"title": {}},
        "Poste":                       {"rich_text": {}},
        "URL de l'offre":              {"url": {}},
        "Statut":                      {"select": {"options": [
            {"name": "À postuler",          "color": "yellow"},
            {"name": "Candidature envoyée", "color": "blue"},
            {"name": "Relance",             "color": "orange"},
            {"name": "Entretien prévu",     "color": "purple"},
            {"name": "Refusé",              "color": "red"},
            {"name": "Accepté",             "color": "green"},
        ]}},
        "Priorité":                    {"select": {"options": [
            {"name": "Haute",   "color": "red"},
            {"name": "Moyenne", "color": "yellow"},
            {"name": "Basse",   "color": "gray"},
        ]}},
        "Localisation CV":             {"rich_text": {}},
        "Langue CV":                   {"select": {"options": [
            {"name": "FR", "color": "blue"},
            {"name": "EN", "color": "green"},
        ]}},
        "Lettre de motivation":        {"rich_text": {}},
        "Lettre EN":                   {"rich_text": {}},
        "Lettre générée":              {"checkbox": {}},
        "CV généré":                   {"checkbox": {}},
        "CV":                          {"files": {}},
        "Expériences sélectionnées":   {"relation": {"database_id": exp_db_id, "single_property": {}}},
        "Compétences sélectionnées":   {"relation": {"database_id": comp_db_id, "single_property": {}}},
        "Notes":                       {"rich_text": {}},
        "Contact RH":                  {"rich_text": {}},
        "Date de candidature":         {"date": {}},
    }


# ===========================================================================
# Creation helpers
# ===========================================================================

def _create_database(token: str, parent_page_id: str, title: str, properties: dict) -> str:
    """Create a Notion database and return its ID."""
    body = {
        "parent":     {"type": "page_id", "page_id": parent_page_id},
        "title":      [{"type": "text", "text": {"content": title}}],
        "properties": properties,
    }
    data = _post(token, "/databases", body)
    db_id = data["id"].replace("-", "")
    print(f"   ✅ {title} → {db_id}")
    return db_id


def _create_profil_page(token: str, parent_page_id: str) -> str:
    """Create the Mon Profil page with Informations personnelles + Hobbies FR / EN sections."""
    def _para(text: str) -> dict:
        return {"object": "block", "type": "paragraph",
                "paragraph": {"rich_text": [{"type": "text", "text": {"content": text}}]}}

    def _bullet(text: str) -> dict:
        return {"object": "block", "type": "bulleted_list_item",
                "bulleted_list_item": {"rich_text": [{"type": "text", "text": {"content": text}}]}}

    def _h2(text: str) -> dict:
        return {"object": "block", "type": "heading_2",
                "heading_2": {"rich_text": [{"type": "text", "text": {"content": text}}]}}

    body = {
        "parent": {"type": "page_id", "page_id": parent_page_id},
        "properties": {
            "title": {"title": [{"text": {"content": "Mon Profil"}}]},
        },
        "children": [
            _h2("Informations personnelles"),
            _para("Nom complet : Ton Nom"),
            _para("Titre professionnel : Ton titre"),
            _para("Email : toi@exemple.com"),
            _para("Téléphone : 06 00 00 00 00"),
            _para("Localisation : Ville"),
            _para("LinkedIn : https://www.linkedin.com/in/ton-profil/"),
            _para("Github : https://github.com/ton-user"),
            _para("Nationalité : Nationalité française"),
            _h2("Hobbies FR"),
            _bullet("Ton hobby 1"),
            _bullet("Ton hobby 2"),
            _h2("Hobbies EN"),
            _bullet("Your hobby 1"),
            _bullet("Your hobby 2"),
        ],
    }
    data = _post(token, "/pages", body)
    page_id = data["id"].replace("-", "")
    print(f"   ✅ Mon Profil → {page_id}")
    return page_id


# ===========================================================================
# Main init function
# ===========================================================================

def init_workspace(token: str, parent_page_id: str) -> dict:
    """Create all databases and Mon Profil page. Returns a dict of all IDs."""
    print("\n📦 Création des bases Notion…\n")

    exp_id  = _create_database(token, parent_page_id, "Expériences",  _db_experiences())
    comp_id = _create_database(token, parent_page_id, "Compétences",  _db_competences())
    form_id = _create_database(token, parent_page_id, "Formations",   _db_formations())
    cand_id = _create_database(token, parent_page_id, "Candidatures", _db_candidatures(exp_id, comp_id))

    print()
    profil_id = _create_profil_page(token, parent_page_id)

    ids = {
        "DB_CANDIDATURES": cand_id,
        "DB_EXPERIENCES":  exp_id,
        "DB_COMPETENCES":  comp_id,
        "DB_FORMATIONS":   form_id,
        "PAGE_PROFIL":     profil_id,
    }

    print("\n" + "=" * 60)
    print("📋 Ajoute ces IDs dans ton .env :\n")
    for key, val in ids.items():
        print(f"NOTION_{key}={val}")
    print("=" * 60)

    # Propose d'écrire dans .env automatiquement
    env_path = ".env"
    if os.path.exists(env_path):
        print(f"\nMise à jour de {env_path}…")
        with open(env_path) as f:
            content = f.read()
        for key, val in ids.items():
            env_key = f"NOTION_{key}"
            if env_key in content:
                # Remplace la ligne existante
                lines = content.splitlines()
                content = "\n".join(
                    f"{env_key}={val}" if line.startswith(f"{env_key}=") else line
                    for line in lines
                ) + "\n"
            else:
                content += f"\n{env_key}={val}\n"
        with open(env_path, "w") as f:
            f.write(content)
        print(f"✅ {env_path} mis à jour.")

    return ids


# ===========================================================================
# CLI
# ===========================================================================

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="candidature init",
        description="Create the Notion workspace databases for the job application pipeline.",
    )
    parser.add_argument(
        "--parent", required=True,
        help="Notion page ID or URL where the databases will be created",
    )
    args = parser.parse_args(argv)

    token = os.environ.get("NOTION_TOKEN")
    if not token:
        print("❌ NOTION_TOKEN is not set.\n   export NOTION_TOKEN=ntn_xxx", file=sys.stderr)
        return 1

    from .notion import normalize_notion_id
    try:
        parent_id = normalize_notion_id(args.parent)
    except ValueError as e:
        print(f"❌ {e}", file=sys.stderr)
        return 1

    try:
        init_workspace(token, parent_id)
    except Exception as e:
        print(f"❌ {e}", file=sys.stderr)
        return 1

    return 0
