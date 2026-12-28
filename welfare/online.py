"""Sequential batch allocation: additional experiment, NOT an exact reproduction of PPA.
Group-level batches arrive once per day, in simulated order. Historical data provide
daily counts only; arrival orders are hypothetical. All policies see same demand/order.
"""
import argparse,json
from pathlib import Path
import numpy as np
from .data import synthetic,load_panel,split_panel
from .model import greedy
from .metrics import evaluate

def allocate_online(demand,order,budget,forecast,mode,guard=.30):
    d=np.asarray(demand,dtype=int); forecast=np.asarray(forecast,dtype=float)
    order=np.asarray(order,dtype=int)
    if d.ndim!=1 or forecast.shape!=d.shape or (d<0).any() or (forecast<0).any() or sorted(order.tolist())!=list(range(len(d))) or budget<0:
        raise ValueError("invalid sequential instance")
    if mode not in ("fcfs","projected_proportional","guardrail"):
        raise ValueError("unknown policy")
    if not 0<=guard<=1: raise ValueError("invalid guard")
    allocation=np.zeros_like(d);remaining=int(budget)
    for i,g in enumerate(order):
        current=int(d[g]); future=order[i+1:]
        # Forecasts for future batches only; no future realized demand is used.
        if mode=="fcfs" or not len(future):
            amount=min(current,remaining)
        else:
            predicted=float(forecast[future].sum())
            projected=remaining*current/(current+predicted) if current+predicted else 0.
            amount=min(current,remaining,int(np.floor(projected+1e-9)))
            if mode=="guardrail":
                reserve=min(remaining,int(np.ceil(guard*predicted)))
                amount=min(amount,remaining-reserve)
        allocation[g]=max(0,amount);remaining-=int(allocation[g])
    assert (allocation<=d).all() and allocation.sum()<=budget
    return allocation

def panel_metrics(d,served,b):
    ratios=np.divide(served,d,out=np.full(d.shape,np.nan),where=d>0)
    minratio=np.array([np.min(r[np.isfinite(r)]) if np.isfinite(r).any() else np.nan for r in ratios])
    gt=d.sum(axis=0)
    gr=np.divide(served.sum(axis=0),gt,out=np.full(gt.shape,np.nan),where=gt>0)
    return {"mean_served":float(served.sum(axis=1).mean()),"mean_utilization":float(served.sum(axis=1).mean()/b) if b else None,
            "worst_group_coverage":float(np.nanmin(gr)) if np.isfinite(gr).any() else None,
            "mean_ex_post_min_fill":float(np.nanmean(minratio)) if np.isfinite(minratio).any() else None,
            "minimum_ex_ante_group_fill":float(np.nanmin(np.nanmean(ratios,axis=0))) if np.isfinite(ratios).any() else None,
            "mean_gap_to_clairvoyant_served_oracle":float((np.minimum(d.sum(axis=1),b)-served.sum(axis=1)).mean())}

def run(train,test,budget,seed=5):
    forecast=train.mean(axis=0)
    rng=np.random.default_rng(seed)
    orders=[rng.permutation(test.shape[1]) for _ in test]
    outputs={}
    for mode in ("fcfs","projected_proportional","guardrail"):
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
