from pathlib import Path
import shutil

import pytest

from agent.config import ROOT
from agent.index import HEADER, document, indexes
from agent.validate import official, validate


@pytest.fixture
def bundle(tmp_path):
    root = tmp_path / "wiki"
    root.mkdir()
    for name in ("index.md", "log.md"):
        shutil.copy(ROOT / "wiki" / name, root)
    header = HEADER.match((root / "index.md").read_text("utf8"))[0]
    recipes = {}
    for folder, name in [("drinks", "lemon-water"), ("sauces-and-dressings", "dressing")]:
        path = root / folder / (name + ".md")
        path.parent.mkdir()
        shutil.copy(Path(__file__).parent / "fixtures" / path.name, path)
        recipes[path] = document(path.read_text("utf8"))[0]
    for path, body in indexes(root, recipes, header).items():
        path.write_text(body, "utf8")
    return root


def snapshot(root):
    return {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}


def test_bundle(bundle):
    before = snapshot(bundle)
    assert validate(bundle) == []
    assert official(bundle) == 0
    assert snapshot(bundle) == before
    assert "drinks/index.md" in (bundle / "index.md").read_text()


@pytest.mark.parametrize("old,new,error", [
    ("type: Recipe", "type: Meal", "type"),
    ("type: Recipe", "type: Recipe\ntype: Recipe", "duplicate"),
    ("rating: 4", "rating: 7", "rating"),
    ("## Steps", "## Method", "sections"),
    ("1. Whisk", "2. Whisk", "steps"),
    ("- Suggestion:", "- Source: A\n- Source: B\n- Source: C\n- Suggestion:", "tips"),
    ("example.org/dressing", "EXAMPLE.org/water/", "duplicate source"),
    ("Keep this note.", "[test](../../private.md)", "broken link"),
    ("Keep this note.", "[test](missing.md)", "broken link"),
    ("image_unavailable", "other", "image reason"),
    ("[Fixture]", "[Fixture](https://example.org/other) ", "attribution"),
])
def test_invalid(bundle, old, new, error):
    file = bundle / "sauces-and-dressings/dressing.md"
    file.write_text(file.read_text().replace(old, new))
    assert error in "\n".join(validate(bundle))


def test_stale_index(bundle):
    (bundle / "drinks/index.md").write_text("# Drinks\n")
    assert any("stale index" in issue for issue in validate(bundle))


def test_log(bundle):
    (bundle / "log.md").write_text("## 2026-02-30\n* Impossible\n")
    assert validate(bundle)


def test_template():
    from agent.security import frontmatter, markdown
    from agent.validate import check_recipe

    template = (ROOT / "templates/recipe.md").read_text("utf8")
    values = dict(title="Lime water", description="Water with lime.",
                  url="https://example.org/lime", reason="Fixture",
                  quantity_unit_ingredient="1 glass water with lime",
                  instruction="Stir.", tip="Serve chilled.", attribution="Fixture")
    values["yield"] = "1 glass"
    meta, body = document(template)
    meta.update(title=values["title"], description=values["description"])
    meta["sources"][0]["resource"] = values["url"]
    meta["x-recipewiki-details"] = {"yield": values["yield"], "image_unavailable": values["reason"]}
    for key, value in values.items():
        rendered = value if key == "url" else markdown(value)
        body = body.replace("{{" + key + "}}", rendered)
    template = frontmatter(meta) + body
    assert "{{" not in template
    check_recipe(Path("lime.md"), template, 3)
