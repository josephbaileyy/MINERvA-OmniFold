"""How much does the change of the charged-pion mass from 135 to 139.57 MeV move the prior's hadronic spectra? Prior only; no unfolded value is used.
usage: python3 -I -B prior_shift.py"""
import csv, json, sys, hashlib
from pathlib import Path
import numpy as np
H=Path.home()/"director-tools/hub"; sys.path.insert(0,str(H/"spectra-errors-20261224"))
from spectra_errors import sums
ROOT=Path("/home/agent/ibu-chi-data/copyhome/closure-20261222T054338Z/unpacked")
P=H/"science/t1h/in/projection.json"; assert hashlib.sha256(P.read_bytes()).hexdigest()=="e673fd9452ec5f0829c31b62066d28be48eae9e5628266ca810ebaf0617344f2"
V=json.loads(P.read_text())["views"]
rows=[w for w in csv.DictReader(open(H/"v2-projection-20261222/CLOSURE-FILES.tsv"),delimiter="\t") if not w["class"].startswith("ll5d")]
def truth(pick):
    o=[]
    for w in rows:
        if not pick(w["member"]): continue
        p=ROOT/w["path"].split("/josephrb/")[1]; assert hashlib.sha256(p.read_bytes()).hexdigest()==w["sha256"]
        d=np.load(p,allow_pickle=False); assert json.loads(str(d["meta"]))["definition"]=="135"
        o.append((np.nan_to_num(d["union_xtrue"]),[d[f"union_edges_{i}"] for i in range(5)]))
    return o
(full,edges),=truth(lambda m:m.startswith("L-5D-PV_e_closure_tune_v1")); A=sums(full,edges)
print("1. The change of mass. 135 MeV: the closure file whose truth is the prior, with all simulated events. 139.57 MeV: prior_tune_v1 of projection.json.")
for k,v in (("E_avail","P-Eav"),("q3","P-q3"),("W","P-W"),("E_avail,W","J-Eav-W"),("E_avail,q3","J-Eav-q3")):
    w=V[v]; a=A[k][np.array(w["cells"])]; b,f,s=(np.array(w[x]) for x in ("prior_tune_v1","f_B","sigma")); r=b/a-1; q=np.abs(r)/(s/f); z=np.abs(1-a/b)/(s/f); i=np.abs(r).argmax(); j=q.argmax()
    print(f"{k:11s} total ratio {b.sum()/a.sum():.6f}; largest change {100*r[i]:+.2f}% of the old value ({100*(1-a[i]/b[i]):+.2f}% of the new) in {w['labels'][i]}; in relative uncertainties {q[j]:.2f} ({z[z.argmax()]:.2f} from the new value); median {100*np.median(np.abs(r)):.2f}%; bins beyond 1%: {(np.abs(r)>.01).sum()}/{len(a)}; cross section that changes bins {50*np.abs(b/b.sum()-a/a.sum()).sum():.2f}%")
print("\n2. Why the 40 nominal closure files are not used for this. Same mass, 135 MeV: their truth against the prior above, in the five-dimensional bins of the analysis (14 pT bins).")
PT=[0,.07,.15,.25,.33,.4,.47,.55,.7,.85,1,1.25,1.5,2.5,4.5]
def analysis(x,e):
    """Bin contents with the files' finer pT bins added up to those of the analysis."""
    vol=np.ones(())
    for k in e: vol=np.multiply.outer(vol,np.diff(k))
    at=[int(np.flatnonzero(np.isclose(e[0],q))[0]) for q in PT]; assert at[0]==0 and at[-1]==len(e[0])-1
    return np.add.reduceat(x*vol,at[:-1],axis=0)
fa=analysis(full,edges)
N=truth(lambda m:m.startswith("nominal_a0_s800")); same=empty=other=0
for t,ed in N:
    t=analysis(t,ed); m=fa>0; e=m&(t==0); g=m&(t>0); same+=int(np.isclose(t[g],fa[g],rtol=1e-9,atol=0).sum()); empty+=int(e.sum()); other+=int((~np.isclose(t[g],fa[g],rtol=1e-9,atol=0)).sum())+int(((fa==0)&(t>0)).sum())
print(f"{len(N)} files: {same} filled bins equal to the prior, {empty} empty although the prior has a value, {other} different.")
c=np.array(V["J-Eav-q3"]["cells"]); L=V["J-Eav-q3"]["labels"]; h=np.array([sums(t,e)["E_avail,q3"][c] for t,e in N])/A["E_avail,q3"][c]
for k in np.flatnonzero(h.mean(0)<.99): print(f"  {L[k]}: the files hold {100*h[:,k].min():.0f} to {100*h[:,k].max():.0f}% of the prior, mean {100*h[:,k].mean():.0f}%")
print(f"  all other bins of (E_avail, q3): mean within {100*np.abs(h.mean(0)[h.mean(0)>=.99]-1).max():.2f}%")
