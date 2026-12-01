from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
import re

from rank_bm25 import BM25Okapi

from app.core.config import Settings
from app.db.chroma import (
    build_chroma_where_filter,
    get_chroma_collection,
    get_embedding_model,
    load_chunks_from_jsonl,
)
from app.models.chat import ChatFilterOptions, ChatFilters
from app.models.ingestion import DocumentChunk

TOKEN_PATTERN = re.compile(r"[a-z0-9]+")
BROAD_QUERY_TERMS = (
    "process",
    "rounds",
    "frequently",
    "all",
    "topics",
    "prepare",
    "preparation",
    "experiences",
    "pattern",
    "overview",
    "compare",
    "summary",
    "usually",
    "asked by",
    "previous",
    "previously",
)
AGGREGATION_QUERY_TERMS = (
    "which companies",
    "what companies",
    "list companies",
    "list some companies",
    "all companies",
    "companies above",
    "companies with",
    "cgpa",
    "gpa",
    "cutoff",
    "cut-off",
    "eligibility",
    "eligible",
    "criteria",
    "visited",
)


@dataclass
class RetrievedChunk:
    """A retrieved placement chunk with ranking and fusion provenance."""

    chunk: DocumentChunk
    score: float
    semantic_similarity: float | None = None
    semantic_rank: int | None = None
    bm25_rank: int | None = None
    retrieval_sources: list[str] = field(default_factory=list)


def tokenize_for_bm25(text: str) -> list[str]:
    """Tokenize text into lowercase alphanumeric terms for BM25 matching."""
    return TOKEN_PATTERN.findall(text.lower())


def matches_filters(chunk: DocumentChunk, filters: ChatFilters | None) -> bool:
    """Check whether a DocumentChunk satisfies all active metadata filters."""
    if filters is None:
        return True

    checks = (
        ("company_name", chunk.company_name),
        ("batch_year", chunk.batch_year),
        ("technical_domain", chunk.technical_domain),
        ("interview_round", chunk.interview_round),
    )
    for field_name, chunk_val in checks:
        target = getattr(filters, field_name)
        if target and target.strip() and target.strip().lower() != "all":
            if chunk_val.strip().lower() != target.strip().lower():
                return False
    return True


class BM25Index:
    """In-memory BM25 keyword index built over anonymized DocumentChunk records."""

    def __init__(self, chunks: list[DocumentChunk]) -> None:
        self.chunks = chunks
        tokenized_docs = [
            tokenize_for_bm25(
                f"{chunk.company_name} {chunk.batch_year} {chunk.interview_round} "
                f"{chunk.technical_domain} {chunk.text}"
            )
            for chunk in chunks
        ]
        self._bm25 = BM25Okapi(tokenized_docs) if tokenized_docs else None

    def search(
        self,
        query: str,
        filters: ChatFilters | None = None,
        top_k: int = 24,
    ) -> list[RetrievedChunk]:
        if self._bm25 is None or not self.chunks:
            return []

        tokens = tokenize_for_bm25(query)
        if not tokens:
            return []

        scores = self._bm25.get_scores(tokens)
        ranked_indices = sorted(
            range(len(self.chunks)),
            key=lambda idx: scores[idx],
            reverse=True,
        )

        results: list[RetrievedChunk] = []
        for idx in ranked_indices:
            score = float(scores[idx])
            if score <= 0.0:
                continue
            chunk = self.chunks[idx]
            if not matches_filters(chunk, filters):
                continue
            results.append(
                RetrievedChunk(
                    chunk=chunk,
                    score=score,
                    bm25_rank=len(results) + 1,
                    retrieval_sources=["bm25"],
                )
            )
            if len(results) >= top_k:
                break
        return results


_bm25_cache: dict[str, tuple[float, BM25Index]] = {}


def get_bm25_index(jsonl_path: Path) -> BM25Index:
    """Load and cache the BM25 index, invalidating automatically if chunks.jsonl changes."""
    key = str(jsonl_path.resolve())
    if not jsonl_path.exists():
        return BM25Index([])

    mtime = jsonl_path.stat().st_mtime
    cached = _bm25_cache.get(key)
    if cached and cached[0] == mtime:
        return cached[1]

    chunks = load_chunks_from_jsonl(jsonl_path)
    index = BM25Index(chunks)
    _bm25_cache[key] = (mtime, index)
    return index


def semantic_search(
    query: str,
    filters: ChatFilters | None,
    settings: Settings,
    top_k: int = 24,
) -> list[RetrievedChunk]:
    """Perform dense semantic retrieval against ChromaDB using local MiniLM embeddings."""
    collection = get_chroma_collection(
        settings.chroma_persist_dir,
        settings.chroma_collection_name,
    )
    total_count = collection.count()
    if total_count == 0:
        return []

    model = get_embedding_model(settings.embedding_model_name)
    query_embedding = model.encode(
        [query],
        normalize_embeddings=True,
        show_progress_bar=False,
    ).tolist()

    where_clause = build_chroma_where_filter(filters)
    result = collection.query(
        query_embeddings=query_embedding,
        n_results=min(top_k, total_count),
        where=where_clause,
        include=["documents", "metadatas", "distances"],
    )

    ids = (result.get("ids") or [[]])[0]
    docs = (result.get("documents") or [[]])[0]
    metadatas = (result.get("metadatas") or [[]])[0]
    distances = (result.get("distances") or [[]])[0]

    hits: list[RetrievedChunk] = []
    for rank, (chunk_id, text, meta, dist) in enumerate(
        zip(ids, docs, metadatas, distances),
        start=1,
    ):
        meta = meta or {}
        similarity = max(0.0, 1.0 - float(dist))
        chunk = DocumentChunk(
            chunk_id=chunk_id,
            text=text,
            company_name=str(meta.get("company_name", "Unknown")),
            batch_year=str(meta.get("batch_year", "Unknown")),
            interview_round=str(meta.get("interview_round", "General")),
            technical_domain=str(meta.get("technical_domain", "General")),
            source_document=str(meta.get("source_document", "Unknown")),
            chunk_index=int(meta.get("chunk_index", 0)),
        )
        hits.append(
            RetrievedChunk(
                chunk=chunk,
                score=similarity,
                semantic_similarity=similarity,
                semantic_rank=rank,
                retrieval_sources=["semantic"],
            )
        )
    return hits


def reciprocal_rank_fusion(
    semantic_hits: list[RetrievedChunk],
    bm25_hits: list[RetrievedChunk],
    rrf_k: int = 60,
    top_n: int | None = None,
    query: str = "",
) -> list[RetrievedChunk]:
    """Fuse semantic and BM25 rankings using Reciprocal Rank Fusion (RRF)."""
    fused: dict[str, RetrievedChunk] = {}

    for rank, item in enumerate(semantic_hits, start=1):
        cid = item.chunk.chunk_id
        rrf_contrib = 1.0 / (rrf_k + rank)
        fused[cid] = RetrievedChunk(
            chunk=item.chunk,
            score=rrf_contrib,
            semantic_similarity=item.semantic_similarity,
            semantic_rank=rank,
            retrieval_sources=["semantic"],
        )

    for rank, item in enumerate(bm25_hits, start=1):
        cid = item.chunk.chunk_id
        rrf_contrib = 1.0 / (rrf_k + rank)
        if cid in fused:
            existing = fused[cid]
            existing.score += rrf_contrib
            existing.bm25_rank = rank
            if "bm25" not in existing.retrieval_sources:
                existing.retrieval_sources.append("bm25")
        else:
            fused[cid] = RetrievedChunk(
                chunk=item.chunk,
                score=rrf_contrib,
                semantic_similarity=item.semantic_similarity,
                bm25_rank=rank,
                retrieval_sources=["bm25"],
            )

    # Slight affinity bonus when the user explicitly names a chunk's company in the query.
    lowered_query = query.lower().strip()
    if lowered_query:
        for item in fused.values():
            company = item.chunk.company_name.strip().lower()
            if company and company != "unknown" and re.search(
                rf"\b{re.escape(company)}\b", lowered_query
            ):
                item.score += 0.008

    ranked = sorted(fused.values(), key=lambda x: x.score, reverse=True)
    return ranked[:top_n] if top_n is not None else ranked


def _is_aggregation_query(query: str, filters: ChatFilters | None) -> bool:
    """Detect cross-company listing or criteria queries (e.g. CGPA cutoff across companies)."""
    if filters and filters.company_name and filters.company_name.strip():
        return False
    lowered = query.lower()
    return any(term in lowered for term in AGGREGATION_QUERY_TERMS)


def _determine_dynamic_ceiling(
    query: str,
    filters: ChatFilters | None,
    is_aggregation: bool = False,
) -> int:
    """Choose the upper bound of chunks based on query breadth and active filters."""
    if is_aggregation:
        return 28

    lowered = query.lower()
    is_broad = any(term in lowered for term in BROAD_QUERY_TERMS)
    has_narrow_filter = bool(
        filters and ((filters.batch_year and filters.interview_round) or filters.interview_round)
    )

    if is_broad:
        return 10 if has_narrow_filter else 12
    return 6 if has_narrow_filter else 8


def _apply_company_diversity(
    candidates: list[RetrievedChunk],
    max_per_company: int = 2,
) -> list[RetrievedChunk]:
    """Spread results across distinct companies (1 per company first, then 2nd pass)."""
    first_pass: list[RetrievedChunk] = []
    second_pass: list[RetrievedChunk] = []
    overflow: list[RetrievedChunk] = []
    counts: dict[str, int] = defaultdict(int)

    for item in candidates:
        company = item.chunk.company_name
        counts[company] += 1
        if counts[company] == 1:
            first_pass.append(item)
        elif counts[company] <= max_per_company:
            second_pass.append(item)
        else:
            overflow.append(item)

    return first_pass + second_pass + overflow


def _apply_document_diversity(
    candidates: list[RetrievedChunk],
    max_per_doc: int = 2,
) -> list[RetrievedChunk]:
    """Prefer diverse source documents before including repeated chunks from one file."""
    doc_counts: dict[str, int] = defaultdict(int)
    primary: list[RetrievedChunk] = []
    overflow: list[RetrievedChunk] = []

    for item in candidates:
        doc = item.chunk.source_document
        if doc_counts[doc] < max_per_doc:
            doc_counts[doc] += 1
            primary.append(item)
        else:
            overflow.append(item)

    return primary + overflow


def select_dynamic_top_k(
    query: str,
    candidates: list[RetrievedChunk],
    filters: ChatFilters | None = None,
    min_k: int = 2,
) -> list[RetrievedChunk]:
    """Dynamically pick relevant, diverse chunks using score-gap & quality gates."""
    if not candidates:
        return []

    top_item = candidates[0]
    top_sim = top_item.semantic_similarity
    # Reject completely unrelated noise when neither semantic nor BM25 strongly matches.
    if top_item.bm25_rank is None and top_sim is not None and top_sim < 0.12:
        return []

    is_aggregation = _is_aggregation_query(query, filters)
    target_ceiling = _determine_dynamic_ceiling(
        query,
        filters,
        is_aggregation=is_aggregation,
    )
    diversified = (
        _apply_company_diversity(candidates, max_per_company=2)
        if is_aggregation
        else _apply_document_diversity(candidates, max_per_doc=2)
    )
    top_score = diversified[0].score
    if top_score <= 0.0:
        return []

    min_ratio = 0.25 if is_aggregation else 0.45
    selected: list[RetrievedChunk] = []
    for item in diversified:
        if len(selected) >= target_ceiling:
            break

        sim = item.semantic_similarity
        passes_floor = item.bm25_rank is not None or (sim is not None and sim >= 0.20)
        if not passes_floor and len(selected) >= 1:
            continue

        relative_ratio = item.score / top_score
        if len(selected) < min_k:
            if len(selected) == 0 or relative_ratio >= 0.30:
                selected.append(item)
            continue

        if relative_ratio >= min_ratio and (
            item.bm25_rank is not None or (sim is not None and sim >= 0.25)
        ):
            selected.append(item)

    return selected


def retrieve_relevant_chunks(
    query: str,
    filters: ChatFilters | None,
    settings: Settings,
    top_k: int | None = None,
    use_hybrid: bool = True,
) -> list[RetrievedChunk]:
    """Run semantic search + optional BM25 RRF fusion with dynamic or fixed top-k."""
    is_aggregation = top_k is None and _is_aggregation_query(query, filters)
    candidate_pool = 60 if is_aggregation else max((top_k or 12) * 2, 24)
    sem_hits = semantic_search(query, filters, settings, top_k=candidate_pool)

    if not use_hybrid:
        if top_k is not None:
            return sem_hits[:top_k]
        return select_dynamic_top_k(query, sem_hits, filters=filters)

    bm25_index = get_bm25_index(Path(settings.chunks_jsonl_path))
    bm25_hits = bm25_index.search(query, filters=filters, top_k=candidate_pool)

    if not bm25_hits:
        if top_k is not None:
            return sem_hits[:top_k]
        return select_dynamic_top_k(query, sem_hits, filters=filters)

    fused = reciprocal_rank_fusion(
        sem_hits,
        bm25_hits,
        top_n=top_k,
        query=query,
    )
    if top_k is not None:
        return fused
    return select_dynamic_top_k(query, fused, filters=filters)


def get_available_filter_options(settings: Settings) -> ChatFilterOptions:
    """Return sorted unique filter values from chunks.jsonl or ChromaDB metadata."""
    chunks = load_chunks_from_jsonl(Path(settings.chunks_jsonl_path))
    if not chunks:
        collection = get_chroma_collection(
            settings.chroma_persist_dir,
            settings.chroma_collection_name,
        )
        if collection.count() > 0:
            raw = collection.get(include=["metadatas"])
            metadatas = raw.get("metadatas") or []
            companies = sorted({str(m.get("company_name")) for m in metadatas if m.get("company_name")})
            batches = sorted({str(m.get("batch_year")) for m in metadatas if m.get("batch_year")})
            rounds = sorted({str(m.get("interview_round")) for m in metadatas if m.get("interview_round")})
            domains = sorted({str(m.get("technical_domain")) for m in metadatas if m.get("technical_domain")})
            return ChatFilterOptions(
                companies=companies,
                batches=batches,
                rounds=rounds,
                domains=domains,
            )
        return ChatFilterOptions(companies=[], batches=[], rounds=[], domains=[])

    return ChatFilterOptions(
        companies=sorted({c.company_name for c in chunks}),
        batches=sorted({c.batch_year for c in chunks}),
        rounds=sorted({c.interview_round for c in chunks}),
        domains=sorted({c.technical_domain for c in chunks}),
    )
