from dataclasses import dataclass
import re

from app.ingestion.metadata import (
    classify_interview_round,
    classify_technical_domain,
    extract_batch_year,
    extract_company_name,
)
from app.models.ingestion import DocumentChunk

SECTION_BOUNDARY_PATTERN = re.compile(
    r"(?im)(?=^(?:company(?:\s+name)?\s*[:\-]|===\s*.+?\s*===|#{1,3}\s+\S|"
    r"(?:online\s*(?:/\s*aptitude)?\s*(?:assessment|test|round|coding)|"
    r"technical\s+round[\s\-]*\d*|tech\s+round[\s\-]*\d*|round[\s\-]*\d+\b|"
    r"(?:first|second|third)\s+round\b|"
    r"group\s+discussion|managerial\s+round|hr\s+(?:round|interview))\b))"
)


@dataclass(frozen=True)
class SectionBlock:
    """Logical section with inherited company and batch context."""

    text: str
    company_name: str
    batch_year: str
    interview_round: str


def _slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return slug or "unknown"


def split_into_sections(
    cleaned_text: str,
    source_document: str,
    default_company: str = "Unknown",
    default_batch: str = "Unknown",
    lock_batch: bool = False,
    lock_company: bool = False,
) -> list[SectionBlock]:
    """Split a cleaned placement document into logical company/round sections."""
    doc_batch = (
        default_batch
        if default_batch != "Unknown"
        else extract_batch_year(cleaned_text, source_document)
    )
    doc_company = (
        default_company
        if default_company != "Unknown"
        else extract_company_name(cleaned_text, source_document)
    )

    raw_parts = [
        part.strip()
        for part in SECTION_BOUNDARY_PATTERN.split(cleaned_text)
        if part and part.strip()
    ]
    if not raw_parts:
        raw_parts = [cleaned_text.strip()] if cleaned_text.strip() else []

    sections: list[SectionBlock] = []
    active_company = doc_company
    active_batch = doc_batch

    for part in raw_parts:
        if not lock_company:
            part_company = extract_company_name(part, "")
            if part_company != "Unknown":
                active_company = part_company

        if not lock_batch:
            part_batch = extract_batch_year(part, "")
            if part_batch != "Unknown":
                active_batch = part_batch

        round_label = classify_interview_round(part)
        sections.append(
            SectionBlock(
                text=part,
                company_name=active_company,
                batch_year=active_batch,
                interview_round=round_label,
            )
        )

    return sections


def chunk_text(
    text: str,
    chunk_size: int = 900,
    chunk_overlap: int = 150,
) -> list[str]:
    """Split text into overlapping, boundary-aware chunks sized for embeddings."""
    cleaned = text.strip()
    if not cleaned:
        return []
    if len(cleaned) <= chunk_size:
        return [cleaned]

    chunks: list[str] = []
    start = 0
    text_len = len(cleaned)

    while start < text_len:
        end = min(start + chunk_size, text_len)
        if end < text_len:
            window = cleaned[start:end]
            split_at = max(
                window.rfind("\n\n"),
                window.rfind("\n"),
                window.rfind(". "),
                window.rfind("? "),
            )
            if split_at > chunk_size // 2:
                end = start + split_at + 1

        piece = cleaned[start:end].strip()
        if piece:
            chunks.append(piece)

        if end >= text_len:
            break
        start = max(end - chunk_overlap, start + 1)

    return chunks


def build_document_chunks(
    cleaned_text: str,
    source_document: str,
    default_company: str = "Unknown",
    default_batch: str = "Unknown",
    lock_batch: bool = False,
    lock_company: bool = False,
    chunk_size: int = 900,
    chunk_overlap: int = 150,
) -> list[DocumentChunk]:
    """Convert cleaned document text into metadata-rich DocumentChunk models."""
    sections = split_into_sections(
        cleaned_text,
        source_document=source_document,
        default_company=default_company,
        default_batch=default_batch,
        lock_batch=lock_batch,
        lock_company=lock_company,
    )
    source_stem = _slugify(source_document.rsplit(".", 1)[0])
    chunks: list[DocumentChunk] = []
    global_idx = 0

    for section in sections:
        for text_piece in chunk_text(
            section.text,
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
        ):
            round_label = classify_interview_round(text_piece)
            if round_label == "General":
                round_label = section.interview_round

            domain_label = classify_technical_domain(text_piece)
            company_slug = _slugify(section.company_name)
            chunk_id = (
                f"{source_stem}__b{section.batch_year}__{company_slug}__{global_idx:04d}"
            )

            chunks.append(
                DocumentChunk(
                    chunk_id=chunk_id,
                    text=text_piece,
                    company_name=section.company_name,
                    batch_year=section.batch_year,
                    interview_round=round_label,
                    technical_domain=domain_label,
                    source_document=source_document,
                    chunk_index=global_idx,
                )
            )
            global_idx += 1

    return chunks
