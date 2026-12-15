import json,itertools
from pathlib import Path
from collections import deque
from baseline import P,verify
ROOT=Path(__file__).parent
W=json.loads((ROOT/'baseline_results.json').read_text())['winners']
# shared durable effect count, identity, acknowledged delivery; per-worker pc, pending tx, read, crash count
# concurrent workers represent duplicate deliveries of the SAME logical operation.
def explore(code,workers=1,own=False,atomic=True,unique=False,idempotent=False,lost_ack=False):
 n=len(code); init=(0,False,False,tuple((0,None,None,0) for _ in range(workers))); q=deque([init]); prev={init:None}; bad={}; invalid=False; graph={}; terminals=set()
 def trace(s):
  out=[]
  while prev[s] is not None:
   old,label=prev[s];out.append([label,s]);s=old
  return out[::-1]
 while q:
  s=q.popleft();e,i,a,ws=s; terminal=all(w[0]==n for w in ws); graph[s]=set()
  if terminal: terminals.add(s)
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
    graph[s].add(t)
    if t not in prev:prev[t]=(s,f'w{j}:{label}');q.append(t)
 # A finite graph has universal termination iff no reachable nonterminal deadlock or cycle.
 from collections import Counter
 indegree=Counter({s:0 for s in graph})
 for ts in graph.values():
  for t in ts: indegree[t]+=1
 queue=deque(s for s in graph if indegree[s]==0); removed=0
 while queue:
  s=queue.popleft();removed+=1
  for t in graph[s]:
   indegree[t]-=1
   if indegree[t]==0:queue.append(t)
 cycle=removed!=len(graph)
 deadlocks=[s for s,ts in graph.items() if not ts and s not in terminals]
 return dict(valid=not invalid and not bad and not cycle and not deadlocks,invalid=invalid,violations=bad,states=len(prev),cycle=cycle,deadlocks=len(deadlocks),edges=sum(map(len,graph.values())))