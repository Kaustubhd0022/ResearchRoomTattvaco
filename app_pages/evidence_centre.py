"""Evidence Centre — sources, evidence, claims, verification, audit (spec §00 5.7, §05).

Working in Milestone 5. All rules live in services/evidence_service.py; this page
only collects input and shows results and rule messages.
"""

import streamlit as st
from pydantic import ValidationError

from config import get_settings
from core.access import can
from core.enums import (
    AccessStatus, ClaimStatus, ClaimType, ConfidenceLevel, EvidenceRelationship, LocatorType,
    SourceDependencyType, SourceType,
)
from core.exceptions import AIError, ResearchRoomError
from schemas.evidence import (
    MAX_EXCERPT_CHARS,
    ClaimInput,
    EvidenceInput,
    LinkInput,
    SourceClassificationInput,
    VerificationInput,
)
from schemas.research import first_error
from services import ai_assist_service, document_service, evidence_service, research_service
from services import source_quality_service as sq
from services.citation_audit_service import CRITICAL, INFO, WARNING, audit_session
from ui import demo
from ui.components import (
    audit_issue_html,
    badge_html,
    card_html,
    claim_detail_html,
    claim_panel_html,
    document_html,
    empty_state,
    passage_html,
    evidence_item_html,
    render_cards,
    stat_card,
)
from ui.guards import load, require_database
from ui.layout import page_header, section_heading
from ui.status import STATUS_BADGES, badge_for, label_for

ACTIVE_KEY = "rs_active_session"  # shared with the Research Studio
DOC_STATUS_TEXT = {"completed": "text extracted", "failed": "extraction failed", "processing": "processing"}
STATUS_DEFINITIONS = {
    "unsupported": "No evidence has been linked yet.",
    "pending_review": "Evidence is linked and awaiting a reviewer's decision.",
    "supported": "Inspected evidence with an exact locator supports the claim, and nothing linked contradicts it.",
    "disputed": "Credible sources disagree. Both accounts are preserved.",
    "contradicted": "The weight of evidence contradicts the claim.",
    "withdrawn": "Removed from consideration. Its history and evidence are kept.",
}


def _html(markup: str) -> None:
    st.markdown(markup, unsafe_allow_html=True)


def _show_error(exc: Exception) -> None:
    if isinstance(exc, ValidationError):
        st.error(first_error(exc))
    elif isinstance(exc, (AIError, ResearchRoomError)):
        st.error(getattr(exc, "user_message", str(exc)) if isinstance(exc, AIError) else str(exc))
    else:
        raise exc


page_header(
    "Evidence Centre",
    "Inspect sources, record evidence with exact locators, link it to claims and verify them. "
    "A claim is only supported when recorded evidence supports it.",
    eyebrow="Knowledge",
)
require_database()
settings = get_settings()

choices = dict(load(research_service.session_choices))
if not choices:
    empty_state("No research yet", "Create research in the Research Studio, register sources, then record evidence here.")
    if demo.samples_enabled():
        section_heading("Sample layout")
        render_cards(demo.SAMPLE_CLAIMS, claim_panel_html)
    st.stop()

if st.session_state.get(ACTIVE_KEY) not in choices:
    raw = st.query_params.get("session")
    st.session_state[ACTIVE_KEY] = int(raw) if raw and raw.isdigit() and int(raw) in choices else next(iter(choices))
sid = st.selectbox("Research session", list(choices), index=list(choices).index(st.session_state[ACTIVE_KEY]),
                   format_func=lambda v: choices[v])
if sid != st.session_state[ACTIVE_KEY]:
    st.session_state[ACTIVE_KEY] = sid
st.query_params["session"] = str(sid)

sources = load(evidence_service.session_source_items, sid)
evidence = load(evidence_service.session_evidence, sid)
claims = load(evidence_service.session_claims, sid)
documents = load(document_service.session_documents, sid)
quality = load(sq.latest_quality, [x.id for x in sources])
dependencies = load(sq.session_dependencies, sid)
report = load(audit_session, sid)
contradictions = [c for c in claims if c.verification_status in ("disputed", "contradicted")
                  or c.links_of("contradicts")]

cols = st.columns(5)
for col, (label, value, note) in zip(cols, [
    ("Sources", len(sources), None), ("Evidence records", len(evidence), None),
    ("Claims", len(claims), f"{report.claims_supported} supported"),
    ("Contradictions", len(contradictions), None),
    ("Audit", "Pass" if report.passed else f"{len(report.critical)} critical",
     f"{sum(i.severity == WARNING for i in report.issues)} warnings"),
]):
    with col:
        stat_card(label, value, note)

st.write("")
with st.expander("What the verification statuses mean"):
    for value, definition in STATUS_DEFINITIONS.items():
        _html(f"{badge_html(*STATUS_BADGES[ClaimStatus][value])} &nbsp; {definition}")

tabs = st.tabs(["Sources & evidence", "Documents", "Claims", "Contradictions", "Citation audit", "Research gaps"])

# --- Sources & evidence ----------------------------------------------------------------

with tabs[0]:
    if not sources:
        empty_state("No sources registered", "Find and add sources in the Research Studio first.")
    for src in sources:
        badges = [badge_for(SourceType, src.source_type), badge_for(AccessStatus, src.access_status)]
        if src.is_retracted:
            badges.insert(0, ("Retracted", "error"))
        if src.id in quality:
            badges.append((f"Quality {quality[src.id].total}/100 · editorial aid", "info"))
        for dep in dependencies:
            if dep.source_id == src.id:
                badges.append((f"{dep.dependency_type.replace('_', ' ')}: {dep.depends_on_title[:40]}", "warning"))
        _html(card_html(src.title, badges=badges, meta=[src.author and src.author[:160], src.publication_date, src.publisher],
                        footer=[f"{src.evidence_count} evidence record{'s' if src.evidence_count != 1 else ''}",
                                f"DOI {src.doi}" if src.doi else None]))
        c1, c2, c3 = st.columns(3)
        with c3.expander("Upload document (PDF, DOCX)"):
            upload = st.file_uploader("Full text of this source", type=["pdf", "docx"], key=f"upload_{src.id}",
                                      help="Stored privately in this workspace. Text is extracted with page "
                                           "or paragraph locators. Scanned PDFs without a text layer are not "
                                           "supported yet.")
            if upload is not None and st.button("Upload and extract", key=f"do_upload_{src.id}"):
                try:
                    with st.spinner("Extracting text…"):
                        res = document_service.upload_document(sid, src.id, upload.name, upload.getvalue())
                    if res.duplicate:
                        st.info("This exact file is already attached to this source.")
                    elif res.status == "completed":
                        st.toast(f"Extracted {res.chunk_count} passages"
                                 + (f" from {res.page_count} pages" if res.page_count else ""))
                        st.rerun()
                    else:
                        st.error(f"**Text could not be extracted.** {res.error}")
                except ResearchRoomError as exc:
                    _show_error(exc)
            for d in [d for d in documents if d.source_id == src.id]:
                st.caption(f"📄 {d.filename} · {DOC_STATUS_TEXT.get(d.status, d.status)}"
                           + (f" · {d.chunk_count} passages" if d.status == "completed" else ""))
        with c1.expander("Classify / access status"):
            with st.form(f"classify_{src.id}", border=False):
                stype = st.selectbox("Source type", [t.value for t in SourceType],
                                     index=[t.value for t in SourceType].index(src.source_type),
                                     format_func=lambda v: label_for(SourceType, v), key=f"stype_{src.id}")
                access = st.selectbox("Access status", [a.value for a in AccessStatus],
                                      index=[a.value for a in AccessStatus].index(src.access_status),
                                      format_func=lambda v: label_for(AccessStatus, v), key=f"access_{src.id}")
                note = st.text_input("Reason for change *", key=f"cnote_{src.id}",
                                     placeholder="e.g. Read the full text via the open-access PDF")
                if st.form_submit_button("Save classification"):
                    try:
                        evidence_service.classify_source(SourceClassificationInput(
                            source_id=src.id, source_type=stype, access_status=access, note=note))
                        st.rerun()
                    except (ValidationError, ResearchRoomError) as exc:
                        _show_error(exc)
        with c2.expander("Add evidence"):
            with st.form(f"evidence_{src.id}", border=False, clear_on_submit=True):
                excerpt = st.text_area(f"Excerpt * (max {MAX_EXCERPT_CHARS} characters — short quotations only)",
                                       key=f"excerpt_{src.id}", max_chars=MAX_EXCERPT_CHARS, height=110)
                lc1, lc2 = st.columns([1, 2])
                ltype = lc1.selectbox("Locator", [l.value for l in LocatorType],
                                      format_func=lambda v: v.replace("_", " ").capitalize(), key=f"ltype_{src.id}")
                lvalue = lc2.text_input("Locator value *", key=f"lvalue_{src.id}",
                                        placeholder="e.g. 42, 3.2, 00:12:30, File 14/2")
                enotes = st.text_input("Notes", key=f"enotes_{src.id}")
                if st.form_submit_button("Record evidence"):
                    try:
                        evidence_service.add_evidence(EvidenceInput(
                            source_id=src.id, research_session_id=sid, excerpt=excerpt,
                            locator_type=ltype, locator_value=lvalue, notes=enotes))
                        st.rerun()
                    except (ValidationError, ResearchRoomError) as exc:
                        _show_error(exc)
        if src.access_status in ("discovered", "metadata_available", "access_unknown"):
            st.caption("This source is recorded as not yet inspected. Once you have read it, update its access status.")
        with st.expander("Quality & shared origins"):
            q1, q2 = st.columns(2)
            with q1.form(f"quality_{src.id}", border=False):
                st.markdown("**Source quality** · editorial aid, not a probability of truth")
                prev = quality.get(src.id)
                scores = {}
                for key, label, maximum in sq.QUALITY_DIMENSIONS:
                    scores[key] = st.slider(f"{label} (0–{maximum})", 0, maximum,
                                            value=prev.scores[key] if prev else maximum // 2,
                                            key=f"q_{key}_{src.id}")
                qrat = st.text_area("Rationale *", key=f"q_rat_{src.id}", height=70,
                                    placeholder="Why these scores? e.g. peer-reviewed, but relies on one archive")
                if st.form_submit_button("Save assessment"):
                    try:
                        sq.assess_quality(sq.QualityInput(source_id=src.id, research_session_id=sid,
                                                          rationale=qrat, **scores))
                        st.rerun()
                    except (ValidationError, ResearchRoomError) as exc:
                        _show_error(exc)
                if prev:
                    st.caption(f"Current: {prev.total}/100 — {prev.rationale}")
            with q2:
                st.markdown("**Shared origins** — sources that repeat or derive from each other are not "
                            "independent corroboration.")
                others = {o.id: o.title for o in sources if o.id != src.id}
                if others:
                    with st.form(f"dep_{src.id}", border=False):
                        dep_on = st.selectbox("This source…", list(others), format_func=lambda v, o=others: o[v][:80],
                                              key=f"dep_on_{src.id}")
                        dtype = st.selectbox("Relationship", [d.value for d in SourceDependencyType],
                                             format_func=lambda v: {"derived_from": "…derives from",
                                                                    "repeats": "…repeats",
                                                                    "same_original": "…shares an original with"}[v],
                                             key=f"dep_type_{src.id}")
                        dnotes = st.text_input("Notes", key=f"dep_notes_{src.id}",
                                               placeholder="e.g. both reprint the same 1910 report")
                        if st.form_submit_button("Record shared origin"):
                            try:
                                sq.add_dependency(sq.DependencyInput(source_id=src.id, depends_on_source_id=dep_on,
                                                                     dependency_type=dtype, notes=dnotes or None))
                                st.rerun()
                            except (ValidationError, ResearchRoomError) as exc:
                                _show_error(exc)
                else:
                    st.caption("Register another source to record a dependency.")
                for dep in [d for d in dependencies if src.id in (d.source_id, d.depends_on_source_id)]:
                    st.caption(f"• {dep.source_title[:50]} — {dep.dependency_type.replace('_', ' ')} — "
                               f"{dep.depends_on_title[:50]}" + (f" ({dep.notes})" if dep.notes else ""))
                    rcol1, rcol2 = st.columns([3, 1], vertical_alignment="bottom")
                    rreason = rcol1.text_input("Reason to remove", key=f"dep_rm_r_{dep.id}_{src.id}",
                                               label_visibility="collapsed", placeholder="Reason to remove")
                    if rcol2.button("Remove", key=f"dep_rm_{dep.id}_{src.id}"):
                        try:
                            sq.remove_dependency(dep.id, rreason)
                            st.rerun()
                        except ResearchRoomError as exc:
                            _show_error(exc)

    if evidence:
        st.write("")
        section_heading(f"Evidence ({len(evidence)})")
        for e in evidence:
            _html(evidence_item_html(e))
            key = f"extract_{e.id}"
            if st.button("Extract claims with AI", key=f"btn_{key}", disabled=not settings.ai_ready):
                try:
                    with st.spinner("Reading the excerpt…"):
                        st.session_state[key] = ai_assist_service.extract_claims(e.id)
                except AIError as exc:
                    _show_error(exc)
            result = st.session_state.get(key)
            if result is not None:
                if not result.candidates:
                    st.info("The model found nothing claim-worthy in this excerpt.")
                else:
                    with st.form(f"import_{e.id}", border=True):
                        st.markdown(f"**Candidate claims** · AI-extracted by `{result.model}` · tick to import "
                                    "(imported claims start as *pending review*)")
                        picks = []
                        for i, cv in enumerate(result.candidates):
                            c = cv.candidate
                            flag = "" if cv.basis_found else " ⚠️ quoted basis NOT found in the excerpt"
                            label = (f"{c.claim_text}  \n_{c.relationship.replace('_', ' ')} · {c.claim_type}"
                                     f"{' · opinion' if c.is_opinion else ''} · basis: “{c.excerpt_basis}”{flag}_")
                            if st.checkbox(label, value=cv.basis_found, key=f"pick_{e.id}_{i}"):
                                picks.append(c)
                        if st.form_submit_button("Import selected claims"):
                            ai_assist_service.import_candidates(sid, e.id, picks, result.usage_log_id)
                            del st.session_state[key]
                            st.rerun()

# --- Documents -------------------------------------------------------------------------

with tabs[1]:
    if not documents:
        empty_state("No documents uploaded",
                    "Upload a PDF or DOCX to a source under Sources & evidence. Its text is split into "
                    "passages with page or paragraph locators, so evidence can be recorded precisely.")
    else:
        for d in documents:
            _html(document_html(d))
            if can("editorial.decide"):
                with st.expander(f"Delete {d.filename}"):
                    with st.form(f"del_doc_{d.id}", border=False):
                        st.caption("Removes the file and its passages. Evidence already recorded from it is kept, "
                                   "with its excerpt and locator.")
                        dreason = st.text_input("Reason *", key=f"del_reason_{d.id}",
                                                placeholder="e.g. uploaded the wrong edition")
                        if st.form_submit_button("Delete document"):
                            try:
                                document_service.delete_document(d.id, dreason)
                                st.toast(f"Deleted {d.filename}")
                                st.rerun()
                            except ResearchRoomError as exc:
                                _show_error(exc)
        ready = {d.id: d for d in documents if d.status == "completed"}
        if ready:
            st.write("")
            doc_id = st.selectbox("Browse passages in", list(ready),
                                  format_func=lambda v: f"{ready[v].filename} — {ready[v].source_title[:60]}",
                                  key=f"doc_pick_{sid}")
            query = st.text_input("Search this document", key=f"doc_q_{doc_id}",
                                  placeholder="All words must appear in the passage, e.g. monsoon August")
            passages = document_service.document_chunks(doc_id, query or None)
            st.caption(f"{len(passages)} passage{'s' if len(passages) != 1 else ''}"
                       + (f" matching “{query}”" if query else "") + " · showing up to 30")
            for c in passages[:30]:
                _html(passage_html(c, query))
                with st.expander("Use as evidence"):
                    with st.form(f"pe_{c.id}", border=False):
                        loc_type, loc_value = c.locator
                        st.caption(f"Locator (from the document): {loc_type} {loc_value}")
                        excerpt = st.text_area(
                            f"Excerpt — shorten if needed, but do not reword (max {MAX_EXCERPT_CHARS} characters)",
                            value=c.text[:MAX_EXCERPT_CHARS], key=f"pe_text_{c.id}", height=120)
                        pnotes = st.text_input("Notes", key=f"pe_notes_{c.id}")
                        if st.form_submit_button("Record evidence from passage"):
                            try:
                                document_service.evidence_from_chunk(sid, c.id, excerpt, pnotes or None)
                                st.toast("Evidence recorded")
                                st.rerun()
                            except ResearchRoomError as exc:
                                _show_error(exc)

# --- Claims ----------------------------------------------------------------------------

with tabs[2]:
    with st.expander("＋ New claim"):
        with st.form("new_claim", border=False, clear_on_submit=True):
            text = st.text_area("Claim *", height=80, placeholder="One factual proposition to verify")
            ctype = st.selectbox("Type", [t.value for t in ClaimType], format_func=lambda v: label_for(ClaimType, v))
            if st.form_submit_button("Create claim", type="primary"):
                try:
                    evidence_service.create_claim(ClaimInput(research_session_id=sid, claim_text=text, claim_type=ctype))
                    st.rerun()
                except ValidationError as exc:
                    _show_error(exc)

    statuses = st.multiselect("Verification status", [s.value for s in ClaimStatus],
                              format_func=lambda v: label_for(ClaimStatus, v), placeholder="All statuses")
    shown = [c for c in claims if not statuses or c.verification_status in statuses]
    if not shown:
        empty_state("No claims", "Create claims by hand, or extract them from evidence with AI.")
    evidence_options = {e.id: f"{e.source_title[:60]} · {e.locator_type} {e.locator_value} · “{e.excerpt[:60]}…”"
                        for e in evidence}
    for c in shown:
        _html(claim_detail_html(c))
        k1, k2, k3, k4 = st.columns(4)
        with k1.expander("Link evidence"):
            linked = {l.evidence.id for l in c.links}
            available = [eid for eid in evidence_options if eid not in linked]
            if not available:
                st.caption("No unlinked evidence in this research. Record evidence first.")
            else:
                with st.form(f"link_{c.id}", border=False):
                    eid = st.selectbox("Evidence", available, format_func=lambda v: evidence_options[v], key=f"le_{c.id}")
                    rel = st.selectbox("Relationship", [r.value for r in EvidenceRelationship],
                                       format_func=lambda v: label_for(EvidenceRelationship, v), key=f"lr_{c.id}")
                    notes = st.text_input("Reviewer notes (required for contradicting evidence)", key=f"ln_{c.id}")
                    if st.form_submit_button("Link"):
                        try:
                            evidence_service.link_evidence(LinkInput(claim_id=c.id, evidence_id=eid,
                                                                     relationship=rel, reviewer_notes=notes))
                            st.rerun()
                        except (ValidationError, ResearchRoomError) as exc:
                            _show_error(exc)
        with k2.expander("Verify"):
            with st.form(f"verify_{c.id}", border=False):
                status = st.selectbox("Status", [s.value for s in ClaimStatus],
                                      index=[s.value for s in ClaimStatus].index(c.verification_status),
                                      format_func=lambda v: label_for(ClaimStatus, v), key=f"vs_{c.id}")
                conf = st.selectbox("Confidence", [x.value for x in ConfidenceLevel],
                                    index=[x.value for x in ConfidenceLevel].index(c.confidence_level),
                                    format_func=lambda v: v.capitalize(), key=f"vc_{c.id}")
                rationale = st.text_area("Rationale (required unless unassessed)", value=c.confidence_rationale or "",
                                         key=f"vr_{c.id}", height=80)
                if st.form_submit_button("Save verification"):
                    try:
                        evidence_service.set_verification(VerificationInput(
                            claim_id=c.id, status=status, confidence=conf, rationale=rationale))
                        st.rerun()
                    except (ValidationError, ResearchRoomError) as exc:
                        _show_error(exc)
        with k3.expander("AI second opinion"):
            if not c.links:
                st.caption("Link evidence first.")
            for link in c.links:
                if st.button(f"Check “{link.evidence.source_title[:30]}…” ({link.relationship.replace('_', ' ')})",
                             key=f"ai_{link.id}", disabled=not settings.ai_ready):
                    try:
                        with st.spinner("Checking…"):
                            ai_assist_service.check_support(link.id)
                        st.rerun()
                    except AIError as exc:
                        _show_error(exc)
            st.caption("Advisory only: never changes the claim or the link.")
        with k4.expander("Correct"):
            with st.form(f"edit_{c.id}", border=False):
                new_text = st.text_area("Claim wording", value=c.claim_text, key=f"et_{c.id}", height=80)
                ereason = st.text_input("Reason *", key=f"er_{c.id}")
                if st.form_submit_button("Save wording"):
                    try:
                        if evidence_service.edit_claim_text(c.id, new_text, ereason):
                            st.toast("Wording changed — verification reset for re-review")
                        st.rerun()
                    except ResearchRoomError as exc:
                        _show_error(exc)
            st.caption("Changing a reviewed claim's wording resets it to pending review.")
            for link in c.links:
                with st.form(f"unlink_{link.id}", border=False):
                    st.caption(f"{link.relationship.replace('_', ' ')} · {link.evidence.source_title[:40]} · "
                               f"“{link.evidence.excerpt[:50]}…”")
                    ureason = st.text_input("Reason to unlink", key=f"ur_{link.id}")
                    if st.form_submit_button("Unlink evidence"):
                        try:
                            evidence_service.unlink_evidence(link.id, ureason)
                            st.rerun()
                        except ResearchRoomError as exc:
                            _show_error(exc)
    if demo.samples_enabled():
        st.write("")
        section_heading("Sample content")
        render_cards(demo.SAMPLE_CLAIMS, claim_panel_html)

# --- Contradictions ---------------------------------------------------------------------

with tabs[3]:
    st.caption("Where sources disagree, both accounts are kept and the exact point of disagreement is recorded "
               "in the reviewer note. The most convenient account is never silently chosen.")
    if contradictions:
        for c in contradictions:
            _html(claim_detail_html(c))
    else:
        empty_state("No contradictions recorded", "Disputed claims and contradicting evidence appear here.")

# --- Citation audit ---------------------------------------------------------------------

with tabs[4]:
    _html(f'{badge_html("Passed — no critical issues", "success") if report.passed else badge_html(f"{len(report.critical)} critical issue(s)", "error")} '
          f'<span class="rr-meta">&nbsp;{report.claims_total} claims · {report.citations_total} citations · '
          f'AI second opinion on {report.links_ai_checked} of {report.links_total} links</span>')
    st.caption(report.notes[0])
    if not report.issues:
        empty_state("No issues found", "Every recorded claim passes the citation audit.")
    for severity, heading in ((CRITICAL, "Critical"), (WARNING, "Warnings"), (INFO, "Notes")):
        group = [i for i in report.issues if i.severity == severity]
        if group:
            section_heading(f"{heading} ({len(group)})")
            for issue in group:
                _html(audit_issue_html(issue))

# --- Research gaps ----------------------------------------------------------------------

with tabs[5]:
    plan = research_service.latest_plan(sid)
    unlinked = [c for c in claims if not c.links and c.verification_status != "withdrawn"]
    if plan:
        section_heading("Uncertainties from the research plan")
        st.markdown("\n".join(f"- {u}" for u in plan.plan.get("known_uncertainties", [])) or "_None listed._")
        section_heading("Supporting questions")
        st.markdown("\n".join(f"- {q}" for q in plan.plan.get("supporting_questions", [])) or "_None listed._")
    section_heading(f"Claims with no evidence ({len(unlinked)})")
    if unlinked:
        st.markdown("\n".join(f"- {c.claim_text}" for c in unlinked))
    else:
        st.caption("Every claim has at least one evidence link.")
