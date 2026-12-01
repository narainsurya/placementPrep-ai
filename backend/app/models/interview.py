from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, model_validator


class InterviewStartRequest(BaseModel):
    """Student configuration to launch a mock interview session."""

    mode: Literal["company", "domain", "combined", "mixed"] = "combined"
    company_name: str | None = Field(default=None, max_length=120)
    domain: str | None = Field(default=None, max_length=64)
    difficulty: Literal["Easy", "Medium", "Hard", "Mixed"] = "Mixed"
    num_questions: int = Field(default=5, ge=1, le=10)


class AnswerEvaluation(BaseModel):
    """Structured 10-mark evaluation rubric validated strictly via Pydantic."""

    technical_correctness: float = Field(..., ge=0.0, le=4.0)
    clarity: float = Field(..., ge=0.0, le=2.0)
    depth_of_understanding: float = Field(..., ge=0.0, le=2.0)
    communication_structure: float = Field(..., ge=0.0, le=2.0)
    total_score: float = Field(..., ge=0.0, le=10.0)
    strengths: list[str] = Field(default_factory=list)
    mistakes: list[str] = Field(default_factory=list)
    missing_concepts: list[str] = Field(default_factory=list)
    suggested_improvements: list[str] = Field(default_factory=list)
    follow_up_question: str = Field(..., min_length=5)

    @model_validator(mode="after")
    def sync_total_score(self) -> "AnswerEvaluation":
        computed = round(
            self.technical_correctness
            + self.clarity
            + self.depth_of_understanding
            + self.communication_structure,
            2,
        )
        self.total_score = min(10.0, max(0.0, computed))
        return self


class InterviewTurnResponse(BaseModel):
    """One question-answer-evaluation turn exposed to the frontend."""

    turn_id: int
    turn_number: int
    question_text: str
    question_domain: str
    question_difficulty: str
    question_source: str
    is_follow_up: bool
    student_answer: str | None = None
    evaluation: AnswerEvaluation | None = None
    total_score: float | None = None


class RubricAverages(BaseModel):
    """Average marks across the four rubric criteria."""

    technical_correctness: float = 0.0
    clarity: float = 0.0
    depth_of_understanding: float = 0.0
    communication_structure: float = 0.0


class DomainBreakdown(BaseModel):
    """Domain-wise interview scoring summary."""

    domain: str
    questions_answered: int
    average_score: float


class InterviewReport(BaseModel):
    """Final interview report computed upon session completion."""

    session_id: str
    overall_score: float
    questions_answered: int
    total_configured_questions: int
    rubric_averages: RubricAverages
    domain_breakdown: list[DomainBreakdown]
    weak_topics: list[str]
    key_strengths: list[str]
    recommendations: list[str]


class InterviewSessionResponse(BaseModel):
    """Full interview session state returned after start, answer, next, or fetch."""

    session_id: str
    mode: str
    company_name: str | None = None
    domain: str | None = None
    difficulty: str
    total_questions: int
    primary_questions_asked: int
    status: str
    overall_score: float | None = None
    current_turn: InterviewTurnResponse | None = None
    turns: list[InterviewTurnResponse] = Field(default_factory=list)
    report: InterviewReport | None = None
    created_at: datetime


class SubmitAnswerRequest(BaseModel):
    """Student answer submitted via microphone transcript or typed text."""

    turn_id: int
    answer: str = Field(..., min_length=2, max_length=6000)


class GeneratedQuestionBatch(BaseModel):
    """Structured Gemini fallback questions when historical bank lacks enough matches."""

    questions: list[dict[str, str]]


class InterviewOptionsResponse(BaseModel):
    """Available companies, domains, and difficulty choices for mock interview config."""

    companies: list[str]
    domains: list[str]
    difficulties: list[str]


class SessionHistoryItem(BaseModel):
    """Compact summary row for the student's Performance Dashboard history."""

    session_id: str
    mode: str
    company_name: str | None = None
    domain: str | None = None
    difficulty: str
    status: str
    questions_answered: int
    overall_score: float | None = None
    created_at: datetime


class DashboardSummaryResponse(BaseModel):
    """Per-student interview analytics for Phase 11 Performance Dashboard."""

    total_sessions: int
    completed_sessions: int
    total_questions_answered: int
    overall_average_score: float
    rubric_averages: RubricAverages
    domain_performance: list[DomainBreakdown]
    weak_topics: list[str]
    recommendations: list[str]
    recent_sessions: list[SessionHistoryItem]

