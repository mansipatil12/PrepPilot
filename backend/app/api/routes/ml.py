from fastapi import APIRouter

from app.api.deps import AppSettings, CurrentUser, DbSession, Now
from app.schemas.ml import ModelReport, PredictionsOut
from app.services import ml as svc

router = APIRouter(prefix="/ml", tags=["ml"])


@router.get("/model-report", response_model=ModelReport)
def get_model_report(_: CurrentUser, settings: AppSettings):
    """How each trained model compares with the rule-based baseline (404 until trained)."""
    return svc.load_report(settings.ml_metrics_path)


@router.get("/predictions", response_model=PredictionsOut)
def get_predictions(db: DbSession, user: CurrentUser, now: Now):
    """Advisory chance of getting the next question right, per topic, with its main reasons."""
    return svc.predictions(db, user.id, now)
