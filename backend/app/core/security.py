import hashlib
import secrets
import threading
import time
from collections import defaultdict

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

_hasher = PasswordHasher()


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    try:
        return _hasher.verify(password_hash, password)
    except (VerificationError, InvalidHashError):
        return False


def needs_rehash(password_hash: str) -> bool:
    return _hasher.check_needs_rehash(password_hash)


# A real hash to verify against when the email is unknown, so login timing
# doesn't reveal which emails are registered.
DUMMY_PASSWORD_HASH = _hasher.hash("not-a-real-password")


def new_session_token() -> str:
    return secrets.token_urlsafe(32)


def hash_session_token(token: str) -> str:
    # Tokens are high-entropy random values, so a fast hash is sufficient; storing only the
    # hash means a database leak doesn't expose usable session tokens.
    return hashlib.sha256(token.encode()).hexdigest()


class FixedWindowRateLimiter:
    """In-process fixed-window limiter.

    Good enough for a single-process MVP; replace with a shared store (e.g. Redis) when the
    API runs with multiple workers or replicas.
    """

    def __init__(self, max_attempts: int, window_seconds: int):
        self.max_attempts = max_attempts
        self.window_seconds = window_seconds
        self._hits: dict[str, list[float]] = defaultdict(list)
        self._lock = threading.Lock()

    def hit(self, key: str) -> float | None:
        """Record an attempt. Returns seconds until retry if the limit is exceeded, else None."""
        now = time.monotonic()
        with self._lock:
            hits = [t for t in self._hits[key] if now - t < self.window_seconds]
            if len(hits) >= self.max_attempts:
                self._hits[key] = hits
                return self.window_seconds - (now - hits[0])
            hits.append(now)
            self._hits[key] = hits
            return None

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()
