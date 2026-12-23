"""The checker call of run_assembly.sh and recheck_assembly.sh, on made-up files. The scripts run unchanged except for the folders O and S and the
interpreter PY. PY is a stand-in that writes prepared files where the inputs maker and the assembler would, and passes the checker call to the real
v2_run_zen.py and check_v2_assembly.py. Run: python3 -I -B test_checker_call.py  (needs the worktree at a clean origin/main)."""
import hashlib, importlib.util, io, json, subprocess, sys, tempfile, unittest
from pathlib import Path
import numpy as np
HERE = Path(__file__).resolve().parent
W = Path("/home/agent/ens-build-wt/v2-projection-20261222")
K = W / "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/v2-assembly-checker-20261222"
sys.dont_write_bytecode = True
spec = importlib.util.spec_from_file_location("fixture", K / "test_check_v2_assembly.py")
fixture = importlib.util.module_from_spec(spec); spec.loader.exec_module(fixture)
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
STAND_IN = """#!/bin/bash
# $1.. as the launch script calls python
case " $* " in
  *mk_assembly_inputs.py*) while [ "$1" != --out ]; do shift; done; cp "$P/inputs.json.txt" "$2"; cp -r "$P"/members "$P"/files/. "${2%/*}/"; sha256sum < "$2" | cut -c1-64;;
  *v2_s1_assemble.py*) while [ "$1" != --out ]; do shift; done; [ "$KIND" = real ] && cp "$P/assembly.npz" "$2"; cp "$P/assembly.json" "${2%.npz}.json";;
  *) printf '%s\\n' "$@" > "$P/checker-args.txt"; exec REALPY "$@";;
esac
"""


class CheckerCall(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        t = tempfile.TemporaryDirectory(); cls.addClassCleanup(t.cleanup); cls.t = Path(t.name)
        cls.e = {}
        p = cls.t / "prepared"; p.mkdir(); e = fixture.Ensemble(p)
        (p / "inputs.json.txt").write_text(json.dumps(e.inp))
        cls.good = (p / e.assembly["path"]).read_bytes()
        (p / "assembly.json").write_text(json.dumps({"schema": "v2-s1-readout/1"}))
        (p / "files").mkdir()
        for f in list(p.iterdir()):
            if f.name not in ("inputs.json.txt", "assembly.npz", "assembly.json", "members", "files"):
                f.rename(p / "files" / f.name)
        cls.p = p
        py = cls.t / "python3"; py.write_text(STAND_IN.replace("REALPY", sys.executable)); py.chmod(0o700)
        cls.o = cls.t / "home" / "out"; cls.o.mkdir(parents=True)

    def script(self, path):
        s, n = path.read_text(), 0
        for a, b in (("\nO=/home/agent/ens-build-data/v2-assembly\n", f"\nO={self.o}\n"),
                     ("\nS=/home/agent/director-tools/hub/mutant-slots.txt\n", f"\nS={self.t}/slots.txt\n"),
                     ("\nPY=/Users/josephbailey/miniconda3/bin/python3\n", f"\nPY={self.t}/python3\n")):
            self.assertEqual(s.count(a), 1); s = s.replace(a, b)
        q = self.t / ("copy-" + path.parent.name + "-" + path.name); q.write_text(s); return q

    def go(self, path, *args, kind="real"):
        return subprocess.run(["bash", str(self.script(path)), *args], capture_output=True, text=True,
                              env={"PATH": "/usr/bin:/bin", "HOME": str(Path.home()), "P": str(self.p), "KIND": kind,
                                   "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1"})

    def changed(self):
        with np.load(io.BytesIO(self.good)) as z:
            a = {k: z[k] for k in z.files}
        a["C_stat"] = a["C_stat"].copy(); a["C_stat"][2, 3] *= 1 + 1e-6; a["C_stat"][3, 2] = a["C_stat"][2, 3]
        b = io.BytesIO(); np.savez_compressed(b, **a); return b.getvalue()

    def real(self, name, raw, path=HERE / "run_assembly.sh"):
        (self.p / "assembly.npz").write_bytes(raw)
        r = self.go(path, "real", name, *"abcdef"); d = json.loads((self.o / name / "check.json").read_text()); return r, d

    def test_real_good_passes(self):
        r, d = self.real("good", self.good)
        self.assertEqual((r.returncode, d["verdict"]), (0, "PASS"), r.stderr); self.assertGreater(len(d["arrays"]), 50)

    def test_real_changed_fails_by_name(self):
        r, d = self.real("changed", self.changed())
        self.assertEqual((r.returncode, d["verdict"]), (1, "FAIL"))
        self.assertEqual([k for k, v in d["arrays"].items() if v["verdict"] == "FAIL"], ["C_stat"])

    def test_the_old_script_fails_on_a_good_assembly(self):
        r, d = self.real("old", self.good, HERE.parent / "run_assembly.sh")
        self.assertEqual((r.returncode, d["arrays"], d["reasons"]), (1, {}, ["assembly: unreadable or invalid data"]))

    def test_rehearsal_still_gives_the_json(self):
        self.go(HERE / "run_assembly.sh", "rehearsal", "reh", kind="rehearsal")
        a = (self.p / "checker-args.txt").read_text().split("\n"); self.assertEqual(a[a.index("--assembly") + 1], str(self.o / "reh/assembly.json"))

    def test_checker_alone(self):
        for name, raw, rc, verdict in (("alone-good", self.good, 0, "PASS"), ("alone-changed", self.changed(), 1, "FAIL")):
            self.real(name, raw, HERE.parent / "run_assembly.sh"); run = self.o / name
            before = {f.name: sha(f) for f in run.iterdir() if f.is_file()}
            r = self.go(HERE / "recheck_assembly.sh", name, name + "-check", sha(run / "assembly.npz"), sha(run / "inputs.json.txt"))
            d = json.loads((self.o / (name + "-check") / "check.json").read_text())
            self.assertEqual((r.returncode, d["verdict"]), (rc, verdict), r.stderr)
            self.assertEqual(before, {f.name: sha(f) for f in run.iterdir() if f.is_file()})
        r = self.go(HERE / "recheck_assembly.sh", "alone-good", "never", "0" * 64, sha(self.o / "alone-good/inputs.json.txt"))
        self.assertEqual(r.returncode, 2); self.assertFalse((self.o / "never").exists())
        r = self.go(HERE / "recheck_assembly.sh", "alone-good", "alone-good-check", sha(self.o / "alone-good/assembly.npz"), sha(self.o / "alone-good/inputs.json.txt"))
        self.assertEqual(r.returncode, 2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
