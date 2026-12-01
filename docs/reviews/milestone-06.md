# Implementation Review — Milestone 6: Document Intelligence

**Date:** 2026-12-01 · **Version:** 0.6.0

## 1. What was implemented?

- PDF and DOCX upload, attached to a registered source.
- Validation by content, a size limit, and private storage addressed by content hash.
- Text extraction and sentence-aware chunking.
- Locators taken from printed page labels (PDF) or from section and paragraph numbers (DOCX).
- Honest failure records for files that can't be processed.
- Passage browsing and search.
- Evidence recorded straight from a passage, with an automatic locator and a verbatim check.

## 2. What is genuinely working?

**Real browser run** (Chrome, scratch database, labelled synthetic PDF with page labels starting at 214):

1. The file was uploaded through the file picker and stored as `<sha256>.pdf`, with mode `-rw-------`.
2. Two passages were extracted: page 1 labelled **214**, page 2 labelled **215**.
3. Searching "pepper" returned only the matching passage, with the term highlighted.
4. **Use as evidence** saved the shortened excerpt with locator **`214 (PDF page 1)`**, linked to its passage.
5. The source's access status moved from *metadata only* to *full text accessible*, recorded as `source.classified` with the note "Set automatically: full text uploaded as document 1".

The audit trail holds, in order: document uploaded → document extracted → source classified → evidence created.

## 3. Which tests were executed?

**Default suite:** 282 tests. 26 are new.

| File | Covers |
|---|---|
| `tests/unit/test_extract.py` (12) | Type detection by content; page preservation and chunk bounds; printed page labels (roman, then arabic); no label when none defined; scanned, encrypted and corrupt PDFs; DOCX sections and paragraph numbers; empty DOCX; text cleaning; sentence splitting; paragraph-range tracking |
| `tests/integration/test_document_service.py` (9) | Private storage path and mode, path-traversal filename, metadata; duplicate by hash; DOCX upload; rejections (type, empty, size, unregistered source); scanned PDF recorded as failed with no access upgrade; multi-term and wildcard-safe search; locator from passage with verbatim enforcement; document evidence clears the "not inspected" audit warning; chunks cascade with their document |
| `tests/integration/test_document_ui.py` (5) | Upload through `st.file_uploader`; failed extraction shown; browse, search, highlight and record evidence; reworded excerpt refused; studio Retrieval step |

**Live suite:** unchanged, 14 tests. No prompt changed in this milestone.

## 4. Which tests passed or failed?

All 282 pass.

Defects found and fixed during development:
- **Paragraph-range off-by-one.** The first chunk grouper computed ranges with an object-identity trick, which went wrong when a long paragraph was split. It was rewritten to track each piece's paragraph index explicitly, and a test covers it.
- **Highlighting could break HTML entities.** Highlighting ran on already-escaped text, so a search for "lt" or "amp" would split `&lt;`. Matching now runs on raw text and each segment is escaped separately.
- **Small sizes rounded to "0.0 MB".** Small files now show in KB.
- **Third-party warnings.** PyMuPDF's SWIG bindings emit `DeprecationWarning`s on import. These are filtered by exact message in `pytest.ini`, so project warnings stay visible.

## 5. What remains incomplete?

- **OCR for scanned PDFs** (CF-12). These are recorded as failed with a clear explanation.
- **Background extraction** for very large PDFs (CF-13). Extraction is synchronous, with a spinner, and capped at 2,000 pages.
- **Document deletion and a retention policy** (CF-14). Documents can't be removed from the UI yet.
- **Search is literal word matching, not semantic.** pgvector stays deferred under ADR-008.
- **Physical page numbers only, without labels, for PDFs that define none.** For PDFs whose printed numbers are only in the page content, not in the PDF's page-label table, the locator is the physical page. The UI says "PDF page" where a label exists so the two aren't confused.

## 6. Architectural changes and decisions

- **Extraction is pure** (bytes in, chunks out) and isolated in `integrations/documents/`. Storage, database and audit logic live in `document_service`.
- **Storage is content-addressed.** Filenames never become paths, which removes path-traversal risk, and identical files are stored once.
- **Locators come from the document, not from typing.** This removes a common source of citation error. The PDF page label is preferred because it's what a reader will find printed on the page; the physical page is kept for disambiguation.
- **Evidence must be verbatim from its passage.** This is the same anti-paraphrase rule as AI claim extraction, now applied to human selection from documents.
- **Automatic access upgrade only on successful extraction,** and audited. A failed upload proves nothing about access.

## 7. Risks identified

- **Untrusted file parsing.** PyMuPDF and python-docx parse user-supplied files. Mitigations: content-based type checks, a size cap, a page cap, a zip-bomb guard, and exception containment. For multi-user deployment, extraction should run in an isolated worker (CF-13).
- **Copyright of stored documents.** Full texts are stored locally in the workspace. That is appropriate for a private research copy, but sharing or deploying needs a policy (spec §05.11 and §10.8).
- **Extraction quality varies with the PDF.** Multi-column layouts, footnotes and tables may be ordered imperfectly. Researchers see the passage text before recording it, and the verbatim rule is checked against what was extracted.

## 8. Next milestone

**Milestone 7: Knowledge Library.**
- Search across dossiers, sources, claims and evidence.
- Filters and browsing.
- Project organisation.
- Some carried-forward items fit here: editing and unlinking (CF-10), source dependencies (CF-01) and the source-quality score (CF-02).
