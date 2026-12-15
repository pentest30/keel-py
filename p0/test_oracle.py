import itertools,json
from oracle import solve
from checker import check

def model(n,edges,safe,initial=(0,)):
    return dict(states=list(range(n)),initial=list(initial),edges=[list(x) for x in edges],safe=list(safe))

def subsets(xs):
    return ([x for j,x in enumerate(xs) if mask>>j&1] for mask in range(1<<len(xs)))

cases=[('unreachable_bad',model(3,[(0,1),(1,1)],[0,1]),'VERIFIED'),('reachable_bad',model(3,[(0,1),(1,2)],[0,1]),'REJECTED'),('initial_bad',model(1,[],[]),'REJECTED'),('safe_deadlock',model(1,[],[0]),'VERIFIED'),('multiple_initial',model(2,[],[0],(0,1)),'REJECTED')]
for name,m,v in cases:
    c=solve(m);assert c['verdict']==v and check(m,c),name
# Independent relational oracle: Floyd-Warshall, not BFS.
counts={'VERIFIED':0,'REJECTED':0}; total=0
for n in range(1,4):
    for edges in subsets(list(itertools.product(range(n),repeat=2))):
        reach=[[a==b or (a,b) in edges for b in range(n)] for a in range(n)]
        for k in range(n):
            for a in range(n):
                for b in range(n):reach[a][b]|=reach[a][k] and reach[k][b]
        for initial in subsets(list(range(n))):
            if not initial:continue
            for safe in subsets(list(range(n))):
                m=model(n,edges,safe,initial)
                expected='VERIFIED' if all(not reach[a][b] or b in safe for a in initial for b in range(n)) else 'REJECTED'
                c=solve(m);assert c['verdict']==expected and check(m,c)
                counts[expected]+=1;total+=1
m=cases[0][1];c=solve(m);assert not check(m,dict(c,closure=[0]));assert not check(m,dict(c,closure=[0,1,2]));assert not check(m,dict(c,model_hash='wrong'))
m=cases[1][1];c=solve(m);assert not check(m,dict(c,trace=[0,2]));assert solve(m,1)['verdict']=='UNKNOWN'
r=dict(analytical_cases=len(cases),exhaustive_models=total,verdicts=counts,negative_certificate_tests=4,budget_tests=1)
print(r);open('results.json','w').write(json.dumps(r,indent=2))
