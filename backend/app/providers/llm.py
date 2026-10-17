from abc import ABC, abstractmethod

from pydantic import BaseModel

from app.providers.base import Provenance


class LLMCompletion(BaseModel):
    text: str
    provider: str
    model: str
    provenance: Provenance


class LLMProvider(ABC):
    """Language-model access. Used for explanations and summaries only; never for scheduling."""

    name: str
    is_mock: bool

    @abstractmethod
    def complete(
        self, prompt: str, *, system: str | None = None, max_tokens: int = 512
    ) -> LLMCompletion: ...


class MockLLMProvider(LLMProvider):
    """Deterministic stand-in used when no LLM is configured. Output is clearly labelled."""

    name = "mock-llm"
    is_mock = True

    def complete(
        self, prompt: str, *, system: str | None = None, max_tokens: int = 512
    ) -> LLMCompletion:
        preview = " ".join(prompt.split())[:120]
        return LLMCompletion(
            text=f"[Mock response — no language model configured] Prompt received: {preview}",
            provider=self.name,
            model="mock",
            provenance=Provenance.MOCK,
        )
