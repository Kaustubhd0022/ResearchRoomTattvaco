# Implementation Review — Milestone 10: Production Readiness

**Date:** 2026-12-01 · **Version:** 0.10.0 (release candidate)

## 1. What was implemented?

- PostgreSQL verified on a live server.
- A validated SQLite-to-PostgreSQL data migration tool.
- Backups with verification and retention.
- A pre-flight check.
- Log redaction.
- A daily AI spend cap.
- Document deletion under the evidence rules.
- Portable storage paths.
- Trigram search indexes, with before-and-after measurements.
- A security review with fixes.
- A verified container image.
- A dependency lock file.
- Deployment documentation.

## 2. What is genuinely working?

All of the following ran against **PostgreSQL 16 in a throwaway Docker container**:

- **Migrations.** All 9 migrations upgrade, downgrade to empty, and re-upgrade, with no drift from the models.
- **Full test suite on PostgreSQL:** 370 pass and 2 skip. The two skipped tests need `pg_dump`, which isn't installed on this Mac; the equivalent backup was verified inside the container instead.
- **Data migration of real workspace data:**
  - The scratch database from earlier milestones (users, research, plan, sources, a document, evidence, claims, links, citations, ideas, dossier, audit trail and AI usage) migrated with **row counts and checksums matching on all 26 tables**.
  - The app then worked on PostgreSQL: a new claim received ID 3 (sequences were reset), search, idea label re-checking and dossier compilation all ran, and the pages rendered.
  - A second run was refused, because the target was no longer empty.
- **Backups.** A `pg_dump` / `pg_restore` round trip matched on all 26 tables. Inside the container, `ops.backup create` and `verify` succeeded, with mode-600 files.
- **Container:**
  - It applied `0009`, the pre-flight check passed with appropriate warnings, and Docker reported it **healthy**.
  - Dashboard, Knowledge Library, Evidence Centre and Team pages rendered with no errors.
  - Production with local sign-in was **refused at start-up**.
  - No `.env`, secrets, database or key material is in the image.
- **Performance at 50,000 passages:**
  - Library search: **630 ms → 8.5 ms** with trigram indexes; the query plan shows `Bitmap Index Scan on ix_trgm_document_chunks_text`.
  - SQLite, same data: 58 ms. That's adequate for development.

## 3. Which tests were executed?

**Default suite (SQLite):** 371 pass and 1 is skipped (the PostgreSQL-only migration test). 24 tests are new:

| File | Covers |
|---|---|
| `test_data_migration.py` (4) | Copy and validation, dry run, refusals, SQLite → PostgreSQL with timestamps, booleans and sequence reset |
| `test_ops.py` (14) | Redaction of 5 secret forms plus tracebacks; JSON logs; backup create and verify, permissions and contents; tamper detection; retention; `pg_dump` password not in arguments; refusal when unmigrated; pre-flight results |
| `test_document_service.py` (+4) | Deletion keeps evidence and removes the file; a shared file is kept until its last reference; editor-only; a legacy path resolves after a move |
| `test_llm_service.py` (+3) | Daily token cap (provider not called, refusal logged), cost cap, no cap by default |

**PostgreSQL suite:** the same tests with `RR_TEST_POSTGRES_URL`: 370 pass and 2 skip.

**Security tools:** `pip-audit` reported no known vulnerabilities; `bandit` and `pyflakes` are clean.

**Live AI suite:** 16 tests, unchanged. No prompt changed.

## 4. Which tests passed or failed?

All pass. What real-server verification found:
- **Migration `0003` didn't work on a live PostgreSQL.** The seed insert failed because `psycopg` types parameters as text and PostgreSQL won't cast them to JSON or `timestamptz`. The earlier "PostgreSQL" test only generated SQL offline and couldn't catch this. It's fixed with explicit casts on PostgreSQL only (on SQLite, `CAST AS JSON` would silently store 0).
- **My first container was given a port already used by another of your projects' databases** (`tattva-postgres`). The connection attempt was refused at the password check, so nothing was read or changed. I moved to a free port and confirmed the target's identity before running anything. Your other project's containers were not touched.
- **A redaction test contained the first 9 characters of the real Groq key.** It was found by scanning the image, then replaced, caches cleared and everything rescanned.
- **An unescaped HTML value** (the AI model name) was found in the security review and fixed.
- **Two tests depended on the environment.** The "missing driver" test assumed `psycopg` was absent; PostgreSQL backup tests need `pg_dump`. They were fixed and made to skip conditionally, with stated reasons.

## 5. What remains incomplete?

- **CF-16:** real identity-provider sign-in has not been exercised end to end, because no provider is configured.
- **CF-15:** per-research privacy. All members read all research.
- **CF-13:** extraction runs in-process; an isolated worker is recommended for untrusted or heavy uploads.
- **Background scheduling of backups** is left to the host (cron or a platform scheduler). The commands and retention are provided.
- **Restore** is documented and was verified for PostgreSQL, but there is no one-command restore tool. That is deliberate: restoring should be a manual, stopped-app operation.

## 6. Architectural changes and decisions

- **Verification over assumption.** PostgreSQL support, data migration, backups, performance and the container were each run for real. That caught one production-blocking bug the offline checks had missed.
- **The migration is one transaction** with checksum validation. Partial copies can't happen, and integrity is proven, not assumed.
- **Storage is content-addressed and relative to `STORAGE_DIR`,** so moving servers is a folder copy.
- **Trigram indexes are PostgreSQL-only,** kept out of the models and ignored by the drift check by name.
- **Fail closed at start-up.** The container won't start if the pre-flight check fails, and production refuses SQLite and local sign-in.

## 7. Risks identified

See `docs/SECURITY_REVIEW.md`. The most important open actions:
1. Rotate the Groq key.
2. Verify OIDC sign-in in staging.
3. Set a daily AI cap.
4. Schedule and test off-server backups.
5. Get legal guidance on storing copyrighted full texts.

## 8. What's next

All ten planned milestones are complete. Suggested follow-ons:
- Close the release-1.0 checklist in `docs/TASK_TRACKER.md`.
- Per-research privacy (CF-15).
- A background extraction worker (CF-13).
- OCR for scanned PDFs (CF-12).
- A Crossref provider (CF-08, needs approval to send a contact email).
- PDF/DOCX dossier export (CF-11).
- Proactive subject discovery for the Discovery Feed.
