"""Static registry of Notion page IDs for Experiences and Skills.

This module is the single source of truth for the stable Notion relation
IDs used when building a Candidature page. Update the constants below when
pages are added/removed in Notion (Experiences, Compétences).

Stdlib-only by design: this module must be safely importable from any
context (including tests) without the `notion-client` dependency.
"""

from __future__ import annotations

from typing import Iterable


# ---------------------------------------------------------------------------
# Experiences
# ---------------------------------------------------------------------------
# Notion DB: c2e4f454-f7d6-4578-bf5b-8a90ed5089e9
# Always include all 8 in "Expériences sélectionnées"; the CV script filters
# by language downstream.

EXPERIENCES: dict[str, dict] = {
    "Python Private Tutor": {
        "id": "344e3c6f-2d7c-815a-b050-ca3ee1a49bab",
        "name": "Python Private Tutor",
        "lang": "EN",
    },
    "Full Stack Developer - Intern": {
        "id": "344e3c6f-2d7c-8176-b999-fd37221cfab0",
        "name": "Full Stack Developer - Intern",
        "lang": "EN",
    },
    "Data Scientist - Intern": {
        "id": "344e3c6f-2d7c-8180-bd14-fe5c6385ea1b",
        "name": "Data Scientist - Intern",
        "lang": "EN",
    },
    "Data Engineer": {
        "id": "344e3c6f-2d7c-818f-953e-e2bb7059e0a4",
        "name": "Data Engineer",
        "lang": "EN",
    },
    "Full Stack Developer - Stagiaire": {
        "id": "2cbe3c6f-2d7c-813b-a112-d688fafb81ef",
        "name": "Full Stack Developer - Stagiaire",
        "lang": "FR",
    },
    "Data Scientist - Stagiaire": {
        "id": "2cbe3c6f-2d7c-8152-8791-f53f3d7c1bd4",
        "name": "Data Scientist - Stagiaire",
        "lang": "FR",
    },
    "Professeur Particulier - Python": {
        "id": "2cbe3c6f-2d7c-81a9-8fe8-ccf5dff4a663",
        "name": "Professeur Particulier - Python",
        "lang": "FR",
    },
    "Data Ingénieur": {
        "id": "2cbe3c6f-2d7c-81cc-a714-e2dcc329bc2f",
        "name": "Data Ingénieur",
        "lang": "FR",
    },
}


# ---------------------------------------------------------------------------
# Skills
# ---------------------------------------------------------------------------
# Notion DB: 1bd22b2f-d790-4708-9f1d-b0f86f9c1f98
# The four IA skills flagged mandatory=True must be attached to every
# candidature.

SKILLS: dict[str, dict] = {
    # IA — mandatory on every candidature
    "Claude Code": {
        "id": "343e3c6f-2d7c-81bd-8848-f54f182b5c0f",
        "category": "IA",
        "mandatory": True,
    },
    "API Claude / Anthropic SDK": {
        "id": "343e3c6f-2d7c-81ce-8152-f91f150af6d1",
        "category": "IA",
        "mandatory": True,
    },
    "Workflows multi-agents / Agentic AI": {
        "id": "343e3c6f-2d7c-8176-86ff-c110fe82214a",
        "category": "IA",
        "mandatory": True,
    },
    "Ollama / LLM local": {
        "id": "343e3c6f-2d7c-8110-80a8-f15d701e3a7b",
        "category": "IA",
        "mandatory": True,
    },
    # IA — frameworks ML
    "PyTorch": {
        "id": "3c0e3c6f-2d7c-8150-bf76-c12b5fb94026",
        "category": "IA",
        "mandatory": False,
    },
    "TensorFlow": {
        "id": "3c0e3c6f-2d7c-8109-8c88-e323cbddbc03",
        "category": "IA",
        "mandatory": False,
    },
    "Keras": {
        "id": "3c0e3c6f-2d7c-812f-adb1-eb101fd22ca6",
        "category": "IA",
        "mandatory": False,
    },
    # IA — optional
    "LiteLLM": {
        "id": "343e3c6f-2d7c-8110-b770-e4d7a49f762e",
        "category": "IA",
        "mandatory": False,
    },
    "Prompt engineering": {
        "id": "343e3c6f-2d7c-81fc-81bd-d3fa699941fc",
        "category": "IA",
        "mandatory": False,
    },
    # Data Engineering & Cloud
    "Python": {
        "id": "2cbe3c6f-2d7c-8191-9371-ea6a56764216",
        "category": "Data Engineering & Cloud",
        "mandatory": False,
    },
    "DuckDB": {
        "id": "2cbe3c6f-2d7c-8105-8bfb-f02dbbc83a9a",
        "category": "Data Engineering & Cloud",
        "mandatory": False,
    },
    "Pandas": {
        "id": "2cbe3c6f-2d7c-81f4-81ea-e2b1271fdd13",
        "category": "Data Engineering & Cloud",
        "mandatory": False,
    },
    "DBT": {
        "id": "2cbe3c6f-2d7c-8170-95e2-c57237c24b42",
        "category": "Data Engineering & Cloud",
        "mandatory": False,
    },
    "Airflow": {
        "id": "2cbe3c6f-2d7c-8179-a6e8-fb7b1b48c7b1",
        "category": "Data Engineering & Cloud",
        "mandatory": False,
    },
    "Kafka": {
        "id": "3c0e3c6f-2d7c-8150-8818-c0ba39af6ca0",
        "category": "Data Engineering & Cloud",
        "mandatory": False,
    },
    "MLOps": {
        "id": "3c0e3c6f-2d7c-812c-9311-c9daad66ba1b",
        "category": "Data Engineering & Cloud",
        "mandatory": False,
    },
    "Kestra": {
        "id": "2cbe3c6f-2d7c-81ea-8f89-c16f0a35f9e7",
        "category": "Data Engineering & Cloud",
        "mandatory": False,
    },
    "Power BI": {
        "id": "3c0e3c6f-2d7c-8179-8e86-d9549e215376",
        "category": "Data Engineering & Cloud",
        "mandatory": False,
    },
    "Metabase": {
        "id": "3c0e3c6f-2d7c-818c-a98f-dce9226365bb",
        "category": "Data Engineering & Cloud",
        "mandatory": False,
    },
    "Spark": {
        "id": "2cbe3c6f-2d7c-81c7-a6af-c5efb92b774f",
        "category": "Data Engineering & Cloud",
        "mandatory": False,
    },
    "PostgreSQL": {
        "id": "2cbe3c6f-2d7c-81d5-bde9-c05709f3189c",
        "category": "Data Engineering & Cloud",
        "mandatory": False,
    },
    "AWS": {
        "id": "2cbe3c6f-2d7c-8107-a112-d266a4805d3b",
        "category": "Data Engineering & Cloud",
        "mandatory": False,
    },
    "NumPy": {
        "id": "2cbe3c6f-2d7c-8149-a502-fe6309c5cdc2",
        "category": "Data Engineering & Cloud",
        "mandatory": False,
    },
    # DevOps & Infra
    "Docker": {
        "id": "2cbe3c6f-2d7c-815f-9fd1-ec6f2adce328",
        "category": "DevOps & Infra",
        "mandatory": False,
    },
    "Kubernetes": {
        "id": "2cbe3c6f-2d7c-81cd-8fd9-c68952fb44ec",
        "category": "DevOps & Infra",
        "mandatory": False,
    },
    "Terraform": {
        "id": "2cbe3c6f-2d7c-8125-b650-c7afa3a8dbe5",
        "category": "DevOps & Infra",
        "mandatory": False,
    },
    "Helm": {
        "id": "2cbe3c6f-2d7c-8181-b521-f16c8471deb7",
        "category": "DevOps & Infra",
        "mandatory": False,
    },
    "Bash": {
        "id": "2cbe3c6f-2d7c-8176-8128-d01b3c84e8c4",
        "category": "DevOps & Infra",
        "mandatory": False,
    },
    # Architecture & Conception
    "Architecture de systèmes": {
        "id": "2cbe3c6f-2d7c-81f5-afef-e5816d1b4744",
        "category": "Architecture & Conception",
        "mandatory": False,
    },
    "Refactorisation / Optimisation": {
        "id": "2cbe3c6f-2d7c-813f-b843-d854bc47aded",
        "category": "Architecture & Conception",
        "mandatory": False,
    },
    "Ingéniosité / Innovation": {
        "id": "2cbe3c6f-2d7c-81fc-a170-e84d0f6b21f7",
        "category": "Architecture & Conception",
        "mandatory": False,
    },
    # Langages additionnels
    "Scala": {
        "id": "2cbe3c6f-2d7c-814d-81fe-d7ccdf48423c",
        "category": "Langages additionnels",
        "mandatory": False,
    },
    "Java": {
        "id": "2cbe3c6f-2d7c-81ca-8a04-f41a767c9e1e",
        "category": "Langages additionnels",
        "mandatory": False,
    },
    "Kotlin": {
        "id": "2cbe3c6f-2d7c-81e6-be0c-f8cc6124e96d",
        "category": "Langages additionnels",
        "mandatory": False,
    },
    "C": {
        "id": "2cbe3c6f-2d7c-811a-887f-d0b646dca04c",
        "category": "Langages additionnels",
        "mandatory": False,
    },
    "C++": {
        "id": "2cbe3c6f-2d7c-81fc-94be-f299304b1308",
        "category": "Langages additionnels",
        "mandatory": False,
    },
    # Soft skills & Langues
    "Esprit critique / Challengeant": {
        "id": "2cbe3c6f-2d7c-810c-aba2-dcefeac030f6",
        "category": "Soft skills & Langues",
        "mandatory": False,
    },
    "Esprit d'équipe": {
        "id": "2cbe3c6f-2d7c-81d1-98ef-f98366e960aa",
        "category": "Soft skills & Langues",
        "mandatory": False,
    },
    "Anglais": {
        "id": "2cbe3c6f-2d7c-8123-8a0a-d03a41103370",
        "category": "Soft skills & Langues",
        "mandatory": False,
    },
    "Français": {
        "id": "2cbe3c6f-2d7c-8147-97d4-f58c4c200511",
        "category": "Soft skills & Langues",
        "mandatory": False,
    },
}


MANDATORY_AI_SKILL_IDS: list[str] = [
    entry["id"] for entry in SKILLS.values() if entry.get("mandatory")
]


# ---------------------------------------------------------------------------
# Public helpers
# ---------------------------------------------------------------------------


def all_experience_ids() -> list[dict[str, str]]:
    """Return every experience as a Notion relation payload item.

    The result is ready to drop into a `{"relation": [...]}` property. The
    CV generation script filters by language downstream, so we always
    include all 8 experiences here.
    """
    return [{"id": entry["id"]} for entry in EXPERIENCES.values()]


def _canonical(name: str) -> str:
    return name.strip().lower()


# Pre-compute a case/whitespace-insensitive lookup table once at import
# time so repeated resolution stays cheap.
_SKILL_LOOKUP: dict[str, str] = {
    _canonical(name): entry["id"] for name, entry in SKILLS.items()
}


def resolve_skills(
    names: Iterable[str],
    include_mandatory: bool = True,
) -> tuple[list[dict[str, str]], list[str]]:
    """Resolve skill names to a Notion relation payload.

    Args:
        names: Iterable of skill names to resolve. Matching is
            case-insensitive and whitespace-normalized.
        include_mandatory: When True (default), always inject the four
            mandatory IA skill IDs into the payload.

    Returns:
        `(payload, unknown)` where:
        - `payload` is a deduped list of `{"id": "..."}` dicts.
        - `unknown` is a list of input names that could not be resolved,
          in the order they were provided.

    Never raises on unknown names — the caller decides how to react.
    """
    seen: set[str] = set()
    payload: list[dict[str, str]] = []
    unknown: list[str] = []

    if include_mandatory:
        for skill_id in MANDATORY_AI_SKILL_IDS:
            if skill_id not in seen:
                seen.add(skill_id)
                payload.append({"id": skill_id})

    for name in names:
        skill_id = _SKILL_LOOKUP.get(_canonical(name))
        if skill_id is None:
            unknown.append(name)
            continue
        if skill_id in seen:
            continue
        seen.add(skill_id)
        payload.append({"id": skill_id})

    return payload, unknown
