"""Pure HTML builders: escaping, sample stamping, honest citations, accessible status."""

from datetime import date

from schemas.views import ClaimView, EvidenceView, ProjectView, SourceView
from ui.components import (
    card_html,
    citation_block_html,
    claim_panel_html,
    epistemic_legend_html,
    evidence_html,
    locator_text,
    project_card_html,
    roadmap_html,
    score_meter_html,
    source_card_html,
    workflow_stepper_html,
)

XSS = '<script>alert("x")</script>'


def _source(**overrides) -> SourceView:
    base = dict(
        id=1, title="Gazetteer", author=None, publisher=None, publication_date=None,
        source_type="primary", access_status="full_text_accessible", source_url=None,
        archive_reference=None, access_date=None,
    )
    base.update(overrides)
    return SourceView(**base)


def test_card_escapes_all_text():
    html = card_html(XSS, XSS, meta=[XSS], badges=[(XSS, "info")], footer=[XSS])
    assert "<script>" not in html
    assert "&lt;script&gt;" in html


def test_sample_items_are_stamped_and_real_items_are_not():
    real = ProjectView(1, "Real", None, "documentary", "active", None)
    sample = ProjectView(-1, "Sample", None, "documentary", "active", None, is_sample=True)
    assert "rr-sample-stamp" not in project_card_html(real)
    assert "rr-sample-stamp" in project_card_html(sample)
    assert "rr-card-sample" in project_card_html(sample)


def test_citation_uses_only_recorded_fields():
    html = citation_block_html(_source())
    assert "<em>Gazetteer</em>." in html
    assert "None" not in html
    assert "Accessed" not in html and "Archive ref" not in html


def test_citation_full_fields_escaped():
    html = citation_block_html(_source(
        author="A & B", publisher="P", publication_date="c. 1857",
        archive_reference="REF/1", source_url="https://example.org/?a=1&b=2",
        access_date=date(2026, 11, 1),
    ), locator="p. 42")
    assert "A &amp; B" in html
    assert "c. 1857" in html and "p. 42" in html and "Archive ref. REF/1" in html
    assert "a=1&amp;b=2" in html
    assert "Accessed 01 Nov 2026" in html


def test_inaccessible_source_says_it_was_not_inspected():
    assert "could not be inspected" in citation_block_html(_source(access_status="inaccessible"))
    assert "not yet inspected" in citation_block_html(_source(access_status="discovered"))
    assert "rr-cite-note" not in citation_block_html(_source())


def test_source_card_shows_type_and_access_as_text():
    html = source_card_html(_source(access_status="restricted"))
    assert "Primary source" in html and "Restricted" in html


def test_claim_without_evidence_warns():
    claim = ClaimView(1, "c", "factual", "unsupported", "unassessed", None, "s")
    assert "No evidence linked" in claim_panel_html(claim)


def test_claim_with_evidence_shows_locator_and_relationship():
    ev = EvidenceView(1, "excerpt", "page", "42", "Gazetteer", "contradicts")
    claim = ClaimView(1, "c", "factual", "disputed", "low", "sources disagree", "s", (ev,), 2)
    html = claim_panel_html(claim)
    assert "Disputed" in html and "Confidence: low" in html
    assert "Page 42" in html and "Contradicts" in html
    assert "sources disagree" in html and "2 citations" in html
    assert claim.has_contradicting_evidence


def test_locator_text():
    assert locator_text(None, None) == "No locator recorded"
    assert locator_text("timestamp", "00:12:30") == "Timestamp 00:12:30"
    assert locator_text(None, "f. 3r") == "f. 3r"


def test_evidence_relationship_class_is_escaped():
    html = evidence_html(EvidenceView(1, XSS, None, None, XSS, None))
    assert "<script>" not in html


def test_stepper_states_have_text_labels():
    html = workflow_stepper_html([("Input", "current", None), ("Plan", "unavailable", "M3"), ("X", "bogus", None)])
    assert "Current" in html and "Not yet available" in html and "Upcoming" in html
    assert "01" in html and "03" in html


def test_score_meter_clamps_and_handles_missing():
    assert "100/100" in score_meter_html("Novelty", 150)
    assert "0/100" in score_meter_html("Novelty", -5)
    assert "not scored" in score_meter_html("Novelty", None)


def test_epistemic_legend_lists_all_five_labels():
    html = epistemic_legend_html()
    for label in ["Verified fact", "Supported interpretation", "Unverified claim",
                  "Creative hypothesis", "Fictional invention"]:
        assert label in html


def test_roadmap_names_milestone():
    html = roadmap_html("Milestone 5", "summary", ["a"])
    assert "Not yet implemented" in html and "Milestone 5" in html
