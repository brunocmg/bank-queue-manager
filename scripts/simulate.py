"""Compare strict priority with the project's rule (80+ first, then 2:1).

All customers are waiting at the same time (the worst case for starvation).
Positions are call numbers: lower is better.

    python scripts/simulate.py [customers] [runs]
"""
import random
import statistics
import sys
from collections import deque
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from bank_queue.core.models import PriorityLevel
from bank_queue.core.scheduler import schedule_next

SCENARIOS = {
    "15/35/50 (project)": (0.15, 0.35, 0.50),
    "15/70/15 (priority peak)": (0.15, 0.70, 0.15),
}


def arrivals(n: int, weights: tuple[float, ...], seed: int) -> list[PriorityLevel]:
    rng = random.Random(seed)
    return rng.choices(list(PriorityLevel), weights=weights, k=n)


def order_two_to_one(levels: list[PriorityLevel]) -> list[PriorityLevel]:
    queues = {level: deque() for level in PriorityLevel}
    for level in levels:
        queues[level].append(level)
    step = count = 0
    order = []
    while True:
        level, _, step, count = schedule_next(
            queues[PriorityLevel.SUPER], queues[PriorityLevel.PRIORITY], queues[PriorityLevel.CONVENTIONAL], step, count
        )
        if level is None:
            return order
        order.append(level)


def order_strict(levels: list[PriorityLevel]) -> list[PriorityLevel]:
    return sorted(levels)  # stable sort keeps arrival order inside each level


def measure(order: list[PriorityLevel]) -> dict[str, int]:
    def positions(level):
        return [i + 1 for i, x in enumerate(order) if x == level]

    conventional = positions(PriorityLevel.CONVENTIONAL)
    n_super = order.count(PriorityLevel.SUPER)
    gaps = [b - a for a, b in zip(conventional, conventional[1:])]
    return {
        "first_conventional": conventional[0],
        "avg_conventional": statistics.mean(conventional),
        "avg_priority": statistics.mean(positions(PriorityLevel.PRIORITY)),
        # longest run of calls without a conventional one, after the 80+ queue is empty
        "longest_gap": max([conventional[0] - n_super, *gaps]),
    }


def main(customers: int = 500, runs: int = 20) -> None:
    print(f"{customers} customers waiting, {runs} seeds per scenario\n")
    header = f"{'scenario':<26}{'rule':<18}{'1st conv.':>10}{'avg conv.':>11}{'avg prio.':>11}{'worst gap':>11}"
    print(header)
    print("-" * len(header))
    for name, weights in SCENARIOS.items():
        for rule, order_fn in (("strict priority", order_strict), ("80+ first + 2:1", order_two_to_one)):
            results = [measure(order_fn(arrivals(customers, weights, seed))) for seed in range(1, runs + 1)]

            def mean(key):
                return round(statistics.mean(r[key] for r in results))

            worst = max(r["longest_gap"] for r in results)
            print(f"{name:<26}{rule:<18}{mean('first_conventional'):>10}{mean('avg_conventional'):>11}"
                  f"{mean('avg_priority'):>11}{worst:>11}")


if __name__ == "__main__":
    args = [int(a) for a in sys.argv[1:3]]
    main(*args)
