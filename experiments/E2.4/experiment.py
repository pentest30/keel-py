import json,itertools
from pathlib import Path
from collections import deque
from baseline import P,verify
ROOT=Path(__file__).parent
W=json.loads((ROOT/'baseline_results.json').read_text())['winners']
# shared durable effect count, identity, acknowledged delivery; per-worker pc, pending tx, read, crash count
# concurrent workers represent duplicate deliveries of the SAME logical operation.
def explore(code,workers=1,own=False,atomic=True,unique=False,idempotent=False,lost_ack=False):
 n=len(code); init=(0,False,False,tuple((0,None,None,0) for _ in range(workers))); q=deque([init]); prev={init:None}; bad={}; invalid=False
 def trace(s):
  out=[]
  while prev[s] is not None:
   old,label=prev[s];out.append([label,s]);s=old
  return out[::-1]
 while q:
  s=q.popleft();e,i,a,ws=s; terminal=all(w[0]==n for w in ws)
  for p,f in zip(P,(e>1,a and e==0,terminal and e==0,terminal and not a)):
   if f and p not in bad:bad[p]=trace(s)
  for j,(pc,tx,r,c) in enumerate(ws):
   if pc==n:
    invalid |= tx is not None;continue
   op=code[pc];k=pc+1; opts=[]; E,I,A=e,i,a; T,R=tx,r
   def effect(x,d):return min(1,x+d) if idempotent else x+d
   if op=='READ':R=i or bool(own and tx and tx[1])
   elif op=='BEGIN' and tx is None:T=(0,False)
   elif op=='WRITE_EFFECT':
    if tx is None or not atomic:E=effect(e,1)
    else:T=(tx[0]+1,tx[1])
   elif op=='WRITE_ID':
    if tx is None or not atomic:I=True
    else:T=(tx[0],True)
   elif op=='COMMIT' and tx is not None:
    if unique and atomic and tx[1] and i:
     # conflict aborts entire transaction; handler restarts once, then reads committed id
     k=0;R=None
    else:E=effect(e,tx[0]);I=i or tx[1]
    T=None
   elif op=='ACK':A=True
   elif isinstance(op,int) and r is not None:k=op if r else k
   else:invalid=True;continue
   opts.append((str(op),E,I,A,(k,T,R,c)))
   if c<1:opts.append(('CRASH',e,i,a,(n if a else 0,None,None,c+1)))
   if op=='ACK' and lost_ack and c<1:opts.append(('ACK_LOST_REDELIVER',e,i,a,(0,None,None,c+1)))
   for label,E,I,A,w in opts:
    nw=list(ws);nw[j]=w;t=(E,I,A,tuple(nw))
    if t not in prev:prev[t]=(s,f'w{j}:{label}');q.append(t)
 return dict(valid=not invalid and not bad,invalid=invalid,violations=bad,states=len(prev))
H={'baseline':{},'read_own_writes':{'own':True},'two_workers':{'workers':2},'non_atomic':{'atomic':False},'ack_lost':{'lost_ack':True},'two_workers_unique':{'workers':2,'unique':True,'own':True},'idempotent_non_atomic':{'idempotent':True,'atomic':False},'two_workers_idempotent':{'workers':2,'idempotent':True}}
rows={h:[explore(w,**kw) for w in W] for h,kw in H.items()}
assert all(r['valid']==verify(w)['valid'] for w,r in zip(W,rows['baseline']))
# resynthesis over same bounded grammar for idempotent effects without atomicity
ops=('READ','WRITE_EFFECT','WRITE_ID','BEGIN','COMMIT','ACK','BRANCH'); found=[]; checked=0
for n in range(1,8):
 for seq in itertools.permutations(ops,n):
  if not {'WRITE_EFFECT','ACK'}.issubset(seq):continue
  for target in (range(seq.index('BRANCH')+2,n+1) if 'BRANCH' in seq else [None]):
   code=tuple(target if x=='BRANCH' else x for x in seq);checked+=1
   if explore(code,idempotent=True,atomic=False,workers=2,lost_ack=True)['valid']:found.append(code)
 if found:break
out={'programs':W,'hypotheses':H,'results':rows,'resynthesis':{'checked':checked,'minimal_length':n,'winners':found}}
(ROOT/'results.json').write_text(json.dumps(out,indent=2))
for h,rs in rows.items():print(h,sum(r['valid'] for r in rs),sum(r['states'] for r in rs))
print('resynthesis',out['resynthesis'])
