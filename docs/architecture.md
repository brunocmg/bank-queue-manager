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
    M->>R: cycle_position()
    R->>D: SELECT cycle_step, cycle_count FROM rooms
    P->>M: call_next(counter=2)
    M->>M: schedule_next(): 80+ first, else 2:1 cycle
    M->>R: call_customer(id, 2, cycle_before, cycle_after)
    R->>D: SELECT call_customer(room, id, 2, before..., after...)
    alt counter busy, customer already called or cycle moved meanwhile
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

`QueueManager` receives its repository in the constructor and only uses `list_waiting` and `call_customer` (the `QueueRepository` protocol). A repository that also stores the cycle (`persists_cycle = True`, the `CycleRepository` protocol) adds `cycle_position` and receives the cycle before and after each call. The unit tests use in-memory fakes of both; the app uses `PostgresRepository`.

## Where each rule is enforced

| Rule | Enforced in |
|---|---|
| 80+ first, 2:1 cycle, FIFO inside each level | `core/scheduler.py` |
| Cycle position survives refreshes, restarts and several servers | stored in `rooms.cycle_step` / `rooms.cycle_count`, read on every `sync()` and saved by `call_customer()` in the same transaction |
| Two counters cannot act on a stale cycle | `call_customer()` only moves the cycle if it still has the position the app read (optimistic check) |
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

    rooms {
        varchar id PK "main or demo-<random>"
        smallint cycle_step "0 = standard priority, 1 = conventional"
        smallint cycle_count "calls made in this step"
        timestamptz last_seen_at
    }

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
| Panel refresh | every 5 s, paused after 15 min without interaction | every 5 s, never paused (TV screen) |

## Neon specifics

- Use the **pooled** connection string. The app keeps a small psycopg pool (`min_size=0`, idle connections closed after 4 min).
- Neon suspends an idle database after a few minutes. The pool checks each connection before handing it out and replaces dead ones, so the first request after a pause is slower but does not fail.

## Language

Code, folders, SQL identifiers and docs are in English. The interface is in Portuguese or English:

- Every string lives in `app/i18n.py` (`TEXT["pt"]`, `TEXT["en"]`); pages call `t("key")`. The call panel (`static/panel.html`) receives its strings as a JSON object, like the queue data.
- The language comes from the sidebar selector or from `?lang=pt|en` in the URL; the selector writes it back to the URL so F5 keeps it. Portuguese is the default.
- The SQL functions raise custom SQLSTATE codes (`BQ001`-`BQ004`); the repository turns them into `QueueError(code)` and the app shows the message for that code in the active language.
- Legal reasons are stored in Portuguese (`db/seed.sql`, `customer_factory.py`) because they quote Brazilian law, and shown through `REASONS_EN` in English. Customer names stay Brazilian in both languages.
- `tests/test_i18n.py` checks that both languages have the same keys and placeholders and that every error code and legal reason has a translation.
