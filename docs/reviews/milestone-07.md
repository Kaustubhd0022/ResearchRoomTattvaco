# Implementation Review — Milestone 7: Knowledge Library

**Date:** 2026-12-01 · **Version:** 0.7.0

## 1. What was implemented?

Spec Milestone 7:
- A dossier library with a viewer and a version comparison.
- Unified search with filters.
- Browsing of sources and claims.
- Project organisation.

Carried-forward items closed:
- **CF-10:** claim editing and unlinking.
- **CF-01:** source dependencies and the independent-origin audit.
- **CF-02:** source-quality assessments.

## 2. What is genuinely working?

**In a browser, on the scratch database with data from earlier milestones:**
- Searching "August monsoon" returned 5 results across four types: a claim (marked AI-extracted, pending review), evidence with locators (`page 214 (PDF page 1)`, `page 1`), a document passage, and the dossier.
- Each result showed its research context, with highlighted terms.
- The Dossiers tab opened v1, with download and comparison controls.

**Through UI tests (AppTest) and service tests:**
- **Search:** it searches every content type. Every word must match. It is safe against `%`, `_` and `' OR 1=1 --`. Filters work by project and research, and passages appear only when there's a query.
- **Dossier comparison:** after a claim was reworded, the v2-vs-v1 diff shows the new wording, and the volatile header line is ignored.
- **Projects:** research added to and removed from a project, status changed, all audited.
- **Unlinking:** removing a duplicate supporting link is allowed. Removing the last supporting link of a *supported* claim is refused, with "Change the claim's status first". The evidence row survives in both cases.
- **Editing:** rewording a supported claim reset it to *pending review*, cleared its confidence and rationale, and logged the old wording.
- **Shared origins:** two supporting sources count as independent until one is recorded as *repeating* the other; the audit then warns "share one origin". Origin groups also connect through a third source outside the research.
- **Quality:** assessments enforce the spec's ranges and need a rationale. History is kept, and the latest total shows on the source card.

## 3. Which tests were executed?

**Default suite:** 300 tests. 18 are new.

| File | Covers |
|---|---|
| `tests/integration/test_library_m7.py` (13) | Search across types with every word required; filters; injection and wildcard safety; passages only for a query; dossier search and diff; project assignment and status; unlink refused or allowed; edit resets verification; shared-origin audit; transitive origins; dependency validation; quality history and limits |
| `tests/integration/test_library_ui.py` (5) | Library search highlighting and type filter; dossier viewer and diff; project organisation; unlink and edit in the Evidence Centre; quality assessment and shared origin in the Evidence Centre, with the audit warning appearing |

**Live suite:** 14 tests, unchanged. No prompt changed.

## 4. Which tests passed or failed?

All 300 pass. Defects found during the milestone:
- **A real bug, caught by the new UI tests:** in the Evidence Centre's per-source loop, the shared-origin selector's `format_func=lambda v: others[v]` captured the loop variable, so Streamlit later called it with the *last* source's dictionary and raised `KeyError`. It is fixed by binding the value at definition time. I scanned every page for the same pattern; the other lambdas reference variables that aren't rebound in a loop.
- **Search headings** pluralised as "Evidences". An explicit plural map was added.
- **Highlights** used the browser's default yellow outside passages. The theme style is now global.

## 5. What remains incomplete?

- **Search is literal word matching.** Semantic search waits for pgvector (ADR-008).
- **No relevance ranking.** Results are ordered by recency within each type.
- **Dependencies and quality scores are editorial input,** with no automatic detection of shared origins (such as identical text across sources).
- **The comparison is line-based.** It's readable, but not a rich side-by-side view.

## 6. Architectural changes and decisions

- **One search helper, `match_all_terms`,** is shared by the library and document search, so escaping and AND/OR rules live in one place.
- **Corrections follow the same rules as verification.** `unlink_evidence` reuses `_verification_problem`, so no path can leave a claim in a state the rules forbid.
- **Rewording resets review.** The evidence judgement attached to old wording doesn't carry over to new wording silently.
- **Independent origins are computed with union-find** over recorded dependencies, including intermediates outside the session. Within one session a cluster is treated as one origin.
- **Quality history is append-only.** Reassessments add rows, so how a source's assessment changed can be audited.

## 7. Risks identified

- **Search performance.** `ILIKE '%term%'` scans tables. That's fine at workspace scale; with large document collections on PostgreSQL, add trigram indexes or full-text search (Milestone 10).
- **Quality scores may be mistaken for truth scores.** The UI labels them "editorial aid" everywhere, and they are kept separate from claim confidence, as the spec requires.

## 8. Next milestone

**Milestone 8: Creative intelligence.**
- Cinematic opportunity scoring (spec §11.3).
- Idea generation from **verified** research.
- Format suitability.
- Concepts linked to their evidence.
- Fact, interpretation, speculation and invention labels on every element.
