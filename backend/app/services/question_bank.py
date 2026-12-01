from collections import Counter
from dataclasses import dataclass, field
from difflib import SequenceMatcher
import hashlib
import re
from typing import Literal

from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.db.models import QuestionBankItem
from app.ingestion.metadata import classify_technical_domain
from app.models.ingestion import DocumentChunk
from app.models.questions import ExtractedQuestion, QuestionBankStats
from app.services.gemini import generate_structured_json

BULLET_PREFIX_PATTERN = re.compile(r"^(?:[●➢○•\-*▪‣➤]+|\d+[.)]|\([a-z0-9]+\))\s*")
WHITESPACE_PATTERN = re.compile(r"\s+")
URL_ONLY_PATTERN = re.compile(r"^https?://\S+$", re.IGNORECASE)
REDACTED_MARKER_PATTERN = re.compile(r"\[REDACTED_(?:NAME|ROLL|EMAIL|PHONE|PROFILE_URL)\]")

ALLOWED_DOMAINS = (
    "DSA",
    "DBMS",
    "OS",
    "CN",
    "OOP",
    "System Design",
    "ML/AI",
    "Finance/Banking",
    "Web Development",
    "Aptitude/HR",
    "Core CS",
    "General",
)

PROMPT_START_PATTERN = re.compile(
    r"^(?:explain|implement|write\s+(?:a|an|the)?|design|find|calculate|solve|"
    r"what\s+(?:is|are|was|were|will|would|happens)|how\s+(?:does|do|can|would|to)|"
    r"why\s+(?:is|are|do|does|use)|difference\s+between|differentiate|compare|"
    r"tell\s+me\s+about|walk\s+me\s+through|given\s+(?:an?|the)|"
    r"check\s+(?:whether|if)|detect|reverse|sort|merge|optimize|print|count|"
    r"list\s+(?:the|all)|define|describe|derive|prove|perform)\b",
    re.IGNORECASE,
)

META_NOISE_PATTERN = re.compile(
    r"\b(?:shortlisted|students\s+were|duration\s*:|no\.?\s*of\s+questions|"
    r"platform\s*:|stipend|ctc|lpa|package|per\s+month|minutes\s+were\s+given|"
    r"my\s+question\s+was|interview\s+experience|questions\s+based\s+on|"
    r"refer\s+leetcode|refer\s+investopedia|negative\s+marking|part\s+[ab]\s*:|"
    r"confidential|need-to-know)\b",
    re.IGNORECASE,
)

HARD_DIFFICULTY_KEYWORDS = (
    "dynamic programming",
    "dp",
    "backtracking",
    "graph",
    "bfs",
    "dfs",
    "trie",
    "segment tree",
    "b+ tree",
    "system design",
    "sharding",
    "distributed",
    "load balancer",
    "rate limiter",
    "concurrency",
    "deadlock avoidance",
    "virtual memory",
    "paging",
    "red-black",
    "lru cache",
    "n-queens",
    "knapsack",
    "shortest path",
    "dijkstra",
)

EASY_DIFFICULTY_KEYWORDS = (
    "tell me about yourself",
    "introduce yourself",
    "strength",
    "weakness",
    "why this company",
    "palindrome",
    "reverse a",
    "factorial",
    "fibonacci",
    "swap two",
    "what is ",
    "define ",
    "difference between ",
    "full form",
    "hobbies",
)

LLM_EXTRACTION_SYSTEM_INSTRUCTION = """You extract clean, COMPLETE interview questions from anonymized campus placement records.

RULES:
1. Extract genuine interview, coding, cybersecurity, ML, DBMS, or aptitude questions/topics actually asked in the provided <chunk> blocks.
2. Convert topic-style interview bullets (e.g. "Nmap scan types like SYN vs TCP connect scan" or "DNS resolution process and caching") into clear, complete interview questions (e.g. "Explain different Nmap scan types such as SYN scan vs. TCP connect scan.").
3. Each extracted question MUST be COMPLETE and SELF-CONTAINED (combine multi-sentence problem statements into one full question).
4. Skip incomplete fragments without context, bare URLs without problem descriptions, logistics/cutoff notes, redacted markers, and document headers/footers (e.g. "Confidential").
5. Never include student names or roll numbers.
6. Tag `chunk_index` with the exact integer index of the <chunk> it came from.
7. Tag `domain` accurately from: DSA, DBMS, OS, CN, OOP, System Design, ML/AI, Finance/Banking, Web Development, Aptitude/HR, Core CS, General. (Never tag coding/string/array/DP problems as CN.)
8. Tag `difficulty` from: Easy, Medium, Hard."""


class _LLMQuestionItem(BaseModel):
    chunk_index: int
    question_text: str
    domain: str
    difficulty: str


DOMAIN_SYNONYMS: dict[str, str] = {
    "cybersecurity": "CN",
    "cyber security": "CN",
    "security": "CN",
    "networking": "CN",
    "computer networks": "CN",
    "data structures": "DSA",
    "algorithms": "DSA",
    "sql": "DBMS",
    "database": "DBMS",
    "operating systems": "OS",
    "machine learning": "ML/AI",
    "ai": "ML/AI",
    "hr": "Aptitude/HR",
    "aptitude": "Aptitude/HR",
    "finance": "Finance/Banking",
    "banking": "Finance/Banking",
}


def _normalize_llm_domain(raw_domain: str) -> str:
    cleaned = raw_domain.strip()
    if cleaned in ALLOWED_DOMAINS:
        return cleaned
    return DOMAIN_SYNONYMS.get(cleaned.lower(), "Core CS")


def _normalize_llm_difficulty(raw_diff: str) -> str:
    cleaned = raw_diff.strip().title()
    return cleaned if cleaned in ("Easy", "Medium", "Hard") else "Medium"


class _LLMQuestionBatch(BaseModel):
    questions: list[_LLMQuestionItem]


@dataclass
class ExtractionReport:
    """Audit summary for question extraction and deduplication."""

    raw_candidates: int = 0
    deduplicated_count: int = 0
    inserted_count: int = 0
    skipped_existing_count: int = 0
    questions: list[ExtractedQuestion] = field(default_factory=list)


def normalize_question_key(text: str) -> str:
    """Normalize punctuation and casing for reliable deduplication."""
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


def compute_question_hash(company_name: str, question_text: str) -> str:
    """Deterministic SHA-256 key scoped by company + normalized question text."""
    key = f"{company_name.strip().lower()}::{normalize_question_key(question_text)}"
    return hashlib.sha256(key.encode("utf-8")).hexdigest()


def classify_difficulty(question_text: str, interview_round: str) -> str:
    """Tag question difficulty as Easy, Medium, or Hard using domain signals."""
    lowered = question_text.lower()
    if any(kw in lowered for kw in HARD_DIFFICULTY_KEYWORDS):
        return "Hard"
    if interview_round == "HR Round" or any(
        kw in lowered for kw in EASY_DIFFICULTY_KEYWORDS
    ):
        return "Easy"
    if interview_round in ("Technical Round 2", "Technical Round 3"):
        return "Medium"
    return "Medium"


def _clean_candidate_line(line: str) -> str:
    cleaned = BULLET_PREFIX_PATTERN.sub("", line.strip())
    cleaned = WHITESPACE_PATTERN.sub(" ", cleaned).strip(" -:\t")
    cleaned = re.sub(
        r"^(?:q(?:uestion)?\s*\d*\s*[:\-]|problem\s*\d*\s*[:\-])\s*",
        "",
        cleaned,
        flags=re.IGNORECASE,
    )
    return cleaned.strip()


def _is_valid_question_candidate(text: str) -> bool:
    if len(text) < 18 or len(text) > 650:
        return False
    if URL_ONLY_PATTERN.match(text) or REDACTED_MARKER_PATTERN.search(text):
        return False
    if META_NOISE_PATTERN.search(text) and not text.endswith("?"):
        return False
    if text.endswith("?"):
        return len(text.split()) >= 4
    return bool(PROMPT_START_PATTERN.match(text))


def _merge_wrapped_lines(text: str) -> list[str]:
    """Rejoin PDF-wrapped and multi-sentence numbered items before extraction."""
    merged: list[str] = []
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue

        starts_new_item = bool(
            BULLET_PREFIX_PATTERN.match(line)
            or line.endswith(":")
        )
        if not merged or starts_new_item or merged[-1].endswith(":"):
            merged.append(line)
        else:
            merged[-1] = f"{merged[-1]} {line}"
    return merged


def _deduplicate_and_build(
    candidates: list[tuple[DocumentChunk, str, str, str]],
) -> ExtractionReport:
    accepted: list[ExtractedQuestion] = []
    seen_hashes: set[str] = set()
    seen_by_company: dict[str, list[str]] = {}

    for chunk, q_text, domain, difficulty in candidates:
        cleaned_q = WHITESPACE_PATTERN.sub(" ", q_text).strip()
        if len(cleaned_q) < 18 or REDACTED_MARKER_PATTERN.search(cleaned_q):
            continue
        if URL_ONLY_PATTERN.match(cleaned_q):
            continue

        q_hash = compute_question_hash(chunk.company_name, cleaned_q)
        if q_hash in seen_hashes:
            continue

        norm_candidate = normalize_question_key(cleaned_q)
        existing_company_qs = seen_by_company.setdefault(chunk.company_name, [])
        if any(
            SequenceMatcher(None, norm_candidate, prev).ratio() >= 0.88
            for prev in existing_company_qs
        ):
            continue

        seen_hashes.add(q_hash)
        existing_company_qs.append(norm_candidate)

        source_ref = (
            f"{chunk.company_name} • {chunk.batch_year} Batch • "
            f"{chunk.interview_round}"
        )
        accepted.append(
            ExtractedQuestion(
                question_hash=q_hash,
                question_text=cleaned_q,
                company_name=chunk.company_name,
                batch_year=chunk.batch_year,
                domain=domain if domain in ALLOWED_DOMAINS else "Core CS",
                difficulty=difficulty,
                interview_round=chunk.interview_round,
                source_reference=source_ref[:200],
            )
        )

    return ExtractionReport(
        raw_candidates=len(candidates),
        deduplicated_count=len(accepted),
        questions=accepted,
    )


def extract_questions_from_chunks(chunks: list[DocumentChunk]) -> ExtractionReport:
    """Extract, classify, tag, and deduplicate interview questions heuristically."""
    candidates: list[tuple[DocumentChunk, str, str, str]] = []

    for chunk in chunks:
        for raw_line in _merge_wrapped_lines(chunk.text):
            candidate = _clean_candidate_line(raw_line)
            if not _is_valid_question_candidate(candidate):
                continue

            domain = classify_technical_domain(candidate)
            if domain == "General" and chunk.technical_domain != "General":
                domain = chunk.technical_domain

            difficulty = classify_difficulty(candidate, chunk.interview_round)
            candidates.append((chunk, candidate, domain, difficulty))

    return _deduplicate_and_build(candidates)


def extract_questions_with_llm(
    chunks: list[DocumentChunk],
    settings: Settings,
    batch_size: int = 10,
) -> ExtractionReport:
    """Use Gemini structured JSON in company-grouped batches to extract complete questions."""
    candidates: list[tuple[DocumentChunk, str, str, str]] = []

    by_company: dict[str, list[DocumentChunk]] = {}
    for chunk in chunks:
        by_company.setdefault(chunk.company_name, []).append(chunk)

    for company_chunks in by_company.values():
        for start in range(0, len(company_chunks), batch_size):
            batch = company_chunks[start : start + batch_size]
            blocks = [
                f'<chunk index="{idx}" company="{c.company_name}" batch="{c.batch_year}" round="{c.interview_round}">\n'
                f"{c.text}\n</chunk>"
                for idx, c in enumerate(batch)
            ]
            prompt = (
                "Extract all complete, self-contained interview questions from these placement chunks.\n\n"
                + "\n\n".join(blocks)
            )

            try:
                result = generate_structured_json(
                    system_instruction=LLM_EXTRACTION_SYSTEM_INSTRUCTION,
                    prompt=prompt,
                    response_schema=_LLMQuestionBatch,
                    settings=settings,
                )
                for item in result.questions:
                    if 0 <= item.chunk_index < len(batch):
                        candidates.append(
                            (
                                batch[item.chunk_index],
                                item.question_text,
                                _normalize_llm_domain(item.domain),
                                _normalize_llm_difficulty(item.difficulty),
                            )
                        )
            except Exception:
                # Per-chunk heuristic fallback preserves each chunk's true company metadata.
                for single_chunk in batch:
                    fallback = extract_questions_from_chunks([single_chunk])
                    for q in fallback.questions:
                        candidates.append(
                            (single_chunk, q.question_text, q.domain, q.difficulty)
                        )

    return _deduplicate_and_build(candidates)


def upsert_questions_to_db(
    session: Session,
    questions: list[ExtractedQuestion],
    replace: bool = False,
) -> tuple[int, int]:
    """Insert deduplicated questions into PostgreSQL/SQLite (optionally replacing existing)."""
    if replace:
        session.execute(delete(QuestionBankItem))
        session.commit()

    if not questions:
        return 0, 0

    existing_hashes = set(
        session.scalars(select(QuestionBankItem.question_hash)).all()
    )
    inserted = 0
    skipped = 0

    for item in questions:
        if item.question_hash in existing_hashes:
            skipped += 1
            continue
        existing_hashes.add(item.question_hash)
        session.add(
            QuestionBankItem(
                question_hash=item.question_hash,
                question_text=item.question_text,
                company_name=item.company_name,
                batch_year=item.batch_year,
                domain=item.domain,
                difficulty=item.difficulty,
                interview_round=item.interview_round,
                source_reference=item.source_reference,
            )
        )
        inserted += 1

    session.commit()
    return inserted, skipped


def query_question_bank(
    session: Session,
    company_name: str | None = None,
    domain: str | None = None,
    difficulty: str | None = None,
    batch_year: str | None = None,
    limit: int = 50,
) -> list[ExtractedQuestion]:
    """Fetch filtered questions from the Question Bank table."""
    stmt = select(QuestionBankItem)
    if company_name:
        stmt = stmt.where(QuestionBankItem.company_name == company_name)
    if domain:
        stmt = stmt.where(QuestionBankItem.domain == domain)
    if difficulty:
        stmt = stmt.where(QuestionBankItem.difficulty == difficulty)
    if batch_year:
        stmt = stmt.where(QuestionBankItem.batch_year == batch_year)

    stmt = stmt.order_by(QuestionBankItem.id.asc()).limit(limit)
    rows = session.scalars(stmt).all()
    return [ExtractedQuestion.model_validate(row) for row in rows]


def get_question_bank_stats(
    session: Session,
    storage_backend: str,
) -> QuestionBankStats:
    """Compute distribution metrics for the stored Question Bank."""
    rows = session.scalars(select(QuestionBankItem)).all()
    by_batch = Counter(r.batch_year for r in rows)
    by_domain = Counter(r.domain for r in rows)
    by_difficulty = Counter(r.difficulty for r in rows)
    by_company = Counter(r.company_name for r in rows)

    return QuestionBankStats(
        total_questions=len(rows),
        storage_backend=storage_backend,
        by_batch=dict(sorted(by_batch.items())),
        by_domain=dict(sorted(by_domain.items(), key=lambda x: x[1], reverse=True)),
        by_difficulty=dict(sorted(by_difficulty.items())),
        top_companies=dict(by_company.most_common(12)),
    )
