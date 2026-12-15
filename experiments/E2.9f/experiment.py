"""Finite semantic dependency pilot. No source-code extraction."""
from dataclasses import dataclass
from itertools import product, combinations
import json
from pathlib import Path
@dataclass(frozen=True)
class Op:
 name:str
 reads:tuple=()
 writes:tuple=()
 tx:str=''
 sends:tuple=()
 receives:tuple=()
 unknown:bool=False
 delta:int=0

def analyze(ops,invariants=()):
 edges=[]
 for a,b in combinations(ops,2):
  reasons=[]
  if set(a.writes)&set(b.reads) or set(b.writes)&set(a.reads):reasons.append('read/write')
  if set(a.writes)&set(b.writes):reasons.append('write/write')
  if a.tx and a.tx==b.tx:reasons.append('atomic scope')
  if set(a.sends)&set(b.receives) or set(b.sends)&set(a.receives):reasons.append('causal channel')
  if a.unknown or b.unknown:reasons.append('unknown effect')
  if reasons:edges.append((a.name,b.name,reasons))
 for inv in invariants:
  affected=[o.name for o in ops if set(o.writes)&set(inv)]
  for a,b in combinations(affected,2):edges.append((a,b,['shared invariant']))
 groups=[{o.name} for o in ops]
 for a,b,_ in edges:
  hit=[g for g in groups if a in g or b in g];groups=[g for g in groups if g not in hit]+[set().union(*hit)]
 return dict(groups=sorted(sorted(g) for g in groups),edges=edges,unknown=any(o.unknown for o in ops))

cases=[
 ('T01',[Op('A',writes=('x',)),Op('B',writes=('y',))],(),2),
 ('T02',[Op('A',writes=('stock',)),Op('B',writes=('stock',))],(),1),
 ('T03',[Op('A',writes=('x',)),Op('B',writes=('y',))],[('x','y')],1),
 ('T04',[Op('A',writes=('x',),tx='t'),Op('B',writes=('y',),tx='t')],(),1),
 ('T05',[Op('A',sends=('event',)),Op('B',receives=('event',))],(),1),
 ('T06',[Op('A',writes=('x',)),Op('B',reads=('x',),writes=('y',)),Op('C',reads=('y',))],(),1),
 ('T07',[Op('A',unknown=True),Op('B',writes=('y',)),Op('C',writes=('z',))],(),1),
 ('T08',[Op('A',writes=('x',),delta=1),Op('B',writes=('x',),delta=2)],(),1),
]
# Independent finite operational oracle for additive updates and intermediate safety.
def trace(x,a,b):return [x,x+a,x+a+b]
def commute(a,b,states,safe):
 for x in states:
  ab,ba=trace(x,a,b),trace(x,b,a)
  if ab[-1]!=ba[-1] or all(map(safe,ab))!=all(map(safe,ba)):
   return dict(equivalent=False,witness=dict(initial=x,AB=ab,BA=ba))
 return dict(equivalent=True,states_checked=len(states))
rows={}
for name,ops,inv,expected in cases:
 r=analyze(ops,inv);assert len(r['groups'])==expected;rows[name]=r
# T08: commutation of final state does not establish independence or prefix safety.
rows['T08']['unbounded_addition']=commute(1,2,list(range(-3,4)),lambda x:True)
rows['T08']['bounded_prefix_counterexample']=commute(-1,1,list(range(4)),lambda x:x>=0)
assert rows['T08']['unbounded_addition']['equivalent'] and not rows['T08']['bounded_prefix_counterexample']['equivalent']
# Metamorphic controls: ordering input does not change partition; adding an invariant cannot split groups.
for name,ops,inv,_ in cases:assert analyze(list(reversed(ops)),inv)['groups']==rows[name]['groups']
assert len(analyze(cases[0][1],[('x','y')])['groups'])<len(rows['T01']['groups'])
# Hidden dependency: signatures without invariant cannot detect it.
rows['negative_control']=dict(without_invariant=analyze(cases[2][1]),with_invariant=rows['T03'])
Path(__file__).with_name('results.json').write_text(json.dumps(rows,indent=2));print('PASS 8 cases, 8 permutation checks, 1 monotonicity check, 2 commutation checks');print(json.dumps(rows,indent=2))
