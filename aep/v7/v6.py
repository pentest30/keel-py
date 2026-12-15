"""Restricted fixture compiler; not a general C# semantic analyzer."""
import json, hashlib, itertools
from pathlib import Path
from lark.exceptions import LarkError
import v2,v5
ROOT=Path(__file__).parent
# Exact method shapes are contracts. Anything else is unsupported, not guessed.
CONTRACTS={
 'producer.SendConfirmed':('confirms',True), 'producer.Send':('confirms',False),
 'ids.Reuse':('stable',True),'ids.Generate':('stable',False),
 'scheduler.Retry':('retry',True),'scheduler.Stop':('retry',False),
 'store.CommitEffectAndId':('atomic',True),'store.CommitEffect':('atomic',False),
}
BASE='''async Task Publish() { await producer.SendConfirmed(); }
async Task Retry() { ids.Reuse(); scheduler.Retry(); }
async Task Consume() { await store.CommitEffectAndId(); await consumer.Ack(); }
async Task Configure() { dedup.Retention(10); scheduler.Delay(2); }
'''
MUTANTS={'baseline':BASE,'new_id':BASE.replace('ids.Reuse','ids.Generate'),'ack_first':BASE.replace('await store.CommitEffectAndId(); await consumer.Ack();','await consumer.Ack(); await store.CommitEffectAndId();'),'expired_dedup':BASE.replace('Retention(10)','Retention(1)'),'no_retry':BASE.replace('scheduler.Retry','scheduler.Stop'),'di_unconfirmed':BASE.replace('producer.SendConfirmed','producer.Send'),'non_atomic':BASE.replace('await store.CommitEffectAndId();','await store.CommitEffect(); await store.CommitId();'),'unknown':BASE.replace('producer.SendConfirmed','external.Send'),'unsupported':BASE.replace('ids.Reuse();','if (flag) { ids.Reuse(); } else { ids.Generate(); }'),'whitespace':BASE.replace(';',';\n  ')}
def compile_source(src):
 try: methods=v2.parser.parse(src)
 except LarkError: return {'status':'UNSUPPORTED','reason':'grammar'}
 if set(methods)!= {'Publish','Retry','Consume','Configure'}: return {'status':'UNSUPPORTED','reason':'method set'}
 unknown=[]; ops=[]
 for method,body in methods.items():
  for op in body:
   if op[0]!='call':return {'status':'UNSUPPORTED','reason':'control flow outside fixture contract'}
   _,name,awaited,arg=op
   ops.append({'method':method,'name':name,'awaited':awaited,'arg':arg})
   if name not in CONTRACTS and name not in ('consumer.Ack','store.CommitId','dedup.Retention','scheduler.Delay'):unknown.append(name)
 if unknown:return {'status':'UNKNOWN','unknowns':unknown,'operations':ops}
 def shape(m):return [(x['name'],x['awaited'],x['arg']) for x in ops if x['method']==m]
 p,r,c,t=map(shape,('Publish','Retry','Consume','Configure'))
 def call(n,a=False):return (n,a,None)
 if p not in [[call('producer.SendConfirmed',True)],[call('producer.Send',True)]] or r not in [[call(i),call(j)] for i,j in itertools.product(('ids.Reuse','ids.Generate'),('scheduler.Retry','scheduler.Stop'))]:return {'status':'UNSUPPORTED','reason':'producer shape'}
 ack=call('consumer.Ack',True); atomic=call('store.CommitEffectAndId',True); split=[call('store.CommitEffect',True),call('store.CommitId',True)]
 if c not in [[atomic,ack],[ack,atomic],split+[ack],[ack]+split]:return {'status':'UNSUPPORTED','reason':'consumer shape'}
 if len(t)!=2 or any(x[0]!=n or x[1] or not x[2] or x[2][0]!='const' or x[2][1]<0 for x,n in zip(t,('dedup.Retention','scheduler.Delay'))):return {'status':'UNSUPPORTED','reason':'configuration shape'}
 params=dict(CONTRACTS[x[0]] for x in p+r);params.update(atomic=atomic in c,ack_first=c[0]==ack,ttl=t[0][2][1],delay=t[1][2][1])
 return dict(schema='aep/0.2-fixture',status='COMPILED',operations=ops,parameters=params,assumptions=['fixture method contracts','sequential consumer','two attempts maximum'],unknowns=[])
def main():
 results={}; (ROOT/'fixtures').mkdir(exist_ok=True);(ROOT/'compiled').mkdir(exist_ok=True)
 for name,src in MUTANTS.items():
  doc=compile_source(src);assert doc==compile_source(src)
  (ROOT/'fixtures'/f'{name}.cs').write_text(src);(ROOT/'compiled'/f'{name}.json').write_text(json.dumps(doc,indent=2))
  result=v5.explore(doc['parameters']) if doc['status']=='COMPILED' else {'status':doc['status']}
  if name in v5.CASES:assert doc['parameters']==v5.BASE|v5.CASES[name];assert result['verdict']==v5.explore(v5.BASE|v5.CASES[name])['verdict']
  results[name]={'status':doc['status'],'sha256':hashlib.sha256(v5.canonical(doc).encode()).hexdigest(),'source_chars':len(src),'aep_chars':len(v5.canonical(doc)),**result}
 assert results['unknown']['status']=='UNKNOWN';assert results['unsupported']['status']=='UNSUPPORTED';assert results['whitespace']['sha256']==results['baseline']['sha256']
 (ROOT/'v6_results.json').write_text(json.dumps(results,indent=2));print('PASS',len(results),'cases');print([(k,v['status'],v.get('scenarios',0)) for k,v in results.items()]);print('chars',results['baseline']['source_chars'],results['baseline']['aep_chars'])
if __name__=='__main__':main()
