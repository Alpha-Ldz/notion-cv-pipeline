# Job Application Autopilot

![Python](https://img.shields.io/badge/python-3.13-blue?logo=python&logoColor=white)
![License](https://img.shields.io/badge/license-MIT-green)
![Notion API](https://img.shields.io/badge/Notion-API%202022--06--28-black?logo=notion)
![Claude AI](https://img.shields.io/badge/Claude-AI-orange?logo=anthropic)
[![CI](https://github.com/Alpha-Ldz/notion-cv-pipeline/actions/workflows/ci.yml/badge.svg)](https://github.com/Alpha-Ldz/notion-cv-pipeline/actions/workflows/ci.yml)

> Paste a job URL. In seconds, Claude analyses the role, writes a tailored cover letter, and triggers a Python pipeline that generates a bilingual CV + cover letter and uploads everything to Notion — automatically.

A personal production system, not a demo. It has processed real job applications and runs on every new posting I find.

---

## What makes this interesting

This is an end-to-end **agentic AI workflow** — a Claude Code skill acts as the decision layer while a deterministic Python engine handles document generation. The two layers are cleanly separated:

| Layer | Responsibility |
|---|---|
| **Claude skill** (`.claude/skills/`) | Analyse, decide, orchestrate |
| **Python pipeline** (`candidature/`) | Fetch data, build documents, upload |
| **Notion** | Relational data store — single source of truth |

The AI handles the judgement calls (fit scoring, keyword mapping, cover letter tone); Python handles the repeatable logic (document layout, API calls, file uploads). Each layer is independently testable.

---

## Architecture

```mermaid
flowchart TD
    A([Job posting URL]) --> B[Claude Code skill]

    B --> C{Fetch job\nposting}
    C -->|Anti-bot blocked| D[Request text paste]
    C --> E[Parse: role · stack · location · requirements]

    E --> F{Duplicate check\nNotion DB by company}
    F -->|Already exists| G([Skip — link to existing page])
    F -->|New| H[Score fit: High / Medium / Low]

    H --> I[Map ATS keywords → profile skills]
    I --> J[Write cover letter ≤ 3 paragraphs]

    J --> K[Create Notion page\nAll properties + letter + analysis]

    K --> L[python -m candidature run page_id]

    L --> M[Fetch experiences · skills · education\nfrom Notion relational DBs]
    M --> N[Build CV FR .docx]
    M --> O[Build CV EN .docx]
    M --> P[Format cover letter .docx]

    N --> Q[Upload to Notion]
    O --> Q
    P --> Q

    Q --> R([Recap: Notion link · priority · files])
```

---

## Claude skills

Two skills live in `.claude/skills/`:

| Skill | Trigger | What it does |
|---|---|---|
| `candidature` | Paste a job URL | Full pipeline: analyse → write → Notion → generate files |
| `profil` | "Add my experience at X" | Maintains Notion profile databases (experiences, skills, education) |

The `candidature` skill implements the full 7-step workflow above. The Python code is the deterministic engine it calls — independently runnable and testable.

### Key guards

- **Duplicate detection**: before creating anything, the skill queries Notion by company name. Duplicate postings are silently skipped with a link to the existing page.
- **Anti-bot fallback**: if `WebFetch` is blocked, the skill asks for a text paste instead of failing.
- **Graceful degradation**: if no English-language experiences exist in the profile, the EN CV step is skipped without error.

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
| **Expériences** | Work history, FR + EN version per role |
| **Compétences** | Skills by category |
| **Formations** | Education entries, FR + EN |

A **Mon Profil** page stores personal info (name, email, phone, city, LinkedIn, GitHub) and hobbies (FR + EN), read automatically at generation time.

Relations between Candidatures and Expériences/Compétences are resolved at page-creation time by the Claude skill using a cached ID map — no repeated API calls.

---

## Setup

```bash
git clone https://github.com/Alpha-Ldz/notion-cv-pipeline.git
cd notion-cv-pipeline
python -m venv .venv && source .venv/bin/activate
pip install -e .

cp .env.example .env
# Fill in NOTION_TOKEN (personal info lives on the Mon Profil Notion page)
export $(grep -v '^#' .env | xargs)

# First time: create all databases under a Notion parent page
python -m candidature init --parent <notion_page_id>
```

Required environment variables are documented in `.env.example`.

---

## Development

```bash
pip install -e ".[dev]"
ruff check .
pytest
```

CI runs on every push to `main`: lint with `ruff`, tests with `pytest`.

---

## License

[MIT](LICENSE)
