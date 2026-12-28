"""Synthetic scenarios, public aggregate demand, and holdout splitting."""
from pathlib import Path
import csv
import numpy as np

def synthetic(n, seed, regime="poisson", groups=6):
    if n<1 or groups<2: raise ValueError("invalid dimensions")
    rng=np.random.default_rng(seed)
    mean=np.linspace(9,38,groups)
    if regime=="poisson":
        return rng.poisson(mean,size=(n,groups))
    if regime=="overdispersed":
        return rng.poisson(rng.gamma(3,mean/3,size=(n,groups)))
    if regime=="correlated":
        common=rng.lognormal(-.5*.55**2,.55,size=(n,1))
        return rng.poisson(common*mean)
    if regime=="shift":
        shift=np.linspace(.65,1.7,groups)
        common=rng.lognormal(-.5*.4**2,.4,size=(n,1))
        return rng.poisson(mean*shift*common)
    raise ValueError("unknown regime")

def load_panel(path):
    """Expected CSV: date,group,demand. Each observed date/group appears exactly once."""
    entries={}
    groups=set(); dates=set()
    with Path(path).open(encoding="utf-8",newline="") as f:
        for row in csv.DictReader(f):
            day,group=row["date"],row["group"]
            count=int(row["demand"])
            if count<0 or (day,group) in entries: raise ValueError("invalid/duplicate demand cell")
            entries[day,group]=count; groups.add(group); dates.add(day)
    dates=sorted(dates); groups=sorted(groups)
    if len(dates)<20 or len(groups)<2: raise ValueError("insufficient daily data")
    missing=[(d,g) for d in dates for g in groups if (d,g) not in entries]
    if missing: raise ValueError("panel incomplete; do not silently interpret missing as zero")
    a=np.array([[entries[d,g] for g in groups] for d in dates],dtype=int)
    return dates,groups,a

def split_panel(a, train=.60, validation=.20):
    n=len(a); i=int(n*train); j=int(n*(train+validation))
    if min(i,j-i,n-j)<1: raise ValueError("insufficient data")
    return a[:i],a[i:j],a[j:]
