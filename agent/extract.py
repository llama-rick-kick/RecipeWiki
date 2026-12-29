"""Public read-only extraction boundary. One fresh worker per page."""
from dataclasses import asdict
import json
import os
from pathlib import Path
import subprocess
import sys

from .models import Evidence, ExtractedRecipe, ExtractionReport, RetrievedPage
from .settings import ExtractionLimits


def _recipe(record):
    evidence = tuple(Evidence(key, value, location, tuple(groups))
                     for key, value, location, groups in record["evidence"])
    return ExtractedRecipe(record["method"], record["confidence"], evidence,
                           tuple(record["missing"]), tuple(record["warnings"]))


def extract(page: RetrievedPage, limits=None) -> ExtractionReport:
    limits = limits or ExtractionLimits.load()

    def report(recipes=(), warnings=()):
        return ExtractionReport(page.requested_url, page.final_url, page.redirects,
                                page.retrieved_at, recipes, warnings)

    if len(page.body) > limits.html_bytes:
        return report(warnings=("HTML size limit exceeded",))
    if page.content_type.split(";")[0].strip().lower() not in ("text/html", "application/xhtml+xml"):
        return report(warnings=("unsupported page type",))

    worker = Path(__file__).resolve().with_name("_extract_worker.py")
    command = [sys.executable, "-I", "-B", str(worker), json.dumps(asdict(limits))]
    environment = {key: os.environ[key] for key in ("SystemRoot", "WINDIR") if key in os.environ}
    try:
        result = subprocess.run(command, input=page.body, stdout=subprocess.PIPE,
                                stderr=subprocess.DEVNULL, shell=False, env=environment,
                                timeout=limits.seconds, check=True)
        data = json.loads(result.stdout)
        return report(tuple(_recipe(r) for r in data["recipes"]), tuple(data["warnings"]))
    except subprocess.TimeoutExpired:
        return report(warnings=("extraction timed out",))
    except (OSError, subprocess.CalledProcessError, ValueError, KeyError, TypeError):
        return report(warnings=("extraction worker failed",))
