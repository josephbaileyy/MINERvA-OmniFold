"""Plants one fault at a time in a copy of ibu_limits.py and runs the tests. Every fault must be found. Never touches the tree.   python3 -B ibu_limits_mutation.py"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
FAULTS = [
    ('side="right"', 'side="left"'), ("i[v == e[-1]] = len(e) - 2", "pass"), ("flat * (len(e) - 1) + i", "flat * len(e) + i"), ("ok = seen & (r >= 0)", "ok = r >= 0"),
    ("weights=w_truth[t >= 0], minlength=n)\n", "weights=w_reco[t >= 0], minlength=n)\n"), ("ok & (t >= 0), ok & (t < 0)", "ok & (t >= 0), ok & (t < -1)"),
    ("u + self.fixed", "u"), ("[on] / self.eff[on]", "[on]"), ("u, on, back, out = self.prior.copy(), self.eff > 0,", "u, on, back, out = self.prior.copy(), self.eff > -1,"),
    ("range(1, max(ks) + 1)", "range(1, max(ks))"), ("if k in ks:", "if k - 1 in ks or k == 10:"), ("np.any(self.m.data < 0) or ", ""),
    ('c.get("what") != "c-check" or ', ""), ("PEAK = 1", "PEAK = 2"), ("min(cells), \"cells_highest\": max(cells)", "max(cells), \"cells_highest\": min(cells)"), ("ibu.counts(s.w_reco * s.f)", "ibu.counts(s.w_reco)"),
    ("ref, nom = s.spectrum(s.w_truth * s.f)", "ref, nom = s.spectrum(s.w_truth)"), ("wrong = W.untrained_wrong(u)", "wrong = []"), ("if apart <= (MAP_WITHIN if what == \"b\" else IDENTITY)", "if True"), ("MAP_WITHIN = 1e-3", "MAP_WITHIN = 1e-2"),
    ("sum(axis=(0, 1, 3))", "sum(axis=(0, 1, 2))"), ("self.pass_reco & self.pass_truth", "self.pass_reco"), ("np.where(self.pass_truth, bins(self.gen, self.edges), -1)", "bins(self.gen, self.edges)"),
    ("1 + 0.2 * np.exp", "1 + 0.3 * np.exp"), ("- 0.4) / 0.1", "- 0.4) / 0.2"), ("/ 5.0) ** 0.1", "/ 5.0) ** 0.2"), ("- 0.1) / 0.05", "- 0.1) / 0.06"), ("self.reco[:, 0] - self.gen[:, 0]", "self.gen[:, 0] - self.reco[:, 0]"),
    ("abs(v) <= WITHIN_C[k]", "abs(v) <= 3 * WITHIN_C[k]"), ("if filled == BINS_C", "if True"), ("(m.truth() / m.width).sum())}", "m.truth().sum())}"), ("np.median", "np.mean"), ("ok = ref > 0", "ok = ref > -1"),
    ("m.dpt(0.30), 1.0", "m.dpt(0.10), 1.0"), ("(m.tilt_pz(),) * 2", "(m.tilt_pz(), 1.0)"), ('c.get("pass") is not True or ', ""), ('c.get("events_sha256") != want or ', ""), (' or c.get("code_sha256") != code()', ""),
    ("if a.out.exists():", "if False:"), ("(got := W.file_sha(a.npz)) != want", "False"), ('{"b": 5, "b139": 5, "c": 10}', '{"b": 10, "b139": 5, "c": 10}'), ('SHA_B = W.SHA["135"]', 'SHA_B = W.SHA["139.57"]'), ("return 0 if res[\"pass\"] else 3", "return 0"),
    ("IDENTITY = 1e-9", "IDENTITY = 1e-30"), ("ARRAYS = W.ARRAYS ", 'ARRAYS = W.ARRAYS + ("measured",) '),
    # run B at 139.57 MeV
    ('"b": 5, "b139": 5,', '"b": 5, "b139": 10,'), ('SHA_B139 = W.SHA["139.57"]', 'SHA_B139 = W.SHA["135"]'), ("wrong = differs_139(u, old)", "wrong = []"), ("if u[k] != was[k]]", "if False]"),
    ("if not abs(u[k] / was[k] - 1) <= IDENTITY]", "if not abs(u[k] / was[k] - 1) <= MAP_WITHIN]"), ('old["events_sha256"]["139.57"] == SHA_B139 and ', ""), (' and old["fits"][0]["seed"] == 42', ""),
    ('(MAP_WITHIN if what == "b" else IDENTITY)', "MAP_WITHIN"), ("if note == (NOTE_B if what", "if True or (NOTE_B if what"), ("(OLD_B if what", "(OLD_B139 if what"), ('"b139": SHA_B139}.get', '"b139": SHA_B}.get'),
    ('"cells": old["fits"][0]["unfolded_over_reference_eavail_W"]})', '"cells": old["fits"][0]["unfolded_over_reference_eavail_W"][:6]})'),
]


def tests(source: str) -> str:
    with tempfile.TemporaryDirectory() as t:
        d = Path(t) / "nd-unfolding/ibu_limits"
        d.mkdir(parents=True)
        for p in ("2d-unfolding", "docs"):
            (Path(t) / p).symlink_to(REPO / p)
        for p in ("winj139/w_injection_139.py", "joint139/noatime139.py", "omnifold_nn_core.py"):    # copies: they find their own folder
            (d.parent / p).parent.mkdir(exist_ok=True)
            shutil.copy(REPO / "nd-unfolding" / p, d.parent / p)
        (d / "ibu_limits.py").write_text(source)
        (d / "test_ibu_limits.py").write_text((HERE / "test_ibu_limits.py").read_text())
        r = subprocess.run([sys.executable, "-B", d / "test_ibu_limits.py"], capture_output=True, text=True, timeout=300, env=os.environ | {"PYTHONDONTWRITEBYTECODE": "1"})
    end = r.stderr.strip().splitlines()[-1]
    if not re.match(r"OK|FAILED \(", end):
        raise SystemExit(f"the tests did not run: {end}")
    return end


def main() -> int:
    src, left = (HERE / "ibu_limits.py").read_text(), 0
    if tests(src) != "OK":
        raise SystemExit("the tests fail without a fault")
    for old, new in FAULTS:
        if src.count(old) != 1:
            raise SystemExit(f"{old!r} occurs {src.count(old)} times")
        end = tests(src.replace(old, new))
        left += end == "OK"
        print("SURVIVED" if end == "OK" else "found   ", repr(old), "->", repr(new), "|", end, flush=True)
    print(f"{len(FAULTS)} faults, {left} not found")
    return int(left > 0)


if __name__ == "__main__":
    raise SystemExit(main())
