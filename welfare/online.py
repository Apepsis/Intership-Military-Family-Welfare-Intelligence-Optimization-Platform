"""Sequential batch allocation: additional experiment, NOT an exact reproduction of PPA.
Group-level batches arrive once per day, in simulated order. Historical data provide
daily counts only; arrival orders are hypothetical. All policies see same demand/order.

Policies (all online: a group's allocation never depends on another group's REALIZED
demand that arrives later in `order`, only on the fixed `forecast` vector and on what has
already been served; see test_no_future_realization_leakage):
  fcfs                    Serve whatever is asked, first-come-first-served, no reservation.
  projected_proportional  Dynamically split remaining budget between the current batch and
                           the (forecast) sum of all future batches, each step.
  guardrail               ("dynamic reservation") projected_proportional plus a shrinking
                           safety reserve: `guard` * forecast-sum-of-future is held back.
  forecast_based          A fixed per-group quota decided ONCE from `forecast` alone (akin
                           to a revenue-management booking limit), never re-adjusted online.
  learning_augmented      A learning-augmented algorithm in the sense of Purohit, Svitkina &
                           Kumar (NeurIPS 2018): a convex blend, controlled by `trust` in
                           [0,1], of the forecast_based "prediction" (consistency: optimal if
                           the forecast is exact) and the FCFS fallback (robustness: bounded
                           worst case however wrong the forecast is). trust=0 reduces exactly
                           to fcfs; trust=1 reduces exactly to forecast_based.
The "static" policy (a single reservation vector fixed before the whole test panel runs,
computed once via welfare.model.greedy on training data) is evaluated separately in run(),
since it operates at the panel level rather than per-arrival.
"""
import argparse,json
from pathlib import Path
import numpy as np
from .data import synthetic,load_panel,split_panel
from .model import greedy
from .metrics import evaluate

def _forecast_quota(forecast,budget):
    """Fixed per-group booking limit from the forecast alone (largest-remainder
    rounding of a proportional split), decided once, independent of any realized demand.
    """
    w=np.asarray(forecast,dtype=float)
    if w.sum()==0: w=np.ones_like(w)
    raw=budget*w/w.sum()
    q=np.floor(raw).astype(int)
    short=int(budget-q.sum())
    if short>0:
        for idx in np.argsort(-(raw-q),kind="stable")[:short]:
            q[idx]+=1
    return q

def allocate_online(demand,order,budget,forecast,mode,guard=.30,trust=.5):
    d=np.asarray(demand,dtype=int); forecast=np.asarray(forecast,dtype=float)
    order=np.asarray(order,dtype=int)
    if d.ndim!=1 or forecast.shape!=d.shape or (d<0).any() or (forecast<0).any() or sorted(order.tolist())!=list(range(len(d))) or budget<0:
        raise ValueError("invalid sequential instance")
    if mode not in ("fcfs","projected_proportional","guardrail","forecast_based","learning_augmented"):
        raise ValueError("unknown policy")
    if not 0<=guard<=1: raise ValueError("invalid guard")
    if not 0<=trust<=1: raise ValueError("invalid trust")
    quota=_forecast_quota(forecast,budget) if mode in ("forecast_based","learning_augmented") else None
    allocation=np.zeros_like(d);remaining=int(budget)
    for i,g in enumerate(order):
        current=int(d[g]); future=order[i+1:]
        # Forecasts for future batches only; no future realized demand is used.
        if mode=="fcfs" or not len(future):
            amount=min(current,remaining)
        elif mode in ("projected_proportional","guardrail"):
            predicted=float(forecast[future].sum())
            projected=remaining*current/(current+predicted) if current+predicted else 0.
            amount=min(current,remaining,int(np.floor(projected+1e-9)))
            if mode=="guardrail":
                reserve=min(remaining,int(np.ceil(guard*predicted)))
                amount=min(amount,remaining-reserve)
        elif mode=="forecast_based":
            amount=min(current,remaining,int(quota[g]))
        else:  # learning_augmented
            predicted_amount=min(current,remaining,int(quota[g]))
            robust_amount=min(current,remaining)
            amount=int(np.floor(trust*predicted_amount+(1-trust)*robust_amount+1e-9))
            amount=min(amount,current,remaining)
        allocation[g]=max(0,amount);remaining-=int(allocation[g])
    assert (allocation<=d).all() and allocation.sum()<=budget
    return allocation

def panel_metrics(d,served,b):
    """`oracle` below is a loose upper bound (min(total demand, budget) per instance,
    ignoring per-group capacity limits a real allocation must respect) standing in for the
    offline-optimal clairvoyant solution, since computing the true per-instance optimum would
    need re-solving welfare.model for every one of the (possibly many) test instances here;
    `regret`/`competitive_ratio` are reported against this bound, so they are conservative
    (regret can only be an overestimate, competitive_ratio an underestimate, of the true
    values against the exact offline optimum).
    """
    ratios=np.divide(served,d,out=np.full(d.shape,np.nan),where=d>0)
    minratio=np.array([np.min(r[np.isfinite(r)]) if np.isfinite(r).any() else np.nan for r in ratios])
    gt=d.sum(axis=0)
    gr=np.divide(served.sum(axis=0),gt,out=np.full(gt.shape,np.nan),where=gt>0)
    oracle=np.minimum(d.sum(axis=1),b)
    served_total=served.sum(axis=1)
    cr=np.divide(served_total,oracle,out=np.ones_like(oracle,dtype=float),where=oracle>0)
    return {"mean_served":float(served.sum(axis=1).mean()),"mean_utilization":float(served.sum(axis=1).mean()/b) if b else None,
            "worst_group_coverage":float(np.nanmin(gr)) if np.isfinite(gr).any() else None,
            "mean_ex_post_min_fill":float(np.nanmean(minratio)) if np.isfinite(minratio).any() else None,
            "minimum_ex_ante_group_fill":float(np.nanmin(np.nanmean(ratios,axis=0))) if np.isfinite(ratios).any() else None,
            "mean_gap_to_clairvoyant_served_oracle":float((oracle-served_total).mean()),
            "mean_regret_vs_oracle":float((oracle-served_total).mean()),
            "mean_competitive_ratio_vs_oracle":float(cr.mean()),
            "worst_case_competitive_ratio_vs_oracle":float(cr.min())}

def run(train,test,budget,seed=5):
    forecast=train.mean(axis=0)
    rng=np.random.default_rng(seed)
    orders=[rng.permutation(test.shape[1]) for _ in test]
    outputs={}
    for mode in ("fcfs","projected_proportional","guardrail","forecast_based","learning_augmented"):
        served=np.array([allocate_online(d,o,budget,forecast,mode) for d,o in zip(test,orders)])
        outputs[mode]=panel_metrics(test,served,budget)
    x=greedy(train,budget).slots
    outputs["static_expected_reservation"]=panel_metrics(test,np.minimum(test,x),budget)
    return outputs

def main():
    p=argparse.ArgumentParser();p.add_argument("--panel",type=Path);p.add_argument("--out",type=Path,default=Path("results/online.json"));args=p.parse_args()
    if args.panel:
        _,_,a=load_panel(args.panel);train,_,test=split_panel(a); label=str(args.panel)
    else:
        train=synthetic(120,33,"correlated");test=synthetic(400,77,"shift");label="synthetic correlated to shift"
    result={"source":label,"order":"random simulated permutation, shared across policies; not measured arrival order","forecast":"training group mean","cases":[]}
    for frac in (.55,.8,1.):
        b=int(frac*train.sum(axis=1).mean())
        result["cases"].append({"budget":b,"policies":run(train,test,b)})
    args.out.parent.mkdir(parents=True,exist_ok=True)
    args.out.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    print(args.out)
if __name__=="__main__":main()
