"""Scheduling rule: absolute priority for 80+, then a 2:1 anti-starvation cycle.

Pure function, no I/O, so it can be tested and simulated in isolation.
"""
from __future__ import annotations

from collections import deque
from typing import TypeVar

T = TypeVar("T")

# Cycle steps: 0 = priority queue, 1 = conventional queue.
PRIORITY_STEP = 0
CONVENTIONAL_STEP = 1
DEFAULT_LIMITS = (2, 1)  # up to 2 priority calls, then 1 conventional


def schedule_next(
    super_queue: deque[T],
    priority_queue: deque[T],
    conventional_queue: deque[T],
    step: int,
    count: int,
    limits: tuple[int, int] = DEFAULT_LIMITS,
) -> tuple[T | None, deque[T] | None, int, int]:
    """Pop the next customer and return (customer, source_queue, new_step, new_count).

    - The 80+ queue is always served first (FIFO). Serving it leaves the cycle untouched.
    - Otherwise the cycle serves up to limits[0] priority customers, then limits[1]
      conventional ones. An empty queue is skipped so no call is wasted.
    - With every queue empty it returns (None, None, 0, 0) and the cycle restarts.
    """
    if not (super_queue or priority_queue or conventional_queue):
        return None, None, 0, 0

    if super_queue:
        return super_queue.popleft(), super_queue, step, count

    cycle = (priority_queue, conventional_queue)
    for _ in range(2):  # at most one switch: one of the two queues is non-empty
        queue = cycle[step]
        limit = limits[step]
        if count >= limit or not queue:
            step, count = (step + 1) % 2, 0
            continue

        customer = queue.popleft()
        count += 1
        if count >= limit or not queue:
            step, count = (step + 1) % 2, 0
        return customer, queue, step, count

    return None, None, step, count  # unreachable while one of the queues has someone
