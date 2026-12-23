"""Command-line entry point."""
import argparse
import logging
import os
import sys
from collections import Counter
from pathlib import Path

from dotenv import load_dotenv

from expense_pipeline.extractor import FatalAPIError, GeminiExtractor
from expense_pipeline.pipeline import load_claims, run, save_results


def main() -> int:
    parser = argparse.ArgumentParser(description="AI expense processing pipeline")
    parser.add_argument("--claims", type=Path, default=Path("data/claims.csv"))
    parser.add_argument("--documents", type=Path, default=Path("data/documents"))
    parser.add_argument("--policy", type=Path, default=Path("policy.md"))
    parser.add_argument("--output", type=Path, default=Path("results.csv"))
    args = parser.parse_args()

    load_dotenv()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    logging.getLogger("httpx2").setLevel(logging.WARNING)

    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        print("GEMINI_API_KEY is not set. Copy .env.example to .env and add your key.",
              file=sys.stderr)
        return 2

    extractor = GeminiExtractor(
        api_key=api_key,
        model=os.getenv("GEMINI_MODEL", "gemini-flash-lite-latest"),
        policy=args.policy.read_text(encoding="utf-8"),
        requests_per_minute=int(os.getenv("REQUESTS_PER_MINUTE", "10")),
    )
    try:
        results, failed = run(load_claims(args.claims), args.documents, extractor)
    except FatalAPIError as exc:
        print(exc, file=sys.stderr)
        return 2

    save_results(results, args.output)
    print(f"\nSaved {len(results)} results to {args.output}: "
          f"{dict(Counter(r.decision for r in results))}")
    if failed:
        print(f"{failed} claim(s) could not be processed. Run again to retry only those.",
              file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
