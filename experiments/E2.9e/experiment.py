"""Finite CSP factorization: conservative dependency hypergraph, exact differential oracle."""
import itertools,json
from pathlib import Path
from dataclasses import dataclass
@dataclass(frozen=True)
class Factor:
 name:str
 scope:tuple
 predicate:object

def components(n,factors):
 groups=[{i} for i in range(n)]
 for f in factors:
  hit=[g for g in groups if g.intersection(f.scope)]
  if hit:
   groups=[g for g in groups if g not in hit]+[set().union(*hit)]
 return sorted(tuple(sorted(g)) for g in groups)

def solve(n,fs,domain):
 def search(g,local):
  out=[]; count=0
  for vals in itertools.product(domain,repeat=len(g)):
   count+=1; a=dict(zip(g,vals))
   if all(f.predicate(*(a[i] for i in f.scope)) for f in local):out.append(vals)
  return out,count
 full,c=search(tuple(range(n)),fs); gs=components(n,fs); parts=[]; cost=0
 for g in gs:
  p,k=search(g,[f for f in fs if set(f.scope)<=set(g)]);parts.append(p);cost+=k
 reconstructed=set()
 for combo in itertools.product(*parts):
  a={i:v for g,vals in zip(gs,combo) for i,v in zip(g,vals)};reconstructed.add(tuple(a[i] for i in range(n)))
 assert reconstructed==set(full)
 return dict(groups=gs,exhaustive=c,factorized=cost,solutions=len(full),equal=True)

# Modes: 0 atomic local, 1 durable idempotent, 2 unsafe split.
# Constraints below are declared abstractions, not extracted or verified runtime semantics.
def cases(n):
 local=[Factor('local reliability',(i,),lambda x:x!=2) for i in range(n)]
 return {
 'D1 independent':local,
 'D2 ordering interface':local+[Factor('order-compatible',(0,1),lambda a,b:a==0 or b==1)],
 'D3 shared invariant':local+[Factor('shared budget',(1,2,3),lambda a,b,c:a+b+c<=1)],
 'D4 common transaction':local+[Factor('transaction compatibility',(0,1,2),lambda *x:all(v==0 for v in x))],
 'D5 broker':local+[Factor('publication compatibility',(3,4),lambda a,b:a==b)],
 'D6 compensation':local+[Factor('compensation compatibility',(0,2,4),lambda a,b,c:a==c or b==0)],
 'D7 concurrent access':local+[Factor('shared access compatibility',(i,i+1),lambda a,b:a==0 or b==0) for i in range(n-1)],
 'D8 unsatisfiable':local+[Factor('impossible',(0,1),lambda a,b:a==2 and b==2)],
 'D9 combined':local+[Factor('shared',(0,1),lambda a,b:a==b),Factor('bridge',(1,2),lambda a,b:a!=b),Factor('other',(4,5),lambda a,b:a==b)]}
if __name__=='__main__':
 rows={name:solve(8,fs,range(3)) for name,fs in cases(8).items()}
 # Negative control: omit a genuine cross-component factor.
 fs=cases(8)['D2 ordering interface']; assert solve(8,fs[:-1],range(3))['solutions']>rows['D2 ordering interface']['solutions']
 # E2.9d exact baseline, using original BFS for local verdicts and global oracle.
 from baseline import verify
 baseline=[Factor('BFS local',(i,),lambda x:verify((x,))[0]) for i in range(8)]
 r=solve(8,baseline,range(3)); actual={p for p in itertools.product(range(3),repeat=8) if verify(p)[0]};assert actual=={(0,)*8} and r['solutions']==1
 rows['E2.9d baseline']=r
 Path(__file__).with_name('results.json').write_text(json.dumps(rows,indent=2));print(json.dumps(rows,indent=2))
