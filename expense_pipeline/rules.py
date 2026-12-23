"""The expense policy as deterministic code."""
from collections import defaultdict
from datetime import date

from .models import Category, Claim, Extraction, Result, TransportMode

MEAL_LIMIT = 30.0
CLIENT_MEAL_LIMIT = 80.0
NIGHT_LIMIT = 120.0
PURCHASE_LIMIT = 200.0
PURCHASES = {Category.EQUIPMENT, Category.SOFTWARE, Category.SERVICES}
TOLERANCE = 0.005

APPROVED, REJECTED, MANUAL_REVIEW = "APPROVED", "REJECTED", "MANUAL_REVIEW"


def main_category(ex: Extraction) -> Category:
    totals = defaultdict(float)
    for item in ex.line_items:
        totals[item.category] += abs(item.amount)
    return max(totals, key=totals.get) if totals else Category.OTHER


def _normalise(text: str | None) -> str:
    return "".join(ch for ch in (text or "").casefold() if ch.isalnum())


def find_duplicates(extractions: dict[str, Extraction]) -> dict[str, list[str]]:
    """Map claim id to the other claim ids that submit the same document.

    Compares document contents, so a renamed or re-exported file is still caught.
    """
    groups = defaultdict(list)
    for claim_id, ex in extractions.items():
        number = _normalise(ex.document_number)
        if not number:
            continue
        vendor = _normalise(ex.vendor_tax_id) or _normalise(ex.vendor)
        groups[(vendor, number, round(ex.total, 2))].append(claim_id)
    return {cid: [other for other in ids if other != cid]
            for ids in groups.values() if len(ids) > 1 for cid in ids}


def _unusual_time(ex: Extraction) -> str | None:
    signs = []
    try:
        day = date.fromisoformat(ex.document_date or "")
        if day.weekday() >= 5:
            signs.append(day.strftime("%A"))
    except ValueError:
        pass
    hour = (ex.document_time or "").split(":")[0]
    if hour.isdigit() and (int(hour) >= 22 or int(hour) < 6):
        signs.append(f"at {ex.document_time}")
    return " ".join(signs) or None


def decide(claim: Claim, ex: Extraction, duplicate_of: list[str] | None = None) -> Result:
    integrity: list[str] = []  # the document or claim cannot be taken at face value
    rejections: list[str] = []  # a policy rule is clearly broken
    reviews: list[str] = []  # a person has to judge

    category = main_category(ex)
    currency = ex.currency.upper()
    items_total = sum(item.amount for item in ex.line_items)

    if duplicate_of:
        integrity.append(f"the same document is also submitted in claim {', '.join(duplicate_of)}")
    if ex.is_credit_note or ex.total < 0:
        integrity.append(f"this is a credit note of {ex.total:.2f} {currency}")
    if currency != "EUR":
        integrity.append(f"the document is in {currency} and no exchange rate is configured")
    elif abs(ex.total - claim.amount_eur) > TOLERANCE:
        integrity.append(f"the claimed {claim.amount_eur:.2f} EUR differs from the document "
                         f"total of {ex.total:.2f} EUR")
    if not ex.line_items or abs(items_total - ex.total) > 0.02:
        integrity.append("the line items do not add up to the document total")

    spend = [item for item in ex.line_items if item.amount > 0]
    excluded = [item for item in spend if item.is_alcohol or item.is_personal]
    allowed = [item for item in spend if item not in excluded]

    if excluded:
        reasons = []
        if any(item.is_alcohol for item in excluded):
            reasons.append("alcohol")
        if any(item.is_personal for item in excluded):
            reasons.append("personal items")
        what = " and ".join(reasons)
        if not allowed:
            rejections.append(f"the document contains only {what}, which is not reimbursed")
        else:
            reviews.append(f"the document includes {what}; at most "
                           f"{sum(i.amount for i in allowed):.2f} EUR is eligible")

    public_only = bool(spend) and all(i.transport_mode == TransportMode.PUBLIC for i in spend)
    if not public_only:
        if not ex.has_clear_business_purpose:
            rejections.append("the claim has no clear business purpose")
        elif not ex.description_matches_document:
            reviews.append("the claim description does not match what was bought")

    meals = sum(i.amount for i in allowed if i.category == Category.MEAL)
    client = (ex.client_name or "").strip()
    limit = CLIENT_MEAL_LIMIT if client else MEAL_LIMIT
    if meals > limit + TOLERANCE:
        kind = f"meal with client {client}" if client else "meal without a named client"
        rejections.append(f"{meals:.2f} EUR is over the {limit:.0f} EUR limit for a {kind}")

    lodging = sum(i.amount for i in allowed if i.category == Category.ACCOMMODATION)
    if lodging:
        if not ex.nights or ex.nights < 1:
            reviews.append("the number of hotel nights could not be read")
        elif lodging / ex.nights > NIGHT_LIMIT + TOLERANCE:
            rejections.append(f"{lodging / ex.nights:.2f} EUR per night is over the "
                              f"{NIGHT_LIMIT:.0f} EUR limit")

    purchases = sum(i.amount for i in allowed if i.category in PURCHASES)
    if purchases > PURCHASE_LIMIT + TOLERANCE:
        reviews.append(f"{purchases:.2f} EUR for equipment, software or services is over "
                       f"{PURCHASE_LIMIT:.0f} EUR")

    if any(i.transport_mode == TransportMode.TAXI for i in allowed):
        unusual = _unusual_time(ex)
        if unusual:
            reviews.append(f"the taxi ride was on {unusual}, so confirm it was for business")

    if integrity or (reviews and not rejections):
        decision = MANUAL_REVIEW
        reasoning = f"Reviewer should check: {'; '.join(integrity + reviews)}."
        if rejections:
            reasoning += f" Also note that {'; '.join(rejections)}."
    elif rejections:
        decision = REJECTED
        reasoning = f"Rejected because {'; '.join(rejections)}."
    else:
        decision = APPROVED
        reasoning = (f"Approved: {category.value} expense of {ex.total:.2f} EUR from "
                     f"{ex.vendor} is within policy and matches the claim.")

    amount = ex.total if currency == "EUR" else claim.amount_eur
    return Result(claim.id, category.value, round(amount, 2), decision, reasoning)
