from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import text

from app.api.deps import DbSession
from app.core.errors import AppError
from app.providers.registry import Providers, ProviderStatus, get_providers

router = APIRouter(tags=["system"])


class HealthOut(BaseModel):
    status: str
    database: str


@router.get("/health", response_model=HealthOut)
def health(db: DbSession) -> HealthOut:
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        raise AppError(503, "unavailable", "Database is unreachable") from None
    return HealthOut(status="ok", database="ok")


@router.get("/providers/status", response_model=list[ProviderStatus])
def provider_status(
    providers: Annotated[Providers, Depends(get_providers)],
) -> list[ProviderStatus]:
    """Which external-service providers are active, and whether each is a mock/fallback."""
    return providers.statuses
