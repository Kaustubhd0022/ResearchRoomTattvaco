# Implementation Review — Milestone 2: Complete UI Foundation

**Date:** 2026-11-27 · **Version:** 0.2.0

## 1. What was implemented?

- Full layouts for all eight pages, built around the workflows in spec §02.
- A component library covering spec §06.5.
- Status labels for every vocabulary.
- Loading, empty and error states.
- A read-only data layer feeding the pages: library service, repository and view models.
- Design-preview sample content that can be switched on and off.

## 2. What is genuinely working?

**Reading.** Every page reads real data from the database. With data present, these render real records:
- Dashboard
- Discovery Feed, including category and status filtering
- Idea Lab, including format filtering
- Knowledge Library tabs
- Projects, including status filtering
- Evidence Centre: claims with linked evidence and locators, sources with citation blocks and access warnings, and contradictions

**Contradiction detection.** A claim counts as a contradiction if its status is disputed or contradicted, *or* if any of its evidence is linked as `contradicts`.

**Error states.** Each of these produces an actionable error instead of a crash:
- An unreachable database
- An unmigrated database
- A missing database driver
- A malformed `DATABASE_URL`
- A failed data load

**Not working by design, and labelled in the UI.** These controls are disabled, each with a note naming the milestone that delivers it:
- Creating anything: projects, research, discovery runs or concepts
- Search
- Citation audit
- Research gaps

## 3. Which tests were executed?

The command was `pytest`, which collected 125 tests. 85 are new.

| File | Covers |
|---|---|
| `tests/unit/test_components.py` (14) | Escaping, sample stamps, citations built only from recorded fields, inaccessible-source wording, evidence locators, stepper labels, score clamping, legend |
| `tests/unit/test_status.py` (16) | Every value of every vocabulary has a text label and a valid style |
| `tests/unit/test_demo.py` (18) | Every sample flagged, titled "Sample" and given a negative id; never allowed in production |
| `tests/integration/test_library_service.py` (5) | Counts, joins, evidence attachment, citations, contradiction logic, filters |
| `tests/integration/test_app_smoke.py` (42) | Each page with samples on and off; setup error on unmigrated DB; no samples unless enabled; banner when enabled; production hides the toggle; unbuilt buttons disabled |
| `tests/integration/test_database.py` (+2) | Missing driver and malformed URL raise `DatabaseError` |

Manual check: all 8 pages captured in a real browser with samples off and on (16 screenshots, via Playwright and system Chrome). There were no page errors and no exception boxes.

## 4. Which tests passed or failed?

All 125 pass.

The first run had one failure, and it was a real bug: a PostgreSQL URL without `psycopg` installed raised `ModuleNotFoundError` and crashed the page. This is fixed in `core/database.py`, along with malformed URLs.

## 5. What remains incomplete?

- Creating, editing or deleting content through the UI (Milestones 4–8).
- Search (Milestone 7).
- Citation audit and research gaps (Milestone 5).
- With real data, pages show at most 50 items per list. Pagination is not implemented yet.
- The screenshots used an empty database plus samples. Real-record rendering uses the same component builders and is covered by unit and integration tests, but it has not been captured in a screenshot yet.

## 6. Architectural changes and decisions

- **View models** (`schemas/views.py`). Pages receive frozen dataclasses, never ORM objects. This keeps database sessions out of the UI and gives components one stable shape for both real and sample data.
- **Pure HTML builders.** Each component returns escaped markup from a function that can be tested without Streamlit.
- **How sample content is kept honest:**
  - It is switched on per browser session from the sidebar.
  - It is excluded entirely when `APP_ENV=production`.
  - Every item carries `is_sample=True` and a negative id.
  - Components stamp sample items automatically, so a sample can't be shown unstamped by accident.
  - Statistics always count stored data only.
- **Read-only queries ahead of their milestones.** Listing queries were added now because honest empty states need real queries behind them. Write paths remain with their milestones.
- **`WorkspaceOverview` slimmed** to headline counts. Lists moved to the library service to avoid two ways of fetching the same data.

## 7. Risks identified

- **`unsafe_allow_html` usage has grown.** It is mitigated by escaping everything inside the builders, and unit tests check escaping with script-tag input. Any new builder must follow the same pattern.
- **N+1 risk.** Evidence for claims is fetched in one batched query rather than per claim. Later features should keep this pattern.
- **Sample content could be mistaken for research in screenshots** shared outside the app. The stamp and banner are prominent, but anyone sharing screenshots should keep samples off.

## 8. Next milestone

**Milestone 3: OpenAI integration.** This covers:
- A reusable client
- Configuration
- Prompt templates with version tracking
- Structured outputs
- Retry and error handling
- Token and cost logging, which needs a new table and migration

An `OPENAI_API_KEY` will be needed in `.env` to test against the live API. Without one, the integration boundary will be built and tested with a stub, and labelled as such.
