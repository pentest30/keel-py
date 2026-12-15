"""Certificate checker: no call to the search algorithm."""
import hashlib,json

def check(m,c):
    h=hashlib.sha256(json.dumps(m,sort_keys=True,separators=(',',':')).encode()).hexdigest()
    if c.get('model_hash')!=h:return False
    s=set(m['states']); i=set(m['initial']); p=set(m['safe']); e={tuple(x) for x in m['edges']}
    if not i or not i<=s or not p<=s or any(a not in s or b not in s for a,b in e):return False
    if c.get('verdict')=='VERIFIED':
        r=set(c.get('closure',[]))
        return i<=r<=s and r<=p and all(a not in r or b in r for a,b in e)
    if c.get('verdict')=='REJECTED':
        t=c.get('trace',[])
        return bool(t) and t[0] in i and t[-1] in s-p and all(x in e for x in zip(t,t[1:]))
    return False
