from fastapi import APIRouter, Depends

from app.core.config import Settings, get_settings
from app.core.rate_limit import limit_auth_requests
from app.core.security import (
    create_access_token,
    get_current_user,
    validate_psg_student_email,
    verify_google_id_token,
)
from app.models.auth import AuthResponse, AuthenticatedUser, GoogleAuthRequest

router = APIRouter(prefix="/auth", tags=["authentication"])


@router.post(
    "/google",
    response_model=AuthResponse,
    dependencies=[Depends(limit_auth_requests)],
)
def google_login(
    payload: GoogleAuthRequest,
    settings: Settings = Depends(get_settings),
) -> AuthResponse:
    """Verify a Google OIDC credential, enforce PSG Tech eligibility, and issue a JWT."""
    claims = verify_google_id_token(payload.credential, settings)
    student_info = validate_psg_student_email(
        email=claims["email"],
        hosted_domain=claims.get("hd"),
        settings=settings,
    )

    user = AuthenticatedUser(
        sub=str(claims["sub"]),
        email=student_info["email"],
        name=str(claims.get("name") or student_info["roll_number"]),
        roll_number=student_info["roll_number"],
        department=student_info["department"],
        batch_year_prefix=student_info["batch_year_prefix"],
        picture=claims.get("picture"),
    )
    access_token = create_access_token(user, settings)

    return AuthResponse(
        access_token=access_token,
        expires_in=settings.jwt_expire_minutes * 60,
        user=user,
    )


@router.get("/me", response_model=AuthenticatedUser)
def read_current_user(
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> AuthenticatedUser:
    """Protected endpoint returning the authenticated student's verified profile."""
    return current_user

