"""Shared plumbing for external-service providers (LLM, video search, question generation).

Rules every provider follows:
- Results carry a `Provenance` so the UI can tell mock/seeded data from real external data.
- Failures are raised as `ProviderError`, never swallowed into fake "successful" results.
- `guarded_call` adds a timeout and logs enough metadata to debug a failed integration.
"""

import logging
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeout
from enum import StrEnum

logger = logging.getLogger("app.providers")

# Shared pool so a timed-out call doesn't block the request thread.
_executor = ThreadPoolExecutor(max_workers=8, thread_name_prefix="provider")


class Provenance(StrEnum):
    MOCK = "mock"  # Placeholder output from a mock provider; not real data.
    SEEDED = "seeded"  # Curated data shipped with the app.
    EXTERNAL = "external"  # Retrieved from a real external service (e.g. YouTube search).
    GENERATED = "generated"  # Produced by an LLM; not verified.


class ProviderError(Exception):
    def __init__(self, provider: str, operation: str, reason: str):
        super().__init__(f"{provider}.{operation} failed: {reason}")
        self.provider = provider
        self.operation = operation
        self.reason = reason


def guarded_call[T](provider: str, operation: str, fn: Callable[[], T], timeout: float) -> T:
    """Run `fn` with a timeout, logging outcome and duration. Raises `ProviderError` on failure."""
    started = time.monotonic()
    future = _executor.submit(fn)
    try:
        result = future.result(timeout=timeout)
    except FutureTimeout:
        future.cancel()
        _log_failure(provider, operation, started, "timeout")
        raise ProviderError(provider, operation, f"timed out after {timeout}s") from None
    except ProviderError as exc:
        _log_failure(provider, operation, started, exc.reason)
        raise
    except Exception as exc:
        _log_failure(provider, operation, started, f"{type(exc).__name__}: {exc}")
        raise ProviderError(provider, operation, type(exc).__name__) from exc
    logger.info(
        "provider call ok",
        extra={"provider": provider, "operation": operation, "duration_ms": _ms(started)},
    )
    return result


def _ms(started: float) -> int:
    return int((time.monotonic() - started) * 1000)


def _log_failure(provider: str, operation: str, started: float, reason: str) -> None:
    logger.warning(
        "provider call failed",
        extra={
            "provider": provider,
            "operation": operation,
            "duration_ms": _ms(started),
            "reason": reason,
        },
    )
