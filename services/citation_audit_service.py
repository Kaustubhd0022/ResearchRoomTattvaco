"""Citation audit (spec §07.8, §11.2).

Checks recorded claims, links and citations. It separates *existence* (a citation
with a locator to a real, inspected source) from *correctness* (does the cited
material support the claim — judged by the reviewer's link, optionally with an AI
second opinion). Critical failures follow spec §11.2: a high score cannot
override them.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from schemas.evidence import ClaimDetail
from services.evidence_service import CONTRADICTING, SUPPORTING, session_claims
from services.source_quality_service import origin_groups

CRITICAL, WARNING, INFO = "critical", "warning", "info"
UNINSPECTED = {"discovered", "metadata_available", "access_unknown"}
UNREACHABLE = {"inaccessible", "removed"}
VERIFIED_STATUSES = {"supported"}
AI_DISAGREES = {"supports": {"insufficient", "contradicts"},
                "partially_supports": {"insufficient", "contradicts"},
                "contradicts": {"supports"}, "contextualizes": set()}


@dataclass(frozen=True)
class AuditIssue:
    severity: str
    code: str
    claim_id: int
    claim_text: str
    message: str


@dataclass(frozen=True)
class AuditReport:
    issues: tuple[AuditIssue, ...]
    claims_total: int
    claims_supported: int
    claims_unverified: int
    citations_total: int
    links_ai_checked: int
    links_total: int
    notes: tuple[str, ...] = field(default_factory=tuple)

    @property
    def critical(self) -> list[AuditIssue]:
        return [i for i in self.issues if i.severity == CRITICAL]

    @property
    def passed(self) -> bool:
        return not self.critical


def _issues_for(claim: ClaimDetail) -> list[AuditIssue]:
    out: list[AuditIssue] = []

    def add(sev, code, msg):
        out.append(AuditIssue(sev, code, claim.id, claim.claim_text, msg))

    supporting = claim.links_of(*SUPPORTING)
    contradicting = claim.links_of(*CONTRADICTING)
    status = claim.verification_status

    if status in VERIFIED_STATUSES:
        if not supporting:
            add(CRITICAL, "verified_without_evidence",
                "Presented as supported, but no supporting evidence is linked.")
        if contradicting:
            add(CRITICAL, "hidden_contradiction",
                "Marked supported while contradicting evidence is linked. Mark it disputed or contradicted.")
        if supporting and all(l.evidence.source_access_status in UNREACHABLE for l in supporting):
            add(CRITICAL, "unreachable_source_only",
                "Supported only by sources recorded as inaccessible or removed.")
        if claim.confidence_level == "unassessed":
            add(WARNING, "confidence_unassessed", "Supported, but confidence has not been assessed.")
        supporting_sources = {l.evidence.source_id for l in supporting}
        if len(supporting_sources) == 1:
            add(INFO, "single_source", "Supported by a single source; no independent corroboration recorded.")
        elif supporting_sources and len(origin_groups(supporting_sources)) == 1:
            add(WARNING, "shared_origin",
                f"Supported by {len(supporting_sources)} sources that share one origin (recorded dependency); "
                "repetition is not independent corroboration.")

    cited_evidence = {c.evidence_id for c in claim.citations}
    for link in supporting:
        ev = link.evidence
        if not ev.locator_value:
            add(WARNING, "missing_locator", f"Evidence from “{ev.source_title}” has no locator.")
        if ev.source_access_status in UNINSPECTED:
            add(WARNING, "source_not_inspected",
                f"“{ev.source_title}” is still recorded as {ev.source_access_status.replace('_', ' ')}; "
                "confirm the excerpt was checked against the source and update its access status.")
        if ev.source_retracted:
            add(WARNING, "retracted_source",
                f"“{ev.source_title}” is reported as retracted by its catalogue; do not rely on it without review.")
        if ev.id not in cited_evidence:
            add(WARNING, "missing_citation", f"Supporting evidence from “{ev.source_title}” has no citation.")
    for c in claim.citations:
        if not c.locator:
            add(WARNING, "citation_without_locator", "A citation has no page/section/timestamp locator.")
    for link in claim.links:
        a = link.ai_assessment
        if a and a.get("assessment") in AI_DISAGREES.get(link.relationship, set()):
            add(INFO, "ai_disagrees",
                f"AI second opinion says “{a['assessment'].replace('_', ' ')}” for a link recorded as "
                f"“{link.relationship.replace('_', ' ')}”: {a.get('rationale', '')}")
    if status in ("disputed",) and not (supporting and contradicting):
        add(CRITICAL, "dispute_without_both_sides", "Marked disputed without evidence on both sides.")
    return out


def audit_session(research_session_id: int) -> AuditReport:
    claims = session_claims(research_session_id)
    issues: list[AuditIssue] = []
    for claim in claims:
        issues.extend(_issues_for(claim))
    order = {CRITICAL: 0, WARNING: 1, INFO: 2}
    issues.sort(key=lambda i: (order[i.severity], i.claim_id))
    links = [l for c in claims for l in c.links]
    return AuditReport(
        issues=tuple(issues),
        claims_total=len(claims),
        claims_supported=sum(c.verification_status == "supported" for c in claims),
        claims_unverified=sum(c.verification_status in ("unsupported", "pending_review") for c in claims),
        citations_total=sum(len(c.citations) for c in claims),
        links_ai_checked=sum(1 for l in links if l.ai_assessment),
        links_total=len(links),
        notes=(
            "Citation existence is not citation correctness. Correctness here rests on the reviewer's "
            "recorded relationship for each link, plus an AI second opinion where one was run.",
        ),
    )
