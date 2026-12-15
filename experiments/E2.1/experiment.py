"""Bounded explicit-state interpreter; no messaging pattern names in transition rules."""
import json
from collections import deque
from itertools import permutations
from pathlib import Path
# State: pc, durable effect count, durable identity, ack, transaction writes,
# read register, crash count. One delivery, at most one crash and restart.
# ACK is durable; after crash an acknowledged delivery cannot restart.
INITIAL=(0,0,False,False,None,False,0)
PROPS=('unique_effect','ack_after_effect','recovery_after_one_crash')
def explore(program):
    q=deque([(INITIAL,[])]); seen={INITIAL}; witnesses={}; edges=0; depth=0
    while q:
        s,t=q.popleft(); pc,e,i,a,tx,r,c=s; depth=max(depth,len(t))
        def fail(p): witnesses.setdefault(p,t)
        if e>1: fail(PROPS[0])
        if a and not e: fail(PROPS[1])
        if pc==len(program) and not e: fail(PROPS[2])
        successors=[]
        if pc<len(program):
            op=program[pc]; n=pc+1
            if op=='BEGIN' and tx is None: successors.append((op,(n,e,i,a,(0,False),r,c)))
            elif op=='READ_ID': successors.append((op,(n,e,i,a,tx,i,c)))
            elif op=='SKIP_IF_ID': successors.append((op,(program.index('ACK') if r else n,e,i,a,tx,r,c)))
            elif op=='WRITE_EFFECT': successors.append((op,(n,e+1 if tx is None else e,i,a,None if tx is None else (tx[0]+1,tx[1]),r,c)))
            elif op=='WRITE_ID': successors.append((op,(n,e,True if tx is None else i,a,None if tx is None else (tx[0],True),r,c)))
            elif op=='COMMIT' and tx is not None: successors.append((op,(n,e+tx[0],i or tx[1],a,None,r,c)))
            elif op=='ACK' and tx is None: successors.append((op,(n,e,i,True,tx,r,c)))
            elif op=='ACK' and tx is not None: successors.append((op,(n,e,i,True,tx,r,c)))
            else: raise ValueError((op,s))
        if c==0 and pc<len(program): successors.append(('CRASH_RESTART',(len(program) if a else 0,e,i,a,None,False,1)))
        for op,z in successors:
            edges+=1
            if z not in seen: seen.add(z);q.append((z,t+[{'op':op,'before':s,'after':z}]))
    return dict(verdict={p:'REJECTED' if p in witnesses else 'VERIFIED_IN_MODEL' for p in PROPS},states=len(seen),edges=edges,max_depth=depth,witnesses=witnesses)
BASE=['READ_ID','SKIP_IF_ID','BEGIN','WRITE_EFFECT','WRITE_ID','COMMIT','ACK']
CASES={'atomic':BASE,'split':['READ_ID','SKIP_IF_ID','WRITE_EFFECT','WRITE_ID','ACK'],'early_ack':['ACK','BEGIN','WRITE_EFFECT','WRITE_ID','COMMIT'],'no_identity':['WRITE_EFFECT','ACK'],'identity_first':['READ_ID','SKIP_IF_ID','WRITE_ID','WRITE_EFFECT','ACK']}
def main():
    results={k:explore(v) for k,v in CASES.items()}
    expected={'atomic':[], 'split':['unique_effect'], 'early_ack':['ack_after_effect','recovery_after_one_crash'],'no_identity':['unique_effect'],'identity_first':['ack_after_effect','recovery_after_one_crash']}
    for k,r in results.items(): assert r['verdict']=={p:'REJECTED' if p in expected[k] else 'VERIFIED_IN_MODEL' for p in PROPS},(k,r['verdict'])
    # Enumerate all orderings of writes and ACK, with optional transaction around writes.
    candidates=[]
    for order in permutations(['WRITE_EFFECT','WRITE_ID','ACK']):
        for atomic in (False,True):
            body=list(order)
            if atomic:
                lo=min(body.index('WRITE_EFFECT'),body.index('WRITE_ID')); hi=max(body.index('WRITE_EFFECT'),body.index('WRITE_ID'))
                body=body[:lo]+['BEGIN']+body[lo:hi+1]+['COMMIT']+body[hi+1:]
            # duplicate branch must jump to ACK outside transaction; exclude ACK inside tx
            if atomic and body.index('BEGIN')<body.index('ACK')<body.index('COMMIT'):continue
            # ACK first is not a meaningful duplicate branch target (would loop); use no branch for those cases
            program=(['READ_ID','SKIP_IF_ID'] if body.index('ACK')>body.index('WRITE_ID') and body.index('ACK')>body.index('WRITE_EFFECT') else [])+body
            r=explore(program);candidates.append(dict(program=program,**r))
    out=dict(cases=results,candidates=candidates,valid=sum(all(v=='VERIFIED_IN_MODEL' for v in r['verdict'].values()) for r in candidates))
    Path('results.json').write_text(json.dumps(out,indent=2));print({k:(r['verdict'],r['states']) for k,r in results.items()});print('candidates',len(candidates),'valid',out['valid'])
if __name__=='__main__':main()
