"""Tests for `candidature list | clean | delete` admin subcommands."""

from __future__ import annotations

import json
from unittest.mock import MagicMock, patch

from candidature import admin as admin_mod


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


def _make_page(
    page_id: str,
    entreprise: str,
    poste: str,
    statut: str = "À postuler",
    langue: str = "FR",
    created_time: str = "2026-08-01T12:00:00.000Z",
) -> dict:
    return {
        "id": page_id,
        "created_time": created_time,
        "url": f"https://www.notion.so/{page_id.replace('-', '')}",
        "properties": {
            "Entreprise": {"type": "title", "title": [{"plain_text": entreprise}]},
            "Poste": {"type": "rich_text", "rich_text": [{"plain_text": poste}]},
            "Statut": {"type": "select", "select": {"name": statut}},
            "Langue CV": {"type": "select", "select": {"name": langue}},
        },
    }


def _patched_run_list(argv, pages, capsys):
    def fake_query(_notion, _db, _ds=None):
        return pages

    notion = MagicMock()
    with patch("candidature.admin.Client", return_value=notion), \
         patch("candidature.admin.query_database", side_effect=fake_query):
        rc = admin_mod.cmd_list(argv, notion_token="fake-token")
    captured = capsys.readouterr()
    return rc, captured, notion


# ---------------------------------------------------------------------------
# `list`
# ---------------------------------------------------------------------------


class TestList:
    def test_all_pages_as_json_array(self, capsys):
        pages = [
            _make_page("id-1", "Acme", "DE", statut="À postuler"),
            _make_page("id-2", "Beta", "ML Eng", statut="Candidature envoyée"),
            _make_page("id-3", "Ceta", "Data Eng", statut="Refusé"),
        ]
        rc, captured, _ = _patched_run_list([], pages, capsys)
        assert rc == 0

        out = json.loads(captured.out)
        assert isinstance(out, list)
        assert len(out) == 3
        # sanity on item shape
        assert set(out[0].keys()) >= {
            "page_id", "url", "entreprise", "poste", "statut", "langue_cv", "created_at",
        }
        entreprises = {i["entreprise"] for i in out}
        assert entreprises == {"Acme", "Beta", "Ceta"}

    def test_filter_by_status(self, capsys):
        pages = [
            _make_page("id-1", "Acme", "DE", statut="À postuler"),
            _make_page("id-2", "Beta", "ML Eng", statut="Candidature envoyée"),
            _make_page("id-3", "Ceta", "Data Eng", statut="À postuler"),
        ]
        rc, captured, _ = _patched_run_list(["--status", "À postuler"], pages, capsys)
        assert rc == 0
        out = json.loads(captured.out)
        assert len(out) == 2
        assert {i["entreprise"] for i in out} == {"Acme", "Ceta"}
        assert all(i["statut"] == "À postuler" for i in out)

    def test_dupes_only(self, capsys):
        pages = [
            _make_page("id-1", "Acme", "DE"),
            _make_page("id-2", "Acme", "DE"),   # duplicate of id-1
            _make_page("id-3", "Beta", "ML Eng"),
        ]
        rc, captured, _ = _patched_run_list(["--dupes"], pages, capsys)
        assert rc == 0

        out = json.loads(captured.out)
        assert isinstance(out, list)
        assert len(out) == 1
        group = out[0]
        assert group["entreprise"] == "Acme"
        assert group["poste"] == "DE"
        assert len(group["pages"]) == 2
        assert {p["page_id"] for p in group["pages"]} == {"id-1", "id-2"}


# ---------------------------------------------------------------------------
# `clean`
# ---------------------------------------------------------------------------


def _clean_page(page_id: str, langue: str, files: list[dict]) -> dict:
    return {
        "id": page_id,
        "properties": {
            "Langue CV": {"type": "select", "select": {"name": langue}},
            "CV": {"type": "files", "files": files},
        },
    }


def _file_entry(name: str) -> dict:
    return {"name": name, "type": "file", "file": {"url": f"https://x/{name}"}}


def _run_clean(argv, page, capsys):
    notion = MagicMock()
    notion.pages.retrieve.return_value = page
    notion.pages.update.return_value = {}
    with patch("candidature.admin.Client", return_value=notion):
        rc = admin_mod.cmd_clean(argv, notion_token="fake-token")
    captured = capsys.readouterr()
    return rc, captured, notion


class TestClean:
    _PAGE_ID = "12345678-1234-1234-1234-123456789abc"

    def _sample_page(self):
        return _clean_page(
            self._PAGE_ID,
            "EN",
            [
                _file_entry("Lettre_X_FR.docx"),
                _file_entry("Lettre_X_EN.docx"),
                _file_entry("CV_X_FR.docx"),
                _file_entry("CV_X_EN.docx"),
            ],
        )

    def test_default_removes_only_wrong_lang_lettre(self, capsys):
        page = self._sample_page()
        rc, captured, notion = _run_clean([self._PAGE_ID], page, capsys)
        assert rc == 0

        out = json.loads(captured.out)
        assert out["removed"] == ["Lettre_X_FR.docx"]
        assert set(out["kept"]) == {
            "Lettre_X_EN.docx", "CV_X_FR.docx", "CV_X_EN.docx",
        }

        # pages.update called with the pruned list
        assert notion.pages.update.call_count == 1
        patch_kwargs = notion.pages.update.call_args.kwargs
        kept_names = {f["name"] for f in patch_kwargs["properties"]["CV"]["files"]}
        assert kept_names == {
            "Lettre_X_EN.docx", "CV_X_FR.docx", "CV_X_EN.docx",
        }

    def test_purge_cv_mismatch_also_removes_cv(self, capsys):
        page = self._sample_page()
        rc, captured, notion = _run_clean(
            [self._PAGE_ID, "--purge-cv-mismatch"], page, capsys,
        )
        assert rc == 0

        out = json.loads(captured.out)
        assert set(out["removed"]) == {"Lettre_X_FR.docx", "CV_X_FR.docx"}
        assert set(out["kept"]) == {"Lettre_X_EN.docx", "CV_X_EN.docx"}

    def test_dry_run_does_not_patch(self, capsys):
        page = self._sample_page()
        rc, captured, notion = _run_clean(
            [self._PAGE_ID, "--dry-run"], page, capsys,
        )
        assert rc == 0
        notion.pages.update.assert_not_called()

        out = json.loads(captured.out)
        # dry-run still reports what would be removed
        assert out["removed"] == ["Lettre_X_FR.docx"]

    def test_nothing_to_clean_is_noop(self, capsys):
        page = _clean_page(
            self._PAGE_ID,
            "EN",
            [_file_entry("Lettre_X_EN.docx"), _file_entry("CV_X_EN.docx")],
        )
        rc, captured, notion = _run_clean([self._PAGE_ID], page, capsys)
        assert rc == 0
        notion.pages.update.assert_not_called()

        out = json.loads(captured.out)
        assert out["removed"] == []
        assert set(out["kept"]) == {"Lettre_X_EN.docx", "CV_X_EN.docx"}


# ---------------------------------------------------------------------------
# `delete`
# ---------------------------------------------------------------------------


class TestDelete:
    _PAGE_ID = "12345678-1234-1234-1234-123456789abc"

    def test_delete_archives_page(self, capsys):
        notion = MagicMock()
        notion.pages.update.return_value = {}
        with patch("candidature.admin.Client", return_value=notion):
            rc = admin_mod.cmd_delete([self._PAGE_ID], notion_token="fake-token")
        captured = capsys.readouterr()
        assert rc == 0

        assert notion.pages.update.call_count == 1
        kw = notion.pages.update.call_args.kwargs
        assert kw["page_id"] == self._PAGE_ID
        assert kw["archived"] is True

        out = json.loads(captured.out)
        assert out["page_id"] == self._PAGE_ID
        assert out["archived"] is True

    def test_dry_run_does_not_archive(self, capsys):
        notion = MagicMock()
        with patch("candidature.admin.Client", return_value=notion):
            rc = admin_mod.cmd_delete(
                [self._PAGE_ID, "--dry-run"], notion_token="fake-token",
            )
        captured = capsys.readouterr()
        assert rc == 0
        notion.pages.update.assert_not_called()

        out = json.loads(captured.out)
        assert out["page_id"] == self._PAGE_ID
        assert out["archived"] is False
