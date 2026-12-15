import json, pathlib, copy
import v2
ROOT=pathlib.Path(__file__).parent
# Explicit contracts: only these calls may be erased; all others remain unknown.
REG={**v2.REG,'telemetry.Record':'pure_total'}
REG=json.loads((ROOT/'registry.json').read_text())
class Unsupported(v2.Unsupported): pass

def compile_ir(src, slicing=True):
 methods=v2.parser.parse(src)
 def expand(block,stack):
  out=[]
  for op in block:
   tag=op[0]
   if tag=='call':
    _,name,awaited,arg=op
    if name in methods:
     # Restricted helpers: parameterless, awaited, no local assignments or returns.
     if not awaited or arg is not None or name in stack: raise Unsupported('helper '+name)
     body=expand(methods[name],stack+[name])
     def safe(b):
      return all(x[0] not in ('assign','return') and (x[0]!='if' or safe(x[2]) and safe(x[3])) and (x[0]!='try' or safe(x[1]) and safe(x[2])) for x in b)
     if not safe(body): raise Unsupported('helper scope '+name)
     out.extend(body)
    elif name in REG:
     if REG[name]=='pure_total':
      if arg is not None or awaited: raise Unsupported('telemetry contract')
      if not slicing: out.append(['op','pure_total',False,None])
     else: out.append(['op',REG[name],awaited,arg])
    else: raise Unsupported(name)
   elif tag=='if':out.append(['if',op[1],expand(op[2],stack),expand(op[3],stack)])
   elif tag=='try':out.append(['try',expand(op[1],stack),expand(op[2],stack)])
   else:out.append(op)
  return out
 return {k:expand(methods[k],[k]) for k in ('Handle','Relay')}

def run(src,slicing):
 try:
  ir=compile_ir(src,slicing); verdict,traces,n=v2.check(ir)
  return verdict,traces,n,ir
 except (v2.Unsupported, __import__('lark').exceptions.LarkError) as e:
  return dict(identity='UNKNOWN',confirmation='UNKNOWN'),{'unknown':str(e)},0,None

V,R,U=v2.V,v2.R,v2.U
base=v2.BASE
# Helpers use the V2 shared symbolic environment; not real C# lexical scope.
helper=base.replace('await broker.PublishConfirmed(e.Id);','await Publish();')+'\nasync Task Publish() { await broker.PublishConfirmed(e.Id); }\n'
cases={**v2.CASES,'helper':(helper,(V,V)), 'helper_unconfirmed':(helper.replace('PublishConfirmed','Publish'),(V,R)), 'helper_unawaited':(helper.replace('await Publish();','Publish();'),(U,U)), 'helper_recursive':(helper.replace('await broker.PublishConfirmed(e.Id);','await Publish();'),(U,U)), 'helper_unknown':(helper.replace('broker.PublishConfirmed','external.Publish'),(U,U)), 'helper_catch':(helper.replace('await Publish();','try { await Publish(); } catch {}'),(V,R)), 'helper_return':(helper.replace('await broker.PublishConfirmed(e.Id);','return;'),(U,U))}
for n in (10,100,1000):
 cases[f'noise_{n}']=(helper.replace('await Publish();','telemetry.Record();\n'*n+'await Publish();'),(V,V))
 cases[f'noise_bad_{n}']=(cases[f'noise_{n}'][0].replace('PublishConfirmed','Publish'),(V,R))
