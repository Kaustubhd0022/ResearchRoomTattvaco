"""Provider-neutral boundary for language-model calls.

Services depend on the ``LLMClient`` protocol, never on a vendor SDK, so the
provider can be swapped or stubbed in tests.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Generic, Protocol, TypeVar

from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)


@dataclass(frozen=True)
class LLMUsage:
    input_tokens: int | None
    output_tokens: int | None
    total_tokens: int | None


@dataclass(frozen=True)
class LLMResult(Generic[T]):
    output: T
    model: str
    response_id: str | None
    usage: LLMUsage
    latency_ms: int


class LLMClient(Protocol):
    provider: str

    def generate_structured(
        self,
        *,
        model: str,
        instructions: str,
        input_text: str,
        schema: type[T],
        max_output_tokens: int | None = None,
    ) -> LLMResult[T]:
        """Return output validated against ``schema``.

        Raises an ``AIError`` subclass on any failure; never returns unvalidated output.
        """
        ...
