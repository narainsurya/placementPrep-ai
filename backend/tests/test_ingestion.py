from pathlib import Path

from docx import Document
import fitz

from app.ingestion.anonymizer import anonymize_text
from app.ingestion.pipeline import ingest_directory, inspect_directory
from app.models.ingestion import DocumentChunk


def _create_sample_pdf(path: Path, pages_text: list[str]) -> None:
    doc = fitz.open()
    for text in pages_text:
        page = doc.new_page()
        page.insert_text((72, 72), text)
    doc.save(path)
    doc.close()


def _create_sample_docx(path: Path, paragraphs: list[str], table_rows: list[list[str]]) -> None:
    doc = Document()
    for para in paragraphs:
        doc.add_paragraph(para)
    if table_rows:
        table = doc.add_table(rows=len(table_rows), cols=len(table_rows[0]))
        for r_idx, row in enumerate(table_rows):
            for c_idx, val in enumerate(row):
                table.cell(r_idx, c_idx).text = val
    doc.save(path)


def test_anonymizer_strips_student_pii_but_preserves_batch_years() -> None:
    raw = (
        "Student Name: Arun Kumar\n"
        "Roll No: 21pc14\n"
        "Email: 21pc14@psgtech.ac.in / arun.dev@gmail.com\n"
        "Phone: +91 98765 43210\n"
        "Profile: https://www.linkedin.com/in/arun-kumar-psg\n"
        "Batch: 2021\n"
        "Company: KLA\n"
        "Technical Round 1: Asked binary tree traversal and OS deadlock avoidance."
    )

    result = anonymize_text(raw)
    cleaned = result.cleaned_text

    assert "Arun Kumar" not in cleaned
    assert "21pc14" not in cleaned
    assert "arun.dev@gmail.com" not in cleaned
    assert "98765" not in cleaned
    assert "linkedin.com" not in cleaned
    assert "[REDACTED_NAME]" in cleaned
    assert "[REDACTED_ROLL]" in cleaned
    assert "[REDACTED_EMAIL]" in cleaned
    assert "[REDACTED_PHONE]" in cleaned
    assert "[REDACTED_PROFILE_URL]" in cleaned
    assert "Batch: 2021" in cleaned
    assert "Company: KLA" in cleaned
    assert result.redaction_counts["emails"] == 2
    assert result.redaction_counts["phones"] >= 1


def test_ingest_directory_processes_pdf_and_docx_for_all_five_batches(
    tmp_path: Path,
) -> None:
    raw_dir = tmp_path / "raw"
    raw_dir.mkdir()
    out_jsonl = tmp_path / "processed" / "chunks.jsonl"

    _create_sample_pdf(
        raw_dir / "2019_KLA_Experiences.pdf",
        [
            "Company: KLA\n"
            "Batch: 2019\n"
            "Submitted by: Priya R\n"
            "Email: 19pw03@psgtech.ac.in\n"
            "Online Assessment: Two dynamic programming and sliding window problems.\n\n"
            "Technical Round 1: Deep dive into linked list, BST, and time complexity."
        ],
    )
    _create_sample_pdf(
        raw_dir / "2020_Visa_Experiences.pdf",
        [
            "Company: Visa\n"
            "Batch: 2020\n"
            "Contact: 9840123456\n"
            "Technical Round 2: Explained ACID transactions, SQL joins, and indexing.\n\n"
            "HR Round: Why this company and tell me about yourself."
        ],
    )
    _create_sample_docx(
        raw_dir / "2021_2022_Zoho_Cisco.docx",
        paragraphs=[
            "Company: Zoho",
            "Batch: 2021",
            "Name: Karthik S",
            "Technical Round 1: OOP polymorphism, encapsulation, and SOLID design pattern.",
            "Company: Cisco",
            "Batch: 2022",
            "Technical Round 1: Computer network TCP vs UDP, DNS, and OSI model layers.",
        ],
        table_rows=[
            ["Round", "Topics"],
            ["Technical Round 2", "Operating system mutex, semaphore, and virtual memory paging"],
        ],
    )
    _create_sample_docx(
        raw_dir / "batch_23_amazon.docx",
        paragraphs=[
            "Company: Amazon",
            "Batch: 23",
            "Roll No: 23pt11",
            "Technical Round 1: Graph BFS, DFS, and heap priority queue.",
            "Technical Round 2: System design load balancer, caching, and rate limiter.",
        ],
        table_rows=[],
    )

    inspected = inspect_directory(raw_dir)
    assert len(inspected) == 4

    summary = ingest_directory(raw_dir, output_path=out_jsonl)
    assert summary.files_processed == 4
    assert summary.total_chunks >= 6
    assert set(summary.batches_found.keys()) == {"2019", "2020", "2021", "2022", "2023"}
    assert {"KLA", "Visa", "Zoho", "Cisco", "Amazon"}.issubset(
        set(summary.companies_found.keys())
    )

    # Confirm DOCX table text was extracted and PII never leaked.
    joined_text = "\n".join(chunk.text for chunk in summary.chunks)
    assert "semaphore" in joined_text
    assert "Priya R" not in joined_text
    assert "Karthik S" not in joined_text
    assert "19pw03" not in joined_text
    assert "9840123456" not in joined_text
    assert "23pt11" not in joined_text

    # Confirm JSONL output deserializes cleanly back to DocumentChunk models.
    lines = out_jsonl.read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == summary.total_chunks
    parsed = [DocumentChunk.model_validate_json(line) for line in lines]
    assert any(c.company_name == "Visa" and c.technical_domain == "DBMS" for c in parsed)
    assert any(c.company_name == "Cisco" and c.technical_domain == "CN" for c in parsed)
    assert any(c.batch_year == "2023" and c.technical_domain == "System Design" for c in parsed)


def test_folder_hierarchy_and_filename_author_names_are_anonymized(
    tmp_path: Path,
) -> None:
    raw_dir = tmp_path / "raw"
    nested_dir = raw_dir / "2k19 - Interview Experiences_" / "JPM" / "Banking"
    nested_dir.mkdir(parents=True)
    out_jsonl = tmp_path / "processed" / "chunks.jsonl"

    _create_sample_pdf(
        nested_dir / "19PW12_John_Doe_JPM.pdf",
        [
            "JP Morgan Interview Experience 2022\n"
            "John Doe (19PW12)\n"
            "Round 1: Online Test\n"
            "Questions on corporate finance, stock market, and probability.\n"
            "Round 2: Technical Interview\n"
            "SQL joins and Python programming."
        ],
    )

    summary = ingest_directory(raw_dir, output_path=out_jsonl)
    assert summary.files_processed == 1
    assert summary.batches_found == {"2019": len(summary.chunks)}
    assert summary.companies_found == {"JP Morgan": len(summary.chunks)}

    for chunk in summary.chunks:
        assert "John" not in chunk.text
        assert "Doe" not in chunk.text
        assert "19PW12" not in chunk.text
        assert "John" not in chunk.source_document
        assert "19PW12" not in chunk.source_document
        assert chunk.source_document.startswith("2019_JP_Morgan_Banking_doc01")

