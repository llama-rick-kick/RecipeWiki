# Architecture

## Current foundation

Markdown is the source of truth. Each recipe has one category path and
uses tags for other classifications. The wiki can be copied independently.
Configuration, templates, tests and vendored tools live outside it.

agent/config.py owns the repository root and loads settings and categories.
Discovery and validation share this loader without routing discovery through
wiki navigation. agent/security.py parses YAML 1.2 mappings with ruamel.yaml
and rejects duplicate keys. agent/index.py builds navigation in memory and retains
the exact root header. agent/validate.py checks the local profile and compares
the expected indexes with disk. The CLI then runs the unchanged upstream
validator in a separate process using its PyYAML dependency. pytest exercises
temporary bundles. The upstream okf-generate and okf-consume skills are useful
authoring and discovery references. Only the standalone validator is needed.

## Retrieval

One Python application shares small modules. Phase 2A uses standard-library
networking. The immutable SearchResult and RetrievedPage in agent/models.py
separate search snippets from untrusted response bytes, original URL, normalized
destination, redirect targets, UTC retrieval time and content type. Only robots
rules are cached, per host for one sequential run. No persistent page cache.

agent/urls.py preserves query order and trailing slashes on requests. Its
source_key function powers profile duplicate checks and folds default ports.
A source URL can be valid metadata even when retrieval policy rejects it.

agent/settings.py loads limits from YAML. agent/fetch.py accepts ASCII DNS
hostnames over HTTPS on 443. Each connection checks all returned IPv4 addresses
and connects directly to the first checked address with the hostname retained
for TLS and Host. No proxy, cookies, credentials, IP literals or IPv6 transport.
Redirects repeat the checks. The request budget includes DNS failures, robots,
redirects and retries. TLS errors, rate limits and Retry-After stop retries.
The socket timeout is per operation. Retriever starts a monotonic run clock
at construction. Each fetch waits on a single daemon worker for the smaller
of the page deadline and remaining run time. Expiry stops further work on
that instance. A blocked OS call can finish later. The worker checks expiry
before connecting, after TLS, between body reads and before new attempts.
A Retriever supports one caller and one page at a time.

Host counters cover attempts including robots, retries and redirects. An
optional exact hostname list is checked before DNS on every attempt. Count
response body chunks against the run budget even on rejected pages. A body
without a declared length that reaches the exact remaining budget is rejected
conservatively. Headers and wire overhead are outside this counter.

The standard robots parser handles simple rules. Missing policies (404/410)
allow access. Unavailable or redirected policies, wildcard path rules, and
applicable delay or rate directives can prevent access. This is conservative
and does not implement every robots dialect. Check site terms separately.
Only identity-encoded HTML/XHTML is accepted for pages. Add permitted image
handling here in Phase 3. Use network egress controls as additional protection
before unattended deployment.

## Local validation and serialization

agent/security.py supplies field limits and context-specific output helpers.
The profile reader checks size and terminal controls before parsing. It
inspects YAML events before safe loading. The frontmatter writer checks a
round trip. Index generation renders plain labels and verifies relative path
components before walking parent directories. The root header is retained.
Profile checks precede the pinned validator, launched with the current Python
in isolated mode, a fixed command, no shell and a 60-second timeout.
See [security policy](SECURITY.md) and [trust boundaries](THREAT_MODEL.md).

## Extraction

agent.extract.extract accepts one immutable RetrievedPage. The caller keeps
the requested and final URLs, redirects and retrieval time. It validates size
and media type and launches agent/_extract_worker.py in a fresh interpreter.
Only limits and body bytes cross into the worker. The worker uses
agent/_parser.py to parse UTF-8 with Beautiful Soup and Python's html.parser.
It returns JSON records through stdout. The parent builds immutable
ExtractionReport, ExtractedRecipe and Evidence objects in memory.

The JSON-LD pass inspects objects, lists, nested nodes and @graph, skipping
@context. It recognizes Recipe, ordered steps, named sections and text tips.
It never resolves linked objects or fetches a remote context. Each record
is independent. Locations identify the block and source path, or the HTML
scope and element ordinal. Groups retain ordered section names. JSON strings
are decoded and trimmed. Multiline instructions split into nonempty lines.
HTML extraction decodes entities and normalizes text boundaries. Quantities,
units, temperatures and timing text receive no conversions or rewriting.

The HTML pass recognizes itemprop fields, recipe cards, articles and simple
English headings with lists. It can replace a single incomplete structured
record with a complete matching HTML record. A conflicting, complete HTML
alternative lowers confidence. Fields from the alternatives are never spliced.
Multiple JSON-LD records stay separate. Some repeated HTML sections and
nested scopes are skipped to reduce ambiguity. Canonical URLs describe the
page and remain separate from each record's claimed source URL.

High means structured data with title, ingredients and steps and no record
warning. Medium means a complete HTML record. Low means incomplete or flagged.
Failed means no usable record or a controlled worker failure. Page warnings
are independent. These checks cannot establish culinary accuracy, authenticate
a source or detect every cross-recipe ambiguity. Keep raw evidence untrusted.

## Planned workflow

Keep search replaceable. Normalize and remove known or repeated URLs before
retrieval. Use the deterministic extraction boundary above. Add bounded model fallback
only for remaining gaps, requiring evidence and review of uncertain results.
Report extraction confidence (high, medium, low, failed) separately from quality
scores. Use short-lived in-memory caching only where permitted. Centralize model
selection, structured outputs, retries and cost budgets in agent/llm.py when
model integration begins.

Create the curated Recipe separately. AuditFinding will carry independent
evidence, severity and confidence. Audit must recheck the source without
trusting Capture conclusions. Introduce repository write operations only
when staging becomes necessary.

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

Future dependencies include the OpenAI API and Pillow. Introduce
them when used. Keep prompts, queue, state and automation outside wiki.

## Limits and risks

Phase 1 assumes a local checkout and template-style inline Markdown links.
Checks do not prove cooking accuracy, URL accessibility, image rights or safety.
Image checks cover names, references, provenance and WebP signatures only.
The profile rejects common raw HTML and reference definitions. The inline
link checker is limited to template syntax. It cannot sanitize arbitrary
Markdown or verify anchors and semantic duplicates. Retrieval cannot establish accuracy or publication rights. Before
automation enforce diff permissions, secret scanning and concurrency controls.
