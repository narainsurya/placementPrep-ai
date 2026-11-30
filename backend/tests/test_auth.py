from unittest.mock import patch

from fastapi.testclient import TestClient
import pytest

from app.core.config import Settings, get_settings
from app.core.rate_limit import rate_limiter
from app.main import app


def get_test_settings() -> Settings:
    return Settings(
        google_client_id="test-google-client-id.apps.googleusercontent.com",
        jwt_secret_key="test-only-super-secret-signing-key-32bytes",
        auth_rate_limit_requests=20,
        auth_rate_limit_window_seconds=60,
    )


@pytest.fixture(autouse=True)
def override_auth_settings():
    rate_limiter.reset()
    app.dependency_overrides[get_settings] = get_test_settings
    yield
    app.dependency_overrides.clear()
    rate_limiter.reset()


client = TestClient(app)


@pytest.mark.parametrize(
    ("email", "expected_roll", "expected_dept", "expected_batch"),
    [
        ("24pc16@psgtech.ac.in", "24pc16", "PC", "24"),
        ("23PW04@psgtech.ac.in", "23pw04", "PW", "23"),
        ("22pd12@psgtech.ac.in", "22pd12", "PD", "22"),
        ("21pt45@psgtech.ac.in", "21pt45", "PT", "21"),
    ],
)
def test_google_login_allows_eligible_psgtech_departments(
    email: str,
    expected_roll: str,
    expected_dept: str,
    expected_batch: str,
) -> None:
    fake_claims = {
        "sub": "google-sub-123",
        "email": email,
        "email_verified": True,
        "hd": "psgtech.ac.in",
        "name": "Test Student",
        "picture": "https://example.com/avatar.png",
    }

    with patch("app.core.security.id_token.verify_oauth2_token", return_value=fake_claims):
        response = client.post(
            "/api/auth/google",
            json={"credential": "fake-valid-google-id-token"},
        )

    assert response.status_code == 200
    data = response.json()
    assert data["token_type"] == "bearer"
    assert data["access_token"]
    assert data["user"]["roll_number"] == expected_roll
    assert data["user"]["department"] == expected_dept
    assert data["user"]["batch_year_prefix"] == expected_batch

    me_response = client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {data['access_token']}"},
    )
    assert me_response.status_code == 200
    assert me_response.json()["email"] == expected_roll + "@psgtech.ac.in"


@pytest.mark.parametrize(
    ("email", "hd"),
    [
        ("student@gmail.com", None),
        ("24pc16@gmail.com", None),
        ("24cs16@psgtech.ac.in", "psgtech.ac.in"),
        ("24mx01@psgtech.ac.in", "psgtech.ac.in"),
        ("faculty@psgtech.ac.in", "psgtech.ac.in"),
        ("24pc@psgtech.ac.in", "psgtech.ac.in"),
        ("pc16@psgtech.ac.in", "psgtech.ac.in"),
        ("24pc16@psgtech.ac.in.evil.com", "psgtech.ac.in.evil.com"),
    ],
)
def test_google_login_rejects_ineligible_accounts(email: str, hd: str | None) -> None:
    fake_claims = {
        "sub": "google-sub-999",
        "email": email,
        "email_verified": True,
        "name": "Blocked User",
    }
    if hd is not None:
        fake_claims["hd"] = hd

    with patch("app.core.security.id_token.verify_oauth2_token", return_value=fake_claims):
        response = client.post(
            "/api/auth/google",
            json={"credential": "fake-valid-google-id-token"},
        )

    assert response.status_code == 403


def test_google_login_rejects_unverified_email() -> None:
    fake_claims = {
        "sub": "google-sub-456",
        "email": "24pc16@psgtech.ac.in",
        "email_verified": False,
        "hd": "psgtech.ac.in",
    }

    with patch("app.core.security.id_token.verify_oauth2_token", return_value=fake_claims):
        response = client.post(
            "/api/auth/google",
            json={"credential": "fake-valid-google-id-token"},
        )

    assert response.status_code == 403


def test_google_login_rejects_invalid_oidc_token() -> None:
    with patch(
        "app.core.security.id_token.verify_oauth2_token",
        side_effect=ValueError("Invalid token"),
    ):
        response = client.post(
            "/api/auth/google",
            json={"credential": "corrupted-google-id-token"},
        )

    assert response.status_code == 401


def test_protected_me_requires_valid_bearer_token() -> None:
    missing = client.get("/api/auth/me")
    assert missing.status_code == 401

    tampered = client.get(
        "/api/auth/me",
        headers={"Authorization": "Bearer not-a-valid-jwt"},
    )
    assert tampered.status_code == 401


def test_auth_endpoint_rate_limiting() -> None:
    with patch(
        "app.core.security.id_token.verify_oauth2_token",
        side_effect=ValueError("Invalid token"),
    ):
        for _ in range(20):
            res = client.post(
                "/api/auth/google",
                json={"credential": "corrupted-google-id-token"},
            )
            assert res.status_code == 401

        throttled = client.post(
            "/api/auth/google",
            json={"credential": "corrupted-google-id-token"},
        )
        assert throttled.status_code == 429

