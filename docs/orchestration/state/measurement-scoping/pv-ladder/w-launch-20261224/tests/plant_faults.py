"""Plant one fault at a time in a private copy of the package and run the named test classes; one nobody catches is SURVIVED.

    python3 -B tests/plant_faults.py <scratch folder> [<numbers, comma-separated>] [<how many at once>]     (needs LightGBM and scikit-learn)"""
import re, shutil, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
R=Path(__file__).resolve().parents[7]; REL="docs/orchestration/state/measurement-scoping/pv-ladder/w-launch-20261224"
KEEP=[REL,"docs/orchestration/fleet-power","docs/orchestration/fleet-hosts.txt","nd-unfolding","2d-unfolding","docs/orchestration/state/measurement-scoping/pv-ladder/w-study-20261223",
 "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/gencmp139-20261222","docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/arrays-a-20261210"]
M=[("job.sh",'[ "$rc" -ne 0 ] || [ -s "products/$1.npz" ] || rc=97',':',"Job"),
("job.sh",'[ -z "$f" ] || end 3','true || end 3',"Job"),
("job.sh",'[ "$need" -le "$(left)" ] || end 5','true || end 5',"Job"),
("job.sh",'need=$(( sum / LANES + $(longest) + RESERVE ))','need=0',"Job"),
("job.sh",'[ -z "$(failed)" ] || break','true',"Job"),
("job.sh",'|| { echo "no time for $r and what follows"; break; }','|| true',"Job"),
("job.sh",'[ "$n" -eq "${#ROWS[@]}" ] || end 4','true || end 4',"Job"),
("job.sh",'-ge "$LANES" ]; do wait -n','-ge 9 ]; do wait -n',"Job"),
("job.sh",'row "$r" & done\nwait\n','row "$r" & done\n',"Job"),
("job.sh",'sha256sum -c --quiet --strict sent.sha256 || end 2 "STOP a sent file changed"','true',"Job"),
("job.sh",'&& conda activate "$ENVP" || end 2 "STOP conda"','; true',"Job"),
("job.sh",'-c 32 --mem=56G','-c 16 --mem=56G',"Package Job"),
("job.sh",'--mem=56G','--mem=112G',"Job"),
("job.sh",'> report.json 2> analyze.err','| tee report.json 2> analyze.err',"Job"),
("job.sh",'LIMIT=7200','LIMIT=9000',"Package"),
("job.sh",'{tune_v1,genie_mec,nuwro,gibuu}','{tune_v1,genie_mec,nuwro,nuwro}',"Whole"),
("job.sh",'in products > "rows/$1.log"','in tmp > "rows/$1.log"',"Whole"),
("job.sh",'"$V/w_study_analyze.py" in products','"$V/w_study_analyze.py" in tmp',"Whole"),
("preflight.py",'if sorted(rows) != sorted(plan["runs"]):','if sorted(rows) == sorted(plan["runs"]):',"Whole"),
("fetch_remote.sh",'[ -d "$PW" ] && [ ! -L "$PW" ] ||','false ||',"Remote"),
("fetch_remote.sh",'show "rows/${f##*/}"','true',"Remote"),
("mk_wstudy.py",'b" -q regular "','b" -q debug "',"Package Remote"),
("mk_wstudy.py",'"nuwro", "gibuu")}}','"nuwro", "nuwro_sq")}}',"Package"),
("order.txt",'5D-round-0\n5D-closure','5D-closure\n5D-round-0',"Package"),
]
def one(k):
    f,a,b,cls=M[k]; d=Path(tempfile.mkdtemp(prefix="mut-",dir=sys.argv[1]))
    for r in KEEP:
        s=R/r; t=d/r
        t.parent.mkdir(parents=True,exist_ok=True)
        shutil.copytree(s,t,dirs_exist_ok=True) if s.is_dir() else shutil.copy(s,t)
    p=d/REL/f; x=p.read_text(); assert x.count(a)==1,(k,x.count(a)); p.write_text(x.replace(a,b))
    if f in ("job.sh","preflight.py"): subprocess.run([sys.executable,"-B",str(d/REL/"mk_wstudy.py")],check=True,capture_output=True)
    out=[]
    for c in cls.split():
        r=subprocess.run([sys.executable,"-B",str(d/REL/"tests/test_wstudy.py"),c],capture_output=True,text=True,timeout=170)
        ran=re.search(r"Ran (\d+) test",r.stderr); fails=re.findall(r"^(?:FAIL|ERROR): (\w+)",r.stderr,re.M)
        out.append((c,r.returncode,ran and ran[1],sorted(set(fails))))
    shutil.rmtree(d)
    v="CAUGHT" if any(o[1] for o in out) else "SURVIVED"
    return f"{v} {k} {f}: {a[:60]!r} -> {b[:40]!r} {out}"
sel=[int(i) for i in sys.argv[2].split(",")] if len(sys.argv)>2 else range(len(M))
with ThreadPoolExecutor(int(sys.argv[3]) if len(sys.argv)>3 else 5) as ex:
    for l in ex.map(one,sel): print(l,flush=True)
