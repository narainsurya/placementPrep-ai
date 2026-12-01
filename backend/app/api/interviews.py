from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.rate_limit import limit_chat_requests
from app.core.security import get_current_user
from app.db.postgres import get_db_session
from app.models.auth import AuthenticatedUser
from app.models.interview import (
    InterviewOptionsResponse,
    InterviewSessionResponse,
    InterviewStartRequest,
    SubmitAnswerRequest,
)
from app.services.interview import (
    advance_or_complete_session,
    get_interview_options,
    get_interview_session,
    open_follow_up_turn,
    start_interview_session,
    submit_turn_answer,
)

router = APIRouter(prefix="/interviews", tags=["mock-interview"])


@router.get("/options", response_model=InterviewOptionsResponse)
def interview_options(
    _current_user: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
) -> InterviewOptionsResponse:
    """Return available companies, domains, and difficulty options from Question Bank."""
    return get_interview_options(db, settings)


@router.post(
    "/start",
    response_model=InterviewSessionResponse,
    dependencies=[Depends(limit_chat_requests)],
)
def start_interview(
    payload: InterviewStartRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
) -> InterviewSessionResponse:
    """Start a new mock interview session and return Question 1."""
    return start_interview_session(db, payload, current_user, settings)


@router.get("/{session_id}", response_model=InterviewSessionResponse)
def read_interview_session(
    session_id: str,
    current_user: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db_session),
) -> InterviewSessionResponse:
    """Retrieve a student's own mock interview session and final report."""
    return get_interview_session(db, session_id, current_user)


@router.post(
    "/{session_id}/answer",
    response_model=InterviewSessionResponse,
    dependencies=[Depends(limit_chat_requests)],
)
def answer_interview_question(
    session_id: str,
    payload: SubmitAnswerRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
) -> InterviewSessionResponse:
    """Submit and evaluate the student's answer on the 10-mark rubric."""
    return submit_turn_answer(
        db=db,
        session_id=session_id,
        turn_id=payload.turn_id,
        answer=payload.answer,
        current_user=current_user,
        settings=settings,
    )


@router.post("/{session_id}/follow-up", response_model=InterviewSessionResponse)
def ask_follow_up(
    session_id: str,
    current_user: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db_session),
) -> InterviewSessionResponse:
    """Open the generated follow-up question for practice before moving on."""
    return open_follow_up_turn(db, session_id, current_user)


@router.post("/{session_id}/next", response_model=InterviewSessionResponse)
def next_question_or_finish(
    session_id: str,
    current_user: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db_session),
) -> InterviewSessionResponse:
    """Advance to the next non-repeating question or finalize and build the report."""
    return advance_or_complete_session(db, session_id, current_user)

