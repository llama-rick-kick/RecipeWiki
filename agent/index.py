"""Generate navigation in memory. Never write to the knowledge bundle."""
from pathlib import Path
import re

from ruamel.yaml import YAML

ROOT = Path(__file__).resolve().parents[1]
HEADER = re.compile(r"\A---\n(.*?)\n---\n", re.S)


def mapping(text):
    value = YAML(typ="safe").load(text)
    if not isinstance(value, dict):
        raise ValueError("expected a YAML mapping")
    return value


def config(name):
    return mapping((ROOT / "config" / f"{name}.yaml").read_text("utf8"))


def document(text):
    header = HEADER.match(text)
    if not header:
        raise ValueError("missing frontmatter")
    return mapping(header[1]), text[header.end():]


def indexes(root, recipes, header):
    categories = config("categories")
    rows = {root: []}
    for path, meta in sorted(recipes.items()):
        folder = path.parent
        rows.setdefault(folder, []).append(
            f"* [{meta['title']}]({path.name}) - {meta['description']}"
        )
        while folder != root:
            rows.setdefault(folder.parent, [])
            label = categories.get(folder.name, folder.name.replace("-", " ").title())
            link = f"* [{label}]({folder.name}/index.md) - Browse {label.lower()} recipes."
            if link not in rows[folder.parent]:
                rows[folder.parent].append(link)
            folder = folder.parent

    result = {}
    for folder, entries in rows.items():
        title = categories.get(folder.name, folder.name.replace("-", " ").title())
        prefix = header + "# Recipes" if folder == root else f"# {title}"
        body = "\n".join(sorted(entries)) or "No recipes yet."
        result[folder / "index.md"] = f"{prefix}\n\n{body}\n"
    return result
