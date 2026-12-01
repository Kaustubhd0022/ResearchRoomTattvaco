"""Prompt templates: rendering, and version discipline enforced by the lock file."""

import dataclasses

import pytest
from pydantic import BaseModel

from prompts import REGISTRY, PromptTemplate
from prompts.lock import current_lock, read_lock


class Out(BaseModel):
    answer: str


def template(**overrides) -> PromptTemplate:
    base = dict(name="t", version=1, description="d", instructions="Sys.",
                input_template="Question: {question} in {region}", output_schema=Out)
    base.update(overrides)
    return PromptTemplate(**base)


def test_lock_matches_registry():
    """Fails when a prompt changes without a version bump, or the lock is stale.

    To fix: bump the template's version, then run `python -m prompts.lock`.
    """
    lock, current = read_lock(), current_lock()
    assert set(lock) == set(current), "Run `python -m prompts.lock` after adding/removing templates"
    for name, entry in current.items():
        locked = lock[name]
        if locked["version"] == entry["version"]:
            assert locked["sha256"] == entry["sha256"], (
                f"Prompt {name!r} changed without a version bump. Bump the version, "
                "then run `python -m prompts.lock`."
            )
        else:
            pytest.fail(f"Prompt {name!r} version bumped; run `python -m prompts.lock`.")


def test_registry_names_unique_and_versions_positive():
    for name, t in REGISTRY.items():
        assert t.name == name
        assert t.version >= 1


def test_render_substitutes_variables():
    rendered = template().render(question="Who?", region="Konkan")
    assert rendered.input_text == "Question: Who? in Konkan"
    assert rendered.instructions == "Sys."


def test_render_rejects_missing_and_unexpected_variables():
    with pytest.raises(ValueError, match="missing"):
        template().render(question="Who?")
    with pytest.raises(ValueError, match="unexpected"):
        template().render(question="Who?", region="x", extra="y")


def test_variables_are_not_reinterpreted_as_templates():
    rendered = template().render(question="{region}", region="x")
    assert rendered.input_text == "Question: {region} in x"


@pytest.mark.parametrize("field,value", [
    ("instructions", "Different."),
    ("input_template", "Q: {question} {region}"),
    ("max_output_tokens", 99),
])
def test_hash_changes_when_prompt_content_changes(field, value):
    original = template()
    changed = dataclasses.replace(original, **{field: value})
    assert changed.content_hash != original.content_hash


def test_hash_changes_when_schema_changes():
    class Other(BaseModel):
        answer: int

    assert template(output_schema=Other).content_hash != template().content_hash


def test_hash_ignores_description():
    assert template(description="other").content_hash == template().content_hash
