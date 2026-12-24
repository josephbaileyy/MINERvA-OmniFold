"""IMD query, remote reader: GENIE's interaction tags and final states for the 2,801 EVW5D rows whose truth q3 or W is
undefined, read from MP-2's S1 dumps (README.md). Runs on a NERSC login node, fed on stdin by connect_imd.sh
(`python -I -B -`). It writes NOTHING on the cluster: one JSON document on stdout, progress and the result line on stderr.

Reads: the twelve /pscratch/sd/j/josephrb/measurement-paper/phase1/mp2/s1/s1_<pl>.npz, each through ONE descriptor
opened O_RDONLY|O_NOATIME|O_NOFOLLOW (hashed, rewound, then loaded member by member). Nothing else is opened, apart
from the interpreter's own files.

Controls (any failure: exit 3 and no JSON; the stderr names the control):
  Q0  O_NOATIME exists on this platform (only the tests pass allow_atime=True; the remote command line cannot).
  Q1  each dump: its realpath is its path (no symlink anywhere in it), a regular file, owned by this uid, its size and sha256 equal to S1_PINS (from
      s1_receipt.json and s1_npz_sha256.txt); (dev, inode, size, mtime) the same at lstat, after open, and after load.
  Q2  each dump's n_rows and mcgen_row0 equal to S1_PINS; the pins contiguous and summing to 32,849,103.
  Q3  the rows with non-finite g2_MC_q3 and those with non-finite g2_MC_W are disjoint, and their global row indices
      and float32 (pT, p_par) reproduce ROW_PINS (imd_pins.py on the EVW5D weights.npz) exactly; g2_MC, g2_MC_pz and
      g2_MC_eavail are finite on every row.
  Q4  fs_offsets start at 0, never decrease, end at the particle count, and at every selected row equal mc_nFSPart.
After each dump is read, its atime and identity are stat-ed again: any change is exit 4 (no JSON).

Output: per population ("q3_undefined", "W_undefined"), columnar lists in global-row order: the row, its playlist,
the MasterAnaDev identity and truth tags (mc_intType, mc_current, mc_incoming, mc_incomingE, mc_targetZ, mc_targetA,
mc_targetNucleon, mc_Q2, mc_nFSPart), the G2 truth scalars, the primary lepton and incoming four-vectors, and the full
final-state particle list (ragged, by offsets). Plus mc_intType's census over all 32,849,103 rows. Values are as
stored (MeV, detector frame for the particles). A non-finite output value is written as null and counted.

Exit: 0 JSON written; 2 usage; 3 a control refused; 4 an input's atime or identity changed; 9 any other error.
The last stderr line on success is exactly "IMD-DONE q3=1327 W=1474".
"""
import hashlib
import json
import math
import os
import socket
import stat
import sys
import time

import numpy as np

S1_DIR = "/pscratch/sd/j/josephrb/measurement-paper/phase1/mp2/s1"
N_MCGEN = 32849103
PLAYLISTS = ("1A", "1B", "1C", "1D", "1E", "1F", "1G", "1L", "1M", "1N", "1O", "1P")
# playlist: (sha256, bytes, n_rows, mcgen_row0), from docs/orchestration/state/measurement-paper/phase1/mp2/
# s1_receipt.json (bytes, rows, row0) and s1_npz_sha256.txt (sha256); test_imd.py holds this table equal to both.
S1_PINS = {
    "1A": ("edb1f615f92585f4fbd3a14e3466d567db5a7008ef2ea83d90d08772e39b8ec0", 1119102836, 2682267, 0),
    "1B": ("3ea17d2a3021ad342f8c3ed25c247bb70eb27b0a2e718981511986a660902289", 300848534, 721082, 2682267),
    "1C": ("4259429e6ad57744ff130187d008b6c62659774af208d6f4c518b223159b32d8", 574257002, 1376832, 3403349),
    "1D": ("d0dc1ec9b4f886552affe40603cb5cf54c8b7a59447ee59e750a290ce5750472", 1669981694, 4003632, 4780181),
    "1E": ("a478cb735fe94ca02d6723d08796effd5727ee0519dcd1a33437c6f41539984d", 1397489408, 3350021, 8783813),
    "1F": ("00429926be14dc168415bda72dbb673012439cf523421bfb2862df33bb294dff", 1943905574, 4660210, 12133834),
    "1G": ("8993ecfc1786dd2ac0acbe4a6e999be425a91217bbf122416e5952f232f977dd", 1636192502, 3922748, 16794044),
    "1L": ("a8082a81e09697ee1d163632cf568c3c1247efec9f86009a2a9c38e04bd43939", 160120118, 383848, 20716792),
    "1M": ("af0dbe66c4aa28c9b04900c05596d45baf9f95468bd978c1bc01ffacfc78848a", 2468716890, 5917406, 21100640),
    "1N": ("91ee119ec868ff5e1161063b1b206782a4e52c0ae43087592722bf77451436c7", 1424961470, 3416266, 27018046),
    "1O": ("84056acb11fb59cbe5988eed771a40f3dc72a60414c6feeb9112747842f0e935", 434691206, 1042088, 30434312),
    "1P": ("bb333f5def7b92aa180eb88d15540ee66592d255e33bdfbb47d311bae414c248", 572513768, 1372703, 31476400),
}
# population: (rows, sha256 of the sorted global rows as <i8, sha256 of float32 (pT, p_par) rows as <f4); pins.txt
ROW_PINS = {
    "q3_undefined": (1327, "d8482094f24c861579f8a56be6504d2b104b5236b3c37c2ea943b83a3414c6f9",
                     "d812c221b3c8237fa6b49e774aeb9b1799d6afb0a9cb87386f73a9f141150628"),
    "W_undefined": (1474, "248da7688041a6d3bc1ba2f228d030b4b156578411309ac8759edc0b5aa1ac6b",
                    "3971e940ac0ca77f7fa2afeb8566bd96f3fa7b68eeea52a2287b748e79b127cd"),
}
SCALARS = ("mc_run", "mc_subrun", "mc_nthEvtInFile", "mc_intType", "mc_current", "mc_incoming", "mc_incomingE",
           "mc_targetZ", "mc_targetA", "mc_targetNucleon", "mc_Q2", "mc_nFSPart",
           "g2_MC", "g2_MC_pz", "g2_MC_eavail", "g2_MC_q3", "g2_MC_W")
VEC4 = ("mc_primFSLepton", "mc_incomingPartVec")
FS = ("fs_pdg", "fs_E", "fs_px", "fs_py", "fs_pz")
SCHEMA = "imd-query/1"
DONE = "IMD-DONE q3=1327 W=1474"


class Refused(Exception):
    pass


class Moved(Exception):
    pass


def ident(st):
    """Identity and content stamps; not ctime (a chmod moves it with the bytes unchanged). sha256 pins the bytes."""
    return (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns)


def open_input(path, allow_atime):
    noatime = getattr(os, "O_NOATIME", None)
    if noatime is None and not allow_atime:
        raise Refused("Q0: this platform has no O_NOATIME")
    flags = os.O_RDONLY | os.O_NOFOLLOW | (noatime or 0)
    return os.fdopen(os.open(path, flags), "rb")


def sha256_fh(fh):
    h = hashlib.sha256()
    for b in iter(lambda: fh.read(1 << 24), b""):
        h.update(b)
    return h.hexdigest()


def load_member(z, name):
    """One npz member, read through the zip on the open descriptor (zipfile checks its CRC-32)."""
    return np.asarray(z[name])


def check_pins(pins):
    if sorted(pins) != sorted(PLAYLISTS):
        raise Refused(f"Q2: the pins cover {sorted(pins)}, not the 12 playlists")
    row0 = 0
    for p in PLAYLISTS:
        if pins[p][3] != row0:
            raise Refused(f"Q2: {p} pinned mcgen_row0 {pins[p][3]} != {row0}")
        row0 += pins[p][2]
    if row0 != N_MCGEN:
        raise Refused(f"Q2: the pinned rows sum to {row0}, not {N_MCGEN}")


def clean(a, counter):
    """A list for JSON: integers as int, floats as float, a non-finite float as None (counted)."""
    a = np.asarray(a)
    if a.dtype.kind in "iub":
        return [int(x) for x in a.ravel()]
    out = []
    for x in a.ravel().tolist():
        if math.isfinite(x):
            out.append(x)
        else:
            out.append(None)
            counter[0] += 1
    return out


def read_one(p, path, pins, allow_atime, parts, census, log):
    sha, nbytes, nrows, row0 = pins[p]
    if os.path.realpath(path) != path:
        raise Refused(f"Q1: {path} resolves to {os.path.realpath(path)} (a symlink in the path)")
    st0 = os.lstat(path)
    if not stat.S_ISREG(st0.st_mode):
        raise Refused(f"Q1: {path} is not a regular file (or is a symlink)")
    if st0.st_uid != os.getuid():
        raise Refused(f"Q1: {path} is owned by uid {st0.st_uid}, not {os.getuid()}")
    if st0.st_size != nbytes:
        raise Refused(f"Q1: {path} has {st0.st_size} bytes, not the pinned {nbytes}")
    with open_input(path, allow_atime) as fh:
        if ident(os.fstat(fh.fileno())) != ident(st0):
            raise Refused(f"Q1: {path} changed between lstat and open")
        got = sha256_fh(fh)
        if got != sha:
            raise Refused(f"Q1: {path} sha256 {got} != pinned {sha}")
        fh.seek(0)
        z = np.load(fh)
        try:
            n, r0 = int(load_member(z, "n_rows")), int(load_member(z, "mcgen_row0"))
            if (n, r0) != (nrows, row0):
                raise Refused(f"Q2: {p} n_rows/mcgen_row0 {n}/{r0} != pinned {nrows}/{row0}")
            q3, W = load_member(z, "g2_MC_q3"), load_member(z, "g2_MC_W")
            if q3.shape != (n,) or W.shape != (n,):
                raise Refused(f"Q3: {p} q3/W shapes {q3.shape}/{W.shape}, not ({n},)")
            mq, mw = ~np.isfinite(q3), ~np.isfinite(W)
            del q3, W
            for k in ("g2_MC", "g2_MC_pz", "g2_MC_eavail"):
                a = load_member(z, k)
                if a.shape != (n,) or not np.all(np.isfinite(a)):
                    raise Refused(f"Q3: {p} {k} is not finite on every row (or has shape {a.shape})")
                del a
            if np.any(mq & mw):
                raise Refused(f"Q3: {p} has {int((mq & mw).sum())} rows with both q3 and W non-finite")
            it = load_member(z, "mc_intType")
            for code, cnt in zip(*np.unique(it, return_counts=True)):
                census[int(code)] = census.get(int(code), 0) + int(cnt)
            del it
            sel = {"q3_undefined": np.nonzero(mq)[0], "W_undefined": np.nonzero(mw)[0]}
            got_p = {k: {"row": (row0 + v).astype(np.int64), "playlist": [p] * int(v.size)} for k, v in sel.items()}
            for k in SCALARS:
                a = load_member(z, k)
                if a.shape != (n,):
                    raise Refused(f"Q4: {p} {k} has shape {a.shape}, not ({n},)")
                for pop, idx in sel.items():
                    got_p[pop][k] = a[idx]
                del a
            for k in VEC4:
                a = load_member(z, k)
                if a.shape != (n, 4):
                    raise Refused(f"Q4: {p} {k} has shape {a.shape}, not ({n}, 4)")
                for pop, idx in sel.items():
                    got_p[pop][k] = a[idx]
                del a
            off = load_member(z, "fs_offsets").astype(np.int64)
            npart = None
            for k in FS:
                a = load_member(z, k)
                if npart is None:
                    npart = int(a.size)
                    if off.shape != (n + 1,) or off[0] != 0 or off[-1] != npart or np.any(np.diff(off) < 0):
                        raise Refused(f"Q4: {p} fs_offsets inconsistent with {npart} particles")
                elif a.size != npart:
                    raise Refused(f"Q4: {p} {k} has {a.size} entries, not {npart}")
                for pop, idx in sel.items():
                    cnt = off[idx + 1] - off[idx]
                    if k == FS[0] and not np.array_equal(cnt, got_p[pop]["mc_nFSPart"].astype(np.int64)):
                        raise Refused(f"Q4: {p} {pop}: fs_offsets disagree with mc_nFSPart")
                    gi = (np.concatenate([np.arange(off[i], off[i + 1]) for i in idx]) if idx.size
                          else np.zeros(0, np.int64))
                    got_p[pop][k] = a[gi]
                    got_p[pop]["fs_count"] = cnt
                del a
            del off
        finally:
            z.close()
        if ident(os.fstat(fh.fileno())) != ident(st0):
            raise Refused(f"Q1: {path} changed while it was read")
    st1 = os.stat(path, follow_symlinks=False)
    if (st1.st_atime_ns, *ident(st1)) != (st0.st_atime_ns, *ident(st0)):
        raise Moved(f"{path}: atime {st0.st_atime_ns} -> {st1.st_atime_ns}, ident {ident(st0)} -> {ident(st1)}")
    parts.append(got_p)
    log(f"{p} done: q3 {int(mq.sum())}, W {int(mw.sum())}")
    return {"path": path, "sha256": got, "bytes": st0.st_size, "atime_ns_before": st0.st_atime_ns,
            "atime_ns_after": st1.st_atime_ns, "mtime_ns": st0.st_mtime_ns, "ino": st0.st_ino}


def assemble(parts, row_pins):
    """Concatenate the per-playlist selections; Q3's row and (pT, p_par) digests against ROW_PINS."""
    out, nonfinite = {}, [0]
    for pop, (nwant, rows_sha, ptpz_sha) in row_pins.items():
        cols = {}
        for k in ("row",) + SCALARS + VEC4 + FS + ("fs_count",):
            vals = [g[pop][k] for g in parts]
            cols[k] = np.concatenate(vals) if vals else np.zeros(0)
        playlist = [x for g in parts for x in g[pop]["playlist"]]
        rows = cols["row"].astype("<i8")
        if rows.size != nwant:
            raise Refused(f"Q3: {pop} has {rows.size} rows, not {nwant}")
        if np.any(np.diff(rows) <= 0):
            raise Refused(f"Q3: {pop} rows are not strictly increasing")
        if hashlib.sha256(rows.tobytes()).hexdigest() != rows_sha:
            raise Refused(f"Q3: {pop} row indices do not reproduce the pinned {rows_sha}")
        pp = np.column_stack([cols["g2_MC"], cols["g2_MC_pz"]]).astype("<f4")
        if hashlib.sha256(pp.tobytes()).hexdigest() != ptpz_sha:
            raise Refused(f"Q3: {pop} float32 (pT, p_par) do not reproduce the pinned {ptpz_sha}")
        off = np.zeros(rows.size + 1, np.int64)
        np.cumsum(cols["fs_count"].astype(np.int64), out=off[1:])
        d = {"n": int(rows.size), "row": clean(rows, nonfinite), "playlist": playlist}
        for k in SCALARS + FS:
            if (pop, k) in (("q3_undefined", "g2_MC_q3"), ("W_undefined", "g2_MC_W")):
                continue                                    # non-finite by selection; not written
            d[k] = clean(cols[k], nonfinite)
        for k in VEC4:
            d[k] = [clean(v, nonfinite) for v in np.asarray(cols[k]).reshape(-1, 4)]
        d["fs_offsets"] = clean(off, nonfinite)
        out[pop] = d
    return out, nonfinite[0]


def atime_report(seen, log):
    """On any stop, re-stat every input lstat-ed so far and name any whose atime moved (the purge exposure)."""
    for path, at in seen.items():
        try:
            now = os.lstat(path).st_atime_ns
        except OSError as e:
            log(f"ATIME UNKNOWN: {path}: {e}")
            continue
        if now != at:
            log(f"ATIME CHANGED: {path} {at} -> {now}")


def run(s1_dir=S1_DIR, pins=None, row_pins=None, allow_atime=False, log=None):
    """Returns (rc, result-or-None). The remote entry point calls it with the defaults only."""
    pins = S1_PINS if pins is None else pins
    row_pins = ROW_PINS if row_pins is None else row_pins
    log = log or (lambda m: print(m, file=sys.stderr, flush=True))
    t0 = time.time()
    res = {"schema": SCHEMA, "host": socket.gethostname(), "uid": os.getuid(),
           "start_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
           "python": sys.version.split()[0], "numpy": np.__version__, "s1_dir": s1_dir, "inputs": {}}
    parts, census, seen = [], {}, {}
    try:
        if getattr(os, "O_NOATIME", None) is None and not allow_atime:
            raise Refused("Q0: this platform has no O_NOATIME")
        check_pins(pins)
        for p in PLAYLISTS:
            path = f"{s1_dir}/s1_{p}.npz"
            try:
                seen[path] = os.lstat(path).st_atime_ns
            except OSError as e:
                raise Refused(f"Q1: cannot lstat {path}: {e}")
            res["inputs"][p] = read_one(p, path, pins, allow_atime, parts, census, log)
        res["populations"], res["nonfinite_output_values"] = assemble(parts, row_pins)
    except Refused as e:
        log(f"REFUSED: {e}")
        atime_report(seen, log)
        return 3, None
    except Moved as e:
        log(f"STOP: an input's atime or identity changed: {e}")
        atime_report(seen, log)
        return 4, None
    except Exception:
        atime_report(seen, log)
        raise
    res["intType_census_all_rows"] = {str(k): census[k] for k in sorted(census)}
    if sum(census.values()) != N_MCGEN:
        log(f"REFUSED: Q2: the intType census counts {sum(census.values())} rows, not {N_MCGEN}")
        return 3, None
    res["controls"] = {"Q0": True, "Q1": True, "Q2": True, "Q3": True, "Q4": True}
    res["end_utc"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    res["wall_s"] = round(time.time() - t0, 1)
    return 0, res


def main(argv):
    if argv not in ([], ["-"]):
        print(__doc__, file=sys.stderr)
        return 2
    try:
        rc, res = run()
        if rc != 0:
            return rc
        text = json.dumps(res, allow_nan=False, sort_keys=True, separators=(",", ":"))
    except Exception as e:                                   # an unreadable input or member: no JSON
        print(f"ERROR: {type(e).__name__}: {e}", file=sys.stderr, flush=True)
        return 9
    sys.stdout.write(text + "\n")
    sys.stdout.flush()
    print(f"json bytes {len(text) + 1} sha256 {hashlib.sha256((text + chr(10)).encode()).hexdigest()}",
          file=sys.stderr, flush=True)
    print(DONE, file=sys.stderr, flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
