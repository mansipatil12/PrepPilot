from abc import ABC, abstractmethod
from typing import TypeVar

from pydantic import BaseModel

from app.providers.base import Provenance, ProviderError

ModelT = TypeVar("ModelT", bound=BaseModel)


class LLMCompletion(BaseModel):
    text: str
    provider: str
    model: str
    provenance: Provenance


class LLMProvider(ABC):
    """Language-model access. Used to generate study material and explanations only — it never
    makes scheduling or mastery decisions (SPEC §9, §14)."""

    name: str
    is_mock: bool
    model: str = "mock"

    @abstractmethod
    def complete(
        self, prompt: str, *, system: str | None = None, max_tokens: int = 2048
    ) -> LLMCompletion: ...

    def complete_structured(
        self, prompt: str, output: type[ModelT], *, system: str | None = None
    ) -> ModelT:
        """Return output validated against `output`. Raises ProviderError on any failure."""
        raise ProviderError(self.name, "complete_structured", "not supported by this provider")


class MockLLMProvider(LLMProvider):
    """Deterministic stand-in used when no LLM is configured. Output is clearly labelled."""

    name = "mock-llm"
    is_mock = True

    def complete(
        self, prompt: str, *, system: str | None = None, max_tokens: int = 2048
    ) -> LLMCompletion:
        preview = " ".join(prompt.split())[:120]
        return LLMCompletion(
            text=f"[Mock response — no language model configured] Prompt received: {preview}",
            provider=self.name,
            model="mock",
            provenance=Provenance.MOCK,
        )


class AnthropicLLMProvider(LLMProvider):
    """Claude via the official Anthropic SDK.

    - Structured output uses `messages.parse` with a Pydantic schema; callers re-validate with
      their own stricter models before saving anything.
    - Server-side refusal fallbacks are enabled (`fallbacks="default"`); a final `refusal` stop
      reason is reported as a ProviderError, never as content.
    """

    name = "anthropic"
    is_mock = False
    FALLBACK_BETA = "server-side-fallback-2026-07-01"

    def __init__(self, api_key: str, model: str, timeout: float):
        import anthropic

        self._anthropic = anthropic
        self.model = model
        self.client = anthropic.Anthropic(api_key=api_key, timeout=timeout, max_retries=2)

    def _call(self, operation: str, fn):
        a = self._anthropic
        try:
            return fn()
        except a.RateLimitError as exc:
            raise ProviderError(self.name, operation, "rate_limited") from exc
        except a.APITimeoutError as exc:
            raise ProviderError(self.name, operation, "timeout") from exc
        except a.APIStatusError as exc:
            raise ProviderError(self.name, operation, f"http_{exc.status_code}") from exc
        except a.APIConnectionError as exc:
            raise ProviderError(self.name, operation, "connection_error") from exc

    @staticmethod
    def _check_stop(response, operation: str, name: str) -> None:
        if response.stop_reason == "refusal":
            raise ProviderError(name, operation, "refused")
        if response.stop_reason == "max_tokens":
            raise ProviderError(name, operation, "output_truncated")

    def complete(
        self, prompt: str, *, system: str | None = None, max_tokens: int = 2048
    ) -> LLMCompletion:
        def run():
            return self.client.beta.messages.create(
                model=self.model,
                max_tokens=max_tokens,
                betas=[self.FALLBACK_BETA],
                fallbacks="default",
                output_config={"effort": "medium"},
                system=system or "You are a careful, concise study assistant.",
                messages=[{"role": "user", "content": prompt}],
            )

        response = self._call("complete", run)
        self._check_stop(response, "complete", self.name)
        text = "".join(b.text for b in response.content if b.type == "text")
        return LLMCompletion(
            text=text, provider=self.name, model=response.model, provenance=Provenance.GENERATED
        )

    def complete_structured(
        self, prompt: str, output: type[ModelT], *, system: str | None = None
    ) -> ModelT:
        def run():
            return self.client.beta.messages.parse(
                model=self.model,
                max_tokens=16000,
                betas=[self.FALLBACK_BETA],
                fallbacks="default",
                output_config={"effort": "medium"},
                system=system or "You are a careful, concise study assistant.",
                messages=[{"role": "user", "content": prompt}],
                output_format=output,
            )

        response = self._call("complete_structured", run)
        self._check_stop(response, "complete_structured", self.name)
        parsed = response.parsed_output
        if parsed is None:
            raise ProviderError(self.name, "complete_structured", "invalid_structured_output")
        return parsed
