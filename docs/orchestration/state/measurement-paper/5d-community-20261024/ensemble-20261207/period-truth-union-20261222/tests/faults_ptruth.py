"""Plants 22 faults, each in its own copy of this package, and expects the tests to fail.

    python3 tests/faults_ptruth.py <this package, absolute> <a python with numpy>
"""
import subprocess,sys,shutil,os
from pathlib import Path
P=Path(sys.argv[1]); py=sys.argv[2]
M=[("remote_ptruth.py",'if h.hexdigest() != digest:','if False:'),
("remote_ptruth.py",'i[x == e[-1]] = len(e) - 2','pass'),
("remote_ptruth.py",'side="right") - 1','side="left") - 1'),
("remote_ptruth.py",'| os.O_NOATIME',''),
("remote_ptruth.py",'rc = 3 if period else max(rc, 4) if rc != 3 else 3','rc = max(rc, 4)'),
("remote_ptruth.py",'np.nan_to_num(wt.astype(np.float64)[m], nan=0.0, posinf=0.0, neginf=0.0)','wt.astype(np.float64)[m]'),
("remote_ptruth.py",'* (-len(raw) % 512))\n    stream.flush()','* (-len(raw) % 512))'),
("build_ptruth.py",'need(r <= RTOL if k != "n" else r == 0','need(True'),
("build_ptruth.py",'need(sha(raw) == m["sha256"]','need(True'),
("build_ptruth.py",'need(r["rows_equal"] and r["xsec_max_rel"] <= RTOL','need(r["rows_equal"]'),
("build_ptruth.py",'need(r["rows_equal"] and r["xsec_max_rel"] <= RTOL','need(r["xsec_max_rel"] <= RTOL'),
("build_ptruth.py",'need(abs(r) <= 1e-9','need(True'),
("build_ptruth.py",'== ("s5p-mc-truth-pred/1", *source)','!= ()'),
("build_ptruth.py",'need((sha(raw), len(raw)) == (digest, int(size))','need(True'),
("build_ptruth.py",'phi[parent] / vu','phi[parent] / vf[parent]'),
("build_ptruth.py",'worst <= LIMIT and lost == 0','worst <= LIMIT'),
("build_ptruth.py",'worst <= LIMIT and lost == 0','lost == 0'),
("build_ptruth.py",'meta_field="meta_json")','meta_field="meta")'),
("build_ptruth.py",'except Exception as e:','except (Stop, common.Refused) as e:'),
("build_ptruth.py",'            shutil.rmtree(tmp)','            pass'),
("build_ptruth.py",'        need(not final.exists(), f"{final} exists")\n        tmp.mkdir()','        tmp.mkdir()'),
("build_ptruth.py",'return 1 if over or missing else 0','return 0'),
]

# each fault in its own copy of the package beside the original, 6 at a time; the original is never touched
from concurrent.futures import ThreadPoolExecutor
def one(x):
    i,(f,a,b)=x; q=P.parent/f"{P.name}.mut{i}"; shutil.copytree(P,q)
    try:
        p=q/f; o=p.read_text(); assert a in o,(f,a); p.write_text(o.replace(a,b,1))
        subprocess.run(["/usr/bin/python3","-I","-B",str(q/"mk_ptruth.py")],stdout=subprocess.DEVNULL,check=True)
        r=subprocess.run([py,"-B",str(q/"tests/test_ptruth.py")],capture_output=True,text=True)
        return i,r.returncode!=0,f,a[:60]
    finally: shutil.rmtree(q)
with ThreadPoolExecutor(6) as ex: res=list(ex.map(one,enumerate(M)))
for i,k,f,a in res: print("KILLED" if k else "SURVIVED",i,f,a)
print(sum(r[1] for r in res),"of",len(M))
