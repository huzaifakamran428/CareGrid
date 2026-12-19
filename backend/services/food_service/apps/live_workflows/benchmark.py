"""Reproducible, synthetic comparison. Run with python benchmark.py in this directory."""
from random import Random
from statistics import median
from time import perf_counter

if __package__:
    from .optimizer import plan
else:
    from optimizer import plan


def first_come(batches, requests):
    """Process requests and compatible donations in input order, without reassignment."""
    stock = {i: qty for i, qty, _ in batches}
    result = {}
    for person, need, ready, _ in requests:
        for batch, _, deadline in batches:
            if ready < deadline and need and stock[batch]:
                qty = min(need, stock[batch])
                result[batch, person] = qty
                stock[batch] -= qty
                need -= qty
    return result


def totals(x):
    return sum(x.values()), len({p for _, p in x})


def main():
    # One flexible person must leave the later lot for the person arriving at 14:00.
    batches = [(1, 3, 16), (2, 3, 13)]
    requests = [(1, 3, 12, False), (2, 3, 14, False)]
    for solver in (first_come, plan):
        result = solver(batches, requests)
        print(solver.__name__, result, totals(result))
    rng = Random(2026)
    times = []
    metrics = {f: [0, 0] for f in (first_come, plan)}
    for _ in range(100):
        lots = [(i, rng.randint(1, 10), rng.randint(1, 12)) for i in range(12)]
        needs = [(i, rng.randint(1, 5), rng.randint(0, 11), False) for i in range(30)]
        for solver in metrics:
            start = perf_counter()
            result = solver(lots, needs)
            if solver == plan:
                times.append(1000 * (perf_counter()-start))
            metrics[solver] = [a+b for a, b in zip(metrics[solver], totals(result))]
    for solver, values in metrics.items():
        print(solver.__name__, 'portions and recipients summed over 100 rounds:', *values)
    print('Median solver time (ms), excludes database and rendering:', round(median(times), 2))


if __name__ == '__main__':
    main()
