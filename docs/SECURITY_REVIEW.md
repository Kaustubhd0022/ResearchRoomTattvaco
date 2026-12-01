# Security Review — Research Room 0.10.0

**Date:** 2026-12-01 · **Scope:** the application code, configuration, container image and operational tooling. Spec reference: §10.

## Method

| Check | Tool / approach | Result |
|---|---|---|
| Known-vulnerable dependencies | `pip-audit` on all 65 installed packages (exact versions) | **No known vulnerabilities** |
| Static security analysis | `bandit` over all application code | 3 findings → all resolved (below); **clean** |
| Undefined names / dead imports | `pyflakes` | Clean |
| HTML injection (`unsafe_allow_html`) | Manual review of every raw-HTML call site | 1 unescaped provider-supplied value → fixed |
| Secrets in repository and image | Scan for API-key material; inspection of image contents | 1 partial key prefix in a test → removed; image holds no `.env`, secrets, database or uploads |
| Authorization | Registry test of all 30 guarded write operations; deny-by-default test | Pass |
| SQL injection | All queries use SQLAlchemy with bound parameters; search escapes `LIKE` wildcards | Tests with `%`, `_` and `' OR 1=1 --` |
| Database | Full test suite run on PostgreSQL 16 | 370 pass, 2 skipped (no `pg_dump` on the host machine; verified in the image) |

## Findings and resolutions

1. **bandit B608 (medium, low confidence): SQL built from a string** in `ops/data_migration.py`, where ID sequences are reset.
   - **Assessment:** table names come from the application's own metadata, not from users, so this is a false positive in practice.
   - **Fix:** identifiers are now quoted through the database driver, and the table name passes as a bound parameter to `pg_get_serial_sequence`.
2. **bandit B404 / B603 (low): `subprocess`** in `ops/backup.py`.
   - **Assessment:** it runs `pg_dump` with a fixed list of arguments and no shell, built from server configuration only.
   - **Fix:** `pg_dump` is now called by absolute path (so `PATH` can't be hijacked), and the password goes through `PGPASSWORD`, never the arguments. A test checks that the password isn't in the arguments.
3. **Unescaped HTML: the AI model name** shown in the research-plan header (`app_pages/research_studio.py`) came from the provider response and wasn't escaped. **Fixed.**
4. **Partial secret in source.** A redaction test used a fake key that began with the first 9 characters of the real Groq key. It was replaced with an obviously fake value, generated caches were cleared, and the project and image were rescanned: key material is now only in the git-ignored `.env`.
5. **Error details shown to users.** Streamlit shows full tracebacks by default. The production image sets `STREAMLIT_CLIENT_SHOW_ERROR_DETAILS=type`, so users see generic messages and the logs keep the details.
6. **Secrets in logs.** A redaction filter now masks provider keys, bearer tokens, `key=value` secrets and URL passwords in every log record, including tracebacks. It is tested.

## Controls in place

- **Authentication:** OpenID Connect through Streamlit (`st.login`). There is no custom password storage, as spec §04 requires. Local mode is refused in production.
- **Authorization:** roles assigned by admins, enforced in the service layer, deny by default. Owner-only management of admins and owners. The last owner is protected.
- **Audit:** actor-stamped entries for every write, viewable by admins.
- **Input handling:**
  - Uploads are type-checked by content, size-limited, page-limited and zip-bomb guarded.
  - Filenames are never used as paths; files are content-addressed and written with mode 600.
  - All displayed text is HTML-escaped, and search highlighting runs on raw text.
- **Cross-site request and cross-origin protection:** set explicitly in `.streamlit/config.toml`.
- **Secrets:** environment variables or `secrets.toml`, both git-ignored and docker-ignored. Keys are never shown in the UI. Provider requests use `store=false`.
- **Data protection:**
  - Backups have mode 700 and 600 with checksums, and the archive is checked for unsafe paths.
  - Prompt and output text are not stored in usage logs.
- **Cost control:** daily AI token and cost caps, checked before each call.
- **Container:** non-root user, minimal context (`.dockerignore`), a health check, and a pre-flight check that refuses to start on any failure.

## Residual risks and recommendations

| Risk | Recommendation |
|---|---|
| The OIDC sign-in path hasn't been exercised with a real provider (CF-16) | Test sign-in, sign-out and a deactivated user in staging before go-live |
| All members can read all research (no per-research privacy, CF-15) | Grant access only to people who should see the whole workspace |
| Untrusted PDF/DOCX parsing runs in the app process | For external or untrusted uploaders, run extraction in an isolated worker (CF-13) |
| Copyrighted full texts are stored in the workspace | Keep storage private; get legal guidance before sharing or production use (spec §05.11, §10.8) |
| The AI provider key was shared in a chat transcript during development | **Rotate the Groq key before production** |
| The spend cap is soft: one in-flight call can exceed it | Set the cap with headroom |
| Dependencies change | Rerun `pip-audit -r requirements.lock` monthly, and before each release |
