import uuid
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, Request, Response, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.api.deps import (
    AppSettings,
    AuthRateLimiter,
    CurrentSession,
    CurrentUser,
    DbSession,
    auth_rate_limit,
    enforce_rate_limit,
    get_owned_or_404,
)
from app.core.errors import AppError
from app.core.security import (
    DUMMY_PASSWORD_HASH,
    hash_password,
    hash_session_token,
    needs_rehash,
    new_session_token,
    verify_password,
)
from app.models import User, UserSession
from app.schemas.auth import AuthResponse, LoginRequest, RegisterRequest, SessionOut, UserOut

router = APIRouter(prefix="/auth", tags=["auth"])


def _start_session(
    db: DbSession, settings: AppSettings, user: User, request: Request, response: Response
) -> AuthResponse:
    token = new_session_token()
    expires_at = datetime.now(UTC) + timedelta(hours=settings.session_ttl_hours)
    user_agent = request.headers.get("user-agent")
    db.add(
        UserSession(
            user_id=user.id,
            token_hash=hash_session_token(token),
            user_agent=user_agent[:255] if user_agent else None,
            expires_at=expires_at,
        )
    )
    db.commit()
    response.set_cookie(
        settings.session_cookie_name,
        token,
        max_age=settings.session_ttl_hours * 3600,
        httponly=True,
        secure=settings.session_cookie_secure,
        samesite="lax",
        path="/",
    )
    return AuthResponse(user=UserOut.model_validate(user), expires_at=expires_at)


@router.post(
    "/register",
    response_model=AuthResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(auth_rate_limit)],
)
def register(
    body: RegisterRequest,
    request: Request,
    response: Response,
    db: DbSession,
    settings: AppSettings,
) -> AuthResponse:
    user = User(
        email=body.email,
        password_hash=hash_password(body.password),
        display_name=body.display_name,
    )
    db.add(user)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise AppError(409, "email_taken", "An account with this email already exists") from None
    return _start_session(db, settings, user, request, response)


@router.post("/login", response_model=AuthResponse, dependencies=[Depends(auth_rate_limit)])
def login(
    body: LoginRequest,
    request: Request,
    response: Response,
    db: DbSession,
    settings: AppSettings,
    limiter: AuthRateLimiter,
) -> AuthResponse:
    # Per-account limit too: unlike the IP limit, it can't be dodged by spoofing headers.
    enforce_rate_limit(limiter, f"login-email:{body.email}")
    user = db.scalar(select(User).where(User.email == body.email))
    password_ok = verify_password(
        user.password_hash if user else DUMMY_PASSWORD_HASH, body.password
    )
    if user is None or not password_ok:
        raise AppError(401, "invalid_credentials", "Incorrect email or password")
    if needs_rehash(user.password_hash):
        user.password_hash = hash_password(body.password)
    return _start_session(db, settings, user, request, response)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(session: CurrentSession, db: DbSession, settings: AppSettings) -> Response:
    session.revoked_at = datetime.now(UTC)
    db.commit()
    response = Response(status_code=status.HTTP_204_NO_CONTENT)
    response.delete_cookie(settings.session_cookie_name, path="/")
    return response


@router.get("/me", response_model=UserOut)
def me(user: CurrentUser) -> User:
    return user


@router.get("/sessions", response_model=list[SessionOut])
def list_sessions(user: CurrentUser, current: CurrentSession, db: DbSession) -> list[SessionOut]:
    sessions = db.scalars(
        select(UserSession)
        .where(
            UserSession.user_id == user.id,
            UserSession.revoked_at.is_(None),
            UserSession.expires_at > datetime.now(UTC),
        )
        .order_by(UserSession.created_at.desc())
    ).all()
    return [
        SessionOut.model_validate(s).model_copy(update={"current": s.id == current.id})
        for s in sessions
    ]


@router.delete("/sessions/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
def revoke_session(session_id: uuid.UUID, user: CurrentUser, db: DbSession) -> Response:
    session = get_owned_or_404(db, UserSession, session_id, user)
    if session.revoked_at is None:
        session.revoked_at = datetime.now(UTC)
        db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
