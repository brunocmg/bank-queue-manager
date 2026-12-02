"""Add fake customers to the queue: python scripts/seed_customers.py [amount]"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from dotenv import load_dotenv

from bank_queue.demo.customer_factory import CustomerFactory
from bank_queue.infra.db import create_pool
from bank_queue.infra.repository import PostgresRepository

load_dotenv()

if __name__ == "__main__":
    amount = int(sys.argv[1]) if len(sys.argv) > 1 else 20
    url = os.getenv("DATABASE_URL")
    if not url:
        sys.exit("Set DATABASE_URL in .env first.")
    with create_pool(url, max_size=1) as pool:
        added = PostgresRepository(pool).add_customers(CustomerFactory().create_many(amount))
    print(f"{added} customers added to the queue.")
