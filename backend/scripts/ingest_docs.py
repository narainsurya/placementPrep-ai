import argparse
from pathlib import Path

from app.ingestion.pipeline import ingest_directory, inspect_directory


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Inspect, anonymize, and chunk PSG Tech placement documents (2019–2023)."
    )
    parser.add_argument(
        "--input",
        type=Path,
        default=Path("data/raw"),
        help="Directory containing raw PDF/DOCX placement records.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("data/processed/chunks.jsonl"),
        help="Output JSONL path for anonymized, metadata-tagged chunks.",
    )
    parser.add_argument(
        "--inspect",
        action="store_true",
        help="Inspect file formats and character counts without writing output.",
    )
    parser.add_argument("--chunk-size", type=int, default=900)
    parser.add_argument("--chunk-overlap", type=int, default=150)

    args = parser.parse_args()

    if args.inspect:
        reports = inspect_directory(args.input)
        if not reports:
            print(f"No supported documents found in {args.input.resolve()}")
            return
        print(f"Found {len(reports)} document(s) in {args.input.resolve()}:")
        for item in reports:
            print(
                f"  - {item['file']} ({item['type']}, pages={item['pages']}, chars={item['chars']})"
            )
        return

    summary = ingest_directory(
        input_dir=args.input,
        output_path=args.output,
        chunk_size=args.chunk_size,
        chunk_overlap=args.chunk_overlap,
    )
    print(
        f"Processed {summary.files_processed} file(s) "
        f"(skipped empty={summary.files_skipped_empty}, "
        f"duplicates={summary.files_skipped_duplicate}) -> {summary.total_chunks} chunks."
    )
    print(f"Batches: {summary.batches_found}")
    print(f"Companies ({len(summary.companies_found)}): {summary.companies_found}")
    print(f"PII redactions: {summary.redaction_totals}")
    print(f"Saved JSONL: {args.output.resolve()}")


if __name__ == "__main__":
    main()
