#!/usr/bin/env python3
"""Version 2's result file R.npz: what fd_gencmp139.py and fd_g_predictions139.py take as --result. LR's comparison takes the same file.

    v2_result.py --block DIR/cpl_block.npz SHA256 --block-json DIR/cpl_block.json SHA256 --run-record DIR/PROFILE.json SHA256
                 --cresp cresp.npz SHA256 --out R.npz

f is the block's (the assembly's f). ``reported`` is C_total + C_resp + C_PL,5D and ``nopl`` is C_total + C_resp: the block's and C_resp's
own matrices, copied. Nothing is computed for the file. Before it is written: DIR is one ``cpl-block`` run of profile v2 that ended with 0;
the block's readout names this block and this C_resp, passed all its controls, is on the sixteen cells and names no input of version 1's; reported - nopl is the block's C_PL,5D to 1e-12; and fd_gencmp139.py accepts the file.
On version 2's files it runs only after the director's go-ahead for the first number. It prints no value, only the file's sha256.
CANNOT AUTHORIZE: a run, a number or a claim.
"""
import argparse
import hashlib
import io
import json
import os
import sys
import tempfile
from pathlib import Path

import numpy as np

ND = Path(__file__).resolve().parent
sys.path[:0] = [] if str(ND) in sys.path else [str(ND)]
import fd_chain_profile as P  # noqa: E402
import fd_cpl_addition as A  # noqa: E402
import fd_gencmp139 as W  # noqa: E402

TOL = 1e-12
V1 = json.loads(P.BASE.read_bytes())["modules"]["fd_cpl_addition"]["PINS"]
CONTROLS = ["A", "L", "B0", "B1", "B2", "B3"]


def need(ok: bool, why: str) -> None:
    if not ok:
        raise SystemExit(f"STOP v2_result: {why}")


def pinned(path: str, want: str) -> bytes:
    raw = Path(path).read_bytes()
    need(hashlib.sha256(raw).hexdigest() == want, f"{path} is not the pinned file")
    return raw


def arrays(raw: bytes) -> dict:
    with np.load(io.BytesIO(raw), allow_pickle=False) as z:
        return {k: z[k] for k in z.files}


def one_run(record: tuple, *files) -> None:
    """The driver's record of a cpl-block run that ended with 0. It can end otherwise with both files of the block written."""
    r = json.loads(pinned(*record))
    d = Path(record[0]).resolve().parent
    need((r["profile"], r["command"], r["rc"]) == ("v2", "cpl-block", 0), "the record isn't of a cpl-block run of profile v2 that ended with 0")
    need(all(Path(x).resolve().parent == d for x in (*files, Path(P.out_dir("cpl-block", r["argv"]) or "/none") / "x")),
         "the block, its readout and the record aren't from one run's directory")


def result(block: tuple, block_json: tuple, record: tuple, cresp: tuple) -> dict:
    one_run(record, block[0], block_json[0])
    b, rec, c = arrays(pinned(*block)), json.loads(pinned(*block_json)), arrays(pinned(*cresp))
    need(rec.get("schema") == "fd-cpl-block/1" and rec["controls_passed"] == CONTROLS and rec["cells"] == A.CELLS,
         "the block's readout isn't fd_cpl_addition.py's on the sixteen cells")
    need(rec["npz"]["sha256"] == block[1], "the readout is of another block")
    need(rec["inputs_sha256"]["cresp_npz"] == cresp[1], "the block was made with another C_resp")
    need(not set(rec["inputs_sha256"].values()) & set(V1.values()), "the block was made with a file of version 1")
    R = {"f": b["f"], "reported": b[A.REPORTED], "nopl": c["C_total_resp"]}
    need(all(v.dtype == np.float64 for v in R.values()) and np.array_equal(b["C_resp"], c["C_resp"]), "an array isn't what its file should hold")
    need(R["nopl"].shape == R["reported"].shape and
         float(np.abs(R["reported"] - R["nopl"] - b[A.BLOCK]).max()) <= TOL * float(np.abs(np.diag(R["reported"])).max()),
         "reported minus nopl is not the block's C_PL,5D")
    return R


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0], allow_abbrev=False)
    for k, name in (("--block", "NPZ"), ("--block-json", "JSON"), ("--run-record", "JSON"), ("--cresp", "NPZ")):
        ap.add_argument(k, nargs=2, required=True, metavar=(name, "SHA256"))
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    need(not os.path.lexists(a.out), f"{a.out} exists already")
    raw = A.npz_bytes(result(tuple(a.block), tuple(a.block_json), tuple(a.run_record), tuple(a.cresp)))
    h = hashlib.sha256(raw).hexdigest()
    with tempfile.TemporaryDirectory(dir=a.out.parent) as t:
        p = Path(t) / "R.npz"
        p.write_bytes(raw)
        W.v2_result(p, h)                                   # its reader's own checks: finite, symmetric, positive definite, C_PL,5D not negative
        os.link(p, a.out)                                   # the whole file or none, and never over another
    print(f"PASS v2_result: wrote {a.out} {h}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
