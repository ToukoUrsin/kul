"""Selective-prediction metrics with bootstrap confidence intervals.

Each item: dict(correct: bool|None, status: 'accept'|'review'|'abstain', score: float)  (higher score = more trusted).
- coverage: share of items accepted
- risk: share of accepted items that are wrong (the "silent error" rate)
- AURC: area under the risk-coverage curve when items are accepted in order of score
"""
import random


def coverage_risk(items):
    acc = [x for x in items if x["status"] == "accept"]
    cov = len(acc) / len(items) if items else 0.0
    wrong = sum(1 for x in acc if not x["correct"])
    return cov, (wrong / len(acc) if acc else 0.0), wrong, len(acc)


def risk_coverage_curve(items):
    xs = sorted(items, key=lambda x: -x["score"])
    out, wrong = [], 0
    for k, x in enumerate(xs, 1):
        wrong += 0 if x["correct"] else 1
        out.append((k / len(xs), wrong / k))
    return out


def aurc(items):
    c = risk_coverage_curve(items)
    return sum(r for _, r in c) / len(c) if c else 0.0


def coverage_at_risk(items, max_risk):
    best = 0.0
    for cov, r in risk_coverage_curve(items):
        if r <= max_risk:
            best = max(best, cov)
    return best


def bootstrap(fn, items, n=2000, seed=0, alpha=0.05):
    rng = random.Random(seed)
    vals = sorted(fn([items[rng.randrange(len(items))] for _ in items]) for _ in range(n))
    return vals[int(alpha / 2 * n)], vals[int((1 - alpha / 2) * n) - 1]


def paired_bootstrap_diff(fn, a, b, n=2000, seed=0, alpha=0.05):
    """a, b: aligned lists (same items, two systems). Returns mean diff fn(a)-fn(b) and its 95% CI."""
    assert len(a) == len(b)
    rng = random.Random(seed)
    d = []
    for _ in range(n):
        idx = [rng.randrange(len(a)) for _ in a]
        d.append(fn([a[i] for i in idx]) - fn([b[i] for i in idx]))
    d.sort()
    return fn(a) - fn(b), (d[int(alpha / 2 * n)], d[int((1 - alpha / 2) * n) - 1])
