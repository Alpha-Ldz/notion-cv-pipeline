"""One-shot migration: consolidate ``Lettre EN`` into ``Lettre de motivation``.

Historically the pipeline used two Notion rich_text properties on the
candidatures database — ``Lettre de motivation`` (FR) and ``Lettre EN`` — to
carry the cover-letter body. The refactor drops that duality: the letter body
lives only in ``Lettre de motivation`` and the language is driven by
``Langue CV``.

This module walks the candidatures database and, for each page that still has
content in ``Lettre EN``:

  * If ``Langue CV == "EN"`` **and** ``Lettre de motivation`` is empty, copy
    the ``Lettre EN`` text into ``Lettre de motivation``.
  * Regardless of the copy outcome (as long as we don't collide with existing
    content), clear ``Lettre EN``.
  * If both fields are populated, log a WARN and skip the page — the human
    must reconcile manually to avoid data loss.
  * If ``Langue CV != "EN"`` we do **not** copy — the FR letter is already
    the canonical one — but we still don't touch ``Lettre EN``: leaving FR
    pages alone keeps the migration a no-op for them (idempotent).

The migration only clears the *value* of ``Lettre EN``. Removing the property
from the Notion schema is an admin step left to the user.
"""

from __future__ import annotations

import argparse
import os
import sys

from notion_client import Client

from .cv import DB_CANDIDATURES, DS_CANDIDATURES
from .notion import prop_value, query_database


def _rich_text_payload(text: str) -> list[dict]:
    """Build a minimal rich_text payload for the Notion API."""
    if not text:
        return []
    return [{"type": "text", "text": {"content": text}}]


def _process_page(
        notion: Client,
        page: dict,
        *,
        dry_run: bool,
) -> str:
    """Process one candidature page. Returns a short status label for logging."""
    props = page["properties"]
    page_id = page["id"]

    title = prop_value(props, "Entreprise") or "(sans titre)"
    lettre_en = (prop_value(props, "Lettre EN") or "").strip()
    lettre_fr = (prop_value(props, "Lettre de motivation") or "").strip()
    langue    = prop_value(props, "Langue CV") or "FR"

    if not lettre_en:
        return "skip-empty"

    if langue != "EN":
        # Non-EN pages: don't migrate (the FR letter, if any, is canonical).
        # We also leave Lettre EN untouched so re-running is a no-op.
        print(f"   ⏭️  {title[:40]:40}  Langue={langue}, Lettre EN non vide — laissé tel quel")
        return "skip-non-en"

    if lettre_fr:
        print(
            f"   ⚠️  {title[:40]:40}  WARN Lettre de motivation ET Lettre EN "
            f"toutes deux remplies — arbitrage manuel requis, skip"
        )
        return "skip-conflict"

    action = "DRY-RUN copy" if dry_run else "copy"
    print(f"   ✅ {title[:40]:40}  {action} Lettre EN → Lettre de motivation + clear")

    if dry_run:
        return "migrated-dry"

    notion.pages.update(
        page_id=page_id,
        properties={
            "Lettre de motivation": {"rich_text": _rich_text_payload(lettre_en)},
            "Lettre EN":             {"rich_text": []},
        },
    )
    return "migrated"


def run(notion_token: str, *, dry_run: bool = False) -> dict[str, int]:
    """Execute the migration. Returns a counter dict keyed by status label."""
    notion = Client(auth=notion_token)
    print(f"📥 Chargement des candidatures ({'DRY-RUN' if dry_run else 'écriture activée'})…")
    pages = query_database(notion, DB_CANDIDATURES, DS_CANDIDATURES)
    print(f"   → {len(pages)} candidature(s)")

    counts: dict[str, int] = {}
    for page in pages:
        status = _process_page(notion, page, dry_run=dry_run)
        counts[status] = counts.get(status, 0) + 1

    print("\n📊 Récap migration :")
    for status, n in sorted(counts.items()):
        print(f"   • {status}: {n}")
    return counts


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="candidature migrate-lettre",
        description="Migrate legacy 'Lettre EN' values into 'Lettre de motivation'.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print planned changes without PATCHing Notion.",
    )
    args = parser.parse_args(argv)

    token = os.environ.get("NOTION_TOKEN")
    if not token:
        print("❌ NOTION_TOKEN is not set.\n   export NOTION_TOKEN=ntn_xxx", file=sys.stderr)
        return 1

    run(token, dry_run=args.dry_run)
    return 0


if __name__ == "__main__":
    sys.exit(main())
