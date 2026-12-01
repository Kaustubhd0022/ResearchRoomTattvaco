# Implementation Review — Milestone 9: Projects and Collaboration (Access Control)

**Date:** 2026-12-01 · **Version:** 0.9.0

## 1. What was implemented?

Your instruction was that role access is given from the admin side. The milestone delivered:
- **Admin-managed roles.**
- **Authorization enforced in the service layer**, deny by default.
- **Editorial separation of duties** between researchers and editors.
- **A pluggable sign-in boundary:** a local identity for development, and OpenID Connect through Streamlit for real use.
- **An actor-stamped audit trail**, with a viewer for admins.
- **A role-aware interface.**

## 2. What is genuinely working?

**In a browser,** on the scratch database, in local mode:
- The sidebar showed "Local developer · Owner", labelled as the local development identity.
- *Team & access* appeared for the owner.
- I added `story.editor@example.test` as a viewer and promoted them to editor.
- The audit trail shows `user.added` and `user.role_changed`, by **Local developer**, with before and after values.
- The owner's own *Deactivate* button is disabled.

**Through tests:**
- **Viewer:** the *Create research* button is disabled with a read-only note, and the service refuses the write anyway.
- **Researcher:** can create research and claims, and can withdraw a claim. **Cannot** mark one supported or save a dossier; the refusal message names the editor role.
- **Editor:** can save the dossier.
- **Admin:** cannot create admins or owners, or change an owner.
- **Owners:** can't lower their own role, and the last active owner can't be deactivated.
- **Sign-in:**
  - An unknown email is refused with "ask an admin", and a deactivated account is refused.
  - Email matching ignores case.
  - The bootstrap email becomes owner only when no owner exists.
  - Production refuses to start in local mode.

## 3. Which tests were executed?

**Default suite:** 347 tests. 33 are new, in `tests/integration/test_access.py`:

| Area | Tests |
|---|---|
| Permission matrix for five roles; no actor means denied; unknown role denied | 7 |
| Guard registry: every protected function has the expected permission, across 11 service modules | 11 |
| Role behaviour across real services (viewer, researcher/editor, audit actor) | 3 |
| Admin rules, owner safety, last owner, non-admin refused, audit authorship | 5 |
| Sign-in: local owner, OIDC grant rules, bootstrap, configuration | 4 |
| UI: viewer in the full app, Team page as owner, Team page refused for editor | 3 |

**Live suite:** 16 tests, unchanged.

**Static check:** `pyflakes` is clean.

## 4. Which tests passed or failed?

All pass. What came up during development:
- **Deny-by-default proved itself immediately.** With guards added and no test identity, the first data-changing test failed. That confirmed a missing identity can't become access.
- **The UI tests exposed a design requirement.** Streamlit runs each page script in its own thread, so an identity set elsewhere isn't visible there. Identity is now resolved inside every page run, in `app.py` and in the database guard every page calls, rather than worked around in tests.
- **The Settings page was the one page not using the shared guard.** Its connection test was correctly *refused*. It now resolves the identity explicitly, and the test is limited to admins.
- **I wrote two sloppy test constructs** (a no-op line and an exception trick). I removed them before the first run, so every assertion tests something real.

## 5. What remains incomplete?

- **Real identity provider (CF-16).** No provider is configured, so `st.login` has not been exercised end to end. The resolution logic is tested. The setup steps are in the README: provider app, `secrets.toml`, Authlib, `AUTH_MODE=oidc`, `BOOTSTRAP_ADMIN_EMAIL`.
- **Per-research privacy (CF-15).** All members can read all research. I chose not to filter reads in only some places, because partial privacy is worse than clearly documented shared access.
- **Project-level membership.** The `project_members` and `teams` tables exist, but roles are workspace-wide. Per-project roles can build on this when needed.
- **Invitation emails.** Admins tell people they've been added; the app sends no email.

## 6. Architectural changes and decisions

- **Workspace roles assigned by admins**, per your instruction. Signing in proves identity only; an admin must add the email first.
- **One permission vocabulary** (`core/access.py`). Services declare `@requires(permission)`, and pages use `can(permission)` only to adapt the interface.
- **The actor is stored in a `ContextVar` and denied by default.** It is resolved every run, so role changes apply on the next interaction and nothing leaks between runs.
- **Editorial decisions sit at editor level.** This makes the spec's "human review for consequential decisions" (ADR-009) a role boundary, not just a convention.
- **Audit entries take their actor automatically** from the context, so no service call can forget to record who acted.

## 7. Risks identified

- **Small teams may find the researcher/editor split strict.** Assign *editor* to people who should do both.
- **Local mode is a single owner identity.** It must never be exposed on a network; production refuses it.
- **Identity-provider configuration lives in `secrets.toml`.** It is git-ignored, and must be handled like the AI key.
- **Sessions are long-lived.** Deactivating someone takes effect on their next interaction, because identity is re-checked every run. A full sign-out also needs the provider session to end.

## 8. Next milestone

**Milestone 10: Production readiness.**
- PostgreSQL deployment and migration of the SQLite data, validated with row counts and constraints.
- Security review.
- Backups and logging.
- A performance review, including trigram or full-text indexes for search.
- A daily AI spend cap (CF-09).
- Background extraction (CF-13).
- Document deletion and retention (CF-14).
- Deployment documentation.
