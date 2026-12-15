import itertools,json,time
from collections import Counter
from pathlib import Path
from baseline import OPS,verify
ALPHABET=OPS+('BRANCH',)
def expand(seq):
    targets=range(seq.index('BRANCH')+2,len(seq)+1) if 'BRANCH' in seq else [None]
    for t in targets: yield tuple(t if x=='BRANCH' else x for x in seq)
def exhaustive():
    for n in range(1,8):
        for seq in itertools.permutations(ALPHABET,n): yield from expand(seq)
def guided():
    for n in range(2,8):
        for subset in itertools.combinations(ALPHABET,n):
            s=set(subset)
            if not {'WRITE_EFFECT','ACK'}<=s:continue
            if 'BRANCH' in s and 'READ' not in s:continue
            deps={'ACK':{'WRITE_EFFECT'}}
            if 'BRANCH' in s:deps['BRANCH']={'READ'}
            def visit(prefix,left):
                if not left:
                    yield from expand(prefix);return
                for op in sorted(left):
                    if not deps.get(op,set())<=set(prefix):continue
                    yield from visit(prefix+(op,),left-{op})
            yield from visit((),s)
def run(generator,checker):
    start=time.perf_counter(); counts=Counter(); winners=[]
    for code in generator():
        counts['generated']+=1
        if not {'WRITE_EFFECT','ACK'}.issubset(code):continue
        counts['checked']+=1
        r=checker(code);counts['states']+=r['states']
        if r['valid']:winners.append(code)
    return dict(**counts,seconds=time.perf_counter()-start,winners=winners)
def main():
    out={}
    for crashes in (0,1,2):
        check=lambda c:verify(c,crashes)
        a=run(exhaustive,check);b=run(guided,check)
        assert set(a['winners'])==set(b['winners']),crashes
        out[str(crashes)]={'exhaustive':a,'guided':b,'equal':True}
        print(crashes,{k:{x:y for x,y in v.items() if x!='winners'} for k,v in [('exhaustive',a),('guided',b)]},'winners',len(a['winners']),flush=True)
    Path(__file__).with_name('results.json').write_text(json.dumps(out,indent=2))
if __name__=='__main__':main()
