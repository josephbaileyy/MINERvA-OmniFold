"""run_assembly.sh in real mode, from start to end on made-up members: the launch script, v2_run_zen.py, the assembler and the checker are the
real ones. Replaced: the folders (W, O, S), and the inputs maker, which reads only the real reports: a stand-in for python hands over the made-up
inputs file instead. W is a small git repository with its own origin, so the script's checks of the tree and its pins run too.
    python3 -I -B test_launch_joint.py REPO      REPO: a checkout that holds the new assembler and its test; the old one comes from its history"""
import hashlib, io, json, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path
import numpy as np
HERE, REPO = Path(__file__).resolve().parent, Path(sys.argv.pop(1)).resolve()
sys.dont_write_bytecode = True
sys.path[:0] = [str(HERE), str(REPO / "nd-unfolding"), str(REPO / "nd-unfolding/tests")]
import compare_assemblies as ca
import test_v2_s1_assemble as ta
OLD_COMMIT, OLD = "7d186e55974abdf0a672978c6c8ba77d85333844", "dab4852d1e3d12d66be77f3acf1a1b7715bb11ea2c3c235e31eee17161304db4"
ASM = "nd-unfolding/v2_s1_assemble.py"
CHECK = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/v2-assembly-checker-20261222/check_v2_assembly.py"
FILES = [ASM, CHECK, *(f"nd-unfolding/{n}" for n in ("v2_run_zen.py", "s1_assemble.py", "v2_union_cells.py", "s5p_stage1_inspect.py", "ensemble/ensemble_common.py"))]
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
STAND_IN = """#!/bin/bash
case " $* " in
  *mk_assembly_inputs.py*) while [ "$1" != --out ]; do shift; done; cp -r "$P"/. "${2%/*}/"; sha256sum < "$2" | cut -c1-64;;
  *v2_s1_assemble.py*) REALPY "$@"; r=$?; if [ -n "${CHANGE:-}" ]; then while [ "$1" != --out ]; do shift; done; REALPY -I -B "$CHANGE" "$2"; fi; exit $r;;
  *) exec REALPY "$@";;
esac
"""
CHANGE = """import sys, numpy as np
with np.load(sys.argv[1]) as z: a = {k: z[k] for k in z.files}
a["C_stat"][2, 3] = a["C_stat"][3, 2] = a["C_stat"][2, 3] + 1e-9 * a["f"][2] * a["f"][3]
np.savez_compressed(sys.argv[1], **a)
"""


def git(d, *a):
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t.invalid", "-c", "core.hooksPath=/dev/null", *a], cwd=d, check=True, capture_output=True)


class Joint(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        t = tempfile.TemporaryDirectory(); cls.addClassCleanup(t.cleanup); cls.t = Path(t.name)
        p = cls.p = cls.t / "prepared"; p.mkdir()
        e = ta.Ensemble(p, definition="139", flux_size=0.1)
        (p / "inputs.json.txt").write_text(json.dumps(e.doc))
        (cls.t / "python3").write_text(STAND_IN.replace("REALPY", sys.executable)); (cls.t / "python3").chmod(0o700)
        (cls.t / "change.py").write_text(CHANGE)
        old = subprocess.run(["git", "show", f"{OLD_COMMIT}:{ASM}"], cwd=REPO, check=True, capture_output=True).stdout
        assert hashlib.sha256(old).hexdigest() == OLD
        cls.w = {}
        for name in ("old", "new"):
            origin, w = cls.t / f"{name}.git", cls.t / f"w-{name}"
            git(cls.t, "init", "-q", "--bare", "-b", "main", str(origin)); git(cls.t, "clone", "-q", str(origin), str(w)); git(w, "switch", "-q", "-C", "main")
            for f in FILES:
                (w / f).parent.mkdir(parents=True, exist_ok=True); shutil.copy(REPO / f, w / f)
            if name == "old":
                (w / ASM).write_bytes(old)
            git(w, "add", "-A"); git(w, "commit", "-q", "-m", name); git(w, "push", "-q", "origin", "main"); git(w, "fetch", "-q", "origin")
            cls.w[name] = w
        cls.o = cls.t / "home/out"; cls.o.mkdir(parents=True)

    def go(self, which, folder, change=False, script=HERE / "run_assembly.sh"):
        s = script.read_text()
        subs = [("\nW=/home/agent/ens-build-wt/v2-projection-20261222\n", f"\nW={self.w[which]}\n"), ("\nO=/home/agent/ens-build-data/v2-assembly\n", f"\nO={self.o}\n"),
                ("\nS=/home/agent/director-tools/hub/mutant-slots.txt\n", f"\nS={self.t}/slots.txt\n"), ("\nPY=/Users/josephbailey/miniconda3/bin/python3\n", f"\nPY={self.t}/python3\n")]
        if which == "old":
            subs.append((f"\n{sha(REPO / ASM)}  {ASM}\n", f"\n{OLD}  {ASM}\n"))
        for a, b in subs:
            self.assertEqual(s.count(a), 1, a); s = s.replace(a, b)
        q = self.t / f"{folder}.sh"; q.write_text(s)
        env = {"PATH": "/usr/bin:/bin", "HOME": str(Path.home()), "P": str(self.p), "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1"}
        r = subprocess.run(["bash", str(q), "real", folder, *"abcdef"], capture_output=True, text=True, env={**env, "CHANGE": str(self.t / "change.py")} if change else env)
        out = self.o / folder
        fails = [l for l in (out / "checker.txt").read_text().splitlines() if l.startswith("FAIL")]
        self.assertEqual(r.stdout.count("core Zen threads 1"), 4, r.stdout + r.stderr)
        self.assertIn("assembler rc 0", r.stdout)
        return r.returncode, fails, json.loads((out / "check.json").read_text())

    def test_1_the_old_assembler_fails_with_the_two_lines(self):
        rc, fails, d = self.go("old", "old")
        self.assertEqual((rc, d["verdict"], fails), (1, "FAIL", ["FAIL: C_e: C_e asymmetric", "FAIL: C_total: C_total asymmetric"]))
        self.assertTrue(all((v["max_bound_fraction"] or 0) < 1 for v in d["arrays"].values()))

    def test_2_the_new_assembler_passes(self):
        rc, fails, d = self.go("new", "new")
        self.assertEqual((rc, d["verdict"], fails, len(d["arrays"])), (0, "PASS", [], 56))

    def test_3_one_changed_entry_fails_by_name(self):
        rc, fails, _ = self.go("new", "changed", change=True)
        self.assertEqual((rc, fails), (1, ["FAIL: C_stat: comparison outside bound"]))

    def test_4_the_compare_program(self):
        a, b, c = (self.o / n / "assembly.npz" for n in ("old", "new", "changed"))
        run = lambda x, y, sx=None: subprocess.run([sys.executable, "-I", "-B", str(HERE / "compare_assemblies.py"), str(x), sx or sha(x), str(y), sha(y)], capture_output=True, text=True)
        r = run(a, b); print("\n" + "\n".join(l for l in r.stdout.splitlines() if not l.endswith("\t0.000e+00")))
        self.assertEqual(r.returncode, 0); self.assertTrue(r.stdout.endswith("PASS\n")); self.assertIn("code that differs: v2_s1_assemble.py\n", r.stdout)
        self.assertEqual(len([l for l in r.stdout.splitlines() if "\t" in l]), 55)
        x = ca.arrays(b, sha(b)); y = {**x, "C_stat": x["C_stat"].copy()}; i = np.unravel_index(np.abs(x["C_stat"]).argmax(), (16, 16))
        y["C_stat"][i] *= 1 + 5e-13; self.assertEqual(ca.compare(x, y)[1], ["C_stat: above the limit"])
        y["C_stat"][i] = x["C_stat"][i] * (1 + 5e-14); self.assertEqual(ca.compare(x, y)[1], [])
        # The limit is a share of the array's largest entry: a change in a small cell can pass it. The checker's bound is per cell, and it fails there.
        self.assertEqual(run(b, c).returncode, 0)
        self.assertEqual(run(a, b, "0" * 64).returncode, 2)
        x = ca.arrays(a, sha(a)); m = json.loads(str(x["meta"])); m["n_stat"] += 1
        self.assertEqual(ca.compare(x, {**x, "meta": np.array(json.dumps(m))})[1], ["meta: n_stat differs"])
        self.assertEqual(ca.compare(x, {k: v for k, v in x.items() if k != "C_seed"})[1], ["C_seed: only in the old file"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
