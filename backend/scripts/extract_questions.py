import argparse
from pathlib import Path

from app.core.config import Settings, get_settings
from app.db.chroma import load_chunks_from_jsonl
from app.db.postgres import get_session_factory, init_db
from app.models.questions import ExtractedQuestion
from app.services.question_bank import (
    extract_questions_from_chunks,
    extract_questions_with_llm,
    get_question_bank_stats,
    upsert_questions_to_db,
)

DEFAULT_CACHE_PATH = Path("data/processed/questions.jsonl")


def _save_questions_cache(questions: list[ExtractedQuestion], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        for q in questions:
            handle.write(q.model_dump_json() + "\n")


def _load_questions_cache(path: Path) -> list[ExtractedQuestion]:
    if not path.exists():
        return []
    items: list[ExtractedQuestion] = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            stripped = line.strip()
            if stripped:
                items.append(ExtractedQuestion.model_validate_json(stripped))
    return items


def main() -> None:
    settings = get_settings()
    parser = argparse.ArgumentParser(
        description="Extract, classify, deduplicate, and store interview questions in PostgreSQL."
    )
    parser.add_argument(
        "--chunks",
        type=Path,
        default=Path(settings.chunks_jsonl_path),
        help="Path to processed anonymized chunks.jsonl.",
    )
    parser.add_argument(
        "--cache",
        type=Path,
        default=DEFAULT_CACHE_PATH,
        help="Local gitignored JSONL cache for extracted questions.",
    )
    parser.add_argument(
        "--from-cache",
        action="store_true",
        help="Load extracted questions from --cache instead of re-running extraction.",
    )
    parser.add_argument(
        "--mode",
        choices=("auto", "llm", "heuristic"),
        default="auto",
        help="Use Gemini batch extraction (llm), regex (heuristic), or auto when GEMINI_API_KEY is set.",
    )
    parser.add_argument(
        "--replace",
        action="store_true",
        help="Replace existing question_bank rows instead of appending.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Extract and print summary without writing to database.",
    )
    args = parser.parse_args()

    if args.from_cache:
        questions = _load_questions_cache(args.cache)
        if not questions:
            print(f"No cached questions found at {args.cache.resolve()}.")
            return
        print(f"Loaded {len(questions)} cached question(s) from {args.cache.resolve()}.")
    else:
        chunks = load_chunks_from_jsonl(args.chunks)
        if not chunks:
            print(f"No chunks found at {args.chunks.resolve()}. Run scripts.ingest_docs first.")
            return

        has_gemini = bool(
            settings.gemini_api_key.strip()
            and not settings.gemini_api_key.strip().startswith("your-")
        )
        use_llm = args.mode == "llm" or (args.mode == "auto" and has_gemini)

        if use_llm:
            print(f"Extracting complete questions from {len(chunks)} chunks via Gemini...", flush=True)
            report = extract_questions_with_llm(chunks, settings)
        else:
            print(f"Extracting questions from {len(chunks)} chunks via heuristic parser...", flush=True)
            report = extract_questions_from_chunks(chunks)

        questions = report.questions
        _save_questions_cache(questions, args.cache)
        print(
            f"Extracted {report.raw_candidates} candidate(s) -> "
            f"{report.deduplicated_count} unique question(s) saved to {args.cache.resolve()}."
        )

    if args.dry_run:
        for q in questions[:8]:
            print(f"  [{q.company_name} | {q.batch_year} | {q.domain} | {q.difficulty}] {q.question_text}")
        return

    try:
        backend_label = init_db(settings)
        session_local = get_session_factory(settings)
        with session_local() as session:
            inserted, skipped = upsert_questions_to_db(
                session,
                questions,
                replace=args.replace,
            )
            stats = get_question_bank_stats(session, backend_label)
    except Exception as exc:
        print(f"Primary DB write failed ({exc}). Falling back to local SQLite cache...", flush=True)
        fallback_settings = Settings(
            **{**settings.model_dump(), "supabase_db_url": ""}
        )
        backend_label = init_db(fallback_settings)
        session_local = get_session_factory(fallback_settings)
        with session_local() as session:
            inserted, skipped = upsert_questions_to_db(
                session,
                questions,
                replace=args.replace,
            )
            stats = get_question_bank_stats(session, backend_label)
        print(
            "Note: Once on a network allowing port 5432, sync to Supabase in 2s with:\n"
            "  .\\.venv\\Scripts\\python.exe -m scripts.extract_questions --from-cache --replace"
        )

    print(
        f"Database ({stats.storage_backend}): inserted={inserted}, "
        f"skipped_existing={skipped}, total_stored={stats.total_questions}"
    )
    print(f"By batch: {stats.by_batch}")
    print(f"By difficulty: {stats.by_difficulty}")
    print(f"By domain: {stats.by_domain}")
    print(f"Top companies: {stats.top_companies}")


if __name__ == "__main__":
    main()
