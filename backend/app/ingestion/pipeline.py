from collections import Counter, defaultdict
from dataclasses import dataclass, field
import hashlib
from pathlib import Path
import re

from app.ingestion.anonymizer import (
    anonymize_text,
    extract_candidate_names_from_filename,
)
from app.ingestion.chunker import build_document_chunks
from app.ingestion.extractor import discover_documents, extract_document
from app.ingestion.metadata import (
    extract_batch_year,
    extract_company_name,
    extract_metadata_from_relative_path,
)
from app.models.ingestion import DocumentChunk


@dataclass
class IngestionSummary:
    """Audit report produced after ingesting a directory of placement files."""

    files_processed: int = 0
    files_skipped_empty: int = 0
    files_skipped_duplicate: int = 0
    total_chunks: int = 0
    batches_found: dict[str, int] = field(default_factory=dict)
    companies_found: dict[str, int] = field(default_factory=dict)
    redaction_totals: dict[str, int] = field(default_factory=dict)
    chunks: list[DocumentChunk] = field(default_factory=list)


def _safe_slug(value: str) -> str:
    return re.sub(r"[^A-Za-z0-9]+", "_", value).strip("_") or "Unknown"


def inspect_directory(input_dir: Path) -> list[dict[str, object]]:
    """Inspect supported files in a folder without persisting any chunks."""
    reports: list[dict[str, object]] = []
    for path in discover_documents(input_dir):
        extracted = extract_document(path)
        preview = extracted.raw_text[:200].replace("\n", " ")
        reports.append(
            {
                "file": extracted.source_document,
                "type": extracted.file_type,
                "pages": extracted.page_count,
                "chars": extracted.char_count,
                "preview": preview,
            }
        )
    return reports


def ingest_directory(
    input_dir: Path,
    output_path: Path | None = None,
    chunk_size: int = 900,
    chunk_overlap: int = 150,
) -> IngestionSummary:
    """Run extraction -> anonymization -> metadata -> chunking across all raw documents."""
    files = discover_documents(input_dir)
    all_chunks: list[DocumentChunk] = []
    batch_counter: Counter[str] = Counter()
    company_counter: Counter[str] = Counter()
    redaction_counter: Counter[str] = Counter()
    doc_seq_counter: dict[tuple[str, str, str], int] = defaultdict(int)
    seen_hashes: set[str] = set()

    files_processed = 0
    files_skipped_empty = 0
    files_skipped_duplicate = 0

    for file_path in files:
        extracted = extract_document(file_path)
        if not extracted.raw_text.strip():
            files_skipped_empty += 1
            continue

        rel_path = file_path.relative_to(input_dir)
        path_meta = extract_metadata_from_relative_path(rel_path)

        extra_names = extract_candidate_names_from_filename(file_path.name)
        anon = anonymize_text(extracted.raw_text, extra_names=extra_names)

        content_hash = hashlib.sha256(anon.cleaned_text.encode("utf-8")).hexdigest()
        if content_hash in seen_hashes:
            files_skipped_duplicate += 1
            continue
        seen_hashes.add(content_hash)

        redaction_counter.update(anon.redaction_counts)

        folder_batch = path_meta["batch_year"]
        batch_year = (
            folder_batch
            if folder_batch != "Unknown"
            else extract_batch_year(anon.cleaned_text, str(rel_path))
        )

        folder_company = path_meta["company_name"]
        company_name = (
            folder_company
            if folder_company != "Unknown"
            else extract_company_name(anon.cleaned_text, str(rel_path))
        )

        role_hint = path_meta["role_hint"]
        key = (batch_year, company_name, role_hint)
        doc_seq_counter[key] += 1
        seq_num = doc_seq_counter[key]

        # Anonymized source identifier: never exposes raw student names or roll numbers.
        parts = [batch_year, _safe_slug(company_name)]
        if role_hint:
            parts.append(_safe_slug(role_hint))
        parts.append(f"doc{seq_num:02d}")
        anon_source_doc = f"{'_'.join(parts)}.{extracted.file_type}"

        doc_chunks = build_document_chunks(
            cleaned_text=anon.cleaned_text,
            source_document=anon_source_doc,
            default_company=company_name,
            default_batch=batch_year,
            lock_batch=(folder_batch != "Unknown"),
            lock_company=(folder_company != "Unknown"),
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
        )
        all_chunks.extend(doc_chunks)
        files_processed += 1

        for chunk in doc_chunks:
            batch_counter[chunk.batch_year] += 1
            company_counter[chunk.company_name] += 1

    if output_path is not None:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with output_path.open("w", encoding="utf-8") as handle:
            for chunk in all_chunks:
                handle.write(chunk.model_dump_json() + "\n")

    return IngestionSummary(
        files_processed=files_processed,
        files_skipped_empty=files_skipped_empty,
        files_skipped_duplicate=files_skipped_duplicate,
        total_chunks=len(all_chunks),
        batches_found=dict(sorted(batch_counter.items())),
        companies_found=dict(sorted(company_counter.items())),
        redaction_totals=dict(redaction_counter),
        chunks=all_chunks,
    )
