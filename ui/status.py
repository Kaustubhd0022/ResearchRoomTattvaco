"""Display labels and badge styles for every controlled vocabulary.

Each status has a human-readable text label as well as a colour, so status is
never conveyed by colour alone (spec §06.7).
"""

from __future__ import annotations

from enum import StrEnum

from core.enums import (
    AccessStatus,
    ClaimStatus,
    ClaimType,
    ConfidenceLevel,
    CreativeStatus,
    DiscoveryStatus,
    DossierStatus,
    EpistemicLabel,
    EvidenceRelationship,
    ProductionFormat,
    PlanReviewStatus,
    ProjectStatus,
    ResearchDepth,
    ResearchSessionStatus,
    SourceType,
)

Badge = tuple[str, str]  # (label, kind)

STATUS_BADGES: dict[type[StrEnum], dict[str, Badge]] = {
    ClaimStatus: {
        "unsupported": ("Unsupported", "neutral"),
        "pending_review": ("Pending review", "warning"),
        "supported": ("Supported", "success"),
        "disputed": ("Disputed", "warning"),
        "contradicted": ("Contradicted", "error"),
        "withdrawn": ("Withdrawn", "neutral"),
    },
    ConfidenceLevel: {
        "high": ("Confidence: high", "success"),
        "medium": ("Confidence: medium", "info"),
        "low": ("Confidence: low", "warning"),
        "unassessed": ("Confidence: unassessed", "neutral"),
    },
    ClaimType: {
        "factual": ("Factual claim", "neutral"),
        "interpretation": ("Interpretation", "info"),
        "contextual": ("Context", "neutral"),
    },
    EvidenceRelationship: {
        "supports": ("Supports", "success"),
        "partially_supports": ("Partially supports", "info"),
        "contextualizes": ("Contextualises", "neutral"),
        "contradicts": ("Contradicts", "error"),
    },
    AccessStatus: {
        "discovered": ("Discovered", "neutral"),
        "metadata_available": ("Metadata only", "info"),
        "full_text_accessible": ("Full text accessible", "success"),
        "restricted": ("Restricted", "warning"),
        "inaccessible": ("Inaccessible", "error"),
        "removed": ("Removed", "error"),
        "access_unknown": ("Access unknown", "neutral"),
    },
    SourceType: {
        "primary": ("Primary source", "accent"),
        "secondary": ("Secondary source", "info"),
        "tertiary": ("Tertiary / discovery", "neutral"),
        "community_oral": ("Community / oral", "accent"),
        "unclassified": ("Unclassified", "neutral"),
    },
    ProjectStatus: {
        "active": ("Active", "success"),
        "on_hold": ("On hold", "warning"),
        "completed": ("Completed", "info"),
        "archived": ("Archived", "neutral"),
    },
    ResearchSessionStatus: {
        "draft": ("Draft", "neutral"),
        "planning": ("Planning", "info"),
        "in_progress": ("In progress", "accent"),
        "under_review": ("Under review", "warning"),
        "completed": ("Completed", "success"),
        "archived": ("Archived", "neutral"),
    },
    DossierStatus: {
        "draft": ("Draft", "neutral"),
        "in_review": ("In review", "warning"),
        "published": ("Published", "success"),
        "superseded": ("Superseded", "neutral"),
    },
    CreativeStatus: {
        "exploring": ("Exploring", "info"),
        "in_development": ("In development", "accent"),
        "shortlisted": ("Shortlisted", "success"),
        "parked": ("Parked", "neutral"),
        "rejected": ("Rejected", "neutral"),
    },
    DiscoveryStatus: {
        "candidate": ("Candidate", "neutral"),
        "under_review": ("Under review", "warning"),
        "approved": ("Approved", "success"),
        "rejected": ("Rejected", "neutral"),
        "archived": ("Archived", "neutral"),
    },
    EpistemicLabel: {
        "verified_fact": ("Verified fact", "success"),
        "supported_interpretation": ("Supported interpretation", "info"),
        "unverified_claim": ("Unverified claim", "warning"),
        "creative_hypothesis": ("Creative hypothesis", "accent"),
        "fictional_invention": ("Fictional invention", "neutral"),
    },
    ResearchDepth: {
        "quick_scan": ("Quick scan", "neutral"),
        "standard": ("Standard", "neutral"),
        "deep_investigation": ("Deep investigation", "neutral"),
    },
    PlanReviewStatus: {
        "unreviewed": ("Unreviewed", "warning"),
        "accepted": ("Accepted by researcher", "success"),
        "rejected": ("Rejected by researcher", "neutral"),
    },
    ProductionFormat: {
        "feature_film": ("Feature film", "neutral"),
        "limited_series": ("Limited series", "neutral"),
        "multi_season_series": ("Multi-season series", "neutral"),
        "documentary": ("Documentary", "neutral"),
        "docuseries": ("Docuseries", "neutral"),
        "anthology": ("Anthology", "neutral"),
        "short_film": ("Short film", "neutral"),
        "undecided": ("Format undecided", "neutral"),
    },
}

EPISTEMIC_DESCRIPTIONS = {
    EpistemicLabel.VERIFIED_FACT: "Supported by inspected evidence with an exact locator.",
    EpistemicLabel.SUPPORTED_INTERPRETATION: "An analytical reading that the evidence supports.",
    EpistemicLabel.UNVERIFIED_CLAIM: "Stated somewhere but not yet checked against evidence.",
    EpistemicLabel.CREATIVE_HYPOTHESIS: "A plausible narrative direction. Not established fact.",
    EpistemicLabel.FICTIONAL_INVENTION: "Invented for drama: composites, scenes and liberties.",
}


def humanize(value: str) -> str:
    return value.replace("_", " ").strip().capitalize()


def badge_for(enum_cls: type[StrEnum], value: str | None) -> Badge:
    if value is None:
        return ("Not set", "neutral")
    return STATUS_BADGES.get(enum_cls, {}).get(value, (humanize(value), "neutral"))


def label_for(enum_cls: type[StrEnum], value: str | None) -> str:
    return badge_for(enum_cls, value)[0]
