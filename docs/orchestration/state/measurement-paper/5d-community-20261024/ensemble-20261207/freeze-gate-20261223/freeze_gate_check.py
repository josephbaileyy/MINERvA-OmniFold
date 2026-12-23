#!/usr/bin/env python3
"""The freeze gate of smooth_candidate.py and fs4_sm_entry.py: judge the job's runs, per candidate (FREEZE-GATE-DESIGN.md).

    python3 -I -B freeze_gate_check.py --root JOB_DIR --config C2 CONFIG.json SHA [--config C3P ...] [--config C4 ...]
                                       --code CODE.json --out NEW.json

JOB_DIR/<run>/ holds ``rc`` (the exit code), ``stderr``, ``time`` (GNU time -v) and ``out/`` (the run's --out). CODE.json gives the
committed sha256 of smooth_candidate.py, fs4_sm_entry.py, fs4_t0_entry.py and the fit module of each candidate that has a --config.
G6 (C3P) and G7 (C4) are judged if that candidate has a --config, and the job must then have run them.
Verdicts: a candidate is PASS or FAIL by its own runs. C2 needs G1 to G5 and both refusals. If only G6 or G7 failed, C2 is WAITS: the
cause has to be written down first, because it may lie in code that C2 uses too. If a run of C2 failed, a passing C3P or C4 is WAITS
for the same reason. Exit 0: every verdict is PASS. Exit 1: one is not.
The job's cheap check comes before the runs and is not judged here. No value of a product is printed or written, and none is compared
with anything.
"""
import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

import numpy as np

N_ROWS, N_FINE = 3289238, 14 * 16 * 7 * 7 * 6
# run: (entry kind in the fs4 block or None, signal only, candidate)
RUNS = {"G1": ("probe-stability", False, "C2"), "G2": ("probe-closure", False, "C2"), "G3": ("probe-closure", True, "C2"),
        "G4": (None, False, "C2"), "G5": ("probe-closure", False, "C2"), "G6": ("probe-closure", False, "C3P"),
        "G7": ("probe-closure", False, "C4")}
MODULE = {"C2": "srff_refine.py", "C3P": "spl_refine.py", "C4": "mlp_refine.py"}
OVERLAP = ("overlap_path", "overlap_k", "overlap_seed", "overlap_n_rows")
REFUSED = {"R1-data": (2, "observed data"), "R2-config": (4, "manifest SHA-256 differs from the expected digest")}
F_NULL = "/pscratch/sd/j/josephrb/fs4-stage-20261210/ratios/nullsF/rho-genie_cv-F.npz"      # G5 must have opened it
ENTRY = ("fs4_sm_entry.py", "fs4_t0_entry.py")


def identity(cand: str, cfg: dict) -> dict:
    """The identity values that follow from the candidate's configuration."""
    want = {"threads": cfg["threads"], "n_rows_pinned": N_ROWS}
    if cand == "C4":
        return {**want, "seed": cfg["seed"], "torch_num_threads": cfg["threads"]}
    want.update(lam=cfg["c"] * N_ROWS, overlap_path="subsample", overlap_k=2048, overlap_seed=20261221)  # SRFF-OVERLAP-1221
    return {**want, "D": cfg["D"], "seed": cfg["seed"]} if cand == "C2" else want


def usage(text: str) -> tuple[float, int]:
    """(wall seconds, peak KiB) from GNU time's report."""
    wall = re.search(r"Elapsed \(wall clock\) time \(h:mm:ss or m:ss\): ([\d:.]+)", text).group(1)
    s = 0.0
    for part in wall.split(":"):
        s = 60 * s + float(part)
    return s, int(re.search(r"Maximum resident set size \(kbytes\): (\d+)", text).group(1))


def product(run: Path) -> tuple[dict, np.ndarray]:
    files = sorted(p for p in (run / "out").rglob("*") if p.is_file())
    if len(files) != 1 or files[0].suffix != ".npz":
        raise ValueError(f"{len(files)} files under out/, not one product")
    with np.load(files[0], allow_pickle=False) as z:
        return json.loads(str(z["meta"])), np.asarray(z["xsec_flat"])


def check_run(name: str, run: Path, cfg: dict, cfg_sha: str, code: dict) -> list[str]:
    """What is wrong with one of the runs that must succeed; empty if nothing is."""
    kind, signal_only, cand = RUNS[name]
    module = MODULE[cand]
    rc = (run / "rc").read_text().strip()
    if rc != "0":
        return [f"exit code {rc}"]
    meta, x = product(run)
    bad = []

    def need(ok, what):
        if not ok:
            bad.append(what)

    need(x.shape == (N_FINE,) and bool(np.all(np.isfinite(x))) and bool(np.any(x > 0)),
         "xsec_flat has the wrong length, a value that is not finite, or none above zero")
    digests = meta.get("code_sha256") or {}
    for k, v in {"candidate": cand, "config_sha256": cfg_sha, **{k: code[k] for k in ("smooth_candidate.py", module)}}.items():
        need(digests.get(k) == v, f"code_sha256.{k}")
    ref = meta.get("refinement") or {}
    if signal_only:
        need(ref.get("ran") is False and ref.get("n_template_rows") == 0, "the signal-only run refined")
        need((meta.get("experiment") or {}).get("pseudo_background_events") == 0.0, "the signal-only run has background events")
    else:
        need(ref.get("ran") is True, "the refinement did not run")
        got = ref.get("identity") or {}
        want = {"candidate": cand, "config_sha256": cfg_sha, "module": module, "module_sha256": code[module], **identity(cand, cfg)}
        for k, v in want.items():
            need(got.get(k) == v, f"identity.{k} is {got.get(k)!r}")
        fit = got.get("n_rows_fit")
        need(type(fit) is int and fit > 0, "identity.n_rows_fit is not a number of rows")       # not the pinned count: a closure row fits 10.8 million
        need(cand != "C4" or not any(k in got for k in OVERLAP), "C4's identity has an overlap value")
    block = meta.get("fs4")
    if kind is None:
        need(block is None, "smooth_candidate.py's own product has an fs4 block")
        return bad
    block = block or {}
    want = {"schema": "fs4-sm-product/1", "install": cand, "candidate": cand, "install_calls": 1, "refine_fits": [],
            "signal_only": signal_only, "entry": kind, "config_sha256": cfg_sha, "n_rows": N_ROWS, "cell": f"T0,{cand}"}
    for k, v in want.items():
        need(k in block and block[k] == v and type(block[k]) is type(v), f"fs4.{k} is {block.get(k)!r}")
    for k in ENTRY:
        need((block.get("code_sha256") or {}).get(k) == code[k], f"fs4.code_sha256.{k}")
    need((F_NULL in (block.get("opened") or [])) == (name == "G5"), "the staged F null: opened by G5 and by no other run")
    return bad


def check_refusal(name: str, run: Path) -> list[str]:
    """What is wrong with one of the runs that must be refused."""
    rc, said = REFUSED[name]
    bad = [] if (run / "rc").read_text().strip() == str(rc) else [f"exit code {(run / 'rc').read_text().strip()}, not {rc}"]
    if said not in (run / "stderr").read_text():
        bad.append(f"stderr does not say {said!r}")
    if (run / "out").exists() and any(p.is_file() for p in (run / "out").rglob("*")):
        bad.append("a refused run left a file")
    return bad


def verdicts(runs: dict, cands) -> dict:
    """PASS, FAIL or WAITS for each candidate; see the top of this file."""
    own = {c: all(r["pass"] for n, r in runs.items() if (RUNS[n][2] if n in RUNS else "C2") == c) for c in cands}
    others = {c: all(ok for d, ok in own.items() if d != c) if c == "C2" else own["C2"] for c in cands}
    return {c: "FAIL" if not own[c] else "PASS" if others[c] else "WAITS" for c in cands}


def judge(root: Path, configs: dict, code: dict) -> dict:
    """configs: {candidate: (path, sha256)}."""
    if "C2" not in configs or not set(configs) <= set(MODULE):
        raise SystemExit("REFUSED: the gate needs C2's configuration, and may have C3P's and C4's")
    cfgs = {}
    for cand, (path, sha) in configs.items():
        raw = Path(path).read_bytes()
        if hashlib.sha256(raw).hexdigest() != sha:
            raise SystemExit(f"REFUSED: the configuration of {cand} is not at its sha256")
        cfgs[cand] = json.loads(raw)
        if cfgs[cand].get("module") != MODULE[cand]:
            raise SystemExit(f"REFUSED: the configuration given for {cand} is another candidate's")
    need = {"smooth_candidate.py", *ENTRY, *(MODULE[c] for c in configs)}
    if set(code) != need or not all(re.fullmatch("[0-9a-f]{64}", str(v)) for v in code.values()):
        raise SystemExit(f"REFUSED: CODE.json does not name {sorted(need)} at a sha256 each")
    names = [n for n in RUNS if RUNS[n][2] in configs]
    there = {p.name for p in root.iterdir() if p.is_dir()}
    if there != {*names, *REFUSED}:
        raise SystemExit(f"REFUSED: the job's folders are {sorted(there)}")
    runs = {}
    for name in (*names, *REFUSED):
        try:
            if name in RUNS:
                cand = RUNS[name][2]
                bad = check_run(name, root / name, cfgs[cand], configs[cand][1], code)
            else:
                bad = check_refusal(name, root / name)
            row = dict(zip(("wall_s", "peak_kib"), usage((root / name / "time").read_text())))
        except (OSError, ValueError, KeyError, AttributeError, TypeError) as exc:      # an unreadable run is a failed run
            bad, row = [f"{type(exc).__name__}: {exc}"], {}
        runs[name] = {"pass": not bad, "problems": bad, **row}
    return {"schema": "freeze-gate/2", "verdict": verdicts(runs, configs), "config_sha256": {c: v[1] for c, v in configs.items()},
            "code_sha256": code, "runs": runs}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(allow_abbrev=False)
    for k in ("root", "code", "out"):
        ap.add_argument(f"--{k}", type=Path, required=True)
    ap.add_argument("--config", nargs=3, action="append", required=True, metavar=("CANDIDATE", "PATH", "SHA256"))
    a = ap.parse_args(argv)
    configs = {c: (Path(p), sha) for c, p, sha in a.config}
    if len(configs) != len(a.config):
        raise SystemExit("REFUSED: a candidate has two configurations")
    doc = judge(a.root, configs, json.loads(a.code.read_text()))
    with open(a.out, "x") as fh:
        fh.write(json.dumps(doc, indent=1) + "\n")
    for n, r in doc["runs"].items():
        print(n, "PASS" if r["pass"] else "FAIL: " + "; ".join(r["problems"]), r.get("wall_s"), "s", r.get("peak_kib"), "KiB")
    for c, v in doc["verdict"].items():
        print("FREEZE GATE", c, v)
    return 0 if set(doc["verdict"].values()) == {"PASS"} else 1


if __name__ == "__main__":
    sys.exit(main())
