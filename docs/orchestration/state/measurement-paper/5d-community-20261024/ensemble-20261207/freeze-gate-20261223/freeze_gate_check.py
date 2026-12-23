#!/usr/bin/env python3
"""The freeze gate of smooth_candidate.py and fs4_sm_entry.py: judge the job's runs, per candidate (FREEZE-GATE-DESIGN.md).

    python3 -I -B freeze_gate_check.py --root PW/runs --runs RUNS.tsv --config C2 CONFIG.json SHA [--config C3P ...] [--config C4 ...]
                                       --code CODE.json --out NEW.json

PW/runs/<run>/ holds ``rc`` (the exit code), ``stdout``, ``stderr``, ``cpus``, ``time`` (GNU time -v) and ``out/`` (the run's --out), and nothing else.
The command and the exit status in ``time`` must be the run's row in RUNS.tsv and its ``rc``. CODE.json gives the committed sha256 of smooth_candidate.py, fs4_sm_entry.py, fs4_t0_entry.py and the fit module of each candidate that has a --config.
G6 (C3P) and G7 (C4) are judged if that candidate has a --config, and the job must then have run them.
Verdicts: a candidate is PASS or FAIL by its own runs. C2 needs G1 to G5 and both refusals. If only G6 or G7 failed, C2 is WAITS: the
cause has to be written down first, because it may lie in code that C2 uses too. If a run of C2 failed, a passing C3P or C4 is WAITS
for the same reason. Exit 0: every verdict is PASS. Exit 1: one is not.
The job's cheap check comes before the runs and is not judged here. No value of a product is printed or written, not even one that stands
where something else belongs: a problem names the field only.
"""
import argparse
import hashlib
import json
import re
import sys
import zipfile
import zlib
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


BESIDE = {"rc", "stdout", "stderr", "cpus", "time"}                                         # what job.sh writes for a run, beside out/


class Unusable(ValueError):
    """A run without one readable product. Its text is fixed: it may be printed."""


def commands(table: str, pw: str) -> dict:
    """{run: the command line that job.sh gives to GNU time}, from runs.tsv: run, limit in seconds, a variable or -, program, its arguments."""
    out = {}
    for line in table.replace("@PW@", pw).splitlines():
        row = line.split("\t")
        if len(row) < 7 or row[0] in out:
            raise SystemExit("REFUSED: runs.tsv has a short row or a run twice")
        out[row[0]] = f"timeout -k 30 {row[1]} python3 -B nd-unfolding/{row[3]} {' '.join(row[4:])}"
    return out


def identity(cand: str, cfg: dict) -> dict:
    """The identity values that follow from the candidate's configuration."""
    want = {"threads": cfg["threads"], "n_rows_pinned": N_ROWS}
    if cand == "C4":
        return {**want, "seed": cfg["seed"], "torch_num_threads": cfg["threads"]}
    want.update(lam=cfg["c"] * N_ROWS, overlap_path="subsample", overlap_k=2048, overlap_seed=20261221)  # SRFF-OVERLAP-1221
    return {**want, "D": cfg["D"], "seed": cfg["seed"]} if cand == "C2" else want


def ended(run: Path, command: str, want_rc: int) -> tuple[list[str], dict]:
    """(what is wrong with how the run ended, its wall seconds and peak KiB): the exit code first, then the files, then GNU time's report."""
    rc = (run / "rc").read_text().strip() if (run / "rc").is_file() else ""
    bad = [] if rc == str(want_rc) else [f"exit code {rc if re.fullmatch('[0-9]{1,3}', rc) else 'unreadable'}, not {want_rc}"]
    if {p.name for p in run.iterdir()} - {"out"} != BESIDE:
        bad.append("the run's folder lacks a file or holds another one")
    text = (run / "time").read_text(errors="replace") if (run / "time").is_file() else ""
    if re.findall(r'^\tCommand being timed: "(.*)"$', text, re.M) != [command]:
        bad.append("time: the command is not this run's row of runs.tsv")
    if re.findall(r"^\tExit status: (\d+)$", text, re.M) != [rc]:
        bad.append("time: the exit status is not rc")
    wall = re.findall(r"^\tElapsed \(wall clock\) time \(h:mm:ss or m:ss\): ((?:\d+:)?\d+:\d+(?:\.\d+)?)$", text, re.M)
    peak = re.findall(r"^\tMaximum resident set size \(kbytes\): (\d+)$", text, re.M)
    if len(wall) != 1 or len(peak) != 1:
        return [*bad, "time: no wall time or no peak memory"], {}
    s = 0.0
    for part in wall[0].split(":"):
        s = 60 * s + float(part)
    return bad, {"wall_s": s, "peak_kib": int(peak[0])}


def product(run: Path) -> tuple[dict, np.ndarray]:
    files = sorted(p for p in (run / "out").rglob("*") if p.is_file())
    if len(files) != 1 or files[0].suffix != ".npz":
        raise Unusable(f"{len(files)} files under out/, not one product")
    with open(files[0], "rb") as fh, np.load(fh, allow_pickle=False) as z:
        return json.loads(str(z["meta"])), np.asarray(z["xsec_flat"])


def check_run(name: str, run: Path, cfg: dict, cfg_sha: str, code: dict) -> list[str]:
    """What is wrong with the product of a run that must succeed; empty if nothing is."""
    kind, signal_only, cand = RUNS[name]
    module = MODULE[cand]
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
            need(type(got.get(k)) is type(v) and got[k] == v, f"identity.{k}")
        fit = got.get("n_rows_fit")
        need(type(fit) is int and fit > 0, "identity.n_rows_fit is not a number of rows")       # not the pinned count: a closure row fits 10.8 million
        if cand == "C4":
            need(not any(k in got for k in OVERLAP), "C4's identity has an overlap value")
        else:                                                                               # the overlap check saw every row that was fitted
            need(type(got.get("overlap_n_rows")) is int and got["overlap_n_rows"] == fit, "identity.overlap_n_rows is not n_rows_fit")
    block = meta.get("fs4")
    if kind is None:
        need(block is None, "smooth_candidate.py's own product has an fs4 block")
        return bad
    block = block or {}
    want = {"schema": "fs4-sm-product/1", "install": cand, "candidate": cand, "install_calls": 1, "refine_fits": [],
            "signal_only": signal_only, "entry": kind, "config_sha256": cfg_sha, "n_rows": N_ROWS, "cell": f"T0,{cand}"}
    for k, v in want.items():
        need(k in block and block[k] == v and type(block[k]) is type(v), f"fs4.{k}")
    for k in ENTRY:
        need((block.get("code_sha256") or {}).get(k) == code[k], f"fs4.code_sha256.{k}")
    opened = block.get("opened")
    need(type(opened) is list and (F_NULL in opened) == (name == "G5"), "the staged F null: opened by G5 and by no other run")
    return bad


def check_refusal(name: str, run: Path) -> list[str]:
    """What is wrong with one of the runs that must be refused."""
    said, bad = REFUSED[name][1], []
    if said not in (run / "stderr").read_text(errors="replace"):
        bad.append(f"stderr does not say {said!r}")
    if (run / "out").exists() and any(p.is_file() for p in (run / "out").rglob("*")):
        bad.append("a refused run left a file")
    return bad


def verdicts(runs: dict, cands) -> dict:
    """PASS, FAIL or WAITS for each candidate; see the top of this file."""
    own = {c: all(r["pass"] for n, r in runs.items() if (RUNS[n][2] if n in RUNS else "C2") == c) for c in cands}
    others = {c: all(ok for d, ok in own.items() if d != c) if c == "C2" else own["C2"] for c in cands}
    return {c: "FAIL" if not own[c] else "PASS" if others[c] else "WAITS" for c in cands}


def judge(root: Path, configs: dict, code: dict, ran: dict) -> dict:
    """configs: {candidate: (path, sha256)}. ran: commands() of runs.tsv."""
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
    if set(code) != need or not all(isinstance(v, str) and re.fullmatch("[0-9a-f]{64}", v) for v in code.values()):
        raise SystemExit(f"REFUSED: CODE.json does not name {sorted(need)} at a sha256 each")
    names = [n for n in RUNS if RUNS[n][2] in configs]
    there = {p.name for p in root.iterdir() if p.is_dir()}
    if there != {*names, *REFUSED}:
        raise SystemExit(f"REFUSED: the job's folders are {sorted(there)}")
    if set(ran) != there:
        raise SystemExit(f"REFUSED: the runs of runs.tsv are {sorted(ran)}")
    runs = {}
    for name in (*names, *REFUSED):
        bad, row = ended(root / name, ran[name], 0 if name in RUNS else REFUSED[name][0])
        try:
            if name in REFUSED:
                bad += check_refusal(name, root / name)
            elif not (bad and bad[0].startswith("exit code")):                          # a run that failed has no product to judge
                cand = RUNS[name][2]
                bad += check_run(name, root / name, cfgs[cand], configs[cand][1], code)
        except Unusable as exc:
            bad.append(str(exc))
        except (OSError, EOFError, ValueError, KeyError, AttributeError, TypeError, RecursionError, zipfile.BadZipFile, zlib.error) as exc:
            bad.append(f"unreadable: {type(exc).__name__}")                             # an unreadable run is a failed run; the text could hold a value
        runs[name] = {"pass": not bad, "problems": bad, **row}
    return {"schema": "freeze-gate/3", "verdict": verdicts(runs, configs), "config_sha256": {c: v[1] for c, v in configs.items()},
            "code_sha256": code, "runs": runs}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(allow_abbrev=False)
    for k in ("root", "runs", "code", "out"):
        ap.add_argument(f"--{k}", type=Path, required=True)
    ap.add_argument("--config", nargs=3, action="append", required=True, metavar=("CANDIDATE", "PATH", "SHA256"))
    a = ap.parse_args(argv)
    configs = {c: (Path(p), sha) for c, p, sha in a.config}
    if len(configs) != len(a.config):
        raise SystemExit("REFUSED: a candidate has two configurations")
    doc = judge(a.root, configs, json.loads(a.code.read_text()), commands(a.runs.read_text(), str(a.root.parent)))
    with open(a.out, "x") as fh:
        fh.write(json.dumps(doc, indent=1) + "\n")
    for n, r in doc["runs"].items():
        print(n, "PASS" if r["pass"] else "FAIL: " + "; ".join(r["problems"]), r.get("wall_s"), "s", r.get("peak_kib"), "KiB")
    for c, v in doc["verdict"].items():
        print("FREEZE GATE", c, v)
    return 0 if set(doc["verdict"].values()) == {"PASS"} else 1


if __name__ == "__main__":
    sys.exit(main())
