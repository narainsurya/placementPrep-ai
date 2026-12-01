from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.security import get_current_user
from app.db.postgres import get_db_session, resolve_database_url
from app.models.auth import AuthenticatedUser
from app.models.questions import ExtractedQuestion, QuestionBankStats
from app.services.question_bank import get_question_bank_stats, query_question_bank

router = APIRouter(prefix="/questions", tags=["question-bank"])


@router.get("", response_model=list[ExtractedQuestion])
def list_questions(
    company_name: str | None = Query(default=None, max_length=120),
    domain: str | None = Query(default=None, max_length=64),
    difficulty: str | None = Query(default=None, max_length=16),
    batch_year: str | None = Query(default=None, max_length=16),
    limit: int = Query(default=30, ge=1, le=100),
    _current_user: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db_session),
) -> list[ExtractedQuestion]:
    """List deduplicated historical interview questions for authenticated students."""
    return query_question_bank(
        session=db,
        company_name=company_name,
        domain=domain,
        difficulty=difficulty,
        batch_year=batch_year,
        limit=limit,
    )


@router.get("/stats", response_model=QuestionBankStats)
def question_bank_stats(
    _current_user: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
) -> QuestionBankStats:
    """Return Question Bank counts grouped by batch, domain, difficulty, and company."""
    _, backend_label = resolve_database_url(settings)
    return get_question_bank_stats(db, storage_backend=backend_label)

