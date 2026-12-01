"""``LLMClient`` for OpenAI and OpenAI-compatible endpoints (e.g. Groq), using the
Responses API with strict structured outputs.

Compatible providers are selected with ``base_url``; the request shape, parsing
and error handling are identical.

Retry policy: the OpenAI SDK retries connection errors, timeouts, 408, 409, 429
and 5xx responses with exponential backoff, up to ``max_retries`` times. This
module configures that policy and translates SDK errors into Research Room's
AIError hierarchy. It never logs prompts, outputs or the API key.
"""

from __future__ import annotations

import time
from typing import TypeVar

import openai
from pydantic import BaseModel, ValidationError

from core.exceptions import (
    AIAuthenticationError,
    AIConfigurationError,
    AIRateLimitError,
    AIRefusalError,
    AIResponseError,
    AIServiceError,
)
from integrations.llm import LLMResult, LLMUsage

T = TypeVar("T", bound=BaseModel)


class OpenAIClient:
    def _parse_with_generation_retry(self, model, instructions, input_text, schema, kwargs):
        attempt = 0
        while True:
            try:
                return self._client.responses.parse(
                    model=model,
                    instructions=instructions,
                    input=input_text,
                    text_format=schema,
                    store=False,  # do not retain research prompts on the provider side
                    **kwargs,
                )
            except openai.BadRequestError as exc:
                if attempt < GENERATION_RETRIES and _is_generation_failure(exc):
                    attempt += 1
                    continue
                raise

    def __init__(
        self,
        api_key: str,
        *,
        provider: str = "openai",
        base_url: str | None = None,
        timeout_seconds: float = 60.0,
        max_retries: int = 2,
        http_client=None,
    ) -> None:
        """``http_client`` is passed through to the SDK (tests inject a mock transport)."""
        if not api_key:
            raise AIConfigurationError(f"API key for provider {provider!r} is not set")
        self.provider = provider
        self._client = openai.OpenAI(
            api_key=api_key,
            base_url=base_url,
            timeout=timeout_seconds,
            max_retries=max_retries,
            http_client=http_client,
        )

    def generate_structured(
        self,
        *,
        model: str,
        instructions: str,
        input_text: str,
        schema: type[T],
        max_output_tokens: int | None = None,
    ) -> LLMResult[T]:
        if not model:
            raise AIConfigurationError("No model configured")

        kwargs = {}
        if max_output_tokens is not None:
            kwargs["max_output_tokens"] = max_output_tokens

        started = time.perf_counter()
        try:
            response = self._parse_with_generation_retry(model, instructions, input_text, schema, kwargs)
        except openai.AuthenticationError as exc:
            raise AIAuthenticationError("Authentication failed") from exc
        except (openai.PermissionDeniedError, openai.NotFoundError) as exc:
            raise AIAuthenticationError(f"Model or resource not available: HTTP {exc.status_code}") from exc
        except openai.RateLimitError as exc:
            raise AIRateLimitError("Rate limit or quota exceeded") from exc
        except openai.BadRequestError as exc:
            if "max completion tokens" in str(getattr(exc, "message", "")).lower():
                raise AIResponseError("Output exceeded the model's length limit before completion") from exc
            raise AIResponseError(f"Request rejected by provider: HTTP {exc.status_code}") from exc
        except openai.LengthFinishReasonError as exc:
            raise AIResponseError("Output was truncated before completion") from exc
        except openai.ContentFilterFinishReasonError as exc:
            raise AIRefusalError("Output was blocked by the provider's content filter") from exc
        except (openai.APIConnectionError, openai.InternalServerError, openai.APIStatusError) as exc:
            raise AIServiceError(f"Provider error: {exc.__class__.__name__}") from exc
        except ValidationError as exc:
            raise AIResponseError("Output did not match the expected schema") from exc
        except openai.APIResponseValidationError as exc:
            raise AIResponseError("Provider response was malformed") from exc
        latency_ms = int((time.perf_counter() - started) * 1000)

        if getattr(response, "status", None) == "incomplete":
            raise AIResponseError("Response was incomplete")

        parsed = response.output_parsed
        if parsed is None:
            if _has_refusal(response):
                raise AIRefusalError("Model refused the request")
            raise AIResponseError("No structured output in response")

        usage = response.usage
        return LLMResult(
            output=parsed,
            model=response.model or model,
            response_id=response.id,
            usage=LLMUsage(
                input_tokens=getattr(usage, "input_tokens", None),
                output_tokens=getattr(usage, "output_tokens", None),
                total_tokens=getattr(usage, "total_tokens", None),
            ),
            latency_ms=latency_ms,
        )


# Some compatible providers (Groq) return HTTP 400 with this code when the model's
# structured output failed server-side validation. It is transient (a re-sample
# usually succeeds), unlike other 400s, so it gets a bounded retry.
GENERATION_RETRY_CODES = {"json_validate_failed"}
GENERATION_RETRIES = 1


def _is_generation_failure(exc: Exception) -> bool:
    return isinstance(exc, openai.BadRequestError) and (
        getattr(exc, "code", None) in GENERATION_RETRY_CODES
        or "failed to generate json" in str(getattr(exc, "message", "")).lower()
    )


def _has_refusal(response) -> bool:
    for item in response.output or []:
        for content in getattr(item, "content", None) or []:
            if getattr(content, "type", None) == "refusal":
                return True
    return False
