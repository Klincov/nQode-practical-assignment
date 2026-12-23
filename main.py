import csv
import logging
import os
import sys
from pathlib import Path

from dotenv import load_dotenv

from expense_pipeline.extractor import GeminiExtractor
from expense_pipeline.models import Claim

load_dotenv()
logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

document = sys.argv[1] if len(sys.argv) > 1 else "document_761.pdf"

with open("data/claims.csv", newline="", encoding="utf-8-sig") as f:
    row = next(r for r in csv.DictReader(f) if r["document"] == document)
row["amount_eur"] = float(row["amount_eur"])
claim = Claim(**row)

extractor = GeminiExtractor(
    api_key=os.environ["GEMINI_API_KEY"],
    model=os.getenv("GEMINI_MODEL", "gemini-flash-lite-latest"),
    policy=Path("policy.md").read_text(encoding="utf-8"),
)
result = extractor.extract(claim, Path("data/documents") / document)
print(result.model_dump_json(indent=2))