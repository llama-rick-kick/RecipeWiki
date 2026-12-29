"""Read-only RecipeWiki profile and upstream OKF checks."""
from datetime import date
import os
from pathlib import Path
import re
import subprocess
import sys
from urllib.parse import unquote, urlsplit

from ruamel.yaml.error import YAMLError

from .index import ROOT, HEADER, config, document, indexes

SLUG = re.compile("[a-z0-9]+(?:-[a-z0-9]+)*")
LINK = re.compile(r"(!?)\[[^\]]*\]\(([^)]*)\)")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def nonempty(value):
    return isinstance(value, str) and bool(value.strip())


def web_url(value):
    require(nonempty(value) and not re.search(r"[\s\\]", value), "invalid URL")
    url = urlsplit(value)
    require(url.scheme in ("http", "https") and url.hostname and url.username is None,
            "invalid source or image URL")
    return url.scheme, url.hostname, url.port, url.path.rstrip("/"), url.query


def check_recipe(path, text, limit):
    meta, body = document(text)
    require(meta.get("type") == "Recipe", "expected type Recipe")
    for field in ("title", "description"):
        require(nonempty(meta.get(field)) and "\n" not in meta[field], f"invalid {field}")
    sources = meta.get("sources")
    require(isinstance(sources, list) and len(sources) == 1 and isinstance(sources[0], dict),
            "expected one source")
    url = sources[0].get("resource")
    key = web_url(url)
    data = meta.get("x-recipewiki-details")
    require(isinstance(data, dict), "missing recipe details")
    for field in ("captured", "last_verified"):
        if field in data:
            date.fromisoformat(str(data[field]))
    personal = meta.get("x-recipewiki-personal", {})
    require(isinstance(personal, dict), "invalid personal metadata")
    for field in ("tested", "favourite"):
        require(field not in personal or isinstance(personal[field], bool), f"invalid {field}")
    if "rating" in personal:
        require(type(personal["rating"]) is int and 1 <= personal["rating"] <= 5, "invalid rating")
    if "last_prepared" in personal:
        date.fromisoformat(str(personal["last_prepared"]))

    intro, *parts = re.split(r"^## (.+)\n", body, flags=re.M)
    headings = ["Ingredients", "Steps", "Tips", "Source"]
    require(parts[::2] in (headings, headings + ["Personal notes"]), "invalid recipe sections")
    require(intro.startswith("# " + meta["title"] + "\n") and meta["description"] in intro,
            "missing title or description")
    ingredients, steps, tips, source = parts[1::2][:4]
    items = [line for line in ingredients.splitlines() if line.strip()]
    require(any(line.startswith("- ") for line in items) and
            all(re.fullmatch(r"(?:- |### )\S.*", line) for line in items), "invalid ingredients")
    instructions = [line for line in steps.splitlines() if line.strip()]
    require(instructions and all(re.fullmatch(fr"{i}\. \S.*", line)
                                 for i, line in enumerate(instructions, 1)), "invalid steps")
    hints = [line for line in tips.splitlines() if line.strip()]
    require(1 <= len(hints) <= limit and all(
        re.fullmatch(r"- (Source|Suggestion): \S.*", line) for line in hints), "invalid tips")
    require(f"]({url})" in source, "source attribution mismatch")
    images = [target for mark, target in LINK.findall(body) if mark]
    if images:
        image = data.get("image")
        require(len(images) == 1 and images[0] in intro and isinstance(image, dict)
                and all(nonempty(image.get(k)) for k in ("credit", "license", "source")),
                "invalid image provenance")
        web_url(image["source"])
        if not urlsplit(images[0]).scheme:
            require(images[0] == path.stem + ".webp", "invalid image filename")
    else:
        require(nonempty(data.get("image_unavailable")), "missing image reason")
    return meta, key


def check_links(root, path, text, files):
    for _, target in LINK.findall(text):
        url = urlsplit(target)
        if url.scheme:
            web_url(target)
            continue
        if target.startswith("#"):
            continue
        name = unquote(url.path)
        require(name and not url.netloc and not re.search(r"[:\\\x00]", name), "invalid link")
        base = root if name.startswith("/") else path.parent
        destination = base.joinpath(name.lstrip("/"))
        destination = Path(os.path.abspath(destination))
        require(destination.is_relative_to(root) and destination in files, "broken link " + target)


def check_log(text):
    dates = []
    for line in text.splitlines():
        if line.startswith("## "):
            dates.append(date.fromisoformat(line[3:]))
        elif line.strip():
            require(dates and re.fullmatch(r"[*-] \S.*", line), "invalid log entry")
    require(dates and dates == sorted(set(dates), reverse=True)
            and all(re.search(r"^[*-] \S", block, re.M) for block in text.split("## ")[1:]),
            "invalid log dates or missing entries")


def validate(root):
    if root.is_symlink() or root.is_junction() or not root.is_dir():
        return ["invalid bundle directory"]
    root = root.resolve()
    files = set()
    for path in root.rglob("*"):
        if path.is_symlink() or path.is_junction() or not path.resolve().is_relative_to(root):
            return ["unsafe path " + str(path)]
        if path.is_file():
            files.add(path)
    errors, recipes, seen = [], {}, {}
    categories = config("categories")
    limit = config("settings")["max_tips"]
    require(type(limit) is int and 1 <= limit <= 3, "invalid tip limit")
    header = ""
    for path in sorted(files):
        rel = path.relative_to(root)
        try:
            if path.suffix == ".webp":
                recipe = path.with_suffix(".md")
                with path.open("rb") as stream:
                    signature = stream.read(12)
                require(recipe in files and signature[:4] == b"RIFF" and signature[8:] == b"WEBP"
                        and ("!", path.name) in LINK.findall(recipe.read_text("utf8")),
                        "invalid or orphan image")
                continue
            require(path.suffix == ".md", "unexpected file")
            text = path.read_text("utf8")
            check_links(root, path, text, files)
            if rel.as_posix() == "log.md":
                check_log(text)
            elif path.name == "index.md":
                if path.parent == root:
                    meta, _ = document(text)
                    require(meta.get("okf_version") == "0.3", "invalid OKF version")
                    header = HEADER.match(text)[0]
            else:
                require(2 <= len(rel.parts) <= 3 and rel.parts[0] in categories and
                        all(SLUG.fullmatch(p) for p in rel.with_suffix("").parts), "invalid category or path")
                meta, key = check_recipe(path, text, limit)
                require(key not in seen, f"duplicate source with {seen.get(key)}")
                seen[key] = rel
                recipes[path] = meta
        except (ValueError, OSError, YAMLError) as exc:
            errors.append(f"{rel}: {exc}")
    if root / "log.md" not in files:
        errors.append("missing log.md")
    expected = indexes(root, recipes, header)
    for path in expected.keys() | {p for p in files if p.name == "index.md"}:
        if path not in files or path not in expected or path.read_bytes().replace(b"\r\n", b"\n") != expected[path].encode():
            errors.append(f"{path.relative_to(root)}: missing or stale index")
    return errors


def official(root):
    return subprocess.run([sys.executable, str(ROOT / "spec/validate.py"), str(root), "--strict"],
                          check=False).returncode


if __name__ == "__main__":
    bundle = ROOT / "wiki"
    issues = validate(bundle)
    for issue in issues:
        print(issue)
    sys.exit(1 if issues else official(bundle))
