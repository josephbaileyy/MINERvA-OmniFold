#!/usr/bin/env python3
"""Fix study step (ii): G0 (the null pair and the reproduction) and G1 (the first divergence) from the five traces.

Declaration: docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/fix-study-20261209/
FIX-STUDY-DECLARATION.md rev 1.1, §1.3 (G0, G1) and §2.2-§2.3.

    fs_divergence_analyze.py --runs DIR --rs1-base NPZ --rs1-base-sha256 H --out JSON

``--runs`` holds the five task directories of ``fs_divergence_probe.TASKS``. ``--rs1-base`` is a copy of RS1's pinned
A0 float32 base (``runs/A0/rs1_A0_b-_j-.npz``); its digest must equal ``--rs1-base-sha256``.

* **G0.** (a) each traced base's ``xsec_flat`` equals RS1's pinned base bitwise, so the tracer is a pass-through;
  (b) the two traced bases, run in separate processes, are bitwise equal at every traced quantity: their trace
  directories' SHA256SUMS are byte-equal. HOLDS, NOT REPRODUCED ((a) fails), REPEAT BROKEN ((b) fails) or TRACE INVALID.
  **If G0 does not hold, the three jittered traces are not opened.**
* **G1,** per jitter pair (base a against jitter k): the first stage, in call order (the refinement, then per iteration
  clf1, the regressor, clf2), at which a consequential difference appears, tested within a stage in the order training
  input, structure, leaf values, scoring, update operands:
  INPUT-CROSSING-FIRST, STRUCTURE-FIRST, LEAF-ONLY, SCORE-CROSSING-FIRST, UPDATE-FIRST; with no difference anywhere,
  NO-DIVERGENCE (JITTER NOT APPLIED if J fails, else INVALID) or EXTRACTION-ONLY (INVALID). Scoring is read by
  rescoring with the BASE model: a crossing is a row whose leaf in the base model differs between its base and jittered
  inputs. The study's reading is the label all three pairs share, else MIXED.
* **Structure, two definitions, both reported.** ``declared``: split features, thresholds as the model text writes
  them ({:.17g}), decision types and the tree topology (§2.2). ``bin_space``: the same, with each threshold replaced by
  its bin-space index on the training rows (``fs_divergence_probe.threshold_bins``). **G1's reading is ``bin_space``**
  (step2/README.md, Amendment A1: the compute-director's pre-data ruling of 2026-12-09). Under the protocol jitter every
  distinct value moves, so the literal threshold values move whatever the partition does, and the declared reading
  could not test what it is meant to. ``declared`` is printed beside it as ``reading_declared``.

MEASURES: the five traces. CANNOT AUTHORIZE: a remedy, the release of step (iii) or (iv) (the director reads G0 and G1
against §1.3), or any change to the estimator.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import os
import stat
import sys
from pathlib import Path

import numpy as np

_ND = Path(__file__).resolve().parent
if str(_ND) not in sys.path:
    sys.path.insert(0, str(_ND))
import fs_divergence_probe as fdp  # noqa: E402

SCHEMA = "fix-study-divergence-read/1"
BASES = ("fs2_base_a", "fs2_base_b")
JITTERS = ("fs2_j1", "fs2_j2", "fs2_j3")
PRODUCT = "fs2_b-_j{j}.npz"
STRUCTURE_KEYS = ("num_leaves", "split_feature", "decision_type", "left_child", "right_child")
PRIMARY = "bin_space (Amendment A1, the compute-director's pre-data ruling, 2026-12-09)"
QUANTILES = (0.0, 0.001, 0.01, 0.1, 0.5, 0.9, 0.99, 0.999, 1.0)


class TraceInvalid(RuntimeError):
    pass


def sha256_path(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 22), b""):
            h.update(block)
    return h.hexdigest()


class Run:
    """One task's product and its verified trace directory."""

    def __init__(self, runs: Path, task: str, jitter: int | None):
        self.task = task
        d = Path(runs) / task
        self.product = d / PRODUCT.format(j="-" if jitter is None else jitter)
        self.div = d / (self.product.name[:-4] + ".div")
        if not self.product.is_file() or not self.div.is_dir():
            raise TraceInvalid(f"{task}: product or trace missing ({self.product.name}, {self.div.name})")
        sums = self.div / "SHA256SUMS"
        if not sums.is_file():
            raise TraceInvalid(f"{task}: no SHA256SUMS")
        self.sums_text = sums.read_text()
        listed = {}
        for ln in self.sums_text.splitlines():
            h, name = ln.split("  ", 1)
            listed[name] = h
        present = {p.name for p in self.div.iterdir()} - {"SHA256SUMS", "timing.json"}
        if present != set(listed):
            raise TraceInvalid(f"{task}: files {sorted(present ^ set(listed))} are not both listed and present")
        for name, h in listed.items():
            if sha256_path(self.div / name) != h:
                raise TraceInvalid(f"{task}: {name} fails its own hash")
        try:
            self.trace = json.loads((self.div / "trace.json").read_text())
            with np.load(self.product, allow_pickle=False) as z:
                meta = json.loads(str(z["meta"]))
                xs_product = np.asarray(z["xsec_flat"])
            self.xsec = np.load(self.div / "xsec_flat.npy", allow_pickle=False)
        except (OSError, ValueError, KeyError) as exc:
            raise TraceInvalid(f"{task}: unparsable product or trace ({exc})") from exc
        if self.trace.get("schema") != fdp.SCHEMA or self.trace.get("jitter_seed") != jitter:
            raise TraceInvalid(f"{task}: trace schema or jitter seed is not the declared one")
        block = meta.get("fix_study_divergence") or {}
        if block.get("trace_sha256sums") != hashlib.sha256(self.sums_text.encode()).hexdigest():
            raise TraceInvalid(f"{task}: the product's meta does not pin this trace's SHA256SUMS")
        if meta.get("jitter_seed") != jitter:
            raise TraceInvalid(f"{task}: the product's jitter seed is {meta.get('jitter_seed')}, not {jitter}")
        if not np.array_equal(xs_product, self.xsec):
            raise TraceInvalid(f"{task}: the trace's xsec_flat is not the product's")

    def npy(self, name: str) -> np.ndarray:
        return np.load(self.div / name, allow_pickle=False)

    def model_text(self, fit: dict) -> str:
        return gzip.decompress((self.div / fit["model_file"]).read_bytes()).decode()


# ------------------------------------------------------------------------------------------------- the copy

def copy_noatime(src: Path, dst: Path, want_sha: str, noatime: bool = True) -> str:
    """RS1's base, read O_NOATIME|O_NOFOLLOW and written O_CREAT|O_EXCL; refuses unless the copy hashes to the pin.
    ``noatime=False`` is for the local tests only (macOS has no O_NOATIME)."""
    flags = os.O_RDONLY | os.O_NOFOLLOW
    if noatime:
        if not hasattr(os, "O_NOATIME"):
            raise TraceInvalid("this platform has no O_NOATIME")
        flags |= os.O_NOATIME
    fd = os.open(src, flags)
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):
            raise TraceInvalid(f"{src} is not a regular file")
        chunks = []
        while True:
            b = os.read(fd, 1 << 22)
            if not b:
                break
            chunks.append(b)
    finally:
        os.close(fd)
    data = b"".join(chunks)
    got = hashlib.sha256(data).hexdigest()
    if got != want_sha:
        raise TraceInvalid(f"{src} hashes to {got}, not the pin {want_sha}")
    out = os.open(dst, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o644)
    try:
        view = memoryview(data)
        while view:
            view = view[os.write(out, view):]
    finally:
        os.close(out)
    if sha256_path(dst) != want_sha:
        raise TraceInvalid(f"the copy {dst} does not read back at the pin")
    return got


# ------------------------------------------------------------------------------------------------------ G0

def g0(runs: Path, rs1_base: Path, rs1_sha: str) -> tuple[dict, dict]:
    rec: dict = {"rs1_base": str(rs1_base), "rs1_base_sha256": None}
    got = sha256_path(rs1_base) if Path(rs1_base).is_file() else None
    rec["rs1_base_sha256"] = got
    if got != rs1_sha:
        return {**rec, "status": "TRACE INVALID", "why": f"the RS1 base copy hashes to {got}, not {rs1_sha}"}, {}
    try:
        bases = {t: Run(runs, t, None) for t in BASES}
    except TraceInvalid as exc:
        return {**rec, "status": "TRACE INVALID", "why": str(exc)}, {}
    with np.load(rs1_base, allow_pickle=False) as z:
        ref = np.asarray(z["xsec_flat"])
    a = {t: bool(r.xsec.dtype == ref.dtype and np.array_equal(r.xsec, ref)) for t, r in bases.items()}
    sa, sb = (bases[t].sums_text for t in BASES)
    differ = []
    if sa != sb:
        la = dict(ln.split("  ", 1)[::-1] for ln in sa.splitlines())
        lb = dict(ln.split("  ", 1)[::-1] for ln in sb.splitlines())
        differ = sorted(k for k in set(la) | set(lb) if la.get(k) != lb.get(k))
    rec.update({"a_reproduces_rs1": a, "b_repeat_bitwise": not differ, "b_files_differing": differ})
    if not all(a.values()):
        rec["status"] = "NOT REPRODUCED"
    elif differ:
        rec["status"] = "REPEAT BROKEN"
    else:
        rec["status"] = "HOLDS"
    return rec, bases


# ------------------------------------------------------------------------------------------------------ G1

def stage_operands(run: Run, fit: dict) -> dict:
    """The update operands a stage produces, as the loop consumes them (raw float64)."""
    role, k = fit["role"], fit["iteration"]
    if role == "ref":
        return {n: run.npy(f"op_ref_{n}.npy") for n in ("g", "factor", "w_ref")}
    pr = run.npy("pass_reco.npy")
    new_w = run.npy(f"op_new_w_k{k}.npy")
    if role == "clf1":
        return {"odds_pass_reco": new_w[pr]}
    if role == "reg":
        return {"reg_raw_not_pass_reco": new_w[~pr], "w_pull": run.npy(f"op_w_pull_k{k}.npy")}
    return {"w_push": run.npy(f"op_w_push_k{k}.npy")}


def leaves(model_text: str, X: np.ndarray, threads: int) -> np.ndarray:
    import lightgbm as lgb
    return np.asarray(lgb.Booster(model_str=model_text).predict(X, pred_leaf=True, num_threads=threads))


def compare_stage(base: Run, jit: Run, fb: dict, fj: dict, threads: int) -> dict:
    out: dict = {"role": fb["role"], "iteration": fb["iteration"]}
    if (fb["role"], fb["iteration"]) != (fj["role"], fj["iteration"]):
        raise TraceInvalid(f"stage order differs: {fb['role']} k{fb['iteration']} vs {fj['role']} k{fj['iteration']}")
    bb, bj = base.npy(fb["bins_file"]), jit.npy(fj["bins_file"])
    if bb.shape != bj.shape:
        raise TraceInvalid(f"{fb['role']} k{fb['iteration']}: training rows differ in shape {bb.shape} vs {bj.shape}")
    out["bins_changed_rows"] = (bb != bj).sum(axis=0).astype(int).tolist()
    out["input"] = bool(any(out["bins_changed_rows"]))
    tb, tj = fdp.model_trees(base.model_text(fb)), fdp.model_trees(jit.model_text(fj))
    shape_eq = len(tb) == len(tj) and all(all(a.get(k) == b.get(k) for k in STRUCTURE_KEYS) for a, b in zip(tb, tj))
    th_eq = shape_eq and all(a.get("threshold") == b.get("threshold") for a, b in zip(tb, tj))
    thb_eq = shape_eq and fb["threshold_bins"] == fj["threshold_bins"]
    out["structure_declared"] = not th_eq
    out["structure_bin_space"] = not thb_eq
    out["threshold_values_differ"] = shape_eq and not th_eq
    out["leaf"] = not (shape_eq and all(a.get("leaf_value") == b.get("leaf_value") for a, b in zip(tb, tj)))
    if len(fb["scored"]) != len(fj["scored"]):
        raise TraceInvalid(f"{fb['role']} k{fb['iteration']}: scoring calls differ in number")
    text = base.model_text(fb)
    crossed = []
    for sb, sj in zip(fb["scored"], fj["scored"]):
        xb, xj = base.npy(sb["file"]), jit.npy(sj["file"])
        if xb.shape != xj.shape:
            raise TraceInvalid(f"{fb['role']} k{fb['iteration']}: scored rows differ in shape")
        crossed.append(int((leaves(text, xb, threads) != leaves(text, xj, threads)).any(axis=1).sum()))
    out["score_crossing_rows"] = crossed
    out["score"] = bool(any(crossed))
    ob, oj = stage_operands(base, fb), stage_operands(jit, fj)
    diffs = {}
    for n in ob:
        a, b = ob[n], oj[n]
        if a.shape != b.shape:
            raise TraceInvalid(f"{fb['role']} k{fb['iteration']}: operand {n} differs in shape")
        d = b - a
        diffs[n] = {"bitwise_equal": bool(np.array_equal(a, b)), "n_differ": int((a != b).sum()),
                    "rms": float(np.sqrt(np.mean(d * d))) if d.size else 0.0,
                    "max_abs": float(np.max(np.abs(d))) if d.size else 0.0}
    out["operands"] = diffs
    out["update"] = not all(v["bitwise_equal"] for v in diffs.values())
    return out


ORDER = (("input", "INPUT-CROSSING-FIRST"), ("structure", "STRUCTURE-FIRST"), ("leaf", "LEAF-ONLY"),
         ("score", "SCORE-CROSSING-FIRST"), ("update", "UPDATE-FIRST"))


def first_label(stages: list, structure: str) -> dict | None:
    for s in stages:
        for key, label in ORDER:
            hit = s[f"structure_{structure}"] if key == "structure" else s[key]
            if hit:
                return {"label": label, "role": s["role"], "iteration": s["iteration"],
                        "where": "refinement" if s["role"] == "ref" else "loop"}
    return None


def weight_readout(w: np.ndarray) -> dict:
    w = np.asarray(w, np.float64)
    s, s2 = float(w.sum()), float((w * w).sum())
    return {"quantiles": dict(zip([str(q) for q in QUANTILES], np.quantile(w, QUANTILES).tolist())),
            "kish_n_eff": s * s / s2 if s2 > 0 else None, "n": int(w.size)}


def g1_pair(base: Run, jit: Run, threads: int) -> dict:
    fb, fj = base.trace["fits"], jit.trace["fits"]
    if len(fb) != len(fj):
        raise TraceInvalid(f"{jit.task}: {len(fj)} fits against the base's {len(fb)}")
    stages = [compare_stage(base, jit, a, b, threads) for a, b in zip(fb, fj)]
    rec: dict = {"J": jit.trace.get("J"), "stages": stages}
    for structure in ("declared", "bin_space"):
        hit = first_label(stages, structure)
        if hit is None:
            if np.array_equal(base.xsec, jit.xsec):
                j_ok = bool((jit.trace.get("J") or {}).get("pass"))
                hit = {"label": "NO-DIVERGENCE", "status": "INVALID" if j_ok else "JITTER NOT APPLIED"}
            else:
                hit = {"label": "EXTRACTION-ONLY", "status": "INVALID"}
        rec[f"first_{structure}"] = hit
    k_last = max(f["iteration"] for f in fb)
    rec["w_push_final"] = {"base": weight_readout(base.npy(f"op_w_push_k{k_last}.npy")),
                           "jitter": weight_readout(jit.npy(f"op_w_push_k{k_last}.npy"))}
    d = jit.xsec - base.xsec
    rec["xsec_flat"] = {"bitwise_equal": bool(np.array_equal(base.xsec, jit.xsec)), "n_differ": int((d != 0).sum()),
                        "max_abs": float(np.max(np.abs(d)))}
    return rec


def study_reading(pairs: dict, structure: str) -> str:
    labels = {p[f"first_{structure}"]["label"] for p in pairs.values()}
    return labels.pop() if len(labels) == 1 else "MIXED"


def analyze(runs: Path, rs1_base: Path, rs1_sha: str, threads: int) -> dict:
    rec: dict = {"schema": SCHEMA, "code_sha256": {"fs_divergence_analyze.py": sha256_path(Path(__file__).resolve()),
                                                   "fs_divergence_probe.py": sha256_path(_ND / "fs_divergence_probe.py")}}
    g0rec, bases = g0(runs, rs1_base, rs1_sha)
    rec["G0"] = g0rec
    if g0rec["status"] != "HOLDS":
        rec["G1"] = {"status": "NOT READ", "why": f"G0 is {g0rec['status']}: the jittered traces are not opened"}
        return rec
    base = bases[BASES[0]]
    pairs = {}
    try:
        for k, task in enumerate(JITTERS, start=1):
            pairs[task] = g1_pair(base, Run(runs, task, k), threads)
    except TraceInvalid as exc:
        rec["G1"] = {"status": "INCOMPLETE", "reading": "TRACE INVALID", "why": str(exc), "pairs": pairs}
        return rec
    rec["G1"] = {"status": "READ", "pairs": pairs,
                 "reading": study_reading(pairs, "bin_space"), "reading_declared": study_reading(pairs, "declared"),
                 "primary": PRIMARY}
    return rec


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0], allow_abbrev=False)
    ap.add_argument("--runs", type=Path, required=True)
    ap.add_argument("--rs1-source", type=Path, default=None,
                    help="RS1's pinned base on pscratch: copied O_NOATIME to --rs1-base first")
    ap.add_argument("--rs1-base", type=Path, required=True)
    ap.add_argument("--rs1-base-sha256", required=True)
    ap.add_argument("--threads", type=int, default=32)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    if a.out.exists():
        print(f"refusing: {a.out} exists", file=sys.stderr)
        return 2
    if a.rs1_source is not None:
        try:
            copy_noatime(a.rs1_source, a.rs1_base, a.rs1_base_sha256)
        except (TraceInvalid, OSError) as exc:
            print(f"refusing: the RS1 base copy failed: {exc}", file=sys.stderr)
            return 3
    rec = analyze(a.runs, a.rs1_base, a.rs1_base_sha256, a.threads)
    a.out.write_text(json.dumps(rec, indent=1, sort_keys=True) + "\n")
    g1 = rec["G1"]
    print(json.dumps({"G0": rec["G0"]["status"], "G1": g1.get("reading", g1["status"]),
                      "G1_declared": g1.get("reading_declared")}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
