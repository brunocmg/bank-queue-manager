import random
from collections import deque

from bank_queue.core.models import PriorityLevel
from bank_queue.core.scheduler import schedule_next

S, P, C = PriorityLevel.SUPER, PriorityLevel.PRIORITY, PriorityLevel.CONVENTIONAL


def drain(levels, step=0, count=0):
    queues = {level: deque() for level in PriorityLevel}
    for i, level in enumerate(levels):
        queues[level].append((level, i))
    order = []
    while True:
        item, _, step, count = schedule_next(queues[S], queues[P], queues[C], step, count)
        if item is None:
            return order
        order.append(item[0])


def test_empty_queues_return_none_and_reset_cycle():
    assert schedule_next(deque(), deque(), deque(), 1, 1) == (None, None, 0, 0)


def test_super_does_not_change_cycle_counters():
    super_q = deque(["s"])
    customer, source, step, count = schedule_next(super_q, deque(["p"]), deque(["c"]), 1, 0)
    assert (customer, step, count) == ("s", 1, 0)
    assert source is super_q


def test_two_to_one_sequence():
    assert drain([P] * 4 + [C] * 2) == [P, P, C, P, P, C]


def test_mixed_example_from_readme():
    # S1, P1 P2 P3, C1 C2  ->  S1 P1 P2 C1 P3 C2
    assert drain([S, P, P, P, C, C]) == [S, P, P, C, P, C]


def test_conventional_is_called_at_least_every_three_calls_after_super_queue():
    rng = random.Random(42)
    for _ in range(200):
        levels = rng.choices(list(PriorityLevel), weights=[0.15, 0.7, 0.15], k=rng.randint(1, 300))
        order = drain(levels)
        rest = order[order.count(S):]
        assert all(level == S for level in order[: order.count(S)])
        conventional_left = rest.count(C)
        since_last = 0
        for level in rest:
            if level == C:
                conventional_left -= 1
                since_last = 0
            else:
                since_last += 1
                if conventional_left:
                    assert since_last <= 2
