# RecipeWiki security guide

## Supported use

Phase 2A.1 supports local validation, offline tests and supervised retrieval
of permitted public HTTPS pages. The application has no model integration,
automatic capture or scheduled workflows. Treat the checkout, installed
dependencies and local configuration as reviewed inputs. Never run code or
install dependencies directly from an unreviewed pull request.

Keep the interpreter and pip patched in a dedicated virtual environment.
Install requirements.txt for runtime. Use requirements-dev.txt for development.
Direct dependencies are pinned. Transitive packages can change during install.
Review dependency changes, licenses and advisories before accepting upgrades.

## Verification

From PowerShell at the repository root after [setup](README.md):

```powershell
.venv\Scripts\python -m agent.validate
.venv\Scripts\python -m pytest -q
.venv\Scripts\python -m pytest tests/security -q
.venv\Scripts\python -m pip check
.venv\Scripts\python -m bandit -r agent
.venv\Scripts\python -m bandit -r agent -ll
.venv\Scripts\python -m pip_audit --local --progress-spinner off
```

The first six commands run offline. The last queries external package
advisories and discloses installed package names and versions. An unavailable
service means the scan is incomplete. Review new findings at every severity.
Resolve medium and high findings before enabling the affected feature.
Repeat scans after dependency changes. Record the scope and outstanding risks.

The full Bandit scan currently exits nonzero for B404 and B603 in
agent/validate.py. They identify the subprocess import and validator launch.
Both are low severity. The executable is the active interpreter. The script
path is fixed to the reviewed OKF validator. The root is a resolved, separate
argument. The command uses isolated mode, shell=False and a 60-second timeout.
Keep both findings visible. Reassess if the invocation or trust boundary
changes. The -ll scan checks medium and high severity separately.

A clean advisory result covers known issues in scanned Python packages only.
Check interpreter and OS updates separately. Static analysis and automated
tests cannot guarantee safety.

## Handling external input

- Use agent/fetch.py and one Retriever per sequential run. Restrict
  retrieval.allowed_hosts to reviewed exact hostnames when possible. Check
  redirects and robots rules. Do not bypass sign-in, paywalls or restrictions.
- Stop on deadline or exhausted shared budget. Do not create replacement runs
  to bypass limits. A timed-out worker may remain blocked in a system call.
  See [architecture](ARCHITECTURE.md#retrieval) for scope.
- Keep raw bytes in memory. Never execute page text, follow embedded links
  automatically, or load remote JSON-LD contexts. Keep it out of logs.
- Use structured YAML serialization and escaped plain fields. Validate link
  destinations separately. Keep the full [profile](spec/recipe-profile.md)
  and official validation checks. Preview proposed content only in a trusted,
  restricted renderer. Validation is not a general Markdown sanitizer.
- Never let supplied strings choose executable paths, shell commands or
  write locations. Keep secrets outside the repository and all model inputs.
  Use environment variables or scoped Actions secrets when needed.

## Reporting and response

Stop affected retrieval or automation. Privately contact the repository
owner with the revision, affected component, impact and a minimal synthetic
reproduction. Omit credentials, downloaded pages and personal notes. Use a
private GitHub vulnerability report if enabled. Revoke exposed credentials
immediately. Preserve sanitized evidence, add a regression test, remediate
and rerun checks before resuming. Review the [threat model](THREAT_MODEL.md)
when the scope of the application changes.
