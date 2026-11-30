import argparse
from pathlib import Path

from app.core.config import get_settings
from app.db.chroma import index_chunks_to_chroma, load_chunks_from_jsonl


def main() -> None:
    settings = get_settings()
    parser = argparse.ArgumentParser(
        description="Embed anonymized placement chunks locally with all-MiniLM-L6-v2 and store in ChromaDB."
    )
    parser.add_argument(
        "--chunks",
        type=Path,
        default=Path(settings.chunks_jsonl_path),
        help="Path to processed chunks.jsonl generated in Phase 3.",
    )
    parser.add_argument("--batch-size", type=int, default=64)
    args = parser.parse_args()

    chunks = load_chunks_from_jsonl(args.chunks)
    if not chunks:
        print(f"No chunks found at {args.chunks.resolve()}. Run scripts.ingest_docs first.")
        return

    print(
        f"Indexing {len(chunks)} chunks into ChromaDB ({settings.chroma_persist_dir}) "
        f"using {settings.embedding_model_name}..."
    )
    count = index_chunks_to_chroma(chunks, settings, batch_size=args.batch_size)
    print(f"Successfully indexed {count} chunks into collection '{settings.chroma_collection_name}'.")


if __name__ == "__main__":
    main()

