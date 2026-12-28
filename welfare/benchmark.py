"""Reproducible static capacity experiments, heldout metrics and Pareto figures."""
import argparse, csv, json, platform, time
from pathlib import Path
import numpy as np
import scipy
from .data import synthetic,load_panel,split_panel
from .model import allocate_baseline,greedy,solve,coverage_lower_bounds
from .metrics import evaluate,paired_ci

def dump(path,obj):
    path.write_text(json.dumps(obj,indent=2,allow_nan=False)+"\n",encoding="utf-8")

def run_case(train,test,groups,budget,label,threshold=.30,seed=1,crosscheck=True):
    policies=[allocate_baseline(train,budget,"equal"),allocate_baseline(train,budget,"proportional"),greedy(train,budget)]
    for mode in ("expected","robust"):
        policies.append(greedy(train,budget,threshold,mode))
    if crosscheck:
        policies.append(solve(train,budget,objective="mean",time_limit=20))
        for mode in ("expected","robust"):
            policies.append(solve(train,budget,threshold,mode,time_limit=20))
        policies.append(solve(train,budget,0,"none","cvar",time_limit=20))
        policies.append(solve(train,budget,0,"none","worst",time_limit=20))
    baseline=policies[1].slots
    base_test=np.minimum(test,baseline).sum(axis=1)
    out=[]
    for policy in policies:
        row={"case":label,"seed":seed,"budget":budget,"method":policy.name,"status":policy.status,"time_s":policy.seconds,"mip_gap":policy.gap,"solver_objective":policy.objective,"slots":None if policy.slots is None else policy.slots.tolist(),"groups":groups,"threshold":threshold}
        if policy.slots is not None:
            row["train"]=evaluate(train,policy.slots,budget,threshold)
            row["test"]=evaluate(test,policy.slots,budget,threshold)
            row["paired_mean_served_vs_proportional_ci"]=paired_ci(np.minimum(test,policy.slots).sum(axis=1),base_test,seed)
        out.append(row)
    # Compare independent MILP and the analytical separable method for identical objectives.
    for mode in ("none","expected","robust"):
        a=next((r for r in out if r["method"]=="greedy_"+mode),None)
        b=next((r for r in out if r["method"]=="milp_"+mode+"_mean"),None)
        if a and b and b["status"]=="optimal":
            if a["status"]!="optimal" or abs(a["train"]["mean_served"]-b["train"]["mean_served"])>1e-5:
                raise AssertionError("independent solution mismatch")
    frontier=[]
    for tau in np.linspace(0,1,21):
        for mode in ("expected","robust"):
            sol=greedy(train,budget,float(tau),mode)
            row={"case":label,"seed":seed,"budget":budget,"mode":mode,"tau":float(tau),"status":sol.status}
            if sol.slots is not None:
                row.update({"train":evaluate(train,sol.slots,budget,float(tau)),"test":evaluate(test,sol.slots,budget,float(tau))})
            frontier.append(row)
    return out,frontier

def main():
    p=argparse.ArgumentParser(); p.add_argument("--panel",type=Path);p.add_argument("--out",type=Path,default=Path("results/synthetic"));p.add_argument("--seeds",type=int,default=5);p.add_argument("--threshold",type=float,default=.30);p.add_argument("--quick",action="store_true");args=p.parse_args()
    if not 0<=args.threshold<=1 or args.seeds<1: raise ValueError("invalid settings")
    args.out.mkdir(parents=True,exist_ok=True); all_rows=[];all_front=[]
    setup={"python":platform.python_version(),"numpy":np.__version__,"scipy":scipy.__version__,"system":platform.platform(),"threshold":args.threshold,"seeds":args.seeds,"quick":args.quick}
    if args.panel:
        dates,groups,a=load_panel(args.panel);train,val,test=split_panel(a)
        setup.update({"dataset":str(args.panel),"train_dates":[dates[0],dates[len(train)-1]],"validation_dates":[dates[len(train)],dates[len(train)+len(val)-1]],"test_dates":[dates[-len(test)],dates[-1]],"observed_requests":int(a.sum()),"n_groups":len(groups),"validation_note":"reserved, not used for parameter selection in this run"})
        for frac in (.55,.8,1.):
            B=int(np.floor(frac*train.sum(axis=1).mean()))
            rows,fr=run_case(train,test,groups,B,"observed",args.threshold,1,crosscheck=frac==.8)
            all_rows+=rows;all_front+=fr
    else:
        groups=[f"G{i+1}" for i in range(6)]
        for seed in range(args.seeds):
            for regime in ("poisson","overdispersed","correlated"):
                train=synthetic(80 if args.quick else 120,1000+seed,regime)
                for test_regime in (regime,"shift"):
                    test=synthetic(160 if args.quick else 400,2000+seed,test_regime)
                    for frac in ((.8,) if args.quick else (.55,.8,1.)):
                        B=int(np.floor(frac*train.sum(axis=1).mean()))
                        # MILP verification on one seed, matched/no-shift case, medium budget.
                        verify=(seed==0 and regime==test_regime and frac==.8)
                        rows,fr=run_case(train,test,groups,B,f"{regime}_to_{test_regime}",args.threshold,seed,verify)
                        all_rows+=rows;all_front+=fr
    dump(args.out/"metadata.json",setup);dump(args.out/"results.json",all_rows);dump(args.out/"frontier.json",all_front)
    fields=["case","seed","budget","method","status","time_s","mip_gap","mean_served","mean_unserved","utilization","overall_coverage","worst_group_coverage","group_coverage_gap","mean_scenario_min_coverage","min_scenario_coverage","violation_rate","cvar_unserved"]
    with (args.out/"metrics.csv").open("w",newline="",encoding="utf-8") as f:
        w=csv.DictWriter(f,fieldnames=fields,extrasaction="ignore");w.writeheader()
        for r in all_rows: w.writerow({**r,**r.get("test",{})})
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    case=all_front[0]["case"];seed=all_front[0]["seed"]
    budgets=sorted({r["budget"] for r in all_front if r["case"]==case and r["seed"]==seed})
    b=budgets[len(budgets)//2]
    plt.figure(figsize=(8,5))
    for mode in ("expected","robust"):
        q=[r for r in all_front if r["case"]==case and r["seed"]==seed and r["budget"]==b and r["mode"]==mode and "test" in r]
        if q: plt.plot([r["test"]["worst_group_coverage"] for r in q],[r["test"]["utilization"] for r in q],".-",label=mode)
    plt.xlabel("Worst group heldout coverage (ratio of sums)");plt.ylabel("Heldout slot utilization")
    plt.title(f"Fairness / efficiency trade-off: {case}, budget={b}");plt.grid(alpha=.2);plt.legend();plt.tight_layout();plt.savefig(args.out/"frontier.png",dpi=160);plt.close()
    print(f"{len(all_rows)} policy runs; {len(all_front)} frontier configurations; {sum(r['slots'] is None for r in all_rows)} infeasible or unavailable policies")
    return 0
if __name__=="__main__": raise SystemExit(main())
