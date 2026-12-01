# Implementation Review — Milestone 4: Research Engine

**Date:** 2026-11-27 · **Version:** 0.4.0

## 1. What was implemented?

- Research session persistence: create, validate, reopen.
- Project creation.
- An AI research planner with versioned, reviewable, provenance-linked plans and an integrity guard.
- A source provider interface.
- An OpenAlex connector, whose access terms were verified before it was built.
- Source normalisation and registration, with provenance and de-duplication.
- Audit trail entries for every create and review action.
- A source registry seed.
- A live evaluation harness for the planner.

## 2. What is genuinely working?

Verified live on 2026-11-27, in a real browser, against Groq and OpenAlex (using a scratch database):

1. The Research Studio form created a session, and the URL updated to `?session=1`.
2. **Generate research plan** called Groq `openai/gpt-oss-120b` and stored plan v1, labelled *AI-generated · Unreviewed*, with zero integrity warnings.
3. **Accept plan** set the plan to Accepted and the session to In progress, and the workflow stepper advanced.
4. The plan's search themes appeared as one-click buttons. Searching one returned *10 of 18,196* OpenAlex matches and reported the remaining budget as $0.098.
5. **Add to research** registered the work. It is stored as `metadata_available` and `unclassified`, with provenance covering the query, time, OpenAlex ID, "work itself has not been inspected", open-access URL and licence (`cc-by-nc-nd`).
6. The audit log holds, in order: session created, plan generated, plan accepted, source registered, source linked.

Planner benchmark (`pytest -m live tests/evaluation`): **5/5 passed**. Every plan was free of citation-like content, had at least two items in each list, used short keyword search themes, raised uncertainties for contested topics, and raised sensitivity notes for sensitive topics.

## 3. Which tests were executed?

**Default suite:** 222 tests, all offline. 49 are new; one obsolete Milestone 2 test was removed.

| File | Covers |
|---|---|
| `tests/unit/test_openalex.py` (12) | Normalisation from a fixture shaped on the live response, request parameters, no email sent, API key, keyless notice, retries, budget exhaustion, 403 not retried, malformed body, Retry-After cap, abstract reconstruction, DOI normalisation |
| `tests/unit/test_research_inputs.py` (13) | Input cleaning and validation, all six integrity-guard patterns, nested fields |
| `tests/integration/test_research_service.py` (10) | Session and project creation, audit, unknown project, plan generation with a fake LLM, versioning, flagged-not-hidden, failed generation stores nothing, accept and reject transitions, defaults for existing rows |
| `tests/integration/test_source_service.py` (8) | Provenance, honest access status, de-duplication by ID and by DOI, sharing across sessions, retraction, missing session, audit, registry seed |
| `tests/integration/test_app_smoke.py` (+5) | Form creates a session, validation message, reopen from URL, search and add through the UI with a fake provider, project creation |
| `tests/integration/test_migrations.py` | New tables; no drift; downgrade and upgrade across `0003`; PostgreSQL offline DDL including the seed row |

**Live suite:** 6 tests (marker `live`): the dataset/prompt version check plus 5 benchmark cases.

## 4. Which tests passed or failed?

All 222 default tests and all 6 live tests pass. Issues found and fixed during the milestone:

- **Migration (autogenerate gaps).** Autogenerate produced NOT NULL columns with no server default, which fails on existing rows, and missed the new CHECK constraint. Both were fixed by hand.
- **Migration (downgrade).** Downgrade failed because the naming convention was applied twice; fixed with `op.f()`. Up, down and up again now work.
- **Migration (PostgreSQL).** The registry seed used `bulk_insert` with JSON, which can't render as PostgreSQL SQL. It was caught by the PostgreSQL offline test and replaced with a portable parameterised `INSERT`.
- **Layering.** `research_service` imported a UI helper, which was removed.

## 5. What remains incomplete?

- **Retrieval of full text,** evidence extraction, claims and verification (Milestones 5–6). Registered sources stay at "metadata only" until then.
- **Crossref** (CF-08). Deferred, because its higher-limit (polite) access requires sending an email address, which needs your approval.
- **Source classification** (primary, secondary and so on) is manual and not yet editable in the UI; it comes with the Evidence Centre in Milestone 5.
- **Search results are not cached.** Each search spends OpenAlex budget, and results live only in the browser session.
- **Structured registry fields** (CF-05) are still free text in `terms_notes`.

## 6. Architectural changes and decisions

- **Plans are AI output, not research.** They are stored separately (`research_plans`) from claims and evidence, carry `is_ai_generated` and a review status, and link to the exact usage-log row (model, prompt version and hash).
- **Integrity issues are flagged, not removed.** Silently editing model output would hide what the model actually produced; the reviewer sees both the content and the warning.
- **Honest source states.** Registration never sets `full_text_accessible` or a source type. Those require inspection and judgement.
- **De-duplication is global, membership is per session.** A source row is shared, and `session_sources` records which research found it and with which query.
- **OpenAlex over Crossref first.** OpenAlex's data is CC0, it needs no key, and it needs no personal data. Crossref's polite pool needs an email address.
- **Injectable HTTP and LLM clients.** Every external call is testable offline. Live checks are explicit and opt-in.

## 7. Risks identified

- **OpenAlex keyless budget.** $0.10/day is shared per network, about 100 searches. Heavy use or a shared office network will exhaust it. A free key raises the budget to $1/day.
- **Planner latency.** 3–13 s per plan on Groq, with no streaming yet. The UI shows a spinner.
- **The integrity guard is pattern-based.** It catches common citation forms. It cannot detect a plausible-sounding but invented institution or collection named in plain words. Human review of plans remains required (spec ADR-009).
- **Groq tier limits** may throttle deep-investigation plans, which run to about 1,800 output tokens.

## 8. Next milestone

**Milestone 5: Evidence Centre.** It covers:
- Creating claims and attaching evidence with exact locators.
- Supports, contradicts, contextualises and partially-supports links.
- Verification statuses with a rationale.
- Source classification.
- Citation audit, checking existence and support separately.
- Contradiction tracking.
- The first Markdown dossier.
