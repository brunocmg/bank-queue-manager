"""Runs the SQL functions against a real PostgreSQL. Skipped unless TEST_DATABASE_URL is set.

Each test session creates its own schema and drops it at the end, so it never
touches the tables of the app."""
import os
import uuid
from datetime import timedelta

import pytest
from psycopg_pool import ConnectionPool

from bank_queue.core.models import Customer, CustomerStatus, PriorityLevel
from bank_queue.core.queue_manager import QueueManager
from bank_queue.infra.db import apply_schema
from bank_queue.infra.repository import MAIN_ROOM, PostgresRepository, QueueError, cleanup_rooms, create_room

URL = os.getenv("TEST_DATABASE_URL")
pytestmark = pytest.mark.skipif(not URL, reason="TEST_DATABASE_URL not set")


@pytest.fixture(scope="module")
def pool():
    schema = f"test_{uuid.uuid4().hex[:8]}"
    with ConnectionPool(URL, min_size=1, max_size=1, open=True) as admin:
        with admin.connection() as conn:
            conn.execute(f"CREATE SCHEMA {schema}")
    test_pool = ConnectionPool(URL, min_size=0, max_size=3, open=True,
                               kwargs={"options": f"-c search_path={schema}"})
    apply_schema(test_pool)
    yield test_pool
    test_pool.close()
    with ConnectionPool(URL, min_size=1, max_size=1, open=True) as admin:
        with admin.connection() as conn:
            conn.execute(f"DROP SCHEMA {schema} CASCADE")


@pytest.fixture
def repo(pool):
    return PostgresRepository(pool, create_room(pool, prefix="test"))


def people(*specs):
    customers = []
    for i, (name, level) in enumerate(specs):
        c = Customer.create(name, level, "teste")
        customers.append(Customer(**{**c.__dict__, "arrived_at": c.arrived_at + timedelta(seconds=i)}))
    return customers


def test_waiting_list_is_in_arrival_order_and_only_waiting(repo):
    a, b, c = people(("A", PriorityLevel.CONVENTIONAL), ("B", PriorityLevel.CONVENTIONAL), ("C", PriorityLevel.SUPER))
    repo.add_customers([c, b, a])  # inserted out of order
    repo.call_customer(c.id, 1)
    assert [x.name for x in repo.list_waiting()] == ["A", "B"]


def test_call_and_finish_update_status_and_services(repo):
    (a,) = people(("A", PriorityLevel.PRIORITY))
    repo.add_customers([a])
    repo.call_customer(a.id, 2)
    last = repo.latest_call()
    assert (last.customer_name, last.counter, last.customer_status) == ("A", 2, CustomerStatus.IN_SERVICE)
    repo.finish_service(2)
    assert repo.list_customers()[0].status is CustomerStatus.SERVED
    assert repo.list_services()[0].finished_at is not None


def test_same_customer_cannot_be_called_twice(repo):
    (a,) = people(("A", PriorityLevel.CONVENTIONAL))
    repo.add_customers([a])
    repo.call_customer(a.id, 1)
    with pytest.raises(QueueError) as error:
        repo.call_customer(a.id, 2)
    assert error.value.code == "already_called"


def test_busy_counter_cannot_call(repo):
    a, b = people(("A", PriorityLevel.CONVENTIONAL), ("B", PriorityLevel.CONVENTIONAL))
    repo.add_customers([a, b])
    repo.call_customer(a.id, 1)
    with pytest.raises(QueueError) as error:
        repo.call_customer(b.id, 1)
    assert (error.value.code, error.value.counter) == ("counter_busy", 1)
    assert [x.name for x in repo.list_waiting()] == ["B"]


def test_finish_without_open_service_fails(repo):
    with pytest.raises(QueueError) as error:
        repo.finish_service(9)
    assert (error.value.code, error.value.counter) == ("no_open_service", 9)


def test_stats_and_delete_all(repo):
    repo.add_customers(people(("S", PriorityLevel.SUPER), ("P", PriorityLevel.PRIORITY), ("C", PriorityLevel.CONVENTIONAL)))
    stats = repo.stats()
    assert stats.waiting == {PriorityLevel.SUPER: 1, PriorityLevel.PRIORITY: 1, PriorityLevel.CONVENTIONAL: 1}
    assert stats.total_calls == 0 and stats.average_wait_seconds is None
    repo.delete_all()
    assert repo.list_customers() == []


def test_queue_manager_end_to_end(repo):
    repo.add_customers(people(("P0", PriorityLevel.PRIORITY), ("P1", PriorityLevel.PRIORITY),
                              ("C0", PriorityLevel.CONVENTIONAL), ("S0", PriorityLevel.SUPER)))
    manager = QueueManager(repository=repo)
    called = []
    for _ in range(4):
        manager.sync(keep_cycle=True)
        called.append(manager.call_next(counter=1).name)
        repo.finish_service(1)
    assert called == ["S0", "P0", "P1", "C0"]
    assert repo.stats().total_calls == 4


def test_tickets_start_at_one_in_each_room_and_restart_after_reset(pool, repo):
    repo.add_customers(people(("A", PriorityLevel.CONVENTIONAL), ("B", PriorityLevel.CONVENTIONAL)))
    other = PostgresRepository(pool, create_room(pool, prefix="test"))
    other.add_customers(people(("X", PriorityLevel.CONVENTIONAL)))
    assert [c.ticket for c in repo.list_customers()] == [1, 2]
    assert [c.ticket for c in other.list_customers()] == [1]
    repo.delete_all()
    repo.add_customers(people(("C", PriorityLevel.CONVENTIONAL)))
    assert [c.ticket for c in repo.list_customers()] == [1]


def test_rooms_are_isolated(pool, repo):
    other = PostgresRepository(pool, create_room(pool, prefix="test"))
    (a,) = people(("A", PriorityLevel.CONVENTIONAL))
    (b,) = people(("B", PriorityLevel.CONVENTIONAL))
    repo.add_customers([a])
    other.add_customers([b])

    assert [c.name for c in repo.list_waiting()] == ["A"]
    # A visitor cannot call a customer from another room...
    with pytest.raises(QueueError):
        other.call_customer(a.id, 1)
    # ...and counter 1 being busy in one room does not block counter 1 in another.
    repo.call_customer(a.id, 1)
    other.call_customer(b.id, 1)
    other.delete_all()
    assert [c.name for c in repo.list_customers()] == ["A"]
    assert repo.stats().total_calls == 1


def test_cleanup_removes_idle_rooms_but_never_main(pool, repo):
    repo.add_customers(people(("A", PriorityLevel.CONVENTIONAL)))
    with pool.connection() as conn:
        conn.execute("UPDATE rooms SET last_seen_at = now() - interval '3 hours' WHERE id IN (%s, %s)",
                     (repo.room, MAIN_ROOM))
    assert cleanup_rooms(pool, max_idle_minutes=120) >= 1
    assert repo.touch() is False
    assert PostgresRepository(pool, MAIN_ROOM).touch() is True


def test_cycle_is_stored_in_the_room_and_survives_a_restart(repo):
    repo.add_customers(people(("P0", PriorityLevel.PRIORITY), ("P1", PriorityLevel.PRIORITY),
                              ("P2", PriorityLevel.PRIORITY), ("C0", PriorityLevel.CONVENTIONAL)))
    first = QueueManager(repository=repo)
    for counter in (1, 2):
        first.sync()
        first.call_next(counter=counter)
    assert repo.cycle_position() == (1, 0)  # two priority calls: conventional's turn

    restarted = QueueManager(repository=repo)  # e.g. the app was redeployed
    restarted.sync()
    assert restarted.call_next(counter=3).name == "C0"
    assert repo.cycle_position() == (0, 0)


def test_stale_cycle_is_rejected_by_the_database(repo):
    a_customer, b_customer = people(("P0", PriorityLevel.PRIORITY), ("P1", PriorityLevel.PRIORITY))
    repo.add_customers([a_customer, b_customer])
    repo.call_customer(a_customer.id, 1, cycle_before=(0, 0), cycle_after=(0, 1))
    with pytest.raises(QueueError) as error:
        repo.call_customer(b_customer.id, 2, cycle_before=(0, 0), cycle_after=(0, 1))
    assert error.value.code == "cycle_moved"
    # the whole call was rolled back: the customer is still waiting
    assert [c.name for c in repo.list_waiting()] == ["P1"]
    assert repo.cycle_position() == (0, 1)


def test_reset_restarts_the_cycle(repo):
    (p,) = people(("P0", PriorityLevel.PRIORITY))
    repo.add_customers([p])
    repo.call_customer(p.id, 1, cycle_before=(0, 0), cycle_after=(1, 0))
    repo.delete_all()
    assert repo.cycle_position() == (0, 0)
