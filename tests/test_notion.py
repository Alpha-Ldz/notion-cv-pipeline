"""Unit tests for candidature.notion helpers."""

import pytest

from candidature.notion import normalize_notion_id, prop_value

# ---------------------------------------------------------------------------
# normalize_notion_id
# ---------------------------------------------------------------------------

VALID_UUID = "343e3c6f-2d7c-81f4-9002-c3d68dc7eba7"
VALID_HEX  = "343e3c6f2d7c81f49002c3d68dc7eba7"


class TestNormalizeNotionId:
    def test_plain_uuid_with_dashes(self):
        assert normalize_notion_id(VALID_UUID) == VALID_UUID

    def test_plain_hex_no_dashes(self):
        assert normalize_notion_id(VALID_HEX) == VALID_UUID

    def test_full_notion_url(self):
        url = f"https://www.notion.so/myworkspace/{VALID_HEX}"
        assert normalize_notion_id(url) == VALID_UUID

    def test_notion_url_with_page_param(self):
        url = f"https://www.notion.so/db?v=abc&p={VALID_UUID}&pm=s"
        assert normalize_notion_id(url) == VALID_UUID

    def test_trailing_slash_stripped(self):
        assert normalize_notion_id(VALID_UUID + "/") == VALID_UUID

    def test_backslash_stripped(self):
        assert normalize_notion_id(VALID_HEX.replace("3", "3\\", 1).replace("\\", "")) == VALID_UUID

    def test_uppercase_input(self):
        assert normalize_notion_id(VALID_HEX.upper()) == VALID_UUID

    def test_invalid_id_raises(self):
        with pytest.raises(ValueError, match="Unrecognized"):
            normalize_notion_id("not-a-valid-id")

    def test_empty_string_raises(self):
        with pytest.raises(ValueError):
            normalize_notion_id("")


# ---------------------------------------------------------------------------
# prop_value
# ---------------------------------------------------------------------------

class TestPropValue:
    def test_title(self):
        props = {"Name": {"type": "title", "title": [{"plain_text": "Hello"}, {"plain_text": " World"}]}}
        assert prop_value(props, "Name") == "Hello World"

    def test_rich_text(self):
        props = {"Note": {"type": "rich_text", "rich_text": [{"plain_text": "abc"}]}}
        assert prop_value(props, "Note") == "abc"

    def test_select(self):
        props = {"Status": {"type": "select", "select": {"name": "Active"}}}
        assert prop_value(props, "Status") == "Active"

    def test_select_none(self):
        props = {"Status": {"type": "select", "select": None}}
        assert prop_value(props, "Status") is None

    def test_number(self):
        props = {"Score": {"type": "number", "number": 42}}
        assert prop_value(props, "Score") == 42

    def test_checkbox_true(self):
        props = {"Done": {"type": "checkbox", "checkbox": True}}
        assert prop_value(props, "Done") is True

    def test_date(self):
        props = {"Start": {"type": "date", "date": {"start": "2024-01-15"}}}
        assert prop_value(props, "Start") == "2024-01-15"

    def test_date_none(self):
        props = {"Start": {"type": "date", "date": None}}
        assert prop_value(props, "Start") is None

    def test_url(self):
        props = {"Link": {"type": "url", "url": "https://example.com"}}
        assert prop_value(props, "Link") == "https://example.com"

    def test_relation(self):
        props = {"Rel": {"type": "relation", "relation": [{"id": "abc"}, {"id": "def"}]}}
        assert prop_value(props, "Rel") == ["abc", "def"]

    def test_multi_select(self):
        props = {"Tags": {"type": "multi_select", "multi_select": [{"name": "A"}, {"name": "B"}]}}
        assert prop_value(props, "Tags") == ["A", "B"]

    def test_missing_property_returns_none(self):
        assert prop_value({}, "NonExistent") is None

    def test_unknown_type_returns_none(self):
        props = {"X": {"type": "formula", "formula": {"string": "abc"}}}
        assert prop_value(props, "X") is None
