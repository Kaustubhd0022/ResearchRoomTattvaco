# Implementation Review — Milestone 8: Creative Intelligence

**Date:** 2026-12-01 · **Version:** 0.8.0

## 1. What was implemented?

- Idea generation from verified research.
- Epistemic labels on every story element, re-checked against the database each time a concept is shown.
- Concepts linked to the claims they rely on.
- Cinematic opportunity scoring, with clamping and totals done in code.
- Suitability ratings for all seven formats.
- Editorial decisions on each concept.
- A dossier *Creative directions* section.
- A live evaluation that separates hard checks from quality tolerances.

## 2. What is genuinely working?

**End to end in a real browser,** against live Groq, on the scratch database:
- The Idea Lab stated that the model sees "1 supported" claim.
- Three concepts were generated in 12 s.
- In each concept the only *verified fact* was that supported claim, shown with its id and status. Invented people (Leela, Yusuf, Dr. Rao) were labelled *fictional invention*, and plot devices *creative hypothesis*.
- All seven formats were rated, and sensitivity notes were present ("avoid glorifying colonial exploitation; focus on local agency").
- One concept was shortlisted with a note. The dossier preview showed it under *Creative directions*, below the "Creative content — not historical record" banner.

**Guards demonstrated with a deliberately misbehaving fake model** in the offline tests:
- **Unknown claim ids are removed.** A cited id of 99999, or the id of an *unsupported* claim that was never offered, is dropped and flagged.
- **Disputed claims can't be presented as fact.** A "verified fact" citing a disputed claim is shown as unverified, with the explanation.
- **Out-of-range scores are corrected.** A score of 13/10 is clamped, flagged, and excluded from the code-computed total.
- **Labels follow the evidence.** After a cited claim was withdrawn, the same stored concept displayed its fact as "no longer supported".
- **Only grounded material reaches the dossier as grounded.** The section includes shortlisted concepts only, grouped by checked label.

## 3. Which tests were executed?

**Default suite:** 309 tests. 9 are new, in `tests/integration/test_idea_service.py`:
- Requires a supported claim.
- Offered claims are supported or disputed only, sent with the token limit.
- Guards for ids, scores and labels.
- Labels re-checked when claims change.
- Concept count limits.
- Status and the dossier section.
- Score bands.
- Idea Lab UI generation and shortlisting, including the downgrade explanation.
- The generate button is disabled without a supported claim.

**Live suite:** 16 tests, all passing in one run: planner 5, extraction 3, support check 4, ideation 1, and version checks.

**Static check:** `pyflakes` across all application code is clean.

## 4. Which tests passed or failed?

All pass. Five rounds of live evaluation shaped the prompt:

| Version | Live finding | Change |
|---|---|---|
| v1 | Response incomplete: Groq's default output limit cut the third concept off before its scores | Explicit `max_output_tokens=12000`, plus a concision rule |
| v2 | Only 3 of 7 formats were rated | Format suitability became an object with **one required field per format** (structural, not an instruction) |
| v3 | A disputed claim was cited as a *supported interpretation*; the guard caught it | Explicit rule: anything relying on a disputed claim is unverified, however it is framed |
| v4 | Scores of 11–13 out of 10 in one run; mislabels in one concept | Each score field states its range |
| v5 | **3/3 consecutive runs: 0 mislabels, 0 clamped scores** | — |

**The evaluation was also restructured.** The model is non-deterministic, so the evaluation now fails on safety violations (an unknown claim id, an unsafe *displayed* label, missing formats, links in the text) and tracks quality as rates with a tolerance, rather than demanding perfection from every sample.

**A UI test found a real bug:** a missing import in `ui/components.py` would have crashed the first concept rendered. A codebase-wide `pyflakes` scan then confirmed there were no other undefined names, and the check was added to the README.

## 5. What remains incomplete?

- **Human score overrides.** Scores are AI-proposed and clamped; editors can note disagreement but can't edit the numbers.
- **Concept text editing.** Concepts can be shortlisted, parked or rejected, but not rewritten in the app.
- **Format variety depends on how much is verified.** With a single verified claim, all three concepts chose *limited series*; with richer research the evaluation runs produced documentary, anthology and short-film directions.
- **The synopsis and logline are not labelled element by element.** They are covered by the concept-level "AI-generated concept" badge and the dossier banner. Labelled detail lives in the story elements.

## 6. Architectural changes and decisions

- **Labels are computed at display time, not stored as truth.** The stored AI label is kept for transparency, and the *effective* label is derived from current claim statuses. When research changes, every concept updates without being regenerated.
- **Structure over instruction.** Where the model kept skipping something (formats), the fix was to make the schema require it.
- **Totals and ranges belong to the code.** The model proposes per-dimension scores; Research Room clamps them and adds them up.
- **A blank verified record is a hard stop.** With nothing supported there is nothing to ground a story in, so the button is disabled with the reason.

## 7. Risks identified

- **Persuasive fiction.** A strong concept can read as history. Mitigations: labels on every element, downgrades shown in place, a banner in the dossier, and shortlisting as a human gate.
- **Scores may be over-trusted.** Every display says "editorial aid, not a commercial prediction", and scores are kept apart from research quality.
- **Sensitivity notes are AI-generated** and can be generic. Human cultural review remains required (spec ADR-009).
- **Token use.** One generation is about 3–9k output tokens. On the current Groq tier, repeated generation will meet rate limits; CF-09 (a spend cap) is increasingly relevant.

## 8. Next milestone

**Milestone 9: Projects and collaboration.**
- User accounts through a vetted authentication approach.
- Roles: owner, admin, researcher, editor, viewer.
- Authorization **enforced in the service layer**.
- Team access and sharing.
- The audit trail extended with actor identity.

This needs a decision from you on the authentication approach. Options include Streamlit's built-in OIDC login with an identity provider (for example Google or Microsoft), or an auth proxy in front of the app.
