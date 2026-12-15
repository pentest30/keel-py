import copy,json,itertools,time,pathlib
import poc,v2
from lark.exceptions import LarkError
ROOT=pathlib.Path(__file__).parent
PROPS=('identity','delivery','confirmation')
V='VERIFIED_IN_MODEL'; R='REJECTED'
# Registry is explicitly synthetic, not a vendor contract.
registry={k:{'primitive':v,'version':'fixture/1','status':'EXPERIMENTAL','evidence':'v2.py and controlled fixture tests'} for k,v in poc.REG.items()}

def export(src):
 ir=poc.compile_ir(src,True); ops=[]
 def walk(block,path):
  for i,op in enumerate(block):
   p=path+[i];ops.append({'id':'op_'+str(len(ops)+1),'path':p,'instruction':op[:2] if op[0] in ('if','try') else op})
   if op[0]=='if':walk(op[2],p+['true']);walk(op[3],p+['false'])
   if op[0]=='try':walk(op[1],p+['body']);walk(op[2],p+['catch'])
 for k,b in ir.items():walk(b,[k])
 return {'schema':'aep/0.1-experimental','control_flow':ir,'operations':ops,'properties':list(PROPS),'configurations':{'confirms_enabled':[True,False]},'environment':{'broker_outcome':['reject','accept_ack','accept_lost_ack'],'flag':[False,True],'initial_id':[0,42]},'assumptions':['one operation, one relay attempt','no crashes or retries','synthetic contracts','unawaited publish may complete after mark'],'contracts_used':registry,'unknowns':[]}

def snapshot(s):
 return {k:sorted(v) if isinstance(v,set) else copy.deepcopy(v) for k,v in s.items() if k not in ('trace','identity_bad')}

def run(doc,config,outcome,flag,initial,async_complete):
 s=dict(values={'order.Id':initial,'e.Id':42,'other.Id':99},exit=None,tx=False,tracked_order=False,tracked_event=None,pending_order=None,pending_event=None,persisted_order=None,persisted_event=None,accepted=set(),confirmed=set(),marked=set(),trace=[])
 steps=[];bad={}
 def walk(block,path):
  for i,op in enumerate(block):
   if s['exit']:break
   p=path+[i];tag=op[0]
   if tag=='if':
    if op[1]!='flag':raise v2.Unsupported(op[1])
    walk(op[2] if flag else op[3],p+['true' if flag else 'false']);continue
   if tag=='try':
    walk(op[1],p+['body'])
    if s['exit']=='throw':s['exit']=None;walk(op[2],p+['catch'])
    continue
   before=snapshot(s)
   if tag=='op' and op[1] in ('send','confirm'):
    _,name,awaited,arg=op
    val=arg[1] if arg[0]=='const' else s['values'][arg[1]]
    if outcome!='reject' and (awaited or async_complete):s['accepted'].add(val)
    if name=='confirm' and config and awaited:
     if outcome=='accept_ack':s['confirmed'].add(val)
     else:s['exit']='throw'
   else:v2.execute([op],s,False,flag)
   steps.append({'path':p,'operation':op,'before':before,'after':snapshot(s)})
   for prop,violated in [('identity','identity_bad' in s),('delivery',not s['marked']<=s['accepted']),('confirmation',not s['marked']<=s['confirmed'])]:
    if violated and prop not in bad:bad[prop]=copy.deepcopy(steps)
 walk(doc['control_flow']['Handle'],['Handle']);s['exit']=None;walk(doc['control_flow']['Relay'],['Relay'])
 return bad,len(steps)

def check(doc,configs=(True,)):
 per={}; witnesses={}; count=steps=0
 for c in configs:
  failures=set()
  for o,f,i,a in itertools.product(doc['environment']['broker_outcome'],(False,True),(0,42),(False,True)):
   bad,n=run(doc,c,o,f,i,a);count+=1;steps+=n;failures.update(bad)
   for p,t in bad.items():witnesses.setdefault(p,{'property':p,'scenario':dict(confirms_enabled=c,outcome=o,flag=f,initial_id=i,async_complete=a),'steps':t})
  per[str(c)]={p:R if p in failures else V for p in PROPS}
 return {p:next(iter(v)) if len(v:={x[p] for x in per.values()})==1 else 'CONDITIONAL' for p in PROPS},per,witnesses,count,steps

def main():
 results=[];out=ROOT/'examples';out.mkdir(exist_ok=True)
 cases={k:(src,(expected[0],expected[1],expected[1])) for k,(src,expected) in poc.cases.items()}
 for k,(src,expected) in cases.items():
  start=time.perf_counter();doc=None;diag=None;w={};per={};n=steps=0
  try:doc=export(src);verdict,per,w,n,steps=check(doc)
  except LarkError as e:verdict=dict.fromkeys(PROPS,'UNSUPPORTED');diag=str(e)
  except v2.Unsupported as e:
   diag=str(e);verdict=dict.fromkeys(PROPS,'UNSUPPORTED' if diag.startswith('helper ') else 'UNKNOWN')
  if expected[0]=='UNKNOWN':assert all(v in ('UNKNOWN','UNSUPPORTED') for v in verdict.values())
  else:assert tuple(verdict.values())==expected,(k,verdict,expected)
  if doc:(out/(k+'.json')).write_text(json.dumps(doc,indent=2))
  (out/(k+'.cs')).write_text(src)
  results.append(dict(case=k,verdict=verdict,configurations=per,witnesses=w,diagnostic=diag,scenarios=n,steps=steps,ms=round((time.perf_counter()-start)*1000,3)))
 doc=export(v2.BASE);v,per,w,n,steps=check(doc,(True,False));assert v==dict(identity=V,delivery='CONDITIONAL',confirmation='CONDITIONAL');results.append(dict(case='configuration_unknown',verdict=v,configurations=per,witnesses=w,scenarios=n,steps=steps))
 # Accepted but unconfirmed is a distinct state, not a failed delivery.
 doc=export(poc.cases['no_confirm'][0]);bad,_=run(doc,True,'accept_ack',True,42,True);assert 'delivery' not in bad and 'confirmation' in bad
 bad,_=run(export(v2.BASE),True,'accept_lost_ack',True,42,True);assert not bad
 (ROOT/'results.json').write_text(json.dumps(results,indent=2));print('PASS',len(results),'cases + 2 semantic assertions;',sum(r['scenarios'] for r in results),'scenarios;',sum(r['steps'] for r in results),'steps');print([(r['case'],r['verdict']) for r in results])
if __name__=='__main__':main()
