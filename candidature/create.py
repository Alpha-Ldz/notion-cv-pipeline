"""`candidature create` — create or update a Candidature Notion page from CLI args.

Optimized for machine consumption:
- All human-readable progress goes to stderr.
- A single JSON object is printed to stdout as the *last* thing (nothing after).

The command:
- Resolves skills via `relations.resolve_skills` (mandatory AI skills auto-appended).
- Attaches all experiences via `relations.all_experience_ids` (CV script filters by lang).
- Dedups on (Entreprise title, Poste rich_text), case-insensitive/whitespace-trimmed.
- On dedup match without `--force-new`: PATCH properties on the existing page.
- On dedup match with `--force-new`: create a new page anyway; report ignored dupes.
- On no match: create a new page.
- Then (unless `--no-run`) generates CV (FR+EN) + lettre for the page.

Default for children on update: do NOT touch existing children — only patch properties.
Rationale: safer default, preserves any hand-edits the user made in Notion. To force a
replace, pass `--replace-analysis` (which will append fresh analysis blocks).
"""

from __future__ import annotations

import argparse
import datetime as _dt
import json
import sys
import traceback
from typing import Any

from notion_client import Client

from .cv import DB_CANDIDATURES, DS_CANDIDATURES, generate_cv_from_candidature
from .lettre import generate_lettre
from .notion import query_database
from .relations import all_experience_ids, resolve_skills


# ---------------------------------------------------------------------------
# Property builders
# ---------------------------------------------------------------------------


def _title(text: str) -> dict:
    return {"title": [{"type": "text", "text": {"content": text}}]}


def _rich_text(text: str) -> dict:
    return {"rich_text": [{"type": "text", "text": {"content": text}}]}


def _select(name: str) -> dict:
    return {"select": {"name": name}}


def _url(value: str) -> dict:
    return {"url": value}


def _date(iso: str) -> dict:
    return {"date": {"start": iso}}


def _relation(items: list[dict]) -> dict:
    return {"relation": items}


def build_properties(
    *,
    entreprise: str,
    poste: str,
    lang: str,
    location: str,
    priority: str,
    url: str | None,
    lettre_text: str,
    skills_payload: list[dict],
    experiences_payload: list[dict],
    status: str,
    date_iso: str,
) -> dict:
    """Assemble the `properties` block for pages.create / pages.update."""
    props: dict = {
        "Entreprise": _title(entreprise),
        "Poste": _rich_text(poste),
        "Statut": _select(status),
        "Priorité": _select(priority),
        "Localisation CV": _rich_text(location),
        "Langue CV": _select(lang),
        "Lettre de motivation": _rich_text(lettre_text),
        "Expériences sélectionnées": _relation(experiences_payload),
        "Compétences sélectionnées": _relation(skills_payload),
        "Date de candidature": _date(date_iso),
    }
    if url:
        props["URL de l'offre"] = _url(url)
    return props


# ---------------------------------------------------------------------------
# Analysis children blocks
# ---------------------------------------------------------------------------


def _heading_2(content: str) -> dict:
    return {
        "object": "block",
        "type": "heading_2",
        "heading_2": {"rich_text": [{"type": "text", "text": {"content": content}}]},
    }


def _bullet(content: str) -> dict:
    return {
        "object": "block",
        "type": "bulleted_list_item",
        "bulleted_list_item": {
            "rich_text": [{"type": "text", "text": {"content": content}}]
        },
    }


def _paragraph(content: str) -> dict:
    return {
        "object": "block",
        "type": "paragraph",
        "paragraph": {"rich_text": [{"type": "text", "text": {"content": content}}]},
    }


def build_children(analysis: dict[str, Any]) -> list[dict]:
    """Render an analysis dict as a list of Notion child blocks.

    Missing / falsy fields are simply skipped (headings included).
    """
    children: list[dict] = []

    adequation = (analysis.get("adequation") or "").strip()
    points_forts = analysis.get("points_forts") or []
    points_attention = analysis.get("points_attention") or []
    if adequation or points_forts or points_attention:
        children.append(_heading_2("🎯 Analyse du poste"))
        if adequation:
            children.append(_bullet(f"Adéquation : {adequation}"))
        if points_forts:
            children.append(
                _bullet("Points forts : " + " ; ".join(str(x) for x in points_forts))
            )
        if points_attention:
            children.append(
                _bullet(
                    "Points d'attention : "
                    + " ; ".join(str(x) for x in points_attention)
                )
            )

    keywords_ats = (analysis.get("keywords_ats") or "").strip()
    if keywords_ats:
        children.append(_heading_2("🔑 Mots-clés ATS"))
        children.append(_paragraph(keywords_ats))

    stack_context = (analysis.get("stack_context") or "").strip()
    if stack_context:
        children.append(_heading_2("🧭 Stack / contexte"))
        children.append(_paragraph(stack_context))

    message_employeur = (analysis.get("message_employeur") or "").strip()
    if message_employeur:
        children.append(_heading_2("💬 Message à l'employeur"))
        children.append(_paragraph(message_employeur))

    return children


# ---------------------------------------------------------------------------
# Dedup
# ---------------------------------------------------------------------------


def _norm(s: str) -> str:
    return (s or "").strip().casefold()


def _extract_title(page: dict, name: str) -> str:
    p = page.get("properties", {}).get(name, {})
    return "".join(r.get("plain_text", "") for r in p.get("title", []))


def _extract_rich_text(page: dict, name: str) -> str:
    p = page.get("properties", {}).get(name, {})
    return "".join(r.get("plain_text", "") for r in p.get("rich_text", []))


def find_duplicates(notion: Client, entreprise: str, poste: str) -> list[str]:
    """Return page IDs matching (Entreprise title, Poste rich_text) exactly
    after case-insensitive, whitespace-trimmed comparison.

    Fetches the full Candidatures database via `query_database` (which
    handles the 2025 data-sources fallback) and filters in Python. The
    Candidatures DB stays small enough for this to be fast, and it keeps
    us decoupled from server-side filter API differences between the
    legacy `databases.query` and the newer `data_sources.query` endpoints.
    """
    pages = query_database(notion, DB_CANDIDATURES, DS_CANDIDATURES)
    target_entreprise = _norm(entreprise)
    target_poste = _norm(poste)
    matches: list[str] = []
    for page in pages:
        if _norm(_extract_title(page, "Entreprise")) != target_entreprise:
            continue
        if _norm(_extract_rich_text(page, "Poste")) != target_poste:
            continue
        matches.append(page["id"])
    return matches


# ---------------------------------------------------------------------------
# Analysis file loading
# ---------------------------------------------------------------------------


def load_analysis(path: str | None) -> dict:
    if not path:
        return {}
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict):
        raise ValueError(f"analysis-file must contain a JSON object, got {type(data).__name__}")
    return data


def read_lettre(args: argparse.Namespace) -> str:
    if args.lettre_file:
        with open(args.lettre_file, encoding="utf-8") as f:
            return f.read()
    # lettre_stdin
    return sys.stdin.read()


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="candidature create",
        description="Create (or update) a Candidature Notion page and run CV+lettre generation.",
    )
    p.add_argument("--entreprise", required=True)
    p.add_argument("--poste", required=True)
    p.add_argument("--lang", required=True, choices=["FR", "EN"])
    p.add_argument("--location", required=True)
    p.add_argument("--priority", required=True, choices=["Haute", "Moyenne", "Basse"])
    p.add_argument("--url", default=None)

    group = p.add_mutually_exclusive_group(required=True)
    group.add_argument("--lettre-file")
    group.add_argument("--lettre-stdin", action="store_true")

    p.add_argument("--skills", default="")
    p.add_argument("--analysis-file", default=None)
    p.add_argument("--status", default="À postuler")
    p.add_argument("--date", default=None)
    p.add_argument("--force-new", action="store_true")
    p.add_argument("--no-run", action="store_true")
    p.add_argument("--replace-analysis", action="store_true",
                   help="On update, append fresh analysis blocks. Default: leave children untouched.")
    p.add_argument("--output-dir", default="output")
    return p


def _parse_skills(raw: str) -> list[str]:
    return [s.strip() for s in raw.split(",") if s.strip()]


def _today_iso() -> str:
    return _dt.date.today().isoformat()


def _log(msg: str) -> None:
    print(msg, file=sys.stderr)


def _run_generation(
    notion_token: str,
    page_id: str,
    output_dir: str,
) -> dict:
    """Run CV + lettre generation. Returns the `generation` dict for output."""
    result: dict = {
        "ran": True,
        "cv_files": [],
        "lettre_files": [],
        "error": None,
    }
    try:
        cv_paths = generate_cv_from_candidature(notion_token, page_id, output_dir, upload=True)
        result["cv_files"] = [str(p) for p in cv_paths]
    except Exception as e:  # noqa: BLE001
        result["error"] = f"cv: {e}"
        traceback.print_exc(file=sys.stderr, limit=2)
        return result

    try:
        lettre_paths = generate_lettre(notion_token, page_id, output_dir, upload=True)
        result["lettre_files"] = [str(p) for p in lettre_paths]
    except SystemExit as e:
        result["error"] = f"lettre: {e}"
    except Exception as e:  # noqa: BLE001
        result["error"] = f"lettre: {e}"
        traceback.print_exc(file=sys.stderr, limit=2)

    return result


def main(argv: list[str] | None = None, *, notion_token: str | None = None) -> int:
    """Entry point for `candidature create`.

    `notion_token` may be injected for tests; production reads NOTION_TOKEN.
    """
    args = _build_parser().parse_args(argv)

    if notion_token is None:
        import os
        notion_token = os.environ.get("NOTION_TOKEN")
    if not notion_token:
        _log("❌ NOTION_TOKEN is not set.")
        # Still emit a structured error object so callers can parse.
        print(json.dumps({"error": "NOTION_TOKEN not set"}))
        return 1

    # --- Skills
    skill_names = _parse_skills(args.skills)
    skills_payload, skills_unknown = resolve_skills(skill_names, include_mandatory=True)

    # --- Experiences (always all 8; CV script filters by lang)
    experiences_payload = all_experience_ids()

    # --- Lettre text
    lettre_text = read_lettre(args)

    # --- Analysis + children
    analysis = load_analysis(args.analysis_file)
    children = build_children(analysis)

    # --- Properties
    date_iso = args.date or _today_iso()
    properties = build_properties(
        entreprise=args.entreprise,
        poste=args.poste,
        lang=args.lang,
        location=args.location,
        priority=args.priority,
        url=args.url,
        lettre_text=lettre_text,
        skills_payload=skills_payload,
        experiences_payload=experiences_payload,
        status=args.status,
        date_iso=date_iso,
    )

    notion = Client(auth=notion_token)

    # --- Dedup
    _log(f"🔍 Recherche de doublons pour {args.entreprise!r} / {args.poste!r}…")
    duplicates = find_duplicates(notion, args.entreprise, args.poste)
    _log(f"   → {len(duplicates)} doublon(s) trouvé(s)")

    action: str
    page_id: str
    duplicates_ignored: list[str] = []

    if duplicates and not args.force_new:
        page_id = duplicates[0]
        _log(f"✏️  Mise à jour de la page existante {page_id}")
        update_kwargs: dict = {"page_id": page_id, "properties": properties}
        notion.pages.update(**update_kwargs)
        if args.replace_analysis and children:
            _log("   → --replace-analysis : ajout des blocs d'analyse")
            notion.blocks.children.append(block_id=page_id, children=children)
        action = "updated"
        page_url = f"https://www.notion.so/{page_id.replace('-', '')}"
    else:
        if duplicates and args.force_new:
            duplicates_ignored = list(duplicates)
            _log(f"⚠️  --force-new : {len(duplicates)} doublon(s) ignoré(s)")
        _log("➕ Création d'une nouvelle page…")
        create_payload: dict = {
            "parent": {"database_id": DB_CANDIDATURES},
            "properties": properties,
        }
        if children:
            create_payload["children"] = children
        created = notion.pages.create(**create_payload)
        page_id = created["id"]
        page_url = created.get("url") or f"https://www.notion.so/{page_id.replace('-', '')}"
        action = "created"
        _log(f"   → page créée : {page_id}")

    # --- Generation
    if args.no_run:
        generation = {
            "ran": False,
            "cv_files": [],
            "lettre_files": [],
            "error": None,
        }
    else:
        _log("🚀 Génération CV + lettre…")
        generation = _run_generation(notion_token, page_id, args.output_dir)

    # --- Structured output
    output = {
        "action": action,
        "page_id": page_id,
        "url": page_url,
        "entreprise": args.entreprise,
        "poste": args.poste,
        "skills_unknown": skills_unknown,
        "duplicates_ignored": duplicates_ignored,
        "generation": generation,
    }
    print(json.dumps(output, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
