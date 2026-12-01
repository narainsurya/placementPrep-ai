from pydantic import BaseModel, Field


class ChatFilters(BaseModel):
    """Optional metadata filters applied before semantic and BM25 retrieval."""

    company_name: str | None = Field(default=None, max_length=100)
    batch_year: str | None = Field(default=None, max_length=10)
    technical_domain: str | None = Field(default=None, max_length=60)
    interview_round: str | None = Field(default=None, max_length=60)


class ChatRequest(BaseModel):
    """Incoming student query for the Placement Intelligence Chatbot."""

    query: str = Field(..., min_length=2, max_length=1000)
    filters: ChatFilters = Field(default_factory=ChatFilters)
    top_k: int | None = Field(
        default=None,
        ge=1,
        le=15,
        description="Optional manual top-k override; null enables dynamic sizing.",
    )
    use_hybrid: bool = True


class SourceReference(BaseModel):
    """Anonymized historical chunk citation returned alongside chatbot answers."""

    chunk_id: str
    source_document: str
    company_name: str
    batch_year: str
    interview_round: str
    technical_domain: str
    excerpt: str
    score: float
    retrieval_sources: list[str] = Field(default_factory=list)


class ChatResponse(BaseModel):
    """Complete RAG response with grounded answer and source citations."""

    answer: str
    sources: list[SourceReference]
    retrieval_mode: str
    selected_k: int = 0
    grounded: bool


class ChatFilterOptions(BaseModel):
    """Available filter values derived from the indexed placement corpus."""

    companies: list[str]
    batches: list[str]
    rounds: list[str]
    domains: list[str]
