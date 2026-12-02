"""Create the tables, functions and reference data.

    python scripts/init_db.py           # create what is missing (keeps data)
    python scripts/init_db.py --reset   # drop everything first, then create (DELETES ALL DATA)

Use --reset after pulling a version that changed db/schema.sql.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from dotenv import load_dotenv

from bank_queue.infra.db import apply_schema, create_pool

load_dotenv()

if __name__ == "__main__":
    url = os.getenv("DATABASE_URL")
    if not url:
        sys.exit("Set DATABASE_URL in .env first.")
    reset = "--reset" in sys.argv[1:]
    if reset:
        answer = input("This deletes every customer and service in the database. Type 'reset' to continue: ")
        if answer.strip() != "reset":
            sys.exit("Cancelled.")
    with create_pool(url, max_size=1) as pool:
        files = ("reset.sql", "schema.sql", "seed.sql") if reset else ("schema.sql", "seed.sql")
        apply_schema(pool, files)
    print("Database recreated." if reset else "Schema and reference data applied.")
