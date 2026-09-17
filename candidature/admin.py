"""`candidature list | clean | delete` — admin subcommands.

All three commands print a single JSON payload on stdout (a list or an object)
and route human-readable progress to stderr, so they can be piped to `jq` or
consumed by other tooling.

Design notes
------------

* ``list`` filters candidatures Python-side (Notion's ``select`` filter would
  work too, but we already page through the DB and post-filtering keeps the
  command trivial and consistent with ``--dupes``).
* ``clean`` reuses :func:`candidature.notion._files_after_upsert` semantics —
  same-language file entries are always kept; only cross-language duplicates
  are pruned. By default only ``Lettre_*`` files are pruned (CVs in both
  languages are intentional); ``--purge-cv-mismatch`` extends pruning to CVs.
* ``delete`` archives the page (the Notion API has no hard delete).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from typing import Any

from notion_client import Client

from .cv import DB_CANDIDATURES, DS_CANDIDATURES
from .notion import normalize_notion_id, prop_value, query_database

# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------

# Same pattern as candidature.notion._LANG_FILE_RE but exposed for admin logic.
_LANG_FILE_RE = re.compile(r"^(.+)_(FR|EN)\.([A-Za-z0-9]+)$")


def _log(msg: str) -> None:
    print(msg, file=sys.stderr)


def _page_url(page_id: str) -> str:
    return f"https://www.notion.so/{page_id.replace('-', '')}"


def _get_notion_token() -> str | None:
    return os.environ.get("NOTION_TOKEN")


def _emit_error(message: str) -> int:
    _log(f"❌ {message}")
    print(json.dumps({"error": message}))
    return 1


# ---------------------------------------------------------------------------
# `candidature list`
# ---------------------------------------------------------------------------


def _page_to_item(page: dict) -> dict:
    props = page["properties"]
    return {
        "page_id": page["id"],
        "url": page.get("url") or _page_url(page["id"]),
        "entreprise": prop_value(props, "Entreprise") or "",
        "poste": prop_value(props, "Poste") or "",
        "statut": prop_value(props, "Statut"),
        "langue_cv": prop_value(props, "Langue CV"),
        "created_at": page.get("created_time"),
    }


def _norm(s: str | None) -> str:
    return (s or "").strip().casefold()


def _group_duplicates(items: list[dict]) -> list[dict]:
    """Group items by (entreprise, poste) and return only groups with >1 page."""
    groups: dict[tuple[str, str], list[dict]] = {}
    for item in items:
        key = (_norm(item.get("entreprise")), _norm(item.get("poste")))
        groups.setdefault(key, []).append(item)

    dupes: list[dict] = []
    for pages in groups.values():
        if len(pages) < 2:
            continue
        dupes.append({
            "entreprise": pages[0]["entreprise"],
            "poste": pages[0]["poste"],
            "pages": pages,
        })
    return dupes


def cmd_list(argv: list[str] | None = None, *, notion_token: str | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="candidature list",
        description="List candidatures as JSON (stdout). Progress goes to stderr.",
    )
    parser.add_argument("--status", default=None, help="Filter by 'Statut' select value.")
    parser.add_argument("--dupes", action="store_true",
                        help="Only emit groups of pages sharing the same (Entreprise, Poste).")
    args = parser.parse_args(argv)

    if notion_token is None:
        notion_token = _get_notion_token()
    if not notion_token:
        return _emit_error("NOTION_TOKEN not set")

    notion = Client(auth=notion_token)
    _log("📥 Chargement des candidatures…")
    pages = query_database(notion, DB_CANDIDATURES, DS_CANDIDATURES)
    _log(f"   → {len(pages)} candidature(s)")

    items = [_page_to_item(p) for p in pages]
    if args.status:
        items = [i for i in items if i["statut"] == args.status]
        _log(f"   → filtre statut = {args.status!r} : {len(items)} restant(s)")

    if args.dupes:
        groups = _group_duplicates(items)
        _log(f"   → {len(groups)} groupe(s) de doublons")
        print(json.dumps(groups, ensure_ascii=False))
    else:
        print(json.dumps(items, ensure_ascii=False))
    return 0


# ---------------------------------------------------------------------------
# `candidature clean`
# ---------------------------------------------------------------------------


def _classify_file(name: str) -> tuple[str | None, str | None]:
    """Return (kind, lang) for a filename matching ``<PREFIX>_<LANG>.<EXT>``.

    ``kind`` is ``"lettre"`` when the prefix (case-insensitive) starts with
    ``lettre``, ``"cv"`` when it starts with ``cv``, otherwise ``None``.
    ``lang`` is ``FR`` or ``EN`` or ``None``.
    """
    m = _LANG_FILE_RE.match(name or "")
    if not m:
        return None, None
    prefix, lang, _ext = m.group(1), m.group(2), m.group(3)
    head = prefix.split("_", 1)[0].casefold()
    if head == "lettre":
        return "lettre", lang
    if head == "cv":
        return "cv", lang
    return None, lang


def _plan_clean(
    files: list[dict],
    target_lang: str,
    *,
    purge_cv_mismatch: bool,
) -> tuple[list[dict], list[str], list[str]]:
    """Return (kept_files, removed_names, kept_names).

    Rules:
      * Lettre files whose language ≠ ``target_lang`` are always removed.
      * CV files are kept by default (both FR + EN CVs are intentional).
        When ``purge_cv_mismatch`` is True, CVs whose language ≠ ``target_lang``
        are removed as well.
      * Any file that doesn't match the ``<PREFIX>_<LANG>.<EXT>`` pattern (or
        isn't a Lettre/CV) is preserved untouched.
    """
    kept_files: list[dict] = []
    removed: list[str] = []
    kept_names: list[str] = []

    for entry in files:
        name = entry.get("name", "")
        kind, lang = _classify_file(name)
        drop = False
        if kind == "lettre" and lang and lang != target_lang:
            drop = True
        elif kind == "cv" and purge_cv_mismatch and lang and lang != target_lang:
            drop = True

        if drop:
            removed.append(name)
        else:
            kept_files.append(entry)
            kept_names.append(name)

    return kept_files, removed, kept_names


def cmd_clean(argv: list[str] | None = None, *, notion_token: str | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="candidature clean",
        description="Prune wrong-language files from a candidature's CV files property.",
    )
    parser.add_argument("page_id", help="Notion page ID (or URL).")
    parser.add_argument("--dry-run", action="store_true",
                        help="Show what would be removed without patching Notion.")
    parser.add_argument("--purge-cv-mismatch", action="store_true",
                        help="Also prune CV files whose language ≠ Langue CV. "
                             "Default: only Lettre files are pruned.")
    args = parser.parse_args(argv)

    if notion_token is None:
        notion_token = _get_notion_token()
    if not notion_token:
        return _emit_error("NOTION_TOKEN not set")

    page_id = normalize_notion_id(args.page_id)
    notion = Client(auth=notion_token)

    _log(f"📥 Chargement de la page {page_id}…")
    page = notion.pages.retrieve(page_id=page_id)
    props = page.get("properties", {})

    target_lang = prop_value(props, "Langue CV") or "FR"
    files = props.get("CV", {}).get("files", []) or []
    _log(f"   → Langue CV = {target_lang} · {len(files)} fichier(s) attaché(s)")

    kept_files, removed, kept_names = _plan_clean(
        files, target_lang, purge_cv_mismatch=args.purge_cv_mismatch,
    )

    if not removed:
        _log("✅ Rien à nettoyer.")
    else:
        for name in removed:
            _log(f"   🗑  supprime {name}")

    if removed and not args.dry_run:
        notion.pages.update(
            page_id=page_id,
            properties={"CV": {"files": kept_files}},
        )
        _log("💾 Notion patché.")
    elif removed:
        _log("💨 DRY-RUN : aucune écriture Notion.")

    output = {
        "page_id": page_id,
        "removed": removed,
        "kept": kept_names,
    }
    print(json.dumps(output, ensure_ascii=False))
    return 0


# ---------------------------------------------------------------------------
# `candidature delete`
# ---------------------------------------------------------------------------


def cmd_delete(argv: list[str] | None = None, *, notion_token: str | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="candidature delete",
        description="Archive a candidature Notion page (Notion has no hard delete).",
    )
    parser.add_argument("page_id", help="Notion page ID (or URL).")
    parser.add_argument("--dry-run", action="store_true",
                        help="Print what would happen without archiving.")
    args = parser.parse_args(argv)

    if notion_token is None:
        notion_token = _get_notion_token()
    if not notion_token:
        return _emit_error("NOTION_TOKEN not set")

    page_id = normalize_notion_id(args.page_id)

    output: dict[str, Any] = {"page_id": page_id, "archived": False}

    if args.dry_run:
        _log(f"💨 DRY-RUN : archiverait {page_id}")
    else:
        notion = Client(auth=notion_token)
        _log(f"🗄  Archivage de {page_id}…")
        notion.pages.update(page_id=page_id, archived=True)
        output["archived"] = True
        _log("✅ Page archivée.")

    print(json.dumps(output, ensure_ascii=False))
    return 0
