#!/usr/bin/env python3
"""EAVAIL139 Part 1: the read-only input inventory (the binding's precondition; declaration sec. 3).

It runs on a NERSC node from stdin (`python3 -I -`) under `env -i`, `nice` and `ionice`. It writes NOTHING on NERSC:
one JSON object per line goes to stdout. The path list is embedded below, so this file's sha256 binds both the code and
the list.

The rule, applied in code to every path and to each entry of a listed directory (one level deep):
- Under `NEVER`: refused before anything touches it. No entry may name it, contain it, or lie under it.
- Under `PROTECTED` (cov2d's protected inputs): lstat only, never opened. A protected directory is opened
  O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_NOATIME, read with readdir, and each entry is lstat'ed. cov2d agreed this.
- Under `NO_HASH` (the 170 GB omnifiles, and the CFS laterals that #1561 verified on 11-30): lstat only.
- Otherwise, a regular file of at most `HASH_MAX` bytes: opened O_RDONLY | O_NOATIME | O_NOFOLLOW (refusing if
  O_NOATIME is unavailable), fstat before and after, sha256 streamed. It must stay regular, with (dev, inode, size,
  mtime_ns) unchanged across the read. A recorded sha256, if the entry has one, is compared.
- Anything else (larger, not regular, a link): lstat only, with the reason recorded.

Exit codes: 0 when every entry was read; 3 on a refusal before any read; 4 when some entry failed (missing,
unreadable, or a sha mismatch). A failure is recorded and the run moves on, because the inventory's purpose is to
find what is missing.

MEASURES: which inputs exist, their sizes, mtimes and digests. CANNOT AUTHORIZE: any write, patch, run or binding.
"""
import hashlib
import json
import os
import stat as st
import sys
import time

SCHEMA = "eavail139-inventory/1"
NEVER = (  # cov2d's protected NuE constraint file (S1's input list names it; EAVAIL139 never needs it)
    "/pscratch/sd/j/josephrb/MINERvA-OmniFold/MINERvA101/opt/etc/MParamFiles/data/FluxConstraints",
)
PROTECTED = (  # cov2d 2026-11-30/12-01: lstat only, never opened
    "/pscratch/sd/j/josephrb/MINERvA-OmniFold/nd-unfolding/of_inputs_5d.npz",
    "/pscratch/sd/j/josephrb/MINERvA-OmniFold/nd-unfolding/bank_sweep_5d_bkgaware",
    "/pscratch/sd/j/josephrb/s5c-20260924/runs/p2/bkg_dump.npz",
    # cov2d's check of 2026-12-01 against the 36 protected paths and 131 atime files at a11e0da4:
    "/pscratch/sd/j/josephrb/s5p-20260926/bank_detector",             # an exact protected entry; 49 atime files
    "/pscratch/sd/j/josephrb/fd-f1-20261027/f1b3/prep",               # an exact protected entry; 39 atime files
    "/pscratch/sd/j/josephrb/MINERvA-OmniFold/2d-unfolding/baseline_flux",  # a protected directory
)
NO_HASH = (  # hashed by the Part 2 job as it reads them (the director, 12-01), or verified by #1561
    "/pscratch/sd/j/josephrb/MINERvA-OmniFold/nd-unfolding/runEventLoopOmniFold_5D_MEFHC_universes_full.root",
    "/pscratch/sd/j/josephrb/MINERvA-OmniFold/nd-unfolding/runEventLoopOmniFold_5D_MEFHC_universes_full_bkgaware.root",
    "/global/cfs/cdirs/m3246/josephrb/2d-closeout-stageC-inputs-20261012/active_universe_5d_standard_merged",
)
HASH_MAX = 5 * 1024 ** 3
# PATHS_BEGIN (from committed records, each located by file:line; see PATHS.md)
ENTRIES = [
    {'path': '/pscratch/sd/j/josephrb/MINERvA-OmniFold/nd-unfolding/runEventLoopOmniFold_5D_MEFHC.root', 'step': 'A1', 'sha256': 'b6d2651cfdbc52790cc7ed6032f2062a3e0ea50c12d63725beba29098dd5175a'},
    {'path': '/pscratch/sd/j/josephrb/MINERvA-OmniFold/nd-unfolding/of_inputs_5d.npz', 'step': 'A1'},
    {'path': '/pscratch/sd/j/josephrb/MINERvA-OmniFold/nd-unfolding/runEventLoopOmniFold_5D_MEFHC_universes_full.root', 'step': 'A1'},
    {'path': '/pscratch/sd/j/josephrb/MINERvA-OmniFold/nd-unfolding/bank_sweep_5d_bkgaware', 'step': 'A2'},
    {'path': '/pscratch/sd/j/josephrb/MINERvA-OmniFold/nd-unfolding/runEventLoopOmniFold_5D_MEFHC_universes_full_bkgaware.root', 'step': 'A2,A3'},
    {'path': '/pscratch/sd/j/josephrb/s5p-20260926/bank_detector', 'step': 'A3'},
    {'path': '/pscratch/sd/j/josephrb/s5c-20260924/runs/p2/bkg_dump.npz', 'step': 'A3,A5-A7,A10,A12,O2,O5'},
    {'path': '/global/cfs/cdirs/m3246/josephrb/2d-closeout-stageC-inputs-20261012/active_universe_5d_standard_merged', 'step': 'A4'},
    {'path': '/pscratch/sd/j/josephrb/s5p-20260926/runs/s3/latunf', 'step': 'A4 (v1 lateral unfolds)'},
    {'path': '/pscratch/sd/j/josephrb/s5p-20260926/runs/s3/latdump', 'step': 'A4 (inventory/logs only)'},
    {'path': '/pscratch/sd/j/josephrb/measurement-paper/phase1/mp1/s1/lateral', 'step': 'A8,A14'},
    {'path': '/pscratch/sd/j/josephrb/measurement-paper/phase1/mp1/s1/merged', 'step': 'A8'},
    {'path': '/pscratch/sd/j/josephrb/measurement-paper/phase1/mp1/s1/evloop/zero', 'step': 'A11'},
    {'path': '/pscratch/sd/j/josephrb/fd-ct-5b-20261030/flux', 'step': 'A11'},
    {'path': '/pscratch/sd/j/josephrb/fd-ct-5b-20261030/merged', 'step': 'A11'},
    {'path': '/pscratch/sd/j/josephrb/fd-ct-5b-20261030/dumps', 'step': 'A11'},
    {'path': '/pscratch/sd/j/josephrb/fd-f1-20261027/f1b3/gst', 'step': 'A12'},
    {'path': '/pscratch/sd/j/josephrb/fd-f1-20261027/f1b3/gen5d', 'step': 'A12'},
    {'path': '/pscratch/sd/j/josephrb/fd-f1-20261027/f1b3/prep', 'step': 'A12'},
    {'path': '/pscratch/sd/j/josephrb/MINERvA-OmniFold/3d-unfolding/genie/genie_mefhc_cv_ALL.gst.root', 'step': 'A9'},
    {'path': '/pscratch/sd/j/josephrb/MINERvA-OmniFold/3d-unfolding/genie/genie_mefhc_mec_ALL.gst.root', 'step': 'A9'},
    {'path': '/pscratch/sd/j/josephrb/MINERvA-OmniFold/3d-unfolding/genie/xsec_graphs.root', 'step': 'A9'},
    {'path': '/pscratch/sd/j/josephrb/MINERvA-OmniFold/3d-unfolding/genie/flux_mefhc_numu.root', 'step': 'A9'},
    {'path': '/pscratch/sd/j/josephrb/MINERvA-OmniFold/3d-unfolding/genie/flux_mefhc_numu_nuwro.root', 'step': 'A9'},
    {'path': '/pscratch/sd/j/josephrb/s5p-20260926/gen5d/nuwro_flat5d', 'step': 'A9'},
    {'path': '/pscratch/sd/j/josephrb/MINERvA-OmniFold/3d-unfolding/genie/work_gibuu_arr', 'step': 'A9 (80 task dirs, listed not descended)'},
    {'path': '/pscratch/sd/j/josephrb/s5p-20260926/gen5d_fluxfix', 'step': 'A9,A10'},
    {'path': '/pscratch/sd/j/josephrb/s5p-20260926/gen5d_fluxfix/supp/genie_cv', 'step': 'A9'},
    {'path': '/pscratch/sd/j/josephrb/s5p-20260926/gen5d_fluxfix/supp/genie_mec', 'step': 'A9'},
    {'path': '/pscratch/sd/j/josephrb/s5p-20260926/gen5d_fluxfix/supp/nuwro', 'step': 'A9'},
    {'path': '/pscratch/sd/j/josephrb/s5p-20260926/gen5d/mnvtune_v1_xsec5d.npz', 'step': 'A9'},
    {'path': '/pscratch/sd/j/josephrb/MINERvA-OmniFold/3d-unfolding/genie/work_nuwro_p1', 'step': 'A9 (raw NuWro)'},
    {'path': '/pscratch/sd/j/josephrb/MINERvA-OmniFold/3d-unfolding/genie/work_nuwro_p2', 'step': 'A9 (raw NuWro)'},
    {'path': '/pscratch/sd/j/josephrb/MINERvA-OmniFold/3d-unfolding/genie/work_nuwro_p3', 'step': 'A9 (raw NuWro)'},
    {'path': '/pscratch/sd/j/josephrb/MINERvA-OmniFold/3d-unfolding/genie/work_nuwro_p4', 'step': 'A9 (raw NuWro)'},
    {'path': '/pscratch/sd/j/josephrb/MINERvA-OmniFold/3d-unfolding/genie/work_nuwro_p5', 'step': 'A9 (raw NuWro)'},
    {'path': '/pscratch/sd/j/josephrb/MINERvA-OmniFold/3d-unfolding/genie/work_nuwro_p6', 'step': 'A9 (raw NuWro)'},
    {'path': '/pscratch/sd/j/josephrb/MINERvA-OmniFold/3d-unfolding/genie/work_nuwro_p7', 'step': 'A9 (raw NuWro)'},
    {'path': '/pscratch/sd/j/josephrb/MINERvA-OmniFold/3d-unfolding/genie/work_nuwro_p8', 'step': 'A9 (raw NuWro)'},
    {'path': '/pscratch/sd/j/josephrb/MINERvA-OmniFold/3d-unfolding/runEventLoopOmniFold_MEFHC_3D.root', 'step': 'A13', 'sha256': '7db0c27c'},
    {'path': '/pscratch/sd/j/josephrb/MINERvA-OmniFold/nd-unfolding/runEventLoopOmniFold_4D_MEFHC.root', 'step': 'A13', 'sha256': '5a1a7b9d'},
    {'path': '/pscratch/sd/j/josephrb/MINERvA-OmniFold/2d-unfolding/baseline_flux/runEventLoopMC_MEFHC.root', 'step': 'A13', 'sha256': 'd40aea69'},
    {'path': '/pscratch/sd/j/josephrb/methods-paper/re1-20261022/out/3d', 'step': 'A13,A10'},
    {'path': '/pscratch/sd/j/josephrb/methods-paper/re1-20261022/out/4d', 'step': 'A13,A10'},
    {'path': '/pscratch/sd/j/josephrb/methods-paper/re1-20261022/out/5d', 'step': 'A10'},
    {'path': '/pscratch/sd/j/josephrb/pv-ladder-20261024/prep/ratios', 'step': 'A10'},
    {'path': '/pscratch/sd/j/josephrb/w2-recoil-20261006/w2b/lateral', 'step': 'A14'},
    {'path': '/pscratch/sd/j/josephrb/w2-recoil-20261006/w2b/merged', 'step': 'A14'},
    {'path': '/pscratch/sd/j/josephrb/s1-20261024/s1_assembly.npz', 'step': 'O2'},
    {'path': '/pscratch/sd/j/josephrb/2d-closeout-c04repair-20261012/build/minos_rescaled.npz', 'step': 'O2', 'sha256': '8912376ef2a6cfce8bed515cc945d9d5778cf5c838154a685435c3c7ce25416d'},
    {'path': '/pscratch/sd/j/josephrb/fd-f1-20261027/f1c', 'step': 'O2'},
    {'path': '/pscratch/sd/j/josephrb/s5p-20260926/runs/s2/num/data', 'step': 'O5'},
]
# PATHS_END


class Refuse(Exception):
    pass


def emit(obj):
    sys.stdout.write(json.dumps(obj, sort_keys=True) + "\n")
    sys.stdout.flush()


def statd(s):
    return {"dev": s.st_dev, "ino": s.st_ino, "mode": oct(s.st_mode), "size": s.st_size,
            "mtime_ns": s.st_mtime_ns, "type": ("file" if st.S_ISREG(s.st_mode) else "dir" if st.S_ISDIR(s.st_mode)
                                                else "link" if st.S_ISLNK(s.st_mode) else "other")}


def noatime():
    na = getattr(os, "O_NOATIME", None)
    if na is None:
        raise Refuse("O_NOATIME is not available on this platform")
    return na


def under(p, root):
    p, root = os.path.normpath(p), os.path.normpath(root)
    return p == root or p.startswith(root + "/")


def check_entries(entries):
    seen = set()
    for e in entries:
        p = e.get("path")
        if not (isinstance(p, str) and p.startswith("/") and os.path.normpath(p) == p):
            raise Refuse(f"entry path {p!r} is not absolute and normal")
        if p in seen:
            raise Refuse(f"{p}: listed twice")
        seen.add(p)
        for n in NEVER:
            if under(p, n) or under(n, p):
                raise Refuse(f"{p}: touches a never-path {n}")
        w = e.get("sha256")
        if w is not None and not (isinstance(w, str) and 8 <= len(w) <= 64 and all(c in "0123456789abcdef" for c in w)):
            raise Refuse(f"{p}: recorded sha256 {w!r} is not lowercase hex (8-64)")


def policy(p):
    """'never' | 'protected' | 'nohash' | 'auto' for a path."""
    if any(under(p, n) for n in NEVER):
        return "never"
    if any(under(p, q) for q in PROTECTED):
        return "protected"
    if any(under(p, q) for q in NO_HASH):
        return "nohash"
    return "auto"


def sha_noatime(path, dirfd=None):
    flags = os.O_RDONLY | noatime() | os.O_NOFOLLOW
    fd = os.open(path, flags, dir_fd=dirfd) if dirfd is not None else os.open(path, flags)
    try:
        s0 = os.fstat(fd)
        if not st.S_ISREG(s0.st_mode):
            raise OSError(f"not a regular file (mode {oct(s0.st_mode)})")
        h = hashlib.sha256()
        n = 0
        while True:
            b = os.read(fd, 1 << 24)
            if not b:
                break
            h.update(b)
            n += len(b)
        s1 = os.fstat(fd)
    finally:
        os.close(fd)
    key = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns)  # noqa: E731
    if key(s0) != key(s1) or n != s0.st_size:
        raise OSError(f"changed during the read ({n} bytes read of {s0.st_size})")
    return h.hexdigest(), statd(s0)


def file_rec(p, s, pol, dirfd=None, name=None, want=None):
    """One file's record: hash it if the policy and size allow, otherwise only its lstat."""
    r = {"stat": statd(s), "policy": pol}
    if pol != "auto":
        r["hashed"] = False
        r["why_not"] = pol
    elif not st.S_ISREG(s.st_mode):
        r["hashed"] = False
        r["why_not"] = "not a regular file"
    elif s.st_size > HASH_MAX:
        r["hashed"] = False
        r["why_not"] = f"larger than {HASH_MAX} bytes"
    else:
        t0 = time.time()
        r["sha256"], r["stat"] = sha_noatime(name if dirfd is not None else p, dirfd=dirfd)
        r["hashed"] = True
        r["seconds"] = round(time.time() - t0, 1)
        if want:
            r["sha256_expected"] = want
            r["sha256_match"] = r["sha256"] == want if len(want) == 64 else r["sha256"].startswith(want)
    return r


def one(e):
    p = e["path"]
    pol = policy(p)
    rec = {"path": p, "step": e.get("step"), "t": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    try:
        if pol == "never":
            raise OSError("a never-path (refused)")
        s = os.lstat(p)
        if st.S_ISDIR(s.st_mode):
            rec.update({"stat": statd(s), "policy": pol, "kind": "dir"})
            dfd = os.open(p, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | noatime())
            try:
                names = sorted(os.listdir(dfd))
                ents, bad = {}, 0
                for nm in names:
                    cp = p + "/" + nm
                    cpol = policy(cp) if pol == "auto" else pol
                    if cpol == "never":
                        ents[nm] = {"error": "a never-path (refused)"}
                        bad += 1
                        continue
                    try:
                        es = os.lstat(nm, dir_fd=dfd)
                        ents[nm] = (file_rec(cp, es, cpol, dirfd=dfd, name=nm, want=(e.get("entry_sha256") or {}).get(nm))
                                    if not st.S_ISDIR(es.st_mode) else {"stat": statd(es), "kind": "dir", "not_descended": True})
                        bad += ents[nm].get("sha256_match") is False
                    except OSError as x:
                        ents[nm] = {"error": f"{type(x).__name__}: {x}"}
                        bad += 1
            finally:
                os.close(dfd)
            rec["n_entries"] = len(names)
            rec["entries"] = ents
            rec["entry_failures"] = bad
            rec["ok"] = bad == 0
        else:
            rec.update(file_rec(p, s, pol, want=e.get("sha256")))
            rec["kind"] = "file"
            rec["ok"] = rec.get("sha256_match") is not False
    except OSError as x:
        rec["ok"] = False
        rec["error"] = f"{type(x).__name__}: {x}"
    return rec


def main():
    try:
        noatime()
        check_entries(ENTRIES)
    except Refuse as x:
        emit({"schema": SCHEMA, "refused": str(x)})
        return 3
    emit({"schema": SCHEMA, "host": os.uname().nodename, "hash_max": HASH_MAX, "protected": list(PROTECTED),
          "no_hash": list(NO_HASH), "never": list(NEVER), "start": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
          "n": len(ENTRIES), "pid": os.getpid(), "uid": os.getuid()})
    bad = 0
    for e in ENTRIES:
        r = one(e)
        bad += not r["ok"]
        emit(r)
    emit({"schema": SCHEMA, "end": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "failed": bad})
    return 4 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
