"""Behavior tests for candidature.relations."""

import re

from candidature.relations import (
    MANDATORY_AI_SKILL_IDS,
    all_experience_ids,
    resolve_skills,
)

UUID_RE = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$"
)


def _ids(payload):
    return [item["id"] for item in payload]


# ---------------------------------------------------------------------------
# all_experience_ids
# ---------------------------------------------------------------------------


class TestAllExperienceIds:
    def test_returns_eight_entries(self):
        assert len(all_experience_ids()) == 8

    def test_every_entry_has_id_key(self):
        payload = all_experience_ids()
        for item in payload:
            assert set(item.keys()) == {"id"}

    def test_every_id_is_valid_uuid(self):
        for item in all_experience_ids():
            assert UUID_RE.match(item["id"]), f"invalid UUID: {item['id']}"

    def test_no_duplicate_ids(self):
        ids = _ids(all_experience_ids())
        assert len(ids) == len(set(ids))


# ---------------------------------------------------------------------------
# MANDATORY_AI_SKILL_IDS
# ---------------------------------------------------------------------------


class TestMandatoryAiSkillIds:
    def test_exactly_four_entries(self):
        assert len(MANDATORY_AI_SKILL_IDS) == 4

    def test_all_valid_uuids(self):
        for skill_id in MANDATORY_AI_SKILL_IDS:
            assert UUID_RE.match(skill_id), f"invalid UUID: {skill_id}"

    def test_no_duplicates(self):
        assert len(MANDATORY_AI_SKILL_IDS) == len(set(MANDATORY_AI_SKILL_IDS))


# ---------------------------------------------------------------------------
# resolve_skills
# ---------------------------------------------------------------------------


class TestResolveSkills:
    def test_basic_resolution_includes_mandatory(self):
        payload, unknown = resolve_skills(["Python", "Docker"])
        ids = _ids(payload)

        # Mandatory IA skills always present.
        for mandatory_id in MANDATORY_AI_SKILL_IDS:
            assert mandatory_id in ids

        # Python + Docker resolved.
        python_id, _ = resolve_skills(["Python"], include_mandatory=False)
        docker_id, _ = resolve_skills(["Docker"], include_mandatory=False)
        assert python_id[0]["id"] in ids
        assert docker_id[0]["id"] in ids

        # No duplicates and no unknowns.
        assert len(ids) == len(set(ids))
        assert unknown == []

    def test_case_and_whitespace_insensitive(self):
        payload, unknown = resolve_skills(["python", " kubernetes "])
        ids = _ids(payload)

        python_id, _ = resolve_skills(["Python"], include_mandatory=False)
        k8s_id, _ = resolve_skills(["Kubernetes"], include_mandatory=False)

        assert python_id[0]["id"] in ids
        assert k8s_id[0]["id"] in ids
        assert unknown == []

    def test_unknown_names_reported_not_raised(self):
        payload, unknown = resolve_skills(["Rust", "Python"])
        ids = _ids(payload)

        python_id, _ = resolve_skills(["Python"], include_mandatory=False)

        assert unknown == ["Rust"]
        assert python_id[0]["id"] in ids
        # Mandatory IA skills still injected alongside the known match.
        for mandatory_id in MANDATORY_AI_SKILL_IDS:
            assert mandatory_id in ids

    def test_empty_input_without_mandatory(self):
        payload, unknown = resolve_skills([], include_mandatory=False)
        assert payload == []
        assert unknown == []

    def test_single_skill_without_mandatory_returns_only_that_skill(self):
        payload, unknown = resolve_skills(["Python"], include_mandatory=False)
        assert len(payload) == 1
        assert unknown == []
        assert UUID_RE.match(payload[0]["id"])

    def test_payload_shape_is_notion_relation_ready(self):
        payload, _ = resolve_skills(["Python"])
        for item in payload:
            assert set(item.keys()) == {"id"}
            assert UUID_RE.match(item["id"])

    def test_mandatory_skill_passed_explicitly_is_not_duplicated(self):
        # Passing a mandatory skill by name shouldn't create a duplicate
        # entry when include_mandatory is True.
        payload, unknown = resolve_skills(["Claude Code"])
        ids = _ids(payload)
        assert ids.count(MANDATORY_AI_SKILL_IDS[0]) == 1
        assert unknown == []
