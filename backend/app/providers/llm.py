import json
import re
from abc import ABC, abstractmethod
from typing import TypeVar

import httpx
from pydantic import BaseModel, ValidationError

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


class OpenRouterLLMProvider(LLMProvider):
    """Any model on OpenRouter (OpenAI-compatible chat completions API).

    Structured output: the Pydantic JSON schema is put in the prompt and the reply is parsed and
    validated, because not every OpenRouter model (notably the free ones) supports native
    schema-constrained output. Callers re-validate with their own stricter models before saving.
    """

    name = "openrouter"
    is_mock = False
    BASE_URL = "https://openrouter.ai/api/v1"
    REASONING_HEADROOM = 4096

    def __init__(
        self,
        api_key: str,
        model: str,
        timeout: float,
        transport: httpx.BaseTransport | None = None,
    ):
        self.model = model
        self.client = httpx.Client(
            base_url=self.BASE_URL,
            timeout=timeout,
            transport=transport,
            headers={"Authorization": f"Bearer {api_key}", "X-Title": "PrepPilot"},
        )

    def _chat(self, operation: str, system: str, prompt: str, max_tokens: int) -> tuple[str, str]:
        try:
            res = self.client.post(
                "/chat/completions",
                json={
                    "model": self.model,
                    # Reasoning models spend part of the budget thinking before they answer.
                    "max_tokens": max_tokens + self.REASONING_HEADROOM,
                    "messages": [
                        {"role": "system", "content": system},
                        {"role": "user", "content": prompt},
                    ],
                },
            )
        except httpx.TimeoutException as exc:
            raise ProviderError(self.name, operation, "timeout") from exc
        except httpx.HTTPError as exc:
            raise ProviderError(self.name, operation, "connection_error") from exc
        if res.status_code == 429:
            raise ProviderError(self.name, operation, "rate_limited")
        if res.status_code >= 400:
            raise ProviderError(self.name, operation, f"http_{res.status_code}")
        try:
            choice = res.json()["choices"][0]
            text = choice["message"]["content"] or ""
            model = res.json().get("model") or self.model
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            raise ProviderError(self.name, operation, "invalid_response") from exc
        if choice.get("finish_reason") == "length":
            raise ProviderError(self.name, operation, "output_truncated")
        if not text.strip():
            raise ProviderError(self.name, operation, "empty_response")
        return text, model

    def complete(
        self, prompt: str, *, system: str | None = None, max_tokens: int = 2048
    ) -> LLMCompletion:
        text, model = self._chat(
            "complete", system or "You are a careful, concise study assistant.", prompt, max_tokens
        )
        return LLMCompletion(
            text=text, provider=self.name, model=model, provenance=Provenance.GENERATED
        )

    def complete_structured(
        self, prompt: str, output: type[ModelT], *, system: str | None = None
    ) -> ModelT:
        schema = json.dumps(output.model_json_schema())
        full_prompt = (
            f"{prompt}\n\nRespond with ONLY a single JSON object that matches this JSON Schema. "
            f"No markdown fences, no commentary.\nSchema: {schema}"
        )
        text, _ = self._chat(
            "complete_structured",
            system or "You are a careful, concise study assistant.",
            full_prompt,
            16000,
        )
        # Tolerate ```json fences or stray prose around the object.
        match = re.search(r"\{.*\}", text, re.DOTALL)
        try:
            return output.model_validate_json(match.group(0) if match else text)
        except (ValidationError, ValueError) as exc:
            raise ProviderError(
                self.name, "complete_structured", "invalid_structured_output"
            ) from exc
