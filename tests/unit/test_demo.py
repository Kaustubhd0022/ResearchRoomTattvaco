"""Sample content must be unmistakable and never available in production."""

import pytest

from config import reset_settings_cache
from ui import demo


@pytest.mark.parametrize("item", demo.ALL_SAMPLES, ids=lambda i: f"{type(i).__name__}{i.id}")
def test_every_sample_is_flagged_and_titled_as_sample(item):
    assert item.is_sample is True
    title = getattr(item, "title", None) or getattr(item, "claim_text")
    assert title.startswith("Sample")
    assert item.id < 0, "negative ids can never collide with stored records"


def test_sample_evidence_is_flagged():
    for claim in demo.SAMPLE_CLAIMS:
        assert all(e.is_sample for e in claim.evidence)


def test_samples_never_allowed_in_production(monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("DATABASE_URL", "postgresql://u@h/db")
    reset_settings_cache()
    assert demo.samples_allowed() is False


def test_samples_allowed_in_development(monkeypatch):
    monkeypatch.setenv("APP_ENV", "development")
    reset_settings_cache()
    assert demo.samples_allowed() is True
