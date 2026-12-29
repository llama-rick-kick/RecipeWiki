"""Generate navigation in memory. Never write to the knowledge bundle."""
from pathlib import Path
import re

from .security import SLUG, mapping, markdown

ROOT = Path(__file__).resolve().parents[1]
HEADER = re.compile(r"\A---\n(.*?)\n---\n", re.S)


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
        parts = path.relative_to(root).with_suffix("").parts
        if (path.suffix != ".md" or not 2 <= len(parts) <= 3 or parts[0] not in categories
                or not all(SLUG.fullmatch(part) for part in parts)):
            raise ValueError("invalid recipe path")
        folder = path.parent
        rows.setdefault(folder, []).append(
            f"* [{markdown(meta['title'])}]({path.name}) - {markdown(meta['description'])}"
        )
        while folder != root:
            rows.setdefault(folder.parent, [])
            label = categories.get(folder.name, folder.name.replace("-", " ").title())
            label = markdown(label)
            link = f"* [{label}]({folder.name}/index.md) - Browse {label.lower()} recipes."
            if link not in rows[folder.parent]:
                rows[folder.parent].append(link)
            folder = folder.parent

    result = {}
    for folder, entries in rows.items():
        title = categories.get(folder.name, folder.name.replace("-", " ").title())
        prefix = header + "# Recipes" if folder == root else f"# {markdown(title)}"
        body = "\n".join(sorted(entries)) or "No recipes yet."
        result[folder / "index.md"] = f"{prefix}\n\n{body}\n"
    return result
