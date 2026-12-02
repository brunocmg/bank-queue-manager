from datetime import datetime, timedelta, timezone

import pytest

from bank_queue.core.models import Customer, PriorityLevel

START = datetime(2026, 10, 9, 10, 0, tzinfo=timezone.utc)


def customer(name: str, priority: PriorityLevel, minute: int = 0) -> Customer:
    return Customer(
        id=f"id-{name}",
        name=name,
        priority=priority,
        reason="test",
        arrived_at=START + timedelta(minutes=minute),
    )


class FakeRepository:
    """In-memory stand-in for PostgresRepository. fail=True simulates the database
    refusing the call (customer already called, or counter busy)."""

    def __init__(self, waiting=(), fail=False):
        self.waiting = list(waiting)
        self.calls = []
        self.fail = fail

    def list_waiting(self):
        return list(self.waiting)

    def call_customer(self, customer_id, counter):
        if self.fail:
            raise RuntimeError("Este cliente já foi chamado por outro guichê.")
        self.calls.append((customer_id, counter))
        self.waiting = [c for c in self.waiting if c.id != customer_id]


@pytest.fixture
def make_customer():
    return customer
