from pydantic import BaseModel, Field


class GoogleAuthRequest(BaseModel):
    """Payload containing the Google Identity Services ID token."""

    credential: str = Field(..., min_length=10, description="Google OIDC ID token")


class AuthenticatedUser(BaseModel):
    """Verified PSG Tech student identity extracted from OIDC / JWT claims."""

    sub: str
    email: str
    name: str
    roll_number: str
    department: str
    batch_year_prefix: str
    picture: str | None = None


class AuthResponse(BaseModel):
    """Response returned after successful institutional Google sign-in."""

    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: AuthenticatedUser

