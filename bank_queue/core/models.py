"""Domain types shared by every layer. No database or UI code here."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timezone
from enum import Enum, IntEnum
from uuid import uuid4


class PriorityLevel(IntEnum):
    """Legal priority level. IntEnum because the database stores it as an integer
    and the order matters (lower value = higher priority).

    SUPER        Law 13.466/2017: people aged 80 or older.
    PRIORITY     Laws 10.048/2000 and 12.764/2012: seniors 60-79, pregnant or nursing
                 women, people with infants, people with disabilities or obesity,
                 autistic people.
    CONVENTIONAL No legal priority.
    """

    SUPER = 0
    PRIORITY = 1
    CONVENTIONAL = 2


class CustomerStatus(str, Enum):
    """Matches the customer_status enum in db/schema.sql."""

    WAITING = "waiting"
    IN_SERVICE = "in_service"
    SERVED = "served"
    CANCELLED = "cancelled"


@dataclass(frozen=True)
class Customer:
    """A customer in the queue. Immutable: status changes happen in the database."""

    id: str
    name: str
    priority: PriorityLevel
    reason: str
    arrived_at: datetime
    status: CustomerStatus = CustomerStatus.WAITING
    ticket: int | None = None
    cpf: str | None = None
    birth_date: date | None = None

    @classmethod
    def create(
        cls,
        name: str,
        priority: PriorityLevel,
        reason: str,
        *,
        cpf: str | None = None,
        birth_date: date | None = None,
    ) -> Customer:
        """New waiting customer with a generated id and the current time."""
        return cls(
            id=str(uuid4()),
            name=name,
            priority=PriorityLevel(priority),
            reason=reason,
            arrived_at=datetime.now(timezone.utc),
            cpf=cpf,
            birth_date=birth_date,
        )


@dataclass(frozen=True)
class Service:
    """One call at a counter (guichê), from the call until it is finished."""

    customer_id: str
    customer_name: str
    counter: int
    called_at: datetime
    finished_at: datetime | None = None
    priority: PriorityLevel | None = None
    reason: str | None = None
    ticket: int | None = None
    customer_status: CustomerStatus | None = None
