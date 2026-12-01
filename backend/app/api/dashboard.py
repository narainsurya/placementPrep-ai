from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.db.postgres import get_db_session
from app.models.auth import AuthenticatedUser
from app.models.interview import DashboardSummaryResponse
from app.services.dashboard import build_dashboard_summary

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("", response_model=DashboardSummaryResponse)
def read_performance_dashboard(
    current_user: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db_session),
) -> DashboardSummaryResponse:
    """Return interview history, domain averages, and personalized recommendations."""
    return build_dashboard_summary(db, current_user)

