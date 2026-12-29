# RecipeWiki threat model

## Assets and boundaries

Protect the user's workstation and network, private recipe notes, approved
wiki history, source fidelity, future API credentials and spending limits.
Assume a malicious site can control redirects, timing, DNS responses and
every byte of a response. A contributor or generated document can supply
malformed data. A compromised local interpreter or trusted checkout is
outside the current application boundary.

Current data flow:

```text
Reviewed settings + requested URL
  -> URL policy -> robots and pinned HTTPS -> untrusted RetrievedPage in memory
  -> explicit extraction call -> temporary worker -> untrusted JSON evidence

Local wiki -> bounded profile reader -> expected indexes in memory
  -> pinned OKF validator -> diagnostics
```

Extraction cannot publish to the wiki. Future model results, source URLs,
metadata, image references and generated files remain untrusted until checked.
Approval of a recipe never grants the contents permission to run code.

## Current controls and remaining exposure

| Threat | Implemented control | Residual risk |
| --- | --- | --- |
| Internal network access | Public IPv4 filtering, pinned TLS, redirect rechecks and optional exact hosts | Special routing or a public endpoint may reach sensitive services. Add independent egress controls before unattended use. |
| Resource exhaustion | Per-host and total attempts, byte ceilings, socket timeout and caller deadlines | Headers and transport overhead are outside the body budget. A blocked worker can outlive a timeout. |
| YAML injection | Safe loader, bounded input and nesting, no explicit tags or anchors, checked serialization | Parsing runs in process. Only use reviewed checkouts. |
| Markdown and terminal injection | Plain-field checks, escaped index fields, slug checks, limited inline links, control filtering | Other Markdown dialects and untrusted renderer extensions need separate review. |
| Local file access | Profile rejects symbolic links, junctions and out-of-bundle link targets | No protection against concurrent malicious local filesystem changes. |
| Command injection | Fixed validator and extraction commands with separate arguments | Review the vendored script and Python environment before running. |
| Dependency compromise | Pinned direct requirements, Bandit and pip-audit | Unknown vulnerabilities and package provenance require human review. |

## Phase 2B parser boundary

Assume pages can contain embedded instructions, misleading ingredient lists,
deep containers and multiple conflicting recipes. The extraction worker uses
bounded parsing, inert HTML, local JSON decoding, a minimal environment and
a termination timeout. No browser, tool invocation from page text, remote
context resolution or secondary retrieval is part of parsing. Untrusted
strings can survive as evidence. HTML fallback skips containers with repeated
recognized ingredient or instruction headings across h1 through h6.
Hidden CSS, misleading markup and semantic
conflicts can evade heuristic checks. A compromised parser would still have
the user's OS permissions. Review [limits](SECURITY.md#extraction-limits).

## Required review before new capabilities

- **2C models.** Keep webpage content separate from trusted instructions. Use
  strict output schemas, budgets and evidence checks. Deny models credentials,
  file access and shell execution. Test indirect prompt injection.
- **3 capture.** Verify photo permissions before retrieval. Limit decoded image
  dimensions and file types. Generate paths locally, stage writes, enforce a
  diff allowlist and validate rendered output before review.
- **4–6 audit, refinement and routing.** Preserve read-only audit access, redact
  reports and protect notes and quantities. Route only validated operations.
- **7–8 automation and release.** Minimize token permissions. Separate untrusted
  changes from jobs with secrets. Check workflow inputs, concurrency, secret
  scanning and human approval. Reassess the deployment environment.

See [SECURITY.md](SECURITY.md) for checks and reporting. These planned controls
are acceptance criteria for later phases.
