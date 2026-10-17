import ipaddress
import uuid
from datetime import UTC, date, datetime
from typing import Annotated, Protocol

from fastapi import Depends, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.clock import get_now, local_today
from app.core.config import Settings, get_settings
from app.core.errors import AppError
from app.core.security import FixedWindowRateLimiter, hash_session_token
from app.db.session import get_db
from app.models import StudentProfile, User, UserSession

DbSession = Annotated[Session, Depends(get_db)]
AppSettings = Annotated[Settings, Depends(get_settings)]


def _unauthorized() -> AppError:
    return AppError(401, "unauthorized", "Not authenticated")


def get_current_session(request: Request, db: DbSession, settings: AppSettings) -> UserSession:
    token = request.cookies.get(settings.session_cookie_name)
    if not token:
        raise _unauthorized()
    session = db.scalar(
        select(UserSession).where(UserSession.token_hash == hash_session_token(token))
    )
    if session is None or session.revoked_at is not None or session.expires_at <= datetime.now(UTC):
        raise _unauthorized()
    return session


CurrentSession = Annotated[UserSession, Depends(get_current_session)]


def get_current_user(session: CurrentSession) -> User:
    return session.user


CurrentUser = Annotated[User, Depends(get_current_user)]


class UserOwned(Protocol):
    id: uuid.UUID
    user_id: uuid.UUID


def get_owned_or_404[OwnedT: UserOwned](
    db: Session, model: type[OwnedT], record_id: uuid.UUID, user: User
) -> OwnedT:
    """Load a record that belongs to `user`.

    Records owned by someone else return 404 (not 403) so their existence isn't revealed.
    Every endpoint that takes a student-owned record id must go through this helper.
    """
    record = db.scalar(
        select(model).where(model.id == record_id, model.user_id == user.id)  # type: ignore[attr-defined]
    )
    if record is None:
        raise AppError(404, "not_found", f"{model.__name__} not found")
    return record


_auth_limiter: FixedWindowRateLimiter | None = None


def get_auth_rate_limiter(settings: AppSettings) -> FixedWindowRateLimiter:
    global _auth_limiter
    if _auth_limiter is None:
        _auth_limiter = FixedWindowRateLimiter(
            settings.auth_rate_limit_attempts, settings.auth_rate_limit_window_seconds
        )
    return _auth_limiter


def _is_trusted(ip: str, trusted: list[str]) -> bool:
    try:
        addr = ipaddress.ip_address(ip)
    except ValueError:
        return False
    return any(addr in ipaddress.ip_network(net, strict=False) for net in trusted)


def client_ip(request: Request, settings: Settings) -> str:
    """The real client IP, honouring X-Forwarded-For only when it was set by a trusted proxy.

    Walks the forwarded chain from the right and returns the first hop that isn't one of our
    proxies, so a client can't spoof its IP by sending its own X-Forwarded-For header.
    """
    peer = request.client.host if request.client else "unknown"
    if not _is_trusted(peer, settings.trusted_proxies):
        return peer
    forwarded = [
        h.strip() for h in request.headers.get("x-forwarded-for", "").split(",") if h.strip()
    ]
    for hop in reversed(forwarded):
        if not _is_trusted(hop, settings.trusted_proxies):
            return hop
    return forwarded[0] if forwarded else peer


def enforce_rate_limit(limiter: FixedWindowRateLimiter, key: str) -> None:
    retry_after = limiter.hit(key)
    if retry_after is not None:
        raise AppError(
            429,
            "rate_limited",
            "Too many attempts. Try again shortly.",
            headers={"Retry-After": str(int(retry_after) + 1)},
        )


AuthRateLimiter = Annotated[FixedWindowRateLimiter, Depends(get_auth_rate_limiter)]


def auth_rate_limit(request: Request, settings: AppSettings, limiter: AuthRateLimiter) -> None:
    """Per-client-IP limit; only as reliable as X-Forwarded-For from trusted proxies (README)."""
    enforce_rate_limit(limiter, f"ip:{request.url.path}:{client_ip(request, settings)}")


Now = Annotated[datetime, Depends(get_now)]


def get_profile(db: DbSession, user: CurrentUser) -> StudentProfile | None:
    return db.scalar(select(StudentProfile).where(StudentProfile.user_id == user.id))


Profile = Annotated[StudentProfile | None, Depends(get_profile)]


def require_profile(profile: Profile) -> StudentProfile:
    if profile is None:
        raise AppError(409, "profile_required", "Set up your student profile first")
    return profile


RequiredProfile = Annotated[StudentProfile, Depends(require_profile)]


def get_today(now: Now, profile: Profile) -> date:
    """Today's date in the student's timezone."""
    return local_today(now, profile.timezone if profile else None)


Today = Annotated[date, Depends(get_today)]
