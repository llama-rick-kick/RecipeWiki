import pytest

from agent.index import document, indexes
from agent.security import MAX_HEADER, MAX_MARKDOWN, frontmatter, mapping, markdown, read_markdown
from agent.validate import check_links, validate


@pytest.mark.parametrize("value", ["\x1b[31m", "name\n---", "\u202eright", "\x9b", "a" * 10001])
def test_unsafe_fields(value):
    with pytest.raises(ValueError):
        markdown(value)


def test_yaml_is_data():
    data = {"title": "A: B\n---\ntype: other", "tags": ["true", "2026-01-01", "µ"]}
    assert document(frontmatter(data) + "# Body") == (data, "# Body")


@pytest.mark.parametrize("data", ["a: &id [1]\nb: *id", "a: !!str hello",
    "a: " + "[" * 17 + "]" * 17, "a: " + "x" * MAX_HEADER])
def test_reject_yaml(data):
    with pytest.raises(ValueError):
        mapping(data)


def test_safe_index(tmp_path):
    path = tmp_path / "mains" / "pie.md"
    meta = {"title": "Pie](https://example.org) [", "description": "<b>Tea</b> & ½ cup"}
    row = indexes(tmp_path, {path: meta}, "")[path.parent / "index.md"]
    assert "<b>" not in row and "https:" not in row
    assert row.count("](") == 1 and "½ cup" in row


@pytest.mark.parametrize("path", ["../outside.md", "mains/../pie.md", "mains/bad].md"])
def test_index_path(tmp_path, path):
    with pytest.raises(ValueError):
        indexes(tmp_path, {tmp_path / path: {}}, "")


@pytest.mark.parametrize("text", ["[x](file:///bad)", "[x](javascript:bad)", "[x](//example.org)",
                                  "[x](%2e%2e/private.md)", "<script>test</script>", "[x]: file:///bad"])
def test_unsupported_markup(tmp_path, text):
    with pytest.raises(ValueError):
        check_links(tmp_path, tmp_path / "index.md", text, set())


def test_oversize_document(tmp_path):
    file = tmp_path / "big.md"
    file.write_bytes(b"x" * (MAX_MARKDOWN + 1))
    with pytest.raises(ValueError):
        read_markdown(file)


def test_yaml_errors_do_not_echo_input(tmp_path):
    (tmp_path / "index.md").write_text("---\ninvalid: [private-value\n---\n")
    issues = validate(tmp_path)
    assert issues and "private-value" not in str(issues)
