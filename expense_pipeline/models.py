"""Data structures. `Extraction` is also the JSON schema the model must return."""
from dataclasses import dataclass
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class Category(str, Enum):
    MEAL = "meal"
    TRANSPORT = "transport"
    ACCOMMODATION = "accommodation"
    EQUIPMENT = "equipment"
    SOFTWARE = "software"
    SERVICES = "services"
    OTHER = "other"


class TransportMode(str, Enum):
    PUBLIC = "public"
    TAXI = "taxi"
    OTHER = "other"
    NONE = "none"


class LineItem(BaseModel):
    description: str
    amount: float = Field(description="Line total, negative on a credit note")
    category: Category
    transport_mode: TransportMode
    is_alcohol: bool
    is_personal: bool


class Extraction(BaseModel):
    vendor: str
    vendor_tax_id: Optional[str]
    document_number: Optional[str]
    document_date: Optional[str] = Field(description="YYYY-MM-DD")
    document_time: Optional[str] = Field(description="HH:MM, 24-hour")
    currency: str = Field(description="ISO 4217 code")
    total: float
    is_credit_note: bool
    line_items: list[LineItem]
    nights: Optional[int] = Field(description="Total hotel nights, null if not a stay")
    has_clear_business_purpose: bool
    client_name: Optional[str] = Field(description="Client named for a meal, else null")
    description_matches_document: bool


@dataclass
class Claim:
    id: str
    employee: str
    submitted_date: str
    amount_eur: float
    description: str
    document: str


@dataclass
class Result:
    id: str
    category: str
    amount_eur: float
    decision: str
    reasoning: str
