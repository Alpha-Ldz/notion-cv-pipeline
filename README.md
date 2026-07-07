# Job Application Autopilot

![Python](https://img.shields.io/badge/python-3.13-blue?logo=python&logoColor=white)
![License](https://img.shields.io/badge/license-MIT-green)
![Notion API](https://img.shields.io/badge/Notion-API%202022--06--28-black?logo=notion)
![Claude AI](https://img.shields.io/badge/Claude-AI-orange?logo=anthropic)
[![CI](https://github.com/Alpha-Ldz/notion-cv-pipeline/actions/workflows/ci.yml/badge.svg)](https://github.com/Alpha-Ldz/notion-cv-pipeline/actions/workflows/ci.yml)

> End-to-end Python pipeline: from a job posting URL to a tailored CV and cover letter — powered by the Notion API and Claude AI.

I built this to automate my own job search as a Data Engineer / MLOps engineer. Claude analyses each posting, writes the cover letter, and creates a structured Notion record. This pipeline then generates polished `.docx` files and attaches them back to Notion — all in one command.

---

## How it works

```
Job posting URL
      │
      ▼
 Claude AI (SKILL.md)
  ├─ Analyses the role (ATS keywords, fit score, stack)
  ├─ Writes cover letter
  └─ Creates Notion page (Candidatures database)
              │
              ▼
   python -m candidature run <page_id>   ◄── single entry point
      ├─ candidature/cv.py     ──► CV FR + EN (.docx)
      └─ candidature/lettre.py ──► Cover letter (.docx)
              │
              ▼
     Uploaded back to Notion page (file_uploads API)
```

**Notion acts as the data layer**: experiences, skills, and education are stored as relational databases. Each application page links to the relevant entries, which the pipeline fetches to build a targeted CV.

---

## Features

- **Bilingual CV generation** — produces FR and EN versions in one run by filtering experience entries by language
- **Relational data model** — experiences and skills are reusable across applications; each CV is a targeted subset
- **One-command pipeline** — `python -m candidature run` orchestrates CV + cover letter, handles pagination, and reports a summary
- **Workspace bootstrap** — `python -m candidature init` creates all four Notion databases from scratch, no manual setup
- **Notion file_uploads API** — generated files are attached directly to the Notion page (idempotent: re-running replaces files by name)
- **Graceful API compatibility** — works with both the classic `databases.query` endpoint and the newer `data_sources.query` (Notion 2025+)

---

## Project structure

```
candidature/
├── __init__.py     # Package marker
├── __main__.py     # python -m candidature entry point
├── cli.py          # Argument parsing + pipeline orchestration
├── cv.py           # Fetches Notion data → builds CV .docx (FR + EN)
├── lettre.py       # Fetches cover letter text → formats as .docx
├── template.py     # Word document layout (A4, styles, tab stops)
├── notion.py       # Shared helpers: normalize_notion_id, prop_value, query_database
└── init.py         # Workspace bootstrap: creates all Notion databases
tests/
├── test_notion.py  # Unit tests for Notion helpers
└── test_template.py
.env.example        # Configuration template
pyproject.toml      # Dependencies + entry point + tooling config
```

---

## Notion data model

| Database | Purpose |
|---|---|
| **Candidatures** | One page per application — links experiences, skills, cover letter text |
| **Expériences** | Work experience entries (FR + EN versions for each role) |
| **Compétences** | Skills grouped by category |
| **Formations** | Education entries (FR + EN) |

A dedicated **Mon Profil** page stores hobbies (FR + EN), read automatically during CV generation.

---

## Setup

### Prerequisites

- Python 3.13+
- A Notion workspace
- A [Notion integration](https://www.notion.so/my-integrations) with read/write access

### Install

```bash
git clone <repo-url>
cd <repo>
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e .
```

### Configure

```bash
cp .env.example .env
# Fill in NOTION_TOKEN and profile fields
export $(grep -v '^#' .env | xargs)
```

### Bootstrap Notion workspace (first time)

```bash
# Creates all 4 databases + Mon Profil page in a parent Notion page
python -m candidature init --parent <your_notion_page_id>
# IDs are written automatically to .env
```

---

## Usage

```bash
# Generate CV + cover letter for one application
python -m candidature run <notion_page_id_or_url>

# Process all applications with a given status
python -m candidature run --status "À postuler"

# Generate locally without uploading to Notion
python -m candidature run <notion_page_id_or_url> --no-upload

# Custom output directory
python -m candidature run <notion_page_id_or_url> --output-dir ~/CVs
```

After `pip install -e .`, the `candidature` command is also available:

```bash
candidature run <notion_page_id_or_url>
```

---

## Tech stack

| Layer | Tool |
|---|---|
| Language | Python 3.13 |
| Notion API | [notion-client](https://github.com/ramnes/notion-sdk-py) 3.0 |
| Document generation | [python-docx](https://python-docx.readthedocs.io/) |
| File upload | Notion file_uploads REST API via `requests` |
| Linting | [Ruff](https://docs.astral.sh/ruff/) |
| Tests | [pytest](https://pytest.org/) |
| AI assistant | [Claude AI](https://claude.ai/code) (job analysis, cover letter writing) |

---

## The Claude AI layer

The Python pipeline handles deterministic document generation. The upstream intelligence comes from a Claude Code skill (`SKILL.md`) that:

1. Fetches and parses the job posting
2. Scores the fit against a candidate profile (High / Medium / Low)
3. Extracts ATS keywords and maps them to real skills
4. Writes a tailored cover letter (≤ 3 paragraphs, direct tone, ATS-optimized)
5. Creates the Notion record and triggers the pipeline

This separation keeps the Python code testable and reusable independently of the AI workflow.

---

## Development

```bash
pip install -e ".[dev]"
ruff check .          # lint
pytest                # tests
```

---

## License

[MIT](LICENSE)
