"""G0 producer: writes the G0 OUT file that read_g0.py grades (G0-DECLARATION, sections 3 and 4, design (iii)).

It runs on ONE Perlmutter GPU node under the omnifold_py310 python, which has uproot (the director's
PROTON-G0-OPTIONS, 2026-12-21: O1 (iii), O4 12 playlists for metadata, 1B for fill). It writes only --out.
It never globs: every input path comes from a committed playlist manifest or a command-line argument.

    python3 -I -B g0_produce.py --manifests DIR --selset FILE --out OUT

  DIR      2d-unfolding/playlist_manifests at the deploy commit: <pl>_MC.txt and <pl>_Data.txt for the 12 playlists.
  FILE     the event-loop product that holds the 1B selected set (trees mc_signal_reco, mc_background, data).

What it writes (the format is read_g0.py's docstring; the L lines are new and reported only):
  A   for each playlist and sample: whether the manifest's FIRST file exists, then each section-2 branch's ROOT leaf
      type in tree MasterAnaDev (metadata only; no entry is read), or MISSING.
  L   for each array branch, from the same file: kind=var (a leaf-count array) or fixed (a fixed-size array), its
      capacity (fixed) and its leaf-count branch (var).
  U   for 1B, per sample: the selected identities from FILE, restricted to the runs named in 1B's manifest, matched
      to the 1B AnaTuples by identity (MC: mc_run, mc_subrun, mc_nthEvtInFile; data: ev_run, ev_subrun, ev_gate).
      The MC selected set is mc_signal_reco rows with sim_pass != 0, plus every mc_background row
      (runEventLoopOmniFold.cpp:1175, :1447). dump_sha256 is FILE's sha256.
  B   per section-2 scalar, over the matched selected rows.
  C   per section-2 array, over the matched selected rows. A var array mismatches when its stored length differs
      from its _sz; a fixed array mismatches when its _sz is negative or above its capacity.

Any exception ends the file with "== G0-END rc=1" after the lines already written, so the reader reads INCOMPLETE
(never PASS) for whatever is missing.
"""
import datetime
import hashlib
import math
import os
import re
import sys
from collections import Counter

import numpy as np

PLAYLISTS = ("1A", "1B", "1C", "1D", "1E", "1F", "1G", "1L", "1M", "1N", "1O", "1P")
FILL_PLAYLIST = "1B"
TREE = "MasterAnaDev"
SCALARS = (
    "MasterAnaDev_proton_score", "MasterAnaDev_proton_score1", "MasterAnaDev_proton_score2",
    "MasterAnaDev_proton_T_fromdEdx", "MasterAnaDev_proton_P_fromdEdx", "MasterAnaDev_proton_theta",
    "MasterAnaDev_proton_calib_energy", "MasterAnaDev_proton_prongType",
    "VertexTrackMultiplicity", "multiplicity", "MasterAnaDev_BlobNTracks",
)
MC_ONLY_SCALARS = ("truth_N_proton",)
ARRAYS = (
    "MasterAnaDev_sec_protons_proton_scores", "MasterAnaDev_sec_protons_proton_scores1",
    "MasterAnaDev_sec_protons_T_fromdEdx", "MasterAnaDev_sec_protons_prongType",
)
IDENTITY = {"mc": ("mc_run", "mc_subrun", "mc_nthEvtInFile"), "data": ("ev_run", "ev_subrun", "ev_gate")}
MANIFEST = {"mc": "{}_MC.txt", "data": "{}_Data.txt"}
# ROOT's TLeaf::GetTypeName for the leaf classes uproot reports (the survey listed types with GetTypeName).
LEAF_TYPES = {"TLeafD": "Double_t", "TLeafI": "Int_t", "TLeafF": "Float_t", "TLeafL": "Long64_t",
              "TLeafS": "Short_t", "TLeafB": "Char_t", "TLeafO": "Bool_t"}
RUN_IN_NAME = re.compile(r"_run(\d{8})_")
TOP = 3


def branches(sample):
    return SCALARS + (MC_ONLY_SCALARS if sample == "mc" else ()) + ARRAYS + tuple(a + "_sz" for a in ARRAYS)


def manifest_paths(mdir, pl, sample):
    with open(os.path.join(mdir, MANIFEST[sample].format(pl)), encoding="utf-8") as fh:
        paths = [ln.strip() for ln in fh.read().splitlines() if ln.strip()]
    if not paths or not all(p.startswith("/") for p in paths):
        raise ValueError("manifest %s %s: empty or not absolute" % (pl, sample))
    return paths


def leaf_type(branch):
    """the ROOT type name of the branch's single leaf, or a marker that read_g0 grades as a type mismatch"""
    leaves = branch.member("fLeaves")
    if len(leaves) != 1:
        return "LEAVES:%d" % len(leaves)
    leaf = leaves[0]
    name = LEAF_TYPES.get(leaf.classname)
    if name is None:
        return "UNKNOWN:" + leaf.classname
    if leaf.member("fIsUnsigned") and name in ("Int_t", "Long64_t", "Short_t", "Char_t"):
        name = "U" + name
    return name


def array_shape(branch):
    """("var", None, <count branch>) for a leaf-count array; ("fixed", <capacity>, None) otherwise"""
    leaf = branch.member("fLeaves")[0]
    count = leaf.member("fLeafCount")
    if count is not None:
        return "var", None, count.member("fName")
    return "fixed", int(leaf.member("fLen")), None


def g0_a(emit, open_file, mdir):
    shapes = {}
    for pl in PLAYLISTS:
        for sample in ("mc", "data"):
            first = manifest_paths(mdir, pl, sample)[0]
            present = os.path.isfile(first)
            emit("A", pl, sample, "file", "present" if present else "absent")
            if not present:
                continue
            with open_file(first) as fh:
                tree = fh[TREE]
                for b in branches(sample):
                    emit("A", pl, sample, "br", b, leaf_type(tree[b]) if b in tree else "MISSING")
                for a in ARRAYS:
                    if a in tree:
                        kind, cap, count = array_shape(tree[a])
                        shapes[(pl, sample, a)] = (kind, cap)
                        emit("L", pl, sample, a, "kind=" + kind, "cap=%s" % ("NA" if cap is None else cap),
                             "count=%s" % (count or "NA"))
    return shapes


def ids(cols):
    """one int64 key per row from the three identity columns, refusing values the packing would alias"""
    run, sub, nth = (np.asarray(c, dtype=np.int64) for c in cols)
    for c, bits in ((run, 24), (sub, 16), (nth, 23)):
        if c.size and (c.min() < 0 or c.max() >= (1 << bits)):
            raise ValueError("identity value outside the packed range")
    return (run << 39) | (sub << 23) | nth


def selected(open_file, selset, sample, runs):
    with open_file(selset) as fh:
        if sample == "mc":
            sig = fh["mc_signal_reco"].arrays(list(IDENTITY["mc"]) + ["sim_pass"], library="np")
            bkg = fh["mc_background"].arrays(list(IDENTITY["mc"]), library="np")
            keep = sig["sim_pass"] != 0
            cols = [np.concatenate([sig[k][keep], bkg[k]]) for k in IDENTITY["mc"]]
        else:
            d = fh["data"].arrays(list(IDENTITY["data"]), library="np")
            cols = [d[k] for k in IDENTITY["data"]]
    inrun = np.isin(np.asarray(cols[0], dtype=np.int64), np.asarray(sorted(runs), dtype=np.int64))
    return ids([c[inrun] for c in cols])


def fmt(v):
    return repr(float(v)) if isinstance(v, (float, np.floating)) else str(int(v))


def scalar_row(vals):
    vals = np.asarray(vals)
    finite = np.isfinite(vals) if vals.dtype.kind == "f" else np.ones(vals.shape, bool)
    good = vals[finite]
    counts = Counter(good.tolist())
    top = counts.most_common(TOP)
    mode = top[0][0] if top else None
    rest = good[good != mode] if top else good
    return ["n_sel=%d" % vals.size, "n_nonfinite=%d" % int((~finite).sum()), "n_distinct=%d" % len(counts),
            "top=" + ",".join("%s:%d" % (fmt(v), c) for v, c in top),
            "min=" + (fmt(rest.min()) if rest.size else "NA"), "max=" + (fmt(rest.max()) if rest.size else "NA")]


def sz_hist(sz):
    sz = np.asarray(sz)
    return "0:%d,1:%d,2:%d,3+:%d" % ((sz == 0).sum(), (sz == 1).sum(), (sz == 2).sum(), (sz >= 3).sum())


def g0_fill(emit, open_file, mdir, selset, selset_sha, shapes):
    for sample in ("mc", "data"):
        paths = manifest_paths(mdir, FILL_PLAYLIST, sample)
        runs = set()
        for p in paths:
            m = RUN_IN_NAME.search(os.path.basename(p))
            if not m:
                raise ValueError("no run number in %s" % p)
            runs.add(int(m.group(1)))
        sel = selected(open_file, selset, sample, runs)
        want = list(IDENTITY[sample]) + [b for b in branches(sample) if not b.endswith("_sz")] + \
            [a + "_sz" for a in ARRAYS]
        parts = {k: [] for k in want}
        for p in paths:
            with open_file(p) as fh:
                got = fh[TREE].arrays(want, library="ak" if any(a in want for a in ARRAYS) else "np")
                for k in want:
                    parts[k].append(got[k])
        import awkward as ak
        col = {k: ak.concatenate(v) for k, v in parts.items()}
        key = ids([ak.to_numpy(col[k]) for k in IDENTITY[sample]])
        order = np.argsort(key, kind="stable")
        skey = key[order]
        n_dup_ana = int((skey[1:] == skey[:-1]).sum())
        n_dup_sel = int(sel.size - np.unique(sel).size)
        pos = np.searchsorted(skey, sel)
        hit = (pos < skey.size) & (skey[np.minimum(pos, skey.size - 1)] == sel)
        rows = order[pos[hit]]
        emit("U", FILL_PLAYLIST, sample, "n_sel=%d" % sel.size, "n_dup_sel=%d" % n_dup_sel,
             "n_dup_anatuple=%d" % n_dup_ana, "n_unmatched=%d" % int((~hit).sum()), "dump_sha256=" + selset_sha)
        for b in SCALARS + (MC_ONLY_SCALARS if sample == "mc" else ()):
            emit("B", FILL_PLAYLIST, sample, b, *scalar_row(ak.to_numpy(col[b])[rows]))
        lens = {}
        for a in ARRAYS:
            sz = ak.to_numpy(col[a + "_sz"])[rows]
            kind, cap = shapes.get((FILL_PLAYLIST, sample, a), ("var", None))
            if kind == "var":
                stored = ak.to_numpy(ak.num(col[a][rows], axis=1))
                bad = stored != sz
                lens[a] = stored
            else:
                bad = (sz < 0) | (sz > cap)
                lens[a] = sz
            lens[a + "_bad"] = bad
        cross = np.zeros(rows.size, bool)
        for a in ARRAYS[1:]:
            cross |= lens[a] != lens[ARRAYS[0]]
        for a in ARRAYS:
            sz = ak.to_numpy(col[a + "_sz"])[rows]
            emit("C", FILL_PLAYLIST, sample, a, "n_sel=%d" % rows.size, "n_len_mismatch=%d" % int(lens[a + "_bad"].sum()),
                 "n_cross_mismatch=%d" % int(cross.sum()), "sz_hist=" + sz_hist(sz))


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 22), b""):
            h.update(block)
    return h.hexdigest()


def produce(out, mdir, selset, open_file, now=None):
    stamp = now or datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    with open(out, "x", encoding="utf-8") as fh:  # "x": never over an existing file
        def emit(*fields):
            fh.write("\t".join(str(f) for f in fields) + "\n")
            fh.flush()
        fh.write("== G0-OUT v1 %s\n" % stamp)
        rc = 0
        try:
            shapes = g0_a(emit, open_file, mdir)
            g0_fill(emit, open_file, mdir, selset, sha256_file(selset), shapes)
        except Exception as exc:  # the reader reads INCOMPLETE for what is missing
            fh.write("# producer stopped: %s: %s\n" % (type(exc).__name__, str(exc)[:200]))
            rc = 1
        fh.write("== G0-END rc=%d\n" % rc)
    return rc


def main(argv):
    args = dict(zip(argv[0::2], argv[1::2]))
    if len(argv) != 6 or sorted(args) != ["--manifests", "--out", "--selset"]:
        print("usage: g0_produce.py --manifests DIR --selset FILE --out OUT", file=sys.stderr)
        return 2
    import uproot
    return produce(args["--out"], args["--manifests"], args["--selset"], uproot.open)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
