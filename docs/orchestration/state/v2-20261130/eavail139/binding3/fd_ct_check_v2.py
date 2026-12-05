#!/usr/bin/env python3
"""EAVAIL139 binding 3, 2f: job A's `check` for PATCHED 5B periods. GLUE ONLY (the director, 2026-12-04): every check
fd_ct_period_inputs.py's run_check makes is made here by that module's OWN functions (fdc.require, fdc.compare,
fdc.sha256, fdc.merged_data_pot, fdc.flux_data_pot, fdc.write_json, fdc.fresh), on the inputs it historically read; the
two links the patch breaks are re-bound through the patch tool's committed, fetched receipt. fd_ct_period_inputs.py
is not modified.

The two links the patch breaks (run_check):
  :257       the bkg dump's meta names the ORIGINAL lateral npz's sha (the patch changes the npz's bytes);
  :275-285   ALL only: the period's lat npz must be MP-1 lat_zero's bytes (the patch changes both).
Every period, ALL included, is patched against its OWN merge (the director, 2026-12-04: the 5B ALL merge d44966d2...
and MP-1's zero merge 7f9b3f8a... are different bytes, so MP-1 zero's patch is not ALL's).

  R1  each cited patch receipt is read ONCE; its bytes' sha256 must equal the pin the sha-pinned 2f config carries
      (copied by the config builder from the committed fetch's SHA256SUMS); the parsed JSON is those bytes. Receipt and
      patched paths are DERIVED from the period (b5/out/b5_<X>_v2.npz[.eavail139.json]; mp1/out/mp1_zero_v2.npz...),
      never chosen freely.
  R2  each receipt is the patch tool's npz record (eavail139_patch.py patch_npz): mode "npz", c_null EXACTLY the
      tool's seven-name list, source / source_sha256 = the original lat npz and its inventory pin, omnifile = its own
      merge, which is at its inventory pin now, with exactly one C-NULL "pass" attempt, the last, on that merge and
      omnifile_bytes = the merge's size; out = the derived patched path and out_sha256 = its sha256 now.
  R3  run_check :254-258 on the unchanged bkg: fdc.require at its inventory pin; meta and bkg_reco read as :255-256;
      meta's (npz_sha256, omnifile) = (the patch's source_sha256, the merge) -- :257 re-bound through the source.
  R4  run_check :251-253 on the originals: fdc.require of nn_<X> and lat_<X> at their pins, then
      fdc.compare(nn_<X>, lat_<X>, NPZ_KEYS) all true. The patched npz holds every source key plus only the tool's
      two provenance keys.
  R5  ALL only, run_check :280-285 on two INDEPENDENT patches: MP-1 zero's receipt through R1/R2 (source_sha256 =
      fdc.MP1_ZERO["lat_npz"], its own merge), fdc.require(MP-1 lat_zero_bkg, fdc.MP1_ZERO["lat_bkg"]), and
      fdc.compare(patched ALL, patched MP-1 zero, NPZ_KEYS) and fdc.compare(lat_ALL_bkg, lat_zero_bkg, BKG_KEYS).
      Any difference REFUSES and is a reported result (the director): the keys that differ and the rows that differ,
      as path-free counts, go to stdout and to <out>.all-vs-mp1-zero.json.
  R6  run_check :244-248 and :259-266: the merge's receipt triple, the period flux at fdc.FLUX, data POT within
      fdc.POT_REL (non-finite values and a zero merge POT refuse), the flux spread recorded; then
      s5p_mc_truth_pred.py on the patched npz with --expect-npz-sha256.
Then a receipt in run_unfold's schema (fd-ct-5b-inputs/1): lat_npz = the patched file, lat_bkg = the unchanged bkg,
so `fd_ct_period_inputs.py unfold` runs unmodified.

Exit 0 checked; 2 usage or aliased paths; fd_ct_period_inputs' own codes for its refusals (3 exists, 4 a pin); 5 a
check refused (any unreadable input included); 6 the truth step.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import stat
import subprocess
import sys
import time
import zipfile
from pathlib import Path

import numpy as np

C_NULL = ["MCgen", "MCreco", "pass_reco", "pass_truth", "w_truth", "w_reco", "denom_nd"]   # eavail139_patch.py:1033
PATCH_KEYS = {"eavail_pion_mass_mev", "eavail139_source_sha256"}                          # the tool's added keys
PERIODS_5B = ("PA", "PB", "PC", "ALL")
# a read row's identity. Not st_dev: it is a per-client mount number, and P and 2f run on different compute nodes
# (codex r3); Lustre's inode numbers (FID-derived), sizes and times are the same from every client.
IDENT = ("ino", "size", "mtime_ns", "ctime_ns")
MP1_ZERO_FILES = {"source": "lat_zero.npz", "bkg": "lat_zero_bkg.npz",
                  "merged": "runEventLoopOmniFold_5D_MEFHC_zero.root", "patched": ("mp1", "mp1_zero_v2.npz")}
ALL_ONLY = ("mp1_zero_patched", "mp1_zero_receipt_sha256", "mp1_zero_source", "mp1_zero_merged",
            "mp1_zero_merged_sha256", "mp1_lat_bkg")


class Refuse(Exception):
    def __init__(self, code, msg):
        super().__init__(msg)
        self.code = code


def receipt_of(patched: Path) -> Path:
    return patched.with_name(patched.name + ".eavail139.json")


def expect_names(period: str, a) -> None:
    """The paths each role must have, derived from the period (usage refusals, before any read)."""
    want = [(a.patched, ("b5", f"b5_{period}_v2.npz")), (a.nn_npz, f"nn_{period}.npz"), (a.source, f"lat_{period}.npz"),
            (a.lat_bkg, f"lat_{period}_bkg.npz"), (a.merged, f"runEventLoopOmniFold_5D_{period}_zero.root")]
    if period == "ALL":
        want += [(a.mp1_zero_patched, MP1_ZERO_FILES["patched"]), (a.mp1_zero_source, MP1_ZERO_FILES["source"]),
                 (a.mp1_lat_bkg, MP1_ZERO_FILES["bkg"]), (a.mp1_zero_merged, MP1_ZERO_FILES["merged"])]
    for p, w in want:
        if isinstance(w, tuple):
            fam, name = w
            if p.name != name or p.parent.name != "out" or p.parent.parent.name != fam:
                raise Refuse(2, f"{p} is not .../{fam}/out/{name}")
        elif p.name != w:
            raise Refuse(2, f"{p} is not .../{w}")


def outputs(a) -> list:
    d = a.out.with_name(a.out.name + ".all-vs-mp1-zero.json")
    return [a.out, a.truth_out, a.out.with_name(a.out.name + ".partial"), d, d.with_name(d.name + ".partial")]


def inputs(a) -> list:
    ins = [a.merged, a.merged.with_name(a.merged.name + ".json"), a.flux, a.nn_npz, a.source, a.lat_bkg, a.patched,
           receipt_of(a.patched)]                                           # codex r4: the merge's receipt as well
    if a.period == "ALL":
        ins += [a.mp1_zero_patched, receipt_of(a.mp1_zero_patched), a.mp1_zero_source, a.mp1_zero_merged, a.mp1_lat_bkg]
    return ins


def no_links(a) -> None:
    """codex r3: every input path is a regular file reached through no symlink (each component lstat'ed), so a path
    names one file for every later read."""
    for p in inputs(a):
        p = Path(os.path.abspath(p))                                # codex r4: a relative path, checked where it is
        q = Path(p.anchor)
        for part in p.parts[1:]:
            q = q / part
            if stat.S_ISLNK(os.lstat(q).st_mode):
                raise Refuse(5, f"{p} is or passes through a symlink ({q})")
        if not stat.S_ISREG(os.lstat(p).st_mode):
            raise Refuse(5, f"{p} is not a regular file")


def no_aliases(a) -> None:
    """Outputs distinct from each other and from every input, by resolved path; no stale temporary destination."""
    outs = outputs(a)
    ins = inputs(a)
    r_out = [os.path.realpath(p) for p in outs]
    r_in = {os.path.realpath(p) for p in ins}
    if len(set(r_out)) != len(r_out) or r_in.intersection(r_out):
        raise Refuse(2, "an output path aliases another output or an input")
    for p in outs:                                     # a dangling symlink passes exists(); lexists() sees it
        if os.path.lexists(p):
            raise Refuse(3, f"refusing to overwrite {p.name} (it exists, possibly as a link)")


def pinned_receipt(path: Path, want: str) -> dict:
    """R1: one read; the hash and the parse are of the same bytes."""
    data = path.read_bytes()
    got = hashlib.sha256(data).hexdigest()
    if got != want:
        raise Refuse(5, f"R1: {path.name} is {got}, not the fetched {want}")
    rec = json.loads(data)
    if not isinstance(rec, dict):
        raise Refuse(5, f"R1: {path.name} is not a JSON object")
    return rec


def check_patch_receipt(fdc, rec: dict, *, source: Path, source_sha: str, merged: Path, merged_sha: str,
                        patched: Path, held: dict) -> str:
    """R2. Returns the patched file's sha256 now; records the merge's identity in `held` for the end-of-check test."""
    if rec.get("mode") != "npz" or rec.get("c_null") != C_NULL:
        raise Refuse(5, f"R2: {patched.name}'s receipt is not the patch tool's npz record with its C-NULL list")
    if rec.get("source") != str(source) or rec.get("source_sha256") != source_sha:
        raise Refuse(5, f"R2: {patched.name}'s source is not {source.name} at {source_sha}")
    if rec.get("omnifile") != str(merged):
        raise Refuse(5, f"R2: {patched.name}'s omnifile is not its merge {merged.name}")
    now = hash_merge(merged, merged_sha)
    att = rec.get("attempts")
    passes = [x for x in att if isinstance(x, dict) and x.get("c_null") == "pass"] if isinstance(att, list) else []
    if len(passes) != 1 or att[-1] != {"omnifile": str(merged), "c_null": "pass"}:
        raise Refuse(5, f"R2: {patched.name}'s receipt has no single, final C-NULL pass on {merged.name}")
    if rec.get("omnifile_bytes") != now["size"]:                # codex r4: the size of the hashed fd, not a path lookup
        raise Refuse(5, f"R2: {patched.name}'s omnifile_bytes is not {merged.name}'s size")
    if not read_of(rec, merged, now):
        raise Refuse(5, f"R2: {patched.name}'s receipt has no read of {merged.name} at its identity now")
    held[merged] = now
    psha = fdc.sha256(patched)
    if rec.get("out") != str(patched) or rec.get("out_sha256") != psha:
        raise Refuse(5, f"R2: {patched.name}'s receipt does not name it as it is now ({psha})")
    return psha


def ident_of(st) -> dict:
    return {k: getattr(st, "st_" + k) for k in IDENT}          # one list of fields, for the fd, the READS rows and lstat


def hash_merge(merged: Path, want: str) -> dict:
    """codex r3: the merge is opened ONCE (O_NOFOLLOW); its identity is that fd's fstat and its sha256 is read through
    the same fd, so the bytes hashed and the identity compared are one file. Returns the identity."""
    fd = os.open(merged, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        st = os.fstat(fd)
        h = hashlib.sha256()
        for b in iter(lambda: os.read(fd, 1 << 24), b""):
            h.update(b)
    finally:
        os.close(fd)
    if h.hexdigest() != want:
        raise Refuse(4, f"R2: {merged.name}: sha256 {h.hexdigest()} != {want}")
    return ident_of(st)


def read_of(rec: dict, merged: Path, now: dict) -> bool:
    """P's read of the merge (the tool's READS rows) was of THIS inode, unchanged since: ino, size, mtime, ctime
    before = after = now (a replaced or restored file has another inode or ctime)."""
    rows = [r for r in rec.get("reads") or [] if isinstance(r, dict) and r.get("path") == str(merged)]
    return bool(rows) and all(isinstance(r.get("before"), dict) and isinstance(r.get("after"), dict)
                              and all(r["before"].get(k) == r["after"].get(k) == now[k] for k in IDENT) for r in rows)


def check_bkg(fdc, bkg: Path, bkg_sha: str, source_sha: str, merged: Path) -> str:
    """R3 (run_check :254-258), :257 re-bound through the patch's source."""
    fdc.require(bkg, bkg_sha, f"R3: {bkg.name}")
    with np.load(bkg, allow_pickle=False) as b:
        bmeta = json.loads(str(b["meta"]))
        dtype = str(b["bkg_reco"].dtype)
    if not isinstance(bmeta, dict) or (bmeta.get("npz_sha256"), bmeta.get("omnifile")) != (source_sha, str(merged)):
        raise Refuse(5, "R3: the bkg dump does not name the patch's source npz and this merge")
    return dtype


def key_sets(patched: Path, source: Path, keys) -> None:
    with np.load(patched, allow_pickle=True) as p, np.load(source, allow_pickle=True) as s:
        pk, sk = set(p.files), set(s.files)
    if not set(keys) <= sk or pk != sk | PATCH_KEYS:
        raise Refuse(5, f"R4: {patched.name}'s keys are not {source.name}'s plus {sorted(PATCH_KEYS)}")


def differing_rows(p: Path, q: Path, keys) -> dict:
    """Path-free counts for a reported ALL-vs-MP-1-zero difference: per differing key, the rows that differ."""
    out = {}
    with np.load(p, allow_pickle=True) as x, np.load(q, allow_pickle=True) as y:
        only = {"ALL": sorted(set(x.files) - set(y.files)), "MP-1 zero": sorted(set(y.files) - set(x.files))}
        if only["ALL"] or only["MP-1 zero"]:
            out["_keys_only_in"] = only
        for k in keys:
            if k not in x.files or k not in y.files:
                out[k] = {"missing_in": [n for n, z in (("ALL", x), ("MP-1 zero", y)) if k not in z.files]}
                continue
            u, v = np.asarray(x[k]), np.asarray(y[k])
            if u.shape != v.shape or u.dtype != v.dtype:
                out[k] = {"shape": [list(u.shape), list(v.shape)], "dtype": [str(u.dtype), str(v.dtype)]}
                continue
            if u.dtype.kind == "f":
                ne = ~((u == v) | (np.isnan(u) & np.isnan(v)))
            else:
                ne = u != v
            ne = np.asarray(ne)
            if ne.size == 0:                                   # Grok r2: an empty array differs in no row
                rows = 0
            elif ne.ndim == 0:
                rows = int(bool(ne))
            else:
                rows = int(np.count_nonzero(ne.reshape(ne.shape[0], -1).any(axis=1)))
            if rows:
                out[k] = {"rows_differing": rows, "rows": int(u.shape[0]) if u.ndim else 1}
    return out


def finite(x: float, what: str) -> float:
    if not math.isfinite(x):
        raise Refuse(5, f"R6: {what} is not finite ({x})")
    return x


def parse(argv):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--nd-dir", type=Path, required=True, help="the deploy's nd-unfolding (fd_ct_period_inputs)")
    ap.add_argument("--period", choices=PERIODS_5B, required=True)
    for k in ("merged", "flux", "nn-npz", "source", "lat-bkg", "patched", "truth-out", "out"):
        ap.add_argument(f"--{k}", type=Path, required=True)
    for k in ("merged-sha256", "nn-sha256", "source-sha256", "lat-bkg-sha256", "patch-receipt-sha256"):
        ap.add_argument(f"--{k}", required=True)
    for k in ("mp1-zero-patched", "mp1-zero-source", "mp1-zero-merged", "mp1-lat-bkg"):
        ap.add_argument(f"--{k}", type=Path, default=None)
    for k in ("mp1-zero-receipt-sha256", "mp1-zero-merged-sha256"):
        ap.add_argument(f"--{k}", default=None)
    a = ap.parse_args(argv)
    given = [getattr(a, k) is not None for k in ALL_ONLY]
    if (a.period == "ALL") != all(given) or (a.period != "ALL" and any(given)):
        raise Refuse(2, "the --mp1-* arguments are required for, and only for, ALL")
    return a


def run(a) -> int:
    expect_names(a.period, a)
    no_aliases(a)
    try:
        sys.path.insert(0, str(a.nd_dir))
        import fd_ct_period_inputs as fdc                               # its own, unmodified code
    except ImportError as e:
        raise Refuse(2, f"cannot import fd_ct_period_inputs from {a.nd_dir}: {e}")
    try:
        return checked(fdc, a)
    except fdc.Refuse as e:                                             # its own refusals keep their codes
        raise Refuse(e.code, str(e))
    except (OSError, ValueError, KeyError, TypeError, ArithmeticError, ImportError, zipfile.BadZipFile) as e:
        raise Refuse(5, f"{type(e).__name__}: {e}")


def checked(fdc, a) -> int:
    for d in (a.out.parent, a.truth_out.parent):
        d.mkdir(parents=True, exist_ok=True)
    diff_path = a.out.with_name(a.out.name + ".all-vs-mp1-zero.json")
    fdc.fresh(*outputs(a))
    if a.period not in fdc.PERIODS:
        raise Refuse(2, f"fd_ct_period_inputs has no period {a.period}")
    t0 = time.time()
    no_links(a)                                                         # codex r3: no input is or passes a link
    held = {}
    rec = pinned_receipt(receipt_of(a.patched), a.patch_receipt_sha256)                              # R1
    psha = check_patch_receipt(fdc, rec, source=a.source, source_sha=a.source_sha256, merged=a.merged,
                               merged_sha=a.merged_sha256, patched=a.patched, held=held)            # R2
    bkg_dtype = check_bkg(fdc, a.lat_bkg, a.lat_bkg_sha256, a.source_sha256, a.merged)              # R3
    nn_sha = fdc.require(a.nn_npz, a.nn_sha256, f"R4: {a.nn_npz.name}")                              # R4
    lat_sha = fdc.require(a.source, a.source_sha256, f"R4: {a.source.name}")
    nn_vs_lat = fdc.compare(a.nn_npz, a.source, fdc.NPZ_KEYS)
    if not all(nn_vs_lat.values()):
        raise Refuse(5, f"R4: the lateral npz is not the nn_dump npz: {sorted(k for k, v in nn_vs_lat.items() if not v)}")
    key_sets(a.patched, a.source, fdc.NPZ_KEYS)
    out = {"schema": "fd-ct-5b-inputs/1", "period": a.period, "playlists": list(fdc.PERIODS[a.period])}
    all_rec, zsha = None, None
    if a.period == "ALL":                                                                            # R5
        if a.source_sha256 != fdc.MP1_ZERO["lat_npz"]:
            raise Refuse(5, "R5: lat_ALL is not MP-1 lat_zero's bytes (the premise of :280)")
        fdc.require(a.mp1_zero_source, fdc.MP1_ZERO["lat_npz"], "R5: MP-1 lat_zero.npz")          # :280 itself
        zrec = pinned_receipt(receipt_of(a.mp1_zero_patched), a.mp1_zero_receipt_sha256)
        zsha = check_patch_receipt(fdc, zrec, source=a.mp1_zero_source, source_sha=fdc.MP1_ZERO["lat_npz"],
                                   merged=a.mp1_zero_merged, merged_sha=a.mp1_zero_merged_sha256,
                                   patched=a.mp1_zero_patched, held=held)
        fdc.require(a.mp1_lat_bkg, fdc.MP1_ZERO["lat_bkg"], "R5: MP-1 lat_zero_bkg.npz")
        c_npz = fdc.compare(a.patched, a.mp1_zero_patched, fdc.NPZ_KEYS)
        c_bkg = fdc.compare(a.lat_bkg, a.mp1_lat_bkg, fdc.BKG_KEYS)
        all_rec = {"lat_npz": c_npz, "lat_bkg": c_bkg, "lat_npz_bytes_equal": psha == zsha,
                   "mp1_zero_patch_receipt": [str(receipt_of(a.mp1_zero_patched)), a.mp1_zero_receipt_sha256],
                   "mp1_sha256": {"lat_npz_source": fdc.MP1_ZERO["lat_npz"], "lat_bkg": fdc.MP1_ZERO["lat_bkg"],
                                  "patched": zsha}}
        if not (all(c_npz.values()) and all(c_bkg.values())):
            diff = {"result": "ALL-VS-MP1-ZERO-DIFFERS", "npz": differing_rows(a.patched, a.mp1_zero_patched, fdc.NPZ_KEYS),
                    "bkg": differing_rows(a.lat_bkg, a.mp1_lat_bkg, fdc.BKG_KEYS),
                    "npz_key_sets_equal": c_npz["_key_sets_equal"], "bkg_key_sets_equal": c_bkg["_key_sets_equal"]}
            fdc.write_json(diff_path, diff)                # its .partial was refused if present (outputs())
            print(json.dumps(diff), flush=True)
            raise Refuse(5, "R5: patched ALL differs from patched MP-1 zero (a reported result; counts in "
                            f"{diff_path.name})")
    mr = json.loads(a.merged.with_name(a.merged.name + ".json").read_text())                         # R6
    merged_sha = fdc.sha256(a.merged)
    if not isinstance(mr, dict) or (mr.get("period"), mr.get("out"), mr.get("out_sha256")) != (a.period, str(a.merged), merged_sha):
        raise Refuse(5, "R6: the merge is not the one its receipt names")
    flux_sha = fdc.require(a.flux, fdc.FLUX[a.period], f"{a.period} flux file")
    with np.load(a.source, allow_pickle=True) as z, np.load(a.patched, allow_pickle=True) as zp:    # :259-260
        npz_pot = finite(float(z["data_pot"]), "the npz data POT")
        flux = np.asarray(z["flux"], float)
        if not (fdc.same_array(z["data_pot"], zp["data_pot"]) and fdc.same_array(z["flux"], zp["flux"])):
            raise Refuse(5, "R6: the patched npz's data_pot or flux is not the original's")
    spread = float(np.max(np.abs(flux / flux.mean() - 1.0)))
    m_pot = finite(float(fdc.merged_data_pot(a.merged)), "the merge's data POT")
    f_pot = finite(float(fdc.flux_data_pot(a.flux)), "the flux file's data POT")
    if m_pot == 0:
        raise Refuse(5, "R6: the merge's data POT is zero")
    pot = {"npz_over_merge_minus_1": npz_pot / m_pot - 1.0, "flux_weighting_over_merge_minus_1": f_pot / m_pot - 1.0}
    if not all(abs(v) <= fdc.POT_REL for v in pot.values()):
        raise Refuse(5, f"R6: data POT: {pot}")
    rc = subprocess.run([sys.executable, str(a.nd_dir / "s5p_mc_truth_pred.py"), "--npz", str(a.patched),
                         "--expect-npz-sha256", psha, "--out", str(a.truth_out)]).returncode
    if rc != 0 or not a.truth_out.is_file():
        raise Refuse(6, f"R6: s5p_mc_truth_pred.py exited {rc}")
    out.update({"eavail139": {"patch_receipt": [str(receipt_of(a.patched)), a.patch_receipt_sha256],
                              "source": [str(a.source), lat_sha], "c_null": rec["c_null"],
                              "attempts": rec["attempts"], "mp1_zero_patch_sha256": zsha},
                "files": {"merged": [str(a.merged), merged_sha], "flux": [str(a.flux), flux_sha],
                          "nn_npz": [str(a.nn_npz), nn_sha], "lat_npz": [str(a.patched), psha],
                          "lat_bkg": [str(a.lat_bkg), a.lat_bkg_sha256],
                          "truth": [str(a.truth_out), fdc.sha256(a.truth_out)]},
                "nn_npz_equals_lat_npz": nn_vs_lat, "nn_npz_bytes_equal_lat_npz": nn_sha == lat_sha,
                "bkg_reco_dtype": bkg_dtype, "data_pot_checks": pot, "pot_rel_tolerance": fdc.POT_REL,
                "flux_rel_spread_over_pt": spread, "flux_constant_over_pt": bool(spread <= fdc.FLUX_FLAT),
                "data_pot": npz_pot,
                "code_sha256": {"fd_ct_check_v2.py": fdc.sha256(Path(os.path.abspath(__file__))), **fdc.code_sha()},
                "seconds": round(time.time() - t0, 1)})
    if all_rec is not None:
        out["all_vs_mp1_zero"] = all_rec
    for m, ident in held.items():                       # codex r3: each merge is still the inode R2 hashed
        if ident_of(os.lstat(m)) != ident:
            raise Refuse(5, f"{m.name} changed during the check")
    fdc.write_json(a.out, out)
    print(json.dumps({"checked": a.period, "receipt": str(a.out)}), flush=True)
    return 0


def main(argv=None) -> int:
    try:
        return run(parse(argv))
    except Refuse as e:
        print(json.dumps({"refused": str(e), "code": e.code}), flush=True)
        return e.code


if __name__ == "__main__":
    sys.exit(main())
