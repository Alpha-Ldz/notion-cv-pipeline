"""Tests for the cover letter language logic and the shared upload helper."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from candidature.lettre import fetch_candidature, generate_lettre
from candidature.notion import _files_after_upsert

# ===========================================================================
# _files_after_upsert
# ===========================================================================


class TestFilesAfterUpsert:
    def test_replaces_same_name(self):
        existing = [
            {"name": "Lettre_X_FR.docx", "type": "file", "file": {"url": "old"}},
        ]
        new = {"name": "Lettre_X_FR.docx", "type": "file_upload", "file_upload": {"id": "u1"}}
        out = _files_after_upsert(existing, new)
        assert out == [new]

    def test_lang_switch_prunes_other_lang(self):
        """Uploading Lettre_X_EN.docx removes Lettre_X_FR.docx."""
        existing = [
            {"name": "Lettre_X_FR.docx", "type": "file", "file": {"url": "old-fr"}},
            {"name": "Lettre_X_EN.docx", "type": "file", "file": {"url": "old-en"}},
        ]
        new = {"name": "Lettre_X_EN.docx", "type": "file_upload", "file_upload": {"id": "u2"}}
        out = _files_after_upsert(existing, new)
        assert len(out) == 1
        assert out[0]["name"] == "Lettre_X_EN.docx"
        assert out[0]["file_upload"] == {"id": "u2"}

    def test_lang_switch_fr_prunes_en(self):
        existing = [
            {"name": "Lettre_X_EN.docx", "type": "file", "file": {"url": "old"}},
        ]
        new = {"name": "Lettre_X_FR.docx", "type": "file_upload", "file_upload": {"id": "u3"}}
        out = _files_after_upsert(existing, new)
        assert [f["name"] for f in out] == ["Lettre_X_FR.docx"]

    def test_unrelated_file_preserved(self):
        """A file with a different prefix (e.g. CV_X_FR.docx) is kept."""
        existing = [
            {"name": "CV_X_FR.docx", "type": "file", "file": {"url": "cv"}},
            {"name": "Lettre_X_FR.docx", "type": "file", "file": {"url": "old-fr"}},
        ]
        new = {"name": "Lettre_X_EN.docx", "type": "file_upload", "file_upload": {"id": "u4"}}
        out = _files_after_upsert(existing, new)
        names = [f["name"] for f in out]
        assert "CV_X_FR.docx" in names
        assert "Lettre_X_EN.docx" in names
        assert "Lettre_X_FR.docx" not in names
        assert len(out) == 2

    def test_prune_disabled(self):
        existing = [
            {"name": "Lettre_X_FR.docx", "type": "file", "file": {"url": "old-fr"}},
        ]
        new = {"name": "Lettre_X_EN.docx", "type": "file_upload", "file_upload": {"id": "u5"}}
        out = _files_after_upsert(existing, new, prune_other_lang=False)
        names = sorted(f["name"] for f in out)
        assert names == ["Lettre_X_EN.docx", "Lettre_X_FR.docx"]

    def test_non_lang_named_file(self):
        """New file whose name doesn't match <PREFIX>_<LANG>.<EXT> — nothing pruned."""
        existing = [
            {"name": "Lettre_X_FR.docx", "type": "file", "file": {"url": "old-fr"}},
        ]
        new = {"name": "random.pdf", "type": "file_upload", "file_upload": {"id": "u6"}}
        out = _files_after_upsert(existing, new)
        names = sorted(f["name"] for f in out)
        assert names == ["Lettre_X_FR.docx", "random.pdf"]

    def test_empty_existing(self):
        new = {"name": "Lettre_X_FR.docx", "type": "file_upload", "file_upload": {"id": "u7"}}
        out = _files_after_upsert([], new)
        assert out == [new]


# ===========================================================================
# fetch_candidature — Langue CV / Lettre de motivation
# ===========================================================================

def _make_page(
        *,
        entreprise: str = "Acme",
        poste: str = "Ingénieur",
        lettre: str = "",
        langue: str | None = "FR",
        localisation: str = "",
) -> dict:
    """Build a fake Notion page.retrieve() payload with just the fields we read."""
    props: dict = {
        "Entreprise": {
            "type": "title",
            "title": [{"plain_text": entreprise}] if entreprise else [],
        },
        "Poste": {
            "type": "rich_text",
            "rich_text": [{"plain_text": poste}] if poste else [],
        },
        "Lettre de motivation": {
            "type": "rich_text",
            "rich_text": [{"plain_text": lettre}] if lettre else [],
        },
        "Localisation CV": {
            "type": "rich_text",
            "rich_text": [{"plain_text": localisation}] if localisation else [],
        },
    }
    if langue is not None:
        props["Langue CV"] = {"type": "select", "select": {"name": langue}}
    else:
        props["Langue CV"] = {"type": "select", "select": None}
    return {"id": "343e3c6f-2d7c-81f4-9002-c3d68dc7eba7", "properties": props}


class TestFetchCandidature:
    def test_reads_langue_cv_and_single_lettre(self):
        notion = MagicMock()
        notion.pages.retrieve.return_value = _make_page(
            entreprise="Acme", poste="Dev", lettre="Bonjour", langue="EN",
        )
        cand = fetch_candidature(notion, "343e3c6f-2d7c-81f4-9002-c3d68dc7eba7")
        assert cand["entreprise"] == "Acme"
        assert cand["poste"] == "Dev"
        assert cand["lettre"] == "Bonjour"
        assert cand["langue_cv"] == "EN"

    def test_defaults_langue_to_fr(self):
        notion = MagicMock()
        notion.pages.retrieve.return_value = _make_page(lettre="Bonjour", langue=None)
        cand = fetch_candidature(notion, "343e3c6f-2d7c-81f4-9002-c3d68dc7eba7")
        assert cand["langue_cv"] == "FR"


# ===========================================================================
# generate_lettre — language selection end-to-end (with build/upload stubbed)
# ===========================================================================

VALID_ID = "343e3c6f-2d7c-81f4-9002-c3d68dc7eba7"


def _fake_profil() -> dict:
    return {
        "name": "Pierre-Louis", "email": "x@y.z", "phone": "+33", "city": "Paris",
        "linkedin": "", "github": "",
        "nationality_fr": "française", "nationality_en": "French",
        "hobbies": {"FR": [], "EN": []},
    }


class TestGenerateLettreLanguage:
    def _run(self, *, langue: str | None, lettre: str, tmp_path):
        notion_client_mock = MagicMock()
        notion_client_mock.pages.retrieve.return_value = _make_page(
            entreprise="Acme", poste="Dev", lettre=lettre, langue=langue,
        )
        with patch("candidature.lettre.Client", return_value=notion_client_mock), \
             patch("candidature.lettre.fetch_profil", return_value=_fake_profil()), \
             patch("candidature.lettre.build_lettre_docx") as build_mock, \
             patch("candidature.lettre.upload_to_notion") as upload_mock:
            paths = generate_lettre(
                notion_token="fake",
                candidature_id=VALID_ID,
                output_dir=str(tmp_path),
                upload=False,
            )
        return paths, build_mock, upload_mock

    def test_en_language(self, tmp_path):
        paths, build_mock, upload_mock = self._run(
            langue="EN", lettre="Dear hiring manager,\nHello.", tmp_path=tmp_path,
        )
        assert len(paths) == 1
        assert paths[0].name.endswith("_EN.docx")
        build_mock.assert_called_once()
        kwargs = build_mock.call_args.kwargs
        assert kwargs["lang"] == "EN"
        upload_mock.assert_not_called()

    def test_fr_default(self, tmp_path):
        paths, build_mock, _ = self._run(
            langue=None, lettre="Madame, Monsieur,\nBonjour.", tmp_path=tmp_path,
        )
        assert len(paths) == 1
        assert paths[0].name.endswith("_FR.docx")
        assert build_mock.call_args.kwargs["lang"] == "FR"

    def test_fr_explicit(self, tmp_path):
        paths, build_mock, _ = self._run(
            langue="FR", lettre="Madame,", tmp_path=tmp_path,
        )
        assert paths[0].name.endswith("_FR.docx")
        assert build_mock.call_args.kwargs["lang"] == "FR"

    def test_empty_letter_raises(self, tmp_path):
        with pytest.raises(SystemExit, match="Pas de lettre de motivation"):
            self._run(langue="FR", lettre="", tmp_path=tmp_path)


# ===========================================================================
# build_lettre_docx label — check FR vs EN header
# ===========================================================================

class TestObjetLabel:
    def test_fr_writes_objet_label(self, tmp_path):
        from docx import Document

        from candidature.lettre import build_lettre_docx
        out = tmp_path / "l.docx"
        build_lettre_docx(
            name="P", contact_info="Paris | x@y.z",
            entreprise="Acme", poste="Dev",
            lettre_text="Madame,\nBonjour.\nCordialement,\nP",
            output_path=str(out), lang="FR",
        )
        doc = Document(str(out))
        texts = [p.text for p in doc.paragraphs]
        assert any("Objet : Candidature" in t for t in texts)
        assert not any("Re: Application" in t for t in texts)

    def test_en_writes_re_label(self, tmp_path):
        from docx import Document

        from candidature.lettre import build_lettre_docx
        out = tmp_path / "l.docx"
        build_lettre_docx(
            name="P", contact_info="Paris | x@y.z",
            entreprise="Acme", poste="Dev",
            lettre_text="Dear team,\nHello.\nBest regards,\nP",
            output_path=str(out), lang="EN",
        )
        doc = Document(str(out))
        texts = [p.text for p in doc.paragraphs]
        assert any("Re: Application" in t for t in texts)
        assert not any("Objet : Candidature" in t for t in texts)
