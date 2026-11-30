from datetime import datetime, timedelta, timezone
import re
from typing import Any

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from google.auth.transport import requests as google_requests
from google.oauth2 import id_token
import jwt

from app.core.config import Settings, get_settings
from app.models.auth import AuthenticatedUser

bearer_scheme = HTTPBearer(auto_error=False)
STUDENT_ROLL_EXTRACTOR = re.compile(r"^(\d{2})(pc|pw|pd|pt)(\d+)@", re.IGNORECASE)


def validate_psg_student_email(
    email: str,
    hosted_domain: str | None,
    settings: Settings,
) -> dict[str, str]:
    """Enforce psgtech.ac.in domain and eligible department codes (PC, PW, PD, PT)."""
    normalized_email = (email or "").strip().lower()
    expected_domain = settings.allowed_email_domain.strip().lower()

    if hosted_domain is not None and hosted_domain.strip().lower() != expected_domain:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Access restricted to verified {expected_domain} accounts.",
        )

    if not re.fullmatch(settings.allowed_email_regex, normalized_email, re.IGNORECASE):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=(
                "Only eligible PSG Tech students (departments PC, PW, PD, PT) "
                "with roll-number emails are permitted."
            ),
        )

    roll_number = normalized_email.split("@", 1)[0]
    match = STUDENT_ROLL_EXTRACTOR.match(normalized_email)
    batch_year_prefix = match.group(1) if match else ""
    department = match.group(2).upper() if match else ""

    return {
        "email": normalized_email,
        "roll_number": roll_number,
        "department": department,
        "batch_year_prefix": batch_year_prefix,
    }


def verify_google_id_token(credential: str, settings: Settings) -> dict[str, Any]:
    """Cryptographically verify a Google OIDC ID token against Google's public keys."""
    if not settings.google_client_id or settings.google_client_id.startswith("your-"):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Google OAuth is not configured on the server.",
        )

    try:
        claims = id_token.verify_oauth2_token(
            credential,
            google_requests.Request(),
            settings.google_client_id,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired Google ID token.",
        ) from exc

    if claims.get("email_verified") is not True:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Google account email is not verified.",
        )

    if not claims.get("sub") or not claims.get("email"):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Google token is missing required identity claims.",
        )

    return claims


def _require_jwt_secret(settings: Settings) -> str:
    """Ensure a real JWT signing secret is configured before issuing or verifying tokens."""
    secret = settings.jwt_secret_key.strip()
    if not secret or secret.startswith("replace-"):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="JWT signing secret is not configured on the server.",
        )
    return secret


def create_access_token(user: AuthenticatedUser, settings: Settings) -> str:
    """Sign a short-lived HS256 session JWT for an authenticated PSG Tech student."""
    secret = _require_jwt_secret(settings)
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(minutes=settings.jwt_expire_minutes)

    payload = {
        "sub": user.sub,
        "email": user.email,
        "name": user.name,
        "roll_number": user.roll_number,
        "department": user.department,
        "batch_year_prefix": user.batch_year_prefix,
        "picture": user.picture,
        "iat": int(now.timestamp()),
        "exp": int(expires_at.timestamp()),
        "token_type": "access",
    }
    return jwt.encode(payload, secret, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str, settings: Settings) -> AuthenticatedUser:
    """Validate an application JWT and re-verify institutional student eligibility."""
    secret = _require_jwt_secret(settings)
    auth_error = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired authentication session.",
        headers={"WWW-Authenticate": "Bearer"},
    )

    try:
        payload = jwt.decode(
            token,
            secret,
            algorithms=[settings.jwt_algorithm],
        )
    except jwt.PyJWTError as exc:
        raise auth_error from exc

    if payload.get("token_type") != "access" or not payload.get("sub"):
        raise auth_error

    student_info = validate_psg_student_email(
        payload.get("email", ""),
        None,
        settings,
    )

    return AuthenticatedUser(
        sub=str(payload["sub"]),
        email=student_info["email"],
        name=str(payload.get("name") or student_info["roll_number"]),
        roll_number=student_info["roll_number"],
        department=student_info["department"],
        batch_year_prefix=student_info["batch_year_prefix"],
        picture=payload.get("picture"),
    )


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    settings: Settings = Depends(get_settings),
) -> AuthenticatedUser:
    """FastAPI dependency that protects private endpoints via Bearer JWT authentication."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return decode_access_token(credentials.credentials, settings)

