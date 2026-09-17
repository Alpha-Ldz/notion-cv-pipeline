"""Tests for `candidature create` — dedup, update-vs-create, stdout structure."""

from __future__ import annotations

import io
import json
from unittest.mock import MagicMock, patch

import pytest

from candidature import create as create_mod


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_dup_page(page_id: str, entreprise: str, poste: str) -> dict:
    return {
        "id": page_id,
        "properties": {
            "Entreprise": {
                "type": "title",
                "title": [{"plain_text": entreprise}],
            },
            "Poste": {
                "type": "rich_text",
                "rich_text": [{"plain_text": poste}],
            },
        },
    }


def _make_notion_client(query_results: list[dict], created_id: str = "new-page-id") -> MagicMock:
    notion = MagicMock()
    # Configure both endpoints: query_database() prefers data_sources.query when
    # available (Notion 2025+ SDK), falls back to databases.query on older ones.
    response = {"results": query_results, "has_more": False}
    notion.data_sources.query.return_value = response
    notion.databases.query.return_value = response
    notion.pages.create.return_value = {
        "id": created_id,
        "url": f"https://www.notion.so/{created_id.replace('-', '')}",
    }
    notion.pages.update.return_value = {}
    return notion


def _base_argv(lettre_path, **overrides) -> list[str]:
    argv = [
        "--entreprise", "Harmattan AI",
        "--poste", "ML Research Engineer",
        "--lang", "EN",
        "--location", "Lausanne",
        "--priority", "Basse",
        "--lettre-file", str(lettre_path),
        "--skills", "Python,Docker",
        "--no-run",
    ]
    # apply overrides: overrides is dict of {"--flag": value or None for boolean}
    for k, v in overrides.items():
        if v is True:
            argv.append(k)
        elif v is False or v is None:
            continue
        else:
            argv.extend([k, str(v)])
    return argv


def _write_lettre(tmp_path) -> "Path":
    p = tmp_path / "lettre.txt"
    p.write_text("Dear team,\nHello.\nBest regards,\nP", encoding="utf-8")
    return p


def _run(argv, notion, capsys):
    with patch("candidature.create.Client", return_value=notion), \
         patch("candidature.create.generate_cv_from_candidature") as cv_mock, \
         patch("candidature.create.generate_lettre") as lettre_mock:
        rc = create_mod.main(argv, notion_token="fake-token")
    captured = capsys.readouterr()
    return rc, captured, cv_mock, lettre_mock


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


class TestCreate:
    def test_create_when_no_duplicate(self, tmp_path, capsys):
        lettre = _write_lettre(tmp_path)
        notion = _make_notion_client(query_results=[], created_id="abc-123")

        rc, captured, _cv, _lettre = _run(_base_argv(lettre), notion, capsys)
        assert rc == 0

        # pages.create called once with expected properties
        assert notion.pages.create.call_count == 1
        assert notion.pages.update.call_count == 0

        create_call = notion.pages.create.call_args
        payload = create_call.kwargs if create_call.kwargs else create_call.args[0]
        # kwargs form because we do notion.pages.create(**create_payload)
        props = payload["properties"]
        assert props["Entreprise"]["title"][0]["text"]["content"] == "Harmattan AI"
        assert props["Poste"]["rich_text"][0]["text"]["content"] == "ML Research Engineer"
        assert props["Langue CV"]["select"]["name"] == "EN"
        assert props["Priorité"]["select"]["name"] == "Basse"
        assert props["Localisation CV"]["rich_text"][0]["text"]["content"] == "Lausanne"
        assert props["Statut"]["select"]["name"] == "À postuler"

        out = json.loads(captured.out)
        assert out["action"] == "created"
        assert out["page_id"] == "abc-123"
        assert out["duplicates_ignored"] == []

    def test_update_when_duplicate(self, tmp_path, capsys):
        lettre = _write_lettre(tmp_path)
        existing_id = "existing-page-xyz"
        notion = _make_notion_client(query_results=[
            _make_dup_page(existing_id, "Harmattan AI", "ML Research Engineer"),
        ])

        rc, captured, *_ = _run(_base_argv(lettre), notion, capsys)
        assert rc == 0

        assert notion.pages.create.call_count == 0
        assert notion.pages.update.call_count == 1
        assert notion.pages.update.call_args.kwargs["page_id"] == existing_id

        out = json.loads(captured.out)
        assert out["action"] == "updated"
        assert out["page_id"] == existing_id

    def test_force_new_with_duplicate(self, tmp_path, capsys):
        lettre = _write_lettre(tmp_path)
        existing_id = "existing-page-xyz"
        notion = _make_notion_client(
            query_results=[_make_dup_page(existing_id, "Harmattan AI", "ML Research Engineer")],
            created_id="brand-new-id",
        )
        argv = _base_argv(lettre)
        argv.append("--force-new")

        rc, captured, *_ = _run(argv, notion, capsys)
        assert rc == 0

        assert notion.pages.create.call_count == 1
        assert notion.pages.update.call_count == 0

        out = json.loads(captured.out)
        assert out["action"] == "created"
        assert out["page_id"] == "brand-new-id"
        assert existing_id in out["duplicates_ignored"]

    def test_unknown_skills_surface_in_output(self, tmp_path, capsys):
        lettre = _write_lettre(tmp_path)
        notion = _make_notion_client(query_results=[])
        argv = _base_argv(lettre)
        # override --skills
        i = argv.index("--skills")
        argv[i + 1] = "Python,Rust,Zig"

        rc, captured, *_ = _run(argv, notion, capsys)
        assert rc == 0
        out = json.loads(captured.out)
        assert out["skills_unknown"] == ["Rust", "Zig"]

    def test_lettre_stdin(self, tmp_path, capsys):
        notion = _make_notion_client(query_results=[])
        argv = [
            "--entreprise", "Harmattan AI",
            "--poste", "ML Research Engineer",
            "--lang", "EN",
            "--location", "Lausanne",
            "--priority", "Basse",
            "--lettre-stdin",
            "--skills", "Python",
            "--no-run",
        ]
        stdin_content = "This is my letter from stdin.\nBest,\nP"
        with patch("sys.stdin", io.StringIO(stdin_content)):
            with patch("candidature.create.Client", return_value=notion), \
                 patch("candidature.create.generate_cv_from_candidature"), \
                 patch("candidature.create.generate_lettre"):
                rc = create_mod.main(argv, notion_token="fake-token")
        assert rc == 0

        payload = notion.pages.create.call_args.kwargs
        lettre_prop = payload["properties"]["Lettre de motivation"]["rich_text"][0]["text"]["content"]
        assert lettre_prop == stdin_content

    def test_no_run_skips_generation(self, tmp_path, capsys):
        lettre = _write_lettre(tmp_path)
        notion = _make_notion_client(query_results=[])

        rc, captured, cv_mock, lettre_mock = _run(_base_argv(lettre), notion, capsys)
        assert rc == 0
        cv_mock.assert_not_called()
        lettre_mock.assert_not_called()

        out = json.loads(captured.out)
        assert out["generation"]["ran"] is False

    def test_stdout_is_valid_json_and_logs_on_stderr(self, tmp_path, capsys):
        lettre = _write_lettre(tmp_path)
        notion = _make_notion_client(query_results=[], created_id="p-1")

        rc, captured, *_ = _run(_base_argv(lettre), notion, capsys)
        assert rc == 0

        # stdout must be pure JSON (single object, nothing else)
        parsed = json.loads(captured.out)
        assert isinstance(parsed, dict)
        assert set(parsed.keys()) >= {
            "action", "page_id", "url", "entreprise", "poste",
            "skills_unknown", "duplicates_ignored", "generation",
        }

        # human logs on stderr
        assert captured.err.strip() != ""
        # and stderr must NOT be a JSON blob
        with pytest.raises(json.JSONDecodeError):
            json.loads(captured.err)
