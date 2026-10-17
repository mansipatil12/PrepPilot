import uuid

from fastapi import APIRouter, Response, status
from sqlalchemy import select

from app.api.deps import CurrentUser, DbSession, Today, get_owned_or_404
from app.core.errors import AppError
from app.models import Exam, Subject
from app.schemas.syllabus import ExamCreate, ExamOut, ExamUpdate

router = APIRouter(prefix="/exams", tags=["exams"])


def _check_date(exam_date, today) -> None:
    if exam_date < today:
        raise AppError(422, "exam_in_past", "Exam date can't be in the past")


@router.get("", response_model=list[ExamOut])
def list_exams(user: CurrentUser, db: DbSession, today: Today, include_past: bool = False):
    query = select(Exam).where(Exam.user_id == user.id).order_by(Exam.exam_date)
    if not include_past:
        query = query.where(Exam.exam_date >= today)
    return db.scalars(query).all()


@router.post("", response_model=ExamOut, status_code=status.HTTP_201_CREATED)
def create_exam(body: ExamCreate, user: CurrentUser, db: DbSession, today: Today):
    get_owned_or_404(db, Subject, body.subject_id, user)
    _check_date(body.exam_date, today)
    exam = Exam(user_id=user.id, **body.model_dump())
    db.add(exam)
    db.commit()
    return exam


@router.patch("/{exam_id}", response_model=ExamOut)
def update_exam(
    exam_id: uuid.UUID, body: ExamUpdate, user: CurrentUser, db: DbSession, today: Today
):
    exam = get_owned_or_404(db, Exam, exam_id, user)
    changes = body.model_dump(exclude_unset=True)
    if changes.get("exam_date") is not None:
        _check_date(changes["exam_date"], today)
    for key, value in changes.items():
        if value is None and key != "notes":
            continue
        setattr(exam, key, value)
    db.commit()
    return exam


@router.delete("/{exam_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_exam(exam_id: uuid.UUID, user: CurrentUser, db: DbSession):
    db.delete(get_owned_or_404(db, Exam, exam_id, user))
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
