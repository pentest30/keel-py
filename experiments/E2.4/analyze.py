import itertools,json
from collections import Counter,defaultdict
from pathlib import Path
from synth import OPS,P,verify
from experiment import explore,W
root=Path(__file__).parent
counts=Counter(); masks=Counter(); crash=Counter()
for n in range(1,8):
 for seq in itertools.permutations(OPS+('BRANCH',),n):
  for target in (range(seq.index('BRANCH')+2,n+1) if 'BRANCH' in seq else [None]):
   code=tuple(target if x=='BRANCH' else x for x in seq);counts['generated']+=1
   if not {'WRITE_EFFECT','ACK'}.issubset(code):counts['pruned']+=1;continue
   r=verify(code);counts['checked']+=1
   if r['invalid']:counts['invalid']+=1;continue
   masks['+'.join(p for p in P if p in r['violations']) or 'none']+=1
# all combinations, capabilities relative to fixed environment
rows=[]; signatures=[[] for _ in W]
for workers,own,lost,atomic,unique,idem in itertools.product((1,2),*( (False,True),)*5):
 kw=dict(workers=workers,own=own,lost_ack=lost,atomic=atomic,unique=unique,idempotent=idem)
 rs=[explore(w,**kw) for w in W]; valid=[i+1 for i,r in enumerate(rs) if r['valid']]
 for i,r in enumerate(rs):signatures[i].append((r['invalid'],tuple(p for p in P if p in r['violations'])))
 rows.append(dict(**kw,valid=valid))
classes=defaultdict(list)
for i,s in enumerate(signatures):classes[tuple(s)].append(i+1)
front=[]
for workers,own,lost in itertools.product((1,2),(False,True),(False,True)):
 rr=[r for r in rows if (r['workers'],r['own'],r['lost_ack'])==(workers,own,lost)]
 caps=lambda r:frozenset(k for k in ('atomic','unique','idempotent') if r[k])
 for i in range(1,len(W)+1):
  good=[caps(r) for r in rr if i in r['valid']]
  front.append(dict(workers=workers,own=own,lost_ack=lost,program=i,minimal=[sorted(c) for c in good if not any(d<c for d in good)]))
out=dict(counts=counts,violation_masks=masks,programs=W,configurations=rows,observational_classes=list(classes.values()),minimal_capabilities=front)
(root/'e24_results.json').write_text(json.dumps(out,indent=2));print(counts,masks);print('classes',list(classes.values()));print('front', [x for x in front if x['workers']==2 and x['own'] and x['lost_ack']])
