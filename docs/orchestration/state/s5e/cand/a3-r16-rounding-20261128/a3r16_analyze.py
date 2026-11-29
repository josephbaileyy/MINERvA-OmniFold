"""A3R16 analysis (laptop only): the controls of A3R16-DECLARATION.md section 2, then, only if all pass, its readings.

usage: python3 -I -B a3r16_analyze.py RUN_DIR REPO OUT_JSON

RUN_DIR is a verified fetch (a3r16_verify.py wrote RUN_DIR/data/ and RUN_DIR/SHA256SUMS). REPO is a checkout holding
the pinned operands (PINS). OUT_JSON is created exclusively, and only when every control passes.

Controls, in order (the first failure prints "A3R16-REFUSED: <control>: ..." and exits 9; nothing is written):
  C-PIN     every operand in PINS is on its sha256, every repo module imported is one of them and runs from its
            source (a fresh empty pycache prefix, no bytecode written), and assess_receipt.json records
            data_upcast_equals_data_R: true;
  C-INPUT   the 103 files under RUN_DIR/data equal their 2026-11-09 pins (sha256, bytes), and nothing else is there;
  C-A3      s5e_analyze_candidate.py:147-151 (A3's producer, executed verbatim from the pinned file, its lines' text on
            its pinned sha256) reproduce the committed 153 values of a3_rounding_shifts.csv, each, and the median and
            max, to RTOL_A3 (A3R16-AMENDMENT-2), and the argmax name exactly;
  C-CENTRAL M16 . f_up reproduces the data product's f to RTOL in every cell;
  C-FINITE  every input and reading is finite, and sigma_tot and f are positive.
Readings (descriptive, no bar): R1 signed Delta_jc = (M16 f_jit,j - M16 f_up)_c; R2 z = Delta / sigma_tot; R3 p = 100
Delta / f; R4 d = |Delta| / sigma_data with sigma_data the SD (ddof 1) over the 100 boots of M16 f_boot. For R2-R4 the
per-cell value is the max over j of the absolute value (A3's convention), summarized by median, max and argmax.
Prints "A3R16 OK ..." on success.
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import os
import sys
import tempfile
from pathlib import Path

RTOL = 1e-12
RTOL_A3 = 1e-10  # C-A3 only (A3R16-AMENDMENT-2): cross-platform last-bit differences, amplified
C_REP_KEY = "C_total_plus_C_resp_plus_C_PL5D_plus_DeltaC_e"
PRODUCER = "nd-unfolding/s5e_analyze_candidate.py"
LINE_NOS = (147, 148, 150, 151)
LINES_SHA256 = "01aee82c24adb408142de2698b093fa7117dd0d21c313dd4b6fcc1e892d8d97c"
A3_JSON = "docs/orchestration/state/s5e/cand/a3-rounding-shifts-20261109/cluster/a3_rounding_shifts.json"
A3_CSV = "docs/orchestration/state/s5e/cand/a3-rounding-shifts-20261109/cluster/a3_rounding_shifts.csv"
PRODUCT = "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/with-vf/data-product/fd_data_product_vf.json"
CONTRACT = "docs/orchestration/state/s5c/contract.json"
H2 = "nd-unfolding/pv-ladder/readouts/h2_definition.json"
ASSESS = "docs/orchestration/state/s5e/cand/assess_receipt.json"
PINS = {
    PRODUCER: "cc00829eb7baf2e64cbeb9165fd89a3ef232c54fdb7d354c3688542d6e73514a",
    "nd-unfolding/s5c_coverage.py": "e47f0d8f5677f53fe80f8d9d44b461788e0677992574877922b462d0e25ce37c",
    "nd-unfolding/s5c_assemble.py": "043f5234841a7f768523a2ca9f1a6f0aef0ee5f4c1cf99cac8b75b16cea12c27",
    "nd-unfolding/s5c_samplesize.py": "3e0b3975c0893f1e7506359b1ea956d2beadc0025bc494afca4b4ba8d4c0b6df",
    "nd-unfolding/project_cov_nd.py": "c70319c06907d2e099cca908b012025b6343b5d52cf380444a2fcacb594ab976",
    "nd-unfolding/adopt_unified_5d.py": "e1260e8dec2d39cb4653a8b4b02a198d04ea103d548a2d90b5f003f0b8044c35",
    "nd-unfolding/p4_lib.py": "11435361c800cbe08c823953403f731a4911cd19da86200841c30997d0121d29",
    "nd-unfolding/uq_math.py": "dde84d0a36b9bb7b2b747b27f3d6b3aa86e9bc004003d20a9f3ac0c0d6bb4977",
    "nd-unfolding/z_assembly.py": "6090dca4d191066fdcd768dd9770dd269e78b94f0c47a24cde66d9fbd3b71d64",
    "nd-unfolding/z_contract.py": "1fbc7cf625e848cf55337a63525ac6e50a727cecb5a7174ae5dee78d10268c0f",
    "nd-unfolding/s1_assemble.py": "b157250af21a2ef74e4164db6009a40ac596e225f33ac655475798ef49f613f7",
    "nd-unfolding/s5p_stage1_inspect.py": "26569afc0da46f21167e0908014712cd800c1e14ac63a4b245a0b493c76d3d71",
    H2: "b67907615fe2e903e60ae6caa1c141fa007676c0a1b3ae9f42490d331bfdda89",
    CONTRACT: "d54fd7c9641901736e58430e666db1ee782a54d9c95bf4439541872567c39c93",
    PRODUCT: "1a37b0820017f9e515f6e46dbf4009d0a76ef8f542975654d0c61e0a015d84e8",
    A3_JSON: "93f5f2e1c4dc8d52e30aca642e24fc1b714c1edf8a892f82a204708a2ed8f9dd",
    A3_CSV: "9ac8f7d8b74f090c28efc9023a21729ef5505090864ee1459fd998667e2c3987",
    ASSESS: "84266e309d1aae0d2db1db315750b8164413a7d0125fcaa4a6c9b25834261a2c",
}
PREFIX = "/pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/data/"
NAMES = (["data_R_upcast.npz", "data_R_jitteredge1.npz", "data_R_jitteredge2.npz"]
         + [f"boot/boot_b{b}.npz" for b in range(1, 101)])
CELLS = [f"R{c:02d}" for c in range(16)]


class Refused(Exception):
    pass


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def close(a, b, rtol=RTOL) -> bool:
    import numpy as np
    a, b = np.asarray(a, float), np.asarray(b, float)
    return a.shape == b.shape and bool(np.all(np.abs(a - b) <= rtol * np.abs(b)))


def c_pin(repo: Path, pins: dict) -> dict:
    for rel, want in pins.items():
        got = sha((repo / rel).read_bytes())
        if got != want:
            raise Refused(f"C-PIN: {rel} is {got}, not {want}")
    return {"files": len(pins)}


def c_pin_modules(repo: Path, pins: dict) -> list:
    """Every module loaded from REPO/nd-unfolding must be a pinned file (an unpinned import fails closed)."""
    nd = (repo / "nd-unfolding").resolve()
    seen = []
    for m in list(sys.modules.values()):
        f = getattr(m, "__file__", None)
        if not f or not f.endswith(".py"):
            continue
        p = Path(f).resolve()
        if nd in p.parents:
            rel = str(p.relative_to(repo.resolve()))
            if rel not in pins:
                raise Refused(f"C-PIN: imported module {rel} is not pinned")
            seen.append(rel)
    for name in ("s5e_analyze_candidate", "s5c_coverage", "s1_assemble", "s5p_stage1_inspect"):
        m = sys.modules.get(name)
        if m is None or nd not in Path(m.__file__).resolve().parents:
            raise Refused(f"C-PIN: {name} is not loaded from {nd}")
    return sorted(seen)


def c_input(run: Path, a3_json: dict) -> dict:
    data = run / "data"
    inputs = a3_json["inputs"]
    on_disk = sorted(str(p.relative_to(data)) for p in data.rglob("*") if p.is_file())
    if on_disk != sorted(NAMES):
        raise Refused(f"C-INPUT: RUN_DIR/data holds {len(on_disk)} files, not exactly the 103 names")
    for n in NAMES:
        b = (data / n).read_bytes()
        v = inputs[PREFIX + n]
        if (sha(b), len(b)) != (v["sha256"], int(v["bytes"])):
            raise Refused(f"C-INPUT: {n} is not its 2026-11-09 pin")
    return {"files": len(NAMES)}


def producer_lines(repo: Path) -> str:
    src = (repo / PRODUCER).read_bytes().decode()
    lines = src.splitlines(keepends=True)
    body = "".join(lines[n - 1] for n in LINE_NOS)
    if sha(body.encode()) != LINES_SHA256:
        raise Refused("C-A3: the producer's lines 147, 148, 150, 151 are not the pinned text")
    return "\n".join(ln[8:] for ln in body.splitlines()) + "\n"


def c_a3(repo: Path, run: Path, AC, U, names, csv_rows, receipt_a3) -> dict:
    import numpy as np
    A = run
    files = {str(A / "data" / "boot" / "boot_b*.npz"): [str(A / "data" / "boot" / f"boot_b{i}.npz") for i in range(1, 101)],
             str(A / "data" / "data_R_jitteredge*.npz"): [str(A / "data" / f"data_R_jitteredge{i}.npz") for i in (1, 2)]}

    class Glob:
        @staticmethod
        def glob(pattern):
            return list(files[pattern])     # a KeyError for any pattern but the producer's two

    ns = {"np": np, "glob": Glob, "sorted": sorted, "load_fn": AC.load_fn, "A": A, "U": U}
    exec(compile(producer_lines(repo), "s5e_analyze_candidate.py:147-151", "exec"), ns)
    jmax = ns["jmax"]
    if [r[1] for r in csv_rows] != list(names) or len(names) != 153:
        raise Refused("C-A3: the committed CSV's names are not the contract's 153")
    want = np.array([float(r[2]) for r in csv_rows])
    if not close(jmax, want, RTOL_A3):
        i = int(np.argmax(np.abs(jmax - want) / np.abs(want)))
        raise Refused(f"C-A3: {names[i]} differs from the committed value by "
                      f"{float(abs(jmax[i] - want[i]) / abs(want[i]))!r} relative")
    summary = {"median": float(np.median(jmax)), "max": float(jmax.max()), "argmax": names[int(jmax.argmax())]}
    if not (close(summary["median"], receipt_a3["median"], RTOL_A3)
            and close(summary["max"], receipt_a3["max"], RTOL_A3)
            and summary["argmax"] == receipt_a3["argmax"]):
        raise Refused(f"C-A3: summary {summary} is not the receipt's {receipt_a3}")
    return {"n": 153, "rtol": RTOL_A3, "exactly_equal": int(np.sum(jmax == want)),
            "max_rel_diff": float(np.max(np.abs(jmax - want) / np.abs(want))), "summary": summary,
            "lines_text_sha256": LINES_SHA256, "up": ns["up"], "dsig": ns["dsig"]}


def summarize(v, cells=CELLS) -> dict:
    import numpy as np
    return {"median": float(np.median(v)), "max": float(np.max(v)), "argmax": cells[int(np.argmax(v))]}


def analyze(run: Path, repo: Path, pins: dict | None = None) -> dict:
    pins = PINS if pins is None else pins
    record = {"schema": "a3r16/1", "controls": {}}
    record["controls"]["C-PIN"] = c_pin(repo, pins)
    # The pinned modules must run from their hashed source, never from a cached .pyc: look for bytecode only in a
    # fresh empty prefix, and write none.
    import numpy as np                                  # not a repo module: imported before the prefix is set
    sys.dont_write_bytecode = True
    prefix = tempfile.mkdtemp(prefix="a3r16-pycache-")
    sys.pycache_prefix = prefix
    sys.path.insert(0, str(repo / "nd-unfolding"))
    import s5e_analyze_candidate as AC
    import s1_assemble
    record["controls"]["C-PIN"]["modules"] = c_pin_modules(repo, pins)
    if any(files for _, _, files in os.walk(prefix)):
        raise Refused("C-PIN: bytecode appeared in the fresh pycache prefix")
    os.rmdir(prefix)
    if json.loads((repo / ASSESS).read_text()).get("data_upcast_equals_data_R") is not True:
        raise Refused("C-PIN: assess_receipt.json does not record data_upcast_equals_data_R: true")
    a3_json = json.loads((repo / A3_JSON).read_text())
    record["controls"]["C-INPUT"] = c_input(run, a3_json)
    U, names = AC.sc.reported_functionals(json.loads((repo / CONTRACT).read_text()))
    with open(repo / A3_CSV, newline="") as f:
        rows = list(csv.reader(f))
    if rows[0] != ["index", "name", "shift_over_data_sigma"]:
        raise Refused("C-A3: the committed CSV's header is not A3's")
    a3 = c_a3(repo, run, AC, U, names, rows[1:], a3_json["receipt"]["A3"])
    record["controls"]["C-A3"] = {k: v for k, v in a3.items() if k not in ("up", "dsig")}
    M16 = s1_assemble.functional_matrix(s1_assemble.fine_map(repo / H2))
    if M16.shape != (16, 65856):
        raise Refused(f"C-CENTRAL: M16 has shape {M16.shape}")
    d = run / "data"
    f_up = AC.load_fn(d / "data_R_upcast.npz", M16)["f"]
    f_jit = [AC.load_fn(d / f"data_R_jitteredge{j}.npz", M16)["f"] for j in (1, 2)]
    f_boot = np.array([AC.load_fn(d / "boot" / f"boot_b{b}.npz", M16)["f"] for b in range(1, 101)])
    product = json.loads((repo / PRODUCT).read_text())
    if [c["cell"] for c in product["cells"]] != CELLS:
        raise Refused("C-CENTRAL: the data product's cells are not R00-R15 in order")
    f = np.asarray(product["f"], float)
    if not close(f_up, f):
        raise Refused(f"C-CENTRAL: M16 f_up differs from the data product's f by up to "
                      f"{float(np.max(np.abs(f_up - f) / np.abs(f)))!r} relative")
    record["controls"]["C-CENTRAL"] = {"exactly_equal": int(np.sum(f_up == f)),
                                       "max_rel_diff": float(np.max(np.abs(f_up - f) / np.abs(f)))}
    C = np.asarray(product["matrices"][C_REP_KEY], float)
    diag = np.diag(C)
    for name, arr in (("f", f), ("diag C_rep", diag), ("f_up", f_up), ("f_jit", np.array(f_jit)), ("f_boot", f_boot)):
        if not np.all(np.isfinite(arr)):
            raise Refused(f"C-FINITE: {name} is not finite")
    sig_tot = np.sqrt(diag)
    sig_data = f_boot.std(axis=0, ddof=1)
    if not (np.all(sig_tot > 0) and np.all(f > 0) and np.all(sig_data > 0)):
        raise Refused("C-FINITE: sigma_tot, sigma_data and f must be positive")
    record["controls"]["C-FINITE"] = {"pass": True}
    # every control has passed: the readings
    delta = np.array([fj - f_up for fj in f_jit])          # (2, 16), signed
    z, p = delta / sig_tot, 100 * delta / f
    dd = np.abs(delta) / sig_data
    zc, pc, dc = np.abs(z).max(axis=0), np.abs(p).max(axis=0), dd.max(axis=0)
    record["readings"] = {
        "R2_z_over_sigma_tot": summarize(zc), "R3_pct_of_f": summarize(pc), "R4_over_sigma_data": summarize(dc),
        "cells": CELLS, "delta_cm2": delta.tolist(), "z": z.tolist(), "pct_of_f": p.tolist(),
        "sigma_tot": sig_tot.tolist(), "sigma_data": sig_data.tolist(), "f": f.tolist(),
        "per_cell_max_over_j": {"z": zc.tolist(), "pct": pc.tolist(), "over_sigma_data": dc.tolist()}}
    record["c_rep_key"] = C_REP_KEY
    record["pins"] = pins
    record["numpy"] = np.__version__
    record["python"] = sys.version.split()[0]
    return record


def main(argv) -> int:
    if len(argv) != 4:
        print("A3R16-REFUSED: usage: a3r16_analyze.py RUN_DIR REPO OUT_JSON")
        return 9
    run, repo, out = Path(argv[1]), Path(argv[2]), Path(argv[3])
    if out.exists():
        print(f"A3R16-REFUSED: {out} exists")
        return 9
    try:
        rec = analyze(run, repo)
    except Exception as e:  # every refusal, expected or not, is exit 9 with no record
        print(f"A3R16-REFUSED: {type(e).__name__}: {e}")
        return 9
    text = json.dumps(rec, indent=1) + "\n"
    with open(out, "x") as fh:
        fh.write(text)
    r = rec["readings"]
    print(f"A3R16 OK: C-A3 {rec['controls']['C-A3']['exactly_equal']}/153 exact; "
          f"z median {r['R2_z_over_sigma_tot']['median']:.4g} max {r['R2_z_over_sigma_tot']['max']:.4g} "
          f"({r['R2_z_over_sigma_tot']['argmax']}); record sha256 {sha(text.encode())}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
