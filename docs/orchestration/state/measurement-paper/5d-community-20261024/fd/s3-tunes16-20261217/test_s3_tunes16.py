#!/usr/bin/env python3
"""Tests of s3_tunes16.py on synthetic gen5d/v1 fixtures (no real npz, no data, no NERSC).

The producer runs as a subprocess on a copy whose pins block names the fixtures. The cell values are checked against an
independent box assignment, every refusal writes nothing, and a runtime trace of every open() fails on any path
outside the inputs, the output and Python's own modules. A planted variant that opens a data file proves the trace bites.
usage: python3 -I -B test_s3_tunes16.py
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[6]
PROD = HERE / "s3_tunes16.py"
FD = "docs/orchestration/state/measurement-paper/5d-community-20261024/fd"
sys.path.insert(0, str(REPO / "nd-unfolding"))
import s5p_stage1_inspect as s1  # noqa: E402

H2_EDGES = {"pt": [0.0, 0.7, 4.5], "pz": [1.5, 4.5, 60.0], "eavail": [0.0, 0.8, 100.0],
            "q3": [0.0, 2.0, 100.0], "W": [0.0, 1.8, 100.0]}      # written out here, not imported
PHASE = "as gen_to_xsec5d.py (truth muon pT in [0,4.5], p|| in [1.5,60], theta_mu < 20 deg, CC)"
QUANT = "d5sigma/(dpT dp|| dEavail dq3 dW), cm^2/nucleon/(GeV/c)^2/GeV^3"
CONV = "genie_to_xsec3d.py / gen_to_xsec_eavailW.py: sigma_totcc/13 x N_bin/N_cc"
TUNE = {"ar23": ("AR23_20i_00_000", "genie_v3_ar23_xsec5d.npz"), "g18": ("G18_10a_02_11b", "genie_v3_g18_xsec5d.npz")}
TRACER = r'''
import json, runpy, sys
script, log, argv = sys.argv[1], sys.argv[2], sys.argv[3:]
seen = []
def hook(ev, args):
    if ev == "open":
        seen.append(str(args[0]))
    elif ev in ("os.listdir", "os.scandir"):
        seen.append("LIST:" + str(args[0]))
sys.addaudithook(hook)
sys.argv = [script] + argv
rc = 0
try:
    runpy.run_path(script, run_name="__main__")
except SystemExit as e:
    rc = e.code
with open(log, "w") as f:
    json.dump({"rc": rc, "seen": seen}, f)
sys.exit(rc)
'''


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def meta_for(key, nev, ncc, sig):
    shape = list(s1.fine_shape())
    return {"schema": "gen5d/v1", "generator": f"genie_v3_{TUNE[key][0]}", "quantity": QUANT,
            "axes": list(s1.AXES), "shape": shape, "order": "C",
            "edges": {a: [float(x) for x in s1.FINE[a]] for a in s1.AXES}, "phase_space": PHASE,
            "normalisation": {"convention": CONV, "sigma_totcc_flux_avg_per_nucleon_cm2": sig, "N_cc": ncc,
                              "N_events_in_file": ncc + 1000},
            "n_events_in_grid": nev}


class Fixture:
    def __init__(self, root: Path, seed=1):
        self.root, self.repo, self.inp = root, root / "repo", root / "repo" / "in"   # inputs inside --repo (cited by path)
        nd = self.repo / "nd-unfolding"
        (nd / "pv-ladder/readouts").mkdir(parents=True)
        for f in ("s1_assemble.py", "s5p_stage1_inspect.py"):
            shutil.copy2(REPO / "nd-unfolding" / f, nd / f)
        shutil.copy2(REPO / "nd-unfolding/pv-ladder/readouts/h2_definition.json", nd / "pv-ladder/readouts/h2_definition.json")
        (self.repo / f"{FD}/receipts-f1/run/cluster/f1b3/gen5d").mkdir(parents=True)
        planted = self.repo / f"{FD}/s1/readout/s1_assembly"
        planted.mkdir(parents=True)
        (planted / "data_b1_j1.npz").write_bytes(b"planted data stand-in")
        self.planted = planted / "data_b1_j1.npz"
        self.inp.mkdir()
        rng = np.random.default_rng(seed)
        n = int(np.prod(s1.fine_shape()))
        vol = s1.fine_volume()
        self.arrays, self.metas, self.pins = {}, {}, {}
        for k in TUNE:
            nevt = rng.integers(0, 40, n).astype(float)
            nev, ncc, sig = int(nevt.sum()), 825082 + len(k), 4.357461634409815e-38
            dens = rng.random(n) / vol
            dens *= (sig * nev / ncc) / float(np.sum(dens * vol))
            self.arrays[k] = {"xsec_flat": dens, "sumw2_flat": dens ** 2 * 1e-3, "nevt_flat": nevt}
            self.metas[k] = meta_for(k, nev, ncc, sig)
        self.write()

    def write(self, extra=None, meta_override=None, embedded_override=None):
        lines = []
        for k, (tune, name) in TUNE.items():
            a = self.arrays[k]
            m = json.loads(json.dumps(self.metas[k]))
            emb = json.loads(json.dumps(m))
            if meta_override and k in meta_override:
                meta_override[k](m)
            if embedded_override and k in embedded_override:
                embedded_override[k](emb)
            mp = self.repo / f"{FD}/receipts-f1/run/cluster/f1b3/gen5d/{name[:-4]}.meta.json"
            mp.write_text(json.dumps(m))
            p = self.inp / name
            if p.exists():
                p.unlink()
            members = dict(xsec_flat=a["xsec_flat"], sumw2_flat=a["sumw2_flat"], nevt_flat=a["nevt_flat"],
                           n_events=np.int64(int(a["nevt_flat"].sum())), shape=np.asarray(s1.fine_shape()),
                           meta_json=np.asarray(json.dumps(emb)),
                           **{f"edges_{x}": np.asarray(s1.FINE[x], float) for x in s1.AXES})
            if extra and k in extra:
                extra[k](members)
            with open(p, "wb") as f:
                np.savez(f, **members)
            self.pins[k] = {"tune": tune, "name": name, "size": p.stat().st_size, "sha256": sha(p),
                            "meta": f"{FD}/receipts-f1/run/cluster/f1b3/gen5d/{name[:-4]}.meta.json"}
            lines.append(f"{self.pins[k]['sha256']}  gen5d/{name}")
        (self.repo / f"{FD}/receipts-f1/run/cluster/f1b3/f1b3-SHA256SUMS").write_text("\n".join(lines) + "\n")

    def producer(self, pins=None, plant=False):
        src = PROD.read_text()
        block = "TUNES = " + json.dumps(pins or self.pins, indent=1) + "\n"
        new, k = re.subn(r"(?s)(# --- pins \(the tests rewrite only this block\)\n).*?(# --- end pins\n)",
                         lambda m: m.group(1) + block + m.group(2), src)
        assert k == 1
        if plant:
            new = new.replace("        fm = sa.fine_map(repo / H2)\n",
                              f"        fm = sa.fine_map(repo / H2)\n        open({str(self.planted)!r}, 'rb').close()\n")
            assert str(self.planted) in new
        p = self.root / ("prod_planted.py" if plant else "prod.py")
        p.write_text(new)
        return p

    def run(self, out=None, npz=None, pins=None, plant=False, trace=False):
        out = out or self.root / "out.json"
        args = ["--repo", str(self.repo), "--out", str(out)]
        for k, v in (npz or {k: str(self.inp / TUNE[k][1]) for k in TUNE}).items():
            args += ["--npz", f"{k}={v}"]
        prod = self.producer(pins, plant)
        env = {"PATH": "/usr/bin:/bin", "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "MKL_NUM_THREADS": "1"}
        if trace:
            tr, log = self.root / "tracer.py", self.root / "trace.json"
            tr.write_text(TRACER)
            p = subprocess.run([sys.executable, "-I", "-B", str(tr), str(prod), str(log)] + args,
                               capture_output=True, text=True, env=env, timeout=300)
            return p, out, json.loads(log.read_text())
        p = subprocess.run([sys.executable, "-I", "-B", str(prod)] + args, capture_output=True, text=True, env=env,
                           timeout=300)
        return p, out


def expected_cells(dens, sumw2, nevt):
    """An independent cell sum: each fine bin's centre placed in an H2 box with searchsorted, then the definition's map."""
    d = json.loads((REPO / "nd-unfolding/pv-ladder/readouts/h2_definition.json").read_text())
    m = d["h2_to_reporting_cell"]
    shape = s1.fine_shape()
    idx = np.unravel_index(np.arange(int(np.prod(shape))), shape)
    box = np.zeros(idx[0].size, int)
    vol = np.ones(idx[0].size)
    for k, a in enumerate(("pt", "pz", "eavail", "q3", "W")):
        e = np.asarray(s1.FINE[a], float)
        c = 0.5 * (e[:-1] + e[1:])[idx[k]]
        vol *= np.diff(e)[idx[k]]
        box = box * 2 + (np.searchsorted(H2_EDGES[a], c, side="right") - 1)
    cell = np.asarray(m)[box]
    v, e2, nn = np.zeros(16), np.zeros(16), np.zeros(16)
    for i in range(16):
        s = cell == i
        v[i], e2[i], nn[i] = (dens * vol)[s].sum(), (sumw2 * vol ** 2)[s].sum(), nevt[s].sum()
    return v, np.sqrt(e2), nn


class S3Tunes16(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="s3t16-"))
        self.fx = Fixture(self.tmp)

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def refused(self, p, out, why):
        self.assertEqual(p.returncode, 2, p.stdout + p.stderr)
        self.assertIn("S3-TUNES16 REFUSED", p.stderr)
        self.assertRegex(p.stderr, why)
        self.assertFalse(out.exists())
        self.assertFalse(list(out.parent.glob(out.name + ".partial.*")))

    def test_cells_match_an_independent_box_assignment(self):
        p, out = self.fx.run()
        self.assertEqual(p.returncode, 0, p.stderr)
        r = json.loads(out.read_text())
        self.assertEqual(r["label"], "generator definitions (gen_to_xsec5d.py GENIE extraction, genie_cv binning)")
        self.assertIn("not measured for AR23 or G18", r["definition_shift_note"])
        self.assertIn("CLOSED", r["gate"])
        for k in TUNE:
            a = self.fx.arrays[k]
            v, e, nn = expected_cells(a["xsec_flat"], a["sumw2_flat"], a["nevt_flat"])
            got = r["tunes"][k]["cells"]
            self.assertEqual(sorted(got), [f"R{i:02d}" for i in range(16)])
            for i in range(16):
                c = got[f"R{i:02d}"]
                self.assertAlmostEqual(c["value_cm2_per_nucleon"] / v[i], 1.0, places=12)
                self.assertAlmostEqual(c["stat_err"] / e[i], 1.0, places=12)
                self.assertEqual(c["nevt"], int(nn[i]))
            t = r["tunes"][k]
            self.assertAlmostEqual((sum(c["value_cm2_per_nucleon"] for c in got.values())
                                    + t["unreported_cm2_per_nucleon"]) / t["grid_total_cm2_per_nucleon"], 1.0, places=12)
            self.assertEqual(t["npz_sha256"], self.fx.pins[k]["sha256"])

    def test_the_trace_opens_only_inputs_output_and_python(self):
        p, out, tr = self.fx.run(trace=True)
        self.assertEqual(tr["rc"], 0, p.stderr)
        allowed = {str(self.fx.inp / TUNE[k][1]) for k in TUNE} | {str(out)}
        allowed |= {str(self.fx.repo / x) for x in (
            f"{FD}/receipts-f1/run/cluster/f1b3/f1b3-SHA256SUMS", "nd-unfolding/pv-ladder/readouts/h2_definition.json",
            "nd-unfolding/s1_assemble.py", "nd-unfolding/s5p_stage1_inspect.py")}
        allowed |= {str(self.fx.repo / v["meta"]) for v in self.fx.pins.values()}
        allowed |= {str(self.tmp / "prod.py"), str(self.tmp / "trace.json")}      # trace.json: the tracer's own log
        allowed |= {str(self.fx.repo / f"nd-unfolding/__pycache__/{m}.cpython-{sys.version_info[0]}{sys.version_info[1]}.pyc")
                    for m in ("s1_assemble", "s5p_stage1_inspect")}               # the import system's cache probe
        prefixes = tuple({sys.prefix, sys.base_prefix, sys.exec_prefix})
        bad = []
        for s in tr["seen"]:
            if s.startswith("LIST:"):
                if not s[5:].startswith(prefixes) and s[5:] not in (str(self.fx.repo / "nd-unfolding"),):
                    bad.append(s)
                continue
            if s.isdigit() or s in allowed or re.search(r"\.partial\.\d+$", s) or s.startswith(prefixes) or s.startswith("/dev/"):
                continue
            bad.append(s)
        self.assertEqual(bad, [])
        self.assertNotIn(str(self.fx.planted), tr["seen"])
        self.assertIn(str(self.fx.inp / TUNE["ar23"][1]), tr["seen"])

    def test_the_trace_catches_a_planted_data_open(self):
        p, out, tr = self.fx.run(trace=True, plant=True)
        self.assertIn(str(self.fx.planted), tr["seen"])

    def test_wrong_sha_pin_refuses(self):
        pins = json.loads(json.dumps(self.fx.pins))
        pins["g18"]["sha256"] = "0" * 64
        self.refused(*self.fx.run(pins=pins), r"g18: sha256 .* is not the pinned")

    def test_wrong_size_pin_refuses(self):
        pins = json.loads(json.dumps(self.fx.pins))
        pins["ar23"]["size"] += 1
        self.refused(*self.fx.run(pins=pins), r"ar23: size")

    def test_wrong_file_name_refuses(self):
        alt = self.fx.inp / "other.npz"
        shutil.copy2(self.fx.inp / TUNE["ar23"][1], alt)
        npz = {"ar23": str(alt), "g18": str(self.fx.inp / TUNE["g18"][1])}
        self.refused(*self.fx.run(npz=npz), r"ar23: file name")

    def test_a_pin_missing_from_the_sums_record_refuses(self):
        s = self.fx.repo / f"{FD}/receipts-f1/run/cluster/f1b3/f1b3-SHA256SUMS"
        s.write_text("".join(ln + "\n" for ln in s.read_text().splitlines() if "g18" not in ln))
        self.refused(*self.fx.run(), r"g18: the pin is not the committed f1b3-SHA256SUMS line")

    def test_an_extra_npz_member_refuses(self):
        self.fx.write(extra={"ar23": lambda m: m.update(extra=np.zeros(1))})
        self.refused(*self.fx.run(), r"ar23: npz members")

    def test_a_pickled_member_refuses(self):
        self.fx.write(extra={"g18": lambda m: m.update(meta_json=np.asarray([{"a": 1}], dtype=object))})
        self.refused(*self.fx.run(), r"llow_pickle|Object arrays")

    def test_shifted_edges_refuse(self):
        def shift(m):
            e = np.asarray(m["edges_pt"], float).copy()
            e[3] += 1e-9
            m["edges_pt"] = e
        self.fx.write(extra={"ar23": shift})
        self.refused(*self.fx.run(), r"ar23: the pt edges")

    def test_an_embedded_meta_that_differs_from_the_committed_meta_refuses(self):
        self.fx.write(embedded_override={"g18": lambda m: m.update(n_events_in_grid=m["n_events_in_grid"] + 1)})
        self.refused(*self.fx.run(), r"g18: the npz's embedded meta differs .* n_events_in_grid")

    def test_another_phase_space_refuses(self):
        f = lambda m: m.update(phase_space=PHASE.replace("20 deg", "25 deg"))  # noqa: E731
        self.fx.write(meta_override={"ar23": f}, embedded_override={"ar23": f})
        self.refused(*self.fx.run(), r"ar23: phase space")

    def test_a_quantity_not_per_nucleon_refuses(self):
        f = lambda m: m.update(quantity=QUANT.replace("cm^2/nucleon", "cm^2/CH"))  # noqa: E731
        self.fx.write(meta_override={"g18": f}, embedded_override={"g18": f})
        self.refused(*self.fx.run(), r"g18: quantity")

    def test_another_normalisation_convention_refuses(self):
        def f(m):
            m["normalisation"]["convention"] = "genie_mec_to_xsec3d.py: sigma_totcc/13 / N_nonMEC per event (3D convention)"
        self.fx.write(meta_override={"ar23": f}, embedded_override={"ar23": f})
        self.refused(*self.fx.run(), r"ar23: normalisation convention")

    def test_a_closure_off_by_a_millionth_refuses(self):
        self.fx.arrays["g18"]["xsec_flat"] = self.fx.arrays["g18"]["xsec_flat"] * (1 + 1e-6)
        self.fx.write()
        self.refused(*self.fx.run(), r"g18: closure")

    def test_event_counts_that_disagree_refuse(self):
        self.fx.write(extra={"ar23": lambda m: m.update(n_events=np.int64(int(m["n_events"]) + 1))})
        self.refused(*self.fx.run(), r"ar23: event counts disagree")

    def test_a_negative_density_refuses(self):
        x = self.fx.arrays["ar23"]["xsec_flat"].copy()
        x[5] = -x[5]
        self.fx.arrays["ar23"]["xsec_flat"] = x
        self.fx.write()
        self.refused(*self.fx.run(), r"ar23: xsec_flat is not")

    def test_an_existing_output_is_never_overwritten(self):
        out = self.tmp / "out.json"
        out.write_text("keep")
        p, _ = self.fx.run(out=out)
        self.assertEqual(p.returncode, 2)
        self.assertRegex(p.stderr, r"exists; nothing is overwritten")
        self.assertEqual(out.read_text(), "keep")

    def test_an_npz_outside_the_repo_refuses(self):
        out_dir = self.tmp / "outside"
        out_dir.mkdir()
        shutil.copy2(self.fx.inp / TUNE["ar23"][1], out_dir / TUNE["ar23"][1])
        npz = {"ar23": str(out_dir / TUNE["ar23"][1]), "g18": str(self.fx.inp / TUNE["g18"][1])}
        self.refused(*self.fx.run(npz=npz), r"ar23: .* is not inside --repo")

    def test_the_output_cites_each_npz_by_its_repo_path(self):
        out = self.tmp / "out.json"
        p, _ = self.fx.run(out=out)
        self.assertEqual(p.returncode, 0, p.stderr)
        rec = json.loads(out.read_text())
        for k in TUNE:
            self.assertEqual(rec["tunes"][k]["npz_path"], "in/" + TUNE[k][1])

    def test_a_missing_or_doubled_tune_refuses(self):
        self.refused(*self.fx.run(npz={"ar23": str(self.fx.inp / TUNE["ar23"][1])}), r"exactly once")
        p = self.fx.run(npz={"ar23": str(self.fx.inp / TUNE["ar23"][1]), "AR23": "x"})
        self.refused(*p, r"exactly once")

    def test_a_tampered_h2_definition_refuses(self):
        h = self.fx.repo / "nd-unfolding/pv-ladder/readouts/h2_definition.json"
        h.write_text(h.read_text().replace('"tau": 0.1', '"tau": 0.2'))
        self.refused(*self.fx.run(), r"H2 definition|sha256")


if __name__ == "__main__":
    unittest.main()
