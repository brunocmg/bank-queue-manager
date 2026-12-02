# AI assistance

This project used a large language model (LLM) in two different ways, and they are described separately because the share of work was different.

## 1. Version presented in class (`original/`)

The team designed the queue rules, wrote the code and made the technical decisions. The LLM was used the way one would use a tutor or a reviewer, and every suggestion was read, tested and either adapted or discarded by the team.

| Area | How the LLM helped | What stayed with the team |
|---|---|---|
| Concepts | Explaining starvation, weighted round-robin, `collections.deque` complexity, Row Level Security and PostgreSQL transactions | Choosing the rule (80+ absolute priority + 2:1 cycle) and why it differs from the 3:2:1 suggested in the specification |
| Debugging | Interpreting error messages from Supabase and Streamlit | Reproducing the error and changing the code |
| Testing | Suggesting edge cases (priority peak, 80+ arriving mid-cycle, database rejecting a call) | Writing the tests and checking that they pass |
| Documentation | Reviewing the report and the presentation speech | Checking every claim against the code |

## 2. Portfolio version (this repository)

After the presentation, Bruno Gomes used an AI coding assistant (Claude Code) to turn the project into a portfolio piece. Here the assistant wrote most of the changes, directed and reviewed by him:

- Code review of the original version, which found the issues listed in "What changed after the presentation" in the README.
- Translation of the code and docs to English and the new folder structure.
- The move from Supabase to Neon (psycopg repository and `db/schema.sql`).
- The public demo with one database room per visitor, the 2:1 cycle stored in the database and the idle pause of the call panel.
- The integration tests, the CI workflow and `scripts/simulate.py`.
- Drafts of the README, `docs/architecture.md` and this file.

The scheduling rule itself (`bank_queue/core/scheduler.py`) is the team's original logic, translated without changing its behavior; the tests from the original version were ported and still pass.

## How results were checked

- Every number in the README comes from running the tests or `scripts/simulate.py`, not from the model.
- The full test suite, including the SQL functions against PostgreSQL 17, runs on every push (GitHub Actions).
- The app was run end to end (calling, finishing, a busy counter, restarting the demo) before publishing.
- Claims that went beyond the code (such as "production-ready" in the class report) were removed.

## Tools

- <LLM used during the semester, e.g. ChatGPT / Claude>, 2026.2 (version presented in class)
- Claude Code (Anthropic), December 2026 (portfolio version)
