from typing import Literal, TypedDict

Role = Literal["CLIENT", "COMPANY"]
BookingKind = Literal["INDIVIDUAL", "PAREJA", "FAMILIAR", "ESCOLAR"]
BookingStatus = Literal["CONFIRMED", "CANCELLED", "COMPLETED"]
LedgerType = Literal["SALE", "CANCELLATION", "EXPENSE"]


class UserRecord(TypedDict, total=False):
    id: str
    name: str
    email: str
    role: Role
    country: str
    country_code: str | None
    department: str
    region: str | None
    region_code: str | None
    county: str | None
    county_code: str | None
    city: str
    zone: str | None
    address: str | None
    document_type: str | None
    document_number: str | None
    bio: str
    avatar: str | None
    show_activity: bool
    owner_name: str | None
    tax_id: str | None
    currency: str


class EventRecord(TypedDict, total=False):
    id: str
    company_id: str
    title: str
    category: str
    date: object
    city: str
    country: str | None
    country_code: str | None
    department: str | None
    region: str | None
    region_code: str | None
    county: str | None
    zone: str | None
    price: float
    currency: str
    capacity: int
    description: str
    image: str | None
    reserved: int
    status: str
    created_at: str


class BookingRecord(TypedDict, total=False):
    id: str
    ticket_code: str
    event_id: str
    company_id: str
    customer_id: str
    quantity: int
    kind: BookingKind
    status: BookingStatus
    discount_percent: int
    base_total: float
    discount_amount: float
    total: float
    created_at: str
    attended_at: str


class LedgerEntry(TypedDict, total=False):
    id: str
    event_id: str
    booking_id: str
    type: LedgerType
    description: str
    amount: float
    currency: str
    status: str
    created_at: str
    exchange_snapshot: dict | None


class ReviewRecord(TypedDict, total=False):
    id: str
    event_id: str
    customer_id: str
    stars: int
    comment: str
    created_at: str


class FavoriteRecord(TypedDict, total=False):
    id: str
    customer_id: str
    event_id: str
    created_at: str
