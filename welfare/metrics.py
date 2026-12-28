"""Metrics are computed from actual min(slots,demand), never solver slack."""
import numpy as np

def evaluate(d,x,budget,tau=0.0,alpha=.90):
    d=np.asarray(d); x=np.asarray(x)
    if d.ndim!=2 or x.shape!=(d.shape[1],) or (x<0).any() or x.sum()>budget:
        raise ValueError("invalid allocation")
    served=np.minimum(d,x)
    totals=d.sum(axis=1); served_total=served.sum(axis=1)
    losses=totals-served_total
    valid=d>0
    ratio=np.divide(served,d,out=np.full(d.shape,np.nan),where=valid)
    mincov=np.array([float(np.min(row[mask])) if mask.any() else np.nan for row,mask in zip(ratio,valid)])
    group_total=d.sum(axis=0)
    group_rate=np.divide(served.sum(axis=0),group_total,out=np.full(group_total.shape,np.nan),where=group_total>0)
    group_valid=group_rate[np.isfinite(group_rate)]
    # Empirical CVaR via fractional tail weights, valid even with ties.
    q=(1-alpha)*len(losses); k=int(np.floor(q))
    ordered=np.sort(losses)[::-1]
    tail=(ordered[:k].sum()+(q-k)*ordered[k] if k<len(ordered) else ordered.sum())/q
    nonempty=np.isfinite(mincov)
    return {
        "mean_served":float(served_total.mean()),
        "mean_unserved":float(losses.mean()),
        "utilization":float(served_total.mean()/budget) if budget else None,
        "overall_coverage":float(served.sum()/d.sum()) if d.sum() else None,
        "worst_group_coverage":float(group_valid.min()) if len(group_valid) else None,
        "group_coverage_gap":float(group_valid.max()-group_valid.min()) if len(group_valid) else None,
        "mean_scenario_min_coverage":float(mincov[nonempty].mean()) if nonempty.any() else None,
        "min_scenario_coverage":float(mincov[nonempty].min()) if nonempty.any() else None,
        "violation_rate":float((mincov[nonempty]<tau-1e-9).mean()) if nonempty.any() else None,
        "cvar_unserved":float(tail),
        "group_coverage":[float(v) if np.isfinite(v) else None for v in group_rate],
    }

def paired_ci(a,b,seed=123,n_boot=1000):
    delta=np.asarray(a,dtype=float)-np.asarray(b,dtype=float)
    if delta.ndim!=1 or len(delta)==0: raise ValueError("invalid paired sample")
    rng=np.random.default_rng(seed)
    means=np.array([rng.choice(delta,size=len(delta),replace=True).mean() for _ in range(n_boot)])
    return [float(delta.mean()),float(np.quantile(means,.025)),float(np.quantile(means,.975))]
