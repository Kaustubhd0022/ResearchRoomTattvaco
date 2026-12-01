# Implementation Review — Milestone 3: OpenAI Integration

**Date:** 2026-11-27 · **Version:** 0.3.0

## 1. What was implemented?

- A provider-neutral LLM interface.
- An OpenAI client on the Responses API, using strict structured outputs.
- Typed error mapping and a retry policy.
- Versioned prompt templates, with a lock file that enforces version bumps.
- An application-level `LLMService` that logs every call.
- The `ai_usage_logs` table (migration `0002`).
- AI configuration, a connection test and usage reporting on the Settings page.

## 2. What is genuinely working?

The integration was tested through the real code path:

> Settings button → `LLMService` → `OpenAIClient` → the real OpenAI Python SDK (3.60) → HTTP layer

Only the HTTP layer was replaced, by a mock transport returning Responses-API-shaped payloads. Verified:

- **Request format:** model, instructions and input are sent, strict JSON-schema format is requested, and `store=false` is set.
- **Parsing:** responses parse into typed pydantic objects, with token usage captured.
- **Failure detection:** refusals, incomplete or truncated responses, and schema-violating output are each detected.
- **Retries:**
  - 5xx responses are retried, then succeed.
  - 429 responses exhaust the configured retries; the test counts 3 requests for 2 retries.
  - 401 responses are not retried.
- **Usage logging:** every call writes a log row (success, failure or refusal) with model, prompt name, version and hash, tokens, latency and status.
- **Cost:** computed only from configured prices, and recorded as unknown otherwise.
- **Settings page:** the connection test is disabled until a key and model are set. With a fake provider, a click shows a success message and a usage row.

**Not verified:** a call to the live OpenAI API. No `OPENAI_API_KEY` was available, so task M3-09 is marked **Blocked** in the tracker. Simulated payloads can't rule out differences from real API responses, so the first live connection test is the real acceptance check.

## 3. Which tests were executed?

The command was `pytest`, which collected 168 tests. 43 are new.

| File | Covers |
|---|---|
| `tests/unit/test_openai_client.py` (14) | Request body, parsing, nested schema, refusal, incomplete, schema mismatch, retry then success, retries exhausted, no retry on 401, 404 and 400 mapping, connection failure, missing configuration, key never in error messages |
| `tests/unit/test_prompts.py` (10) | Lock matches registry, rendering, missing or unexpected variables, no re-interpretation of variable values, hash sensitivity to each field, hash ignores description |
| `tests/integration/test_llm_service.py` (9) | Success logging with prompt version and hash, cost with and without pricing, failure and refusal logging, research-session link, no call or log when the model is missing, default-client configuration, summary and recent usage |
| `tests/unit/test_config.py` (+8) | AI settings defaults, parsing, validation, readiness |
| `tests/integration/test_app_smoke.py` (+2) | Connection test disabled without configuration; full click-through with a fake provider, key never shown |
| `tests/integration/test_migrations.py` | Now includes `ai_usage_logs`; no drift; downgrade and re-upgrade across `0002` |

Manual checks:
- Development database upgraded from `0001` to `0002`.
- Settings page rendered in a real browser with no errors.

## 4. Which tests passed or failed?

All 168 pass. One integration problem came up during development: openai 3.x uses `httpx2`, not `httpx`, as its HTTP layer, and the client originally imported `httpx`. It now takes the HTTP client as an opaque parameter, so it doesn't depend on which library the SDK uses.

## 5. What remains incomplete?

- **M3-09:** live verification. Set `OPENAI_API_KEY` and `OPENAI_MODEL` in `.env`, then press **Settings → Test connection**.
- **Evaluation harness** (spec §11.4–11.6, CF-07). The lock file enforces version discipline now. Scored evaluations need research prompts to evaluate, so they start in Milestone 4.
- AI-generated content is not yet stored anywhere besides usage logs. When the planner arrives, its outputs must be stored as AI-generated and linked to their usage log row.

## 6. Architectural changes and decisions

- **Vendor isolation.** Only `integrations/openai_client.py` imports `openai`. Services and pages depend on `LLMClient`, `LLMResult` and the `AIError` types.
- **Responses API with strict structured outputs** (`responses.parse` with `text_format`). Every AI result is a validated pydantic object. Unvalidated text is never returned to callers.
- **`store=false`** on every request, so research prompts are not retained provider-side through response storage.
- **Retries left to the SDK**, configured rather than re-implemented. The SDK already applies exponential backoff and honours `Retry-After` headers.
- **No default model and no built-in prices.** Model availability and prices change; hardcoded values would silently go stale, and stale prices would make cost reports wrong. Both are deployment configuration.
- **Prompt and output text are not logged.** Usage logs hold metadata only, which limits exposure of sensitive research or interview material (spec §10.5).
- **Content hash covers the schema and token cap** as well as the text, since both change model behaviour.

## 7. Risks identified

- **Live API differences.** The mocks follow the SDK's own types, but a real model may still behave differently, for example a reasoning model running out of tokens. Mitigation: the incomplete-response and length errors are handled, and the connection test is the first live check.
- **SDK major version.** openai 3.x is pinned to `<4`. Its HTTP layer (`httpx2`) already differs from earlier majors, so upgrades need the client tests re-run.
- **Cost accuracy depends on configured prices** matching the chosen model. The Settings page shows clearly when pricing is unset.
- **No spend cap.** Usage is logged but not limited. Consider a per-day budget check in `LLMService` before broader AI features ship.

## 8. Next milestone

**Milestone 4: Research engine.** It covers:
- The research planner: prompt, schema, and storage of AI output labelled as AI-generated.
- A source provider interface.
- Initial discovery through a provider that has been verified for access and terms.
- Source normalisation and registration.
- Research session persistence: the Research Studio form starts saving.
- Project creation.

Live AI is needed to verify the planner end to end.

---

## Addendum (v0.3.1): Groq provider and live verification

### Decision: run AI through Groq (a deviation from the spec)

The spec names the OpenAI API. At the user's request, the active provider is now **Groq**. This is recorded as an ADR-005 amendment:

- **Change.** The OpenAI integration layer is generalised to "OpenAI-compatible providers" and selected with `AI_PROVIDER`. Groq exposes the same Responses API, so the same client, SDK, request shape, structured outputs, retries and error mapping are reused. Only the base URL, key and model differ. Moving back to OpenAI is a configuration change: set `AI_PROVIDER=openai` and its key and model.
- **Isolation.** Each provider reads only its own key and model variables (`OPENAI_*` or `GROQ_*`). A key is never sent to a provider it doesn't belong to, which is tested.
- **Setting names.** The timeout, retry and pricing settings were renamed from `OPENAI_*` to `AI_*`, since they apply to whichever provider is active.

### Live verification (closes M3-09)

**Probe of the account's models (2026-11-27):** listed via the models endpoint, then each one called with strict structured outputs.

| Model | Health-check schema | Research-plan schema (nested lists) |
|---|---|---|
| `openai/gpt-oss-120b` | OK, about 1.0 s | OK, about 1.2 s |
| `openai/gpt-oss-20b` | OK, about 0.5 s | OK, about 0.9 s |
| `qwen/qwen3.8-27b` | 429: tier limit of 1,000 output tokens per minute | 429 |

**Selected model:** `openai/gpt-oss-120b`, the larger model, better suited to research reasoning.

**Acceptance check:** **Settings → Test connection** was pressed in the running app through a headless browser.
- Result: "Connected. Model openai/gpt-oss-120b returned valid structured output in 914 ms · 198 input / 58 output tokens."
- The usage log row shows `connection_test`, `health_check v1`, `succeeded`.
- The page HTML and server log were checked: the key is absent from both.

### Secret handling

- The Groq key is stored only in `.env`. That file is git-ignored (confirmed with `git check-ignore`) and has file mode 600.
- A scan of every project file outside `.venv` and `.git` finds the key only in `.env`.
- **The key was pasted into a chat transcript.** Rotate it in the Groq console when convenient, then update `.env`.

### New risks

- **Groq tier limits are low** for some models, for example 1,000 output tokens per minute on Qwen. Longer research prompts may hit rate limits on `gpt-oss-120b` too. The retry policy absorbs short bursts, but sustained use needs a higher tier or request pacing.
- **gpt-oss models spend output tokens on reasoning.** The trivial health check used 58 output tokens. Templates that set `max_output_tokens` must leave headroom, or responses will be truncated. Truncation is detected and raised as `AIResponseError`, never returned as partial output.
