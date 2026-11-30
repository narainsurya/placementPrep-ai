from fastapi import APIRouter, Depends

from app.core.config import Settings, get_settings

router = APIRouter(tags=["health"])


@router.get("/health")
def health_check(settings: Settings = Depends(get_settings)) -> dict[str, str]:
    """Return service status for readiness checks and frontend connectivity verification."""
    return {
        "status": "ok",
        "app": settings.app_name,
        "environment": settings.environment,
    }

