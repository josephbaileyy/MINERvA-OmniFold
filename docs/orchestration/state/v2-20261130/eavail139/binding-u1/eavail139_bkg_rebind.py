#!/usr/bin/env python3
"""EAVAIL139 binding U1: re-pair a background dump to a patched (139.57) npz, arrays byte-identical.

Every s5p_numerics.py pin refuses a background dump whose meta.npz_sha256 is not the npz it is given
(s5p_numerics.py@abdc88c5:166-168; @4e4b4f56, @2c960659 and M:168-170). The 139.57 patch replaces a dump npz while
its background dump is unchanged, so the pairing is stale while the background itself is not:
- the background arrays are reco-level only: s5p_input_dumps.py lateral (@c1cba7bf:157, 166, 181) fills bkg_reco,
  bkg_w and bkg_nd from unfold_nd_omnifold_unbinned.collect_bkg_nd on the mc_background tree, whose E_avail axis is
  the RECO branch sim_background_eavail (EXTRA_AXES, unfold_nd_omnifold_unbinned.py@c1cba7bf:98-101);
  collect_bkg_nd takes no pion-mass argument (unfold_nd_omnifold_unbinned.py@M:563-565), and the EAVAIL139
  re-expression applies to the truth branch MC_eavail only (unfold_nd_omnifold_unbinned.py@M:268-292, the check at
  279, the assignment at 288);
- the patch leaves every reco-level column equal: binding 1 run2's C-NULL pass includes MCreco
  (binding1/receipts/fetch-run2-20261203/READOUT.txt:21), and every patch step's receipt carries its own C-NULL list.

Usage: eavail139_bkg_rebind.py --bkg ORIG --bkg-sha256 S1 --patched NPZ --patched-sha256 S2 --source-sha256 S0 --out NEW
       (S0: the PINNED sha of the original dump the patch was made from; read u1-r2: provenance is never self-asserted)

Refusals (exit 2), each before any write: either input is not a regular one-link file at its pinned sha (each read
once through an O_NOFOLLOW fd, the bytes hashed and parsed from that one read); the patched npz carries no
eavail139_source_sha256, or that record is not one 64-hex string equal to --source-sha256 (the pinned original);
its MCreco has no row/column shape the background's bkg_reco columns can match; the background dump's array keys are not EXACTLY
bkg_reco, bkg_w, bkg_nd and meta (no truth-level array can ride along); its meta is not a JSON object whose
npz_sha256 is the patched npz's eavail139_source_sha256 (the background was paired with the very dump that was
patched); OUT exists. The output holds the three arrays unchanged (re-read and compared, dtype, shape and bytes) and
the meta with npz_sha256 set to the patched sha, plus eavail139_rebound_from (the original's sha) and
eavail139_rebind_code_sha256. Written as OUT.eavail139-partial and published by link (exclusive: an OUT made by
another writer meanwhile is never replaced); stdout: one JSON object.
"""
import argparse
import hashlib
import io
import json
import os
import stat
import sys

import numpy as np

KEYS = ("bkg_reco", "bkg_w", "bkg_nd", "meta")
ARRAYS = ("bkg_reco", "bkg_w", "bkg_nd")


class Refused(Exception):
    pass


def read_pinned(path, want):
    """one O_NOFOLLOW read of a regular one-link file; its sha must be the pin"""
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)    # read u1-r2: a FIFO never blocks the open
    except OSError as e:
        raise Refused(f"{path}: {e}") from None
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1:
            raise Refused(f"{path} is not a regular file with one link")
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
    if got != want:
        raise Refused(f"{path} is {got}, not its pinned {want}")
    return data


def rebind(a):
    if os.path.lexists(a.out) or os.path.lexists(a.out + ".eavail139-partial"):
        raise Refused(f"{a.out} (or its partial) exists")
    bdata, pdata = read_pinned(a.bkg, a.bkg_sha256), read_pinned(a.patched, a.patched_sha256)
    with np.load(io.BytesIO(pdata), allow_pickle=False) as pz:
        if "eavail139_source_sha256" not in pz.files or "MCreco" not in pz.files:
            raise Refused(f"{a.patched} records no eavail139_source_sha256 or MCreco: it was not made by the patch tool")
        try:                                          # read u1-r3: a malformed array refuses, never a traceback
            src = np.asarray(pz["eavail139_source_sha256"])
            reco_cols = np.asarray(pz["MCreco"]).shape
        except ValueError as e:
            raise Refused(f"{a.patched}: {e}") from None
    if src.shape != () or src.dtype.kind != "U":
        raise Refused(f"{a.patched}'s eavail139_source_sha256 is not one string")
    source = str(src.item())
    if len(source) != 64 or any(c not in "0123456789abcdef" for c in source) or source != a.source_sha256:
        raise Refused(f"{a.patched} names its source {source!r}, not the pinned original {a.source_sha256}")
    with np.load(io.BytesIO(bdata), allow_pickle=False) as bz:
        if sorted(bz.files) != sorted(KEYS):
            raise Refused(f"{a.bkg} holds arrays {sorted(bz.files)}, not exactly {sorted(KEYS)}")
        try:
            arrays = {k: np.asarray(bz[k]) for k in ARRAYS}
            meta_raw = np.asarray(bz["meta"])
        except ValueError as e:
            raise Refused(f"{a.bkg}: {e}") from None
    if len(reco_cols) != 2 or arrays["bkg_reco"].ndim != 2 or arrays["bkg_reco"].shape[1] != reco_cols[1]:
        raise Refused(f"{a.bkg}'s bkg_reco columns {arrays['bkg_reco'].shape} are not the patched npz's reco columns "
                      f"{reco_cols}")
    # read u1-r3: the producer builds one bkg_nd axis per coordinate column (s5p_input_dumps@c1cba7bf:166) and one
    # weight per row
    if arrays["bkg_nd"].ndim != arrays["bkg_reco"].shape[1] or arrays["bkg_w"].shape != (arrays["bkg_reco"].shape[0],):
        raise Refused(f"{a.bkg}'s bkg_nd {arrays['bkg_nd'].shape} / bkg_w {arrays['bkg_w'].shape} do not fit bkg_reco "
                      f"{arrays['bkg_reco'].shape}")
    if meta_raw.shape != () or meta_raw.dtype.kind not in "U":
        raise Refused(f"{a.bkg}'s meta is not one string")
    try:
        meta = json.loads(str(meta_raw.item()))
    except ValueError:
        raise Refused(f"{a.bkg}'s meta is not JSON") from None
    if not isinstance(meta, dict) or meta.get("npz_sha256") != source:
        raise Refused(f"{a.bkg} was paired with {meta.get('npz_sha256') if isinstance(meta, dict) else meta!r}, not "
                      f"the patched npz's source {source}")
    new_meta = dict(meta, npz_sha256=a.patched_sha256, eavail139_rebound_from=a.bkg_sha256,
                    eavail139_rebind_code_sha256=hashlib.sha256(open(os.path.abspath(__file__), "rb").read()).hexdigest())
    part = a.out + ".eavail139-partial"
    fd = os.open(part, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o644)
    with os.fdopen(fd, "wb") as f:
        np.savez_compressed(f, **arrays, meta=json.dumps(new_meta))
    with np.load(part, allow_pickle=False) as nz:                        # the arrays are the original's, bit for bit
        if sorted(nz.files) != sorted(KEYS) or any(
                nz[k].dtype != arrays[k].dtype or nz[k].shape != arrays[k].shape or nz[k].tobytes() != arrays[k].tobytes()
                for k in ARRAYS):
            os.unlink(part)
            raise Refused("the written arrays are not the original's")
    try:
        os.link(part, a.out)                          # read u1-r2: exclusive publication
    except OSError as e:
        os.unlink(part)
        raise Refused(f"cannot publish {a.out}: {e}") from None
    os.unlink(part)
    out_sha = hashlib.sha256(open(a.out, "rb").read()).hexdigest()
    return {"mode": "bkg-rebind", "bkg": a.bkg, "bkg_sha256": a.bkg_sha256, "patched": a.patched,
            "patched_sha256": a.patched_sha256, "source_sha256": source, "out": a.out, "out_sha256": out_sha,
            "arrays_byte_identical": list(ARRAYS)}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    for k in ("--bkg", "--bkg-sha256", "--patched", "--patched-sha256", "--source-sha256", "--out"):
        ap.add_argument(k, required=True)
    a = ap.parse_args(argv)
    try:
        body = rebind(a)
    except Refused as e:
        print(f"REFUSED: {e}", file=sys.stderr)
        return 2
    print(json.dumps(body, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
