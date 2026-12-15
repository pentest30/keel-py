import json, pathlib, itertools
from lark import Lark, Transformer
ROOT=pathlib.Path(__file__).parent
GRAMMAR=r'''
start: method+
method: "async" "Task" NAME "(" [NAME NAME] ")" block
block: "{" stmt* "}"
?stmt: "var" NAME "=" value ";" -> assign
 | "if" "(" NAME ")" block "else" block -> branch
 | "try" block "catch" block -> handler
 | "throw" ";" -> fail
 | "return" ";" -> ret
 | "await" NAME "(" [value] ")" ";" -> awaited
 | NAME "(" [value] ")" ";" -> call
?value: NAME -> variable | INT -> number
NAME: /[a-zA-Z_][a-zA-Z_0-9.]*/
%import common.INT
%import common.WS
%ignore WS
'''
class IR(Transformer):
 def NAME(self,x): return str(x)
 def INT(self,x): return int(x)
 def start(self,x): return dict(x)
 def method(self,x): return (x[0],x[-1])
 def block(self,x): return list(x)
 def variable(self,x): return ['read',x[0]]
 def number(self,x): return ['const',x[0]]
 def assign(self,x): return ['assign',*x]
 def branch(self,x): return ['if',*x]
 def handler(self,x): return ['try',*x]
 def fail(self,x): return ['throw']
 def ret(self,x): return ['return']
 def awaited(self,x): return ['call',x[0],True,x[1]]
 def call(self,x): return ['call',x[0],False,x[1]]
parser=Lark(GRAMMAR,parser='lalr',transformer=IR())
REG={'db.Begin':'begin','db.TrackOrder':'track_order','db.TrackEvent':'track_event','db.Flush':'flush','db.Commit':'commit','broker.PublishConfirmed':'confirm','broker.Publish':'send','db.MarkSent':'mark'}
ASYNC={'begin','flush','commit','confirm','send','mark'}
class Unsupported(Exception): pass

def lower(block):
 out=[]
 for op in block:
  if op[0]=='call':
   if op[1] not in REG: raise Unsupported(op[1])
   out.append(['op',REG[op[1]],*op[2:]])
  elif op[0]=='if': out.append(['if',op[1],lower(op[2]),lower(op[3])])
  elif op[0]=='try': out.append(['try',lower(op[1]),lower(op[2])])
  else: out.append(op)
 return out

def execute(block,s,accepted,flag):
 for op in block:
  if s['exit']: break
  tag=op[0]
  def val(v):
   if v is None:return None
   if v[0]=='const':return v[1]
   if v[1] not in s['values']:raise Unsupported(v[1])
   return s['values'][v[1]]
  if tag=='assign':s['values'][op[1]]=val(op[2])
  elif tag=='if':
   if op[1]!='flag':raise Unsupported(op[1])
   execute(op[2] if flag else op[3],s,accepted,flag)
  elif tag=='try':
   execute(op[1],s,accepted,flag)
   if s['exit']=='throw':s['exit']=None;execute(op[2],s,accepted,flag)
  elif tag in ('throw','return'):s['exit']=tag
  elif tag=='op':
   _,name,awaited,arg=op; v=val(arg);s['trace'].append([name,v,awaited])
   if name in ASYNC and not awaited and name not in ('confirm','send'):raise Unsupported('unawaited '+name)
   if name=='begin':
    if s['tx']:raise Unsupported('nested transaction')
    s['tx']=True
   elif name=='track_order':s['tracked_order']=True
   elif name=='track_event':s['tracked_event']=v
   elif name=='flush':
    if s['tracked_order']:s['values']['order.Id']=42;s['pending_order']=42
    if s['tracked_event'] is not None:s['pending_event']=s['tracked_event']
    if not s['tx']:persist(s)
   elif name=='commit':
    if not s['tx']:raise Unsupported('commit without transaction')
    persist(s);s['tx']=False
   elif name in ('confirm','send'):
    if accepted and awaited:s['accepted'].add(v)
    if name=='confirm' and awaited and not accepted:s['exit']='throw'
   elif name=='mark':s['marked'].add(v)
 return s

def persist(s):
 for k in ('order','event'):
  if s['pending_'+k] is not None:s['persisted_'+k]=s['pending_'+k];s['pending_'+k]=None
 if s['persisted_order'] is not None and s['persisted_event']!=s['persisted_order']:s.setdefault('identity_bad',list(s['trace']))

def check(ir):
 violations={}; count=0
 for accepted,flag,initial in itertools.product((False,True),(False,True),(0,42)):
  s=dict(values={'order.Id':initial,'e.Id':42,'other.Id':99},exit=None,tx=False,tracked_order=False,tracked_event=None,pending_order=None,pending_event=None,persisted_order=None,persisted_event=None,accepted=set(),marked=set(),trace=[])
  execute(ir['Handle'],s,accepted,flag)
  if 'identity_bad' in s or (s['persisted_order'] is not None and s['persisted_event']!=s['persisted_order']):violations.setdefault('identity',s.get('identity_bad',list(s['trace'])))
  s['exit']=None;execute(ir['Relay'],s,accepted,flag)
  if not s['marked']<=s['accepted']:violations.setdefault('confirmation',list(s['trace']))
  count+=1
 return {p:('REJECTED' if p in violations else 'VERIFIED_IN_MODEL') for p in ('identity','confirmation')},violations,count
BASE='''async Task Handle(Order order) {
 await db.Begin();
 db.TrackOrder();
 await db.Flush();
 var id = order.Id;
 db.TrackEvent(id);
 await db.Flush();
 await db.Commit();
}
async Task Relay(Event e) {
 await broker.PublishConfirmed(e.Id);
 await db.MarkSent(e.Id);
}
'''
V='VERIFIED_IN_MODEL';R='REJECTED';U='UNKNOWN'
CASES={
'baseline':(BASE,(V,V)),
'early_read':(BASE.replace(' await db.Flush();\n var id = order.Id;',' var id = order.Id;\n await db.Flush();'),(R,V)),
'no_confirm':(BASE.replace('PublishConfirmed','Publish'),(V,R)),
'no_await':(BASE.replace('await broker','broker'),(V,R)),
'catch_swallow':(BASE.replace('await broker.PublishConfirmed(e.Id);','try { await broker.PublishConfirmed(e.Id); } catch {}'),(V,R)),
'catch_rethrow':(BASE.replace('await broker.PublishConfirmed(e.Id);','try { await broker.PublishConfirmed(e.Id); } catch { throw; }'),(V,V)),
'branch_skip':(BASE.replace('await broker.PublishConfirmed(e.Id);','if (flag) { await broker.PublishConfirmed(e.Id); } else {}'),(V,R)),
'branch_return':(BASE.replace('await broker.PublishConfirmed(e.Id);','if (flag) { await broker.PublishConfirmed(e.Id); } else { return; }'),(V,V)),
'wrong_message':(BASE.replace('MarkSent(e.Id)','MarkSent(other.Id)'),(V,R)),
'early_commit':(BASE.replace(' await db.Flush();\n await db.Commit();',' await db.Commit();\n await db.Flush();'),(R,V)),
'unknown_call':(BASE.replace('broker.PublishConfirmed','wrapper.Publish'),(U,U)),
'unsupported_loop':(BASE.replace('await broker.PublishConfirmed(e.Id);','while (flag) { await broker.PublishConfirmed(e.Id); }'),(U,U)),
}
if __name__=='__main__':
 results=[]
 for name,(src,expected) in CASES.items():
  (ROOT/(name+'.cs')).write_text(src)
  ir=None
  try:
   ir={k:lower(v) for k,v in parser.parse(src).items()}; verdict,traces,n=check(ir)
  except Exception as e:
   verdict=dict(identity=U,confirmation=U);traces={'unknown':str(e)};n=0
  assert tuple(verdict.values())==expected,(name,verdict,expected)
  compact=json.dumps(ir,separators=(',',':')) if ir else None
  if ir:(ROOT/(name+'.json')).write_text(json.dumps(ir,indent=2))
  results.append(dict(case=name,verdict=verdict,traces=traces,scenarios=n,source_chars=len(src),ir_chars=len(compact) if compact else None))
 (ROOT/'results.json').write_text(json.dumps(results,indent=2));print([(r['case'],r['verdict']) for r in results])
