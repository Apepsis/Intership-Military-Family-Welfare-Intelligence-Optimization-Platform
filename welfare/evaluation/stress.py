"""A stress-test battery for allocation solvers: a set of extreme/edge-case
(d, budget) instances (zero budget, budget far exceeding demand, all-zero
demand, extreme per-group skew, a single scenario row, a negative budget
that MUST be rejected) run against any welfare.model-shaped callable
`fn(d, budget, **kwargs)`. Each scenario carries `expect_error` (True only
for the deliberately-invalid negative-budget case); a scenario that raises
when it should not (or vice versa) is reported as a `mismatch`, not hidden,
consistent with this project's policy of surfacing unfavorable findings.
"""
import numpy as np


def default_stress_scenarios(base_d, base_budget):
    base_d = np.asarray(base_d)
    s, g = base_d.shape
    skewed = np.zeros_like(base_d)
    skewed[:, 0] = base_d.sum(axis=1)  # all demand concentrated in one group
    return {
        "zero_budget": dict(d=base_d, budget=0, expect_error=False),
        "huge_budget": dict(d=base_d, budget=int(base_budget) * 1000 + 1, expect_error=False),
        "zero_demand": dict(d=np.zeros_like(base_d), budget=base_budget, expect_error=False),
        "extreme_skew": dict(d=skewed, budget=base_budget, expect_error=False),
        "single_scenario": dict(d=base_d[:1], budget=base_budget, expect_error=False),
        "tiny_budget": dict(d=base_d, budget=1, expect_error=False),
        "negative_budget_must_be_rejected": dict(d=base_d, budget=-1, expect_error=True),
    }


def run_stress_battery(fn, base_d, base_budget, extra_kwargs=None, scenarios=None):
    """Run every scenario, returning one record per scenario with: whether it
    raised, the exception message if so, the result's status/objective if
    the call returned a welfare.model.Solution-like object (duck-typed via
    getattr, so this also works with plain dict/tuple returns), and
    `mismatch` (True iff raised != expect_error).
    """
    extra_kwargs = extra_kwargs or {}
    scenarios = scenarios or default_stress_scenarios(base_d, base_budget)
    records = {}
    for name, spec in scenarios.items():
        expect_error = spec.get("expect_error", False)
        d, budget = spec["d"], spec["budget"]
        raised, error_message, status, objective = False, None, None, None
        try:
            result = fn(d, budget, **extra_kwargs)
            status = getattr(result, "status", None)
            objective = getattr(result, "objective", None)
        except Exception as e:  # noqa: BLE001 - deliberately broad: this IS the crash-detector
            raised = True
            error_message = f"{type(e).__name__}: {e}"
        records[name] = dict(raised=raised, error_message=error_message, status=status, objective=objective,
                              expect_error=expect_error, mismatch=raised != expect_error)
    return records
