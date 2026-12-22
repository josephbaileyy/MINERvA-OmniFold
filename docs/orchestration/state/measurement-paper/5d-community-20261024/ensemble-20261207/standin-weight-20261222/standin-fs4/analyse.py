"""Is the leftover (stand-in run over real-weight run, 16 cells) larger than the fit's own noise? usage: analyse.py OUTDIR"""
import json,glob,sys,numpy as np
D={}
for f in sorted(glob.glob(sys.argv[1]+'/*.txt')):
    if f.endswith('.err.txt'): continue
    d=json.loads([l for l in open(f) if l.startswith('{')][-1]); D.setdefault(d['scenario'],[]).append(d)
rms=lambda v:float(np.sqrt(np.mean(np.square(v))))
allz=np.array([d['null16'] for v in D.values() for d in v]); print('null rms, all 12 runs: %.5f; per run %.5f to %.5f; largest single cell %.5f'%(rms(allz),min(map(rms,allz)),max(map(rms,allz)),abs(allz).max()))
rng=np.random.default_rng(1)
for s,v in D.items():
    L,Z,S=(np.array([d[k] for d in v]) for k in('leftover16','null16','shift16'))
    m=L.mean(0); se=L.std(0,ddof=1)/np.sqrt(len(L)); chi=float(np.sum((m/se)**2))
    # cell-mean leftover against what the null gives for a mean of 4 runs
    nm=rms(m); nn=rms(Z.mean(0)); draws=np.array([rms(allz[rng.choice(12,len(L),False)].mean(0)) for _ in range(4000)])
    b=[float((l@q)/(q@q)) for l,q in zip(L,S)]
    ex=rms(L)**2-rms(allz)**2
    print(f"{s:8} runs {len(v)} leftover rms {rms(L):.5f} max {abs(L).max():.5f} | null rms {rms(Z):.5f} max {abs(Z).max():.5f} | shift rms {rms(S):.4f} | excess rms {np.sign(ex)*abs(ex)**.5:.5f}"
          f" | mean over runs: rms {nm:.5f} (null {nn:.5f}; 95% of null draws under {np.quantile(draws,.95):.5f}) max {abs(m).max():.5f} | slope on shift {np.mean(b):+.4f} +- {np.std(b,ddof=1)/len(b)**.5:.4f} | max c-1 {max(d['max|c-1| 16'] for d in v):.4f} | mean of all cells {L.mean():+.5f} +- {L.mean(1).std(ddof=1)/len(v)**.5:.5f}")
# fraction of the universe's shift left over. leftover and shift share the real-weight run, whose noise pulls the plain slope down; the
# control shares it too, so the slope of (leftover - control) is free of that. 95% limits: Student t, one value per run
from math import sqrt
T1={3:2.353,7:1.895,11:1.796}
def pr(name,runs):
    b=[]
    for d in runs:
        l,z,q=(np.array(d[k]) for k in('leftover16','null16','shift16')); b.append(float(((l-z)@q)/(q@q)))
    n=len(b); m=np.mean(b); e=np.std(b,ddof=1)/sqrt(n); r=np.mean([rms(d['shift16']) for d in runs])
    print(f"{name:16} runs {n:2} fraction of the shift left {m:+.4f} +- {e:.4f}; one-sided 95% limit {m+T1[n-1]*e:+.4f}; mean shift rms {r:.4f} -> under {(m+T1[n-1]*e)*r:.5f} | per run {np.round(b,3).tolist()}")
print()
for s,v in D.items(): pr(s,v)
pr('flux3+process',D['flux3']+D['process'])
