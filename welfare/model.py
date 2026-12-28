"""Integer slot reservations under uncertain demand (finite-scenario model)."""
from dataclasses import dataclass
from time import perf_counter
import heapq
import numpy as np
from scipy.optimize import milp, Bounds, LinearConstraint
from scipy.sparse import coo_matrix

@dataclass
class Solution:
    name: str
    slots: np.ndarray | None
    status: str
    seconds: float
    gap: float | None = None
    objective: float | None = None

def validate(d, budget):
    a = np.asarray(d)
    if a.ndim != 2 or min(a.shape) < 1 or not np.isfinite(a).all() or (a < 0).any() or not np.equal(a, np.floor(a)).all():
        raise ValueError("Demand must be a nonempty matrix of nonnegative integer counts")
    if not isinstance(budget, (int, np.integer)) or budget < 0:
        raise ValueError("Budget must be a nonnegative integer")
    return a.astype(np.int64)

def coverage_lower_bounds(d, tau, mode):
    """Exact per-group minimum reservation for expected/scenario coverage."""
    if not 0 <= tau <= 1:
        raise ValueError("tau must be within [0,1]")
    if mode == "none":
        return np.zeros(d.shape[1], dtype=int)
    if mode == "robust":
        return np.ceil(tau*d.max(axis=0)-1e-9).astype(int)
    if mode != "expected":
        raise ValueError("unknown fairness mode")
    ans = []
    for col in d.T:
        target = tau*col.sum()
        lo, hi = 0, int(col.max())
        while lo < hi:
            mid = (lo+hi)//2
            if np.minimum(col,mid).sum()+1e-8 >= target:
                hi=mid
            else:
                lo=mid+1
        ans.append(lo)
    return np.array(ans,dtype=int)

def allocate_baseline(d,budget,method="proportional"):
    d=validate(d,budget)
    t=perf_counter()
    g=d.shape[1]
    if method not in ("equal","proportional"):
        raise ValueError("unknown baseline")
    w=np.ones(g) if method=="equal" else d.mean(axis=0)
    if w.sum()==0:
        w=np.ones(g)
    raw=budget*w/w.sum()
    x=np.floor(raw).astype(int)
    for idx in np.argsort(-(raw-x),kind="stable")[:budget-x.sum()]:
        x[idx]+=1
    return Solution(method,x,"feasible",perf_counter()-t)

def greedy(d,budget,tau=0.0,mode="none"):
    """Exact marginal-gain solution for separable expected served counts.
    Uses minimum feasible quotas, then allocates by decreasing discrete marginal gain.
    This is exact only for this single-capacity separable model, not general MILP.
    """
    d=validate(d,budget)
    t=perf_counter()
    x=coverage_lower_bounds(d,tau,mode)
    if x.sum()>budget:
        return Solution("greedy_"+mode,None,"infeasible",perf_counter()-t)
    sorted_d=np.sort(d,axis=0)
    n,g=d.shape
    def gain(i):
        return n-np.searchsorted(sorted_d[:,i],x[i],side="right")
    q=[(-gain(i),i) for i in range(g)]
    heapq.heapify(q)
    for _ in range(int(budget-x.sum())):
        neg,i=heapq.heappop(q)
        if neg==0:
            break
        x[i]+=1
        heapq.heappush(q,(-gain(i),i))
    return Solution("greedy_"+mode,x,"optimal",perf_counter()-t,0.,float(np.minimum(d,x).sum(axis=1).mean()))

def solve(d,budget,tau=0.,mode="none",objective="mean",alpha=.90,time_limit=30.):
    """Independent MILP using x integer and y continuous (optimal served=min(x,d)).
    Tail loss CVaR uses eta and scenario excess variables; no probabilistic guarantee.
    """
    d=validate(d,budget)
    if objective not in ("mean","cvar","worst"):
        raise ValueError("unknown objective")
    if not 0<alpha<1:
        raise ValueError("alpha must be in (0,1)")
    t=perf_counter()
    s,g=d.shape
    lower=coverage_lower_bounds(d,tau,mode)
    name=f"milp_{mode}_{objective}"
    if lower.sum()>budget:
        return Solution(name,None,"infeasible",perf_counter()-t)
    # x[0:g], y[g:g+s*g], optional eta/z or worst-served variable
    base=g+s*g
    n=base+(1+s if objective=="cvar" else 1 if objective=="worst" else 0)
    c=np.zeros(n)
    if objective=="mean": c[g:base]=-1/s
    elif objective=="worst":
        c[base]=-1
        # Integer primary objective: any gain of one worst-case served unit dominates
        # the entire secondary mean-served objective (strictly less than one).
        c[g:base]=-1/(s*(budget+1))
    else:
        c[base]=1
        c[base+1:]=1/((1-alpha)*s)
    lb=np.zeros(n); lb[:g]=lower
    ub=np.full(n,np.inf); ub[:g]=budget; ub[g:base]=d.ravel()
    integ=np.zeros(n,dtype=int); integ[:g]=1
    rows=[]; cols=[]; vals=[]; low=[]; high=[]
    def add(pairs,l=-np.inf,u=np.inf):
        k=len(low)
        for j,v in pairs:
            rows.append(k); cols.append(j); vals.append(v)
        low.append(l); high.append(u)
    add([(i,1) for i in range(g)],u=budget)
    for k in range(s):
        ys=[g+k*g+i for i in range(g)]
        for i,j in enumerate(ys):
            add([(j,1),(i,-1)],u=0)
        if objective=="worst":
            add([(base,1)]+[(j,-1) for j in ys],u=0)
        elif objective=="cvar":
            add([(base,1),(base+1+k,1)]+[(j,1) for j in ys],l=float(d[k].sum()))
    if mode=="expected":
        for i in range(g):
            add([(g+k*g+i,1) for k in range(s)],l=float(tau*d[:,i].sum()))
    elif mode=="robust":
        for k in range(s):
            for i in range(g):
                add([(g+k*g+i,1)],l=float(tau*d[k,i]))
    A=coo_matrix((vals,(rows,cols)),shape=(len(low),n)).tocsr()
    res=milp(c,integrality=integ,bounds=Bounds(lb,ub),constraints=LinearConstraint(A,low,high),
             options={"time_limit":float(time_limit),"mip_rel_gap":1e-7})
    statuses={0:"optimal",1:"limit",2:"infeasible",3:"unbounded",4:"error"}
    status=statuses.get(res.status,"error")
    x=None
    if res.x is not None:
        raw=res.x[:g]
        rounded=np.rint(raw).astype(int)
        if np.max(np.abs(raw-rounded))<=1e-5 and (rounded>=lower).all() and rounded.sum()<=budget:
            x=rounded
        else:
            status="invalid_solution"
    gap=getattr(res,"mip_gap",None)
    return Solution(name,x,status,perf_counter()-t,None if gap is None or not np.isfinite(gap) else float(gap),
                    None if x is None else (float(np.minimum(d,x).sum(axis=1).min()) if objective=="worst" else float(-res.fun if objective!="cvar" else res.fun)))
