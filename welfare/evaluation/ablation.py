"""A generic ablation-comparison harness: run one baseline configuration and
a named set of variants (each a one-component change from baseline), extract
a metric from each run's result, and report the delta from baseline for
every variant. Intentionally model-agnostic -- it takes a `run` callable and
plain-dict kwargs, so the same harness drives ablations of the optimization,
fairness, forecasting or queueing modules without needing its own copy of
their logic.
"""


def run_ablation(run, baseline_kwargs, variants, metric):
    """`run(**kwargs)` produces one result; `metric(result)` extracts a
    single float from it. `variants` is a dict of variant_name ->
    kwargs_override (merged onto `baseline_kwargs`, one key removed or
    changed at a time, e.g. {"no_fairness_constraint": {"tau": 0.0}}).
    Returns {"baseline": {...}, "variants": {name: {...}}}, each record
    holding the metric value, the delta from baseline (variant - baseline),
    and the relative delta (delta / baseline, None if baseline is 0), so a
    variant that makes things WORSE is reported exactly as plainly as one
    that helps -- this harness never filters or hides an unfavorable result.
    """
    baseline_result = run(**baseline_kwargs)
    baseline_value = metric(baseline_result)
    out = dict(baseline=dict(kwargs=baseline_kwargs, value=baseline_value), variants={})
    for name, override in variants.items():
        kwargs = dict(baseline_kwargs)
        kwargs.update(override)
        result = run(**kwargs)
        value = metric(result)
        delta = value - baseline_value if value is not None and baseline_value is not None else None
        relative = (delta / baseline_value) if delta is not None and baseline_value not in (None, 0) else None
        out["variants"][name] = dict(kwargs=kwargs, value=value, delta=delta, relative_delta=relative)
    return out
