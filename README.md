# RecipeWiki

Browse the [personal recipe collection](wiki/index.md) or its [change log](wiki/log.md).
Only the wiki directory is the portable OKF bundle. The two invented examples in
[tests/fixtures](tests/fixtures) use reserved example URLs and are for testing only.

## Windows setup

Run in PowerShell from the repository root with Python 3.12 or newer.
Use a patched interpreter. The local tests used Python 3.14.3.
For runtime-only installations use requirements.txt. The development setup
below includes pytest and the two security scanners.

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install --upgrade pip
.venv\Scripts\python -m pip install -r requirements-dev.txt
.venv\Scripts\python -m agent.validate
.venv\Scripts\python -m pytest -q
```

After setup both checks run offline. Validation reports profile failures first.
After those pass it runs the official validator in strict mode. Either failure
returns a nonzero exit code. To check only upstream rules run
` .venv\Scripts\python spec/validate.py wiki --strict `.

## Security checks

Read [SECURITY.md](SECURITY.md) and the [threat model](THREAT_MODEL.md)
before enabling external input. Run these checks from the repository root.

```powershell
.venv\Scripts\python -m pip check
.venv\Scripts\python -m bandit -r agent
.venv\Scripts\python -m pip_audit --local --progress-spinner off
```

Bandit runs offline and reports four reviewed low-severity subprocess findings.
The advisory check needs internet access and sends package names and versions.
It does not check the Python interpreter. Keep the virtual environment dedicated
to RecipeWiki. See the security guide for interpreting results.

## Retrieval

The application can retrieve a specific public HTTPS page in memory. Search,
automated capture, the launcher and scheduled jobs are still planned.
There is no API key requirement for retrieval. No website is contacted on startup.

For an authorized manual check, run this in PowerShell. Replace the example URL
with a permitted page. This command contacts the site and prints only the size.

```powershell
.venv\Scripts\python -c "from agent.fetch import Retriever; print(len(Retriever().fetch('https://example.org/').body))"
```

Create one Retriever per sequential run. Call fetch(url) for each candidate.
Catch RetrievalError from agent.urls and inspect reason and status. Stop on
a deadline or exhausted run budget. Discard the instance after a timeout.
Check the site's terms before use. A successful download gives no reuse rights.

[Settings](config/settings.yaml) default to 24 attempts per run, three redirects
per page, one retry after one second per request, a 10-second socket timeout
and 2 MiB per HTML response. A run allows 16 MiB of response bodies, eight
attempts per host, 30 seconds per page and 120 seconds overall. Set
retrieval.allowed_hosts to an exact list such as [example.org] to limit sites.
An empty list allows any host that passes the network policy. See [retrieval limits](ARCHITECTURE.md#retrieval)
for network restrictions. Neither downloads nor credentials belong in Git.

See the [recipe profile](spec/recipe-profile.md), [architecture](ARCHITECTURE.md),
[operating instructions](AGENTS.md) and [roadmap](ROADMAP.md).


## Phase 2B extraction

Run a local example from PowerShell after installing the dependencies:

```powershell
@'
from datetime import UTC, datetime
from pathlib import Path
from agent.extract import extract
from agent.models import RetrievedPage

url = "https://example.org/loaf"
body = Path("tests/fixtures/html/structured.html").read_bytes()
page = RetrievedPage(url, url, (), datetime.now(UTC), "text/html", body)
report = extract(page)
print(report.status, len(report.recipes), report.warnings)
for recipe in report.recipes:
    print(recipe.method, recipe.confidence, len(recipe.ingredients), len(recipe.steps))
'@ | .venv\Scripts\python -
```

Expected output includes one high-confidence JSON-LD record, three ingredients
and two steps. This example runs offline. For a permitted page already obtained
with Retriever, pass its RetrievedPage directly to extract. No automatic search,
model calls, image downloads or wiki writes occur.

Check report.warnings and each recipe's warnings and missing fields. A failed
report has no candidates. Low confidence needs review. Use recipe.evidence to
inspect the source field, text, location and group labels. Call recipe.values
with a field such as "author", "yield" or "tip" to get all matching strings.
Do not print untrusted text or URLs directly to a terminal.

Supported inputs are UTF-8 HTML with embedded Recipe JSON-LD, simple microdata
or identifiable English lists. Dynamic or ambiguous pages can fail or return
partial evidence. See [extraction design](ARCHITECTURE.md#extraction).
