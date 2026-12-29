# RecipeWiki roadmap

1. **Foundation complete.** Pinned OKF, profile, template, categories,
   in-memory indexes, offline validation and representative fixture tests.
2. **Discovery and extraction**
   - **2A complete.** Immutable search and retrieval data, settings,
     URL identity, pinned HTTPS connections, access rules, budgets and offline tests.
   - **2A.1 complete.** Security and threat model, deadlines, cumulative
     and per-host budgets, optional host restrictions, bounded profile input,
     safe serialization helpers, security regression tests and development scans.
   - **2B implemented locally.** Bounded worker, Recipe JSON-LD, HTML fallback,
     grouped evidence, source provenance and extraction confidence. Offline
     tests cover malformed input, conflicting fields, multiple recipes, process
     limits and untrusted instructions. No automatic publication.
   - **2C next.**** Prompt-driven OpenAI search behind a replaceable interface,
     source preferences, early deduplication, usage budgets, short-lived permitted
     caching, evidence-backed LLM fallback and read-only preview. Verify with
     mocked services, repeated URLs, exhausted limits and prompt injection.
3. **Capture.** Scoring, classification, attribution, image handling and duplicate
   checks. Test zero to two results and preservation of quantities and steps.
4. **Audit.** Read-only integrity, source and health checks with evidence,
   confidence, severity and persistent findings. Verify bundle isolation.
5. **Refinement.** Bounded fixes and review flags. Prove personal and substantive
   content remains unchanged.
6. **Coordination.** Queue, retries, dry runs, incremental checks, Windows launcher
   and plain-language routing. Exercise the full lifecycle offline.
7. **Automation.** Manual and scheduled Actions, serialized proposals and human
   PR review. Verify permissions and failure handling in GitHub.
8. **Release verification.** Installation, troubleshooting, examples and
   end-to-end checks. Maintain documentation and tests throughout.


## Security acceptance criteria for every phase

Review [trust boundaries](THREAT_MODEL.md), add relevant offline regression
tests and run the checks in [SECURITY.md](SECURITY.md). Document exceptions
and residual risks. Review changes to dependencies and privileges separately.
Before unattended retrieval add independent egress controls. Before model use
test prompt isolation and strict output schemas. Before persistence enforce
path and diff restrictions, escape generated fields and preserve human review.
Before automation restrict workflow permissions and scan for secrets.
