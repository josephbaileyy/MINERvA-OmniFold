"""Deliberate faults in py/c6a_columns.py: test_c6a_columns.py has to fail for each. One of them can't show, because a second check covers it (README)."""
import subprocess,shutil,os,sys,tempfile
D=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); P=sys.executable; src=open(D+"/py/c6a_columns.py").read()
M=[("PT, PZ = (0.0, 4.5)","PT, PZ = (0.0, 4.7)"),("(1.5, 60.0)","(1.3, 60.0)"),("(b[passed] != 0) & ",""),("& (b[w] >= 0) & (b[w] < limit)\n","& (b[w] < limit)\n"),("& (b[w] >= 0) & (b[w] < limit)\n","& (b[w] >= 0)\n"),
("& (b[\"w_truth\"] < limit)",""),('xs if which == "background" else xs[:2]','xs'),('xs if which == "background" else xs[:2]','xs[:2]'),("np.where(np.isfinite(c[k]), c[k], UNSET)","c[k]"),('"w_bkg_GEANT_Neutron_", 1e6','"w_bkg_GEANT_Neutron_", 1e4'),('(("G_up", "0"), ("G_down", "1"))','(("G_up", "1"), ("G_down", "0"))'),
("np.where(zero, 1.0, c[g + i]","np.where(zero, 0.0, c[g + i]"),("len(at) == 1 and r[\"weights","len(at) >= 1 and r[\"weights"),("r[\"weights, largest deviation\"] <= TOL\n","True\n"),
("np.where(np.isnan(d), np.inf, d)","np.nan_to_num(d, nan=0)"),("TOL = 1e-6","TOL = 2e-6"),("not (r[\"not finite\"] or r[\"not filled\"]","not (r[\"not finite\"]"),("not (r[\"not finite\"] or ","not ("),(" or r[\"negative neutron weight\"])",")"),
(' and r["neutron weight differs from 1"] > 0',""),('r["passed"] is not True or not all(r[k][c] is True for k in TREES for c in CHECKS)','r["passed"] is not True'),('if r["npz_sha256"] != sha256(path)','if False'),
("ok[which] = ok[which] and d <= TOL","pass"),('"check 1": all(ok.values())','"check 1": True'),("(raw <= 0).sum()","(raw < 0).sum()"),
('["dev_P", "dev_P_ecal", "dev_proton"]','["dev_P", "dev_P_ecal"]'),("if np.array_equal(b[i:i + len(a)], a)]","]"),
('(x < 0).sum()), int((~np.isfinite(x))','0), int((~np.isfinite(x))'),('not (r["W_total: below 0"] or r["W_total: not finite"])','not r["W_total: below 0"]'),(' and r["W_total: differs from 1"] > 0',""),(' and r["KE_n: above 0"] > 0',""),
('(~(np.isfinite(x) & (x >= 0))).sum()','(x < 0).sum()'),('int((x > 100).sum())','int((x > 1000).sum())'),('np.average(x, weights=w)','np.average(x)'),
('r[k][c + " good"] is True for r in recs for k in TREES','r[k][c + " good"] is True for r in recs for k in ["signal"]'),(' and k.split("_", 1)[1] not in set(OPTIONAL) - set(good)',"")]
def one(m):
    d=tempfile.mkdtemp(); os.makedirs(d+"/py"); shutil.copytree(D+"/test",d+"/test"); assert src.count(m[0])==1,(src.count(m[0]),m[0])
    open(d+"/py/c6a_columns.py","w").write(src.replace(*m)); r=subprocess.run(["nice","-n","19",P,"-I","-B","-W","ignore",d+"/test/test_c6a_columns.py","-f"],capture_output=True,text=True); shutil.rmtree(d); return r.returncode!=0
from concurrent.futures import ThreadPoolExecutor
with ThreadPoolExecutor(6) as e: R=list(e.map(one,M))
print(sum(R),"of",len(R),"faults caught"); [print("NOT CAUGHT:",m) for m,r in zip(M,R) if not r]
