import json,time
from pathlib import Path
from baseline import verify
from search import guided

def canonical(c):
    # Adjacent writes strictly inside a straight-line transaction. No jump
    # may enter the transaction interior (including the second write).
    if 'BEGIN' not in c or 'COMMIT' not in c:return c
    b,k=c.index('BEGIN'),c.index('COMMIT')
    if b>=k:return c
    if any(isinstance(x,int) for x in c[b+1:k]):return c
    if any(isinstance(x,int) and b<x<=k for x in c):return c
    for j in range(b+1,k-1):
        if c[j:j+2]==('WRITE_ID','WRITE_EFFECT'):
            return c[:j]+('WRITE_EFFECT','WRITE_ID')+c[j+2:]
    return c

def run():
    cs=list(guided()); groups={}
    for c in cs:groups.setdefault(canonical(c),[]).append(c)
    assert all(k in v for k,v in groups.items())
    out=[]
    for n in range(3):
        t=time.perf_counter(); base={c:verify(c,n) for c in cs}; bt=time.perf_counter()-t
        t=time.perf_counter(); reduced={c:verify(c,n) for c in groups}; rt=time.perf_counter()-t
        def sig(v):return (v['valid'],v['invalid'],sorted(v['violations']))
        assert all(sig(base[c])==sig(reduced[k]) for k,g in groups.items() for c in g)
        winners=[c for k,g in groups.items() if reduced[k]['valid'] for c in g]
        assert set(winners)=={c for c,v in base.items() if v['valid']}
        out.append(dict(crashes=n,candidates=len(cs),classes=len(groups),pairs=sum(len(g)==2 for g in groups.values()),winners=len(winners),winning_classes=sum(v['valid'] for v in reduced.values()),baseline_states=sum(v['states'] for v in base.values()),reduced_states=sum(v['states'] for v in reduced.values()),baseline_seconds=bt,reduced_seconds=rt))
    a=('READ','BEGIN','WRITE_EFFECT','WRITE_ID','COMMIT','ACK')
    # Outside transaction, order changes which invariant fails.
    examples=[('WRITE_EFFECT','WRITE_ID','ACK'),('WRITE_ID','WRITE_EFFECT','ACK'),('READ',4,'WRITE_EFFECT','WRITE_ID','ACK'),('READ',4,'WRITE_ID','WRITE_EFFECT','ACK')]
    result=dict(runs=out,examples=[dict(code=c,verdict=verify(c,1)) for c in examples]);Path(__file__).with_name('results.json').write_text(json.dumps(result,indent=2));print(json.dumps(out,indent=2))
if __name__=='__main__':run()
