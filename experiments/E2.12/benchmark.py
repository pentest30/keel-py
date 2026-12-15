import ctypes as C, itertools, json, time, statistics
from pathlib import Path
from baseline import verify
z=C.CDLL('libz3.so.4'); P=C.c_void_p
for name,args,ret in [('Z3_mk_config',[],P),('Z3_mk_context',[P],P),('Z3_del_config',[P],None),('Z3_eval_smtlib2_string',[P,C.c_char_p],C.c_char_p),('Z3_del_context',[P],None)]:
 f=getattr(z,name);f.argtypes=args;f.restype=ret
BUDGET=2
# Same finite E2.9d domain: 0 atomic, 1 effect then marker, 2 marker then effect.
# At a crash between split writes, durable (effect,marker) is (1,0) or (0,1).
# Restart skips marked resources; otherwise executes the local protocol.
def local_replay(mode):
 if mode==0:return True
 e,m=(1,0) if mode==1 else (0,1)
 return e+(not m)==1

def run(n,method):
 start=time.perf_counter(); winners=[]; checks=0; states=0; complete=True
 def check(p):
  nonlocal checks,states
  checks+=1; ok,s,_=verify(p);states+=s;return ok
 if method=='BFS':
  for p in itertools.product(range(3),repeat=n):
   if time.perf_counter()-start>BUDGET:complete=False;break
   if check(p):winners.append(p)
 elif method=='Factorisation':
  local=[]
  for j in range(n):local.append([m for m in range(3) if check((m,))])
  winners=list(itertools.product(*local))
  assert all(check(p) for p in winners)
 elif method=='CEGIS':
  # Counterexample-guided domain elimination. Each split-write crash witness
  # excludes that local mode for every global plan, by independence.
  domains=[list(range(3)) for _ in range(n)]
  # Start with split modes to exercise learning rather than guess the winner.
  while True:
   if time.perf_counter()-start>BUDGET:complete=False;break
   p=tuple(d[-1] for d in domains)
   if check(p):
    winners.append(p)
    # Continue until every remaining alternative has been challenged.
    if all(len(d)==1 for d in domains):break
    j=next(j for j,d in enumerate(domains) if len(d)>1)
    raise AssertionError('unexpected valid split mode')
   j=next(j for j,m in enumerate(p) if not local_replay(m))
   domains[j].remove(p[j])
 elif method=='SMT':
  cfg=z.Z3_mk_config();ctx=z.Z3_mk_context(cfg);z.Z3_del_config(cfg)
  def call(s):return z.Z3_eval_smtlib2_string(ctx,s.encode()).decode().strip()
  try:
   lines=['(set-option :timeout 2000)']
   for j in range(n):
    m=f'm{j}';lines += [f'(declare-const {m} Int)',f'(assert (and (<= 0 {m}) (<= {m} 2)))']
    # Symbolic crash-between-writes scenario; atomic has no such cut,
    # represented by completed durable state. Replay increments iff unmarked.
    lines += [f'(define-fun e{j} () Int (ite (= {m} 2) 0 1))',f'(define-fun i{j} () Bool (not (= {m} 1)))',f'(assert (= (+ e{j} (ite i{j} 0 1)) 1))']
   call('\n'.join(lines))
   import re
   while True:
    remaining=int((BUDGET-(time.perf_counter()-start))*1000)
    if remaining<=0:complete=False;break
    call(f'(set-option :timeout {remaining})');status=call('(check-sat)')
    if status=='unsat':break
    if status!='sat':complete=False;break
    vals=dict((int(j),int(v)) for j,v in re.findall(r'\(m(\d+)\s+(\d+)\)',call('(get-value ('+' '.join(f'm{j}' for j in range(n))+'))')))
    p=tuple(vals[j] for j in range(n));assert check(p);winners.append(p)
    call('(assert (not (and '+' '.join(f'(= m{j} {v})' for j,v in enumerate(p))+')))')
  finally:z.Z3_del_context(ctx)
 return dict(n=n,method=method,ms=(time.perf_counter()-start)*1000,checks=checks,states=states,complete=complete,solutions=winners)
if __name__=='__main__':
 rows=[]
 for n in (1,4,8,10,12):
  for method in ('BFS','SMT','CEGIS','Factorisation'):
   runs=[run(n,method) for _ in range(3)]
   for r in runs:
    assert all(tuple(p)==(0,)*n for p in r['solutions'])
    if r['complete']:assert r['solutions']==[(0,)*n]
   row=dict(n=n,method=method,median_ms=statistics.median(r['ms'] for r in runs),checks=runs[0]['checks'],complete=sum(r['complete'] for r in runs),runs=runs);rows.append(row);print(n,method,round(row['median_ms'],3),row['checks'],row['complete'],flush=True)
 Path(__file__).with_name('results.json').write_text(json.dumps(rows,indent=2))
