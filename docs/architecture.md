# Architecture

## Request flow: "Chamar próximo"

```mermaid
sequenceDiagram
    participant T as Teller (browser)
    participant P as app/pages/panel.py
    participant M as QueueManager
    participant R as PostgresRepository
    participant D as PostgreSQL

    T->>P: click "Chamar próximo" (counter 2)
    Note over P,R: the repository is bound to the visitor's room (demo) or to 'main' (branch)
    P->>M: sync(keep_cycle=True)  [under lock]
    M->>R: list_waiting()
    R->>D: SELECT ... WHERE room = ? AND status = 'waiting' ORDER BY arrived_at, ticket
    P->>M: call_next(counter=2)
    M->>M: schedule_next(): 80+ first, else 2:1 cycle
    M->>R: call_customer(id, 2)
    R->>D: SELECT call_customer(room, id, 2)
    alt counter busy or customer already called
        D-->>R: RAISE EXCEPTION
        R-->>M: QueueError
        M->>M: put customer back, restore counters
        M-->>P: QueueError (message shown to the teller)
    else ok
        D-->>R: service row
        M-->>P: Customer
    end
```

## Layers

| Layer | Depends on | Does not know about |
|---|---|---|
| `bank_queue/core` | nothing but the standard library | database, Streamlit |
| `bank_queue/infra` | `core`, psycopg | Streamlit |
| `bank_queue/demo` | `core`, Faker | database, Streamlit |
| `app` | everything above | SQL |

`QueueManager` receives its repository in the constructor and only uses two methods (`list_waiting`, `call_customer`), described by the `QueueRepository` protocol. The unit tests pass an in-memory fake; the app passes `PostgresRepository`.

## Where each rule is enforced

| Rule | Enforced in |
|---|---|
| 80+ first, 2:1 cycle, FIFO inside each level | `core/scheduler.py` |
| Cycle position survives panel refreshes | `QueueManager.sync(keep_cycle=True)`; one manager per room (server-wide in branch mode, per session in demo mode) |
| A customer is called only once | `call_customer()` updates only rows still `waiting` |
| A counter serves one customer at a time | `call_customer()` check + unique partial index `services_one_open_per_counter` on `(room, counter)` |
| Calls are atomic | each SQL function runs in a single transaction |
| Visitors are isolated | every query and both SQL functions filter by `room` |
| Demo database stays small | 100 customers per room, at most 300 waiting, rooms idle for 2 h deleted, at most 200 demo rooms (`cleanup_rooms`) |

## Database

```mermaid
erDiagram
    rooms ||--o{ customers : holds
    rooms ||--o{ services : holds
    priority_levels ||--o{ priority_reasons : has
    priority_levels ||--o{ customers : classifies
    customers ||--o{ services : "is called in"

    customers {
        uuid id PK
        varchar room FK
        int ticket "shown on the panel, per room"
        varchar name
        varchar cpf
        int priority_level FK
        varchar reason
        customer_status status "waiting | in_service | served | cancelled"
        timestamptz arrived_at
    }
    services {
        uuid id PK
        varchar room FK
        uuid customer_id FK
        int counter
        timestamptz called_at
        timestamptz finished_at
    }
```

Status changes only through the SQL functions: `waiting → in_service` (`call_customer`) and `in_service → served` (`finish_service`).

## Rooms and modes

| | Demo (`APP_MODE=demo`, default) | Branch (`APP_MODE=branch`) |
|---|---|---|
| Room | one per browser session, created on first access (`demo-<random>`) | `main`, shared by everyone |
| Initial data | 100 customers that arrived over the last hour | whatever is in the database |
| Reload (F5) | new session, new room with 100 customers | same data |
| Password | none | `OPERATOR_PASSWORD`, if set |
| Cleanup | rooms idle > 2 h deleted; the open panel keeps its room alive | never deleted |

## Neon specifics

- Use the **pooled** connection string. The app keeps a small psycopg pool (`min_size=0`, idle connections closed after 4 min).
- Neon suspends an idle database after a few minutes. The pool checks each connection before handing it out and replaces dead ones, so the first request after a pause is slower but does not fail.

## Language

Code, folders, SQL identifiers and docs are in English. Text that end users read stays in Portuguese: the Streamlit pages (`app/labels.py`, `app/static/panel.html`), error messages raised by the SQL functions, and the legal reasons in `db/seed.sql` and `bank_queue/demo/customer_factory.py`.
