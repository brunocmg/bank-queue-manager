"""Factory of fake customers for demos and load tests.

Category weights follow the project specification: 15% aged 80+, 35% standard
priority, 50% conventional. Reasons stay in Portuguese because they are shown
to the bank staff and quote Brazilian law.
"""
from __future__ import annotations

import random
from dataclasses import replace
from datetime import datetime, timedelta, timezone

from faker import Faker

from bank_queue.core.models import Customer, PriorityLevel

WEIGHTS = {
    PriorityLevel.SUPER: 0.15,
    PriorityLevel.PRIORITY: 0.35,
    PriorityLevel.CONVENTIONAL: 0.50,
}

SUPER_REASON = ("Idoso 80+ anos (Lei 13.466/2017)", 80, 105)
PRIORITY_REASONS = [
    ("Idoso 60-79 anos (Lei 10.048/2000)", 60, 79),
    ("Gestante (Lei 10.048/2000)", 18, 45),
    ("Lactante (Lei 10.048/2000)", 18, 45),
    ("Pessoa com criança de colo (Lei 10.048/2000)", 18, 50),
    ("Pessoa com deficiência - PCD (Lei 10.048/2000)", 18, 70),
    ("Pessoa com obesidade (Lei 10.048/2000)", 18, 70),
    ("Pessoa com Transtorno do Espectro Autista - TEA (Lei 12.764/2012)", 18, 70),
]
CONVENTIONAL_REASON = ("Atendimento Convencional", 18, 59)


class CustomerFactory:
    """Creates Customer objects with realistic Brazilian names, CPFs and ages."""

    def __init__(self, seed: int | None = None):
        self._random = random.Random(seed)
        self._faker = Faker("pt_BR")
        if seed is not None:
            self._faker.seed_instance(seed)

    def create(self, priority: PriorityLevel | None = None) -> Customer:
        if priority is None:
            levels = list(WEIGHTS)
            priority = self._random.choices(levels, weights=[WEIGHTS[x] for x in levels])[0]

        if priority == PriorityLevel.SUPER:
            reason, min_age, max_age = SUPER_REASON
        elif priority == PriorityLevel.PRIORITY:
            reason, min_age, max_age = self._random.choice(PRIORITY_REASONS)
        else:
            reason, min_age, max_age = CONVENTIONAL_REASON

        return Customer.create(
            name=self._faker.name(),
            priority=priority,
            reason=reason,
            cpf=self._faker.cpf(),
            birth_date=self._faker.date_of_birth(minimum_age=min_age, maximum_age=max_age),
        )

    def create_many(self, amount: int, spread_minutes: float = 0) -> list[Customer]:
        """Create `amount` customers. With spread_minutes > 0 their arrival times are
        spaced out over the last `spread_minutes`, oldest first, like a real morning queue."""
        customers = [self.create() for _ in range(amount)]
        if spread_minutes <= 0 or amount < 2:
            return customers
        now = datetime.now(timezone.utc)
        step = timedelta(minutes=spread_minutes) / (amount - 1)
        start = now - timedelta(minutes=spread_minutes)
        return [replace(c, arrived_at=start + step * i) for i, c in enumerate(customers)]
