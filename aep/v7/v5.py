import json, hashlib, itertools, time, copy
from pathlib import Path
import v4, v2, poc
from lark.exceptions import LarkError
ROOT=Path(__file__).parent
V='VERIFIED_IN_MODEL'; R='REJECTED'; U='UNKNOWN'; B='BUDGET_EXCEEDED'
class GrammarLimit(Exception): pass
class UnsupportedMechanism(Exception): pass
class UnresolvedUnknown(Exception): pass

def canonical(x): return json.dumps(x,sort_keys=True,separators=(',',':'))
def export(src):
    try: methods=v2.parser.parse(src)
    except LarkError as e: raise GrammarLimit(str(e)) from e
    unknown=[]; operations=[]
    def lower(block,stack):
        out=[]
        for op in block:
            tag=op[0]
            if tag=='call':
                _,name,awaited,arg=op
                if name in methods:
                    if not awaited or arg is not None or name in stack: raise UnsupportedMechanism(name)
                    body=lower(methods[name],stack+[name])
                    def safe(b): return all(x[0] not in ('assign','return') and (x[0]!='if' or safe(x[2]) and safe(x[3])) and (x[0]!='try' or safe(x[1]) and safe(x[2])) for x in b)
                    if not safe(body): raise UnsupportedMechanism(name)
                    out.extend(body); continue
                primitive=poc.REG.get(name)
                if primitive is None:
                    primitive='UNKNOWN_OP'; unknown.append(dict(operation=name,question='What are the effects and failure modes?',affects=list(v4.PROPS),resolution_status='unresolved'))
                if primitive=='pure_total':
                    if awaited or arg is not None: raise UnsupportedMechanism(name)
                    continue
                out.append(['op',primitive,awaited,arg])
            elif tag=='if': out.append(['if',op[1],lower(op[2],stack),lower(op[3],stack)])
            elif tag=='try': out.append(['try',lower(op[1],stack),lower(op[2],stack)])
            else: out.append(op)
        return out
    ir={k:lower(methods[k],[k]) for k in ('Handle','Relay')}
    def walk(block,path):
        for i,op in enumerate(block):
            p=path+[i]; operations.append(dict(id=f'op_{len(operations)+1}',path=p,instruction=op))
            if op[0]=='if': walk(op[2],p+['true']);walk(op[3],p+['false'])
            if op[0]=='try': walk(op[1],p+['body']);walk(op[2],p+['catch'])
    for k,b in ir.items(): walk(b,[k])
    return dict(schema='aep/0.2-experimental',control_flow=ir,operations=operations,unknowns=unknown,properties={'identity':'persisted_order is None or persisted_order == persisted_event','delivery':'marked subset accepted','confirmation':'marked subset confirmed'},environment={'broker_outcome':['reject','accept_ack','accept_lost_ack']},configurations={'confirms_enabled':[True,False]},contracts_used={k:dict(primitive=v,version='fixture/1',status='EXPERIMENTAL',evidence={'kind':'synthetic_fixture'},effects=[v]) for k,v in poc.REG.items()})

def legacy_check(doc,configs=(True,),budget=1000):
    if doc['unknowns']: return dict.fromkeys(v4.PROPS,U)
    if len(configs)*24>budget: return dict.fromkeys(v4.PROPS,B)
    return v4.check(doc,configs)[0]

# Independent bounded consumer/producer model. Inputs are manually authored AEP,
# not extracted from C#; each event is one explicit transition.
PROPS=['stable_identity','at_most_once','ack_after_persist','confirmed_before_mark','recovered_within_bound']
BASE=dict(retry=True,stable=True,atomic=True,ack_first=False,ttl=10,delay=2,confirms=True)
CASES={'baseline':{},'new_id':{'stable':False},'ack_first':{'ack_first':True},'expired_dedup':{'ttl':1},'no_retry':{'retry':False},'di_unconfirmed':{'confirms':False},'non_atomic':{'atomic':False}}
def simulate(c,first,crash):
    s=dict(ids=[],queue=[],dedup={},effects=0,acked=[],persisted=[],marked=[],confirmed=[],clock=0); trace=[]; bad={}
    def step(op,fn):
        before=copy.deepcopy(s);fn();trace.append(dict(op=op,before=before,after=copy.deepcopy(s)))
        checks={'stable_identity':len(set(s['ids']))<=1,'at_most_once':s['effects']<=1,'ack_after_persist':set(s['acked'])<=set(s['persisted']),'confirmed_before_mark':set(s['marked'])<=set(s['confirmed'])}
        for p,ok in checks.items():
            if not ok: bad.setdefault(p,copy.deepcopy(trace))
    def publish(mid,outcome):
        step('SEND',lambda:s['ids'].append(mid))
        if outcome!='reject':step('ACCEPT',lambda:s['queue'].append(mid))
        if c['confirms'] and outcome=='ack':step('CONFIRM',lambda:s['confirmed'].append(mid))
        if not c['confirms'] or outcome=='ack':step('MARK',lambda:s['marked'].append(mid))
    def consume(mid,fail):
        if mid in s['dedup'] and s['clock']-s['dedup'][mid]<c['ttl']:
            step('ACK_DUPLICATE',lambda:s['acked'].append(mid));return
        if c['ack_first']:step('ACK',lambda:s['acked'].append(mid))
        if fail=='before_commit':step('CRASH',lambda:None);return
        def effect():s['effects']+=1;s['persisted'].append(mid)
        if c['atomic']:
            def commit():effect();s['dedup'][mid]=s['clock']
            step('COMMIT_EFFECT_AND_ID',commit)
        else:
            step('COMMIT_EFFECT',effect)
            if fail=='after_effect':step('CRASH',lambda:None);return
            step('COMMIT_ID',lambda:s['dedup'].__setitem__(mid,s['clock']))
        if not c['ack_first']:step('ACK',lambda:s['acked'].append(mid))
    publish('m1',first)
    if s['queue']:
        consume(s['queue'].pop(0),crash)
        if crash!='none' and 'm1' not in s['acked']:consume('m1','none')
    step('ADVANCE_TIME',lambda:s.__setitem__('clock',c['delay']))
    if c['retry'] and not s['marked']:
        publish('m1' if c['stable'] else 'm2','ack')
        while s['queue']:consume(s['queue'].pop(0),'none')
    if s['effects']==0:bad['recovered_within_bound']=copy.deepcopy(trace)
    return bad,trace

def explore(c,budget=9):
    scenarios=list(itertools.product(('reject','ack','lost_ack'),('none','before_commit','after_effect')))
    if budget<len(scenarios):return dict(verdict=dict.fromkeys(PROPS,B),scenarios=0)
    states=set();w={};depth=steps=0
    for first,crash in scenarios:
        bad,t=simulate(c,first,crash);steps+=len(t);depth=max(depth,len(t))
        for x in t:states.update((canonical(x['before']),canonical(x['after'])))
        for p,trace in bad.items():w.setdefault(p,dict(scenario=dict(first=first,crash=crash),steps=trace,witness_size=len(trace)))
    return dict(verdict={p:R if p in w else V for p in PROPS},scenarios=len(scenarios),steps=steps,states_distinct=len(states),max_depth=depth,witnesses=w)

def main():
    results={}; docs=ROOT/'models';docs.mkdir(exist_ok=True)
    for k,(src,expected) in poc.cases.items():
        try:
            doc=export(src);assert canonical(doc)==canonical(export(src)); (docs/(k+'.json')).write_text(json.dumps(doc,indent=2)); verdict=legacy_check(doc)
        except (GrammarLimit,UnsupportedMechanism):verdict=dict.fromkeys(v4.PROPS,'UNSUPPORTED')
        if expected[0]=='UNKNOWN':assert all(x in (U,'UNSUPPORTED') for x in verdict.values()),(k,verdict)
        else:assert tuple(verdict.values())==(expected[0],expected[1],expected[1]),(k,verdict)
        results[k]=verdict
    assert legacy_check(export(v2.BASE),budget=1)==dict.fromkeys(v4.PROPS,B)
    assert legacy_check(export(v2.BASE),(True,False))['confirmation']=='CONDITIONAL'
    e2={k:explore(BASE|delta) for k,delta in CASES.items()}
    expected={'baseline':{},'new_id':{'stable_identity':R,'at_most_once':R},'ack_first':{'ack_after_persist':R,'recovered_within_bound':R},'expired_dedup':{'at_most_once':R},'no_retry':{'recovered_within_bound':R},'di_unconfirmed':{'confirmed_before_mark':R},'non_atomic':{'at_most_once':R}}
    for k,checks in expected.items():
        assert all(e2[k]['verdict'][p]==v for p,v in checks.items()),(k,e2[k]['verdict'])
    assert all(x==V for x in e2['baseline']['verdict'].values()),e2['baseline']['verdict']
    assert explore(BASE,1)['verdict']['at_most_once']==B
    (ROOT/'results.json').write_text(json.dumps(dict(legacy=results,end_to_end=e2),indent=2))
    print('PASS',len(results),'legacy cases;',len(e2),'manual end-to-end cases;',sum(x['scenarios'] for x in e2.values()),'end-to-end scenarios')
    for k,x in e2.items():print(k,x['verdict'])
if __name__=='__main__':main()
