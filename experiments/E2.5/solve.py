import itertools,json
from pathlib import Path
from experiment import explore,W
# Fixed environment; costs are static proxies, not measured performance.
rows=[]
for code in W+[ ['WRITE_EFFECT','ACK'] ]:
 for atomic,unique,idem in itertools.product((False,True),repeat=3):
  r=explore(code,workers=2,own=True,lost_ack=True,atomic=atomic,unique=unique,idempotent=idem)
  costs=[len(code),code.count('BEGIN') if atomic else 0,int(unique),int(idem),code.count('WRITE_ID')]
  rows.append(dict(code=code,atomic=atomic,unique=unique,idempotent=idem,cost=costs,**r))
good=[r for r in rows if r['valid']]
def dominates(a,b):return all(x<=y for x,y in zip(a,b)) and a!=b
front=[r for r in good if not any(dominates(q['cost'],r['cost']) for q in good)]
# Regression: a permanent conflict with no read/skip produces a reachable retry cycle.
loop=explore(['BEGIN','WRITE_EFFECT','WRITE_ID','COMMIT','ACK'],workers=2,unique=True)
assert loop['cycle'] and not loop['valid']
assert all(not r['cycle'] and not r['deadlocks'] for r in good)
out=dict(evaluations=len(rows),valid=len(good),cycles=sum(r['cycle'] for r in rows),states=sum(r['states'] for r in rows),front=front,rows=rows,cycle_regression=loop)
Path(__file__).with_name('results.json').write_text(json.dumps(out,indent=2));print({k:v for k,v in out.items() if k not in ('rows','front','cycle_regression')});print('front',len(front),[(r['code'],r['cost'],r['atomic'],r['unique'],r['idempotent']) for r in front])
