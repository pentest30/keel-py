import ctypes as C, time,json
from pathlib import Path
from search import guided
from baseline import verify
z=C.CDLL('libz3.so.4'); P=C.c_void_p
for name,args,ret in [('Z3_mk_config',[],P),('Z3_mk_context',[P],P),('Z3_del_config',[P],None),('Z3_eval_smtlib2_string',[P,C.c_char_p],C.c_char_p),('Z3_del_context',[P],None)]:
 f=getattr(z,name);f.argtypes=args;f.restype=ret
# Independent deterministic symbolic execution for every crash schedule.
def formula(code,k):
 n=len(code); terms=[]
 # schedule is crash before step t of each attempt, or no crash (n).
 import itertools
 for schedule in itertools.product(range(n+1),repeat=k):
  pc=e=0;i=a=False;tx=None;r=None;bad=False
  for stop in (*schedule,n):
   for step in range(n):
    if pc==n:break
    if step==stop:
     pc=n if a else 0;tx=None;r=None;break
    op=code[pc];pc+=1
    if op=='READ':r=i
    elif op=='WRITE_EFFECT':
     if tx is None:e+=1
     else:tx=(tx[0]+1,tx[1])
    elif op=='WRITE_ID':
     if tx is None:i=True
     else:tx=(tx[0],True)
    elif op=='BEGIN' and tx is None:tx=(0,False)
    elif op=='COMMIT' and tx is not None:e+=tx[0];i=i or tx[1];tx=None
    elif op=='ACK':a=True
    elif isinstance(op,int) and r is not None:pc=op if r else pc
    else:bad=True;break
    if e>1 or (a and e==0):bad=True;break
   if bad or pc==n:break
  if bad or pc!=n or tx is not None or e!=1 or not a:return False
 return True
# Extensional SMT encoding: finite candidate index and independently evaluated scenario constraints.
def main():
 codes=list(guided());out={}
 for k in range(3):
  t=time.perf_counter(); ref={j for j,c in enumerate(codes) if verify(c,k)['valid']};bt=time.perf_counter()-t
  t=time.perf_counter(); allowed={j for j,c in enumerate(codes) if formula(c,k)};et=time.perf_counter()-t
  cfg=z.Z3_mk_config();ctx=z.Z3_mk_context(cfg);z.Z3_del_config(cfg)
  def run(s):return z.Z3_eval_smtlib2_string(ctx,s.encode()).decode().strip()
  t=time.perf_counter();run('(declare-const x Int) (assert (or '+ ' '.join(f'(= x {j})' for j in sorted(allowed))+'))'); found=set()
  import re
  while True:
   status=run('(check-sat)')
   if status=='unsat':break
   assert status=='sat',status
   j=int(re.search(r'\(x\s+(\d+)\)',run('(get-value (x))')).group(1));found.add(j);run(f'(assert (not (= x {j})))')
  st=time.perf_counter()-t;z.Z3_del_context(ctx)
  out[str(k)]=dict(candidates=len(codes),bfs=len(ref),smt=len(found),equal=ref==found,bfs_seconds=bt,encoding_seconds=et,smt_seconds=st,missing=sorted(ref-found),extra=sorted(found-ref));print(k,out[str(k)],flush=True)
 Path(__file__).with_name('results.json').write_text(json.dumps(out,indent=2))
if __name__=='__main__':main()
