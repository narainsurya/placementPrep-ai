from functools import lru_cache
from pathlib import Path
from typing import Any

import chromadb
from chromadb.api.models.Collection import Collection
from sentence_transformers import SentenceTransformer

from app.core.config import Settings
from app.models.chat import ChatFilters
from app.models.ingestion import DocumentChunk


@lru_cache(maxsize=2)
def get_embedding_model(model_name: str) -> SentenceTransformer:
    """Load and cache the local SentenceTransformer model once per process."""
    return SentenceTransformer(model_name)


@lru_cache(maxsize=4)
def get_chroma_collection(persist_dir: str, collection_name: str) -> Collection:
    """Open or create a persistent ChromaDB collection using cosine similarity."""
    Path(persist_dir).mkdir(parents=True, exist_ok=True)
    client = chromadb.PersistentClient(path=persist_dir)
    return client.get_or_create_collection(
        name=collection_name,
        metadata={"hnsw:space": "cosine"},
    )


def load_chunks_from_jsonl(jsonl_path: Path) -> list[DocumentChunk]:
    """Load anonymized DocumentChunk records from a JSONL file."""
    if not jsonl_path.exists():
        return []

    chunks: list[DocumentChunk] = []
    with jsonl_path.open("r", encoding="utf-8") as handle:
        for line in handle:
            stripped = line.strip()
            if stripped:
                chunks.append(DocumentChunk.model_validate_json(stripped))
    return chunks


def build_chroma_where_filter(filters: ChatFilters | None) -> dict[str, Any] | None:
    """Translate optional ChatFilters into a ChromaDB metadata filter clause."""
    if filters is None:
        return None

    clauses: list[dict[str, str]] = []
    for field_name in (
        "company_name",
        "batch_year",
        "technical_domain",
        "interview_round",
    ):
        value = getattr(filters, field_name)
        if value and value.strip() and value.strip().lower() != "all":
            clauses.append({field_name: value.strip()})

    if not clauses:
        return None
    if len(clauses) == 1:
        return clauses[0]
    return {"$and": clauses}


def index_chunks_to_chroma(
    chunks: list[DocumentChunk],
    settings: Settings,
    batch_size: int = 64,
) -> int:
    """Embed DocumentChunk texts locally with all-MiniLM-L6-v2 and upsert into ChromaDB."""
    if not chunks:
        return 0

    model = get_embedding_model(settings.embedding_model_name)
    collection = get_chroma_collection(
        settings.chroma_persist_dir,
        settings.chroma_collection_name,
    )

    total_indexed = 0
    for start in range(0, len(chunks), batch_size):
        batch = chunks[start : start + batch_size]
        texts = [chunk.text for chunk in batch]
        embeddings = model.encode(
            texts,
            normalize_embeddings=True,
            show_progress_bar=False,
        ).tolist()

        metadatas = [
            {
                "company_name": chunk.company_name,
                "batch_year": chunk.batch_year,
                "interview_round": chunk.interview_round,
                "technical_domain": chunk.technical_domain,
                "source_document": chunk.source_document,
                "chunk_index": chunk.chunk_index,
            }
            for chunk in batch
        ]
        ids = [chunk.chunk_id for chunk in batch]

        collection.upsert(
            ids=ids,
            documents=texts,
            embeddings=embeddings,
            metadatas=metadatas,
        )
        total_indexed += len(batch)

    return total_indexed

