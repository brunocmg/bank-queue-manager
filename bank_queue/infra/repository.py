"""The only module that talks to the database. Every method returns domain objects.

A repository is bound to one room: a real branch uses MAIN_ROOM, and the public
demo gives each visitor a room of their own (see create_room / cleanup_rooms).
"""
from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from uuid import uuid4

import psycopg
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from bank_queue.core.models import Customer, CustomerStatus, PriorityLevel, Service

MAIN_ROOM = "main"
CUSTOMER_COLUMNS = "id, ticket, name, cpf, birth_date, priority_level, reason, status, arrived_at"


# Custom SQLSTATE codes raised by the functions in db/schema.sql.
ERROR_CODES = {
    "BQ001": "counter_busy",
    "BQ002": "already_called",
    "BQ003": "cycle_moved",
    "BQ004": "no_open_service",
}


class QueueError(Exception):
    """A business rule refused the operation. `code` is one of ERROR_CODES' values, so the
    interface can show it in any language; the message (Portuguese) comes from the database."""

    def __init__(self, code: str, message: str, counter: int | None = None):
        super().__init__(message)
        self.code = code
        self.counter = counter


@dataclass(frozen=True)
class Stats:
    waiting: dict[PriorityLevel, int]
    total_calls: int
    average_wait_seconds: float | None


def _customer(row: dict) -> Customer:
    return Customer(
        id=str(row["id"]),
        ticket=row["ticket"],
        name=row["name"],
        cpf=row["cpf"],
        birth_date=row["birth_date"],
        priority=PriorityLevel(row["priority_level"]),
        reason=row["reason"] or "",
        status=CustomerStatus(row["status"]),
        arrived_at=row["arrived_at"],
    )


def _service(row: dict) -> Service:
    return Service(
        customer_id=str(row["customer_id"]),
        customer_name=row["name"],
        counter=row["counter"],
        called_at=row["called_at"],
        finished_at=row["finished_at"],
        priority=PriorityLevel(row["priority_level"]),
        reason=row["reason"] or "",
        ticket=row["ticket"],
        customer_status=CustomerStatus(row["status"]),
    )


def create_room(pool: ConnectionPool, prefix: str = "demo") -> str:
    """Create an empty room and return its id."""
    room = f"{prefix}-{uuid4().hex[:12]}"
    with pool.connection() as conn:
        conn.execute("INSERT INTO rooms (id) VALUES (%s)", (room,))
    return room


def cleanup_rooms(pool: ConnectionPool, max_idle_minutes: int = 120, max_rooms: int = 200) -> int:
    """Delete demo rooms idle for too long, and the oldest ones beyond max_rooms.
    Their customers and services go with them (ON DELETE CASCADE). Never touches MAIN_ROOM."""
    with pool.connection() as conn:
        cur = conn.execute(
            """
            DELETE FROM rooms
             WHERE id <> %(main)s
               AND (last_seen_at < now() - make_interval(mins => %(idle)s)
                    OR id NOT IN (SELECT id FROM rooms WHERE id <> %(main)s
                                   ORDER BY last_seen_at DESC LIMIT %(max)s))
            """,
            {"main": MAIN_ROOM, "idle": max_idle_minutes, "max": max_rooms},
        )
        return cur.rowcount


class PostgresRepository:
    persists_cycle = True  # QueueManager reads and saves the 2:1 position through this repository

    def __init__(self, pool: ConnectionPool, room: str = MAIN_ROOM):
        self._pool = pool
        self.room = room

    def _fetch(self, sql: str, params: dict) -> list[dict]:
        with self._pool.connection() as conn, conn.cursor(row_factory=dict_row) as cur:
            cur.execute(sql, {"room": self.room, **params})
            return cur.fetchall()

    def _call_function(self, sql: str, params: tuple, counter: int) -> None:
        try:
            with self._pool.connection() as conn:
                conn.execute(sql, (self.room, *params))
        except psycopg.errors.UniqueViolation as e:  # two calls raced for the same counter
            raise QueueError("counter_busy", "Este guichê já está atendendo alguém.", counter) from e
        except psycopg.Error as e:
            code = ERROR_CODES.get(e.sqlstate or "")
            if code is None:
                raise
            raise QueueError(code, e.diag.message_primary or str(e), counter) from e

    def touch(self) -> bool:
        """Mark the room as in use, so cleanup_rooms keeps it. False if the room no longer exists."""
        with self._pool.connection() as conn:
            cur = conn.execute("UPDATE rooms SET last_seen_at = now() WHERE id = %s", (self.room,))
            return cur.rowcount == 1

    # ---------------------------------------------------------------- queue
    def list_waiting(self) -> list[Customer]:
        rows = self._fetch(
            f"SELECT {CUSTOMER_COLUMNS} FROM customers "
            "WHERE room = %(room)s AND status = 'waiting' ORDER BY arrived_at, ticket",
            {},
        )
        return [_customer(r) for r in rows]

    def cycle_position(self) -> tuple[int, int]:
        """(step, count) of the room's 2:1 cycle."""
        rows = self._fetch("SELECT cycle_step, cycle_count FROM rooms WHERE id = %(room)s", {})
        return (rows[0]["cycle_step"], rows[0]["cycle_count"]) if rows else (0, 0)

    def call_customer(
        self,
        customer_id: str,
        counter: int,
        cycle_before: tuple[int, int] | None = None,
        cycle_after: tuple[int, int] | None = None,
    ) -> None:
        """Record the call and move the cycle from cycle_before to cycle_after in one
        transaction. Without them the cycle is left where it is."""
        if cycle_before is None or cycle_after is None:
            cycle_before = cycle_after = self.cycle_position()
        self._call_function(
            "SELECT call_customer(%s, %s, %s, %s, %s, %s, %s)",
            (customer_id, int(counter), *cycle_before, *cycle_after),
            int(counter),
        )

    def finish_service(self, counter: int) -> None:
        self._call_function("SELECT finish_service(%s, %s)", (int(counter),), int(counter))

    # ------------------------------------------------------------- customers
    def add_customers(self, customers: Iterable[Customer]) -> int:
        """Insert customers, numbering their tickets after the last one in the room."""
        customers = list(customers)
        with self._pool.connection() as conn, conn.transaction():
            # Serialize ticket numbering inside the room.
            conn.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", (self.room,))
            last = conn.execute(
                "SELECT coalesce(max(ticket), 0) FROM customers WHERE room = %s", (self.room,)
            ).fetchone()[0]
            with conn.cursor() as cur:
                cur.executemany(
                    "INSERT INTO customers (id, room, ticket, name, cpf, birth_date, priority_level, "
                    "reason, status, arrived_at) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
                    [
                        (c.id, self.room, last + i, c.name, c.cpf, c.birth_date, int(c.priority),
                         c.reason, c.status.value, c.arrived_at)
                        for i, c in enumerate(sorted(customers, key=lambda c: c.arrived_at), start=1)
                    ],
                )
        return len(customers)

    def list_customers(self) -> list[Customer]:
        rows = self._fetch(
            f"SELECT {CUSTOMER_COLUMNS} FROM customers WHERE room = %(room)s ORDER BY arrived_at, ticket", {}
        )
        return [_customer(r) for r in rows]

    def delete_all(self) -> None:
        """Remove every customer and service of this room; tickets and the 2:1 cycle restart."""
        with self._pool.connection() as conn, conn.transaction():
            conn.execute("DELETE FROM customers WHERE room = %s", (self.room,))
            conn.execute("UPDATE rooms SET cycle_step = 0, cycle_count = 0 WHERE id = %s", (self.room,))

    # -------------------------------------------------------------- services
    _SERVICE_SELECT = (
        "SELECT s.customer_id, s.counter, s.called_at, s.finished_at, "
        "c.name, c.priority_level, c.reason, c.ticket, c.status "
        "FROM services s JOIN customers c ON c.id = s.customer_id "
        "WHERE s.room = %(room)s "
    )

    def latest_call(self) -> Service | None:
        rows = self._fetch(self._SERVICE_SELECT + "ORDER BY s.called_at DESC LIMIT 1", {})
        return _service(rows[0]) if rows else None

    def list_services(self) -> list[Service]:
        return [_service(r) for r in self._fetch(self._SERVICE_SELECT + "ORDER BY s.called_at DESC", {})]

    def stats(self) -> Stats:
        """Waiting customers per level, number of calls and average wait until the call."""
        waiting_rows = self._fetch(
            "SELECT priority_level, count(*) AS n FROM customers "
            "WHERE room = %(room)s AND status = 'waiting' GROUP BY priority_level",
            {},
        )
        calls = self._fetch(
            "SELECT count(*) AS n, avg(extract(epoch FROM s.called_at - c.arrived_at)) AS avg_wait "
            "FROM services s JOIN customers c ON c.id = s.customer_id WHERE s.room = %(room)s",
            {},
        )[0]
        waiting = {level: 0 for level in PriorityLevel}
        for row in waiting_rows:
            waiting[PriorityLevel(row["priority_level"])] = row["n"]
        avg = calls["avg_wait"]
        return Stats(waiting=waiting, total_calls=calls["n"],
                     average_wait_seconds=float(avg) if avg is not None else None)
