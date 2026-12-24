#!/usr/bin/env python3
"""launch/login_rows56.sh and launch/fetch_rows56.sh under bash with a fake NERSC: python3 -I launch/tests/test_login_rows56.py

git, Slurm, iris, lfs are fakes; the clone at M is a snapshot of the BOUND files with the producer filled into the tables. rows56_gates.py runs
for real, except `postrefs` and `preflight`, which read the stage. The fetch reads the folder the login made."""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[1] / "tests"), str(HERE.parent)]
import fill_rows56_pins as fill  # noqa: E402
import rows56_fixture as X  # noqa: E402

G, PKG, REPO = X.G, X.PKG, fill.REPO
M, FC = "c" * 40, "9" * 40
ST = "docs/orchestration/state/zz-"
BANK = ST + "bank.txt"
LOGIN, FETCH = PKG / "launch/login_rows56.sh", PKG / "launch/fetch_rows56.sh"


def put(p, text, mode=0o644):
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(text if isinstance(text, bytes) else text.encode())
    p.chmod(mode)


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        """The snapshot at M, once; each test gets hard links to it."""
        cls.top = Path(tempfile.mkdtemp(prefix="r56l-")).resolve()
        cls.src0 = cls.top / "src"
        for f in fill.bound_files():
            put(cls.src0 / f, (REPO / f).read_bytes())
        X.tables(cls.src0 / fill.PKG / "tables")
        put(cls.src0 / BANK, "ENS-STAGE-A DONE\n")
        with tempfile.TemporaryDirectory() as d:
            cls.smoke = X.fetch(G.smoke_members(G.load(d, X.tables(d))))
        put(cls.src0 / (ST + "fetch.txt"), cls.smoke)
        text = LOGIN.read_text()
        i, j = text.index(fill.BEGIN) + len(fill.BEGIN), text.index(fill.END)
        cls.login = text[:i] + "".join(f"{X.sha((cls.src0 / f).read_bytes())}  {f}\n" for f in fill.bound_files()) + text[j:]

    @classmethod
    def tearDownClass(cls):
        subprocess.run(["chmod", "-R", "u+rwX", str(cls.top)], check=True)
        shutil.rmtree(cls.top)

    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="t-", dir=self.top))
        self.ps, self.log, self.src = self.d / "ps", self.d / "calls", self.d / "src"
        self.ps.mkdir()
        shutil.copytree(self.src0, self.src)
        self.params()
        fake = {
            "git": f'''[ "$1" = clone ] && {{ mkdir -p "$4"; cp -a {self.src}/. "$4"; exit ${{T_CLONE:-0}}; }}
dir=$2; shift 2; [ "$1" = --no-pager ] && shift
case "$1" in
  checkout) echo "$4" > "$dir/../head" ;;
  rev-parse) case "$dir" in *producer-*) echo ${{T_PC:-${{dir##*producer-}}}} ;; *) echo ${{T_M:-$(cat "$dir/../head")}} ;; esac ;;
  status) [[ "$dir" == *"${{T_DIRTY:-none}}"* ]] && echo " M x" ;;
  worktree) mkdir -p "$5"; echo "worktree $5 $6" >> {self.log} ;;
  merge-base) [ "$3 $4" = "{FC} {M}" ] && [ -z "$T_NOTANC" ] || exit 1 ;;
  ls-tree) [ "$4" = "$T_LINK" ] && {{ printf '120000 blob %040d\\t%s\\n' 0 "$4"; exit 0; }}; [ -f "{self.src}/$4" ] && printf '100644 blob %040d\\t%s\\n' 0 "$4" ;;
  cat-file) cat "{self.src}/${{3#*:}}" ;;
esac; exit 0''',
            "squeue": f'''echo "squeue $*" >> {self.log}
case "$*" in *--start*) echo "x PENDING"; exit 0 ;; *" -n "*) [ -n "$T_SQN" ] && exit 1; [ -f {self.d}/q ] && cat {self.d}/q; exit 0 ;; esac
[ -n "$T_SQ" ] && exit 1; [ -n "$T_Q" ] && printf '%b\\n' "$T_Q"; [ -n "$T_QLATE" ] && [ -f {self.d}/seen ] && printf '%b\\n' "$T_QLATE"; touch {self.d}/seen; exit 0''',
            "sacct": f'''echo "sacct $*" >> {self.log}; case "$*" in *SubmitLine*) cat {self.d}/sub ;; *MaxRSS*) cat {self.d}/rows; [ -n "$T_SA2" ] && exit 1 ;; *) [ -n "$T_SA" ] && echo "$T_SA" ;; esac; exit ${{T_SARC:-0}}''',
            "iris": 'echo "m3246 x y 0 9"; echo "m3246_g x y ${T_USED:-100} 5000"',
            "lfs": 'echo "  /pscratch ${T_KB:-1000} ${T_KQ:-21474836480} 32212254720 - ${T_F:-1000} ${T_FQ:-10000000} 11000000 -"',
            "sbatch": f'''echo "sbatch $*" >> {self.log}; [ -n "$T_SBFAIL" ] && exit 1
j=; n=; t=; q=; arr=; for a in "$@"; do case "$p" in -J) n=$a ;; -t) t=$a ;; -q) q=$a ;; esac; case "$a" in --array=*) arr=${{a#--array=}} ;; esac; p=$a; done
id=501; r=; [ -n "$arr" ] && r="_[$arr]"; [ -n "$T_SHORT" ] && r="_[0,2,4,...]"; echo "$id$r|$n|PENDING|" > {self.d}/q
printf '%s' "sbatch $*" > {self.d}/line
rec="JobId=$id${{arr:+ ArrayJobId=$id ArrayTaskId=${{T_THR1-$arr}}${{T_THR2}}}} JobName=$n Account=m3246_g QOS=gpu_$q JobState=PENDING Reason=JobHeldUser NumNodes=1-1 TimeLimit=$t Features=gpu&a100"
echo "$rec" | sed "${{T_REC:-s/^//}}" > {self.d}/rec; [ -n "$T_SBLOST" ] && exit 1; echo $id''',
            "scontrol": f'''echo "scontrol $*" >> {self.log}; case "$1" in show) cat {self.d}/rec ;; release) exit ${{T_REL:-0}} ;; esac''',
            "scancel": f'''echo "scancel $*" >> {self.log}; [ -n "$T_STUCK" ] || rm -f {self.d}/q''',
            "py": f'''case "$4" in
  postrefs) echo "postrefs $*" >> {self.log}; printf '%b\\n' "${{T_PR-line\\n{{\\"postrefs\\": \\"PASS\\", \\"n\\": 8323, \\"failed\\": 0\\}}}}"; exit ${{T_PRRC:-0}} ;;
  preflight) echo "preflight $*" >> {self.log}; [ -n "$T_PF" ] && exit 2; p=; for a in "$@"; do [ "$p" = --out ] && o=$a; p=$a; done; echo '{{}}' > "$o"
    echo "{{\\"preflight\\": \\"OK\\", \\"census_sha256\\": \\"${{T_CS:-$(sha256sum "$o" | cut -c1-64)}}\\"}}"; [ -n "$T_PLAN" ] && {{ chmod u+w "${{o%/*}}/job/plan.json"; echo >> "${{o%/*}}/job/plan.json"; }}; exit 0 ;;
  packsmoke|production) o=$({sys.executable} "$@") || exit $?; sed "${{T_PS:-s/^//}}" <<< "$o"; exit 0 ;;
esac; exec {sys.executable} "$@"''',
            "cp": '/bin/cp "$@" || exit 1; [ -n "$T_CP" ] && [[ "${@: -1}" == */job/sbatch_rows56.sh ]] && echo "# x" >> "${@: -1}"; exit 0',
            "hostname": "echo login01"}
        for n, body in fake.items():
            put(self.d / "bin" / n, "#!/bin/bash\n" + body + "\n", 0o755)
        text = self.login
        for old, new in (("P=/pscratch/sd/j/josephrb\n", f"P={self.ps}\n"), ("PYL=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3", f"PYL={self.d}/bin/py"),
                         ("TO_K=5; TO_Q=20; TO_SB=60", "TO_K=1; TO_Q=10; TO_SB=10")):
            self.assertEqual(text.count(old), 1)
            text = text.replace(old, new)
        put(self.d / "login.sh", text)
        f = FETCH.read_text()
        self.assertEqual(f.count("PS=/pscratch/sd/j/josephrb\n"), 1)
        put(self.d / "fetch.sh", f.replace("PS=/pscratch/sd/j/josephrb\n", f"PS={self.ps}\n"))

    def params(self, **k):
        p = {"schema": "f0-rows56-params/1", "time_limit": "01:15:00", "throttle": 40, "need_kib": 2 * 10 ** 7, "need_inodes": 30000, "tasks": "0-520", "earlier": [],
             "smoke_fetch": f"{FC}:{ST}fetch.txt", "smoke_fetch_sha256": X.sha(self.smoke)} | k
        put(self.src / (ST + "params.json"), json.dumps(p))
        self.prm = f"{ST}params.json:{X.sha(json.dumps(p))}"

    def sh(self, script, *a, **env):
        e = {"PATH": f"{self.d}/bin:/usr/bin:/bin", "HOME": str(self.d)} | env
        return subprocess.run(["bash", str(self.d / script), *a], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=e, timeout=60, stdin=subprocess.DEVNULL)

    def go(self, mode, *a, exempt="-", **env):
        bank = f"{BANK}:{X.sha((self.src / BANK).read_bytes())}"
        args = {"postrefs": [], "packsmoke": [bank, exempt], "submit": [bank, exempt, self.prm]}[mode]
        return self.sh("login.sh", M, mode, *(a or args), **env)

    def calls(self, name=""):
        return [x for x in (self.log.read_text().splitlines() if self.log.exists() else []) if x.startswith(name)]

    def reset(self):
        subprocess.run(["chmod", "-R", "u+rwX", str(self.ps)], check=True)
        shutil.rmtree(self.ps)
        self.ps.mkdir()
        for n in ("calls", "seen", "q", "rec", "line"):
            (self.d / n).unlink(missing_ok=True)

    def pw(self, mode):
        got = [p for p in self.ps.iterdir() if re.fullmatch(rf"eav139-f0r56-{mode}-\d{{8}}T\d{{6}}Z", p.name)]
        self.assertEqual(len(got), 1, list(self.ps.iterdir()))
        return got[0]

    def stops(self, mode, text, *a, submitted=False, lock=False, **env):
        """The login refuses with this text; nothing was submitted, or what was submitted is cancelled and never released."""
        r = self.go(mode, *a, **env)
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertRegex(r.stdout, text)
        self.assertNotIn("SUBMITTED", r.stdout)
        self.assertEqual(bool(self.calls("sbatch")), submitted, r.stdout)
        self.assertEqual((self.ps / "eav139-f0-submit.lock").exists(), lock, r.stdout)
        self.reset()
        return r.stdout


class Login(Base):
    def test_postrefs(self):
        r = self.go("postrefs")
        self.assertEqual(r.returncode, 0, r.stdout)
        lines = r.stdout.splitlines()
        self.assertEqual(lines[lines.index("== postrefs"):][:4], ["== postrefs", "line", '{"postrefs": "PASS", "n": 8323, "failed": 0}', "postrefs rc=0"])
        self.assertRegex(lines[-1], r"^POSTREFS PASS PW=")
        self.assertEqual((self.calls("sbatch"), len(self.calls("postrefs"))), ([], 1))
        self.assertIn("delete-receipt-1123db85.tsv", self.calls("postrefs")[0])
        self.reset()
        for env in ({"T_PRRC": "3"}, {"T_PR": '{"postrefs": "FAIL", "n": 8323, "failed": 0}'}, {"T_PR": '{"postrefs": "PASS", "n": 8322, "failed": 0}'},
                    {"T_PR": '{"postrefs": "PASS", "n": 8323, "failed": 1}'}, {"T_PR": ""}):
            self.stops("postrefs", "postrefs did not PASS", **env)

    def test_packsmoke(self):
        r = self.go("packsmoke")
        self.assertEqual(r.returncode, 0, r.stdout)
        pw = self.pw("packsmoke")
        self.assertEqual(self.calls("sbatch"), [f"sbatch --parsable --hold -A m3246_g -C gpu -q debug -t 00:30:00 -N 1 --exclusive --no-requeue --gpus-per-node=4 -J eav139_f0k56 "
                                                f"-o {pw}/logs/%x_%j.out {pw}/job/sbatch_rows56.sh {pw} {M} {G.PRODUCER} smoke"])
        self.assertEqual([x.split()[1] for x in self.calls("scontrol")], ["show", "release"])
        self.assertIn(f"worktree {pw}/deploy/producer-{G.PRODUCER} {G.PRODUCER}", self.calls())
        self.assertIn("EAV139-LOG 501 1800 eav139_f0k56\n", r.stdout)
        self.assertRegex(r.stdout.splitlines()[-1], r"^SUBMITTED mode=packsmoke job=501 tasks=1 PW=")
        self.assertEqual((pw / "jobids.txt").read_text(), "501 eav139_f0k56\n")
        self.assertEqual((pw / "job/sbatch_rows56.sh").read_bytes(), (PKG / "gates/sbatch_rows56.sh").read_bytes())
        self.assertEqual(self.calls("scancel"), [])
        t = pw / "deploy/wrapper" / fill.PKG / "tables"
        args = self.calls("preflight")[0].split()
        for k, v in (("--tables", t), ("--expect-sums-sha256", X.sha((t / "SHA256SUMS").read_bytes())), ("--bank-verdict", pw / "job/bank-verdict.txt"),
                     ("--expect-read-set-sha256", X.sha((REPO / fill.F0 / "stage/tables/f0-read-set.tsv").read_bytes()))):
            self.assertEqual(args[args.index(k) + 1], str(v))
        self.assertFalse((self.ps / "eav139-f0-submit.lock").exists())

    def test_submit(self):
        r = self.go("submit")
        self.assertEqual(r.returncode, 0, r.stdout)
        pw = self.pw("submit")
        self.assertEqual(self.calls("sbatch"), [f"sbatch --parsable --hold -A m3246_g -C gpu -q regular -t 01:15:00 -N 1 --exclusive --no-requeue --gpus-per-node=4 --array=0-520%40 "
                                                f"-J eav139_f0p56 -o {pw}/logs/%x_%A_%a.out {pw}/job/sbatch_rows56.sh {pw} {M} {G.PRODUCER} array"])
        self.assertRegex(r.stdout, r"submit: tasks=521 \[0-520\] throttle=40 time_limit=01:15:00 node_h_max=2344500/3600")
        self.assertIn("SUBMITTED mode=submit job=501 tasks=521", r.stdout)

    def test_submit_reads_the_throttle_in_either_place(self):
        for env in ({"T_THR1": "0-520", "T_THR2": " ArrayTaskThrottle=40"}, {"T_THR2": " ArrayTaskThrottle=40"}):
            r = self.go("submit", **env)
            self.assertEqual(r.returncode, 0, r.stdout)
            self.reset()
        for env in ({"T_THR1": "0-520"}, {"T_THR1": "0-520%41"}, {"T_THR1": "0-519%40"}, {"T_THR2": " ArrayTaskThrottle=4"}):
            self.stops("submit", "array 501", submitted=True, **env)

    def test_the_readback_refuses_and_cancels(self):
        for sed, text in (("s/JobName=eav/JobName=x/", "is not eav"), ("s/m3246_g/m3246/", "is not eav139"), ("s/gpu_debug/gpu_regular/", "QOS"), ("s/JobHeldUser/Priority/", "held"),
                          ("s/1-1/2/", "one node"), ("s/00:30:00/00:40:00/", "time limit"), ("s/a100/cpu/", "Features"), ("s/JobId=501/JobId=502/", "JobId"),
                          ("s/$/ ArrayJobId=501/", "is an array"), ("s/$/ QOS=gpu_debug/", "2 QOS= fields"), ("p", "2 records")):
            out = self.stops("packsmoke", text, submitted=True, T_REC=sed)
            self.assertIn("cancelled ids=[501]", out)
        self.stops("submit", "ArrayJobId", submitted=True, T_REC="s/ArrayJobId=501/ArrayJobId=7/")

    def test_ways_out_after_the_sbatch(self):
        self.go("submit", T_REL="1")
        self.assertIn("scancel 501", self.calls("scancel"))              # an array's row 501_[0-520%40] is cancelled by its job id
        self.reset()
        self.stops("submit", "failed or timed out", submitted=True, lock=True, T_REL="1")
        out = self.stops("submit", "failed or timed out", submitted=True, lock=True, T_SBLOST="1")
        self.assertIn("EAV139-LOG 501 4500 eav139_f0p56", out)           # found by its name although the reply was lost
        self.stops("submit", "CANCEL FAILED", submitted=True, lock=True, T_REC="s/m3246_g/x/", T_STUCK="1")
        self.stops("submit", "CANCEL FAILED", submitted=True, lock=True, T_REC="s/m3246_g/x/", T_SQN="1")

    def test_the_queue_and_lock(self):
        for q, text in (("7|RUNNING|eav139_f0p56|", "eav139_f0 job is queued"), ("7|RUNNING|other|", "not exempt"), ("7|RUNNING|other", "end mark"), ("x|RUNNING|o|", "not <id>")):
            self.stops("packsmoke", text, T_Q=q)
        self.stops("postrefs", "eav139_f0 job is queued", T_Q="7_[0-520%40]|PENDING|eav139_f0p56|")
        self.stops("packsmoke", "not exempt .before sbatch", T_QLATE="8|PENDING|late|")
        self.stops("packsmoke", "squeue failed", T_SQ="1")
        self.stops("packsmoke", "cov2d job is unended", T_SA="9|cov2d_x|RUNNING")
        r = self.go("packsmoke", exempt="7:other", T_Q="7_3|RUNNING|other|")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.reset()
        out = self.stops("submit", "Features", submitted=True, T_REC="s/a100/x/", T_SHORT="1")      # Slurm shortened the list
        self.assertIn("cancelled ids=[501]", out)
        (self.ps / "eav139-f0-submit.lock").mkdir()
        self.stops("packsmoke", "submit lock", lock=True)

    def test_a_second_submit(self):
        old = "eav139-f0r56-submit-20261230T000000Z"
        self.stops("submit", "in 14 days", T_SA="8|eav139_f0p56|COMPLETED")
        (self.ps / old).mkdir()
        self.stops("submit", "earlier runs")
        self.params(tasks="3,9", earlier=[old])
        self.stops("submit", "earlier runs")                             # PARAMS names a folder that is not there
        (self.ps / old / "tars").mkdir(parents=True)
        put(self.ps / old / "tars/task-009.tar", "x")
        self.stops("submit", "earlier runs")
        (self.ps / old).mkdir()
        r = self.go("submit", T_SA="8|eav139_f0p56|COMPLETED")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("--array=3,9%40", self.calls("sbatch")[0])
        self.reset()
        (self.ps / old).mkdir()                                          # a submit that stopped before its job
        self.params(earlier=[old])
        self.assertEqual(self.go("submit").returncode, 0)

    def test_plan_and_inputs(self):
        self.stops("packsmoke", "not the bytes", T_PLAN="1")
        self.stops("packsmoke", "job script copy", T_CP="1")
        self.stops("packsmoke", "fails the sbatch gate", T_PS="s/--exclusive/--oversubscribe/")
        for sed, mode in (("s/--hold/--no-requeue/", "packsmoke"), ("s/debug/regular/;s/eav139_f0k56/eav139_f0p56/", "packsmoke"), ("s/0-520%40/0-519%40/", "submit"),
                          ("s/%x_%A_%a/%x_%j/", "submit"), ('s/"array"/"smoke"/', "submit"), ('s/"n_tasks": 521/"n_tasks": 520/', "submit"), ('s/"mode": "submit"/"mode": "x"/', "submit")):
            self.stops(mode, "the (packsmoke|submit) plan", T_PS=sed)
        self.stops("submit", "ancestor", T_NOTANC="1")
        for link in (BANK, ST + "params.json", ST + "fetch.txt"):
            self.stops("submit", "not a regular file committed", T_LINK=link)
        self.params(smoke_fetch_sha256="0" * 64)
        self.stops("submit", "production .the REFUSED")
        self.params(time_limit="00:50:00")
        self.stops("submit", "production .the REFUSED")
        self.stops("submit", "params", *[f"{BANK}:{'0' * 64}", "-", f"{ST}params.json:{'0' * 64}"])
        self.stops("packsmoke", "preflight", T_PF="1")
        self.stops("packsmoke", "census digest", T_CS="0" * 64)

    def test_space_inodes_and_balance(self):
        self.stops("packsmoke", "pscratch headroom", T_KB="21474000000")
        self.stops("packsmoke", "free inodes", T_F="9990000")
        self.stops("packsmoke", "free inodes", T_FQ="0")
        self.stops("submit", "above half the m3246_g balance", T_USED="3800")
        self.stops("packsmoke", "above half", T_USED="4999.5")

    def test_the_deploy(self):
        self.stops("packsmoke", "clone", T_CLONE="1")
        self.stops("packsmoke", "not clean at M", T_DIRTY="wrapper")
        self.stops("packsmoke", "not clean at M", T_M="e" * 40)
        self.stops("packsmoke", "not clean at its commit", T_DIRTY="producer")
        self.stops("packsmoke", "not clean at its commit", T_PC="e" * 40)
        put(self.src / fill.PKG / "task_tar.py", "x")
        self.stops("packsmoke", "bound blobs differ")

    def test_arguments_and_environment(self):
        b = f"{BANK}:{'0' * 64}"
        for a in ((M, "other"), (M, "postrefs", "x"), (M, "packsmoke", b), (M, "packsmoke", b, "-", "gpu"), (M, "submit", b, "-"), (M, "submit", b, "-", "x"),
                  (M, "submit", b, "-", ST + "../p:" + "0" * 64), (M, "packsmoke", "x", "-"), (M, "packsmoke", b, "7"), (M, "packsmoke", b, "7:eav139_x"), ("x", "postrefs")):
            r = self.sh("login.sh", *a)
            self.assertEqual((r.returncode, list(self.ps.iterdir()), self.calls()), (2, [], []), (a, r.stdout))
        for k in ("ENS_DRY_RUN", "SBATCH_ACCOUNT", "SQUEUE_FORMAT", "SLURM_JOB_ID"):
            r = self.go("packsmoke", **{k: "1"})
            self.assertEqual((r.returncode, self.calls()), (2, []), r.stdout)

    def test_the_line_passes_the_repositorys_own_scan(self):
        """f0_gates.scan refuses a line with array options, by design; here the one sbatch in the script runs the argv that the sbatch gate has just passed."""
        code = [x for x in LOGIN.read_text().splitlines() if not x.lstrip().startswith("#")]
        self.assertEqual([x.strip() for x in code if re.search(r"(?<!-- )\bsbatch \"", x)],
                         ['c=$(timeout -k "$TO_K" "$TO_SB" sbatch "${ARGV[@]}") || { AMBIG=1; stop "sbatch $name failed or timed out (its job may exist)"; }'])
        for f in (FETCH, PKG / "gates/sbatch_rows56.sh"):
            self.assertIsNone(re.search(r"(^|[;&|(])\s*(sbatch|scancel|rm)\b", "\n".join(x for x in f.read_text().splitlines() if not x.lstrip().startswith("#")), re.M))


class Fetch(Base):
    def run_of(self, mode):
        r = self.go(mode)
        self.assertEqual(r.returncode, 0, r.stdout)
        pw = self.pw(mode)
        line = (self.d / "line").read_text()
        name = "eav139_f0k56" if mode == "packsmoke" else "eav139_f0p56"
        ids = ["501"] if mode == "packsmoke" else ["501_0", "501_7", "501_[8-520%40]"]
        put(self.d / "sub", "".join(f"{i}|{name}|{line}\n" for i in ids))
        put(self.d / "rows", "JobID|JobName|State|ExitCode|Start|End|ElapsedRaw|NodeList|MaxRSS|AllocTRES\n"
            + "".join(f"{i}|{name}|COMPLETED|0:0|s|e|1|n||\n{i}.0|python3|COMPLETED|0:0|s|e|1|n|5K|\n" for i in ids[:2]))
        (pw / "tars").mkdir()
        (pw / "status").mkdir()
        return pw

    def fetch(self, pw, **env):
        r = self.sh("fetch.sh", "fetch", pw.name, **env)
        return r.returncode, r.stdout

    def test_a_smokes_fetch_is_what_the_gate_reads(self):
        pw = self.run_of("packsmoke")
        plan = G.smoke_members(G.load(str(self.src / fill.PKG / "tables"), X.sha((self.src / fill.PKG / "tables/SHA256SUMS").read_bytes())))
        files, _ = G.sections(X.fetch(plan, job="501"))
        put(pw / "logs/eav139_f0k56_501.out", files[b"logs/eav139_f0k56_501.out"])
        put(self.d / "rows", "501|eav139_f0k56|COMPLETED|0:0|s|e|1|n||\n" + "".join(f"501.{i}|python3|COMPLETED|0:0|s|e|1|n|26950000K|\n" for i in range(8)))
        put(pw / "tars/task-000.list", "# list\nrow\n")
        put(pw / "tars/task-000.tar", "the tar")
        rc, out = self.fetch(pw)
        self.assertEqual(rc, 0, out)
        self.assertEqual(G.smoke_times(out.encode(), plan)["rss_kib_max"], 26950000)
        self.assertIn("# list\nrow\n", out)
        self.assertIn(f"{X.sha('the tar')}\t7\ttars/task-000.tar\n", out)
        self.assertNotIn("deploy/", out[out.index("== MANIFEST"):])

    def test_an_arrays_fetch(self):
        pw = self.run_of("submit")
        put(pw / "logs/eav139_f0p56_501_0.out", "a\ntask rc=0 end=x\n")
        put(pw / "logs/eav139_f0p56_501_7.out", "member=x rc=3\ntask rc=1 end=x\n")
        put(pw / "logs/env-000-1.log", "ENV0")
        put(pw / "logs/env-007-2.log", "ENV7")
        put(pw / "tars/task-000.list", "# f0-rows56-task-tar/1 tar_sha256=ab tar_bytes=7 files=144\nsecret row\n")
        put(pw / "logs/member-gpu-cal_x_s1.log", "MEMBERLOG")
        put(pw / "status/member-gpu-cal_x_s1.rc", "rc=3 end=x\n")
        put(pw / "out-gpu-cal_x_s1/cal_x_s1.npz", "NPZBYTES")
        rc, out = self.fetch(pw)
        self.assertEqual(rc, 0, out)
        for x in ("job 501 eav139_f0p56 bound to this PW\n", "501_7.0|python3", "member=x rc=3", "ENV7", "MEMBERLOG", "loose member logs and statuses: 2 ", '"n_tasks": 521',
                  "task 0: # f0-rows56-task-tar/1 tar_sha256=ab tar_bytes=7 files=144\n", "task 7: no list\n", f"{X.sha('NPZBYTES')}\t8\tout-gpu-cal_x_s1/cal_x_s1.npz"):
            self.assertIn(x, out)
        for x in ("ENV0", "secret row", "NPZBYTES"):
            self.assertNotIn(x, out)

    def test_what_a_fetch_refuses_to_bind(self):
        pw = self.run_of("submit")
        good = (self.d / "sub").read_text()
        for old, new in (("501_7|eav139_f0p56", "501_7|other"), ("501_7|", "502_7|"), (f" {M} ", " x "), (" array\n", " smoke\n"), (str(pw) + "/job/", "/elsewhere/job/"), (good, "")):
            self.assertIn(old, good)
            put(self.d / "sub", good.replace(old, new))
            rc, out = self.fetch(pw)
            self.assertEqual(rc, 3, out)
            self.assertIn("is not bound to this PW", out)
            self.assertNotIn("== sacct", out)
        put(self.d / "sub", good)
        put(self.d / "rows", "777|x|COMPLETED|0:0|s|e|1|n||\n")
        rc, out = self.fetch(pw)
        self.assertEqual((rc, "row of another job: [777]" in out, "777|x" in out), (3, True, False))
        put(self.d / "rows", "")
        self.assertEqual(self.fetch(pw)[0], 0)
        self.assertIn("FETCH-ERROR sacct rc 1", self.fetch(pw, T_SA2="1")[1])
        self.assertIn("is not bound to this PW (sacct rc 1", self.fetch(pw, T_SARC="1")[1])
        put(pw / "jobids.txt", "501 eav139_f0p56\n502 eav139_f0p56\n")
        self.assertIn("names 2 jobs", self.fetch(pw)[1])
        put(pw / "jobids.txt", "501 eav139_f0k56\n")
        self.assertEqual(self.fetch(pw)[0], 3)

    def test_odd_files_are_not_followed(self):
        pw = self.run_of("submit")
        put(self.d / "outside", "OUTSIDE")
        os.symlink(self.d / "outside", pw / "logs/eav139_f0p56_501_0.out")
        os.symlink(self.d / "outside", pw / "logs/member-gpu-a.log")
        os.symlink(self.d / "outside", pw / "tars/task-000.list")
        rc, out = self.fetch(pw)
        self.assertEqual(rc, 3, out)
        self.assertNotIn("OUTSIDE", out)
        self.assertIn("SKIPPED logs/eav139_f0p56_501_0.out (not a plain file", out)
        self.assertIn("FETCH-ERROR the list of task 0", out)
        shutil.rmtree(pw / "status")
        os.symlink(self.d, pw / "status")
        put(self.d / "member-gpu-z.rc", "OUTSIDE")
        put(pw / "logs/member-gpu-b.npz.log", "NPZLOG")
        out = self.fetch(pw)[1]
        self.assertIn("SKIPPED status", out)
        self.assertIn("loose member logs and statuses: 2 ", out)
        self.assertNotIn("NPZLOG", out)
        (self.ps / "eav139-f0r56-postrefs-20261230T000000Z").mkdir()
        for bad in ("eav139-f0-submit-20261230T000000Z", "eav139-f0r56-postrefs-20261230T000000Z", "../x", "eav139-f0r56-submit-20261230T000000Z"):
            self.assertEqual(self.sh("fetch.sh", "fetch", bad).returncode, 2)

    def test_a_cap_on_the_loose_logs(self):
        pw = self.run_of("submit")
        for i in range(405):
            put(pw / f"logs/member-gpu-m{i:03d}.log", f"L{i:03d}.")
        rc, out = self.fetch(pw)
        self.assertEqual((rc, len(set(re.findall(r"L\d{3}\.", out)))), (0, 400))
        self.assertIn("loose member logs and statuses: 405 (at most 400 printed)", out)


if __name__ == "__main__":
    unittest.main()
