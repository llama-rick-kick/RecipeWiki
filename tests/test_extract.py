from datetime import UTC, datetime
from pathlib import Path
import json

import pytest

from agent._parser import parse
from agent.extract import extract
from agent.models import RetrievedPage
from agent.settings import ExtractionLimits

FIXTURES = Path(__file__).parent / "fixtures/html"
LIMITS = ExtractionLimits.load()


def page(body):
    return RetrievedPage("https://example.org/start", "https://example.org/end",
                         ("https://example.org/end",), datetime.now(UTC), "text/html", body)


def structured(obj):
    return ('<script type="application/ld+json">' + json.dumps(obj) + '</script>').encode()


def test_worker_preserves_evidence():
    source = page((FIXTURES / "structured.html").read_bytes())
    report = extract(source)
    assert not report.warnings
    assert (report.requested_url, report.final_url, report.redirects, report.retrieved_at) == (
        source.requested_url, source.final_url, source.redirects, source.retrieved_at)
    recipe, = report.recipes
    assert recipe.title == "Overnight loaf" and recipe.confidence == "high"
    assert recipe.ingredients[0] == "2 ¼ teaspoons (7 g) instant dry yeast"
    assert recipe.steps == ("Mix all ingredients. Rest 12 hours.",
                            "Bake at 220°C (425°F) for 30 minutes.")
    assert [item.groups for item in recipe.evidence if item.field == "step"] == [
        ("Dough",), ("Bake",)]
    assert all("@graph[1]" in item.location for item in recipe.evidence
               if item.field != "canonical_url")
    assert not recipe.missing
    assert recipe.values("canonical_url") == ("https://example.org/loaf",)
    assert recipe.values("image") == ("https://example.org/bread.jpg",)
    assert recipe.values("author") == ("Test Author",)
    assert recipe.values("yield") == ("1 loaf",)
    assert "yeast" not in repr(report)


def test_worker_html_fallback():
    result = extract(page((FIXTURES / "fallback.html").read_bytes()))
    assert result.warnings == ("invalid JSON-LD block 1",)
    recipe, = result.recipes
    assert recipe.confidence == "medium" and recipe.method == "html"
    assert recipe.ingredients == ("1 tbsp lemon juice", "2 tbsp oil", "1 cucumber")
    assert [x.groups for x in recipe.evidence if x.field == "ingredient"] == [
        ("Dressing",), ("Dressing",), ("Salad",)]
    assert recipe.values("tip") == ("Serve chilled.",)
    assert "author" in recipe.missing


def test_separate_recipes():
    data = [{"@type": "Recipe", "name": name, "recipeIngredient": [name],
             "recipeInstructions": "Mix.\nServe."} for name in ["A", "B"]]
    records = parse(structured(data), LIMITS)["recipes"]
    assert len(records) == 2
    for record, name in zip(records, "AB"):
        assert [e[1] for e in record["evidence"]] == [name, name, "Mix.", "Serve."]


def test_separate_html_cards():
    body = "".join(f"<article><h1>{name}</h1><h2>Ingredients</h2><ul><li>{name}</li></ul>"
                   "<h2>Steps</h2><ol><li>Mix</li></ol></article>" for name in "AB")
    records = parse(body.encode(), LIMITS)["recipes"]
    assert [r["confidence"] for r in records] == ["medium", "medium"]


def test_conflict_not_combined():
    data = {"@type": "Recipe", "name": "Other", "recipeIngredient": ["1 egg"]}
    body = structured(data) + (FIXTURES / "fallback.html").read_bytes()
    recipe, = parse(body, LIMITS)["recipes"]
    assert recipe["confidence"] == "low"
    assert "conflicting HTML evidence" in recipe["warnings"]
    assert "step" in recipe["missing"]


@pytest.mark.parametrize("body", [b"", b"<p>no recipe</p>", structured({"@type": "Article"}),
    b"<h2>Ingredients</h2><li>A</li><h2>Ingredients</h2><li>B</li>"])
def test_no_evidence(body):
    assert not parse(body, LIMITS)["recipes"]


def test_complete_but_inconsistent_evidence():
    data = {"@type": "Recipe", "name": "Lemon salad", "recipeIngredient": ["3 eggs"],
            "recipeInstructions": "Beat eggs."}
    result = parse(structured(data) + (FIXTURES / "fallback.html").read_bytes(), LIMITS)
    recipe, = result["recipes"]
    assert recipe["confidence"] == "low" and recipe["method"] == "json-ld"
    assert "conflicting HTML evidence" in recipe["warnings"]
    assert "cucumber" not in str(recipe)


def test_consistent_fallback_uses_one_record():
    data = {"@type": "Recipe", "name": "Lemon salad", "author": "Example"}
    result = parse(structured(data) + (FIXTURES / "fallback.html").read_bytes(), LIMITS)
    recipe, = result["recipes"]
    assert recipe["method"] == "html"
    assert "author" in recipe["missing"]


def test_microdata():
    body = b"""<div itemscope itemtype="https://schema.org/Recipe">
        <span itemprop="name">Lime water</span><span itemprop="recipeIngredient">1 lime</span>
        <span itemprop="recipeInstructions">Juice the lime.</span>
        <time itemprop="prepTime" datetime="PT5M">5 minutes</time></div>"""
    recipe, = parse(body, LIMITS)["recipes"]
    assert recipe["confidence"] == "medium"
    assert recipe["evidence"][-1][1] == "PT5M"


def test_multiple_titles_are_ambiguous():
    body = b"<h1>A</h1><h2>Ingredients</h2><li>Salt</li><h1>B</h1><h2>Steps</h2><li>Mix</li>"
    assert not parse(body, LIMITS)["recipes"]


def test_failed_worker_report():
    report = extract(page(b"\xff"))
    assert report.status == "failed" and not report.recipes and report.warnings


def test_source_tip_is_not_a_step():
    data = {"@type": "Recipe", "name": "Tea", "recipeIngredient": ["1 tea bag"],
            "recipeInstructions": [{"@type": "HowToStep", "text": "Steep."},
                                   {"@type": "HowToTip", "text": "Cover the cup."}]}
    recipe, = parse(structured(data), LIMITS)["recipes"]
    assert [(x[0], x[1]) for x in recipe["evidence"][-2:]] == [
        ("step", "Steep."), ("tip", "Cover the cup.")]


def test_public_extraction_writes_no_files(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    result = extract(page((FIXTURES / "structured.html").read_bytes()))
    assert result.status == "extracted"
    assert not list(tmp_path.iterdir())


def test_microdata_list_preserves_order():
    body = b"""<div itemtype="https://schema.org/Recipe"><h1>Tea</h1>
        <ul itemprop="recipeIngredient"><li>Tea</li><li>Water</li></ul>
        <ol itemprop="recipeInstructions"><li>Boil.</li><li>Steep.</li></ol></div>"""
    recipe, = parse(body, LIMITS)["recipes"]
    assert [e[1] for e in recipe["evidence"]] == ["Tea", "Tea", "Water", "Boil.", "Steep."]
