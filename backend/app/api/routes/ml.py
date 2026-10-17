import hashlib

from fastapi import APIRouter, Request, Response

from app.api.deps import AppSettings, CurrentUser, DbSession, Now
from app.schemas.ml import ModelReport, PredictionsOut
from app.services import ml as svc

router = APIRouter(prefix="/ml", tags=["ml"])

# The report only changes when the models are retrained. Browsers keep a private copy and ask
# again each time ("no-cache"), so the session is still checked on every request, but an
# unchanged report comes back as an empty 304 instead of the full JSON.
REPORT_CACHE_CONTROL = "private, no-cache"


def _etag(report: ModelReport) -> str:
    digest = hashlib.sha256(report.model_dump_json().encode()).hexdigest()[:32]
    return f'W/"{digest}"'


def _matches(if_none_match: str | None, etag: str) -> bool:
    if not if_none_match:
        return False
    tags = {t.strip().removeprefix("W/") for t in if_none_match.split(",")}
    return "*" in tags or etag.removeprefix("W/") in tags


@router.get(
    "/model-report",
    response_model=ModelReport,
    responses={304: {"description": "The report hasn't changed since the given ETag."}},
)
def get_model_report(_: CurrentUser, settings: AppSettings, request: Request, response: Response):
    """How each trained model compares with the rule-based baseline (404 until trained)."""
    report = svc.load_report(settings.ml_metrics_path)
    etag = _etag(report)
    headers = {"ETag": etag, "Cache-Control": REPORT_CACHE_CONTROL}
    if _matches(request.headers.get("if-none-match"), etag):
        return Response(status_code=304, headers=headers)
    response.headers.update(headers)
    return report


@router.get("/predictions", response_model=PredictionsOut)
def get_predictions(db: DbSession, user: CurrentUser, now: Now):
    """Advisory chance of getting the next question right, per topic, with its main reasons."""
    return svc.predictions(db, user.id, now)
