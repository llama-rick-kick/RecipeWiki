"""Input bounds and rendering for the RecipeWiki application profile."""
from io import StringIO
import re
import unicodedata

from ruamel.yaml import YAML
from ruamel.yaml.events import CollectionEndEvent, CollectionStartEvent

SLUG = re.compile("[a-z0-9]+(?:-[a-z0-9]+)*")
MAX_MARKDOWN = 2 * 1024 * 1024
MAX_HEADER = 65536


def plain(value, limit=10000):
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        raise ValueError("invalid text field")
    if any(unicodedata.category(ch) in {"Cc", "Cs", "Zl", "Zp"}
           or unicodedata.bidirectional(ch) in {"RLO", "LRO", "RLE", "LRE", "PDF",
                                               "RLI", "LRI", "FSI", "PDI"} for ch in value):
        raise ValueError("unsafe control character")
    return value


def markdown(value):
    """Render a plain field in a heading, label or line of prose."""
    return re.sub(r"[\\&<>\[\]()*_!~|#%{}@\x60:]",
                  lambda m: f"&#{ord(m[0])};", plain(value))


def mapping(text):
    if len(text.encode("utf8")) > MAX_HEADER:
        raise ValueError("oversized YAML")
    depth = 0
    for event in YAML(typ="safe").parse(text):
        if getattr(event, "anchor", None) or getattr(event, "tag", None):
            raise ValueError("explicit YAML tags and anchors are disabled")
        if isinstance(event, CollectionStartEvent):
            depth += 1
            if depth > 16:
                raise ValueError("YAML nesting limit exceeded")
        elif isinstance(event, CollectionEndEvent):
            depth -= 1
    value = YAML(typ="safe").load(text)
    if not isinstance(value, dict):
        raise ValueError("expected a YAML mapping")
    return value


def frontmatter(metadata):
    """Serialize structured data, never interpolate strings into YAML."""
    stream = StringIO()
    writer = YAML(typ="safe")
    writer.default_flow_style = False
    writer.dump(metadata, stream)
    text = stream.getvalue()
    if mapping(text) != metadata or "---" in text.splitlines():
        raise ValueError("metadata did not round-trip")
    return "---\n" + text + "---\n"


def read_markdown(path):
    with path.open("rb") as stream:
        data = stream.read(MAX_MARKDOWN + 1)
    if len(data) > MAX_MARKDOWN:
        raise ValueError("oversized Markdown")
    text = data.decode("utf8").replace("\r\n", "\n")
    if re.search(r"[\x00-\x08\x0b-\x1f\x7f-\x9f\u202a-\u202e\u2066-\u2069]", text):
        raise ValueError("unsafe document controls")
    return text



class ExtractionLimit(ValueError):
    """Report a fixed reason without including page content."""


def bounded(count, maximum, name):
    if count > maximum:
        raise ExtractionLimit(f"{name} limit exceeded")


def check_json_depth(text, limit):
    """Count structural delimiters outside JSON strings before decoding."""
    depth = 0
    quoted = escaped = False
    for char in text:
        if escaped:
            escaped = False
        elif quoted and char == "\\":
            escaped = True
        elif char == '"':
            quoted = not quoted
        elif not quoted:
            if char in "[{":
                depth += 1
                bounded(depth, limit, "JSON depth")
            elif char in "]}":
                depth -= 1
                if depth < 0:
                    raise ValueError("invalid JSON")
