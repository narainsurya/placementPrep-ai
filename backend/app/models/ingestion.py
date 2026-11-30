from pydantic import BaseModel, Field


class DocumentChunk(BaseModel):
    """Normalized, anonymized placement document chunk ready for vector & keyword indexing."""

    chunk_id: str
    text: str = Field(..., min_length=1)
    company_name: str = "Unknown"
    batch_year: str = "Unknown"
    interview_round: str = "General"
    technical_domain: str = "General"
    source_document: str
    chunk_index: int = 0

