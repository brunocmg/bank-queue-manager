import pytest

from bank_queue.core.models import CustomerStatus, PriorityLevel
from bank_queue.core.queue_manager import QueueManager
from tests.conftest import FakeCycleRepository, FakeRepository, customer

S, P, C = PriorityLevel.SUPER, PriorityLevel.PRIORITY, PriorityLevel.CONVENTIONAL


def manager_with(*specs):
    manager = QueueManager()
    for minute, (name, level) in enumerate(specs):
        manager.add(customer(name, level, minute))
    return manager


def call_names(manager, n):
    return [manager.call_next().name for _ in range(n)]


class TestAbsolutePriorityAndCycle:
    def test_80_plus_first_then_two_to_one(self):
        m = manager_with(*[(f"S{i}", S) for i in range(4)], *[(f"P{i}", P) for i in range(3)],
                         *[(f"C{i}", C) for i in range(3)])
        levels = [m.call_next().priority for _ in range(7)]
        assert levels == [S, S, S, S, P, P, C]

    def test_80_plus_arriving_mid_cycle_does_not_restart_it(self):
        m = manager_with(("P0", P), ("P1", P), ("C0", C))
        assert m.call_next().name == "P0"
        m.add(customer("S0", S, 10))
        assert call_names(m, 3) == ["S0", "P1", "C0"]


class TestFifo:
    def test_conventional_in_arrival_order(self):
        names = ["A", "B", "C", "D", "E"]
        m = manager_with(*[(n, C) for n in names])
        assert call_names(m, 5) == names

    def test_super_fifo_and_interleaving(self):
        m = manager_with(("S1", S), ("S2", S), ("P1", P), ("P2", P), ("P3", P), ("C1", C), ("C2", C))
        assert call_names(m, 5) == ["S1", "S2", "P1", "P2", "C1"]


class TestEmptyQueues:
    def test_cycle_skips_empty_priority_queue(self):
        m = manager_with(("S1", S), *[(f"C{i}", C) for i in range(5)])
        levels = [m.call_next().priority for _ in range(6)]
        assert levels == [S] + [C] * 5

    def test_empty_conventional_queue_does_not_block(self):
        m = manager_with(*[(f"S{i}", S) for i in range(4)], *[(f"P{i}", P) for i in range(4)])
        assert all(m.call_next() is not None for _ in range(8))
        assert m.call_next() is None

    def test_all_empty_returns_none(self):
        assert QueueManager().call_next() is None


def test_anti_starvation_under_priority_peak():
    m = manager_with(*[(f"P{i}", P) for i in range(100)], ("C1", C))
    assert [m.call_next().priority for _ in range(3)] == [P, P, C]


def test_manager_does_not_change_status():
    m = manager_with(("A", C))
    assert m.call_next().status is CustomerStatus.WAITING


class TestRepository:
    def test_sync_loads_waiting_customers(self):
        repo = FakeRepository([customer("S", S), customer("P", P, 1), customer("C", C, 2)])
        m = QueueManager(repository=repo)
        assert sum(m.sizes().values()) == 0
        m.sync()
        assert m.sizes() == {S: 1, P: 1, C: 1}

    def test_call_records_customer_id_and_counter(self):
        repo = FakeRepository([customer("P0", P)])
        m = QueueManager(repository=repo)
        m.sync()
        m.call_next(counter=3)
        assert repo.calls == [("id-P0", 3)]

    def test_database_failure_puts_customer_back_and_restores_cycle(self):
        waiting = [customer(f"P{i}", P, i) for i in range(3)]
        m = QueueManager(repository=FakeRepository(waiting, fail=True))
        m.sync()
        with pytest.raises(RuntimeError):
            m.call_next(counter=1)
        assert m.queue(P)[0].name == "P0"
        assert m.sizes()[P] == 3
        assert m.cycle_position() == (0, 0)

    def test_sync_keeping_cycle_preserves_two_to_one(self):
        repo = FakeRepository([customer("P0", P), customer("P1", P, 1), customer("P2", P, 2), customer("C0", C, 3)])
        m = QueueManager(repository=repo)
        m.sync()
        assert m.call_next(counter=1).name == "P0"
        assert m.call_next(counter=1).name == "P1"
        # The database now only has who was not called; reloading must not restart the cycle.
        m.sync(keep_cycle=True)
        assert m.call_next(counter=1).name == "C0"

    def test_sync_without_repository_fails_clearly(self):
        with pytest.raises(RuntimeError):
            QueueManager().sync()


class TestPersistedCycle:
    def waiting(self):
        return [customer("P0", P), customer("P1", P, 1), customer("P2", P, 2), customer("C0", C, 3)]

    def test_cycle_survives_a_new_manager(self):
        """A restart creates a new manager; the cycle continues from the repository."""
        repo = FakeCycleRepository(self.waiting())
        first = QueueManager(repository=repo)
        first.sync()
        assert [first.call_next(counter=1).name for _ in range(2)] == ["P0", "P1"]

        restarted = QueueManager(repository=repo)
        restarted.sync()
        assert restarted.call_next(counter=1).name == "C0"

    def test_two_managers_share_the_cycle(self):
        """Two servers (two managers) on the same repository keep a single 2:1 cycle."""
        repo = FakeCycleRepository(self.waiting())
        a, b = QueueManager(repository=repo), QueueManager(repository=repo)
        called = []
        for manager in (a, b, a):
            manager.sync()
            called.append(manager.call_next(counter=len(called) + 1).name)
        assert called == ["P0", "P1", "C0"]

    def test_stale_cycle_is_rejected_and_rolled_back(self):
        repo = FakeCycleRepository(self.waiting())
        a, b = QueueManager(repository=repo), QueueManager(repository=repo)
        a.sync()
        b.sync()
        a.call_next(counter=1)  # moves the cycle; b has not synced since
        with pytest.raises(RuntimeError, match="mudou"):
            b.call_next(counter=2)
        assert b.cycle_position() == (0, 0)
        assert b.queue(P)[0].name == "P0"


class TestNextTurn:
    def test_reports_super_while_80_plus_waiting(self):
        assert manager_with(("S", S), ("P", P)).next_turn() == S

    def test_follows_the_cycle(self):
        m = manager_with(("P0", P), ("P1", P), ("P2", P), ("C0", C))
        turns = []
        for _ in range(4):
            turns.append(m.next_turn())
            m.call_next()
        assert turns == [P, P, C, P]
        assert m.next_turn() is None
