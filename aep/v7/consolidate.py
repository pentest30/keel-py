import json,itertools,hashlib,copy
from pathlib import Path
import jsonschema
import v4,v5,v6,poc
ROOT=Path(__file__).parent
SCHEMA={'type':'object','required':['schema','profile','control_flow','environment','configurations','properties','unknowns','assumptions','contracts_used','operations'],'properties':{'schema':{'const':'aep/0.2'},'profile':{'enum':['legacy','delivery']},'control_flow':{'type':'object'},'environment':{'type':'object','minProperties':1,'additionalProperties':{'type':'array','minItems':1}},'configurations':{'type':'object'},'properties':{'type':'object'},'unknowns':{'type':'array'},'assumptions':{'type':'array'},'contracts_used':{'type':'object'},'operations':{'type':'array'}}}
def validate(d):jsonschema.validate(d,SCHEMA)
def legacy(src):
 d=v5.export(src);d.update(schema='aep/0.2',profile='legacy',environment={'broker_outcome':['reject','accept_ack','accept_lost_ack'],'flag':[False,True],'initial_id':[0,42],'async_complete':[False,True]},assumptions=['synthetic contracts','single operation']);validate(d);return d
# Explicit fixture instructions; the backend lowering remains specialized.
def delivery(src):
 d=v6.compile_source(src)
 if d['status']!='COMPILED':return d
 ops=d['operations'];flow={m:[{k:v for k,v in x.items() if k!='method'} for x in ops if x['method']==m] for m in ('Publish','Retry','Consume','Configure')}
 d=dict(schema='aep/0.2',profile='delivery',control_flow=flow,operations=ops,environment={'first':['reject','ack','lost_ack'],'crash':['none','before_commit','after_effect']},configurations={},properties={p:p for p in v5.PROPS},unknowns=[],assumptions=['synthetic fixture contracts','sequential consumer','at most two attempts','recovery at scenario end, not a time bound'],contracts_used={x['name']:{'version':'fixture/1','status':'EXPERIMENTAL'} for x in ops});validate(d);return d
def result(props,status):return dict(verdict=dict.fromkeys(props,status),scenarios=0,steps=0,states_distinct=0,max_depth=0,witnesses={})
def check(d,budget=1000):
 validate(d);props=list(d['properties']);env=d['environment'];scenarios=list(itertools.product(*env.values()))
 configs=d['configurations'].get('confirms_enabled',[True]);n=len(scenarios)*(len(configs) if d['profile']=='legacy' else 1)
 if n>budget:return result(props,v5.B)
 if d['unknowns']:return result(props,v5.U)
 if d['profile']=='legacy':
  per=[];w={};steps=0
  for c in configs:
   failures=set()
   for row in scenarios:
    e=dict(zip(env,row));bad,k=v4.run(d,c,e['broker_outcome'],e['flag'],e['initial_id'],e['async_complete']);steps+=k;failures.update(bad)
    for p,t in bad.items():w.setdefault(p,dict(scenario=dict(e,confirms_enabled=c),steps=t,witness_size=len(t)))
   per.append({p:v5.R if p in failures else v5.V for p in props})
  return dict(verdict={p:per[0][p] if all(x[p]==per[0][p] for x in per) else 'CONDITIONAL' for p in props},scenarios=n,steps=steps,states_distinct=None,max_depth=None,witnesses=w)
 # Backend adapter interprets canonical control flow, not frontend parameters.
 flow=d['control_flow'];names=lambda m:[x['name'] for x in flow[m]]
 c=dict(v6.CONTRACTS[x] for x in names('Publish')+names('Retry'));consume=names('Consume');c.update(atomic='store.CommitEffectAndId' in consume,ack_first=consume[0]=='consumer.Ack',ttl=flow['Configure'][0]['arg'][1],delay=flow['Configure'][1]['arg'][1])
 w={};states=set();steps=depth=0
 for row in scenarios:
  e=dict(zip(env,row));bad,t=v5.simulate(c,e['first'],e['crash']);steps+=len(t);depth=max(depth,len(t))
  for x in t:states.update((v5.canonical(x['before']),v5.canonical(x['after'])))
  for p,tr in bad.items():w.setdefault(p,dict(scenario=e,steps=tr,witness_size=len(tr)))
 return dict(verdict={p:v5.R if p in w else v5.V for p in props},scenarios=n,steps=steps,states_distinct=len(states),max_depth=depth,witnesses=w)
def main():
 expected={'baseline':[], 'new_id':['stable_identity','at_most_once'],'ack_first':['ack_after_persist','recovered_within_bound'],'expired_dedup':['at_most_once'],'no_retry':['recovered_within_bound'],'di_unconfirmed':['confirmed_before_mark','recovered_within_bound'],'non_atomic':['at_most_once'],'whitespace':[]};out={};docs=ROOT/'canonical';docs.mkdir(exist_ok=True)
 for k,src in v6.MUTANTS.items():
  d=delivery(src)
  if k in expected:
   assert 'parameters' not in d;assert v5.canonical(d)==v5.canonical(delivery(src));r=check(json.loads(json.dumps(d)));assert r['verdict']=={p:v5.R if p in expected[k] else v5.V for p in v5.PROPS},(k,r['verdict']);assert check(d,0)['verdict']==dict.fromkeys(v5.PROPS,v5.B);(docs/f'{k}.json').write_text(json.dumps(d,indent=2));out[k]=r
  else:assert d['status']=={'unknown':'UNKNOWN','unsupported':'UNSUPPORTED'}[k];out[k]=d
 assert v5.canonical(delivery(v6.BASE))==v5.canonical(delivery(v6.MUTANTS['whitespace']))
 old={}
 for k,(src,exp) in poc.cases.items():
  try:d=legacy(src);d['configurations']={'confirms_enabled':[True]};r=check(d);v=r['verdict']
  except (v5.GrammarLimit,v5.UnsupportedMechanism):v=dict.fromkeys(v4.PROPS,'UNSUPPORTED')
  if exp[0]=='UNKNOWN':assert all(x in ('UNKNOWN','UNSUPPORTED') for x in v.values())
  else:assert tuple(v.values())==(exp[0],exp[1],exp[1]),(k,v)
  old[k]=v
 d=delivery(v6.BASE);d['environment']['first']=['ack'];assert check(d,3)['scenarios']==3;assert check(d,2)['scenarios']==0
 (ROOT/'aep.schema.json').write_text(json.dumps(SCHEMA,indent=2));(ROOT/'v7_results.json').write_text(json.dumps(dict(legacy=old,delivery=out),indent=2));print('PASS',len(old),len(out),'cases; dynamic budget and deterministic export')
if __name__=='__main__':main()
