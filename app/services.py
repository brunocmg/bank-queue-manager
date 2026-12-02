"""Shared resources for the Streamlit pages: settings, database, queue manager, auth.

Two modes (APP_MODE):
- demo (default): each browser session gets its own room with DEMO_SIZE customers.
  Reloading the page (F5) starts a new session, so the visitor gets a fresh room.
  Visitors never see or change each other's queue, so no password is needed.
- branch: one shared room ('main') for a real branch; OPERATOR_PASSWORD, if set,
  is required before calling, finishing or changing data.
"""
from __future__ import annotations

import hmac
import os
import threading
import time

import psycopg
import streamlit as st
from dotenv import load_dotenv
from psycopg_pool import ConnectionPool

from bank_queue.core.queue_manager import QueueManager
from bank_queue.demo.customer_factory import CustomerFactory
from bank_queue.infra.db import create_pool
from bank_queue.infra.repository import MAIN_ROOM, PostgresRepository, QueueError, cleanup_rooms, create_room

load_dotenv()

DEMO_SIZE = 100          # customers in a new demo room
DEMO_SPREAD_MINUTES = 60  # their arrival times are spread over the last hour
MAX_WAITING = 300         # cap per room, so nobody can flood the database
TOUCH_EVERY_SECONDS = 60


def get_setting(name: str) -> str | None:
    """Read from the environment (.env locally) or from Streamlit secrets (Cloud)."""
    value = os.getenv(name)
    if not value:
        try:
            value = st.secrets.get(name)
        except Exception:  # no secrets.toml
            value = None
    return str(value).strip() if value else None


def is_demo() -> bool:
    return (get_setting("APP_MODE") or "demo").lower() != "branch"


@st.cache_resource
def get_pool() -> ConnectionPool | None:
    url = get_setting("DATABASE_URL")
    return create_pool(url) if url else None


def fill_room(repo: PostgresRepository) -> None:
    """Replace the room's data with DEMO_SIZE fresh customers."""
    repo.delete_all()
    repo.add_customers(CustomerFactory().create_many(DEMO_SIZE, spread_minutes=DEMO_SPREAD_MINUTES))


def _new_demo_room(pool: ConnectionPool) -> str:
    cleanup_rooms(pool)
    room = create_room(pool)
    fill_room(PostgresRepository(pool, room))
    st.session_state.room = room
    st.session_state.room_touched_at = time.monotonic()
    st.session_state.pop("manager", None)
    return room


def get_repository() -> PostgresRepository | None:
    pool = get_pool()
    if pool is None:
        return None
    if not is_demo():
        return PostgresRepository(pool, MAIN_ROOM)

    room = st.session_state.get("room") or _new_demo_room(pool)
    repo = PostgresRepository(pool, room)
    # Keep the room alive; if cleanup removed it (tab left idle for hours), start a new one.
    if time.monotonic() - st.session_state.get("room_touched_at", 0) > TOUCH_EVERY_SECONDS:
        if not repo.touch():
            repo = PostgresRepository(pool, _new_demo_room(pool))
        st.session_state.room_touched_at = time.monotonic()
    return repo


@st.cache_resource
def _shared_manager() -> tuple[QueueManager, threading.Lock]:
    """Branch mode: one manager per server, shared by every counter, so the 2:1 cycle
    applies to the whole branch and not to each browser tab."""
    return QueueManager(repository=PostgresRepository(get_pool(), MAIN_ROOM)), threading.Lock()


def get_manager() -> tuple[QueueManager, threading.Lock]:
    if not is_demo():
        return _shared_manager()
    repo = require_repository()
    if "manager" not in st.session_state:
        st.session_state.manager = (QueueManager(repository=repo), threading.Lock())
    return st.session_state.manager


def reset_manager() -> None:
    """Restart the 2:1 cycle (after the queue is reset)."""
    if is_demo():
        st.session_state.pop("manager", None)
    else:
        _shared_manager.clear()


def password_required() -> bool:
    return not is_demo() and bool(get_setting("OPERATOR_PASSWORD"))


def operator_allowed() -> bool:
    if not password_required():
        return True
    typed = st.session_state.get("operator_password", "")
    return hmac.compare_digest(typed.encode(), get_setting("OPERATOR_PASSWORD").encode())


SCHEMA_ERRORS = (psycopg.errors.UndefinedTable, psycopg.errors.UndefinedColumn, psycopg.errors.UndefinedFunction)
SCHEMA_HELP = ("O banco não tem as tabelas desta versão do app. Rode `python scripts/init_db.py` "
               "(ou `python scripts/init_db.py --reset` se ele foi criado por uma versão anterior).")


def require_repository() -> PostgresRepository:
    try:
        repo = get_repository()
    except SCHEMA_ERRORS:
        st.error(SCHEMA_HELP)
        st.stop()
    if repo is None:
        st.error("Defina DATABASE_URL no .env (local) ou em Secrets (Streamlit Cloud).")
        st.stop()
    return repo


def error_message(error: Exception) -> str:
    if isinstance(error, QueueError):
        return str(error)
    if isinstance(error, SCHEMA_ERRORS):
        return SCHEMA_HELP
    return f"Erro ao acessar o banco de dados: {error}"
