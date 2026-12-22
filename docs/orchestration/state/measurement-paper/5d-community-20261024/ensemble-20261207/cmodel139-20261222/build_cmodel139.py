#!/usr/bin/env python3
"""C_model,5D at DEF 139 from the committed fetch (numpy only; cmodel139-20261222).

    python3 -B build_cmodel139.py --fetch <OUT>/s.out --work <new dir> --out <new dir>

The repository is public and DEF 139 values are unpublished: --fetch is the full s.out in its local OUT folder, and --work
and --out are refused inside any git checkout. Only <out>/public.txt (verdicts and digests, no value) may be committed.

The construction is nd-unfolding/pv-ladder/build_cmodel5d.py, unchanged and pinned: this file only gives its build() the
139 pins (EXPECT139), the 139 ladder config and the 139 ratio digests. In order, it
  1. decodes the 13 files of files.tsv from the fetch into <work>/products-135 and <work>/products-139; every one must be
     there once with its pinned sha256, and nothing else may be;
  2. replays 135 on the real 135 products with the builder's own EXPECT: S, x, both matrix digests and the positive
     control must equal the committed readouts/cmodel_5d.json exactly;
  3. builds 139. The builder refuses unless Tune v1's 139 unfold equals the central (r1) bit for bit.
Two rules were fixed by the director before any result (2026-12-22): that comparison gets no tolerance, and the positive
control keeps its 0.67 slope floor. Exit: 0 built and the positive control PASSED; 1 built, but the control did not pass
(labelled "not evidence": v2 does not use it, and it goes to the director and tier3); 2 refused, nothing in <out>.
The 16 reporting cells and the 27 graded base cells stay as defined at 135 (the director, 2026-12-22).
"""
import argparse
import base64
import hashlib
import json
import re
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[6]
PVL = REPO / "nd-unfolding/pv-ladder"
sys.path.insert(0, str(PVL))
import build_cmodel5d as B  # noqa: E402

READOUT135 = PVL / "readouts/cmodel_5d.json"
READOUT135_SHA = "3cfdc6a5b8c6cea5f99b4678e27f6ca5f7973ee57a79b9d139798f0751cfcd60"
P5_135 = REPO / "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/receipts-f1/run/cluster/f1b3/prep/k1_p5_rerun.npz"
CONFIG139 = REPO / "docs/orchestration/state/v2-20261130/eavail139/binding-2k/config-139.json"
CONFIG139_SHA = "85e5d561e5442948786d4c9d8d68b8ee7b849c76d77253fe4d842fcf474f907f"
PREP139 = HERE / "prep-SHA256SUMS-139"
PREP139_SHA = "9d9cd82739a42c567598c52d028a26b3aadd61c04f25b12ad7588f30d40ec3c4"
FILES_SHA = "21bf4930339827b58cded3454203ee2a8083cb4b0544a737d6252d298fdaf9b2"
CENTRAL = "central139_r1.npz"
# measured on the 135 samples; not re-measured at 139
LABELS139 = {
    "gibuu": "GiBUU's shape is applied on p_parallel < 10 GeV/c; above it the prior is unchanged. At 6 <= p_parallel < 10 "
             "GeV/c GiBUU's sample lacks the E_nu > 20 GeV part: 4.9-5.3 % of the cross section there as measured at DEF 135, "
             "not re-measured at 139. The paper's joint tests use the narrower p_parallel < 6 GeV/c "
             "(H2-DEFINITION-ADDENDUM-GIBUU-DOMAIN.md)",
    "step_adjacent": "as measured at DEF 135 (not re-measured at 139), in every reporting cell 77-100 % of the prior weight "
                     "lies beside a step in r > 0.1 drawn by the noise gate or a cut, where PV-2D found the large-shift tail; "
                     "the shifts go in as measured (H2-DEFINITION-DECLARATION.md §1.3, §3.4)",
}


def sha(b):
    return hashlib.sha256(b).hexdigest()


def pinned(path, want):
    got = sha(Path(path).read_bytes())
    if got != want:
        raise SystemExit(f"[FAIL] {path}: sha256 {got}, not the pinned {want}")
    return Path(path)


def outside_git(path):
    p = Path(path).resolve()
    for d in (p, *p.parents):
        if (d / ".git").exists():
            raise SystemExit(f"[FAIL] {path} is inside the git checkout {d}: DEF 139 values stay out of the public repository")


def public(rec):
    """What may be committed: verdicts and digests only."""
    rep, pc = rec["replay_135"], rec["positive_control"]
    return [("Tune v1's unfold equals the central bit for bit", rec["nominal_control"]["a_full_grid_bitwise"]),
            ("the 135 replay", rep["verdict"]), ("replayed 135 C_model sha256", rep["matrix_sha256"]["C_model"]),
            ("replayed 135 C_abs sha256", rep["matrix_sha256"]["C_abs"]),
            ("positive control (27 base cells)", pc["verdict"]), ("label", pc["label"]),
            ("139 C_model sha256", rec["matrix_sha256"]["C_model"]), ("139 C_abs sha256", rec["matrix_sha256"]["C_abs"]),
            ("cmodel_5d_139.npz sha256", rec["npz_sha256"]), ("fetch s.out sha256", rec["fetch_sha256"]),
            ("build_cmodel139.py sha256", rec["wrapper_sha256"])]


def file_rows():
    rows = [ln.split("\t") for ln in pinned(HERE / "files.tsv", FILES_SHA).read_text().splitlines()]
    return {(s, n): h for s, h, n, _ in rows}


def expect139(rows):
    """The builder's EXPECT with the 139 products and central; the cell definition and Stage-1 receipt are 135's."""
    e = {k: B.EXPECT[k] for k in ("definition", "fine_map", "stage1")}
    e["p5"] = rows["139", CENTRAL]
    e["products"] = {k: rows["139", f"{k}.npz"] for k in B.EXPECT["products"]}
    return e


def decode(fetch, work, rows):
    text = Path(fetch).read_text()
    blocks = re.findall(r"^== FILE (\S+) (\S+) sha256=([0-9a-f]{64}) bytes=(\d+)\n([A-Za-z0-9+/=\n]*?)^== END \1 \2$", text, re.M)
    seen = [(s, n) for s, n, *_ in blocks]
    if "FETCH-ERROR" in text or sorted(seen) != sorted(rows) or text.count("== FILE ") != len(rows):
        raise SystemExit(f"[FAIL] the fetch does not hold each pinned file once: {len(blocks)} of {len(rows)}")
    if not re.search(r"^end=\S+ rc=0$", text, re.M):
        raise SystemExit("[FAIL] the fetch did not end with rc=0")
    for s, n, h, size, body in blocks:
        raw = base64.b64decode(body.replace("\n", ""), validate=True)
        if sha(raw) != rows[s, n] or h != rows[s, n] or len(raw) != int(size):
            raise SystemExit(f"[FAIL] {s} {n}: the decoded bytes are not the pinned file's")
        d = work / f"products-{s}"
        d.mkdir(exist_ok=True)
        with (d / n).open("xb") as fh:
            fh.write(raw)


def args(products, p5, config, prep, out):
    return argparse.Namespace(products=products, p5=p5, definition=PVL / "readouts/h2_definition.json",
                              stage1=REPO / "docs/orchestration/state/s5p/stage1/stage1_inspect.json", config=config,
                              tasks=PVL / "tasks.tsv", prep_sums=prep, out_json=out / "cmodel_5d.json", out_npz=out / "cmodel_5d.npz")


def replay135(work, ref):
    out = work / "replay-135"
    out.mkdir()
    got = json.loads(json.dumps(B.build(args(work / "products-135", P5_135, PVL / "config.json", PVL / "prep-SHA256SUMS", out))))
    keys = ("S", "x", "matrix_sha256", "positive_control", "nominal_control", "inputs", "code_sha256", "cells")
    bad = [k for k in keys if got[k] != ref[k]]
    if bad:
        raise SystemExit(f"[FAIL] the 135 replay differs from the committed readout in {bad}")
    return {"verdict": "REPRODUCED", "compared": list(keys), "readout_sha256": READOUT135_SHA, "matrix_sha256": got["matrix_sha256"]}


def build139(work, expect, prep=PREP139, config=CONFIG139):
    out = work / "build-139"
    out.mkdir()
    rec = B.build(args(work / "products-139", work / "products-139" / CENTRAL, config, prep, out), expect)
    rec["labels"].update(LABELS139)
    rec["form"] = ("C_model = sum_k s_k s_k^T (M2), kappa = 1; fractional. C_abs = diag(x) C_model diag(x), x = the DEF 139 "
                   "central's integrals on the reporting cells")
    rec["definition"] = {"name": "139", "mass_pi_pm_gev": 0.13957}
    rec["central"] = "refree-leg member r1 (DIR-RULING-CENTRAL139-1222); inputs.p5_sha256 is its digest"
    rec["cells_note"] = "the 16 reporting cells and the 27 graded base cells are the ones defined at DEF 135, unchanged"
    rec["argv"] = ["build_cmodel139.py"]
    return rec, out / "cmodel_5d.npz"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    for o in ("--fetch", "--work", "--out"):
        ap.add_argument(o, type=Path, required=True)
    a = ap.parse_args(argv)
    try:
        ref = json.loads(pinned(READOUT135, READOUT135_SHA).read_text())
        pinned(CONFIG139, CONFIG139_SHA)
        pinned(PREP139, PREP139_SHA)
        code = {Path(m.__file__).name: sha(Path(m.__file__).read_bytes()) for m in (B, B.B2, B.P, B.A, B.L, B.s1)}
        if code != ref["code_sha256"]:
            raise SystemExit("[FAIL] the builder's code is not what built the committed 135 readout")
        outside_git(a.work)
        outside_git(a.out)
        if a.out.exists():
            raise SystemExit(f"[FAIL] refusing to overwrite {a.out}")
        a.work.mkdir()
        rows = file_rows()
        decode(a.fetch, a.work, rows)
        z = [np.load(a.work / "products-139" / n, allow_pickle=True)["xsec_flat"] for n in ("L-5D-PV_e_tune_v1.npz", CENTRAL)]
        same = z[0].dtype == z[1].dtype and z[0].shape == z[1].shape and z[0].tobytes() == z[1].tobytes()
        print(f"[c139] Tune v1's unfold equals the central bit for bit: {same}")
        if not same:
            raise SystemExit("[FAIL] STOP: Tune v1's 139 unfold is not the central bit for bit (no tolerance is allowed)")
        rep = replay135(a.work, ref)
        print(f"[c139] 135 replay {rep['verdict']}: {rep['matrix_sha256']}")
        rec, npz = build139(a.work, expect139(rows))
        rec["replay_135"] = rep
        rec["fetch_sha256"] = sha(a.fetch.read_bytes())
        rec["wrapper_sha256"] = sha(Path(__file__).read_bytes())
        raw = npz.read_bytes()
        rec["npz_sha256"] = sha(raw)
        a.out.mkdir()
        (a.out / "cmodel_5d_139.npz").write_bytes(raw)
        js = json.dumps(rec, indent=1) + "\n"
        (a.out / "cmodel_5d_139.json").write_text(js)
        rows = [*public(rec), ("cmodel_5d_139.json sha256", sha(js.encode()))]
        (a.out / "public.txt").write_text("".join(f"{k}: {v}\n" for k, v in rows))
    except SystemExit as e:
        print(e.code)
        return 2
    except Exception as e:
        print(f"[FAIL] {type(e).__name__}: {e}")
        return 2
    print((a.out / "public.txt").read_text(), end="")
    return 0 if rec["positive_control"]["verdict"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
