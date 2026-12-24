#!/usr/bin/env python3
"""gates/sbatch_rows56.sh itself, with a fake environment, git, srun and scontrol: python3 -I tests/test_sbatch_rows56.py

The gates program that names the members and the tar step are the real ones; only `job` (the unfold) is faked: it writes the nine files that a member
leaves, or fails or vanishes if $T_FAIL or $T_GONE names it."""
import difflib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import rows56_fixture as X  # noqa: E402

G, PKG = X.G, X.PKG
M, PC = "c" * 40, G.PRODUCER
REL = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207"
SCRIPT = PKG / "gates/sbatch_rows56.sh"
OLD = PKG.parent / "f0-20261213/gates/sbatch_f0_pack.sh"
JOB = r'''import hashlib, json, os, sys, time
a = dict(zip(sys.argv[2::2], sys.argv[3::2])); m, pw = a["--name"], a["--pw"]
assert os.environ.get("T_IN_SRUN") == "1" and a["--census"] == pw + "/census.json" and a["--expect-census-sha256"] == "2" * 64
assert a["--wrapper-root"] == pw + "/deploy/wrapper" and a["--producer"].startswith(pw + "/deploy/producer-") and len(a["--expect-sums-sha256"]) == 64
with open(pw + "/order", "a") as fh: fh.write(m + "\n")
print("log of", m)
if m in os.environ.get("T_FAIL", "").split(): sys.exit(3)
time.sleep(float(os.environ.get("T_SLEEP", 0)))
o = f"{pw}/out-gpu-{m}"; os.makedirs(o + "/ensemble-union"); s = "RUN-s5p_nullexp-1"
for p in (f"{o}/{m}.npz", f"{o}/{s}.done", f"{o}/{s}.SHA256SUMS", f"{o}/ensemble-union/{s}.json", f"{o}/ensemble-union/{m}.union.npz", f"{pw}/manifest-gpu-{m}.tsv"):
    open(p, "w").write(p)
row = {"product": m + ".npz", "pass": True, "saved_sha256": "0" * 64, "remade_sha256": hashlib.sha256(f"{o}/{m}.npz".encode()).hexdigest()}
json.dump({"schema": "ensemble-rerun/1", "pass": True, "n_checked": 1, "rows": [row]}, open(f"{pw}/rerun-gpu-{m}.json", "w"))
'''


class Job(unittest.TestCase):
    def setUp(self):
        self.d = d = os.path.realpath(tempfile.mkdtemp(prefix="r56j-"))
        self.addCleanup(shutil.rmtree, d)
        env, b = d + "/env/bin", d + "/bin"
        self.pw = d + "/pw"
        w = self.pw + "/deploy/wrapper"
        for x in (env, b, w + "/MINERvA101/opt", self.pw + "/logs", f"{self.pw}/deploy/producer-{PC}"):
            os.makedirs(x)
        for rel in ("f0-20261213/gates/f0_gates.py", "f0-20261213/gates/make_f0_tables.py", "f0-rows56-20261222/make_rows56_tables.py",
                    "f0-rows56-20261222/task_tar.py", "f0-rows56-20261222/gates/rows56_gates.py"):
            os.makedirs(os.path.dirname(f"{w}/{REL}/{rel}"), exist_ok=True)
            shutil.copy(PKG.parent / rel, f"{w}/{REL}/{rel}")
        X.tables(f"{w}/{REL}/f0-rows56-20261222/tables")
        self.put(d + "/job.py", JOB)
        self.put(env + "/python3", '#!/bin/bash\n[ "$1" = -c ] && { echo "${T_PYV:-3.11}"; exit 0; }\n'
                 f'case "$4" in job) shift 3; exec {sys.executable} -B {d}/job.py "$@" ;; esac\nexec {sys.executable} "$@"\n', 0o755)
        self.put(b + "/git", '#!/bin/bash\ncase "$*" in *rev-parse*) case "$2" in *producer-*) echo ${T_PC:-%s} ;; *) echo ${T_M:-%s} ;; esac ;;\n'
                 '*) echo -n "$T_DIRTY" ;; esac\nexit 0\n' % (PC, M), 0o755)
        self.put(b + "/srun", '#!/bin/bash\n[ "$1 $2 $3 $4 $5 $6 $7" = "--exact -n1 -c 32 --mem 56G --gres=none" ] || exit 8\n'
                 'for x in $T_GONE; do case " $* " in *" $x "*) kill -9 $PPID; exit 0 ;; esac; done\nshift 7; export T_IN_SRUN=1; exec "$@"\n', 0o755)
        self.put(b + "/scontrol", "#!/bin/bash\nexit 0\n", 0o755)
        self.put(w + "/setup_salloc_env.sh", f"export MINERVA_PREFIX={w}/MINERvA101/opt CONDA_PREFIX=${{T_CONDA:-{d}/env}}\n")
        self.put(w + "/x", "x\n")
        self.put(self.pw + "/bound.sha256", X.sha("x\n") + "  x\n")
        self.put(self.pw + "/census.sha256", "2" * 64 + "\n")
        text, n = re.subn(r"^PY=.*$", f"PY={env}/python3", SCRIPT.read_text(), flags=re.M)
        self.assertEqual(n, 1)
        self.put(d + "/job.sh", text)
        self.path = f"{env}:{b}:/usr/bin:/bin"

    def put(self, path, text, mode=0o644):
        Path(path).write_text(text)
        os.chmod(path, mode)

    def cmd(self, what="smoke", task=None, args=None, **env):
        e = {"PATH": self.path, "HOME": self.d, "SLURM_JOB_ID": "77", "SLURMD_NODENAME": "nid1"} | ({"SLURM_ARRAY_TASK_ID": task} if task is not None else {}) | env
        return ["bash", self.d + "/job.sh", *(args or [self.pw, M, PC, what])], e

    def go(self, *a, **k):
        c, e = self.cmd(*a, **k)
        return subprocess.run(c, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=e, timeout=60, stdin=subprocess.DEVNULL)

    def loose(self):
        return sorted(p.relative_to(self.pw).as_posix() for p in Path(self.pw).rglob("*")
                      if p.is_file() and "deploy" not in p.parts and re.search(r"cal_|pow_", str(p.relative_to(self.pw))))

    def order(self):
        p = Path(self.pw, "order")
        return p.read_text().split() if p.exists() else []

    def test_smoke_runs_two_waves_and_leaves_one_tar(self):
        r = self.go()
        self.assertEqual(r.returncode, 0, r.stdout)
        ws = G.smoke_members({"members": T["members"], "by_name": T["by_name"]})
        self.assertEqual([sorted(self.order()[:4]), sorted(self.order()[4:])], [sorted(w) for w in ws])
        self.assertEqual(self.loose(), [])
        self.assertEqual(sorted(os.listdir(self.pw + "/tars")), ["task-000.list", "task-000.tar"])
        self.assertIn(f"logs/member-gpu-{ws[0][0]}.log", Path(self.pw, "tars/task-000.list").read_text())

    def test_the_reader_accepts_the_jobs_own_stdout(self):
        ws = G.smoke_members(T)
        r = self.go(T_SLEEP="1.1")
        t = G.smoke_times(X.fetch(ws, edit=lambda t, s: (r.stdout.replace("job=77", "job=7001"), s)), ws)
        self.assertTrue(all(1 <= x <= 20 for x in t["walls_s"].values()) and t["outside_s"] <= 20, t)

    def test_array_task(self):
        r = self.go("array", "448")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertEqual(sorted(self.order()), sorted(G.tasks(T)[448]))
        self.assertIn("task=448 ", r.stdout)
        self.assertEqual(sorted(os.listdir(self.pw + "/tars")), ["task-448.list", "task-448.tar"])
        r = self.go("array", "7")
        self.assertEqual((r.returncode, "tars/task-007.tar" in r.stdout, len(self.order())), (0, True, 24), r.stdout)

    def test_a_failed_member_ends_the_task_after_its_wave_and_nothing_is_removed(self):
        t = G.tasks(T)[3]
        r = self.go("array", "3", T_FAIL=t[5])
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertEqual(sorted(self.order()), sorted(t[:8]))
        self.assertIn(f"member={t[5]} rc=3 end=", r.stdout)
        self.assertIn("wave=2 rc=1", r.stdout)
        self.assertIn("a member failed: no tar", r.stdout)
        self.assertFalse(os.path.exists(self.pw + "/tars"))
        self.assertEqual(len(self.loose()), 7 * 9 + 2)

    def test_a_member_that_leaves_no_status_fails_the_task(self):
        t = G.tasks(T)[3]
        r = self.go("array", "3", T_GONE=t[0])
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn(f"member={t[0]} rc=none (failed or interrupted)", r.stdout)
        self.assertFalse(os.path.exists(self.pw + "/tars"))

    def test_a_refusing_tar_step_fails_the_task(self):
        os.mkdir(self.pw + "/tars")
        Path(self.pw, "tars/task-448.tar").write_text("someone else's")
        r = self.go("array", "448")
        self.assertEqual(r.returncode, 3, r.stdout)
        self.assertIn("tar rc=3", r.stdout)
        self.assertEqual((len(self.loose()), Path(self.pw, "tars/task-448.tar").read_text()), (8 * 9, "someone else's"))

    def test_a_status_from_before_refuses(self):
        os.mkdir(self.pw + "/status")
        self.put(f"{self.pw}/status/member-gpu-{G.tasks(T)[0][9]}.rc", "rc=0\n")
        r = self.go("array", "0")
        self.assertEqual((r.returncode, self.order()), (2, []), r.stdout)
        self.assertIn("exists before the run", r.stdout)

    def test_refusals_before_any_member(self):
        for a, k, text in ((("array",), {}, "SLURM_ARRAY_TASK_ID"), (("array", "x"), {}, "SLURM_ARRAY_TASK_ID"), (("array", "521"), {}, "members: task 521"),
                           (("smoke", "1"), {}, "not an array"), (("other",), {}, "takes <PW>"), ((), {"args": [self.pw, M, PC, "smoke", "x"]}, "takes 4"),
                           ((), {"args": [self.pw, "x", PC, "smoke"]}, "M is not"), ((), {"args": [self.pw, M, "x", "smoke"]}, "producer commit is not"),
                           ((), {"T_M": "e" * 40}, "not clean at M"), ((), {"T_DIRTY": " M x"}, "not clean at M"), ((), {"T_PC": "e" * 40}, "producer worktree"),
                           ((), {"T_PYV": "3.12"}, "not 3.11"), ((), {"T_CONDA": "/nowhere"}, "did not activate"), ((), {"ENS_DRY_RUN": "1"}, "ENS_DRY_RUN is set in the job")):
            r = self.go(*a, **k)
            self.assertEqual((r.returncode, self.order()), (2, []), r.stdout)
            self.assertIn(text, r.stdout)
        for name, text in (("bound.sha256", "0" * 64 + "  x\n"), ("census.sha256", "x\n")):
            good = Path(self.pw, name).read_text()
            self.put(f"{self.pw}/{name}", text)
            self.assertEqual((self.go().returncode, self.order()), (2, []))
            self.put(f"{self.pw}/{name}", good)
        other = "a" * 40
        os.mkdir(f"{self.pw}/deploy/producer-{other}")
        r = self.go(args=[self.pw, M, other, "smoke"], T_PC=other)
        self.assertEqual((r.returncode, self.order()), (2, []), r.stdout)
        self.assertIn("members: task smoke", r.stdout)

    def test_a_batch_killed_while_waiting_keeps_the_finished_status(self):
        t = G.tasks(T)[0]
        c, e = self.cmd("array", "0", T_FAIL=t[1], T_SLEEP="20")
        p = subprocess.Popen(c, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=e, stdin=subprocess.DEVNULL, start_new_session=True)
        f = Path(self.pw, f"status/member-gpu-{t[1]}.rc")
        for _ in range(100):
            if f.exists():
                break
            time.sleep(0.1)
        os.killpg(p.pid, 9)
        p.wait(timeout=30)
        self.assertRegex(f.read_text(), r"^rc=3 end=\S+\n$")
        self.assertEqual(os.listdir(self.pw + "/status"), [f.name])

    def test_what_differs_from_the_rows_1_to_4_script(self):
        a, b = OLD.read_text().splitlines(True), SCRIPT.read_text().splitlines(True)
        d = "".join(difflib.unified_diff(a, b, "../../f0-20261213/gates/sbatch_f0_pack.sh", "this package"))
        self.assertEqual((PKG / "gates/carryover-job.diff").read_text(), d)


T = None


def setUpModule():
    global T
    with tempfile.TemporaryDirectory() as d:
        T = G.load(d, X.tables(d))


if __name__ == "__main__":
    unittest.main()
