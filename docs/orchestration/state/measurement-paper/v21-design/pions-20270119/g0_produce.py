"""G0 producer: writes the G0 OUT file that read_g0.py grades (G0-DECLARATION, sections 3 and 4, design (iii)).

It runs on ONE Perlmutter GPU node under the omnifold_py310 python, which has uproot (the director's
PROTON-G0-OPTIONS, 2026-12-21: O1 (iii), O4 12 playlists for metadata, 1B for fill). It writes only --out.
It never globs: every input path comes from a committed playlist manifest or a command-line argument.

    python3 -I -B g0_produce.py --manifests DIR --selset FILE --generators LIST --hsi HSI --out OUT

  DIR      2d-unfolding/playlist_manifests at the deploy commit: <pl>_MC.txt and <pl>_Data.txt for the 12 playlists.
  FILE     the event-loop product that holds the 1B selected set (trees mc_signal_reco, mc_background, data).
  LIST     generators.tsv (limitation-resolver's G0-D list): label<TAB>absolute path rows.
  HSI      the login step's raw `hsi -q ls -l` output for the HPSS tar, ending in one hsi_rc=<int> line.

What it writes (the format is read_g0.py's docstring; the L lines are reported only):
  S   first of all, from the files' own descriptions (no entry is read): every branch read below, in every 1B file, the
      first file of each other playlist, the selected set and the bkgaware reference, whose shape (one number, or a list
      and its length) is not the one the code expects; then one line with the counts. A branch with an S line gets no B, V or C line, and if the match
      needs it, its whole sample gets none. A difference in another playlist takes away none of 1B's lines.
  A   for each playlist and sample: whether the manifest's FIRST file exists, then each section-2 branch's ROOT leaf
      type in tree MasterAnaDev (metadata only; no entry is read), or MISSING.
  L   for each array branch, from the same file: kind=var (a leaf-count array) or fixed (a fixed-size array), its
      capacity (fixed) and its leaf-count branch (var).
  U   for 1B, per sample: the selected identities from FILE, restricted to the runs named in 1B's manifest, matched
      to the 1B AnaTuples by identity (MC: mc_run, mc_subrun, mc_nthEvtInFile; data: ev_run, ev_subrun, ev_gate).
      The MC selected set is mc_signal_reco rows with sim_pass != 0, plus every mc_background row
      (runEventLoopOmniFold.cpp:1175, :1447). dump_sha256 is FILE's sha256. uproot reads each tree's highest
      cycle, as ROOT does (these event-loop files carry AutoSave cycles: AUDIT-FINDINGS-20260820.md:264-270).
  G   data only: how the selected rows were matched. (ev_run, ev_subrun, ev_gate) names a beam gate, and a gate can hold
      several events (EVENT_IDENTITY_JOIN_CONTRACT.md section 8), so match_data() decides which rows are graded.
  B   per section-2 scalar, over the graded rows: MC, the matched selected rows; data, the rows of match_data().
  R   the selected set's 1B counts by tree, and the references they must equal (PROTON-G0-O5-AMEND): the bkgaware 1B
      event loop's data and sim_pass != 0 signal-reco counts, and the merge-completeness JSON's 1B background count.
  V   per section-2 list branch, over the same rows: the B numbers over all entries of the lists, and C's lengths.
  C   per section-2 array, over the same rows: in how many the stored length differs from its _sz. The arrays must be
      lists (the director, 2026-12-23); one of a fixed size has an S line and no C line.
  D   per LIST row: present or absent, size and mtime (one os.lstat per path; nothing opened, no symlink followed).
  H   the HPSS tar's presence and size, from HSI.

Every branch, playlist, sample and reference is tried on its own. One that fails leaves a "# producer stopped" line, the
others go on, and the file ends with "== G0-END rc=1", so the reader reads INCOMPLETE (never PASS) for what is missing.
"""
import datetime
import functools
import hashlib
import json
import math
import os
import re
import stat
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
    "VertexTrackMultiplicity", "multiplicity",
)
# One list per event, with its own length: the leaf-count array <name>[<name>_sz]. The first run (job 63756298,
# 2026-12-23) read this branch as one number per event and stopped there.
LISTS = ("MasterAnaDev_BlobNTracks",)
MC_ONLY_SCALARS = ("truth_N_proton",)
ARRAYS = (
    "MasterAnaDev_sec_protons_proton_scores", "MasterAnaDev_sec_protons_proton_scores1",
    "MasterAnaDev_sec_protons_T_fromdEdx", "MasterAnaDev_sec_protons_prongType",
)
IDENTITY = {"mc": ("mc_run", "mc_subrun", "mc_nthEvtInFile"), "data": ("ev_run", "ev_subrun", "ev_gate")}
# The selected data rows carry the AnaTuple's own vertex, copied without a change (CVUniverse.h:117-122;
# runEventLoopOmniFold.cpp:1605-1606), so an exact comparison tells the events of one gate apart.
SEL_VERTEX = ("vtx_reco_x", "vtx_reco_y", "vtx_reco_z")
ANA_VERTEX = "vtx"
SEL_TREES = {"mc": ("mc_signal_reco", "mc_background"), "data": ("data",)}
MANIFEST = {"mc": "{}_MC.txt", "data": "{}_Data.txt"}
# ROOT's TLeaf::GetTypeName for the leaf classes uproot reports (the survey listed types with GetTypeName).
LEAF_TYPES = {"TLeafD": "Double_t", "TLeafI": "Int_t", "TLeafF": "Float_t", "TLeafL": "Long64_t",
              "TLeafS": "Short_t", "TLeafB": "Char_t", "TLeafO": "Bool_t"}
RUN_IN_NAME = re.compile(r"_run(\d{8})_")
# PROTON-G0-O5-AMEND (director, 2026-12-21): the selected set's 1B counts are compared, EXACTLY, with references
# measured here. Data and signal-reco (sim_pass != 0) against the bkgaware 1B event loop on CFS, which carries the plain
# file's data and signal-reco counts (shown for 1A: mp1/receipts/s0_g1_reference_candidates.txt:11-12). Background
# against the merge-completeness JSON, if it survived (AUDIT-FINDINGS-20260820.md:252, :278-279), else NOT CHECKABLE.
BKGAWARE_1B = ("/global/cfs/cdirs/m3246/josephrb/eventloop-5d-bkgaware-preservation-20261101/"
               "runEventLoopOmniFold_5D_1B_universes_full_bkgaware.root")
MERGE_DIR = "/pscratch/sd/j/josephrb/mnv-5d-merge-completeness"
TOP = 3


def scalars(sample):
    return SCALARS + (MC_ONLY_SCALARS if sample == "mc" else ())


def branches(sample):
    return scalars(sample) + LISTS + ARRAYS + tuple(a + "_sz" for a in LISTS + ARRAYS)


def expected_shapes(sample):
    """{branch: shape_of() value} of everything read from an AnaTuple"""
    want = dict.fromkeys(IDENTITY[sample] + branches(sample), "one")
    want.update({b: "var:%s_sz" % b for b in LISTS + ARRAYS})
    return dict(want, **({ANA_VERTEX: "fixed:4"} if sample == "data" else {}))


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


def shape_of(branch):
    """one | var:<count branch> | fixed:<length>, from the file's own description of the branch; no entry is read"""
    leaves = branch.member("fLeaves")
    if len(leaves) != 1 or leaves[0].classname not in LEAF_TYPES:
        return "other:" + ",".join(leaf.classname for leaf in leaves)
    size = int(leaves[0].member("fLen"))
    kind, cap, count = array_shape(branch)
    if kind == "var":
        return "var:" + count + ("" if size == 1 else "*%d" % size)
    return "one" if cap == 1 else "fixed:%d" % cap


def g0_s(emit, open_file, mdir, selset, bkgaware):
    """S lines: every branch whose entries are read below, in every file, against the shape the code expects. All
    differences are written, then one line with the counts. Returns [(mc | data | selset | bkgaware | other, tree,
    branch)] of the differences, "-" where a file can't be read: the other parts run, but grade none of these. "other" is a
    playlist of which only part A reads anything, so nothing is withheld for it."""
    todo = [(s, p, {TREE: expected_shapes(s)}) for s in ("mc", "data") for p in manifest_paths(mdir, FILL_PLAYLIST, s)]
    one = lambda *names: dict.fromkeys(names, "one")  # noqa: E731
    todo.append(("selset", selset, {"mc_signal_reco": one(*IDENTITY["mc"], "sim_pass"),
                                    "mc_background": one(*IDENTITY["mc"]),
                                    "data": one(*IDENTITY["data"], *SEL_VERTEX)}))
    if os.path.isfile(bkgaware):  # absent: its R line says so
        todo.append(("bkgaware", bkgaware, {"mc_signal_reco": one("sim_pass")}))
    others = {}
    for pl, s in ((pl, s) for pl in PLAYLISTS if pl != FILL_PLAYLIST for s in ("mc", "data")):
        try:
            first = manifest_paths(mdir, pl, s)[0]
        except (OSError, ValueError):
            continue  # part A stops at this manifest and says so
        if os.path.isfile(first):  # absent: part A says so
            others[first] = s
    todo += [("other", p, {TREE: expected_shapes(s)}) for p, s in others.items()]
    checked, differ, wrong = 0, [], []
    for where, path, trees in todo:
        got = {}
        try:
            with open_file(path) as fh:
                for t in trees:
                    tree = fh[t]
                    got[t] = {b: shape_of(tree[b]) if b in tree else "MISSING" for b in trees[t]}
        except Exception as exc:
            differ.append((os.path.basename(path), "-", "-", "want=readable", "got=" + one_line(exc)))
            wrong.append((where, "-", "-"))
        for t in got:
            for b, want in trees[t].items():
                g = got[t][b]
                checked += 1
                if g != want:
                    differ.append((os.path.basename(path), t, b, "want=" + want, "got=" + g))
                    wrong.append((where, t, b))
    for d in differ:
        emit("S", *d)
    emit("S", "all", "files=%d" % len(todo), "checked=%d" % checked, "differ=%d" % len(differ))
    return wrong


def g0_a(emit, open_file, mdir, pl, sample):
    first = manifest_paths(mdir, pl, sample)[0]
    present = os.path.isfile(first)
    emit("A", pl, sample, "file", "present" if present else "absent")
    if not present:
        return
    with open_file(first) as fh:
        tree = fh[TREE]
        for b in branches(sample):
            emit("A", pl, sample, "br", b, leaf_type(tree[b]) if b in tree else "MISSING")
        for a in ARRAYS:
            if a in tree:
                kind, cap, count = array_shape(tree[a])
                emit("L", pl, sample, a, "kind=" + kind, "cap=%s" % ("NA" if cap is None else cap),
                     "count=%s" % (count or "NA"))


def ids(cols):
    """one int64 key per row from the three identity columns, refusing values the packing would alias"""
    run, sub, nth = (np.asarray(c, dtype=np.int64) for c in cols)
    for c, bits in ((run, 24), (sub, 16), (nth, 23)):
        if c.size and (c.min() < 0 or c.max() >= (1 << bits)):
            raise ValueError("identity value outside the packed range")
    return (run << 39) | (sub << 23) | nth


def selected(open_file, selset, sample, runs):
    """the selected identities in the given runs, their counts by tree (data; sig_pass and bkg), and the data vertices"""
    wanted = np.asarray(sorted(runs), dtype=np.int64)
    inrun = lambda tab, k: np.isin(np.asarray(tab[k], dtype=np.int64), wanted)  # noqa: E731
    with open_file(selset) as fh:
        if sample == "mc":
            sig = fh["mc_signal_reco"].arrays(list(IDENTITY["mc"]) + ["sim_pass"], library="np")
            bkg = fh["mc_background"].arrays(list(IDENTITY["mc"]), library="np")
            ks = (sig["sim_pass"] != 0) & inrun(sig, "mc_run")
            kb = inrun(bkg, "mc_run")
            cols = [np.concatenate([sig[k][ks], bkg[k][kb]]) for k in IDENTITY["mc"]]
            counts = {"sig_pass": int(ks.sum()), "bkg": int(kb.sum())}
            vertex = None
        else:
            d = fh["data"].arrays(list(IDENTITY["data"] + SEL_VERTEX), library="np")
            kd = inrun(d, "ev_run")
            cols = [d[k][kd] for k in IDENTITY["data"]]
            counts = {"data": int(kd.sum())}
            vertex = np.column_stack([d[k][kd] for k in SEL_VERTEX])
    return ids(cols), counts, vertex


def match_data(sel, sel_vtx, ana, ana_vtx):
    """(the AnaTuple row of each graded selected row, the G counts). A selected row is graded if
    (alone)     its gate has exactly one selected row and exactly one AnaTuple row, or
    (by_vertex) exactly one AnaTuple row of its gate has exactly its vertex, and no other selected row of the gate does.
    A row whose gate the AnaTuple lacks is in U's n_unmatched. Every other row is left out, and counted.
    If no alone row has its AnaTuple row's vertex, the two are not stored alike, and only the alone rows are graded."""
    order = np.argsort(ana, kind="stable")
    lo, hi = (np.searchsorted(ana[order], sel, side=s) for s in ("left", "right"))
    _, inv, per_gate = np.unique(sel, return_inverse=True, return_counts=True)
    in_gate = per_gate[inv]
    same = Counter((k, *v) for k, v in zip(sel.tolist(), sel_vtx.tolist()))
    n = dict.fromkeys(("n_alone", "n_by_vertex", "n_out_no_vertex", "n_out_same_vertex", "n_alone_vtx_differs"), 0)
    alone, by_vertex = [], []
    for i in np.flatnonzero(hi > lo):
        near = order[lo[i]:hi[i]]
        hits = near[(ana_vtx[near] == sel_vtx[i]).all(axis=1)]
        if in_gate[i] == 1 and near.size == 1:
            n["n_alone"] += 1
            n["n_alone_vtx_differs"] += hits.size == 0
            alone.append(near[0])
        elif hits.size == 0:
            n["n_out_no_vertex"] += 1
        elif hits.size > 1 or same[(int(sel[i]), *sel_vtx[i].tolist())] > 1:
            n["n_out_same_vertex"] += 1
        else:
            n["n_by_vertex"] += 1
            by_vertex.append(hits[0])
    if n["n_alone"] and n["n_alone_vtx_differs"] == n["n_alone"]:
        n["n_out_no_vertex"] += n["n_by_vertex"]
        n["n_by_vertex"], by_vertex = 0, []
    return np.asarray(alone + by_vertex, dtype=np.int64), {k: int(v) for k, v in n.items()}


JSON_CAP = 1 << 24  # bytes; a larger merge JSON reads too_large (U5c NOT CHECKABLE)


def json_counts(doc, path=()):
    """(key path, int) for every integer leaf whose path names 1B and mc_background"""
    if isinstance(doc, dict):
        for k, v in doc.items():
            yield from json_counts(v, path + (str(k),))
    elif isinstance(doc, list):
        for i, v in enumerate(doc):
            yield from json_counts(v, path + (str(i),))
    elif type(doc) is int and any("1B" in p for p in path) and any("mc_background" in p for p in path):
        yield "/".join(path), doc


def bkgaware_counts(emit, open_file, bkgaware, wrong):
    """R line: the bkgaware 1B counts (highest tree cycles)"""
    if os.path.isfile(bkgaware):
        if any(where == "bkgaware" for where, _, _ in wrong):
            raise ValueError("another shape than expected (S lines)")
        with open_file(bkgaware) as fh:
            n_data = int(fh["data"].num_entries)
            n_sig = int((fh["mc_signal_reco"]["sim_pass"].array(library="np") != 0).sum())
        emit("R", FILL_PLAYLIST, "bkgaware", "state=present", "sha256=" + sha256_file(bkgaware),
             "data=%d" % n_data, "sig_pass=%d" % n_sig)
    else:
        emit("R", FILL_PLAYLIST, "bkgaware", "state=absent", "sha256=NA", "data=NA", "sig_pass=NA")


def merge_json(emit, merge_dir):
    """R line: the merge-completeness JSON's 1B background"""
    state, sha, bkg, where = "absent", "NA", "NA", "NA"
    if os.path.isdir(merge_dir):
        names = sorted(n for n in os.listdir(merge_dir)
                       if n.endswith(".json") and os.path.isfile(os.path.join(merge_dir, n)))
        state = "ambiguous:%d_json" % len(names) if names else "absent"
        if len(names) == 1:
            where = os.path.join(merge_dir, names[0])
            sha = sha256_file(where)
            with open(where, "rb") as fh:
                raw = fh.read(JSON_CAP + 1)
            if len(raw) > JSON_CAP:
                state = "too_large"
            else:
                hits = list(json_counts(json.loads(raw.decode("utf-8"))))
                if len(hits) == 1:
                    state, bkg = "found", str(hits[0][1])
                else:
                    state = "ambiguous:%d_counts" % len(hits)
    emit("R", FILL_PLAYLIST, "mergejson", "state=" + state, "sha256=" + sha, "bkg=" + bkg, "file=" + where)


# The generator inputs' HPSS copy (read_g0.HPSS_TAR; limitation-resolver, 2026-12-21). Compute nodes cannot reach
# HPSS, so the login step runs `hsi -q "ls -l <the tar's directory>"` before the sbatch (the 12-06 package's form,
# eavail139_a9_hpss.sh:156, whose output is "<dir>:" then one row per file by basename: receipt hpss-stdout.txt:83-84)
# and leaves the raw output, ending in one hsi_rc=<int> line, in the witness root; the job turns it into the H line.
HPSS_TAR = "/home/j/josephrb/mnv-eav139-a9-hpss-20261206/eav139-a9-raw-20261206d.tar"
HSI_ROW = re.compile(r"^-[-rwxsStT]{9}\s+\d+\s+\S+\s+\S+\s+(\d+)\s+\S+\s+\d+\s+\S+\s+(\S+)$")
HSI_ABSENT = re.compile(r"No such file or directory|HPSS_ENOENT")


def g0_d(emit, generators):
    """D lines: each listed generator input's existence, size and mtime. The ONLY touch of a listed path is the one
    os.lstat below (cov2d: atime-evidence paths): nothing is opened, read or listed, and no symlink is followed, so a
    symlink is not a regular file and stops D"""
    with open(generators, encoding="utf-8") as fh:
        rows = [l.rstrip("\n").split("\t") for l in fh if l.strip() and not l.startswith("#")]
    for row in rows:
        if len(row) != 2 or not row[1].startswith("/"):
            raise ValueError("generator list row %r is not label<TAB>absolute path" % (row,))
        label, path = row
        try:
            st = os.lstat(path)
        except FileNotFoundError:
            emit("D", label, path, "absent", "size=NA", "mtime=NA")
            continue
        if not stat.S_ISREG(st.st_mode):
            raise ValueError("generator input %s is not a regular file (lstat: a symlink is not followed)" % path)
        emit("D", label, path, "present", "size=%d" % st.st_size, "mtime=%d" % int(st.st_mtime))


def g0_h(emit, hsi):
    """the H line from the login step's raw `hsi -q ls -l HPSS_TAR` output; unreadable output writes no H line"""
    with open(hsi, encoding="utf-8", errors="replace") as fh:
        lines = [l.rstrip("\n") for l in fh.read(1 << 16).splitlines()]
    rcs = [l for l in lines if l.startswith("hsi_rc=")]
    if len(rcs) != 1 or lines[-1] != rcs[0] or not re.fullmatch(r"hsi_rc=\d+", rcs[0]):
        raise ValueError("the hsi output does not end in exactly one hsi_rc= line")
    rc = int(rcs[0][7:])
    rows = [m for m in (HSI_ROW.match(l) for l in lines) if m and m.group(2) == os.path.basename(HPSS_TAR)]
    header = lines.count(os.path.dirname(HPSS_TAR) + ":") == 1
    if rc == 0 and header and len(rows) == 1:
        emit("H", HPSS_TAR, "present", "size=%s" % rows[0].group(1))
    elif (rc == 0 and header and not rows) or (rc != 0 and not rows and any(HSI_ABSENT.search(l) for l in lines)):
        emit("H", HPSS_TAR, "absent", "size=NA")
    else:
        raise ValueError("the hsi output is neither one listing row with rc 0 nor an absence (rc %d, rows %d)"
                         % (rc, len(rows)))


def one_line(exc):
    return ("%s: %s" % (type(exc).__name__, " ".join(str(exc).split())))[:300]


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


def list_row(lists, sz):
    """one list per event: how many entries, stored length against _sz, then scalar_row over all the entries"""
    import awkward as ak
    stored = ak.to_numpy(ak.num(lists, axis=1))
    vals = ak.to_numpy(ak.flatten(lists, axis=1))
    return ["n_sel=%d" % sz.size, "n_values=%d" % vals.size, "n_len_mismatch=%d" % int((stored != sz).sum()),
            "sz_hist=" + sz_hist(sz)] + scalar_row(vals)[1:]


def g0_fill(emit, attempt, open_file, mdir, selset, sha, sample, wrong):
    """R, U, G, B, V and C of one sample. What the match needs stops the sample; anything else stops only its own line.
    A branch in `wrong` (g0_s) gets no line, even if it could be read: a count of it could look like an unfilled branch."""
    import awkward as ak
    match = IDENTITY[sample] + ((ANA_VERTEX,) if sample == "data" else ())
    mine = {b for where, _, b in wrong if where == sample}
    if mine & {"-", *match} or any(where == "selset" and t in ("-",) + SEL_TREES[sample] for where, t, _ in wrong):
        raise ValueError("what the match needs has another shape than expected (S lines)")

    def refuse():
        raise ValueError("another shape than expected (S lines)")

    for b in sorted(mine):
        attempt("%s %s" % (sample, b), refuse)
    paths = manifest_paths(mdir, FILL_PLAYLIST, sample)
    runs = set()
    for p in paths:
        m = RUN_IN_NAME.search(os.path.basename(p))
        if not m:
            raise ValueError("no run number in %s" % p)
        runs.add(int(m.group(1)))
    sel, counts, sel_vtx = selected(open_file, selset, sample, runs)
    emit("R", FILL_PLAYLIST, "selset_" + sample, *("%s=%d" % kv for kv in sorted(counts.items())))
    parts = {k: [] for k in match + branches(sample)}
    failed = set(mine)

    def read(tree, k):
        parts[k].append(tree[k].array(library="ak"))

    for p in paths:
        with open_file(p) as fh:
            tree = fh[TREE]
            for k in match:
                read(tree, k)
            for k in branches(sample):
                if k not in failed and not attempt("%s read %s" % (sample, k), lambda: read(tree, k)):  # noqa: B023
                    failed.add(k)

    def col(k):
        return ak.concatenate(parts[k])

    key = ids([ak.to_numpy(col(k)) for k in IDENTITY[sample]])
    order = np.argsort(key, kind="stable")
    skey = key[order]
    n_dup_ana = int((skey[1:] == skey[:-1]).sum())
    n_dup_sel = int(sel.size - np.unique(sel).size)
    pos = np.searchsorted(skey, sel)
    hit = (pos < skey.size) & (skey[np.minimum(pos, skey.size - 1)] == sel)
    rows = order[pos[hit]]
    emit("U", FILL_PLAYLIST, sample, "n_sel=%d" % sel.size, "n_dup_sel=%d" % n_dup_sel,
         "n_dup_anatuple=%d" % n_dup_ana, "n_unmatched=%d" % int((~hit).sum()), "dump_sha256=" + sha(selset))
    if sample == "data":
        ana_vtx = ak.to_numpy(ak.to_regular(col(ANA_VERTEX), axis=1))[:, :3]
        rows, how = match_data(sel, sel_vtx, key, ana_vtx)
        emit("G", FILL_PLAYLIST, sample, *("%s=%d" % kv for kv in how.items()))

    def sizes(a):
        return ak.to_numpy(col(a + "_sz"))[rows]

    def b_line(b):
        emit("B", FILL_PLAYLIST, sample, b, *scalar_row(ak.to_numpy(col(b))[rows]))

    def v_line(b):
        emit("V", FILL_PLAYLIST, sample, b, *list_row(col(b)[rows], sizes(b)))

    lens = {}

    def lengths(a):
        stored, sz = ak.to_numpy(ak.num(col(a)[rows], axis=1)), sizes(a)
        lens[a] = (stored, stored != sz, sz)

    for names, line in ((scalars(sample), b_line), (LISTS, v_line), (ARRAYS, lengths)):
        for b in names:
            if not failed & {b, b + "_sz"}:
                attempt("%s %s" % (sample, b), lambda: line(b))  # noqa: B023
    cross = np.zeros(rows.size, bool)
    for a in lens:  # an array that could not be read has no C line, so the reader reads INCOMPLETE
        cross |= lens[a][0] != next(iter(lens.values()))[0]
    for a, (_, bad, sz) in lens.items():
        emit("C", FILL_PLAYLIST, sample, a, "n_sel=%d" % rows.size, "n_len_mismatch=%d" % int(bad.sum()),
             "n_cross_mismatch=%d" % int(cross.sum()), "sz_hist=" + sz_hist(sz))


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 22), b""):
            h.update(block)
    return h.hexdigest()


def produce(out, mdir, selset, open_file, now=None, bkgaware=BKGAWARE_1B, merge_dir=MERGE_DIR, generators=None,
            hsi=None):
    stamp = now or datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    with open(out, "x", encoding="utf-8") as fh:  # "x": never over an existing file
        def emit(*fields):
            fh.write("\t".join(str(f) for f in fields) + "\n")
            fh.flush()
        fh.write("== G0-OUT v1 %s\n" % stamp)
        failures = []

        def attempt(name, step):
            """run one step; if it fails, say so and go on. The reader reads INCOMPLETE for what is missing."""
            try:
                step()
                return True
            except Exception as exc:
                fh.write("# producer stopped (%s): %s\n" % (name, one_line(exc)))
                fh.flush()
                failures.append(name)
                return False

        sha = functools.lru_cache(maxsize=None)(sha256_file)  # the selected set is 113 GB: hashed once
        wrong = [(where, "-", "-") for where in ("mc", "data", "selset", "bkgaware")]  # stays if S itself fails

        def shapes():
            wrong[:] = g0_s(emit, open_file, mdir, selset, bkgaware)

        attempt("S", shapes)
        for pl in PLAYLISTS:
            for sample in ("mc", "data"):
                attempt("A %s %s" % (pl, sample), lambda: g0_a(emit, open_file, mdir, pl, sample))  # noqa: B023
        for sample in ("mc", "data"):
            attempt("fill %s" % sample,
                    lambda: g0_fill(emit, attempt, open_file, mdir, selset, sha, sample, wrong))  # noqa: B023
        attempt("R bkgaware", lambda: bkgaware_counts(emit, open_file, bkgaware, wrong))
        attempt("R mergejson", lambda: merge_json(emit, merge_dir))
        if generators is not None:
            attempt("D", lambda: g0_d(emit, generators))
        if hsi is not None:
            attempt("H", lambda: g0_h(emit, hsi))
        rc = 1 if failures else 0
        fh.write("== G0-END rc=%d\n" % rc)
    return rc


def main(argv):
    args = dict(zip(argv[0::2], argv[1::2]))
    if len(argv) != 10 or sorted(args) != ["--generators", "--hsi", "--manifests", "--out", "--selset"]:
        print("usage: g0_produce.py --manifests DIR --selset FILE --generators LIST --hsi HSI --out OUT",
              file=sys.stderr)
        return 2
    import uproot
    return produce(args["--out"], args["--manifests"], args["--selset"], uproot.open,
                   generators=args["--generators"], hsi=args["--hsi"])


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
