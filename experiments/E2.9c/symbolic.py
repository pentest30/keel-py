import ctypes as C,re,time,json
from pathlib import Path
from baseline import verify,OPS
from search import guided
z=C.CDLL('libz3.so.4'); P=C.c_void_p
for name,args,ret in [('Z3_mk_config',[],P),('Z3_mk_context',[P],P),('Z3_del_config',[P],None),('Z3_eval_smtlib2_string',[P,C.c_char_p],C.c_char_p),('Z3_del_context',[P],None)]:
 f=getattr(z,name);f.argtypes=args;f.restype=ret

def ite(c,a,b):return f'(ite {c} {a} {b})'
def eq(a,b):return f'(= {a} {b})'
def AND(*a):return '(and '+' '.join(a)+')'
def OR(*a):return '(or '+' '.join(a)+')'
def NOT(a):return f'(not {a})'
class Solver:
 def __init__(self,n):
  self.n=n;cfg=z.Z3_mk_config();self.ctx=z.Z3_mk_context(cfg);z.Z3_del_config(cfg);self.scenarios=set();self.calls=0
  ops=[f'o{i}' for i in range(n)];self.ops=ops
  s=['(set-option :timeout 2000)']+[f'(declare-const {o} Int)' for o in ops]+['(declare-const target Int)']
  s += [f'(assert (and (<= 0 {o}) (<= {o} 6)))' for o in ops]+['(assert (<= (+ '+' '.join(ite(eq(o,6),1,0) for o in ops)+') 1))',f'(assert (and (<= 0 target) (<= target {n})))']
  for i,o in enumerate(ops):s.append(f'(assert (=> (= {o} 6) (>= target {i+2})))')
  s.append(f'(assert (=> {AND(*[NOT(eq(o,6)) for o in ops])} (= target 0)))')
  self.run('\n'.join(s))
 def run(self,s):return z.Z3_eval_smtlib2_string(self.ctx,s.encode()).decode().strip()
 def add(self,schedule):
  if schedule in self.scenarios:return
  j=len(self.scenarios);self.scenarios.add(schedule);n=self.n; lines=[]
  # pc, durable effect count, identity, ack, transaction open, pending effect, pending id, read register (-1 unknown)
  state=['0','0','false','false','false','0','false','-1']; step=0
  def advance(crash):
   nonlocal state,step
   pc,e,i,a,tx,pe,pi,r=state; active=f'(< {pc} {n})'; op='-1'
   for ix,o in reversed(list(enumerate(self.ops))):op=ite(eq(pc,ix),o,op)
   # name selected operation to avoid repeated expansion
   on=f'q{j}_{step}';lines.append(f'(define-fun {on} () Int {op})');op=on
   read,we,wi,begin,commit,ack,branch=[eq(op,k) for k in range(7)]
   if crash: nxt=[ite(a,n,0),e,i,a,'false','0','false','-1']
   else:
    lines.append(f'(assert (=> {active} {AND(NOT(AND(begin,tx)),NOT(AND(commit,NOT(tx))),NOT(AND(branch,eq(r,-1))))}))')
    nxt=[ite(AND(branch,eq(r,1)),'target',f'(+ {pc} 1)'),ite(commit,f'(+ {e} {pe})',ite(AND(we,NOT(tx)),f'(+ {e} 1)',e)),OR(i,AND(commit,pi),AND(wi,NOT(tx))),OR(a,ack),ite(begin,'true',ite(commit,'false',tx)),ite(OR(begin,commit),0,ite(AND(we,tx),f'(+ {pe} 1)',pe)),ite(OR(begin,commit),'false',OR(pi,AND(wi,tx))),ite(read,ite(i,1,0),r)]
   names=[f's{j}_{step}_{k}' for k in range(8)]
   for name,old,new,typ in zip(names,state,nxt,['Int','Int','Bool','Bool','Bool','Int','Bool','Int']):lines.append(f'(define-fun {name} () {typ} {ite(active,new,old)})')
   state=names;step+=1;pc,e,i,a,tx,pe,pi,r=state
   lines.append(f'(assert {AND(f"(<= {e} 1)",f"(=> {a} (> {e} 0))",f"(=> (= {pc} {n}) {AND(eq(e,1),a,NOT(tx))})")})')
  for stop in schedule:
   for _ in range(stop):advance(False)
   advance(True)
  for _ in range(n):advance(False)
  lines.append(f'(assert (= {state[0]} {n}))');self.run('\n'.join(lines))
 def next(self):
  self.calls+=1;status=self.run('(check-sat)')
  if status!='sat':return status,None
  vals=dict((k,int(v)) for k,v in re.findall(r'\((o\d+|target)\s+(\d+)\)',self.run('(get-value ('+' '.join(self.ops)+' target))')))
  code=tuple(vals['target'] if vals[o]==6 else OPS[vals[o]] for o in self.ops)
  return status,(code,vals)
 def block(self,vals):self.run('(assert (not (and '+' '.join(eq(k,v) for k,v in vals.items())+')))')
 def close(self):z.Z3_del_context(self.ctx)

def main():
 out={};codes=list(guided())
 for k in (1,2):
  start=time.perf_counter();found=set();details=[];complete=True
  for n in range(2,8):
   s=Solver(n);s.add(())
   # all one-crash schedules, and all two-crash schedules for k=2
   for a in range(n):s.add((a,))
   # two-crash schedules added only if a candidate fails BFS; use all on first failure
   expanded=False;rejected=0;t=time.perf_counter()
   while True:
    status,pair=s.next()
    if status!='sat':break
    code,vals=pair
    if verify(code,k)['valid']:found.add(code);s.block(vals)
    else:
     rejected+=1
     if k==2 and not expanded:
      for a in range(n):
       for b in range(n):s.add((a,b))
      expanded=True
     else:raise AssertionError(('symbolic mismatch',code,k))
   details.append(dict(length=n,status=status,calls=s.calls,scenarios=len(s.scenarios),rejected=rejected,seconds=time.perf_counter()-t));s.close();print(k,details[-1],flush=True)
   if status!='unsat':complete=False;break
  ref={c for c in codes if verify(c,k)['valid']};out[str(k)]=dict(found=sorted(found,key=str),reference=len(ref),equal=found==ref,complete=complete,details=details,seconds=time.perf_counter()-start);print(k,len(found),len(ref),found==ref,flush=True)
  Path(__file__).with_name('results.json').write_text(json.dumps(out,indent=2))
if __name__=='__main__':main()
