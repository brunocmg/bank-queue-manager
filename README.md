# Bank Queue Manager

A bank queue manager that calls customers in the order required by Brazilian priority law and, with a 2:1 anti-starvation cycle, keeps conventional customers from waiting indefinitely. Tellers call and finish services from a web panel; a TV-style screen shows the current ticket and the three queues.

University project for the Programming of Computational Solutions course unit (UNIFACS, 2026.2), A3 assessment: bank queue management system with legal priorities.

![Calling customers on the call panel: the last 80+ customer, then standard, standard, conventional (2x speed)](docs/assets/en/demo.gif)

[Leia em português](README.pt-BR.md)

Live app: [bank-queue-manager.streamlit.app](https://bank-queue-manager.streamlit.app/?lang=en) · Slides: [PDF](docs/en/slides.pdf) · Report: [PDF](docs/en/report.pdf)

[![tests](https://github.com/brunocmg/bank-queue-manager/actions/workflows/ci.yml/badge.svg)](https://github.com/brunocmg/bank-queue-manager/actions/workflows/ci.yml)

## Assignment

The project specification asks for a bank queue system in Python that:

- Splits customers into three levels: 80 years or older (Law 13.466/2017), standard priority (seniors 60-79, pregnant or nursing women, people with infants, people with disabilities, people with obesity, Law 10.048/2000, and autistic people, Law 12.764/2012) and conventional.
- Keeps each level in a `collections.deque` (FIFO, O(1) at both ends).
- Uses a scheduling rule that prevents starvation of the conventional queue.
- Stores customers and calls in a PostgreSQL database.
- Generates test customers with Faker and `random.choices` (15% 80+, 35% standard priority, 50% conventional).
- Offers a Streamlit interface with a call panel and a teller console.

### Change from the specification

The specification suggests a 3:2:1 weighted round-robin across the three queues. Law 13.466/2017 gives people aged 80+ priority **over** the other priority groups, and a round-robin would make an 80+ customer wait behind standard-priority ones. The team therefore implemented:

1. **80+: absolute priority.** Always called first, in arrival order. Calling them does not move the cycle below.
2. **Standard priority and conventional: 2:1 cycle.** Up to 2 standard-priority calls, then 1 conventional call. An empty queue is skipped, so no call is wasted.

## Architecture

```mermaid
flowchart LR
    UI["Streamlit app<br/>(app/)"] --> QM["QueueManager<br/>3 deques"]
    QM --> SCH["schedule_next()<br/>80+ first, then 2:1"]
    QM --> REPO["PostgresRepository"]
    REPO -- "SQL / functions" --> DB[("PostgreSQL on Neon<br/>queues · 2:1 cycle position<br/>call_customer · finish_service")]
```

| Layer | Folder | Responsibility |
|---|---|---|
| Interface | `app/`, `streamlit_app.py` | Home, call panel and database pages, in Portuguese or English (`app/i18n.py`) |
| Domain | `bank_queue/core/` | `Customer`, `PriorityLevel`, `schedule_next()`, `QueueManager`. No database or Streamlit code |
| Infrastructure | `bank_queue/infra/` | The only layer that talks to the database; returns domain objects |
| Demo data | `bank_queue/demo/` | `CustomerFactory` (Faker, pt_BR) |
| Database | `db/` | Rooms, tables, indexes and the `call_customer` / `finish_service` functions |

Decisions worth knowing:

- **Rooms.** Every customer and service belongs to a room. The public demo gives each visitor a room of their own (see [Public demo](#public-demo-one-room-per-visitor)); a real branch uses the single room `main`.
- **The 2:1 cycle position is stored in the database**, in the room. `QueueManager` reads it on every sync and saves the new position in the same transaction as the call, so the cycle survives app restarts and redeploys and is shared by every counter and server.
- **Calls are transactions in PostgreSQL.** `call_customer` checks that the counter is free and that the customer is still waiting, marks them as in service, moves the cycle and opens the service row in one function. Two counters cannot call the same customer, and a unique partial index allows only one open service per counter in each room, even with several app servers.
- **Optimistic check on the cycle.** The app sends the position it read and the new one; if another counter moved the cycle in between, the database refuses the call and the teller just clicks again.
- **If the database rejects a call**, the customer goes back to the front of their queue and the cycle counters are restored.
- **The connection string never leaves the server** (`.env` locally, *Secrets* on Streamlit Cloud).

Class diagram: [docs/en/class-diagram.png](docs/en/class-diagram.png). More detail in [docs/architecture.md](docs/architecture.md).

### Public demo: one room per visitor

A public link with a shared database has two problems: anyone can empty or flood the queue, and one visitor's test changes what the next one sees. A password would fix that, but then nobody could try the app.

So in demo mode (the default, `APP_MODE=demo`):

1. When someone opens the app, it creates a **room** for that browser session in the database and fills it with **100 customers** that arrived over the last hour.
2. The visitor calls, finishes, generates and resets freely, but every query and SQL function is filtered by the room, so nobody sees or changes another visitor's queue. Each room has its own ticket numbers and its own counters.
3. **Reloading the page (F5) starts a new Streamlit session, and so a new room with 100 customers.**
4. Rooms idle for more than 2 hours are deleted (with their customers and services), and at most 200 demo rooms are kept, so the database does not grow. A room can hold at most 300 waiting customers.
5. The call panel stops refreshing after 15 minutes without interaction (a **Retomar** button brings it back), so a forgotten tab does not keep querying the database and keep Neon awake.

For a real branch, set `APP_MODE=branch`: everybody shares the room `main`, and `OPERATOR_PASSWORD`, if set, is required before calling, finishing or changing data.

### Why Neon instead of Supabase

The version presented in class used Supabase ([original-submission/](original-submission/)). For a portfolio demo that people open weeks later, that was a problem: at the time of writing, Supabase's free plan **pauses a project after about a week without activity**, and it stays offline until someone restores it from the dashboard. Neon's free plan also suspends an idle database, but only the compute, and it **resumes by itself on the next connection** after a short delay. The connection pool checks each connection before using it, so the first visitor after a pause gets a working page instead of an error.

The switch only touched `bank_queue/infra/` and `db/`. The scheduling rule, the queue manager and the pages did not change, which is what the Repository layer is for.

## Stack

| Component | Version | Role |
|---|---|---|
| Python | 3.12 (CI) | Language |
| Streamlit | 1.68.0 | Web interface |
| PostgreSQL (Neon) | 17 | Database |
| psycopg / psycopg-pool | 3.3.9 / 3.3.3 | Database driver and connection pool |
| pandas | 3.1.2 | Tables on the database page |
| Faker | 40.63.0 | Demo customers (pt_BR) |
| pytest | 9.2.0 | Tests |
| GitHub Actions | - | Runs the tests against PostgreSQL 17 on every push |

## Features

| Page | What it does |
|---|---|
| Home | Customers waiting per level, number of calls, explanation of the call order |
| Call panel | Current ticket, the three queues, average wait and the next turn of the cycle, refreshed every 5 s (paused after 15 min idle in the demo). Pick a counter and use **Chamar próximo** / **Finalizar atendimento** |
| Database | Customer and service tables (CPF masked), generate demo customers, restart the demo (back to 100) |
| Every page | **PT / EN** selector in the sidebar. A link can open the app in a language with `?lang=en` or `?lang=pt`, and F5 keeps it |

| Home | Call panel | Database |
|---|---|---|
| ![Home](docs/assets/en/home.png) | ![Call panel](docs/assets/en/panel.png) | ![Database](docs/assets/en/database.png) |

The public demo has no password: each visitor works in their own room (see [Public demo](#public-demo-one-room-per-visitor)).

## How to run

1. Create a free project on [Neon](https://neon.tech) and copy the **pooled** connection string (Dashboard → Connect).
2. Copy `.env.example` to `.env` and set `DATABASE_URL`.
3. Install, create the tables and start:

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
python scripts/init_db.py
streamlit run streamlit_app.py
```

`init_db.py` is safe to run again after updating the code: it adds what is missing and keeps the data. If it ever fails on an old database, `python scripts/init_db.py --reset` drops and recreates everything (deletes all data).

In demo mode the app fills each visitor's room by itself. In branch mode (`APP_MODE=branch`), add customers to the shared room with `python scripts/seed_customers.py 50`.

Any PostgreSQL 13+ works; Neon is only what the public demo uses.

**Streamlit Community Cloud:** main file `streamlit_app.py`, Python 3.12, and `DATABASE_URL` in *Secrets* (plus `APP_MODE` and `OPERATOR_PASSWORD` for branch mode).

## Tests

```bash
pytest
```

46 tests. 33 run in memory (scheduling rule, queue manager with fake repositories, customer factory, translations). 13 run the SQL functions, the rooms and the stored cycle against a real PostgreSQL in a throwaway schema; set `TEST_DATABASE_URL` to enable them locally. CI runs all 46 against PostgreSQL 17.

| Scenario | Expected result |
|---|---|
| 4 people 80+, 3 standard, 3 conventional | 80+, 80+, 80+, 80+, standard, standard, conventional |
| An 80+ customer arrives mid-cycle | Called next; the cycle resumes where it stopped |
| 100 standard-priority customers and 1 conventional | The conventional customer is the 3rd call |
| 200 random queues (priority peak) | After the 80+ queue empties, never more than 2 calls in a row without a conventional one |
| Database rejects a call | Customer returns to the front of the queue, counters restored |
| Two counters call the same customer | The second call fails |
| A counter calls while still serving someone | Refused until the service is finished |
| Customers inserted out of order | Loaded in arrival order; only waiting customers |
| Two demo rooms | Neither sees, calls or deletes the other's customers; counter 1 can be busy in both |
| Room idle for 3 hours | Deleted by the cleanup; the `main` room never is |
| App restarts after 2 standard-priority calls | The next call is the conventional customer (cycle read from the database) |
| Two servers call with the same stale cycle | The second call is refused and rolled back |
| Portuguese and English texts | Same keys and placeholders in both; every database error and legal reason has a translation |

## Results

Simulation with 500 customers waiting at the same time (the worst case for starvation), 20 random seeds per scenario, comparing the 2:1 cycle with a strict priority queue (always serve the highest level first). Positions are call numbers; lower is better. Run it with `python scripts/simulate.py`.

| Arrival mix (80+/standard/conventional) | Rule | 1st conventional called at | Avg. conventional position | Avg. standard position | Longest run without a conventional call* |
|---|---|---|---|---|---|
| 15/35/50 (project) | Strict priority | 253 | 376 | 165 | 190 |
| 15/35/50 (project) | **80+ first + 2:1** | **80** | **346** | 208 | **3** |
| 15/70/15 (priority peak) | Strict priority | 424 | 462 | 250 | 366 |
| 15/70/15 (priority peak) | **80+ first + 2:1** | **80** | **194** | 310 | **3** |

\* After the 80+ queue is empty; worst value over the 20 runs. The 3 counts the gap between call numbers, so at most 2 calls go to others in between.

## Analysis

- **Starvation is bounded.** Once nobody aged 80+ is waiting, a conventional customer is called at least every 3 calls, whatever the size of the priority queue. Under strict priority the same customer waited behind up to 366 calls.
- **The first conventional call (~80) is the 80+ queue.** 80+ customers have absolute priority by design, so a conventional customer waits for all of them.
- **The cost falls on standard priority, and it is moderate.** In the project mix their average position goes from 165 to 208; in a priority peak, from 250 to 310. They are still called twice as often as conventional customers.
- **The cycle matters most at peaks.** With 70% standard-priority arrivals, the average conventional position drops from 462 to 194.

## Limitations

- The simulation places all 500 customers in the queue at once; it does not model arrivals over time or service duration.
- The demo has no login. In branch mode, `OPERATOR_PASSWORD` is a single password shared by every counter.
- A demo room lives only as long as the browser session: closing or reloading the tab starts over (by design).
- While a visitor interacts with the call panel it reads the database every 5 s, which keeps the Neon compute awake (at most 15 minutes after the last click).
- An 80+ peak still delays everyone else. That follows the law, but there is no upper limit.
- After Neon suspends the database, the first request takes a little longer while it resumes.

## Future work

- Individual operator login and an audit of who called whom.
- A ticket kiosk or mobile page for customers to join the queue.
- Simulate arrivals over time and report wait in minutes per level.

## What changed after the presentation

The version presented in class is kept unchanged in [original-submission/](original-submission/), with its own README, report, slides and class diagram, all in Portuguese. This version:

- Translates the code, folders and documentation to English, and adds a PT / EN selector to the interface (Portuguese by default, since it is meant for Brazilian bank branches).
- Moves from Supabase to Neon (see [Why Neon instead of Supabase](#why-neon-instead-of-supabase)) and from the Supabase SDK to plain SQL with psycopg.
- Reorganizes the code into layers (`core`, `infra`, `app`) so the pages no longer query the database directly.
- Replaces the operator password of the public demo with one room per visitor (100 customers, reset on F5).
- Stores the 2:1 cycle position in the database, so it survives restarts and is shared by every server.
- Adds the missing customer statuses, sequential ticket numbers, the one-open-service-per-counter index and the average wait computed in SQL.
- Adds integration tests for the SQL functions, CI on GitHub Actions and the simulation script.

## Repository structure

```
.
├── README.md
├── README.pt-BR.md
├── streamlit_app.py        entry point
├── app/                    Streamlit pages, i18n.py (PT/EN texts), static/panel.html
├── bank_queue/
│   ├── core/               models.py, scheduler.py, queue_manager.py
│   ├── infra/              db.py, repository.py
│   └── demo/               customer_factory.py
├── db/                     schema.sql, seed.sql, reset.sql
├── scripts/                init_db.py, seed_customers.py, simulate.py
├── tests/                  unit tests + integration/ (PostgreSQL)
├── docs/
│   ├── architecture.md
│   ├── en/                 report, slides and class diagram (English)
│   ├── pt/                 report, slides and class diagram (Portuguese)
│   └── assets/en, assets/pt  screenshots and GIF in each language
└── original-submission/    version presented in class (Supabase, Portuguese) with its report, slides and diagram
```

## Documentation

- [Architecture](docs/architecture.md)
- [Report](docs/en/report.pdf) ([.docx](docs/en/report.docx)) · [Slides](docs/en/slides.pdf) ([.pptx](docs/en/slides.pptx)) · [Class diagram](docs/en/class-diagram.png) ([.drawio](docs/en/class-diagram.drawio))
- Original submission (Portuguese): [report](original-submission/Documentação/Relatório%20Técnico%20-%20Sistema%20de%20Gerenciamento%20de%20Filas%20Bancárias%202.0.pdf) · [slides](original-submission/Documentação/Projeto_A3_Filas_Bancarias%20-%202.0.pptx) · [class diagram](original-submission/Documentação/Diagrama%20de%20sergio.drawio) · [assignment](original-submission/Documentação/A3%20-%20sergio.pdf)

## Authors

- Alexandre Mascarenhas
- Bruno Da Silva
- Bruno Gomes
- Cauã Praxedes
- Diogo Messias
- Gustavo Ventura
- Tayná Muniz

Originally developed in [Cauapm/A3---Sergio](https://github.com/Cauapm/A3---Sergio). This repository, the translation and the move to Neon are maintained by Bruno Gomes.

## Notes

- All customer names and CPFs are fake, generated with Faker.
- `DATABASE_URL` must stay on the server (`.env` locally, *Secrets* on Streamlit Cloud). Never commit it.
- The public demo uses its own Neon database with demo data only. Each visitor gets a throwaway room.
- Licensed under the [MIT License](LICENSE).
