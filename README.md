# Job Application Autopilot

![Python](https://img.shields.io/badge/python-3.13-blue?logo=python&logoColor=white)
![License](https://img.shields.io/badge/license-MIT-green)
![Notion API](https://img.shields.io/badge/Notion-API%202022--06--28-black?logo=notion)
![Claude AI](https://img.shields.io/badge/Claude-AI-orange?logo=anthropic)
[![CI](https://github.com/Alpha-Ldz/notion-cv-pipeline/actions/workflows/ci.yml/badge.svg)](https://github.com/Alpha-Ldz/notion-cv-pipeline/actions/workflows/ci.yml)

> Paste a job posting URL. Claude analyses the role, writes the cover letter, and triggers the pipeline. A tailored CV + cover letter land in Notion — automatically.

Built to automate my own job search as a Data Engineer / MLOps engineer.

---

## How it actually works

The entry point is not a command — it's a conversation with Claude.

```
You:  "https://company.com/jobs/data-engineer"
         │
         ▼
  Claude Code (SKILL.md)
   ├─ Parses the job posting
   ├─ Scores the fit: High / Medium / Low
   ├─ Maps ATS keywords → your real skills
   ├─ Writes a tailored cover letter (≤ 3 paragraphs, direct tone)
   └─ Creates the Notion page + triggers the pipeline
                  │
                  ▼
      python -m candidature run <page_id>
       ├─ CV FR + EN  (.docx, uploaded to Notion)
       └─ Cover letter (.docx, uploaded to Notion)
```

**Notion is the data layer**: your experiences, skills, and education live in relational databases. Claude selects the relevant subset for each application; the pipeline assembles the document.

---

## The Claude skill

Two skills live in `.claude/skills/`:

| Skill | Trigger | What it does |
|---|---|---|
| `candidature` | Paste a job URL or say "apply to this" | Full pipeline: analyse → write → Notion → generate files |
| `profil` | "Add my experience at X" | Fills the Notion profile databases (experiences, skills, education, hobbies) |

The `candidature` skill drives the full workflow end-to-end. The Python code is the deterministic engine it calls — testable and reusable independently of the AI layer.

---

## Python pipeline

```
candidature/
├── cli.py          # Subcommand dispatch (run / init)
├── cv.py           # Fetches Notion data → builds CV .docx (FR + EN)
├── lettre.py       # Fetches cover letter text → formats as .docx
├── template.py     # Word document layout (A4, Calibri, tab stops)
├── notion.py       # Shared helpers: normalize_notion_id, prop_value, query_database
└── init.py         # Workspace bootstrap: creates all Notion databases
```

```bash
# Generate CV + cover letter for one application
python -m candidature run <notion_page_id_or_url>

# Process all applications with a given status
python -m candidature run --status "À postuler"

# Bootstrap a fresh Notion workspace (first time only)
python -m candidature init --parent <notion_page_id>
```

---

## Notion data model

| Database | Purpose |
|---|---|
| **Candidatures** | One page per application — links experiences, skills, cover letter |
| **Expériences** | Work experience entries, FR + EN version for each role |
| **Compétences** | Skills by category |
| **Formations** | Education entries, FR + EN |

A **Mon Profil** page stores hobbies (FR + EN), read automatically during generation.

---

## Setup

```bash
git clone https://github.com/Alpha-Ldz/notion-cv-pipeline.git
cd notion-cv-pipeline
python -m venv .venv && source .venv/bin/activate
pip install -e .

cp .env.example .env
# Fill in NOTION_TOKEN and your profile fields
export $(grep -v '^#' .env | xargs)

# First time: create all databases in a Notion parent page
python -m candidature init --parent <notion_page_id>
```

---

## Development

```bash
pip install -e ".[dev]"
ruff check .
pytest
```

---

## License

[MIT](LICENSE)
