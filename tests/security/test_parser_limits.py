from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
import subprocess

import pytest

from agent._parser import parse
from agent.extract import extract
from agent.models import RetrievedPage
from agent.security import ExtractionLimit, check_json_depth
from agent.settings import ExtractionLimits

LIMITS = ExtractionLimits.load()
BODY = (Path(__file__).parents[1] / "fixtures/html/structured.html").read_bytes()
PAGE = RetrievedPage("https://example.org/", "https://example.org/", (),
                     datetime.now(UTC), "text/html", BODY)


@pytest.mark.parametrize("level", range(1, 7))
def test_repeated_sections_are_never_combined(level):
    section = f"<h{level}>Ingredients</h{level}><ul><li>Salt</li></ul>"
    result = parse((section * 2).encode(), LIMITS)
    assert not result["recipes"]
    assert "ambiguous HTML sections skipped" in result["warnings"]


@pytest.mark.parametrize("key", ["html_bytes", "json_bytes", "depth", "ingredients", "steps",
                                  "field_chars", "nodes", "blocks", "recipes"])
def test_ceiling(key):
    with pytest.raises(ExtractionLimit):
        parse(BODY * 2, replace(LIMITS, **{key: 1}))


def test_brackets_inside_strings():
    check_json_depth(r'{"s":"[[[\"{{{"}', 1)


def test_worker_limit_is_controlled():
    report = extract(PAGE, replace(LIMITS, steps=1))
    assert report.warnings == ("step limit exceeded",) and not report.recipes


def test_deadline_and_environment(monkeypatch):
    def timeout(command, **options):
        assert options["timeout"] == 5 and options["shell"] is False
        assert "OPENAI_API_KEY" not in options["env"]
        assert options["input"] == BODY
        raise subprocess.TimeoutExpired(command, 5)

    monkeypatch.setenv("OPENAI_API_KEY", "dummy")
    monkeypatch.setattr(subprocess, "run", timeout)
    assert extract(PAGE).warnings == ("extraction timed out",)


def test_reject_before_worker(monkeypatch):
    monkeypatch.setattr(subprocess, "run", lambda *a, **kw: pytest.fail("unexpected worker"))
    assert not extract(PAGE, replace(LIMITS, html_bytes=10)).recipes
    assert not extract(replace(PAGE, content_type="application/pdf")).recipes
    with pytest.raises(ValueError):
        replace(LIMITS, seconds=True)
