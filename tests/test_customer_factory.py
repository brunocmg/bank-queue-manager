from datetime import date

from bank_queue.core.models import PriorityLevel
from bank_queue.demo.customer_factory import CustomerFactory


def age(birth: date, today: date) -> int:
    return today.year - birth.year - ((today.month, today.day) < (birth.month, birth.day))


def test_same_seed_same_customers():
    a = [(c.name, c.cpf, c.priority) for c in CustomerFactory(seed=7).create_many(20)]
    b = [(c.name, c.cpf, c.priority) for c in CustomerFactory(seed=7).create_many(20)]
    assert a == b


def test_ages_match_the_legal_category():
    today = date.today()
    for c in CustomerFactory(seed=1).create_many(500):
        years = age(c.birth_date, today)
        if c.priority == PriorityLevel.SUPER:
            assert years >= 80
        elif c.priority == PriorityLevel.CONVENTIONAL:
            assert 18 <= years <= 59
        else:
            assert 18 <= years <= 79


def test_distribution_close_to_15_35_50():
    customers = CustomerFactory(seed=3).create_many(4000)
    share = {level: sum(c.priority == level for c in customers) / len(customers) for level in PriorityLevel}
    assert abs(share[PriorityLevel.SUPER] - 0.15) < 0.03
    assert abs(share[PriorityLevel.PRIORITY] - 0.35) < 0.03
    assert abs(share[PriorityLevel.CONVENTIONAL] - 0.50) < 0.03


def test_spread_arrivals_are_in_order_over_the_period():
    customers = CustomerFactory(seed=5).create_many(100, spread_minutes=60)
    times = [c.arrived_at for c in customers]
    assert times == sorted(times)
    assert 59.9 <= (times[-1] - times[0]).total_seconds() / 60 <= 60.1
