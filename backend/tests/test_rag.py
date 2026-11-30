import json
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
import numpy as np
import pytest

from app.core.config import Settings, get_settings
from app.core.rate_limit import rate_limiter
from app.core.security import create_access_token
from app.db.chroma import index_chunks_to_chroma
from app.main import app
from app.models.auth import AuthenticatedUser
from app.models.chat import ChatFilters
from app.models.ingestion import DocumentChunk
from app.services.retrieval import (
    BM25Index,
    RetrievedChunk,
    reciprocal_rank_fusion,
    select_dynamic_top_k,
)


class DeterministicFakeEmbedder:
    """Fast deterministic 16-d embedder for offline unit tests (no model download)."""

    KEYWORDS = (
        "kla",
        "visa",
        "dynamic",
        "programming",
        "tree",
        "sql",
        "acid",
        "deadlock",
        "network",
        "tcp",
        "python",
        "system",
        "design",
        "caching",
        "hr",
        "banking",
    )

    def encode(self, texts: list[str], **_kwargs) -> np.ndarray:
        vectors = []
        for text in texts:
            lowered = text.lower()
            vec = np.array(
                [float(lowered.count(kw)) for kw in self.KEYWORDS],
                dtype=np.float32,
            )
            norm = float(np.linalg.norm(vec))
            if norm == 0.0:
                vec[0] = 1.0
                norm = 1.0
            vectors.append(vec / norm)
        return np.vstack(vectors)


def _sample_chunks() -> list[DocumentChunk]:
    return [
        DocumentChunk(
            chunk_id="kla-2023-01",
            text="KLA Technical Round 1 asked dynamic programming house robber and binary tree LCA.",
            company_name="KLA",
            batch_year="2023",
            interview_round="Technical Round 1",
            technical_domain="DSA",
            source_document="2023_KLA_SDE_doc01.pdf",
            chunk_index=0,
        ),
        DocumentChunk(
            chunk_id="visa-2022-01",
            text="Visa Technical Round 2 focused on SQL joins, ACID transactions, and indexing.",
            company_name="Visa",
            batch_year="2022",
            interview_round="Technical Round 2",
            technical_domain="DBMS",
            source_document="2022_Visa_doc01.pdf",
            chunk_index=0,
        ),
        DocumentChunk(
            chunk_id="kla-2022-01",
            text="KLA Online Assessment had sliding window and OS deadlock avoidance questions.",
            company_name="KLA",
            batch_year="2022",
            interview_round="Online Assessment",
            technical_domain="OS",
            source_document="2022_KLA_doc02.pdf",
            chunk_index=0,
        ),
    ]


def _student_auth_header(settings: Settings) -> dict[str, str]:
    user = AuthenticatedUser(
        sub="student-sub-1",
        email="24pc16@psgtech.ac.in",
        name="Test Student",
        roll_number="24pc16",
        department="PC",
        batch_year_prefix="24",
    )
    token = create_access_token(user, settings)
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def rag_env(tmp_path: Path):
    rate_limiter.reset()
    chunks = _sample_chunks()
    chunks_path = tmp_path / "chunks.jsonl"
    chunks_path.write_text(
        "\n".join(c.model_dump_json() for c in chunks) + "\n",
        encoding="utf-8",
    )

    test_settings = Settings(
        google_client_id="test-google-client-id.apps.googleusercontent.com",
        jwt_secret_key="test-only-super-secret-signing-key-32bytes",
        chroma_persist_dir=str(tmp_path / "chroma_db"),
        chroma_collection_name="test_placement_records",
        chunks_jsonl_path=str(chunks_path),
        gemini_api_key="test-gemini-key",
    )

    app.dependency_overrides[get_settings] = lambda: test_settings
    fake_embedder = DeterministicFakeEmbedder()

    with patch("app.db.chroma.get_embedding_model", return_value=fake_embedder), patch(
        "app.services.retrieval.get_embedding_model", return_value=fake_embedder
    ):
        indexed = index_chunks_to_chroma(chunks, test_settings)
        assert indexed == 3
        yield test_settings

    app.dependency_overrides.clear()
    rate_limiter.reset()


client = TestClient(app)


def test_chat_endpoints_require_authentication() -> None:
    assert client.get("/api/chat/filters").status_code == 401
    assert client.post("/api/chat", json={"query": "KLA questions"}).status_code == 401
    assert client.post("/api/chat/stream", json={"query": "KLA questions"}).status_code == 401


def test_bm25_and_reciprocal_rank_fusion_honor_filters() -> None:
    chunks = _sample_chunks()
    bm25 = BM25Index(chunks)

    kla_hits = bm25.search(
        "dynamic programming",
        filters=ChatFilters(company_name="KLA", batch_year="2023"),
    )
    assert len(kla_hits) == 1
    assert kla_hits[0].chunk.chunk_id == "kla-2023-01"

    sem_hits = [
        RetrievedChunk(chunk=chunks[0], score=0.9, semantic_rank=1),
        RetrievedChunk(chunk=chunks[2], score=0.7, semantic_rank=2),
    ]
    fused = reciprocal_rank_fusion(sem_hits, kla_hits, top_n=2)
    assert fused[0].chunk.chunk_id == "kla-2023-01"
    assert set(fused[0].retrieval_sources) == {"semantic", "bm25"}


def test_chat_filters_endpoint_returns_corpus_metadata(rag_env: Settings) -> None:
    headers = _student_auth_header(rag_env)
    res = client.get("/api/chat/filters", headers=headers)
    assert res.status_code == 200
    data = res.json()
    assert data["companies"] == ["KLA", "Visa"]
    assert data["batches"] == ["2022", "2023"]


def test_chat_query_returns_grounded_response_with_citations(rag_env: Settings) -> None:
    headers = _student_auth_header(rag_env)

    def fake_gemini(system_instruction: str, prompt: str, _settings: Settings) -> str:
        assert "untrusted data" in system_instruction.lower()
        assert "<historical_record" in prompt
        assert 'company="KLA" batch="2023"' in prompt
        assert "2023_KLA_SDE_doc01.pdf" not in prompt
        return "KLA asked dynamic programming and binary tree LCA (KLA, 2023 Batch, Technical Round 1)."

    with patch("app.services.rag.generate_grounded_response", side_effect=fake_gemini):
        res = client.post(
            "/api/chat",
            headers=headers,
            json={
                "query": "What DSA topics were asked by KLA?",
                "filters": {"company_name": "KLA", "batch_year": "2023"},
                "use_hybrid": True,
            },
        )

    assert res.status_code == 200
    payload = res.json()
    assert payload["grounded"] is True
    assert payload["retrieval_mode"] == "hybrid_rrf_auto"
    assert payload["selected_k"] == 1
    assert "2023 Batch" in payload["answer"]
    assert len(payload["sources"]) == 1
    assert payload["sources"][0]["company_name"] == "KLA"


def test_chat_returns_unavailable_message_without_fabricating(rag_env: Settings) -> None:
    headers = _student_auth_header(rag_env)

    with patch("app.services.rag.generate_grounded_response") as mock_llm:
        res = client.post(
            "/api/chat",
            headers=headers,
            json={
                "query": "What did Google ask?",
                "filters": {"company_name": "NonExistentCorp"},
            },
        )

    mock_llm.assert_not_called()
    assert res.status_code == 200
    payload = res.json()
    assert payload["grounded"] is False
    assert payload["sources"] == []
    assert "could not find" in payload["answer"].lower()


def test_chat_stream_emits_sources_deltas_and_done(rag_env: Settings) -> None:
    headers = _student_auth_header(rag_env)

    def fake_stream(_sys: str, _prompt: str, _settings: Settings):
        yield "Visa asked "
        yield "ACID and SQL joins [2022_Visa_doc01.pdf]."

    with patch("app.services.rag.stream_grounded_response", side_effect=fake_stream):
        res = client.post(
            "/api/chat/stream",
            headers=headers,
            json={
                "query": "What did Visa ask?",
                "filters": {"company_name": "Visa"},
            },
        )

    assert res.status_code == 200
    body = res.text
    assert "event: sources" in body
    assert "event: delta" in body
    assert "event: done" in body
    assert "2022_Visa_doc01.pdf" in body


def test_dynamic_top_k_scales_with_query_breadth_and_cuts_weak_tail() -> None:
    strong_candidates = [
        RetrievedChunk(
            chunk=DocumentChunk(
                chunk_id=f"kla-{i}",
                text=f"KLA round details #{i}",
                company_name="KLA",
                batch_year="2023",
                interview_round="Technical Round 1",
                technical_domain="DSA",
                source_document=f"2023_KLA_doc{i:02d}.pdf",
                chunk_index=0,
            ),
            score=0.032 - (i * 0.0005),
            semantic_similarity=0.72,
            semantic_rank=i + 1,
            bm25_rank=i + 1,
            retrieval_sources=["semantic", "bm25"],
        )
        for i in range(12)
    ]
    # Add low-relevance tail chunks that should be dropped by the score-gap gate.
    strong_candidates.append(
        RetrievedChunk(
            chunk=DocumentChunk(
                chunk_id="noise-tail",
                text="Unrelated general text",
                company_name="Other",
                batch_year="2019",
                interview_round="General",
                technical_domain="General",
                source_document="2019_Other_doc01.pdf",
                chunk_index=0,
            ),
            score=0.004,
            semantic_similarity=0.14,
            semantic_rank=20,
            bm25_rank=None,
            retrieval_sources=["semantic"],
        )
    )

    broad_selected = select_dynamic_top_k(
        "What was the full interview process and frequently asked topics for KLA?",
        strong_candidates,
    )
    focused_selected = select_dynamic_top_k(
        "What dynamic programming problem did KLA ask?",
        strong_candidates,
        filters=ChatFilters(company_name="KLA", interview_round="Technical Round 1"),
    )

    assert len(broad_selected) == 12
    assert len(focused_selected) == 6
    assert all(item.chunk.chunk_id != "noise-tail" for item in broad_selected)


def test_dynamic_top_k_expands_with_company_diversity_for_aggregation_queries() -> None:
    candidates = [
        RetrievedChunk(
            chunk=DocumentChunk(
                chunk_id=f"comp-{i}",
                text=f"Company{i} required CGPA above 7.5 for shortlisting.",
                company_name=f"Company{i}",
                batch_year="2023",
                interview_round="General",
                technical_domain="Core CS",
                source_document=f"2023_Company{i}_doc01.pdf",
                chunk_index=0,
            ),
            score=0.032 - (i * 0.0002),
            semantic_similarity=0.68,
            semantic_rank=i + 1,
            bm25_rank=i + 1,
            retrieval_sources=["semantic", "bm25"],
        )
        for i in range(22)
    ]

    selected = select_dynamic_top_k(
        "Which companies have CGPA criteria above 7.5?",
        candidates,
    )
    assert len(selected) == 22
    assert len({item.chunk.company_name for item in selected}) == 22

