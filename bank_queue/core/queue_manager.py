"""QueueManager: three in-memory deques plus the state of the 2:1 cycle."""
from __future__ import annotations

from collections import deque
from collections.abc import Iterable
from typing import Protocol

from bank_queue.core.models import Customer, PriorityLevel
from bank_queue.core.scheduler import CONVENTIONAL_STEP, DEFAULT_LIMITS, schedule_next


class QueueRepository(Protocol):
    """What the manager needs from persistence. Implemented by
    bank_queue.infra.repository.PostgresRepository and by fakes in the tests."""

    def list_waiting(self) -> list[Customer]: ...

    def call_customer(self, customer_id: str, counter: int) -> object: ...


class CycleRepository(QueueRepository, Protocol):
    """A repository that also stores the 2:1 cycle position (persists_cycle = True).
    The manager then reads the position on every sync and saves it with every call,
    so the cycle survives restarts and is shared by every server."""

    persists_cycle: bool

    def cycle_position(self) -> tuple[int, int]: ...

    def call_customer(
        self, customer_id: str, counter: int,
        cycle_before: tuple[int, int] | None = None, cycle_after: tuple[int, int] | None = None,
    ) -> object: ...


class QueueManager:
    """Holds one FIFO deque per priority level and decides who is called next.

    The queues are a cache of the database: sync() reloads them, and call_next()
    asks the repository to record the call. If the repository rejects it (the
    customer was already called, or the counter is busy), the customer goes back
    to the front of its queue and the cycle counters are restored.
    """

    def __init__(self, repository: QueueRepository | None = None):
        self._queues: dict[PriorityLevel, deque[Customer]] = {
            level: deque() for level in PriorityLevel
        }
        self._step = 0
        self._count = 0
        self._limits = DEFAULT_LIMITS
        self._repository = repository

    # ------------------------------------------------------------------ loading
    def load(self, customers: Iterable[Customer], keep_cycle: bool = False) -> None:
        """Replace the queues with the given waiting customers (assumed in arrival order).

        keep_cycle=True keeps the 2:1 position, so periodic refreshes of the panel
        do not restart the cycle."""
        new_queues = {level: deque() for level in PriorityLevel}
        for customer in customers:
            new_queues[PriorityLevel(customer.priority)].append(customer)
        self._queues = new_queues
        if not keep_cycle:
            self._step, self._count = 0, 0

    def sync(self, keep_cycle: bool = False) -> None:
        """Reload the waiting customers from the repository.

        If the repository stores the cycle (persists_cycle), the position always comes
        from it and keep_cycle has no effect; otherwise keep_cycle decides whether the
        in-memory position is kept or restarted."""
        if self._repository is None:
            raise RuntimeError("QueueManager has no repository to sync from.")
        self.load(self._repository.list_waiting(), keep_cycle=keep_cycle)
        if self._persists_cycle:
            self._step, self._count = self._repository.cycle_position()

    @property
    def _persists_cycle(self) -> bool:
        return bool(getattr(self._repository, "persists_cycle", False))

    def add(self, customer: Customer) -> None:
        """Append a customer to the end of its queue (in memory only)."""
        self._queues[PriorityLevel(customer.priority)].append(customer)

    # ------------------------------------------------------------------ calling
    def call_next(self, counter: int | None = None) -> Customer | None:
        """Pop the next eligible customer. With a repository and a counter, the call
        is recorded; on failure the in-memory state is rolled back and the error re-raised."""
        previous = (self._step, self._count)
        customer, source, self._step, self._count = schedule_next(
            self._queues[PriorityLevel.SUPER],
            self._queues[PriorityLevel.PRIORITY],
            self._queues[PriorityLevel.CONVENTIONAL],
            self._step,
            self._count,
            self._limits,
        )
        if customer is None:
            return None

        if self._repository is not None and counter is not None:
            try:
                if self._persists_cycle:
                    self._repository.call_customer(
                        customer.id, counter, cycle_before=previous, cycle_after=(self._step, self._count)
                    )
                else:
                    self._repository.call_customer(customer.id, counter)
            except Exception:
                self._step, self._count = previous
                source.appendleft(customer)
                raise
        return customer

    # ------------------------------------------------------------ introspection
    def queue(self, level: PriorityLevel) -> tuple[Customer, ...]:
        """Read-only snapshot of one queue, in call order."""
        return tuple(self._queues[PriorityLevel(level)])

    def sizes(self) -> dict[PriorityLevel, int]:
        return {level: len(q) for level, q in self._queues.items()}

    def next_turn(self) -> PriorityLevel | None:
        """Which queue the next call will come from, or None if every queue is empty."""
        if self._queues[PriorityLevel.SUPER]:
            return PriorityLevel.SUPER
        priority = self._queues[PriorityLevel.PRIORITY]
        conventional = self._queues[PriorityLevel.CONVENTIONAL]
        if not (priority or conventional):
            return None
        wants_conventional = self._step == CONVENTIONAL_STEP
        if wants_conventional and conventional or not priority:
            return PriorityLevel.CONVENTIONAL
        return PriorityLevel.PRIORITY

    def cycle_position(self) -> tuple[int, int]:
        """(step, calls made in this step). Step 0 = priority, 1 = conventional."""
        return self._step, self._count
