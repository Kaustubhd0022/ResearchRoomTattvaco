# Implementation Review — Milestone 1: Foundation

**Date:** 2026-11-27 · **Version:** 0.1.0

## 1. What was implemented?

The repository started empty: no code, no configuration, and no project-level git repository. The enclosing git repository was the user's home directory, so this project now has its own.

Milestone 1 delivered:

- Project setup and configuration
- The Streamlit app with navigation and theme
- The SQLAlchemy and SQLite layer
- The full §04 data model with an initial Alembic migration
- A dashboard backed by real data
- A read-only settings diagnostics page
- Tests and documentation

## 2. What is genuinely working?

- `streamlit run app.py` starts. All eight pages render in the browser, checked with screenshots.
- The dashboard reads real counts and records from the database. On an empty workspace it shows zeros and empty states, never sample numbers.
- If the database is unreachable, the dashboard shows an actionable error. If the database has not been migrated, it also says which command to run.
- `alembic upgrade head` and `alembic downgrade base` both work on SQLite. The migration also renders valid PostgreSQL DDL in offline mode.
- SQLite enforces foreign keys and every controlled-vocabulary CHECK constraint.
- Settings displays system status without exposing secrets.

**Not working, and labelled as such in the UI:** Discovery Feed, Research Studio, Idea Lab, Knowledge Library, Projects and Evidence Centre. Each page shows a "Not yet implemented" block naming the milestone that delivers it.

## 3. Which tests were executed?

The command was `pytest`, and it collected 40 tests:

| File | Covers |
|---|---|
| `tests/unit/test_config.py` (9) | Defaults, path resolution, validation, production guard, secret masking |
| `tests/integration/test_database.py` (11) | Connection, schema status, defaults, foreign keys, CHECK constraints, confidence-rationale rule, evidence surviving claim deletion, RESTRICT on sources |
| `tests/integration/test_migrations.py` (4) | Table creation, model/migration drift, downgrade and re-upgrade, PostgreSQL DDL |
| `tests/integration/test_workspace_service.py` (4) | Overview counts, empty workspace, health states, secrets not leaked |
| `tests/integration/test_app_smoke.py` (12) | Entry point, all 8 pages, unmigrated-DB error state, no fabricated data |

The app was also run manually: headless Streamlit, with screenshots of the Dashboard, Settings and Evidence Centre taken through Playwright and system Chrome.

## 4. Which tests passed or failed?

All 40 passed.

The first run had one failure. It exposed a real bug: an unwritable SQLite directory raised a raw `OSError` instead of `DatabaseError`, which would have crashed the dashboard. This is now fixed in `core/database.py`.

The first browser run found two defects that the tests could not catch. Both are fixed; see §6.

## 5. What remains incomplete?

Everything from Milestone 2 onward. See the carried-forward items in [TASK_TRACKER.md](../TASK_TRACKER.md).

Postgres compatibility is only partly verified. The migration renders PostgreSQL DDL, but it has not been run against a live PostgreSQL server; that happens in Milestone 10.

## 6. Architectural changes and decisions

### Deviations from the specification

| Spec | Implementation | Reason |
|---|---|---|
| `pages/` folder (§03.3) | `app_pages/` | Streamlit auto-detects a folder named `pages/` and renders its own second sidebar. The screenshots showed duplicate navigation, so the folder was renamed. |
| Project root `research-room/` | The existing folder, `Bharat Resarch Agent/` | The work went into the folder provided. Renaming it is the user's choice. |
| `services/research_service.py` and others listed in §03.3 | Only `services/workspace_service.py` and `repositories/workspace_repository.py` | Empty module stubs would suggest functionality that does not exist. Modules are added in the milestone that implements them. |
| `users.password_hash or external_auth_id` | `external_auth_id` only | §04 says not to build a custom password system. Authentication will use a vetted provider in Milestone 9. |
| `dossiers` table | Adds `created_by` and `change_summary` | §09.6 requires the author and changes for each version, but the §04 table did not include them. |
| `sources.publication_date` | Free-text string | Historical sources often have partial or approximate dates, such as "c. 1857" or "1920s". |

### Decisions where the spec was silent

- **Controlled vocabularies.** Values for project, session, task, dossier, idea and discovery statuses, claim types, locator types, and retrieval and extraction statuses were defined in `core/enums.py`. The spec defines claim status, confidence, relationship types, access status, roles and formats; those were used verbatim. The new vocabularies are stored as VARCHAR with named CHECK constraints rather than native enums, for SQLite and PostgreSQL portability, and can be changed by migration.
- **Confidence rationale.** A database constraint requires a rationale whenever confidence is not `unassessed` (spec §05.4).
- **Delete behaviour.**
  - Link tables (`claim_evidence`, `idea_claims`, memberships) cascade.
  - Evidence and sources use RESTRICT, so they cannot be removed by deleting a claim (§04.4).
  - Dossiers use RESTRICT against their research session, to preserve history.
- **Deferred dependencies.** `openai`, `pymupdf`, `python-docx` and `plotly` are not installed yet. They will be added in the milestones that use them.

### Defects found by visual testing

1. **Duplicate sidebar navigation.** This came from the `pages/` folder convention, and was fixed by the rename above.
2. **Icons rendered as text.** A broad CSS font rule overrode Streamlit's Material icon font. The rule was removed.

## 7. Risks identified

- **Streamlit `unsafe_allow_html`.** It is used for themed components. All interpolated text goes through `html.escape`, and this must stay true as user content is introduced.
- **Unpinned dependency ranges.** `requirements.txt` uses compatible ranges. A lock file is needed before deployment (CF-06).
- **AppTest smoke tests** check that pages render without exceptions. They do not check visual correctness; that still needs browser checks.
- **Python version on the host.** The system `python3` is 3.9. Using it fails at `StrEnum` import, so developers must use 3.11 or later.

## 8. Next milestone

**Milestone 2: Complete UI foundation.** This covers full page layouts, loading states, consistent use of components, and clearly labelled demo content where it helps design review.

Two items could be brought forward if wanted:
- Basic project creation, since the dashboard already reads projects.
- The AI-usage log table needed by Milestone 3.
