"""Prompt template model.

Versioning rules (spec §03.5 prompt version tracking, §11.6 regression testing):
- Every template has a ``name`` and an integer ``version``.
- Its ``content_hash`` covers the instructions, the input template and the
  output schema. ``prompts/versions.lock.json`` records the hash for each version.
- Changing any of those without bumping ``version`` fails
  ``tests/unit/test_prompts.py``. After bumping, regenerate the lock with
  ``python -m prompts.lock`` and re-run the evaluation tests.
- Every AI call logs name, version and hash, so outputs stay traceable to the
  exact prompt that produced them.
"""

from __future__ import annotations

import hashlib
import json
import string
from dataclasses import dataclass, field

from pydantic import BaseModel


@dataclass(frozen=True)
class RenderedPrompt:
    instructions: str
    input_text: str


@dataclass(frozen=True)
class PromptTemplate:
    name: str
    version: int
    description: str
    instructions: str
    input_template: str
    output_schema: type[BaseModel]
    max_output_tokens: int | None = None
    required_variables: frozenset[str] = field(init=False)

    def __post_init__(self) -> None:
        names = {
            fname for _, fname, _, _ in string.Formatter().parse(self.input_template) if fname
        }
        object.__setattr__(self, "required_variables", frozenset(names))

    @property
    def content_hash(self) -> str:
        payload = json.dumps(
            {
                "instructions": self.instructions,
                "input_template": self.input_template,
                "schema": self.output_schema.model_json_schema(),
                "max_output_tokens": self.max_output_tokens,
            },
            sort_keys=True,
        )
        return hashlib.sha256(payload.encode()).hexdigest()

    def render(self, **variables: str) -> RenderedPrompt:
        missing = self.required_variables - variables.keys()
        if missing:
            raise ValueError(f"Prompt {self.name!r} missing variables: {sorted(missing)}")
        unexpected = variables.keys() - self.required_variables
        if unexpected:
            raise ValueError(f"Prompt {self.name!r} got unexpected variables: {sorted(unexpected)}")
        return RenderedPrompt(
            instructions=self.instructions,
            input_text=self.input_template.format(**{k: str(v) for k, v in variables.items()}),
        )
