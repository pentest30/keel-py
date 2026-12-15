"""Finite explicit transition systems; safety only."""
from collections import deque
import hashlib,json

def digest(model):
    return hashlib.sha256(json.dumps(model,sort_keys=True,separators=(',',':')).encode()).hexdigest()

def validate(m):
    s=set(m['states'])
    if not s or not m['initial'] or not set(m['initial'])<=s or not set(m['safe'])<=s: raise ValueError('invalid state sets')
    if any(a not in s or b not in s for a,b in m['edges']): raise ValueError('invalid edge')

def solve(m,budget=None):
    validate(m)
    if budget is not None and budget<1: raise ValueError('invalid budget')
    q=deque(m['initial']); paths={s:[s] for s in q}; safe=set(m['safe'])
    def result(v,**kw): return dict(verdict=v,model_hash=digest(m),**kw)
    if budget is not None and len(paths)>budget: return result('UNKNOWN')
    while q:
        a=q.popleft()
        if a not in safe:return result('REJECTED',trace=paths[a])
        for x,b in m['edges']:
            if x==a and b not in paths:
                if budget is not None and len(paths)>=budget:return result('UNKNOWN')
                paths[b]=paths[a]+[b];q.append(b)
    return result('VERIFIED',closure=sorted(paths))
