from dataclasses import dataclass
from pathlib import Path

from docx import Document
from docx.document import Document as DocxDocument
from docx.oxml.table import CT_Tbl
from docx.oxml.text.paragraph import CT_P
from docx.table import Table
from docx.text.paragraph import Paragraph
import fitz

SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".txt", ".md"}


@dataclass(frozen=True)
class ExtractedDocument:
    """Raw extracted text and source metadata from a placement record file."""

    source_document: str
    file_type: str
    page_count: int
    raw_text: str

    @property
    def char_count(self) -> int:
        return len(self.raw_text)


def extract_text_from_pdf(file_path: Path) -> tuple[str, int]:
    """Extract text page-by-page from a PDF using PyMuPDF."""
    pages: list[str] = []
    with fitz.open(file_path) as pdf:
        page_count = len(pdf)
        for page in pdf:
            text = (page.get_text("text") or "").strip()
            if text:
                pages.append(text)
    return "\n\n".join(pages), page_count


def _iter_docx_blocks(doc: DocxDocument):
    """Yield paragraphs and tables in the exact order they appear in the DOCX body."""
    body = doc.element.body
    for child in body.iterchildren():
        if isinstance(child, CT_P):
            yield Paragraph(child, doc)
        elif isinstance(child, CT_Tbl):
            yield Table(child, doc)


def extract_text_from_docx(file_path: Path) -> tuple[str, int]:
    """Extract paragraphs and tables in reading order from a Word document."""
    doc = Document(file_path)
    blocks: list[str] = []

    for block in _iter_docx_blocks(doc):
        if isinstance(block, Paragraph):
            text = block.text.strip()
            if text:
                blocks.append(text)
        elif isinstance(block, Table):
            row_lines: list[str] = []
            for row in block.rows:
                cells = [cell.text.strip().replace("\n", " ") for cell in row.cells]
                non_empty = [cell for cell in cells if cell]
                if non_empty:
                    row_lines.append(" | ".join(non_empty))
            if row_lines:
                blocks.append("\n".join(row_lines))

    return "\n\n".join(blocks), 1


def extract_document(file_path: Path) -> ExtractedDocument:
    """Extract text from a supported PDF, DOCX, TXT, or MD file."""
    suffix = file_path.suffix.lower()
    if suffix not in SUPPORTED_EXTENSIONS:
        raise ValueError(f"Unsupported file format: {file_path.suffix}")

    if suffix == ".pdf":
        raw_text, page_count = extract_text_from_pdf(file_path)
    elif suffix == ".docx":
        raw_text, page_count = extract_text_from_docx(file_path)
    else:
        raw_text = file_path.read_text(encoding="utf-8", errors="replace").strip()
        page_count = 1

    return ExtractedDocument(
        source_document=file_path.name,
        file_type=suffix.lstrip("."),
        page_count=page_count,
        raw_text=raw_text,
    )


def discover_documents(input_dir: Path) -> list[Path]:
    """Recursively find supported placement documents while skipping Office lock files."""
    if not input_dir.exists():
        return []

    files = [
        path
        for path in input_dir.rglob("*")
        if path.is_file()
        and path.suffix.lower() in SUPPORTED_EXTENSIONS
        and not path.name.startswith("~$")
    ]
    return sorted(files, key=lambda p: str(p).lower())

