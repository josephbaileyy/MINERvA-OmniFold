#!/usr/bin/env python3
"""C_model,5D with the corrected GiBUU ratio: cmodel139-20261222/build_cmodel139.py unchanged, with one of its thirteen files replaced.

    python3 -B build_corrected.py --corrected PRODUCT.npz --old-again OLD.npz --work NEW_DIR --out NEW_DIR          the unfolding that starts from the corrected ratio
    python3 -B build_corrected.py --control --work NEW_DIR --out NEW_DIR                        nothing replaced: has to give the committed matrices again, bit for bit

GiBUU's events with negative weight had been dropped from the ratio instead of subtracted. The corrected ratio and the unfolding from it are named below by
sha256. The other twelve files come from the same committed fetch as before, the 135 replay and every check of the builder run as before, and the builder
compares the ratio named in the product's own header with the one named here.

One check of the builder needs a bridge: all products must name the same unfolding programs, and those had changed in text by January 2027. OLD.npz is the old
ratio unfolded again beside the corrected one, in the same job with the same programs. Its cross section has to equal the released one bit for bit. Only
then the corrected product's programs count as the same, and nothing else in its header is let through.

Run it with OPENBLAS_CORETYPE=SkylakeX: with that the control is equal in every bit; with others two rounding-level diagnostics differ. It prints names, sha256 and the control's verdict, no value.
Exit: 0 built and the positive control passed, 1 built and it didn't pass (the matrix counts all the same; the label goes with it), 2 refused."""
import argparse
import contextlib
import io
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
OLD = HERE.parent / "cmodel139-20261222"
sys.path.insert(0, str(OLD))
import build_cmodel139 as C  # noqa: E402

FETCH = OLD / "receipts/fetch-20261222T044854Z/s.out.txt"
GIBUU = ("139", "L-5D-PV_e_gibuu.npz")
PRODUCT = "0db573c5cd9ebb6dfa683bec77fc29fd60670ceb374485a91ba27537702e7a58"          # the unfolding with the corrected ratio, 2 January 2027
OLD_AGAIN = "046f0e7f1d0a9a6abc756e41abbe9b7a684e6643d6ebdac4f00027f394c37bce"        # the old ratio unfolded again in the same job
RATIO = "87d70f44221e47617158cb75051a5e5fe6ccba6d71248a8fa955b06f330a83ec"            # the corrected ratio, gibuu.json
RATIO_WAS = "99b3c379485d8034bfacefc83529abbe7772925f58c3e7728b43b7ae11ff860a"
NOTE = ("GiBUU's unfolding starts from the corrected ratio, in which events with negative weight are subtracted; the version of 22 December 2026 (cmodel139-20261222) "
        "had dropped them")


def head(path):
    with np.load(path, allow_pickle=True) as z:
        return json.loads(str(z["meta"])), z["xsec_flat"].tobytes()


def bridge(old_again: Path, released: Path, corrected: Path) -> None:
    """Let the builder's check of the programs' sums pass for the corrected product, if the same programs give the released old one again."""
    if C.sha(old_again.read_bytes()) != OLD_AGAIN:
        raise SystemExit("STOP: this is not the old ratio's unfolding from the same job")
    (m, x), (m0, x0), (new, _) = head(old_again), head(released), head(corrected)
    if x != x0 or m["ratio_sha256"] != m0["ratio_sha256"] or m["code_sha256"] != new["code_sha256"] or m["slurm_job"] != new["slurm_job"]:
        raise SystemExit("STOP: the old ratio unfolded again isn't the released result bit for bit, or the corrected one comes from other programs or another job")
    check = C.B.A.check_meta

    def checked(name, meta, task, ratios, cfg, ref):
        if name == GIBUU[1] and meta["code_sha256"] == new["code_sha256"]:
            meta = {**meta, "code_sha256": m0["code_sha256"]}
        return check(name, meta, task, ratios, cfg, ref)
    C.B.A.check_meta = checked


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0], allow_abbrev=False)
    ap.add_argument("--corrected", type=Path)
    ap.add_argument("--old-again", type=Path)
    ap.add_argument("--control", action="store_true")
    for o in ("--work", "--out"):
        ap.add_argument(o, type=Path, required=True)
    a = ap.parse_args(argv)
    if (a.corrected is None) != a.control or (a.old_again is None) != a.control:
        raise SystemExit("STOP: either --corrected PRODUCT --old-again PRODUCT, or --control")
    if a.out.exists():
        raise SystemExit(f"STOP: {a.out} exists")
    try:
        ref = json.loads(C.pinned(C.READOUT135, C.READOUT135_SHA).read_text())
        C.pinned(C.CONFIG139, C.CONFIG139_SHA)
        C.pinned(C.PREP139, C.PREP139_SHA)
        if {Path(m.__file__).name: C.sha(Path(m.__file__).read_bytes()) for m in (C.B, C.B.B2, C.B.P, C.B.A, C.B.L, C.B.s1)} != ref["code_sha256"]:
            raise SystemExit("STOP: the builder's code is not what built the committed 135 readout")
        a.work.mkdir()
        rows, prep = C.file_rows(), C.PREP139
        C.decode(FETCH, a.work, rows)
        if not a.control:
            raw = a.corrected.read_bytes()
            if C.sha(raw) != PRODUCT:
                raise SystemExit("STOP: this is not the unfolding with the corrected ratio")
            released = a.work / "released-gibuu.npz"
            (a.work / "products-139" / GIBUU[1]).rename(released)
            (a.work / "products-139" / GIBUU[1]).write_bytes(raw)
            rows[GIBUU] = PRODUCT
            was = prep.read_text()
            if was.count(RATIO_WAS) != 1:
                raise SystemExit("STOP: the list of ratios doesn't name the old one once")
            prep = a.work / "prep-SHA256SUMS-139"
            prep.write_text(was.replace(RATIO_WAS, RATIO))
        z = [np.load(a.work / "products-139" / n, allow_pickle=True)["xsec_flat"] for n in ("L-5D-PV_e_tune_v1.npz", C.CENTRAL)]
        if z[0].tobytes() != z[1].tobytes():
            raise SystemExit("STOP: Tune v1's unfolding is not the central one bit for bit")
        with contextlib.redirect_stdout(io.StringIO()):
            replay = C.replay135(a.work, ref)
            if not a.control:
                bridge(a.old_again, released, a.corrected)
            rec, npz = C.build139(a.work, C.expect139(rows), prep)
    except SystemExit as e:
        print(e.code)
        return 2
    rec["replay_135"], rec["fetch_sha256"] = replay, C.sha(FETCH.read_bytes())
    rec["wrapper_sha256"] = C.sha(Path(__file__).read_bytes())
    if not a.control:
        rec["labels"]["corrected"] = NOTE
        rec["same_programs"] = {"old_ratio_again_sha256": OLD_AGAIN, "verdict": "the released cross section bit for bit, from the same job and programs as the corrected one"}
    raw = npz.read_bytes()
    rec["npz_sha256"] = C.sha(raw)
    text = (json.dumps(rec, indent=1) + "\n").encode()
    if a.control:
        was = json.loads((OLD / "readout/cmodel_5d_139.json").read_text())
        odd = [k for k in was if k not in ("wrapper_sha256", "npz_sha256") and json.loads(text)[k] != was[k]]
        with np.load(OLD / "readout/cmodel_5d_139.npz") as p, np.load(io.BytesIO(raw)) as q:
            odd += [k for k in p.files if p[k].tobytes() != q[k].tobytes()] + sorted(set(p.files) ^ set(q.files))
        if odd:
            print(f"STOP: the control doesn't give the committed readout again: {odd}")
            return 2
        print("control: the committed readout again, every array bit for bit")
    a.out.mkdir()
    (a.out / "cmodel_5d_139.npz").write_bytes(raw)
    (a.out / "cmodel_5d_139.json").write_bytes(text)
    print(f"positive control {rec['positive_control']['verdict']}; npz {C.sha(raw)} json {C.sha(text)}")
    return 0 if rec["positive_control"]["verdict"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
