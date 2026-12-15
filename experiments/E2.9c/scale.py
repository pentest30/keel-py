import itertools,time,json
from pathlib import Path
from baseline import verify,OPS
from symbolic import Solver

def bfs(n,budget=2):
 t=time.monotonic();count=0
 for seq in itertools.product(OPS+('BRANCH',),repeat=n):
  if time.monotonic()-t>budget:return dict(status='BUDGET',seconds=time.monotonic()-t,checked=count)
  if 'WRITE_EFFECT' not in seq or 'ACK' not in seq or seq.index('WRITE_EFFECT')>seq.index('ACK') or seq.count('BRANCH')>1:continue
  b=seq.index('BRANCH') if 'BRANCH' in seq else None
  if b is not None and 'READ' not in seq[:b]:continue
  for target in range(b+2,n+1) if b is not None else [None]:
   c=tuple(target if x=='BRANCH' else x for x in seq);count+=1
   if verify(c,1)['valid']:return dict(status='SAT',seconds=time.monotonic()-t,checked=count,code=c)
 return dict(status='UNSAT',seconds=time.monotonic()-t,checked=count)
def smt(n):
 t=time.monotonic();s=Solver(n);s.add(())
 for a in range(n):s.add((a,))
 status,pair=s.next();result=dict(status=status.upper(),seconds=time.monotonic()-t,scenarios=len(s.scenarios))
 if pair:
  c,_=pair;result.update(code=c,bfs_valid=verify(c,1)['valid']);assert result['bfs_valid']
 s.close();return result
if __name__=='__main__':
 out=[]
 for n in range(7,13):
  row=dict(n=n,bfs=bfs(n),smt=smt(n));out.append(row);print(row,flush=True);Path(__file__).with_name('results.json').write_text(json.dumps(out,indent=2))
