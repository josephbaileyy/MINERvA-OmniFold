#!/usr/bin/env python3
"""IBUCOV-F's IBU units (IBUCOV-F-DECLARATION.md sections 1, 2, 5): REF-C2C1's c2 estimator (binned D'Agostini IBU in
E_R's driver seam), run at COV2D's realization d~_T in four kinds, with ``cov2d_jobs.argv`` for every argv:

  central_<T>                      argv("central", d~_T)
  uni_<T>_<BAND>_<IDX>             argv("universe", d~_T, "BAND:IDX") + --miss-map <re-pathed map>  (G2R's C_T')
  lat_<T>_<LATERAL>_<U>            argv("lateral", d~_T, <lateral basename>), $ACT = this campaign's staged copies
  rep_<T>_s<SEED>_<N>              argv("replica", d~_T, N), with --seed SEED (42 for the statistical block; 45, 48,
                                   51, 54 for C08's columns)

Every IBU mechanism is ``2d-unfolding/ref_c2c1/ref_c2c1.py``'s, imported unchanged (run_driver, roounfold_bayes,
dagostini, xsec_at_every_k, c_sim, own_hxsec, tfile_guard, sha256). What differs from IBUB's unit (ibub_unit.py):
- the readable set is the staging root alone, applied as ref_c2c1.tfile_guard around run_driver (run_driver's own
  guard takes one root): $UNI is the staged copy (BINDING-3: a ROOT open is not O_NOATIME, so the protected original
  is never opened), and --miss-map is G2R's map re-pathed to that copy by ibucov_f_remap.py (re2_driver's
  g2r_miss_override refuses a map naming another realpath or size);
- --miss-map is admitted on universe units only, and refused on every other unit (C-G2R);
- each unit records hFlux_pt (C-X01), the refinement's random_state (C-SEED45) and the miss-map provenance (C-MAP);
  a universe unit's C-MAP also carries map_check: the staged bound map at G2R's digest, the re-pathed map equal to it
  in every array but omnifile, omnifile the staged $UNI, and the three digests (bound map, re-pathed map, $UNI).

Writes <name>.root (the driver's output), <name>.npz (ks, xsec at every K on the full grid, meta) and <name>.done.

    python ibucov_f_unit.py run --config CONFIG --unit NAME [--unit NAME ...] --out DIR
MEASURES: one driver run per unit. CANNOT AUTHORIZE: any reading (ibucov_f_readout.py applies the declared ones).
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import re
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[6]   # HERE = .../docs/orchestration/state/measurement-paper/5d-community-20261024/fd/<dir>
sys.path.insert(0, str(REPO / "2d-unfolding" / "ref_c2c1"))
sys.path.insert(0, str(REPO / "2d-unfolding" / "cov2d" / "jobs"))
RC_GATE, RC_CONTROL = 3, 4
KINDS = ("central", "universe", "lateral", "replica")
CONTROLS = {"central": {"C-G2R", "C-FILL", "C-ROO", "C-SIM", "C-DATA", "C-CELLS"},
            "universe": {"C-G2R", "C-FILL", "C-ROO", "C-DATA", "C-MAP", "C-CELLS"},
            "lateral": {"C-G2R", "C-FILL", "C-ROO", "C-DATA", "C-CELLS"},
            "replica": {"C-G2R", "C-FILL", "C-ROO", "C-DATA", "C-SEED", "C-CELLS"}}
TUNES = ("AR23", "G18")
C08_SEEDS = (42, 45, 48, 51, 54)


class GateFailure(RuntimeError):
    pass


def parse_unit(name: str, bands: dict, laterals) -> dict:
    """The unit's kind, tune and details from its name; anything undeclared is refused."""
    m = re.fullmatch(r"central_(AR23|G18)", name)
    if m:
        return {"name": name, "kind": "central", "tune": m[1], "extra": None, "seed": 42}
    m = re.fullmatch(r"uni_(AR23|G18)_(.+)_(\d+)", name)
    if m and m[2] in bands and int(m[3]) < bands[m[2]]:
        return {"name": name, "kind": "universe", "tune": m[1], "extra": f"{m[2]}:{int(m[3])}", "seed": 42}
    m = re.fullmatch(r"lat_(AR23|G18)_(.+)_([01])", name)
    if m and m[2] in laterals:
        return {"name": name, "kind": "lateral", "tune": m[1],
                "extra": f"runEventLoopOmniFold_5D_MEFHC_active_{m[2]}_{m[3]}.root", "seed": 42}
    m = re.fullmatch(r"rep_(AR23|G18)_s(\d+)_(\d+)", name)
    if m:
        s, n = int(m[2]), int(m[3])
        if (s == 42 and 1 <= n <= 300) or (s in C08_SEEDS[1:] and 1 <= n <= 20):
            return {"name": name, "kind": "replica", "tune": m[1], "extra": str(n), "seed": s}
    raise ValueError(f"undeclared unit {name!r}")


def build_argv(cj, cfg: dict, unit: dict) -> list:
    """cov2d_jobs.argv with this campaign's staged paths; universe units add --miss-map; replicas set their seed."""
    stage = Path(cfg["staging"]["root"])
    data = stage / cfg["staging"]["data"][unit["tune"]]
    a = list(cj.argv(unit["kind"], str(data), unit["extra"] or ""))
    if unit["kind"] == "universe":
        a += ["--miss-map", cfg["staging"]["map_uni"]]
    if a.count("--seed") != 1:
        raise GateFailure(f"{unit['name']}: argv has {a.count('--seed')} --seed options")
    a[a.index("--seed") + 1] = str(unit["seed"])
    subs = {"$CV": str(stage / cfg["staging"]["CV"]), "$MC": str(stage / cfg["staging"]["MC"]),
            "$FLUXU": str(stage / cfg["staging"]["FLUXU"]), "$UNI": str(stage / cfg["staging"]["UNI"])}
    out = []
    for x in a:
        if x.startswith("$ACT/"):
            x = str(Path(cfg["staging"]["laterals_dir"]) / x[len("$ACT/"):])
        out.append(subs.get(x, x))
    if any(x.startswith("$") for x in out):
        raise GateFailure(f"{unit['name']}: unresolved variable in {out}")
    g2r_check(unit, out)
    return out


def g2r_check(unit: dict, argv: list) -> None:
    """C-G2R: --miss-map reaches the driver on universe units only (either spelling), and exactly once there."""
    n = sum(1 for x in argv if x.split("=", 1)[0] == "--miss-map")
    if unit["kind"] == "universe" and n != 1:
        raise GateFailure(f"C-G2R: universe unit {unit['name']} carries --miss-map {n} times")
    if unit["kind"] != "universe" and n:
        raise GateFailure(f"C-G2R: {unit['kind']} unit {unit['name']} carries --miss-map")


def readable(cfg: dict, unit: dict) -> tuple:
    """The roots a unit's ROOT reads may fall under: the staging root alone, for every kind of unit."""
    return (Path(cfg["staging"]["root"]),)


def file_sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for b in iter(lambda: fh.read(1 << 22), b""):
            h.update(b)
    return h.hexdigest()


_MAP_CHECK: dict = {}


def map_check(cfg: dict) -> dict:
    """C-MAP's link from G2R's bound map to the re-pathed one the driver reads (once per process): the staged bound map
    is at G2R's digest; the two have the same members, and every array but omnifile is equal in dtype, shape and
    bytes; the bound map's omnifile is the original $UNI and the re-pathed one's the staged copy, which the stage proved
    byte-identical at uni_sha256."""
    st, i = cfg["staging"], cfg["inputs"]
    root = Path(st["root"])
    bound, staged = root / st["map"], Path(st["map_uni"])
    key = (str(bound), str(staged))
    if key not in _MAP_CHECK:
        with np.load(bound, allow_pickle=False) as zb, np.load(staged, allow_pickle=False) as zu:
            keys = set(zb.files)
            shaped = keys == set(zu.files) and {"omnifile", "omnifile_size"} <= keys
            equal = shaped and all(zb[k].dtype == zu[k].dtype and zb[k].shape == zu[k].shape
                                   and zb[k].tobytes() == zu[k].tobytes() for k in sorted(keys - {"omnifile"}))
            was = str(zb["omnifile"]) if shaped else None
            now = str(zu["omnifile"]) if shaped else None
        rec = {"bound_sha256": file_sha256(bound), "staged_sha256": file_sha256(staged),
               "uni_sha256": i["UNI"]["sha256"], "arrays_equal": bool(equal), "omnifile_was": was, "omnifile": now}
        rec["pass"] = bool(rec["bound_sha256"] == i["MAP"]["sha256"] and equal and was == i["UNI"]["path"]
                           and now == str(root / st["UNI"]))
        _MAP_CHECK[key] = rec
    return dict(_MAP_CHECK[key])


def provenance(path: Path) -> dict:
    import ROOT
    f = ROOT.TFile.Open(str(path))
    out = {}
    for key in f.GetListOfKeys():
        obj = key.ReadObj()
        if obj.ClassName() == "TNamed":
            out[key.GetName()] = obj.GetTitle()
    f.Close()
    return out


def hflux_pt(path: Path) -> list:
    import ROOT
    f = ROOT.TFile.Open(str(path))
    h = f.Get("hFlux_pt")
    v = [float(h.GetBinContent(i)) for i in range(1, h.GetNbinsX() + 1)]
    f.Close()
    return v


def max_rel(a, b) -> float:
    a, b = np.asarray(a, np.float64), np.asarray(b, np.float64)
    if a.shape != b.shape or not (np.all(np.isfinite(a)) and np.all(np.isfinite(b))):
        return float("inf")
    d = np.abs(a - b)
    scale = np.abs(b)
    with np.errstate(divide="ignore", invalid="ignore"):
        r = np.where(scale > 0, d / scale, np.where(d > 0, np.inf, 0.0))
    return float(r.max()) if r.size else 0.0


def unit_controls(unit: dict, cfg: dict, prov: dict, argv: list, root: Path, own, xs: dict, roo: float,
                  sim: dict | None, rep: np.ndarray) -> dict:
    """The unit's declared controls (CONTROLS[kind])."""
    c2 = cfg["c2"]
    primary = c2["primary"]
    controls = {"C-G2R": {"pass": True}}
    fill = max_rel(own, xs[primary])
    controls["C-FILL"] = {"max_rel": fill, "pass": bool(fill <= c2["c_fill_rtol"])}
    controls["C-ROO"] = {"max_rel": roo, "pass": bool(roo <= c2["c_roo_rtol"])}
    if sim is not None:
        controls["C-SIM"] = sim
    recorded = json.loads(prov.get("runArgv", "null")) or []
    want_data = cfg["inputs"]["data"][unit["tune"]]["sha256"]
    controls["C-DATA"] = {"argv_equal": list(recorded[1:]) == argv + ["--out", str(root)],
                          "dataFileSha256": prov.get("dataFileSha256"), "expected": want_data}
    controls["C-DATA"]["pass"] = bool(controls["C-DATA"]["argv_equal"] and prov.get("dataFileSha256") == want_data)
    if unit["kind"] == "universe":
        mm = json.loads(prov["g2rMissMap"]) if "g2rMissMap" in prov else {}
        mc = map_check(cfg)
        ok = mc["pass"] and mm.get("sha256") == mc["staged_sha256"] and mm.get("universe") == unit["extra"]
        controls["C-MAP"] = {"miss_map": mm, "map_check": mc, "pass": bool(ok)}
    if unit["kind"] == "replica":
        rs = (json.loads(prov.get("re2Refinement", "{}")).get("params") or {}).get("random_state")
        controls["C-SEED"] = {"random_state": rs, "want": unit["seed"] + 3, "pass": rs == unit["seed"] + 3}
    finite = {str(K): bool(np.all(np.isfinite(np.asarray(xs[K])[rep]))) for K in (10, 5)}
    controls["C-CELLS"] = {"finite": finite, "pass": all(finite.values())}
    if set(controls) != CONTROLS[unit["kind"]]:
        raise GateFailure(f"{unit['name']}: controls {sorted(controls)} are not the declared {sorted(CONTROLS[unit['kind']])}")
    return controls


def gate_env(cfg: dict, rc) -> dict:
    cpus = rc.cpu_count()
    if cpus != int(cfg["e_r"]["cpus"]):
        raise GateFailure(f"needs {cfg['e_r']['cpus']} CPUs, this process has {cpus}")
    threads = {k: os.environ.get(k) for k in cfg["e_r"]["thread_env"]}
    if threads != cfg["e_r"]["thread_env"]:
        raise GateFailure(f"needs the thread environment {cfg['e_r']['thread_env']}, not {threads}")
    return {"cpus": cpus, "threads": threads}


def write_excl(path: Path, data: bytes) -> None:
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o644)
    try:
        view, done = memoryview(data), 0
        while done < len(view):
            n = os.write(fd, view[done:])
            if n <= 0:
                raise OSError(f"write to {path} made no progress")
            done += n
    finally:
        os.close(fd)


def run_unit(rc, cj, driver, ohf, cfg: dict, unit: dict, out: Path, bound: dict, rep: np.ndarray,
             unfolder=None) -> int:
    name = unit["name"]
    root, npz, marker = out / f"{name}.root", out / f"{name}.npz", out / f"{name}.done"
    if any(p.exists() or p.is_symlink() for p in (root, npz, marker)):
        print(f"refusing: {name} exists; nothing is overwritten", file=sys.stderr)
        return RC_CONTROL
    t0 = time.time()
    try:
        env = gate_env(cfg, rc)
        argv = build_argv(cj, cfg, unit)
        c2 = cfg["c2"]
        ks = list(c2["scan"])
        lib = str(Path(cfg["staging"]["root"]) / cfg["staging"]["lib"])
        prod = unfolder or (lambda M, T, y, k: rc.roounfold_bayes(M, T, y, k, lib))
        with rc.tfile_guard(readable(cfg, unit), (out.resolve(),), "the driver (outside its readable set)"):
            cap = rc.run_driver(driver, ohf, argv, root, ibu={"unfolder": prod, "ks": ks, "primary": c2["primary"]})
        xs = rc.xsec_at_every_k(driver, cap, ks)
        own = rc.own_hxsec(driver, root, (out, Path(cfg["staging"]["root"])))
        numpy_traj = rc.dagostini(cap["M"], cap["T"], cap["y"], ks)
        roo = max(max_rel(cap["traj"][K], numpy_traj[K]) for K in ks)
        sim = rc.c_sim(driver, cap, rc.dagostini, ks, c2["c_sim_rtol"]) if unit["kind"] == "central" else None
        prov = provenance(root)
        controls = unit_controls(unit, cfg, prov, argv, root, own, xs, roo, sim, rep)
        mm = json.loads(prov["g2rMissMap"]) if "g2rMissMap" in prov else None
        rs = (json.loads(prov.get("re2Refinement", "{}")).get("params") or {}).get("random_state")
        meta = {"schema": "ibucov-f-unit/1", "unit": name, "kind": unit["kind"], "tune": unit["tune"],
                "extra": unit["extra"], "seed": unit["seed"], "argv": argv, "controls": controls,
                "miss_map": mm, "refinement_random_state": rs, "hflux_pt": hflux_pt(root),
                "job": bound["job"], "deploy_head": bound["deploy_head"], "env": env,
                "runner_sha256": rc.sha256(Path(__file__).resolve()), "seconds": round(time.time() - t0, 3)}
        passed = all(v["pass"] for v in controls.values())
        buf = io.BytesIO()
        np.savez_compressed(buf, ks=np.array(ks), xsec=np.array([xs[K] for K in ks]), meta=json.dumps(meta, default=str))
        write_excl(npz, buf.getvalue())
        write_excl(marker, (json.dumps({"unit": name, "kind": unit["kind"], "tune": unit["tune"], "job": bound["job"],
                                        "deploy_head": bound["deploy_head"], "verdict": "PASS" if passed else "FAIL",
                                        "seconds": meta["seconds"], "sha256": hashlib.sha256(buf.getvalue()).hexdigest(),
                                        "root_sha256": rc.sha256(root)}) + "\n").encode())
    except GateFailure as e:
        print(f"refusing: {name}: {e}", file=sys.stderr)
        return RC_GATE
    print(json.dumps({"unit": name, "seconds": meta["seconds"], "controls": {k: v["pass"] for k, v in controls.items()}}),
          flush=True)
    return 0 if passed else RC_CONTROL


def under_namespace(out: Path, ns: str) -> bool:
    """The products' directory resolves inside the campaign namespace (a link out of it refuses)."""
    return str(out.resolve()).startswith(ns.rstrip("/") + "/")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="mode", required=True)
    r = sub.add_parser("run")
    r.add_argument("--config", required=True, type=Path)
    r.add_argument("--unit", action="append", required=True)
    r.add_argument("--out", required=True, type=Path)
    a = ap.parse_args(argv)
    import ref_c2c1 as rc       # noqa: E402
    import cov2d_jobs as cj     # noqa: E402
    import cov2d as c           # noqa: E402
    cfg = json.loads(a.config.read_text())
    for rel, digest in cfg["code_sha256"].items():
        if rc.sha256(REPO / rel) != digest:
            print(f"refusing: {rel} digest differs from the config", file=sys.stderr)
            return RC_GATE
    import subprocess
    hd = subprocess.run(["git", "-C", str(REPO), "rev-parse", "HEAD"], capture_output=True, text=True)
    st = subprocess.run(["git", "-C", str(REPO), "status", "--porcelain"], capture_output=True, text=True)
    head = hd.stdout.strip()
    if hd.returncode or st.returncode or not head or st.stdout or os.environ.get("IBUCOVF_DEPLOY") != head \
            or not os.environ.get("SLURM_JOB_ID"):
        print("refusing: the deploy must be clean and IBUCOVF_DEPLOY its HEAD, inside a Slurm job", file=sys.stderr)
        return RC_GATE
    if not under_namespace(a.out, cfg["namespace"]):
        print(f"refusing: --out {a.out} is not under the namespace {cfg['namespace']}", file=sys.stderr)
        return RC_GATE
    bound = {"job": os.environ["SLURM_JOB_ID"], "deploy_head": head}
    units = [parse_unit(u, c.BANDS, c.LATERAL_BANDS) for u in a.unit]
    rep = np.asarray(cfg["rep"], bool)
    driver, ohf = rc.load_driver()
    a.out.mkdir(parents=True, exist_ok=True)
    rcs = [run_unit(rc, cj, driver, ohf, cfg, u, a.out, bound, rep) for u in units]
    return max(rcs)


if __name__ == "__main__":
    sys.exit(main())
