from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
import pytest

from app.core.config import Settings, get_settings
from app.core.rate_limit import rate_limiter
from app.core.security import create_access_token
from app.db.models import QuestionBankItem
from app.db.postgres import get_session_factory, init_db
from app.main import app
from app.models.auth import AuthenticatedUser
from app.models.interview import AnswerEvaluation
from app.services.interview import _GeneratedQuestionItem, _GeneratedQuestionList


@pytest.fixture
def interview_env(tmp_path: Path):
    rate_limiter.reset()
    db_file = tmp_path / "interview_test.db"
    test_settings = Settings(
        google_client_id="test-google-client-id.apps.googleusercontent.com",
        jwt_secret_key="interview-engine-test-secret-32-bytes",
        supabase_db_url="",
        local_sqlite_db_path=str(db_file),
        chunks_jsonl_path=str(tmp_path / "empty_chunks.jsonl"),
        gemini_api_key="test-gemini-key",
    )
    app.dependency_overrides[get_settings] = lambda: test_settings
    init_db(test_settings)

    session_local = get_session_factory(test_settings)
    with session_local() as db:
        db.add_all(
            [
                QuestionBankItem(
                    question_hash="h1",
                    question_text="Explain dynamic programming house robber optimization",
                    company_name="KLA",
                    batch_year="2023",
                    domain="DSA",
                    difficulty="Hard",
                    interview_round="Online Assessment",
                    source_reference="KLA • 2023 Batch • Online Assessment",
                ),
                QuestionBankItem(
                    question_hash="h2",
                    question_text="How do you detect a cycle in a directed graph?",
                    company_name="KLA",
                    batch_year="2022",
                    domain="DSA",
                    difficulty="Medium",
                    interview_round="Technical Round 1",
                    source_reference="KLA • 2022 Batch • Technical Round 1",
                ),
                QuestionBankItem(
                    question_hash="h3",
                    question_text="Explain ACID properties and isolation levels in SQL",
                    company_name="Visa",
                    batch_year="2022",
                    domain="DBMS",
                    difficulty="Medium",
                    interview_round="Technical Round 2",
                    source_reference="Visa • 2022 Batch • Technical Round 2",
                ),
            ]
        )
        db.commit()

    yield test_settings
    app.dependency_overrides.clear()
    rate_limiter.reset()


def _headers_for(sub: str, roll: str, dept: str) -> dict[str, str]:
    settings = app.dependency_overrides[get_settings]()
    user = AuthenticatedUser(
        sub=sub,
        email=f"{roll}@psgtech.ac.in",
        name=f"Student {roll}",
        roll_number=roll,
        department=dept,
        batch_year_prefix=roll[:2],
    )
    return {"Authorization": f"Bearer {create_access_token(user, settings)}"}


client = TestClient(app)


def test_interview_and_dashboard_require_authentication() -> None:
    assert client.get("/api/interviews/options").status_code == 401
    assert client.post("/api/interviews/start", json={"mode": "mixed"}).status_code == 401
    assert client.get("/api/dashboard").status_code == 401


def test_full_interview_lifecycle_followup_report_and_dashboard_isolation(
    interview_env: Settings,
) -> None:
    student_a = _headers_for("sub-a", "24pc16", "PC")
    student_b = _headers_for("sub-b", "24pw08", "PW")

    # 1. Options reflect seeded Question Bank.
    opts = client.get("/api/interviews/options", headers=student_a)
    assert opts.status_code == 200
    assert opts.json()["companies"] == ["KLA", "Visa"]

    # 2. Start a 3-question KLA interview (2 from bank + 1 AI-generated fallback).
    fake_ai_batch = _GeneratedQuestionList(
        questions=[
            _GeneratedQuestionItem(
                question_text="How does virtual memory paging prevent fragmentation?",
                domain="OS",
                difficulty="Medium",
            )
        ]
    )

    with patch("app.services.interview.generate_structured_json", return_value=fake_ai_batch):
        start_res = client.post(
            "/api/interviews/start",
            headers=student_a,
            json={
                "mode": "company",
                "company_name": "KLA",
                "difficulty": "Mixed",
                "num_questions": 3,
            },
        )

    assert start_res.status_code == 200
    session_data = start_res.json()
    session_id = session_data["session_id"]
    assert session_data["total_questions"] == 3
    assert session_data["status"] == "in_progress"
    turn1 = session_data["current_turn"]
    assert turn1["turn_number"] == 1

    # 3. Student B cannot read or answer Student A's session (strict user isolation).
    assert client.get(f"/api/interviews/{session_id}", headers=student_b).status_code == 403
    assert (
        client.post(
            f"/api/interviews/{session_id}/answer",
            headers=student_b,
            json={"turn_id": turn1["turn_id"], "answer": "Unauthorized attempt"},
        ).status_code
        == 403
    )

    # 4. Evaluate Turn 1 (DSA, low score) -> Follow-up -> Advance through remaining turns.
    low_eval = AnswerEvaluation(
        technical_correctness=2.0,
        clarity=1.0,
        depth_of_understanding=1.0,
        communication_structure=1.0,
        total_score=5.0,
        strengths=["Identified basic approach"],
        mistakes=["Missed base case"],
        missing_concepts=["O(1) space optimization"],
        suggested_improvements=["Walk through state transitions"],
        follow_up_question="How would you optimize space complexity to O(1)?",
    )
    high_eval = AnswerEvaluation(
        technical_correctness=4.0,
        clarity=2.0,
        depth_of_understanding=1.5,
        communication_structure=1.5,
        total_score=9.0,
        strengths=["Clear and accurate explanation"],
        mistakes=[],
        missing_concepts=[],
        suggested_improvements=["Add concrete edge case example"],
        follow_up_question="What happens on disconnected graphs?",
    )

    eval_calls = {"count": 0}

    def fake_eval(system_instruction: str, prompt: str, response_schema, settings):
        assert "vocal confidence" in system_instruction.lower()
        assert "<student_answer>" in prompt
        eval_calls["count"] += 1
        return low_eval if eval_calls["count"] == 1 else high_eval

    with patch("app.services.interview.generate_structured_json", side_effect=fake_eval):
        ans1 = client.post(
            f"/api/interviews/{session_id}/answer",
            headers=student_a,
            json={"turn_id": turn1["turn_id"], "answer": "Use DP array to store max sum."},
        )
        assert ans1.status_code == 200
        assert ans1.json()["current_turn"]["total_score"] == 5.0

        # Practice follow-up turn.
        fu = client.post(f"/api/interviews/{session_id}/follow-up", headers=student_a)
        assert fu.status_code == 200
        fu_turn = fu.json()["current_turn"]
        assert fu_turn["is_follow_up"] is True

        fu_ans = client.post(
            f"/api/interviews/{session_id}/answer",
            headers=student_a,
            json={"turn_id": fu_turn["turn_id"], "answer": "Keep two rolling variables prev1 and prev2."},
        )
        assert fu_ans.status_code == 200
        assert fu_ans.json()["current_turn"]["total_score"] == 9.0

        # Advance to primary Question 2 and Question 3, verifying no question repeats.
        seen_questions = {turn1["question_text"]}
        for _ in range(2):
            nxt = client.post(f"/api/interviews/{session_id}/next", headers=student_a)
            assert nxt.status_code == 200
            cur = nxt.json()["current_turn"]
            assert cur["question_text"] not in seen_questions
            seen_questions.add(cur["question_text"])

            res = client.post(
                f"/api/interviews/{session_id}/answer",
                headers=student_a,
                json={"turn_id": cur["turn_id"], "answer": "Detailed technical answer."},
            )
            assert res.status_code == 200

        # Final /next completes session and generates report.
        done = client.post(f"/api/interviews/{session_id}/next", headers=student_a)
        assert done.status_code == 200
        done_data = done.json()
        assert done_data["status"] == "completed"
        assert done_data["report"] is not None
        assert done_data["report"]["questions_answered"] == 4
        assert done_data["report"]["overall_score"] == 8.0

    # 5. Dashboard reflects Student A's completed session while Student B's remains empty.
    dash_a = client.get("/api/dashboard", headers=student_a).json()
    assert dash_a["completed_sessions"] == 1
    assert dash_a["total_questions_answered"] == 4
    assert dash_a["overall_average_score"] == 8.0
    assert len(dash_a["recent_sessions"]) == 1

    dash_b = client.get("/api/dashboard", headers=student_b).json()
    assert dash_b["completed_sessions"] == 0
    assert dash_b["total_questions_answered"] == 0
    assert dash_b["recent_sessions"] == []
