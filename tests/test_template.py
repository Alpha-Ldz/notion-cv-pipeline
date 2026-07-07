"""Unit tests for candidature.template — CV document generation."""


from candidature.template import build_cv

MINIMAL_CV = {
    "name": "Test User",
    "contact": "Paris | test@example.com | +33 6 00 00 00 00",
    "sections": [
        {
            "title": "Experience",
            "entries": [
                {
                    "kind": "experience",
                    "left": "01/2023 - Present     Engineer",
                    "right": "Paris, France",
                    "subtitle": "Company — description",
                    "bullets": ["Achievement 1", "Achievement 2"],
                }
            ],
        },
        {
            "title": "Skills",
            "entries": [{"kind": "bullets", "items": ["Python", "SQL"]}],
        },
    ],
}


class TestBuildCv:
    def test_creates_file(self, tmp_path):
        output = tmp_path / "cv.docx"
        build_cv(MINIMAL_CV, str(output))
        assert output.exists()
        assert output.stat().st_size > 0

    def test_output_is_docx(self, tmp_path):
        output = tmp_path / "cv.docx"
        build_cv(MINIMAL_CV, str(output))
        # .docx files start with the ZIP magic bytes PK
        with open(output, "rb") as f:
            assert f.read(2) == b"PK"

    def test_empty_sections(self, tmp_path):
        data = {**MINIMAL_CV, "sections": []}
        output = tmp_path / "cv_empty.docx"
        build_cv(data, str(output))
        assert output.exists()

    def test_bullets_only_entry(self, tmp_path):
        data = {
            "name": "Test",
            "contact": "contact",
            "sections": [
                {"title": "Skills", "entries": [{"kind": "bullets", "items": ["A", "B", "C"]}]}
            ],
        }
        output = tmp_path / "cv_bullets.docx"
        build_cv(data, str(output))
        assert output.exists()
