import itertools as it,json
from pathlib import Path
from baseline import OPS,P,verify

def programs():
 for n in range(1,8):
  for seq in it.permutations(OPS+('BRANCH',),n):
   for t in (range(seq.index('BRANCH')+2,n+1) if 'BRANCH' in seq else [None]):
    yield tuple(t if x=='BRANCH' else x for x in seq)
def features(c):
 def before(a,b):return a in c and b in c and c.index(a)<c.index(b)
 return dict(identity='WRITE_ID' in c,read='READ' in c,branch=any(isinstance(x,int) for x in c),transaction='BEGIN' in c and 'COMMIT' in c,co_write=all(before('BEGIN',x) and before(x,'COMMIT') for x in ('WRITE_ID','WRITE_EFFECT')),effect_before_ack=before('WRITE_EFFECT','ACK'),identity_before_effect=before('WRITE_ID','WRITE_EFFECT'),commit_before_ack=before('COMMIT','ACK'))
def mine(rows):
 names=list(rows[0][1]); out=[]
 for a in ['all_guarantees',*P]:
  subset=[(c,f) for c,f in rows if f[a]]
  if not subset:continue
  for b in names:
   if b==a or b=='all_guarantees':continue
   for sign in (True,False):
    if not any(f[b]!=sign for c,f in rows):continue
    bad=next((c for c,f in subset if f[b]!=sign),None)
    out.append(dict(antecedent=a,consequent=b,value=sign,support=len(subset),counterexample=bad,holds=bad is None))
 return out

def main():
 codes=list(programs()); results={}
 for k,idem in ((0,False),(1,False),(2,False),(1,True)):
  rows=[]
  for c in codes:
   r=verify(c,k,idem)
   if r['invalid']:continue
   f=features(c);f.update({p:p not in r['violations'] for p in P});f['all_guarantees']=r['valid'];rows.append((c,f))
  laws=mine(rows); key=f"{k}_idem_{idem}"; results[key]=dict(admissible=len(rows),valid=sum(f['all_guarantees'] for c,f in rows),laws=laws)
  print(k,len(codes),len(rows),results[key]['valid'],len(laws),sum(x['holds'] for x in laws));print([x['consequent']+':'+str(x['value']) for x in laws if x['holds'] and x['antecedent']=='all_guarantees'])
 Path(__file__).with_name('results.json').write_text(json.dumps(results,indent=2))
if __name__=='__main__':main()
