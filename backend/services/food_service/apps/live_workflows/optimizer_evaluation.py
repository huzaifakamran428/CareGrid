"""Independent input-order baseline and lexicographic objective metrics."""
from collections import defaultdict
from time import perf_counter
from .optimizer import plan

def baseline(batches, demands):
    remaining = {i: n for i,n,_,_ in demands}
    out = {}
    for lot, qty, expiry in batches:
        for person, _, ready, _ in demands:
            if ready >= expiry: continue
            take = min(qty, remaining[person])
            if take:
                out[lot,person] = take
                qty -= take
                remaining[person] -= take
    return out

def metrics(batches, demands, matches):
    supplies = {i:(n,t) for i,n,t in batches}
    needs = {i:(n,t,s) for i,n,t,s in demands}
    used, served = defaultdict(int), defaultdict(int)
    ranks = {t:i for i,t in enumerate(sorted({t for _,_,t in batches}))}
    penalty = 0
    for (lot, person), qty in matches.items():
        assert type(qty) is int and qty > 0
        supply, expiry = supplies[lot]
        demand, ready, _ = needs[person]
        assert ready < expiry
        used[lot] += qty
        served[person] += qty
        assert used[lot] <= supply and served[person] <= demand
        penalty += qty*ranks[expiry]
    return dict(portions=sum(used.values()),
                newly_served=sum(not needs[p][2] for p in served),
                reached=len(served), unmet=sum(n for n,_,_ in needs.values())-sum(used.values()),
                expiry_penalty=penalty)

def objective(row):
    return row["portions"], row["newly_served"], -row["expiry_penalty"]

def evaluate(batches, demands):
    results = {}
    for name, algorithm in (("optimizer", plan), ("baseline", baseline)):
        start = perf_counter()
        matches = algorithm(batches, demands)
        elapsed = (perf_counter()-start)*1000
        results[name] = {**metrics(batches,demands,matches), "runtime_ms":round(elapsed,3)}
    assert objective(results["optimizer"]) >= objective(results["baseline"])
    return results

def exhaustive(batches, demands):
    """Small integer oracle; use only tiny fixtures (<=3 per side, <=3 portions)."""
    if len(batches)>3 or len(demands)>3 or any(n>3 for _,n,*_ in batches+demands):
        raise ValueError("Oracle restricted to small test fixtures")
    edges = [(i,p) for i,_,e in batches for p,_,r,_ in demands if r<e]
    supply={i:n for i,n,_ in batches}
    need={p:n for p,n,_,_ in demands}
    chosen={}
    best=(0,0,0)
    def search(index):
        nonlocal best
        if index==len(edges):
            best=max(best,objective(metrics(batches,demands,chosen)))
            return
        i,p=edges[index]
        for qty in range(min(supply[i],need[p])+1):
            if qty: chosen[i,p]=qty
            else: chosen.pop((i,p),None)
            supply[i]-=qty; need[p]-=qty
            search(index+1)
            supply[i]+=qty; need[p]+=qty
        chosen.pop((i,p),None)
    search(0)
    return best
