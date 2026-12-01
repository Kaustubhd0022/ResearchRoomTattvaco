
# Implementation Review — Milestone 5: Evidence Centre

**Date:** 2026-11-29 · **Version:** 0.5.0

## 1. What was implemented?

- Source classification and access status.
- Evidence capture with required locators.
- Manual and AI-extracted claims.
- Claim–evidence relationships with automatic citations.
- Verification statuses governed by enforced rules.
- An advisory AI support check.
- A citation audit that separates existence from correctness.
- Contradiction tracking.
- A deterministic, versioned Markdown dossier.

Together with Milestones 1–4, this completes the MVP acceptance criteria in spec §01.6, items 1–10.

## 2. What is genuinely working?

**End to end in a real browser,** against live Groq, on a scratch database. The source used was a clearly labelled synthetic test document, so no text was attributed to a real work.

1. The source was classified as *full text accessible*, with a reason. The change is audited with before and after values.
2. An excerpt was recorded with locator *page 1*.
3. **AI extraction** returned two claims, each with a verbatim basis and **attribution kept**: "According to the harbour clerk's later recollection, ships probably left…" and "He also complained that…".
4. Both were imported as *AI-extracted · pending review*, each with a citation.
5. **AI second opinion** returned *supports*, with a rationale quoting the excerpt, labelled advisory.
6. One claim was verified as *supported · medium*, with a rationale.
7. The **citation audit** passed with one note (single source).
8. **Dossier v1** was saved. The verified claim carries its footnoted citation; the unreviewed claim sits under *Open claims — not verified*; the accepted plan is labelled AI-drafted.

**Live evaluation:** all 14 cases passed in one run.

**The rules a user cannot get around** (each one is tested):
- *Supported* without located supporting evidence is refused.
- *Supported* while contradicting evidence is linked is refused, with a prompt to use *disputed*.
- *Disputed* without evidence on both sides is refused.
- A contradiction link without a point-of-disagreement note is refused.
- A confidence rating without a rationale is refused.
- Evidence from a source not registered to the research is refused.
- The AI never changes a claim's status or a link's relationship.

## 3. Which tests were executed?

**Default suite:** 256 tests, all offline. 34 are new.

| File | Covers |
|---|---|
| `tests/integration/test_evidence_service.py` (13) | Classification audit, evidence constraints, citations from metadata, duplicate links, every verification rule, evidence survives withdrawal, cross-session protection, views |
| `tests/integration/test_ai_assist_and_audit.py` (13) | Verbatim-basis matching, unfounded basis flagged, AI import (pending, linked, cited, usage-linked), advisory support check, audit warnings and critical failures, AI disagreement, dossier sections and escaping, versions, critical banner |
| `tests/integration/test_evidence_ui.py` (6) | Empty workspace; record → claim → refused verification → link → verify → audit; contradiction note required; classification reason required; AI extraction and import with a fake model; dossier compile and save |
| `tests/unit/test_openai_client.py` (+2) | Bounded retry for provider JSON-generation failures; ordinary 400s still not retried |

**Live suite:** 14 tests: planner 5, extraction 3, support 4, version checks 2.

## 4. Which tests passed or failed?

All 256 offline and all 14 live tests pass.

What the live evaluation caught along the way:
- **`claim_extraction` v1** paraphrased its "verbatim" basis, and extracted a claim from front matter ("Chapter three…").
- **v2** dropped attribution, turning "He also complained that the customs house was badly run" into the bare fact "The customs house was badly run". My first check for this was itself wrong: it matched "he " inside "the". I fixed the check, which confirmed the failure, and wrote **v3**, which keeps attribution in repeated runs.
- **Provider transients.** In a full run Groq once returned *400 Failed to generate JSON* on a long plan. That's now retried once. A run of 14 back-to-back calls also hit Groq's rate limit; that is a usage limit, and the error is reported clearly.

Smaller defects fixed during development:
- `st.page_link` broke pages when they ran outside the full navigation, so it was replaced with a caption.
- The audit had a no-op placeholder for retracted sources. It was replaced with a real check, backed by a new `source_retracted` field on evidence.
- `updated_at` was being set with an SQL expression, which loses the timezone on SQLite. It now uses a UTC datetime.

## 5. What remains incomplete?

- **Full-text import** (PDF, DOCX) with page-level chunks and locators: Milestone 6. Evidence is typed or pasted by the researcher today.
- **Editing and unlinking** (CF-10). Links and claim text are append-only; corrections are made by re-verifying or withdrawing. That is deliberate for auditability, but it's limiting.
- **Source dependency** tracking, i.e. shared origins (CF-01), and the **weighted source-quality score** (CF-02).
- **PDF and DOCX dossier export** (CF-11). Footnotes render as plain text in the in-app preview, though they are correct Markdown in the download.
- **Spend cap** (CF-09). Users now trigger several AI operations, so this is more pressing.

## 6. Architectural changes and decisions

- **Rules live in the service layer** (`evidence_service`), not in the UI. The page only displays `RuleViolation` messages. This satisfies the spec's requirement that enforcement not be "only hidden in the UI".
- **Citations are derived, not typed.** They are generated from source metadata plus the evidence locator when a supporting link is made, so they cannot contain invented details.
- **The AI is advisory everywhere.** Extracted claims start *pending review*; support checks are stored beside the human judgement, never replacing it; the dossier is assembled without AI.
- **Anti-fabrication checks are done in code, not only in prompts.** The verbatim-basis check catches paraphrase or invention that the prompt failed to prevent, as the live evaluation demonstrated.
- **Prompt changes go through evaluation.** Each prompt bump came with a dataset version bump and a re-run. The lock file prevents silent prompt edits.
- **A targeted transient retry** sits in the client, limited to one provider error code, rather than blanket retries on 400.

## 7. Risks identified

- **Over-trusting AI extraction.** Attribution and hedges are now checked, but only on a small synthetic dataset. Real excerpts are messier. Mitigations: verbatim basis shown, pending-review default, and an audit trail.
- **Copyright.** The excerpt cap and the "short quotations" guidance reduce the risk, but researchers could still paste copyrighted passages across many records. Legal guidance is needed for production use.
- **Groq limits.** Interactive use triggers several model calls (plan, extraction, support checks). Rate limits are likely on the current tier.
- **The access status is self-declared.** "Full text accessible" is whatever the researcher records. The audit trusts it, though every change is audited with a reason.

## 8. Next milestone

**Milestone 6: Document intelligence.**
- PDF (PyMuPDF) and DOCX (python-docx) upload, attached to a registered source.
- Text extraction and chunking with page and section numbers.
- Evidence selected from a chunk, with its locator filled in automatically.
- `documents` and `document_chunks` already exist in the schema.
