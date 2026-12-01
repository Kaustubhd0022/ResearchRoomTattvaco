import pytest

from ui.components import BADGE_KINDS
from ui.status import EPISTEMIC_DESCRIPTIONS, STATUS_BADGES, badge_for, humanize
from core.enums import ClaimStatus, EpistemicLabel


@pytest.mark.parametrize("enum_cls", list(STATUS_BADGES), ids=lambda e: e.__name__)
def test_every_enum_value_has_an_explicit_label(enum_cls):
    mapping = STATUS_BADGES[enum_cls]
    assert set(mapping) == {m.value for m in enum_cls}
    for label, kind in mapping.values():
        assert label.strip(), "status must have a text label, not just a colour"
        assert kind in BADGE_KINDS


def test_unknown_value_falls_back_to_readable_label():
    assert badge_for(ClaimStatus, "some_new_state") == ("Some new state", "neutral")
    assert badge_for(ClaimStatus, None) == ("Not set", "neutral")


def test_every_epistemic_label_described():
    assert set(EPISTEMIC_DESCRIPTIONS) == set(EpistemicLabel)


def test_humanize():
    assert humanize("pending_review") == "Pending review"
