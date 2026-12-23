"""G0 reader, DRAFT: grades a G0 OUT file against G0-DECLARATION-DRAFT.md section 3. Local only: no network, no NERSC.

The OUT format below is the one g0_produce.py emits.
Fields are tab-separated. Line order is free, except that BEGIN comes first and END comes last. Lines starting with
"#" are the producer's notes and are skipped.

  == G0-OUT v1 <UTC>
  S  <file> <tree> <branch> want=<shape> got=<shape|MISSING|error>  (one per difference; a file that can't be read has - -)
  S  all files=<int> checked=<int> differ=<int>                     (one line, last of the S lines)
  A  <pl> <mc|data> file  <present|absent>
  A  <pl> <mc|data> br    <branch> <type|MISSING>
  U  <pl> <mc|data> n_sel=<int> n_dup_sel=<int> n_dup_anatuple=<int> n_unmatched=<int> dump_sha256=<64 hex>
  G  <pl> data n_alone=<int> n_by_vertex=<int> n_out_no_vertex=<int> n_out_same_vertex=<int> n_alone_vtx_differs=<int>
  B  <pl> <mc|data> <branch> n_sel=<int> n_nonfinite=<int> n_distinct=<int> top=<v:c,...> min=<num|NA> max=<num|NA>
  V  <pl> <mc|data> <list>   n_sel=<int> n_values=<int> n_len_mismatch=<int> sz_hist=<as C> n_nonfinite=<int>
                             n_distinct=<int> top=<v:c,...> min=<num|NA> max=<num|NA>
  L  <pl> <mc|data> <array>  kind=<var|fixed> cap=<int|NA> count=<branch|NA>          (reported, not graded)
  C  <pl> <mc|data> <array>  n_sel=<int> n_len_mismatch=<int> n_cross_mismatch=<int> sz_hist=0:<i>,1:<i>,2:<i>,3+:<i>
  D  <label> <path> <present|absent> size=<int|NA> mtime=<int|NA>
  R  1B selset_mc   bkg=<int> sig_pass=<int>                       (the selected set's 1B counts by tree)
  R  1B selset_data data=<int>
  R  1B bkgaware    state=<present|absent> sha256=<hex|NA> data=<int|NA> sig_pass=<int|NA>
  R  1B mergejson   state=<found|absent|ambiguous:...> sha256=<hex|NA> bkg=<int|NA> file=<path|NA>
  H  <hpss tar path> <present|absent> size=<int|NA>                (one line: `hsi -q ls -l` of HPSS_TAR)
  == G0-END rc=<int>

In B, V and C lines n_sel is the number of graded rows: U's n_sel for MC, G's n_alone + n_by_vertex for data. A V line
is one list per row; from n_values on, its numbers are taken over all entries of all the lists.

Verdict lines are printed one per check: "G0-A PASS|STOP <reason>". The final line is
"G0 VERDICT PASS|STOP|INCOMPLETE". The process exits 0 on PASS, 1 on STOP and 2 on INCOMPLETE or a malformed file.

Every STOP reason item starts with the ID of its rule in STOP_RULES, which is the declaration's section 3a table.

usage: python3 -I -B read_g0.py OUT [--generators LIST.tsv]
  LIST.tsv: one "label<TAB>path" row per generator input, from limitation-resolver (G0-D). Without it, G0-D is
  INCOMPLETE.
"""
import math
import re
import sys

# The generator inputs' HPSS copy (limitation-resolver, 2026-12-21): the tar written and read back on 12-06,
# v2-20261130/eavail139/scoping-order3/hpss/receipts/hpss-20261206d/hpss-stdout.txt:1 (path) and :84 (size).
# The R lines g0_produce.py writes, each with exactly these keys in this order.
R_NAMES = {"selset_mc": ("bkg", "sig_pass"), "selset_data": ("data",),
           "bkgaware": ("state", "sha256", "data", "sig_pass"), "mergejson": ("state", "sha256", "bkg", "file")}
G_KEYS = ("n_alone", "n_by_vertex", "n_out_no_vertex", "n_out_same_vertex", "n_alone_vtx_differs")
HPSS_TAR = "/home/j/josephrb/mnv-eav139-a9-hpss-20261206/eav139-a9-raw-20261206d.tar"
HPSS_TAR_SIZE = 7463485440

# 3d-unfolding/sbatch_evloop_array_3d.sh:26 (checked in citations.tsv)
PLAYLISTS = ("1A", "1B", "1C", "1D", "1E", "1F", "1G", "1L", "1M", "1N", "1O", "1P")
FILL_PLAYLIST = "1B"
SAMPLES = ("mc", "data")

# Section 2 of the declaration. Names and types were read from branches_fhc_{mc,data}_1B.json.
SCALARS = {
    "MasterAnaDev_proton_score": "Double_t", "MasterAnaDev_proton_score1": "Double_t",
    "MasterAnaDev_proton_score2": "Double_t", "MasterAnaDev_proton_T_fromdEdx": "Double_t",
    "MasterAnaDev_proton_P_fromdEdx": "Double_t", "MasterAnaDev_proton_theta": "Double_t",
    "MasterAnaDev_proton_calib_energy": "Double_t", "MasterAnaDev_proton_prongType": "Int_t",
    "VertexTrackMultiplicity": "Int_t", "multiplicity": "Int_t",
}
LISTS = {"MasterAnaDev_BlobNTracks": "Int_t"}  # one list per event, with its own _sz
MC_ONLY_SCALARS = {"truth_N_proton": "Int_t"}
ARRAYS = {
    "MasterAnaDev_sec_protons_proton_scores": "Double_t", "MasterAnaDev_sec_protons_proton_scores1": "Double_t",
    "MasterAnaDev_sec_protons_T_fromdEdx": "Double_t", "MasterAnaDev_sec_protons_prongType": "Int_t",
}


def expected_branches(sample):
    """the branch -> type map that G0-A requires for one sample"""
    out = dict(SCALARS)
    if sample == "mc":
        out.update(MC_ONLY_SCALARS)
    for a, t in {**LISTS, **ARRAYS}.items():
        out[a] = t
        out[a + "_sz"] = "Int_t"
    return out


def scalars_for(sample):
    return dict(SCALARS, **(MC_ONLY_SCALARS if sample == "mc" else {}))


class Malformed(Exception):
    pass


KV = re.compile(r"^([a-z_0-9+]+)=(.*)$")
INT = re.compile(r"^(0|[1-9][0-9]*)$")
HEX64 = re.compile(r"^[0-9a-f]{64}$")


def kv(fields, keys):
    """parse key=value fields and require exactly these keys, in this order"""
    if len(fields) != len(keys):
        raise Malformed("want %d key=value fields, got %d" % (len(keys), len(fields)))
    d = {}
    for f, k in zip(fields, keys):
        m = KV.match(f)
        if not m or m.group(1) != k:
            raise Malformed("want %s=, got %r" % (k, f))
        d[k] = m.group(2)
    return d


def nat(s, what):
    if not INT.match(s):
        raise Malformed("%s is not a non-negative integer: %r" % (what, s))
    return int(s)


def num(s, what):
    if s == "NA":
        return None
    try:
        v = float(s)
    except ValueError:
        raise Malformed("%s is not a number: %r" % (what, s))
    if not math.isfinite(v):
        raise Malformed("%s is not finite: %r" % (what, s))
    return v


def top_counts(text):
    out = []
    for item in text.split(",") if text else []:
        v, _, c = item.rpartition(":")
        out.append((v, nat(c, "top count")))
    return out


def size_hist(text):
    hist = text.split(",")
    if [h.split(":")[0] for h in hist] != ["0", "1", "2", "3+"]:
        raise Malformed("sz_hist bins")
    return [nat(h.split(":", 1)[1], "sz_hist") for h in hist]


def parse(text):
    lines = text.split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    if not lines or not re.match(r"^== G0-OUT v1 \S+$", lines[0]):
        raise Malformed("first line is not '== G0-OUT v1 <UTC>'")
    m = re.match(r"^== G0-END rc=(-?[0-9]+)$", lines[-1]) if len(lines) > 1 else None
    if not m:
        raise Malformed("last line is not '== G0-END rc=<int>'")
    rec = {"rc": int(m.group(1)), "S": {}, "S_all": None, "A_file": {}, "A_br": {}, "L": {}, "U": {}, "G": None,
           "B": {}, "V": {}, "C": {}, "D": {}, "H": None, "R": {}}
    for n, line in enumerate(lines[1:-1], 2):
        if line.startswith("#"):  # the producer's own note (e.g. why it stopped); never graded
            continue
        f = line.split("\t")
        tag = f[0]
        try:
            if tag in "ABCLUV" and len(tag) == 1:
                if len(f) < 3 or f[1] not in PLAYLISTS or f[2] not in SAMPLES:
                    raise Malformed("bad playlist or sample")
                key = (f[1], f[2])
            if tag == "S" and len(f) == 5 and f[1] == "all":
                if rec["S_all"] is not None:
                    raise Malformed("a second S all line")
                rec["S_all"] = {k: nat(v, k) for k, v in kv(f[2:], ("files", "checked", "differ")).items()}
            elif tag == "S" and len(f) == 6:
                put(rec["S"], tuple(f[1:4]), kv(f[4:], ("want", "got")))
            elif tag == "A" and len(f) == 5 and f[3] == "file":
                if f[4] not in ("present", "absent"):
                    raise Malformed("file state")
                put(rec["A_file"], key, f[4])
            elif tag == "A" and len(f) == 6 and f[3] == "br":
                put(rec["A_br"], key + (f[4],), f[5])
            elif tag == "L":  # array shape, reported only: kind=var|fixed cap=<int|NA> count=<branch|NA>
                d = kv(f[4:], ("kind", "cap", "count"))
                if d["kind"] not in ("var", "fixed"):
                    raise Malformed("array kind")
                put(rec["L"], key + (f[3],), d)
            elif tag == "U":
                d = kv(f[3:], ("n_sel", "n_dup_sel", "n_dup_anatuple", "n_unmatched", "dump_sha256"))
                if not HEX64.match(d["dump_sha256"]):
                    raise Malformed("dump_sha256")
                put(rec["U"], key, {k: (d[k] if k == "dump_sha256" else nat(d[k], k)) for k in d})
            elif tag == "G":  # how the data rows were matched; one line, data only
                if f[1:3] != [FILL_PLAYLIST, "data"] or rec["G"] is not None:
                    raise Malformed("G playlist or sample, or a second G line")
                rec["G"] = {k: nat(v, k) for k, v in kv(f[3:], G_KEYS).items()}
            elif tag == "B":
                d = kv(f[4:], ("n_sel", "n_nonfinite", "n_distinct", "top", "min", "max"))
                put(rec["B"], key + (f[3],), {
                    "n_sel": nat(d["n_sel"], "n_sel"), "n_nonfinite": nat(d["n_nonfinite"], "n_nonfinite"),
                    "n_distinct": nat(d["n_distinct"], "n_distinct"), "top": top_counts(d["top"]),
                    "min": num(d["min"], "min"), "max": num(d["max"], "max")})
            elif tag == "V":
                ints = ("n_sel", "n_values", "n_len_mismatch", "n_nonfinite", "n_distinct")
                d = kv(f[4:], ints[:3] + ("sz_hist",) + ints[3:] + ("top", "min", "max"))
                put(rec["V"], key + (f[3],), {
                    **{k: nat(d[k], k) for k in ints}, "sz_hist": size_hist(d["sz_hist"]), "top": top_counts(d["top"]),
                    "min": num(d["min"], "min"), "max": num(d["max"], "max")})
            elif tag == "C":
                d = kv(f[4:], ("n_sel", "n_len_mismatch", "n_cross_mismatch", "sz_hist"))
                put(rec["C"], key + (f[3],), {
                    "n_sel": nat(d["n_sel"], "n_sel"), "n_len_mismatch": nat(d["n_len_mismatch"], "n_len_mismatch"),
                    "n_cross_mismatch": nat(d["n_cross_mismatch"], "n_cross_mismatch"),
                    "sz_hist": size_hist(d["sz_hist"])})
            elif tag == "R" and len(f) >= 4:  # count references (PROTON-G0-O5-AMEND): R <pl> <name> key=value...
                if f[1] != FILL_PLAYLIST or f[2] not in R_NAMES:
                    raise Malformed("R playlist or name")
                d = kv(f[3:], R_NAMES[f[2]])
                put(rec["R"], f[2], d)
            elif tag == "H" and len(f) == 4:
                if f[2] not in ("present", "absent") or rec["H"] is not None:
                    raise Malformed("H state, or a second H line")
                d = kv(f[3:], ("size",))
                rec["H"] = {"path": f[1], "state": f[2], "size": None if d["size"] == "NA" else nat(d["size"], "size")}
            elif tag == "D" and len(f) == 6:
                if f[3] not in ("present", "absent"):
                    raise Malformed("D state")
                d = kv(f[4:], ("size", "mtime"))
                put(rec["D"], f[1], {"path": f[2], "state": f[3]})
            else:
                raise Malformed("unknown line")
        except Malformed as e:
            raise Malformed("line %d: %s: %r" % (n, e, line))
    return rec


def put(d, key, val):
    if key in d:
        raise Malformed("duplicate record %r" % (key,))
    d[key] = val


# The STOP rules, one per row of the declaration's section 3a table. test_read_g0.py requires the declaration's table,
# this map and its own table of planted cases to name exactly the same IDs, each with the same check.
STOP_RULES = {
    "A1": ("G0-A", "an input file is absent"),
    "A2": ("G0-A", "a branch of section 2 is missing"),
    "A3": ("G0-A", "a branch's type differs from the survey"),
    "A4": ("G0-A", "a branch row that section 2 does not list for that sample"),
    "U1": ("G0-U", "no selected events for a sample"),
    "U2": ("G0-U", "a duplicate identity among the selected MC events"),
    "U3": ("G0-U", "a duplicate identity in the MC AnaTuple"),
    "U4": ("G0-U", "a selected identity not found in the AnaTuple"),
    "U5a": ("G0-U", "the selected set's 1B data rows differ from the bkgaware 1B data rows"),
    "U5b": ("G0-U", "the selected set's 1B sim_pass signal-reco rows are fewer than the bkgaware 1B ones"),
    "U5c": ("G0-U", "the selected set's 1B background rows exceed the merge-completeness JSON's 1B count"),
    "U6": ("G0-U", "fewer than a quarter of the selected data rows can be graded"),
    "U7": ("G0-U", "some data rows alone in their gate have their AnaTuple row's vertex, and more than 1% do not"),
    "B1": ("G0-B", "a non-finite value"),
    "B2": ("G0-B", "one value on every selected event"),
    "B3": ("G0-B", "a row inconsistent with itself or with G0-U"),
    "B4": ("G0-B", "a list branch without any entry in the graded events"),
    "C1": ("G0-C", "a var array's stored length differs from its _sz, or a fixed array's _sz is outside 0..capacity"),
    "C2": ("G0-C", "the secondary-candidate arrays differ in length"),
    "C3": ("G0-C", "a row inconsistent with itself or with G0-U"),
    "D1": ("G0-D", "the rows do not match limitation-resolver's list"),
}


def grade(rec, generators):
    """returns [(check, PASS|STOP|INCOMPLETE|CARRY, reason)] in the order S, A, U, B, C, D. Every STOP reason item starts
    with its STOP_RULES ID."""
    out = []
    # G0-S: every branch has the shape the producer reads it with. Not a STOP: a difference is the program's fault, or a
    # file's, and says nothing about whether a branch is filled
    a, n = rec["S_all"], len(rec["S"])
    if a is None:
        out.append(("G0-S", "INCOMPLETE", "the shapes were not compared"))
    elif a["differ"] or n or not a["checked"]:
        out.append(("G0-S", "INCOMPLETE", "%d of %d branch shapes in %d files differ from the expected ones (%d lines): %s" % (
            a["differ"], a["checked"], a["files"], n,
            "; ".join("%s %s %s want %s got %s" % (*k, v["want"], v["got"]) for k, v in list(rec["S"].items())[:20]))))
    else:
        out.append(("G0-S", "PASS", "%d branch shapes in %d files" % (a["checked"], a["files"])))

    # G0-A: every playlist, both samples, every file present, every branch with its type
    probs, missing = [], []
    for pl in PLAYLISTS:
        for s in SAMPLES:
            st = rec["A_file"].get((pl, s))
            if st is None:
                missing.append("%s/%s file" % (pl, s))
                continue
            if st == "absent":
                probs.append("A1 %s/%s file absent" % (pl, s))
                continue
            for b, t in expected_branches(s).items():
                got = rec["A_br"].get((pl, s, b))
                if got is None:
                    missing.append("%s/%s %s" % (pl, s, b))
                elif got == "MISSING":
                    probs.append("A2 %s/%s %s missing" % (pl, s, b))
                elif got != t:
                    probs.append("A3 %s/%s %s %s (want %s)" % (pl, s, b, got, t))
    extra = sorted(k for k in rec["A_br"] if k[2] not in expected_branches(k[1]))
    if extra:
        probs.append("A4 unlisted branch rows %d, first %s/%s %s" % ((len(extra),) + extra[0]))
    out.append(verdict("G0-A", probs, missing))
    if out[-1][1] == "STOP":
        out.append(("G0", "STOP", "G0-A stopped; nothing else is graded"))
        return out

    # identity match (section 4, design iii): one U row per sample on the fill playlist
    probs, missing = [], []
    for s in SAMPLES:
        u = rec["U"].get((FILL_PLAYLIST, s))
        if u is None:
            missing.append("U %s" % s)
            continue
        if u["n_sel"] == 0:
            probs.append("U1 %s n_sel=0" % s)
        for rid, k in (("U2", "n_dup_sel"), ("U3", "n_dup_anatuple"), ("U4", "n_unmatched")):
            if u[k] and (rid == "U4" or s == "mc"):  # a data identity names a gate, which may hold several events
                probs.append("%s %s %s=%d" % (rid, s, k, u[k]))
    # U5 (PROTON-G0-O5-AMEND, as amended by -AMEND-2 on 2026-12-21): references measured in the same job.
    # U5a data rows EXACT. The selected set is the FPS product, whose truth phase space drops the muon cuts
    # (runEventLoopOmniFold.cpp:1722-1741), so reco-selected out-of-acceptance CC events move from mc_background into
    # mc_signal_reco (:1182-1198, :1454-1456). With the reco selection unchanged, v2's signal rows are a subset of
    # FPS's and FPS's background rows a subset of v2's: U5b FPS sig >= bkgaware sig, U5c FPS bkg <= plain bkg. Both
    # differences, and the union difference FPS (sig+bkg) - (bkgaware sig + plain bkg), are reported, never graded.
    notes, reports = [], []
    g, ud = rec["G"], rec["U"].get((FILL_PLAYLIST, "data"))
    graded = {s: rec["U"][(FILL_PLAYLIST, s)]["n_sel"] for s in SAMPLES if (FILL_PLAYLIST, s) in rec["U"]}
    if g is None:
        missing.append("G data")
        graded.pop("data", None)
    elif ud is not None:
        graded["data"] = g["n_alone"] + g["n_by_vertex"]
        left_out = g["n_out_no_vertex"] + g["n_out_same_vertex"]
        if graded["data"] + left_out + ud["n_unmatched"] != ud["n_sel"] or g["n_alone_vtx_differs"] > g["n_alone"] or \
                (ud["n_dup_sel"] and g["n_alone"] >= ud["n_sel"] - ud["n_dup_sel"]):
            missing.append("G data does not add up with U data (inconsistent rows)")
        if g["n_alone"] and g["n_alone_vtx_differs"] == g["n_alone"] and g["n_by_vertex"]:
            missing.append("G data has rows matched by vertex although no vertex agrees (inconsistent rows)")
        if g["n_alone_vtx_differs"] < g["n_alone"] and 100 * g["n_alone_vtx_differs"] > g["n_alone"]:
            probs.append("U7 data %d of %d rows alone in their gate have another vertex"
                         % (g["n_alone_vtx_differs"], g["n_alone"]))
        if 4 * graded["data"] < ud["n_sel"]:
            probs.append("U6 data %d of %d selected rows can be graded" % (graded["data"], ud["n_sel"]))
        reports.append("data rows graded %d of %d (%.1f%%): alone in their gate %d (another vertex in %d), "
                       "by vertex %d; left out: no equal vertex %d, vertex not unique %d" % (
                           graded["data"], ud["n_sel"], 100.0 * graded["data"] / max(ud["n_sel"], 1), g["n_alone"],
                           g["n_alone_vtx_differs"], g["n_by_vertex"], g["n_out_no_vertex"], g["n_out_same_vertex"]))
    sm, sd, bk, mj = (rec["R"].get(k) for k in ("selset_mc", "selset_data", "bkgaware", "mergejson"))
    if sm is None or sd is None or bk is None or mj is None:
        missing.append("U5: an R line (selset_mc, selset_data, bkgaware, mergejson)")
    elif bk["state"] != "present":
        missing.append("U5a/U5b: the bkgaware 1B reference is %s" % bk["state"])
    else:
        if nat(sd["data"], "U5a") != nat(bk["data"], "U5a"):
            probs.append("U5a 1B data rows %s, bkgaware %s" % (sd["data"], bk["data"]))
        d_sig = nat(sm["sig_pass"], "U5b") - nat(bk["sig_pass"], "U5b")
        reports.append("FPS - bkgaware sim_pass signal-reco rows = %+d" % d_sig)
        if d_sig < 0:
            probs.append("U5b 1B sim_pass signal-reco rows %s, fewer than bkgaware %s" % (sm["sig_pass"], bk["sig_pass"]))
        if sm is not None and (FILL_PLAYLIST, "mc") in rec["U"] and \
                nat(sm["sig_pass"], "sig_pass") + nat(sm["bkg"], "bkg") != rec["U"][(FILL_PLAYLIST, "mc")]["n_sel"]:
            missing.append("R selset_mc sig_pass + bkg is not U's mc n_sel (inconsistent rows)")
        if sd is not None and (FILL_PLAYLIST, "data") in rec["U"] and \
                nat(sd["data"], "data") != rec["U"][(FILL_PLAYLIST, "data")]["n_sel"]:
            missing.append("R selset_data data is not U's data n_sel (inconsistent rows)")
    if mj is not None:
        if mj["state"] == "found":
            if sm is not None:
                d_bkg = nat(sm["bkg"], "U5c") - nat(mj["bkg"], "U5c")
                reports.append("FPS - plain background rows = %+d" % d_bkg)
                if d_bkg > 0:
                    probs.append("U5c 1B background rows %s, more than the merge-completeness JSON's %s"
                                 % (sm["bkg"], mj["bkg"]))
                if bk is not None and bk["state"] == "present":
                    reports.append("union FPS (sig+bkg) - (bkgaware sig + plain bkg) = %+d" % (
                        nat(sm["sig_pass"], "sig_pass") + nat(sm["bkg"], "bkg")
                        - nat(bk["sig_pass"], "sig_pass") - nat(mj["bkg"], "bkg")))
        else:
            notes.append("U5c NOT CHECKABLE (merge-completeness JSON %s); declared as a limit" % mj["state"])
    out.append(verdict("G0-U", probs, missing))
    if out[-1][1] == "PASS" and notes:
        out[-1] = ("G0-U", "PASS", "; ".join(notes))
    if reports:  # REPORT rows never gate: overall() reads only STOP and INCOMPLETE
        out.append(("G0-U-REPORT", "REPORT", "; ".join(reports)))

    # G0-B: fill of the scalars and of the lists' entries. A list without any entry has nothing else to grade (B4)
    def fill(s, b, r, n, over):
        if r["n_nonfinite"]:
            probs.append("B1 %s %s n_nonfinite=%d" % (s, b, r["n_nonfinite"]))
        if r["n_distinct"] <= 1:
            probs.append("B2 %s %s constant (n_distinct=%d)" % (s, b, r["n_distinct"]))
        if not r["top"] or sum(c for _, c in r["top"]) > n:
            probs.append("B3 %s %s top counts inconsistent" % (s, b))
        elif r["top"][0][1] == n:
            probs.append("B2 %s %s one value on every %s" % (s, b, over))

    probs, missing = [], []
    for s in SAMPLES:
        for b in scalars_for(s):
            r = rec["B"].get((FILL_PLAYLIST, s, b))
            if r is None:
                missing.append("B %s %s" % (s, b))
                continue
            if s in graded and r["n_sel"] != graded[s]:
                probs.append("B3 %s %s n_sel=%d, graded rows %d" % (s, b, r["n_sel"], graded[s]))
            fill(s, b, r, r["n_sel"], "event")
        for b in LISTS:
            r = rec["V"].get((FILL_PLAYLIST, s, b))
            if r is None:
                missing.append("V %s %s" % (s, b))
                continue
            if s in graded and r["n_sel"] != graded[s]:
                probs.append("B3 %s %s n_sel=%d, graded rows %d" % (s, b, r["n_sel"], graded[s]))
            _, one, two, more = r["sz_hist"]
            least = one + 2 * two + 3 * more
            if not r["n_len_mismatch"] and (r["n_values"] < least or (not more and r["n_values"] != least)):
                probs.append("B3 %s %s n_values=%d does not fit its lengths" % (s, b, r["n_values"]))
            elif r["n_values"] == 0:
                probs.append("B4 %s %s no entry in any of %d events" % (s, b, r["n_sel"]))
            else:
                fill(s, b, r, r["n_values"], "entry")
    out.append(verdict("G0-B", probs, missing))

    # G0-C: array lengths
    probs, missing = [], []
    for s in SAMPLES:
        for a in ARRAYS:
            r = rec["C"].get((FILL_PLAYLIST, s, a))
            if r is None:
                missing.append("C %s %s" % (s, a))
                continue
            if s in graded and r["n_sel"] != graded[s]:
                probs.append("C3 %s %s n_sel=%d, graded rows %d" % (s, a, r["n_sel"], graded[s]))
            if sum(r["sz_hist"]) != r["n_sel"]:
                probs.append("C3 %s %s sz_hist sums to %d, n_sel %d" % (s, a, sum(r["sz_hist"]), r["n_sel"]))
            for rid, k in (("C1", "n_len_mismatch"), ("C2", "n_cross_mismatch")):
                if r[k]:
                    probs.append("%s %s %s %s=%d" % (rid, s, a, k, r[k]))
        for b in LISTS:
            r = rec["V"].get((FILL_PLAYLIST, s, b))
            if r is None:
                missing.append("V %s %s" % (s, b))
                continue
            if sum(r["sz_hist"]) != r["n_sel"]:
                probs.append("C3 %s %s sz_hist sums to %d, n_sel %d" % (s, b, sum(r["sz_hist"]), r["n_sel"]))
            if r["n_len_mismatch"]:
                probs.append("C1 %s %s n_len_mismatch=%d" % (s, b, r["n_len_mismatch"]))
    out.append(verdict("G0-C", probs, missing))

    # G0-D: generator inputs. Ruled (PROTON-G0-OPTIONS O2, 2026-12-21): absent -> CARRY to G3, not STOP.
    if generators is None:
        out.append(("G0-D", "INCOMPLETE", "no generator list given"))
    else:
        missing = [l for l in generators if l not in rec["D"]]
        wrong = [l for l in generators if l in rec["D"] and rec["D"][l]["path"] != generators[l]]
        extra = [l for l in rec["D"] if l not in generators]
        absent = [l for l in generators if l in rec["D"] and rec["D"][l]["state"] == "absent"]
        if wrong or extra:
            out.append(("G0-D", "STOP", "D1 rows do not match the list: wrong path %s, extra %s" % (wrong, extra)))
        elif missing:
            out.append(("G0-D", "INCOMPLETE", "no row for %s" % missing))
        elif absent:  # PROTON-G0-OPTIONS O2: CARRY to G3; the HPSS tar line says which kind
            h = rec["H"]
            if h is None:
                out.append(("G0-D", "INCOMPLETE", "absent %s, and no HPSS tar line" % absent))
            elif h["path"] == HPSS_TAR and h["state"] == "present" and h["size"] == HPSS_TAR_SIZE:
                out.append(("G0-D", "CARRY", "absent, carried to G3 (O2) with a known HPSS source (tar at its 12-06 "
                                             "size): %s" % absent))
            else:
                out.append(("G0-D", "CARRY", "absent, carried to G3 (O2) as a REGENERATION (tar %s, size %s): %s"
                            % (h["state"], h["size"], absent)))
        else:
            out.append(("G0-D", "PASS", "%d inputs present" % len(generators)))
    return out


def verdict(name, probs, missing):
    if probs:
        return (name, "STOP", "; ".join(probs[:20]) + ("" if len(probs) <= 20 else " (+%d more)" % (len(probs) - 20)))
    if missing:
        return (name, "INCOMPLETE", "missing %d rows, first %s" % (len(missing), missing[0]))
    return (name, "PASS", "")


def overall(results, rc):
    states = [r[1] for r in results]
    if "STOP" in states:
        return "STOP"
    if rc != 0 or "INCOMPLETE" in states:
        return "INCOMPLETE"
    return "PASS"


def read_generators(path):
    g = {}
    with open(path, encoding="utf-8") as fh:
        for n, line in enumerate(fh.read().splitlines(), 1):
            if not line or line.startswith("#"):
                continue
            f = line.split("\t")
            if len(f) != 2 or not f[0] or not f[1].startswith("/") or f[0] in g:
                raise Malformed("generator list line %d: %r" % (n, line))
            g[f[0]] = f[1]
    if not g:
        raise Malformed("generator list is empty")
    return g


USAGE = "usage: read_g0.py OUT [--generators LIST.tsv]"


def main(argv):
    args = list(argv[1:])
    gens = None
    opts = {}
    for flag in ("--generators",):
        if flag in args:
            i = args.index(flag)
            if i + 1 >= len(args):
                print(USAGE)
                return 2
            opts[flag] = args[i + 1]
            del args[i:i + 2]
    if len(args) != 1:
        print(USAGE)
        return 2
    try:
        if "--generators" in opts:
            gens = read_generators(opts["--generators"])
        with open(args[0], encoding="utf-8") as fh:
            rec = parse(fh.read())
    except (Malformed, UnicodeDecodeError, OSError) as e:
        print("G0 MALFORMED %s" % e)
        print("G0 VERDICT INCOMPLETE")
        return 2
    res = grade(rec, gens)
    for name, state, why in res:
        print("%s %s %s" % (name, state, why) if why else "%s %s" % (name, state))
    v = overall(res, rec["rc"])
    if rec["rc"] != 0:
        print("G0 producer rc=%d" % rec["rc"])
    print("G0 VERDICT %s" % v)
    return {"PASS": 0, "STOP": 1}.get(v, 2)


if __name__ == "__main__":
    sys.exit(main(sys.argv))
