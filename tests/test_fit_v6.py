import math
import random

from scripts.fit_v6 import features, fit


def test_fit_recovers_weights():
    rng = random.Random(1)
    true = [0.3, 0.6, 0.0]
    rows = []
    for _ in range(4000):
        x = features(rng.uniform(0.1, 0.9), *(lambda m: (m + 0.01, m - 0.01))(rng.uniform(0.1, 0.9)))
        p = 1 / (1 + math.exp(-sum(t * v for t, v in zip(true, x))))
        rows.append((x, int(rng.random() < p)))
    theta = fit(rows, [0.4, 0.5, 0.9])
    assert abs(theta[0] - 0.3) < 0.15 and abs(theta[1] - 0.6) < 0.15


def test_wide_book_uses_model_only():
    assert features(0.7, 0.9, 0.5)[:2] == [0.0, 0.0]
