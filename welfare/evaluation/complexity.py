"""Empirical computational-complexity profiling: measure wall-clock time
(and, optionally, peak memory via tracemalloc) of a callable across a sweep
of problem sizes, and fit the empirical growth exponent via log-log linear
regression (time ~ size^k => log(time) = k*log(size) + c). This is an
EMPIRICAL measurement, not a substitute for a theoretical worst-case
complexity analysis (the solvers here are MILPs; HiGHS's branch-and-bound
has no polynomial worst case in general, so an empirical fit reflects
typical behavior on the instances actually tried, not a guarantee) -- that
distinction is documented in each profiled module's own docstring and
restated in EXPERIMENTAL_METHODOLOGY.md.
"""
import time
import tracemalloc

import numpy as np


def profile_runtime(fn, sizes, make_args, n_repeats=3, measure_memory=False):
    """For each `size` in `sizes`, call `make_args(size)` to build the
    arguments, run `fn(*args)` `n_repeats` times, and record the minimum
    wall-clock time (minimum, not mean, is the standard way to reduce
    scheduling-noise bias in microbenchmarks: Python's own `timeit` module
    does the same) and, if `measure_memory`, the peak traced memory of a
    single extra run. Returns a list of records
    {size, seconds, peak_memory_bytes}, one per size.
    """
    records = []
    for size in sizes:
        args = make_args(size)
        times = []
        for _ in range(n_repeats):
            t0 = time.perf_counter()
            fn(*args)
            times.append(time.perf_counter() - t0)
        peak_memory = None
        if measure_memory:
            tracemalloc.start()
            fn(*args)
            _, peak_memory = tracemalloc.get_traced_memory()
            tracemalloc.stop()
        records.append(dict(size=size, seconds=min(times), peak_memory_bytes=peak_memory))
    return records


def fit_power_law(records):
    """Log-log least-squares fit of seconds ~ size^exponent over
    `profile_runtime`'s records (sizes/times with a nonpositive value are
    dropped, since log is undefined there). Returns {exponent,
    exponent_stderr, r_squared, n_points}; `exponent_stderr` is the standard
    error of the slope from the standard simple-linear-regression formula,
    reported so a confidence interval can be built rather than treating the
    point estimate as exact.
    """
    sizes = np.array([r["size"] for r in records], dtype=float)
    times = np.array([r["seconds"] for r in records], dtype=float)
    mask = (sizes > 0) & (times > 0)
    sizes, times = sizes[mask], times[mask]
    if len(sizes) < 3:
        raise ValueError("need at least 3 positive (size, time) points to fit a trend")
    x, y = np.log(sizes), np.log(times)
    n = len(x)
    slope, intercept = np.polyfit(x, y, 1)
    y_hat = slope * x + intercept
    ss_res = float(np.sum((y - y_hat) ** 2))
    ss_tot = float(np.sum((y - y.mean()) ** 2))
    r_squared = 1 - ss_res / ss_tot if ss_tot > 0 else float("nan")
    x_var = np.sum((x - x.mean()) ** 2)
    residual_var = ss_res / (n - 2) if n > 2 else float("nan")
    stderr = float(np.sqrt(residual_var / x_var)) if x_var > 0 and n > 2 else float("nan")
    return dict(exponent=float(slope), exponent_stderr=stderr, r_squared=r_squared, n_points=n)
