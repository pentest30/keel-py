import itertools,json,time
from collections import deque,Counter
from pathlib import Path
# Generic forward conditional jump, no pattern-specific skip or transaction template.
OPS=('READ','WRITE_EFFECT','WRITE_ID','BEGIN','COMMIT','ACK')
P=('unique','ack_after_effect','terminal_effect','terminal_ack')
def verify(code,crashes=1,idempotent=False):
    n=len(code); initial=(0,0,False,False,None,None,0); q=deque([initial]); prev={initial:None}; bad={}; invalid=False; edges=0
    def witness(s):
        path=[]
        while prev[s] is not None:
            old,op=prev[s];path.append((op,s));s=old
        return list(reversed(path))
    while q:
        s=q.popleft();pc,e,i,a,tx,r,c=s
        for p,fail in zip(P,(e>1,a and e==0,pc==n and e==0,pc==n and not a)):
            if fail and p not in bad:bad[p]=witness(s)
        if pc==n:
            if tx is not None:invalid=True
            continue
        op=code[pc]; z=None; k=pc+1
        if op=='READ':z=(k,e,i,a,tx,i,c)
        elif op=='WRITE_EFFECT':z=(k,(min(1,e+1) if idempotent else e+1) if tx is None else e,i,a,None if tx is None else (tx[0]+1,tx[1]),r,c)
        elif op=='WRITE_ID':z=(k,e,True if tx is None else i,a,None if tx is None else (tx[0],True),r,c)
        elif op=='BEGIN' and tx is None:z=(k,e,i,a,(0,False),r,c)
        elif op=='COMMIT' and tx is not None:z=(k,(min(1,e+tx[0]) if idempotent else e+tx[0]),i or tx[1],a,None,r,c)
        elif op=='ACK':z=(k,e,i,True,tx,r,c)
        elif isinstance(op,int) and r is not None:z=(op if r else k,e,i,a,tx,r,c)
        if z is None:invalid=True;continue
        succ=[(str(op),z)]
        if c<crashes:succ.append(('CRASH',(n if a else 0,e,i,a,None,None,c+1)))
        for label,t in succ:
            edges+=1
            if t not in prev:prev[t]=(s,label);q.append(t)
    return dict(valid=not invalid and not bad,invalid=invalid,violations=bad,states=len(prev),edges=edges)
def main():
    start=time.monotonic(); stats=[]; winners=[]
    # At most one occurrence of each primitive and one forward conditional jump.
    # No ordering constraints. A jump can target any later instruction or end.
    for n in range(1,8):
        counts=Counter(); found=[]
        for subset in itertools.combinations(OPS+('BRANCH',),n):
            for seq in itertools.permutations(subset):
                targets=range(seq.index('BRANCH')+2,n+1) if 'BRANCH' in seq else [None]
                for target in targets:
                    code=tuple(target if x=='BRANCH' else x for x in seq)
                    counts['candidates']+=1
                    # Necessary for successful terminal execution; no imposed order.
                    if not {'WRITE_EFFECT','ACK'}.issubset(code):counts['pruned']+=1;continue
                    r=verify(code);counts['checked']+=1;counts['states']+=r['states'];counts['edges']+=r['edges']
                    if r['valid']:found.append(list(code));counts['valid']+=1
                    elif r['invalid']:counts['invalid']+=1
                    else:counts['rejected']+=1
        stats.append(dict(length=n,**counts));print(stats[-1],flush=True)
        if found:winners=found;break
    assert winners and all(verify(w,2)['valid'] for w in winners)
    out=dict(stats=stats,winners=winners,two_crash_checks=[verify(w,2) for w in winners],seconds=time.monotonic()-start)
    Path(__file__).with_name('results.json').write_text(json.dumps(out,indent=2));print(winners)
if __name__=='__main__':main()
