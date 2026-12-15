import itertools,time,json
from collections import deque
from pathlib import Path
# Each resource has an effect and durable marker. Atomic local commit or split writes.
# Candidate is a sequence of local protocols, one per resource; crash restarts all.
def verify(plan, crashes=1):
 n=len(plan); code=[]
 for j,mode in enumerate(plan):
  code += [(j,'atomic')] if mode==0 else [(j,'effect'),(j,'mark')] if mode==1 else [(j,'mark'),(j,'effect')]
 code += [(-1,'ack')]; end=len(code)
 init=(0,(0,)*n,0,0,False); q=deque([init]); seen={init}; edges=0
 while q:
  pc,e,m,c,a=q.popleft()
  if max(e)>1 or (a and min(e)!=1) or (pc==end and (min(e)!=1 or not a)):return False,len(seen),edges
  if pc==end:continue
  j,op=code[pc]; f=list(e); b=m; k=pc+1; ack=a
  if op=='ack':ack=True
  elif op=='atomic':
   if not (m>>j&1):f[j]+=1;b|=1<<j
  elif pc>0 and code[pc-1][0]==j: # second operation of split protocol, unconditional
   if op=='effect':f[j]+=1
   else:b|=1<<j
  elif m>>j&1:k+=1 # skip entire local protocol if marker exists
  elif op=='effect':f[j]+=1
  else:b|=1<<j
  nxt=[(k,tuple(f),b,c,ack)]
  if c<crashes:nxt.append((end if a else 0,e,m,c+1,a))
  for s in nxt:
   edges+=1
   if s not in seen:seen.add(s);q.append(s)
 return True,len(seen),edges

def run(n):
 # enumerate all candidates, including invalid; symbolic factorization predicts all atomic
 t=time.perf_counter(); winners=[]; states=edges=0
 for p in itertools.product(range(3),repeat=n):
  ok,s,e=verify(p);states+=s;edges+=e
  if ok:winners.append(p)
 elapsed=time.perf_counter()-t
 assert winners==[(0,)*n]
 return dict(resources=n,candidates=3**n,solutions=len(winners),states=states,edges=edges,bfs_ms=elapsed*1000,atomic_states=verify((0,)*n)[1])
if __name__=='__main__':
 rows=[run(n) for n in range(1,9)]; print(json.dumps(rows,indent=2));Path(__file__).with_name('results.json').write_text(json.dumps(rows,indent=2))
