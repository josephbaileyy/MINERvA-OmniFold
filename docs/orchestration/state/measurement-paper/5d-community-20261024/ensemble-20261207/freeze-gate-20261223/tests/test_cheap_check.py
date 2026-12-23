"""Tests of cheap_check.py on a made-up job folder, with stand-ins for the two modules it takes from the repository. python3 -B test_cheap_check.py"""
import hashlib, json, subprocess, sys, tempfile, unittest
from pathlib import Path
HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
import freeze_gate_check as fg

CONFIGS = '''import numpy as np
def template(npz, bkg, smooth): return np.frombuffer(npz.read_bytes() + bkg.read_bytes(), dtype=np.uint8).astype(float)
'''
SMOOTH = '''import hashlib, json, types
import numpy as np
def load_manifest(path, sha):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != sha: raise ValueError("manifest SHA-256 differs")
    return json.loads(raw)
_SPECS = {c: types.SimpleNamespace(schema=c, template_arrays=lambda f, k=k: {"m": f[:4] * k}) for k, c in ((1, "C2"), (2, "C3P"), (3, "C4"))}
'''


def sha(raw): return hashlib.sha256(raw).hexdigest()


class Cheap(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory(); self.addCleanup(t.cleanup); self.pw = Path(t.name).resolve()
        for d in ("gate", "repo/nd-unfolding", "config", "in/bank"): (self.pw / d).mkdir(parents=True)
        for n in ("cheap_check.py", "freeze_gate_check.py"):
            self.null = self.pw / "in/null.npz"
            (self.pw / "gate" / n).write_text((HERE / n).read_text().replace(fg.F_NULL, str(self.null)))
        (self.pw / "gate/gate_configs.py").write_text(CONFIGS); (self.pw / "repo/nd-unfolding/smooth_candidate.py").write_text(SMOOTH)
        self.files = {k: self.pw / "in" / v for k, v in {"npz": "of_inputs_5d.npz", "bkg": "bkg_dump.npz", "cv": "bank/cv.npz", "null": "null.npz"}.items()}
        for k, p in self.files.items(): p.write_bytes(f"{k} is a file".encode())
        feat = [float(b) for b in b"npz "]
        self.docs = {"c2.json": {"schema": "C2", "m": feat}, "c3p.json": {"schema": "C3P", "m": [2 * v for v in feat]}, "c4.json": {"schema": "C4", "m": [3 * v for v in feat]}}
        self.write()

    def write(self, asked=("c2.json", "c3p.json")):
        cand = {"c2.json": "C2", "c3p.json": "C3P", "c4.json": "C4"}
        self.listed = {str(p): sha(p.read_bytes()) for p in self.files.values()}
        raw = {n: json.dumps(d).encode() for n, d in self.docs.items()}
        self.configs = {n: sha(b) for n, b in raw.items()}
        for n in asked: (self.pw / "config" / n).write_bytes(raw[n])
        self.tsv = "\t".join(x for n in asked for x in ("--config", cand[n], f"@PW@/config/{n}", self.configs[n])) + "\n"
        npz, bkg = (self.files[k] for k in ("npz", "bkg"))
        head = f"--npz\t{npz}\t--bkg\t{bkg}\t--expect-npz-sha256\t{self.listed[str(npz)]}\t--expect-bkg-sha256\t{self.listed[str(bkg)]}"
        self.runs = f"G1\t9\t-\tp.py\t{head}\nG2\t9\t-\tp.py\t{head}\t--bank\t{self.pw}/in/bank\n"
        self.lists()

    def lists(self):
        (self.pw / "INPUTS-GATE.sha256").write_text("".join(f"{s}  {n}\n" for n, s in self.listed.items()))
        (self.pw / "GATE-CONFIGS.sha256").write_text("".join(f"{s}  {n}\n" for n, s in self.configs.items()))
        (self.pw / "configs.tsv").write_text(self.tsv); (self.pw / "runs.tsv").write_text(self.runs)

    def check(self, rc, said):
        got = subprocess.run([sys.executable, "-I", "-B", self.pw / "gate/cheap_check.py", self.pw], capture_output=True, text=True)
        self.assertEqual(got.returncode, rc, got.stdout + got.stderr); self.assertIn(said, got.stdout + got.stderr); return got.stdout

    def test_pass(self):
        out = self.check(0, "configuration c3p.json OK"); self.assertIn("c4.json not in this gate", out); self.assertEqual(out.count(" OK\n"), 6)

    def test_a_changed_input(self):
        for p in self.files.values():
            keep = p.read_bytes(); p.write_bytes(keep + b"x"); self.assertNotIn("configuration", self.check(1, f"{p} DIFFERS")); p.write_bytes(keep)
        self.check(0, "")

    def test_the_input_list_is_whole(self):
        for name in list(self.listed):
            keep = self.listed.pop(name); self.lists(); self.check(1, f"does not name {name} at the sha256"); self.listed[name] = keep
        for k in ("npz", "bkg"):                                                          # the file and the list agree, the runs expect another one
            p = self.files[k]; keep = p.read_bytes(); p.write_bytes(b"new"); old, self.listed[str(p)] = self.listed[str(p)], sha(b"new"); self.lists()
            self.check(1, f"does not name {p} at the sha256"); p.write_bytes(keep); self.listed[str(p)] = old
        self.listed = {}; self.lists(); self.check(1, "is not a sha256 list")

    def test_the_configurations_are_whole(self):
        stop = "STOP the configurations are not those"
        for n in ("c2.json", "c3p.json"):
            p = self.pw / "config" / n; keep = p.read_bytes(); p.unlink(); self.check(1, stop)
            p.write_bytes(keep + b" "); self.check(1, "manifest SHA-256 differs"); p.write_bytes(keep)
        other = self.pw / "config/c4.json"; other.write_text("{}"); self.check(1, stop); other.unlink()
        for tsv in ("\n", self.tsv.replace("C3P", "C4"), self.tsv.replace(self.configs["c2.json"], "0" * 64), self.tsv.rstrip("\n") + "\t--config\n"):
            keep, self.tsv = self.tsv, tsv; self.lists(); self.check(1, stop); self.tsv = keep
        keep = self.configs.pop("c3p.json"); self.lists(); self.check(1, stop); self.configs["c3p.json"] = keep; self.lists(); self.check(0, "")

    def test_the_statistics(self):
        for n in ("c2.json", "c3p.json"):
            for k, v in (("m", [1.0, 2.0, 3.0, 4.0]), ("schema", "other")):
                keep = self.docs[n]; self.docs[n] = {**keep, k: v}; self.write(); self.check(1, f"configuration {n} DIFFERS"); self.docs[n] = keep
        self.write(); self.check(0, "")


if __name__ == "__main__":
    unittest.main()
