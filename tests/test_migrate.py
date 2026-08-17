"""Tests for the one-shot Lettre EN → Lettre de motivation migration."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

from candidature.migrate import run


def _page(
        page_id: str,
        *,
        entreprise: str,
        lettre_fr: str,
        lettre_en: str,
        langue: str,
) -> dict:
    return {
        "id": page_id,
        "properties": {
            "Entreprise": {
                "type": "title",
                "title": [{"plain_text": entreprise}] if entreprise else [],
            },
            "Lettre de motivation": {
                "type": "rich_text",
                "rich_text": [{"plain_text": lettre_fr}] if lettre_fr else [],
            },
            "Lettre EN": {
                "type": "rich_text",
                "rich_text": [{"plain_text": lettre_en}] if lettre_en else [],
            },
            "Langue CV": {"type": "select", "select": {"name": langue}},
        },
    }


PAGES = [
    # (a) Langue=EN, Lettre EN filled, FR empty → migrated
    _page("p-a", entreprise="Acme",   lettre_fr="",        lettre_en="Dear team,", langue="EN"),
    # (b) Langue=EN, both filled → conflict, skip
    _page("p-b", entreprise="Beta",   lettre_fr="Bonjour", lettre_en="Dear team,", langue="EN"),
    # (c) Langue=FR, Lettre EN filled → skip (we don't migrate FR pages)
    _page("p-c", entreprise="Gamma",  lettre_fr="",        lettre_en="Dear team,", langue="FR"),
    # extra: fully empty Lettre EN → skip-empty
    _page("p-d", entreprise="Delta",  lettre_fr="",        lettre_en="",           langue="EN"),
]


def _mock_client(pages):
    """Build a MagicMock Client whose query_database returns ``pages``."""
    client = MagicMock()
    # data_sources.query is what query_database prefers when available; the
    # patching in tests targets query_database directly, so this stub is unused
    # but present for defensive coverage.
    client.data_sources.query.return_value = {"results": pages, "has_more": False}
    client.databases.query.return_value = {"results": pages, "has_more": False}
    return client


class TestMigrateRun:
    def test_migrates_a_skips_conflict_and_non_en(self):
        client = _mock_client(PAGES)
        with patch("candidature.migrate.Client", return_value=client), \
             patch("candidature.migrate.query_database", return_value=PAGES):
            counts = run("fake-token", dry_run=False)

        # Exactly page (a) was PATCHed.
        assert client.pages.update.call_count == 1
        call = client.pages.update.call_args
        assert call.kwargs["page_id"] == "p-a"
        props = call.kwargs["properties"]
        assert props["Lettre de motivation"]["rich_text"][0]["text"]["content"] == "Dear team,"
        assert props["Lettre EN"]["rich_text"] == []

        assert counts.get("migrated", 0) == 1
        assert counts.get("skip-conflict", 0) == 1
        assert counts.get("skip-non-en", 0) == 1
        assert counts.get("skip-empty", 0) == 1

    def test_dry_run_does_not_patch(self):
        client = _mock_client(PAGES)
        with patch("candidature.migrate.Client", return_value=client), \
             patch("candidature.migrate.query_database", return_value=PAGES):
            counts = run("fake-token", dry_run=True)

        client.pages.update.assert_not_called()
        # (a) is still counted as would-be-migrated in dry mode.
        assert counts.get("migrated-dry", 0) == 1
        assert counts.get("migrated", 0) == 0

    def test_idempotent_second_run(self):
        """After a real migration, re-running the migration is a no-op on the same input."""
        client = _mock_client(PAGES)
        # Simulate the post-migration state: (a) now has FR populated, EN cleared.
        migrated_pages = [
            _page("p-a", entreprise="Acme",  lettre_fr="Dear team,", lettre_en="", langue="EN"),
            PAGES[1], PAGES[2], PAGES[3],
        ]
        with patch("candidature.migrate.Client", return_value=client), \
             patch("candidature.migrate.query_database", return_value=migrated_pages):
            run("fake-token", dry_run=False)
        # Only the pre-existing conflict page (b) still trips; nothing to migrate.
        assert client.pages.update.call_count == 0
