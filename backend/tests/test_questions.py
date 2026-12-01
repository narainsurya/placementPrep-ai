from pathlib import Path

from fastapi.testclient import TestClient
import pytest

from app.core.config import Settings, get_settings
from app.core.security import create_access_token
from app.db.postgres import get_session_factory, init_db
from app.main import app
from app.models.auth import AuthenticatedUser
from app.models.ingestion import DocumentChunk
from app.services.question_bank import (
    extract_questions_from_chunks,
    upsert_questions_to_db,
)


def _sample_chunks() -> list[DocumentChunk]:
    return [
        DocumentChunk(
            chunk_id="q-kla-1",
            text=(
                "Around 70 students were shortlisted for this round.\n"
                "● Explain dynamic programming house robber approach\n"
                "● What is the time complexity of binary tree traversal?\n"
                "● What is the time complexity of binary tree traversal?\n"
                "● What is time complexity of binary tree traversal?\n"
                "● [REDACTED_NAME] asked for referral\n"
            ),
            company_name="KLA",
            batch_year="2023",
            interview_round="Technical Round 1",
            technical_domain="DSA",
            source_document="2023_KLA_SDE_doc01.pdf",
            chunk_index=0,
        ),
        DocumentChunk(
            chunk_id="q-visa-1",
            text=(
                "● Difference between SQL inner join and left join\n"
                "● Tell me about yourself and your strongest project\n"
            ),
            company_name="Visa",
            batch_year="2022",
            interview_round="HR Round",
            technical_domain="DBMS",
            source_document="2022_Visa_doc01.pdf",
            chunk_index=0,
        ),
    ]


@pytest.fixture
def question_db_env(tmp_path: Path):
    db_file = tmp_path / "test_qbank.db"
    test_settings = Settings(
        google_client_id="test-google-client-id.apps.googleusercontent.com",
        jwt_secret_key="question-bank-test-secret-key-32-bytes",
        supabase_db_url="",
        local_sqlite_db_path=str(db_file),
    )
    app.dependency_overrides[get_settings] = lambda: test_settings
    init_db(test_settings)
    yield test_settings
    app.dependency_overrides.clear()


def _auth_header(settings: Settings) -> dict[str, str]:
    user = AuthenticatedUser(
        sub="qbank-user",
        email="24pc16@psgtech.ac.in",
        name="Test Student",
        roll_number="24pc16",
        department="PC",
        batch_year_prefix="24",
    )
    return {"Authorization": f"Bearer {create_access_token(user, settings)}"}


client = TestClient(app)


def test_extract_questions_classifies_and_deduplicates() -> None:
    report = extract_questions_from_chunks(_sample_chunks())

    texts = [q.question_text for q in report.questions]
    # Logistic noise and PII markers are filtered out.
    assert not any("shortlisted" in t.lower() for t in texts)
    assert not any("REDACTED_NAME" in t for t in texts)

    # Exact & near-duplicate binary tree question only appears once for KLA.
    tree_qs = [t for t in texts if "binary tree traversal" in t.lower()]
    assert len(tree_qs) == 1

    dp_q = next(q for q in report.questions if "house robber" in q.question_text.lower())
    assert dp_q.difficulty == "Hard"
    assert dp_q.domain == "DSA"
    assert dp_q.source_reference == "KLA • 2023 Batch • Technical Round 1"

    hr_q = next(q for q in report.questions if "tell me about yourself" in q.question_text.lower())
    assert hr_q.difficulty == "Easy"


def test_upsert_idempotency_and_protected_question_api(question_db_env: Settings) -> None:
    # Unauthenticated access is blocked.
    assert client.get("/api/questions").status_code == 401
    assert client.get("/api/questions/stats").status_code == 401

    report = extract_questions_from_chunks(_sample_chunks())
    session_local = get_session_factory(question_db_env)

    with session_local() as session:
        inserted_1, skipped_1 = upsert_questions_to_db(session, report.questions)
        inserted_2, skipped_2 = upsert_questions_to_db(session, report.questions)

    assert inserted_1 == len(report.questions)
    assert skipped_1 == 0
    assert inserted_2 == 0
    assert skipped_2 == len(report.questions)

    headers = _auth_header(question_db_env)
    kla_res = client.get("/api/questions?company_name=KLA", headers=headers)
    assert kla_res.status_code == 200
    assert all(item["company_name"] == "KLA" for item in kla_res.json())

    stats_res = client.get("/api/questions/stats", headers=headers)
    assert stats_res.status_code == 200
    stats = stats_res.json()
    assert stats["total_questions"] == len(report.questions)
    assert stats["storage_backend"] == "sqlite_dev_fallback"

