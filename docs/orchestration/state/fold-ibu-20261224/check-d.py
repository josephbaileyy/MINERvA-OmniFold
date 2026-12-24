# review's own count for test D from T1's finished sums
import numpy as np, json
T="/home/agent/director-tools/hub/science/t1/"; h=np.load(T+"hist-1.npz",allow_pickle=False); v=json.load(open(T+"in/projection.json"))["views"]["M205"]; f=json.load(open(T+"in/four-results.json"))
c=np.array(v["cells"]); pub=np.array(v["f_B"])/np.array(f["projection"]); r=np.ones(224); r[c]=pub/np.array(v["prior_tune_v1"])
F=(h["minerva_M"]*r).sum(1)[c]; V=(h["minerva_VM"]*r**2).sum(1)[c]; N,B,VB=(h["minerva_"+k][c] for k in("N","B","VB")); D=N-B
for n,s in(("MINERvA",6.32/6.2433433768512),("ours",1.),("scaled",D.sum()/F.sum())):
    p=(D-s*F)/np.sqrt(N+VB+s*s*V); print(n,round(s,5),"bins",int((abs(p)>2).sum()),"G",round(float((p**2).mean()),3),"nearest to 2:",np.round(np.sort(abs(abs(p)-2))[:3],3))
from math import comb,erfc,sqrt
q=erfc(sqrt(2)); print("P(>=16)",sum(comb(205,i)*q**i*(1-q)**(205-i) for i in range(16,206)))
