#!/usr/bin/env python3
"""Planted faults for ibu_cover139.py, ibu_cover139_read.py and run_cover139.py: one line is broken in memory (no file changes) and the named tests must notice it.

    python3 -B nd-unfolding/ibu_cover139/mutants_ibu_cover139.py [-j N] [number ...]        rc 0: the untouched programs pass, and every fault is noticed"""
from __future__ import annotations

import contextlib
import io
import subprocess
import sys
import types
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
P, Q, D = "ibu_cover139", "ibu_cover139_read", "run_cover139"
W, CT, CO, SH = "Writer", "Controls", "Compare", "Shifted"

FAULTS = [
    # the unfolding and OmniFold's writer around it
    (P, 'fine.append(np.array(xs) if len(fine) == at else None)', 'fine.append(np.array(xs) if len(fine) == at + 1 else None)', W),
    (P, 'return fine[at], {"estimator"', 'return fine[at] * 1.0000001, {"estimator"', W),
    (P, 'half = R.full_half(len(exp["w_truth"]), exp["w_truth"], exp["w_reco"])', 'half = R.full_half(len(exp["w_truth"]), self.inputs["w_truth"], self.inputs["w_reco"])', CT),
    (P, 'w, fine, at = R.with_inputs(self.world, exp), [], self.ks.index(K)', 'w, fine, at = R.with_inputs(self.world, self.inputs), [], self.ks.index(K)', CT),
    (P, 'np.array_equal(w.tflat, self.world.tflat) and np.array_equal(w.rflat, self.world.rflat)', 'np.array_equal(w.tflat, self.world.tflat)', CT),
    (P, 'if exp["MCgen"] is self.inputs["MCgen"] and exp["MCreco"] is self.inputs["MCreco"]:', 'if True:', CT),
    (P, 'need(role in ("block", "control") and item in own["list"]["universes"],', 'need(True,', W),
    (P, 'arrays, meta = real(a, world, role, item, ibu[0])', 'arrays, meta = real(a, world, role, item, None)', W),
    (P, 'b.s5n_pseudo.build_data(world["inputs"], world["bkg"])', 'b.s5n_pseudo.build_data(world["inputs"], {**world["bkg"], "bkg_w": 0 * world["bkg"]["bkg_w"]})', CT),
    (P, 'if role == "central":\n            extra["no_draws"]', 'if False:\n            extra["no_draws"]', W),
    (P, 'extra = {"missed_events": "own weights",', 'extra = {"missed_events": "central weights",', W),
    (P, 'need(all(given) or not any(given),', 'need(True,', W),
    (P, 'need(pins["sha256"] == a.expect_pins_sha256,', 'need(True,', W),
    (P, 'need(rest[:1] == ["unfold"],', 'need(True,', W),
    # control 4
    (P, 'need(not differ and {"obs",', 'need({"obs",', CT),
    (P, '((ui, inputs, ("w_truth", "w_reco", "flux")), (ub, bkg, ("bkg_w",)))', '((ui, inputs, ("w_reco", "flux")), (ub, bkg, ("bkg_w",)))', CT),
    (P, 'need(off <= 1e-12,', 'need(True,', CT),
    # the shifted-muon files
    (P, 'need(a.name in SHIFTED,', 'need(True,', SH),
    (P, 'need(file_sha(path) == sha,', 'need(True,', SH),
    (P, '"MuonResolution", "Muon_Energy_MINERvA"', '"Muon_Energy_Resolution", "Muon_Energy_MINERvA"', "Declared"),
    (P, '"flux": np.asarray(inputs["flux"], float)', '"flux": np.ones(14)', SH),
    (P, 'need(not target.exists(),', 'need(True,', SH),
    # the comparisons
    (P, 'return x.dtype == y.dtype and x.shape == y.shape and x.tobytes() == y.tobytes()', 'return x.shape == y.shape and np.allclose(x, y)', CO),
    (P, 'return x.dtype == y.dtype and x.shape', 'return x.shape', "Declared"),
    (P, '("truth", "role", "item", "reading", "draw", "universes")', '("truth", "role", "item", "reading", "universes")', CO),
    (P, '"draw", "universes") if mx', '"draw") if mx', CO),
    (P, 'if rows_of(mx) != rows_of(my) else', 'if False else', CO),
    (P, 'return r["n_observed_rows"], r["n_template_rows"]', 'return r["n_observed_rows"]', CO),
    (P, 'need(mx["estimator"] == "binned IBU" and "estimator" not in my,', 'need(True,', CO),
    (P, "out[name] = [k for k in x if not same(x[k], y[k])]\n    return out\n\n\ndef units", "out[name] = []\n    return out\n\n\ndef units", CO),
    (P, "if own != (item in (\"MaRES_0\", \"Flux_0\")) else", "if False else", CT),
    (P, '+ ([] if roads else ["the missed events\' weights"])', '', CO),
    (P, 'need(out, f"{theirs} holds no repeat")', 'pass', CO),
    (P, 'return RC_STOP if bad else 0', 'return 0', CT),
    # the reading: control 8
    (Q, 'need(have == set(names) and len(names) == len(who),', 'need(set(names) <= have,', CT),
    (Q, 'p.suffix == ".npz" or ".partial" in p.name', 'p.suffix == ".npz"', CT),
    (Q, 'need((m["truth"], m["role"], m["item"]) == who and', 'need(', CT),
    (Q, 'need(m["missed_events"] == ("own weights" if own else "central weights"),', 'need(True,', CT),
    (Q, 'need(m["own_weights"]["universe"] == item,', 'need(True,', CT),
    (Q, 'need(common.setdefault(k, v) == v,', 'need(common.setdefault(k, v) is not None,', CT),
    (Q, 'need(m["no_draws"]["inputs"] == "equal bit by bit",', 'need(True,', CT),
    (Q, 'need([m["input_npz_sha256"], m["bkg_dump_sha256"]] == shifted[item],', 'need(True,', CT),
    (Q, '"PASS", {}, n), f"the comparison', 'rec["verdict"], {}, n), f"the comparison', CT),
    (Q, 'need(rec["code_sha256"] == common["ibu_code_sha256"],', 'need(True,', CT),
    (Q, 'need(folder is None or all(', 'need(True or all(', CT),
    (Q, 'need(units["central"] == records', 'need(True or records', CT),
    # the covariance and the limits
    (Q, 'own = road == "own" and role == "block"', 'own = role == "block"', "Limits"),
    (Q, 'if band == sa.MINOS else x', 'if False else x', "Limits"),
    (Q, 'x01_scale(X01, z["flux"])[i]', 'x01_scale(X01, z["flux"])[0]', "Limits"),
    (Q, '/ got["central"] - 1.0 for v in cfg["vertices"]]', '/ got["central"] - 1.0 for v in cfg["vertices"][:2]]', "Limits"),
    (Q, 'seed=SEED[road, t])', 'seed=SEED["own", t])', "Limits"),
    (Q, '("stand-in", "g18"): 4_852_120', '("stand-in", "g18"): 4_852_130', "Limits"),
    (Q, 'np.array(out[t]["own"]["sigma"])', 'np.array(out[t]["stand-in"]["sigma"])', "Limits"),
    (Q, 'need(hashlib.sha256(raw).hexdigest() == want, f"{path} isn\'t', 'need(True, f"{path} isn\'t', "Limits"),
    (Q, 'need(C.file_sha(self.units / f"{u}.npz") == want,', 'need(True,', "Limits"),
    (Q, 'off <= TOL and lam[0] >= -TOL * lam[-1]', 'lam[0] >= -TOL * lam[-1]', "Limits"),
    (Q, 'off <= TOL and lam[0] >= -TOL * lam[-1]', 'off <= TOL', "Limits"),
    (Q, 'need(off <= TOL, "control 7: the three rows', 'need(True, "control 7: the three rows', "Limits"),
    (Q, 'need(np.all(truth_cells > 0) and np.all(rm["X_T"] > 0),', 'need(np.all(truth_cells >= 0) and np.all(rm["X_T"] > 0),', "Limits"),
    (Q, 'need(np.all(truth_cells > 0) and np.all(rm["X_T"] > 0),', 'need(np.all(truth_cells > 0),', "Limits"),
    (Q, '["clip_prep_sha256"] == getattr(a, f"clip_{t}")[1],', '["clip_prep_sha256"] != "",', "Low"),
    (Q, '"TO_THE_DIRECTOR_AND_JOSEPH" if hit else "PASS"', '"PASS"', "Low"),
    # the gradings
    (Q, 'need(digest(rm["C_T"], rm["C_e"], rm["gauss"], rows) == x["covariance_sha256"],', 'need(True,', "Grade"),
    (Q, 'if lim["verdict"] != "PASS":', 'if False:', "Grade"),
    (Q, 'a.limits[1] in raw_at(a.decision).decode()', 'raw_at(a.decision)', "Grade"),
    (Q, 'need(C.file_sha(a.root / "main" / name) ==', 'need(True or C.file_sha(a.root / "main" / name) ==', "Grade"),
    (Q, 'b.toy_errors(a.root / "main", t, "all", U, rm, data["f"])', 'b.toy_errors(a.root / "main", t, "all", U, rm, rm["X_T"])', "Grade"),
    (Q, 'g, chk, rule = b.graded(E, rm["C_T"],', 'g, chk, rule = b.graded(E, rm["C_e"],', "Grade"),
    (Q, '"decides": road == "own"', '"decides": road != "own"', "Grade"),
    (Q, 'need(lim["code_sha256"] == code(),', 'need(True,', "Grade"),
    (Q, 'lim["controls_sha256"]) == (SCHEMA, "limits", a.controls[1])', 'a.controls[1]) == (SCHEMA, "limits", a.controls[1])', "Grade"),
    (Q, 'need(all(lim["tunes"][t][road]["null"]["seed"] == s', 'need(all(s', "Grade"),
    (Q, 'own = {t: out[t]["own"]["grade"] for t in out}', 'own = {t: {**out[t]["own"]["grade"], "joint_flag": False} for t in out}', "Low"),
    # the fixed offset
    (Q, 'OFFSET_SEED = {k: v + 200 ', 'OFFSET_SEED = {k: v + 201 ', "Offset.test_own_g18"),
    (Q, 'for i in range(1, 9)]\n    try', 'for i in range(1, 8)]\n    try', "Offset.test_own_g18"),
    (Q, 'need(away <= 5,', 'need(True,', "Offset.test_a_failed_control_prints_no_chance"),
    (Q, 'cells = OC.control_anew(', 'cells = 0.0 and OC.control_anew(', "Offset.test_a_failed_control_prints_no_chance"),
    (Q, 'g["limits_sha256"]) == (SCHEMA, "grade", "DONE", a.limits[1])', 'a.limits[1]) == (SCHEMA, "grade", "DONE", a.limits[1])', "Offset.test_a_grading_with_other_limits_is_refused"),
    # the driver on a node
    (D, 'with B139.bound("walls"):\n        return', 'if True:\n        return', "Layout"),
    (D, 'if r.folder == "again" and r.role == "toy"]', 'if r.folder == "again"]', "Layout"),
    (D, 'out[r] = 1 - out[', 'out[r] = out[', "Layout"),
    (D, 'return self.folder in ("own", "again-own") or', 'return self.folder == "own" or', "Layout"),
    (D, 'or (self.folder == "control" and self.item in ("MaRES_0", "Flux_0"))', '', "Layout"),
    (D, 'need(all(r[:3] == a[:3] and r.own == a.own for r in runs),', 'need(True,', "Commands"),
    (D, '"threads": THREADS}', '"threads": 32}', "Commands"),
    (D, '":".join(row[2:4])', '":".join(row[:2])', "Commands"),
    (D, 'n = 1 if key[0] == "shifted" else CHUNK', 'n = CHUNK', "Layout"),
    (D, 'n = min(LANES, int(free / (MARGIN * peak)))', 'n = min(LANES, int(free / peak))', "Parts"),
    (D, 'ok = rc == 0 and', 'ok =', "Parts"),
    (D, ' and all((self.node / r.name).is_file() for r in runs)', '', "Parts"),
    (D, 'and list(took) == [Path(r.name).name for r in runs]', '', "Parts"),
    (D, 'if self.failed:\n                waiting = []', 'if False:\n                waiting = []', "Parts"),
    (D, 'and len(active) < n:', 'and True:', "Parts"),
    (D, 'if time.time() - self.t0 > self.last:', 'if False:', "Parts"),
    (D, 'if all_h > CAP:', 'if False:', "Parts"),
    (D, 'return SLOWER * (total', 'return (total', "Parts"),
    (D, 'if x in per else slowest', 'if x in per else 0', "Parts"),
    (D, 'if so_far + 3600 * more > last:', 'if False:', "Parts"),
    (D, 'return sorted(here ^ want)', 'return sorted(want - here)', "Parts"),
    (D, 'if wrong:\n        raise Stop', 'if False:\n        raise Stop', "Parts"),
    (D, 'OWN_SHA = "fd22', 'OWN_SHA = "ad22', "Commands"),
]


def one(n: int) -> int:
    """Fault ``n`` (0: none) in this process; rc 0 if the tests pass."""
    sys.path.insert(0, str(HERE))
    target, old, new, tests = FAULTS[n - 1] if n else (None, "", "", "")
    names = [(P, "test_ibu_cover139"), (Q, "test_ibu_cover139_read"), (D, "test_run_cover139")]
    if n:
        path = HERE / f"{target}.py"
        text = path.read_text()
        assert text.count(old) == 1, f"fault {n}: its line is there {text.count(old)} times"
        mod = types.ModuleType(target)
        mod.__file__ = str(path)
        if target == Q:
            __import__(P)
        sys.modules[target] = mod
        exec(compile(text.replace(old, new), str(path), "exec"), mod.__dict__)
        names = [x for x in names if x[0] == target]
    ok = True
    for _, test in names:
        module = __import__(test)
        suite = unittest.defaultTestLoader.loadTestsFromNames([tests] if n else None or [k for k, v in vars(module).items() if isinstance(v, type) and issubclass(v, unittest.TestCase) and k != "Case"], module)
        ok &= unittest.TextTestRunner(stream=sys.stderr, failfast=True).run(suite).wasSuccessful()
    return 0 if ok else 1


def main(argv: list[str]) -> int:
    if argv[:1] == ["--one"]:
        with contextlib.redirect_stdout(io.StringIO()):
            return one(int(argv[1]))
    jobs = int(argv[argv.index("-j") + 1]) if "-j" in argv else 4
    which = [int(x) for x in (argv[:argv.index("-j")] + argv[argv.index("-j") + 2:] if "-j" in argv else argv)] or list(range(len(FAULTS) + 1))
    run = lambda n: (n, subprocess.run([sys.executable, "-B", __file__, "--one", str(n)], capture_output=True, text=True, timeout=600))  # noqa: E731
    bad = []
    with ThreadPoolExecutor(jobs) as pool:
        for n, r in pool.map(run, which):
            ran = "Ran " in r.stderr and "AssertionError: fault" not in r.stderr
            fine = ran and (r.returncode == 0) == (n == 0)
            print(f"{n:3d} {'fine' if fine else 'NOT NOTICED' if ran and n else 'BROKEN'}  {(FAULTS[n - 1][1] if n else 'the untouched programs')[:110]!r}", flush=True)
            if not fine:
                bad.append(n)
                print(r.stderr[-1500:] if not ran or not n else "", flush=True)
    print(f"{len(which) - len(bad)} of {len(which)} as they should be" + (f"; look at {bad}" if bad else ""))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
