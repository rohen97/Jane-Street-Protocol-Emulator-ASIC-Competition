"""Replay saved V5.2 trials and acquire fresh adaptive samples from RTL."""
import csv,random,statistics
from lab import HERE,Lab
rows=list(csv.DictReader((HERE.parent/'v52/results/boundary.csv').open()))
halves=sorted({int(r['half_ns']) for r in rows})
gaps=sorted({int(r['gap_ns']) for r in rows})
def search(probe,method,seed):
    seen={}
    def ask(i):
        if i not in seen:
            seen[i]=probe(i)
        return seen[i]
    if method=='binary':
        a,b=-1,len(halves)
        while b-a>1:
            mid=(a+b)//2
            if ask(mid): b=mid
            else: a=mid
    else:
        order=[0,5,11,16,22] if method=='uniform' else random.Random(seed).sample(range(len(halves)),5)
        for i in order: ask(i)
    first=min((i for i,v in seen.items() if v),default=len(halves))
    return [seen.get(i,i>=first) for i in range(len(halves))],seen

def score(truth,method,seed):
    pred,seen=search(truth.__getitem__,method,seed)
    return len(seen),sum(a!=b for a,b in zip(pred,truth)),sum(a and not b for a,b in zip(pred,truth))

for name in ('asic','pair125','injected hole'):
    for method in ('uniform','random','binary'):
        counts=[]
        for gap in gaps:
            truth=[int(r['asic' if name=='injected hole' else name])==30 for r in rows if int(r['gap_ns'])==gap]
            if name=='injected hole': truth[17]=False
            for seed in range(100 if method=='random' else 1):
                counts.append(score(truth,method,seed))
        print(name,method,'queries / errors / false safe per map',*[round(statistics.mean(x)*9,2) for x in zip(*counts)])

lab=Lab()
for gap in (5,40,520):
    def probe(i):
        return lab.pair(halves[i],gap,8)['ok']
    pred,seen=search(probe,'binary',0)
    print('Live RTL gap',gap,'ns',[(halves[i],ok) for i,ok in seen.items()],
          'errors on unqueried points',sum(probe(i)!=x for i,x in enumerate(pred) if i not in seen))

metrics={r['Metric']:float(r['Value']) for r in csv.DictReader((HERE.parents[1]/'docs/verification/d317613/metrics.csv').open()) if '_r2r' not in r['Metric'] and '__ws__corner:' in r['Metric']}
for key,value in metrics.items():
    assert value>0
    print(key,round(value,4))
assert len(metrics)==6
for half in (200,240,500):
    print('Half period',half,'ns. Remaining budget after 190 ns and 0/10/20/40 ns extra delay:',*[half-190-delay for delay in (0,10,20,40)])
