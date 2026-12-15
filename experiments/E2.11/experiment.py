import itertools,json
from collections import deque

def explore(initial,steps,properties):
 q=deque([initial]); paths={initial:[]}; failures={}; edges=0
 while q:
  s=q.popleft()
  for name,p in properties.items():
   if name not in failures and not p(s): failures[name]=paths[s]
  for action,t in steps(s):
   edges+=1
   if t not in paths: paths[t]=paths[s]+[[action,t]];q.append(t)
 return dict(states=len(paths),edges=edges,verdicts={p:p not in failures for p in properties},witnesses=failures)

def stock(policy):
 # two requests, one unit; each terminal decision is accept or reject
 def steps(s):
  a,b=s
  for j in range(2):
   if s[j]:continue
   allowed=policy=='unrestricted' or (policy=='quota' and j==0) or (policy=='central' and 1 not in s)
   t=list(s);t[j]=1 if allowed else 2
   yield f'decide_{j}',tuple(t)
 return explore((0,0),steps,{'no_oversell':lambda s:s.count(1)<=1,'all_requests_accepted':lambda s:2 not in s,'offline_decision':lambda s:policy!='central','quota_honored':lambda s:policy!='quota' or s[0]!=2})

def payment(retry,idem,query):
 # phase 0 send, 1 ambiguous, 2 confirmed, 3 abandoned; one ambiguous response max
 def steps(s):
  phase,e=s
  if phase==0:
   yield 'accepted_confirmed',(2,1);yield 'accepted_response_lost',(1,1);yield 'not_accepted_response_lost',(1,0)
  elif phase==1:
   if query:
    yield 'authoritative_query_then_resolve',(2,1)
   elif retry:yield 'retry_confirmed',(2,1 if idem else e+1)
   else:yield 'stop',(3,e)
 return explore((0,0),steps,{'at_most_once':lambda s:s[1]<=1,'terminal_effect':lambda s:s[0] not in (2,3) or s[1]==1,'terminal_confirmed':lambda s:s[0]!=3})

def provisioning(order,comp,atomic):
 # phase 0 start, 1 first success, 2 terminal; effects A/B; outcome 0 pending,1 success,2 failure
 def steps(s):
  p,a,b,o=s
  if p==0:
   if atomic:
    yield 'atomic_success',(2,1,1,1);yield 'atomic_failure',(2,0,0,2)
   else:
    yield 'first_rejected',(2,0,0,2);yield 'first_success',(1,int(order==0),int(order==1),0)
  elif p==1:
   yield 'second_success',(2,1,1,1)
   if comp=='reliable':yield 'second_rejected_compensated',(2,0,0,2)
   else:
    yield 'second_rejected',(2,a,b,2)
    if comp=='fallible':yield 'second_rejected_compensated',(2,0,0,2)
 return explore((0,0,0,0),steps,{'always_consistent':lambda s:s[1]==s[2],'terminal_consistent':lambda s:s[0]!=2 or s[1]==s[2],'success_complete':lambda s:s[3]!=1 or s[1]==s[2]==1,'failure_clean':lambda s:s[3]!=2 or s[1]==s[2]==0})

r={'stock':[], 'payment':[], 'provisioning':[]}
for p in ('unrestricted','quota','central'):r['stock'].append(dict(policy=p,**stock(p)))
for retry,idem,query in itertools.product((False,True),repeat=3):r['payment'].append(dict(retry=retry,idempotent=idem,query=query,**payment(retry,idem,query)))
for order,comp,atomic in itertools.product(range(2),('none','fallible','reliable'),(False,True)):r['provisioning'].append(dict(order=order,compensation=comp,atomic=atomic,**provisioning(order,comp,atomic)))
assert not any(all(x['verdicts'].values()) for x in r['stock'])
assert sum(all(x['verdicts'].values()) for x in r['payment'])==5
assert sum(all(x['verdicts'].values()) for x in r['provisioning'])==6
assert sum(x['verdicts']['terminal_consistent'] for x in r['provisioning'])==8
for k,v in r.items():print(k,len(v),sum(x['states'] for x in v),sum(x['edges'] for x in v),sum(all(x['verdicts'].values()) for x in v))
with open('results.json','w') as f:json.dump(r,f,indent=2)
