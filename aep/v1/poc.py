import re,json,pathlib
ROOT=pathlib.Path(__file__).parent
BASE='''async Task Handle(Order order) {
    await db.BeginAsync();
    db.TrackOrder(order);
    db.TrackEvent(order.Id);
    await db.FlushAsync();
    await db.CommitAsync();
}
async Task Relay(Event e) {
    await broker.PublishConfirmedAsync(e);
    await db.MarkSentAsync(e);
}
'''
# Closed fixture grammar; contracts are assumptions, not EF/RabbitMQ claims.
REG={'db.BeginAsync':'BEGIN','db.TrackOrder':'TRACK_ORDER','db.TrackEvent':'TRACK_EVENT','db.FlushAsync':'FLUSH','db.CommitAsync':'COMMIT','broker.PublishConfirmedAsync':'SEND_CONFIRMED','broker.PublishAsync':'SEND','db.MarkSentAsync':'MARK_SENT'}
def extract(src):
    flows={}; unknown=[]; flow=None
    for n,line in enumerate(src.splitlines(),1):
        s=line.strip()
        if not s: continue
        m=re.fullmatch(r'async Task (\w+)\([^)]*\) \{',s)
        if m: flow=m[1];flows[flow]=[];continue
        if s=='}': flow=None;continue
        m=re.fullmatch(r'(await )?([\w.]+)\(([^()]*)\);',s)
        if not m or flow is None or m[2] not in REG: unknown.append(n);continue
        flows[flow].append({'op':REG[m[2]],'await':bool(m[1]),'arg':m[3],'line':n})
    return {'version':1,'flows':flows,'unknown':unknown}
def check(ir):
    if ir['unknown']: return 'UNKNOWN', 'unsupported syntax or call'
    f=ir['flows']; h=f.get('Handle',[]); r=f.get('Relay',[])
    if [x['op'] for x in h]!=['BEGIN','TRACK_ORDER','TRACK_EVENT','FLUSH','COMMIT']: return 'UNKNOWN','unsupported transaction shape'
    if not all(h[i]['await'] for i in (0,3,4)): return 'UNKNOWN','unawaited transaction operation'
    if h[2]['arg']!='order.Id': return 'UNKNOWN','identity not established'
    if len(r)!=2 or r[1]['op']!='MARK_SENT' or r[0]['op'] not in ('SEND','SEND_CONFIRMED'): return 'UNKNOWN','unsupported relay shape'
    if not r[1]['await']: return 'UNKNOWN','unawaited mark'
    # enumerate broker outcomes; confirmed awaited failure prevents mark under fixture contract
    for accepted in (False,True):
        mark=accepted if r[0]['op']=='SEND_CONFIRMED' and r[0]['await'] else True
        if mark and not accepted: return 'REJECTED','broker refuses; mark sent still executes'
    return 'VERIFIED_IN_MODEL','mark sent implies accepted (only this safety property)'
CASES={'baseline':(BASE,'VERIFIED_IN_MODEL'),'no_confirm':(BASE.replace('PublishConfirmedAsync','PublishAsync'),'REJECTED'),'no_await':(BASE.replace('await broker.','broker.'),'REJECTED'),'commit_early':(BASE.replace('await db.FlushAsync();\n    await db.CommitAsync();','await db.CommitAsync();\n    await db.FlushAsync();'),'UNKNOWN'),'unknown_wrapper':(BASE.replace('broker.PublishConfirmedAsync','wrapper.PublishAsync'),'UNKNOWN'),'catch':(BASE.replace('await broker.PublishConfirmedAsync(e);','try { await broker.PublishConfirmedAsync(e); } catch {}'),'UNKNOWN'),'identity':(BASE.replace('order.Id','other.Id'),'UNKNOWN')}
if __name__=='__main__':
    results=[]
    for name,(src,expected) in CASES.items():
        (ROOT/(name+'.cs')).write_text(src); ir=extract(src); (ROOT/(name+'.json')).write_text(json.dumps(ir,indent=2)); verdict,reason=check(ir); assert verdict==expected,(name,verdict); compact=';'.join(k+':'+','.join(x['op']+('!' if x['await'] else '') for x in v) for k,v in ir['flows'].items())+';unknown='+str(ir['unknown']); results.append(dict(case=name,verdict=verdict,reason=reason,source_chars=len(src),compact_chars=len(compact),compact=compact))
    (ROOT/'results.json').write_text(json.dumps(results,indent=2)); print(json.dumps(results,indent=2))
