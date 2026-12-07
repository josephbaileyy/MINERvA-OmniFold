#!/usr/bin/env python3
"""cov2d: a stat-only listing of the five-observable inputs that may have no off-scratch copy (the director, 2026-12-07).

Before the project-disk copy (B) under the director's 2026-12-07 ruling (director-ruling-20261207.txt), this lists the
roots below recursively and lstats every entry, so B's file list, bytes and the 40 GB cap rest on a measurement, not on
the 11-29 pscratch survey. It NEVER opens a file. None of these roots is a protected path, under one, or above one.

The method is the protected listing's (cov2d_protected_listing.py 19639515, purge audit A rev 2): a directory is opened
O_RDONLY | O_DIRECTORY | O_NOATIME | O_NOFOLLOW and read with scandir on that descriptor, so its own atime does not
move; every entry is stat'ed with follow_symlinks=False (fstatat AT_SYMLINK_NOFOLLOW); a link is recorded as a link and
never followed or descended. An audit hook, installed after the imports and before any path is touched, refuses:
  - every "open" whose flags are not a read-only O_DIRECTORY | O_NOATIME | O_NOFOLLOW open (so no file is ever opened);
  - every "os.listdir", and every "os.scandir" of a path (only a descriptor may be scanned).
Each listed directory's atime is taken before it is opened and again after it is closed; any move is reported.
The root gate is the protected listing's, inverted: each root must lie under P (pscratch), be unrelated to every one of
the 36 embedded protected paths (not equal, not under one, not above one), be listed once, and be its own realpath.
A root that does not exist is recorded as {"missing": true}; any other OSError on a root as
{"error": "<type>: <msg>"}.

Output: one JSON object on stdout. Exit 0 = listed; 3 = refused before any listing; 5 = over MAX_ENTRIES.
Run (one login connect, on the director's GO and cov2d's ack; pscratch only, no CFS):
  ssh … saul 'exec timeout -k 10 900 env -i PATH=/usr/bin:/bin LC_ALL=C <root_6_28 python3> -I -B -S -' < this
"""
import hashlib
import json
import os
import socket
import stat
import sys
import time

P = "/pscratch/sd/j/josephrb"
PROTECTED_SHA256 = "8573f1f70b4c88a7bb4e5cc1dc10d6156cbaa38c8d77b6cdf175c29b2f9bee79"   # binding3/protected-list.txt
PROTECTED = """\
# cov2d_protected_paths from docs/orchestration/state/measurement-paper/5d-community-20261024/fd/rpd-reco/d2s0e1-20261127/production-config.ready.json
/pscratch/sd/j/josephrb/MINERvA-OmniFold/MINERvA101/opt/etc/MParamFiles/data/FluxConstraints/sorted_NuEConstraint_FHC_RHC_IMD.txt
/pscratch/sd/j/josephrb/2d-closeout-re2-20261023/partb/out/ER/xsec.root
/pscratch/sd/j/josephrb/2d-closeout-re2-20261023/partb/out
/pscratch/sd/j/josephrb/MINERvA-OmniFold/2d-unfolding/minerva_paper_anc/cov_ptpl_minerva_inclusive_6GeV.root
/pscratch/sd/j/josephrb/cov2d-run-20261104
/pscratch/sd/j/josephrb/MINERvA-OmniFold/2d-unfolding/baseline_flux
/pscratch/sd/j/josephrb/MINERvA-OmniFold/2d-unfolding/runEventLoopOmniFold_MEFHC_universes_full.root
/global/cfs/cdirs/m3246/josephrb/two-d-followup-20261010/xr-input/runEventLoopOmniFold_MEFHC.root
/pscratch/sd/j/josephrb/MINERvA-OmniFold/nd-unfolding/of_inputs_5d.npz
/pscratch/sd/j/josephrb/s5c-20260924/runs/p2/bkg_dump.npz
/pscratch/sd/j/josephrb/MINERvA-OmniFold/nd-unfolding/bank_sweep_5d_bkgaware
/pscratch/sd/j/josephrb/s5p-20260926/bank_detector
/pscratch/sd/j/josephrb/fd-1b-20261030/pins.json
/pscratch/sd/j/josephrb/fd-1b-staged-20261102/stage1/in/flux_universes.npz
/pscratch/sd/j/josephrb/fd-f1-20261027/f1b3/prep
/pscratch/sd/j/josephrb/fd-1b-inv-20261101/i0/in
/pscratch/sd/j/josephrb/ll5d-calib-20261108
/pscratch/sd/j/josephrb/ll5d-calib-2-20261109
/pscratch/sd/j/josephrb/ll5d-calib-3-20261110
/pscratch/sd/j/josephrb/ll5d-gate-g18-20261108
/pscratch/sd/j/josephrb/ll5d-gate-ar23-20261108
/pscratch/sd/j/josephrb/ll5d-gate-2-g18-20261110
/pscratch/sd/j/josephrb/ll5d-gate-2-ar23-20261110
/pscratch/sd/j/josephrb/ll5d-vicheck-20261110
/pscratch/sd/j/josephrb/ll5d-pilot-r1
/pscratch/sd/j/josephrb/ll5d-unfolds-r1
/pscratch/sd/j/josephrb/ll5d-bulk-r1
/pscratch/sd/j/josephrb/ll5d-null-r1
/pscratch/sd/j/josephrb/ll5d-readout-r1
/pscratch/sd/j/josephrb/cov2d-inputs-20261104
/pscratch/sd/j/josephrb/cov2d-g2r-20261112
/pscratch/sd/j/josephrb/cov2d-g2r-deploy-j1
/pscratch/sd/j/josephrb/cov2d-re2shapes-20261114
/pscratch/sd/j/josephrb/cov2d-re2shapes-20261115
/pscratch/sd/j/josephrb/cov2d-cr-g2r-20261116
/pscratch/sd/j/josephrb/cov2d-xk-g2r-20261116
"""
# the roots (the director to cov2d, 2026-12-07, ibu-chi's inventory COMPLETE): the fd-ct-5b run-period dumps and merged
# period files, and active_universe_5d/standard/merged (to confirm that nothing non-active is there). The s5p lateral
# dumps are not listed: removed in a recorded cleanup (state/s5p/campaign-state.json, 2026-09-27T15:05Z entry) and
# re-dumped from the project-disk source when needed.
ROOTS = [P + "/" + r for r in (
    "MINERvA-OmniFold/nd-unfolding/active_universe_5d/standard/merged",
    "fd-ct-5b-20261030/dumps", "fd-ct-5b-20261030/merged")]
MAX_ENTRIES = 100000    # the 11-29 survey saw 20 files in the fd-ct-5b roots; the cap only bounds a surprise
NOATIME = getattr(os, "O_NOATIME", None)
WRITE_FLAGS = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND
TRIPS = []


class Refusal(Exception):
    pass


def dir_open_flags():
    return os.O_RDONLY | os.O_DIRECTORY | NOATIME | os.O_NOFOLLOW


def _hook(event, args):
    if event == "open":
        flags = args[2] if len(args) > 2 and isinstance(args[2], int) else 0
        need = dir_open_flags()
        if (flags & need) != need or flags & WRITE_FLAGS:
            TRIPS.append("open")
            raise PermissionError("listing guard: a non-directory or non-O_NOATIME open was refused")
    elif event == "os.listdir":
        TRIPS.append(event)
        raise PermissionError("listing guard: os.listdir refused")
    elif event == "os.scandir":
        if not (args and isinstance(args[0], int)):
            TRIPS.append(event)
            raise PermissionError("listing guard: os.scandir of a path refused")


def guard():
    """Install the hook; its self-test (a plain open of /dev/null) must be refused."""
    sys.addaudithook(_hook)
    try:
        open(os.devnull, "rb").close()
    except PermissionError:
        TRIPS.pop()
        return True
    raise Refusal("the guard did not refuse a plain open")


def protected_paths():
    return [l.strip() for l in PROTECTED.splitlines() if l.strip() and not l.startswith("#")]


def related(r, p):
    """True if r is p, lies under p, or lies above p."""
    return r == p or r.startswith(p + "/") or p.startswith(r + "/")


def kind(mode):
    return ("dir" if stat.S_ISDIR(mode) else "file" if stat.S_ISREG(mode) else "link" if stat.S_ISLNK(mode)
            else "other")


def row(rel, st):
    return [rel, kind(st.st_mode), st.st_size, st.st_mtime_ns, st.st_atime_ns, st.st_ctime_ns, st.st_nlink]


def walk_dir(fd, rel, out, budget, moved):
    """List the directory open on fd (scandir of the descriptor), lstat each entry, descend into real directories
    only through descriptors opened relative to fd, and record any listed directory whose atime moved."""
    with os.scandir(fd) as it:
        ents = sorted(it, key=lambda e: e.name)
    subs = []
    for e in ents:
        if len(out) >= budget:
            raise OverflowError
        s = e.stat(follow_symlinks=False)
        r = e.name if rel == "." else rel + "/" + e.name
        out.append(row(r, s))
        if stat.S_ISDIR(s.st_mode):
            subs.append((e.name, r))
    for name, srel in subs:
        a_before = os.stat(name, dir_fd=fd, follow_symlinks=False).st_atime_ns   # just before it is opened
        cfd = os.open(name, dir_open_flags(), dir_fd=fd)
        try:
            walk_dir(cfd, srel, out, budget, moved)
        finally:
            os.close(cfd)
        if os.stat(name, dir_fd=fd, follow_symlinks=False).st_atime_ns != a_before:
            moved.append(srel)


def list_root(root, out, budget, moved):
    """One root: lstat it, list it through a descriptor, and compare its own atime before and after."""
    st0 = os.lstat(root)
    if not stat.S_ISDIR(st0.st_mode):
        raise Refusal("root %s is not a directory" % root)
    fd = os.open(root, dir_open_flags())
    try:
        walk_dir(fd, ".", out, budget, moved)
    finally:
        os.close(fd)
    if os.lstat(root).st_atime_ns != st0.st_atime_ns:
        moved.append(".")
    return st0


def main():
    if NOATIME is None:
        print(json.dumps({"refused": "O_NOATIME is not available on this host"}))
        return 3
    if hashlib.sha256(PROTECTED.encode()).hexdigest() != PROTECTED_SHA256:
        print(json.dumps({"refused": "the embedded protected list differs from its pinned sha256"}))
        return 3
    prot = protected_paths()
    if len(prot) != 36:
        print(json.dumps({"refused": "the protected list holds %d paths, not 36" % len(prot)}))
        return 3
    if len(set(ROOTS)) != len(ROOTS):
        print(json.dumps({"refused": "a root is listed twice"}))
        return 3
    bad = [r for r in ROOTS if not r.startswith(P + "/")]
    if bad:
        print(json.dumps({"refused": "a root is not under " + P, "roots": bad}))
        return 3
    bad = [[r, p] for r in ROOTS for p in prot if related(r, p)]
    if bad:
        print(json.dumps({"refused": "a root is a protected path, under one, or above one", "pairs": bad}))
        return 3
    for r in ROOTS:                                       # lstat and readlink only: no open, no listing
        if os.path.realpath(r) != r:
            print(json.dumps({"refused": "a root is not its own realpath (a symlink or a dot component)", "root": r}))
            return 3
    try:
        guard()
    except Refusal as e:
        print(json.dumps({"refused": str(e)}))
        return 3
    now = time.time()
    rec = {"schema": "cov2d-atrisk-listing/1", "host": socket.gethostname(), "now": int(now),
           "utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now)), "roots": {}}
    total = 0
    for r in ROOTS:
        rows, moved = [], []
        try:
            st0 = list_root(r, rows, MAX_ENTRIES - total, moved)
        except FileNotFoundError:
            rec["roots"][r] = {"missing": True}
            continue
        except OSError as e:                              # e.g. EACCES/EPERM on a root: record it, list the others
            rec["roots"][r] = {"error": "%s: %s" % (type(e).__name__, e)}
            continue
        except Refusal as e:
            rec["roots"][r] = {"refused": str(e)}
            continue
        except OverflowError:
            rec["roots"][r] = {"overflow": True, "n": len(rows)}
            rec["guard_trips"] = len(TRIPS)
            print(json.dumps(rec))
            return 5
        total += len(rows)
        rec["roots"][r] = {"self": row(".", st0), "n": len(rows), "dirs_atime_moved": moved, "rows": rows}
    rec["n_total"] = total
    rec["guard_trips"] = len(TRIPS)
    print(json.dumps(rec))
    return 0


if __name__ == "__main__":
    sys.exit(main())
