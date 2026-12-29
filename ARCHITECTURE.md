# Architecture

## Current foundation

Markdown is the source of truth. Each recipe has one category path and
uses tags for other classifications. The wiki can be copied independently.
Configuration, templates, tests and vendored tools live outside it.

agent/index.py parses YAML 1.2 mappings with ruamel.yaml, rejects duplicate
keys and builds expected navigation from recipe metadata in memory. It retains
the exact root header. agent/validate.py checks the local profile and compares
the expected indexes with disk. The CLI then runs the unchanged upstream
validator in a separate process using its PyYAML dependency. pytest exercises
temporary bundles. The upstream okf-generate and okf-consume skills are useful
authoring and discovery references. Only the standalone validator is needed.

## Planned workflow

The Windows launcher and GitHub Actions will share agent/main.py. A router
will translate requests into validated operations. Capture will search only
on request, prefer JSON-LD, evaluate up to eight candidates by default and
propose at most two. Audit will read wiki independently and write evidence
and resolution history under reports/audits. Refinement will consume open
findings and propose bounded, low-risk changes. Substantive edits require
evidence and explicit approval.

Stage proposals outside approved knowledge. Apply path and change restrictions,
shared validation and incremental audit before opening a pull request.
Block confirmed high or critical defects affecting the proposal. Escalate
uncertain findings to reviewers. Use request IDs and content hashes to avoid
loops and retries that duplicate work. Only humans approve merges.

Future dependencies include the OpenAI API, Beautiful Soup and Pillow. Introduce
them when used. Keep prompts, queue, state and automation outside wiki.

## Limits and risks

Phase 1 assumes a local checkout and template-style inline Markdown links.
Checks do not prove cooking accuracy, URL accessibility, image rights or safety.
Image checks cover names, references, provenance and WebP signatures only.
Reference-style links, anchor targets and semantic duplicates are outside these
checks. URL syntax validation cannot authorize a network fetch. Before enabling
web access enforce destination, redirect, timeout and download limits. Before
automation enforce diff permissions, secret scanning and concurrency controls.
