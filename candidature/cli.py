"""CLI entry point — orchestrates CV + cover letter generation for one or all applications.

Subcommands:
    python -m candidature run <page_id>              # one application
    python -m candidature run --status "À postuler"  # all with status
    python -m candidature run --no-upload <page_id>  # local only
    python -m candidature init --parent <page_id>    # create Notion workspace
    python -m candidature migrate-lettre [--dry-run] # one-shot: merge Lettre EN → Lettre de motivation
    python -m candidature list [--status …] [--dupes] # list candidatures as JSON on stdout
    python -m candidature clean <page_id> [--dry-run] [--purge-cv-mismatch]
    python -m candidature delete <page_id> [--dry-run]

Backward-compatible shorthand (no subcommand = run):
    python -m candidature <page_id>

After `pip install -e .` the `candidature` command is also available:
    candidature run <page_id>
"""

from __future__ import annotations

import argparse
import os
import sys
import traceback

from notion_client import Client

from .cv import DB_CANDIDATURES, generate_cv_from_candidature
from .lettre import generate_lettre
from .notion import query_database

# Known subcommands — anything else is treated as a page_id (backward compat)
_SUBCOMMANDS = {"run", "init", "migrate-lettre", "create", "list", "clean", "delete"}


def list_candidatures(notion: Client, status_filter: str | None = None) -> list[tuple[str, str, str | None]]:
    """Return [(id, entreprise, statut), …] for all candidatures."""
    pages = query_database(notion, DB_CANDIDATURES)
    out = []
    for p in pages:
        props = p["properties"]
        title_runs = props.get("Entreprise", {}).get("title", [])
        title  = "".join(t["plain_text"] for t in title_runs) or "(sans titre)"
        statut_prop = props.get("Statut", {}).get("select")
        statut = statut_prop["name"] if statut_prop else None
        if status_filter and statut != status_filter:
            continue
        out.append((p["id"], title, statut))
    return out


def process_one(
        notion_token: str,
        cand_id: str,
        title: str,
        output_dir: str,
        upload: bool,
) -> tuple[bool, bool, str]:
    """Generate CV + cover letter. Returns (cv_ok, lettre_ok, note)."""
    print(f"\n{'=' * 70}")
    print(f"📋 {title}  ({cand_id[:8]})")
    print("=" * 70)

    cv_ok = False
    try:
        generate_cv_from_candidature(notion_token, cand_id, output_dir, upload)
        cv_ok = True
    except Exception as e:
        print(f"❌ CV : {e}")
        traceback.print_exc(limit=2)

    lettre_ok = False
    note = ""
    try:
        generate_lettre(notion_token, cand_id, output_dir, upload)
        lettre_ok = True
    except SystemExit:
        note = "lettre vide"
        print("⏭️  Lettre skipée — propriété 'Lettre de motivation' vide.")
    except Exception as e:
        note = str(e)
        print(f"❌ Lettre : {e}")
        traceback.print_exc(limit=2)

    return cv_ok, lettre_ok, note


def _cmd_run(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="candidature run",
        description="Generate tailored CV (FR+EN) and cover letter from a Notion application page.",
    )
    parser.add_argument(
        "candidature_id",
        nargs="?",
        help="Notion page ID, URL, or slug. If omitted, processes all candidatures.",
    )
    parser.add_argument("--output-dir", "-o", default="output",
                        help="Output folder (default: ./output)")
    parser.add_argument("--no-upload", action="store_true",
                        help="Generate locally without uploading to Notion")
    parser.add_argument("--status", default=None,
                        help="Filter by Notion status (e.g. 'À postuler'). Ignored when an ID is given.")
    args = parser.parse_args(argv)

    token = os.environ.get("NOTION_TOKEN")
    if not token:
        print("❌ NOTION_TOKEN is not set.\n   export NOTION_TOKEN=ntn_xxx", file=sys.stderr)
        return 1

    upload = not args.no_upload

    if args.candidature_id:
        process_one(token, args.candidature_id, "(candidature ciblée)", args.output_dir, upload)
        return 0

    notion = Client(auth=token)
    candidatures = list_candidatures(notion, status_filter=args.status)
    if not candidatures:
        print("⚠️  Aucune candidature trouvée.")
        return 0

    filtre = f" (statut = {args.status!r})" if args.status else ""
    print(f"📋 {len(candidatures)} candidature(s) à traiter{filtre}")

    results: list[tuple[str, bool, bool, str]] = []
    for cid, title, _statut in candidatures:
        cv_ok, lettre_ok, note = process_one(token, cid, title, args.output_dir, upload)
        results.append((title, cv_ok, lettre_ok, note))

    print(f"\n{'=' * 70}")
    print("📊 RÉCAP")
    print("=" * 70)
    ok_cv     = sum(1 for _, c, _, _ in results if c)
    ok_lettre = sum(1 for _, _, ok, _ in results if ok)
    print(f"CV : {ok_cv}/{len(results)} · Lettre : {ok_lettre}/{len(results)}\n")
    for title, cv_ok, lettre_ok, note in results:
        cv_icon     = "✅" if cv_ok else "❌"
        lettre_icon = "✅" if lettre_ok else ("⏭️ " if note == "lettre vide" else "❌")
        suffix      = f"  ({note})" if note and not lettre_ok else ""
        print(f"  {cv_icon} CV  {lettre_icon} Lettre   {title}{suffix}")

    return 0


def main() -> int:
    # Detect subcommand: "init" or "run". Everything else → backward-compat run.
    argv = sys.argv[1:]
    if argv and argv[0] in _SUBCOMMANDS:
        sub, rest = argv[0], argv[1:]
        if sub == "init":
            from .init import main as init_main
            return init_main(rest)
        if sub == "run":
            return _cmd_run(rest)
        if sub == "migrate-lettre":
            from .migrate import main as migrate_main
            return migrate_main(rest)
        if sub == "create":
            from .create import main as create_main
            return create_main(rest)
        if sub == "list":
            from .admin import cmd_list
            return cmd_list(rest)
        if sub == "clean":
            from .admin import cmd_clean
            return cmd_clean(rest)
        if sub == "delete":
            from .admin import cmd_delete
            return cmd_delete(rest)
    return _cmd_run(argv)


if __name__ == "__main__":
    sys.exit(main())
