"""Load claims, extract facts for every document, then apply the policy."""
import csv
import logging
from pathlib import Path

from .extractor import FatalAPIError
from .models import Claim, Result
from .rules import MANUAL_REVIEW, decide, find_duplicates

log = logging.getLogger(__name__)


def load_claims(path: Path) -> list[Claim]:
    with path.open(newline="", encoding="utf-8-sig") as f:
        return [Claim(row["id"], row["employee"], row["submitted_date"],
                      float(row["amount_eur"]), row["description"].strip(), row["document"].strip())
                for row in csv.DictReader(f)]


def run(claims: list[Claim], documents: Path, extractor) -> tuple[list[Result], int]:
    """Return one result per claim and the number of claims that could not be processed."""
    extractions, failures = {}, {}
    for index, claim in enumerate(claims, 1):
        log.info("[%d/%d] %s", index, len(claims), claim.document)
        try:
            extractions[claim.id] = extractor.extract(claim, documents / claim.document)
        except FatalAPIError:
            raise
        except Exception as exc:  # one bad document must not stop the run
            log.error("Claim %s failed: %s", claim.id, exc)
            failures[claim.id] = type(exc).__name__

    # Duplicates can only be found once all documents are read.
    duplicates = find_duplicates(extractions)
    results = []
    for claim in claims:
        if claim.id in failures:
            results.append(Result(
                claim.id, "other", round(claim.amount_eur, 2), MANUAL_REVIEW,
                f"Reviewer should check the whole claim by hand: {claim.document} could not be "
                f"processed automatically ({failures[claim.id]})."))
        else:
            results.append(decide(claim, extractions[claim.id], duplicates.get(claim.id)))
    return results, len(failures)


def save_results(results: list[Result], path: Path) -> None:
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["id", "category", "amount_eur", "decision", "reasoning"])
        for r in results:
            writer.writerow([r.id, r.category, f"{r.amount_eur:.2f}", r.decision, r.reasoning])
