import json,time
from collections import Counter
from pathlib import Path
from baseline import verify
from search import guided,exhaustive

def replay(code,schedule):
    # Crash before instruction number k in each attempt (zero based).
    pc=e=steps=attempt=0; i=a=False; tx=r=None; n=len(code)
    while True:
        if e>1 or (a and not e): return False
        if pc==n:return bool(e and a and tx is None)
        op=code[pc]; k=pc+1
        if op=='READ': z=(k,e,i,a,tx,i)
        elif op=='WRITE_EFFECT':z=(k,e+(tx is None),i,a,None if tx is None else (tx[0]+1,tx[1]),r)
        elif op=='WRITE_ID':z=(k,e,True if tx is None else i,a,None if tx is None else (tx[0],True),r)
        elif op=='BEGIN' and tx is None:z=(k,e,i,a,(0,False),r)
        elif op=='COMMIT' and tx is not None:z=(k,e+tx[0],i or tx[1],a,None,r)
        elif op=='ACK':z=(k,e,i,True,tx,r)
        elif isinstance(op,int) and r is not None:z=(op if r else k,e,i,a,tx,r)
        else:return False
        if attempt<len(schedule) and steps==schedule[attempt]:
            pc=n if a else 0;tx=r=None;attempt+=1;steps=0
        else:pc,e,i,a,tx,r=z;steps+=1

def schedule_of(path):
    s=[];k=0
    for op,_ in path:
        if op=='CRASH':s.append(k);k=0
        else:k+=1
    return tuple(s)

def run(crashes):
    start=time.perf_counter(); candidates=list(guided()); base=[];states=0
    for c in candidates:
        v=verify(c,crashes);states+=v['states']
        if v['valid']:base.append(c)
    base_time=time.perf_counter()-start
    start=time.perf_counter(); corpus=[]; hits=Counter(); winners=[];checks=visited=replays=0; invalid_only=0
    for c in candidates:
        for s in corpus:
            replays+=1
            if not replay(c,s):hits[s]+=1;break
        else:
            checks+=1;v=verify(c,crashes);visited+=v['states']
            if v['valid']:winners.append(c);continue
            if not v['violations']:invalid_only+=1
            for path in v['violations'].values():
                s=schedule_of(path)
                assert len(s)<=crashes and not replay(c,s),(c,s)
                if s not in corpus:corpus.append(s)
    elapsed=time.perf_counter()-start
    assert set(base)==set(winners)
    return dict(crashes=crashes,candidates=len(candidates),baseline_bfs=len(candidates),baseline_states=states,baseline_seconds=base_time,cegis_bfs=checks,cegis_states=visited,cegis_seconds=elapsed,replay_calls=replays,filtered=len(candidates)-checks,invalid_only=invalid_only,learned=[dict(schedule=s,filtered=hits[s]) for s in corpus],winners=len(winners),equal=True)
if __name__=='__main__':
    results=[run(k) for k in range(3)]
    print(json.dumps(results,indent=2));Path(__file__).with_name('results.json').write_text(json.dumps(results,indent=2))
