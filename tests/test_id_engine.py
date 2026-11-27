import pytest

from id_engine import (
    analyze_html,
    apply_ids,
    element_key,
    generate_id,
    number_to_words,
    slugify,
)
from bs4 import BeautifulSoup


def soup_of(html):
    return BeautifulSoup(html, "html.parser")


def test_slugify_normalises_text():
    assert slugify("  Save   Changes! ") == "save-changes"
    assert slugify("user@example.com") == "user-example-com"


def test_generate_id_uses_text_and_attributes():
    element = soup_of('<button class="btn primary">Submit</button>').button
    assert generate_id(element) == "button-submit-btn-primary"


def test_generate_id_removes_repeated_segments():
    element = soup_of('<input type="email" placeholder="Enter email" />').input
    identifier = generate_id(element)
    assert identifier == "input-enter-email"
    assert "email-email" not in identifier


def test_generate_id_falls_back_to_random_suffix():
    element = soup_of("<div></div>").div
    identifier = generate_id(element)
    assert identifier.startswith("div-")
    assert len(identifier.split("-")[-1]) == 8


def test_number_to_words():
    assert number_to_words(1) == "one"
    assert number_to_words(20) == "twenty"
    assert number_to_words(21) == "21"


def test_analyze_skips_elements_that_already_have_ids():
    html = '<div id="existing"><button id="go">Go</button></div>'
    assert analyze_html(html) == []


def test_analyze_never_returns_duplicate_elements():
    html = "<div><progress></progress><form><input /></form></div>"
    suggestions = analyze_html(html)
    keys = [item["element_key"] for item in suggestions]
    assert len(keys) == len(set(keys))


def test_analyze_prefers_interactive_child_over_container():
    html = "<div><button>Save</button></div>"
    suggestions = analyze_html(html)
    tags = [item["element_type"] for item in suggestions]
    assert tags == ["button"]


def test_analyze_produces_unique_ids():
    html = "<div><button>Save</button><button>Save</button></div>"
    suggestions = analyze_html(html)
    ids = [item["suggested_id"] for item in suggestions]
    assert len(ids) == 2
    assert len(set(ids)) == 2
    assert ids == ["button-save", "button-save-one"]


def test_element_key_is_stable_across_id_assignment():
    html = "<div><button>Save</button></div>"
    before = element_key(soup_of(html).button)
    after = element_key(soup_of('<div><button id="x">Save</button></div>').button)
    assert before == after


def test_apply_ids_targets_the_right_element_among_identical_siblings():
    html = "<div><button>Save</button><button>Save</button></div>"
    suggestions = analyze_html(html)
    mapping = {item["element_key"]: item["suggested_id"] for item in suggestions}

    updated = apply_ids(html, mapping)
    result = soup_of(updated)

    assert result.find_all("button")[0]["id"] == "button-save"
    assert result.find_all("button")[1]["id"] == "button-save-one"


def test_apply_ids_does_not_overwrite_existing_ids():
    html = '<div><button id="keep">Save</button></div>'
    key = element_key(soup_of(html).button)
    updated = apply_ids(html, {key: "replacement"})
    assert 'id="keep"' in updated
    assert "replacement" not in updated


def test_apply_ids_ignores_blank_values():
    html = "<div><button>Save</button></div>"
    key = element_key(soup_of(html).button)
    assert "id=" not in apply_ids(html, {key: "   "})


def test_apply_ids_accepts_legacy_original_html_keys():
    html = "<div><button>Save</button></div>"
    suggestion = analyze_html(html)[0]
    updated = apply_ids(html, {suggestion["original_html"]: "legacy-id"})
    assert 'id="legacy-id"' in updated


def test_apply_ids_returns_input_when_mapping_is_empty():
    html = "<div></div>"
    assert apply_ids(html, {}) == html


def test_ids_are_valid_html_attribute_values():
    html = (
        "<main>"
        '<a href="/account/settings">Settings</a>'
        '<input name="email" type="text" placeholder="you@example.com">'
        "<h1>Dashboard &amp; Reports</h1>"
        "</main>"
    )
    suggestions = analyze_html(html)
    assert suggestions
    for item in suggestions:
        identifier = item["suggested_id"]
        assert identifier == identifier.lower()
        assert " " not in identifier
        assert not identifier.startswith("-")
        assert not identifier.endswith("-")
