"""Shared Notion API helpers."""

from __future__ import annotations

import os
import re

import httpx
from notion_client import Client

NOTION_API_VERSION = "2022-06-28"
_NOTION_BASE = "https://api.notion.com/v1"

# Matches "<PREFIX>_<LANG>.<EXT>" where LANG is FR or EN.
# Groups: 1 = prefix, 2 = lang, 3 = extension.
_LANG_FILE_RE = re.compile(r"^(.+)_(FR|EN)\.([A-Za-z0-9]+)$")


def _files_after_upsert(
        existing: list[dict],
        new_entry: dict,
        *,
        prune_other_lang: bool = True,
) -> list[dict]:
    """Compute the new files list for a Notion Files property.

    Given the current list of file entries and a new entry to insert, return
    an updated list that:
      * removes any existing entry with the same ``name`` as ``new_entry``
        (so re-uploads replace in place), and
      * when ``prune_other_lang`` is True and ``new_entry["name"]`` matches
        the pattern ``<PREFIX>_<LANG>.<EXT>`` (LANG ∈ {FR, EN}), also removes
        entries matching ``<PREFIX>_<OTHER_LANG>.<EXT>``. Files that do not
        share the same prefix+extension are preserved untouched.

    The function is pure — it does not mutate ``existing`` — and Notion-free,
    so it can be unit-tested without hitting the API.
    """
    new_name = new_entry.get("name", "")
    names_to_drop = {new_name}

    if prune_other_lang and new_name:
        m = _LANG_FILE_RE.match(new_name)
        if m:
            prefix, lang, ext = m.group(1), m.group(2), m.group(3)
            other = "EN" if lang == "FR" else "FR"
            names_to_drop.add(f"{prefix}_{other}.{ext}")

    kept = [f for f in existing if f.get("name") not in names_to_drop]
    return kept + [new_entry]


def normalize_notion_id(raw: str) -> str:
    """Parse any Notion URL, UUID (with or without dashes), or slug into a standard UUID.

    Handles:
    - Plain UUIDs with or without dashes
    - Full Notion page URLs
    - Database view URLs with the page ID in the ?p= query param
    """
    raw = raw.strip().rstrip("/").replace("\\", "")

    # Database view URLs: notion.so/<db>?v=<view>&p=<page_id>
    p_match = re.search(r"[?&]p=([0-9a-f-]{32,36})", raw, flags=re.IGNORECASE)
    if p_match:
        raw = p_match.group(1)

    raw = raw.split("?")[0]
    hex_only = re.sub(r"[^0-9a-f]", "", raw, flags=re.IGNORECASE).lower()
    match = re.search(r"([0-9a-f]{32})$", hex_only)
    if not match:
        raise ValueError(f"Unrecognized Notion ID: {raw!r}")
    h = match.group(1)
    return f"{h[:8]}-{h[8:12]}-{h[12:16]}-{h[16:20]}-{h[20:]}"


def prop_value(props: dict, name: str):
    """Extract a typed value from a Notion page properties dict.

    Supports: title, rich_text, select, multi_select, number, checkbox,
    date, url, relation, people. Returns None for unknown or missing properties.
    """
    p = props.get(name)
    if p is None:
        return None
    t = p.get("type")
    if t == "title":
        return "".join(r["plain_text"] for r in p["title"])
    if t == "rich_text":
        return "".join(r["plain_text"] for r in p["rich_text"])
    if t == "select":
        return p["select"]["name"] if p["select"] else None
    if t == "multi_select":
        return [o["name"] for o in p["multi_select"]]
    if t == "number":
        return p["number"]
    if t == "checkbox":
        return p["checkbox"]
    if t == "date":
        return p["date"]["start"] if p["date"] else None
    if t == "url":
        return p["url"]
    if t == "relation":
        return [r["id"] for r in p["relation"]]
    if t == "people":
        return [u.get("name", u["id"]) for u in p["people"]]
    return None


def query_database(notion: Client, db_id: str, ds_id: str | None = None) -> list[dict]:
    """Return all pages from a Notion database, handling pagination automatically.

    Uses httpx directly to call POST /v1/databases/{db_id}/query, bypassing
    the notion-client 3.x wrapper which removed databases.query.
    The ds_id parameter is kept for signature compatibility but unused.
    """
    token = os.environ["NOTION_TOKEN"]
    headers = {
        "Authorization": f"Bearer {token}",
        "Notion-Version": NOTION_API_VERSION,
        "Content-Type": "application/json",
    }
    results: list[dict] = []
    cursor: str | None = None

    with httpx.Client() as client:
        while True:
            body: dict = {}
            if cursor:
                body["start_cursor"] = cursor
            resp = client.post(
                f"{_NOTION_BASE}/databases/{db_id}/query",
                headers=headers,
                json=body,
            )
            resp.raise_for_status()
            data = resp.json()
            results.extend(data["results"])
            if not data.get("has_more"):
                return results
            cursor = data["next_cursor"]
