from pydantic import BaseModel, ConfigDict, Field


class ExtractedQuestion(BaseModel):
    """Normalized interview question ready for PostgreSQL storage or API response."""

    model_config = ConfigDict(from_attributes=True)

    id: int | None = None
    question_hash: str
    question_text: str = Field(..., min_length=10)
    company_name: str
    batch_year: str
    domain: str
    difficulty: str
    interview_round: str
    source_reference: str


class QuestionBankStats(BaseModel):
    """Summary counts of extracted questions in the PostgreSQL/dev Question Bank."""

    total_questions: int
    storage_backend: str
    by_batch: dict[str, int]
    by_domain: dict[str, int]
    by_difficulty: dict[str, int]
    top_companies: dict[str, int]

