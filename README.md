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

Phase 1 provides read-only checks and index generation in memory. No API key,
launcher, live capture or scheduled jobs are needed or implemented yet.

See the [recipe profile](spec/recipe-profile.md), [architecture](ARCHITECTURE.md),
[operating instructions](AGENTS.md) and [roadmap](ROADMAP.md).
