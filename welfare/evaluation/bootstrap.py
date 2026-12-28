"""Bootstrap confidence intervals: i.i.d. resampling (welfare.metrics.paired_ci's
method, appropriate when rows/scenarios are genuinely independent draws) and
the MOVING BLOCK bootstrap (Kunsch, 1989, Annals of Statistics) for series
with temporal dependence, where plain i.i.d. resampling destroys
autocorrelation and systematically UNDERESTIMATES variance -- demonstrated
directly in this module's tests (not merely asserted) by simulating an AR(1)
series with known theoretical variance of the mean and showing the i.i.d.
bootstrap's variance estimate is far too small while the block bootstrap's is
much closer to the truth. Use this for daily/weekly demand panels and
forecasting residuals (both autocorrelated in general); welfare.metrics's
existing i.i.d. paired_ci remains appropriate for genuinely independent
scenario rows (e.g. demand_scenarios, Monte Carlo draws).
"""
import numpy as np


def optimal_block_length(n):
    """A simple cube-root heuristic (L ~ n^(1/3)) block length. This is a
    rule of thumb, not a statistically optimal choice (the latter would need
    estimating the series' own autocovariance structure, e.g. Politis &
    White 2004) -- documented as a limitation here and in LIMITATIONS.md.
    """
    return max(2, int(round(n ** (1 / 3))))


def block_bootstrap_ci(series, statistic=np.mean, block_length=None, n_boot=2000, ci=0.95, seed=0):
    """Moving block bootstrap CI for `statistic` applied to a 1D temporally-
    ordered `series`. Resamples overlapping blocks of length `block_length`
    (default: optimal_block_length(n)) with replacement until the resampled
    series reaches the original length (the last block is truncated if
    block_length does not evenly divide n), computes `statistic` on each
    resample, and returns {point, lo, hi, block_length, n_boot}.
    """
    x = np.asarray(series, dtype=float)
    n = len(x)
    if n < 4:
        raise ValueError("series too short for block bootstrap")
    if not 0 < ci < 1:
        raise ValueError("ci must be in (0,1)")
    L = block_length or optimal_block_length(n)
    if not 1 <= L <= n:
        raise ValueError("block_length must be in [1, n]")
    rng = np.random.default_rng(seed)
    n_blocks = int(np.ceil(n / L))
    stats = np.empty(n_boot)
    for b in range(n_boot):
        starts = rng.integers(0, n - L + 1, size=n_blocks)
        resampled = np.concatenate([x[s:s + L] for s in starts])[:n]
        stats[b] = statistic(resampled)
    alpha = (1 - ci) / 2
    return dict(point=float(statistic(x)), lo=float(np.quantile(stats, alpha)),
                hi=float(np.quantile(stats, 1 - alpha)), block_length=L, n_boot=n_boot)


def iid_bootstrap_ci(series, statistic=np.mean, n_boot=2000, ci=0.95, seed=0):
    """Plain i.i.d. bootstrap CI (same method as welfare.metrics.paired_ci,
    generalized to any statistic), provided here so the two methods can be
    compared side by side on the same series -- appropriate only when each
    element of `series` is genuinely an independent draw.
    """
    x = np.asarray(series, dtype=float)
    n = len(x)
    if n < 2:
        raise ValueError("series too short for bootstrap")
    if not 0 < ci < 1:
        raise ValueError("ci must be in (0,1)")
    rng = np.random.default_rng(seed)
    stats = np.array([statistic(rng.choice(x, size=n, replace=True)) for _ in range(n_boot)])
    alpha = (1 - ci) / 2
    return dict(point=float(statistic(x)), lo=float(np.quantile(stats, alpha)),
                hi=float(np.quantile(stats, 1 - alpha)), n_boot=n_boot)
