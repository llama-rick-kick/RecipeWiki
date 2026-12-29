# RecipeWiki

Browse the [personal recipe collection](wiki/index.md) or its [change log](wiki/log.md).
Only the wiki directory is the portable OKF bundle. The two invented examples in
[tests/fixtures](tests/fixtures) use reserved example URLs and are for testing only.

## Windows setup

Run in PowerShell from the repository root with Python 3.12 or newer.
Development was tested with Python 3.14.3.

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m agent.validate
.venv\Scripts\python -m pytest -q
```

After setup both checks run offline. Validation reports profile failures first.
After those pass it runs the official validator in strict mode. Either failure
returns a nonzero exit code. To check only upstream rules run
` .venv\Scripts\python spec/validate.py wiki --strict `.

## Phase 2A retrieval

The application can retrieve a specific public HTTPS page in memory. Search,
recipe extraction, capture, the launcher and scheduled jobs are still planned.
There is no API key requirement for retrieval. No website is contacted on startup.

For an authorized manual check, run this in PowerShell. Replace the example URL
with a permitted page. This command contacts the site and prints only the size.

```powershell
.venv\Scripts\python -c "from agent.fetch import Retriever; print(len(Retriever().fetch('https://example.org/').body))"
```

Create one Retriever per sequential run. Call fetch(url) for each candidate.
Catch RetrievalError from agent.urls and inspect reason and status. A rejected
page can be skipped. Stop the run when the shared request budget runs out.
Check the site's terms before use. A successful download gives no reuse rights.

[Settings](config/settings.yaml) default to 24 attempts per run, three redirects
per page, one retry after one second per request, a 10-second socket timeout
and 2 MiB per HTML response. See [retrieval limits](ARCHITECTURE.md#retrieval)
for network restrictions. Neither downloads nor credentials belong in Git.

See the [recipe profile](spec/recipe-profile.md), [architecture](ARCHITECTURE.md),
[operating instructions](AGENTS.md) and [roadmap](ROADMAP.md).
