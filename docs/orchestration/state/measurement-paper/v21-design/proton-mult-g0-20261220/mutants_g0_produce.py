"""Mutants of g0_produce.py: each applies one change to a temporary copy, and test_g0_produce.py must FAIL against it.
A mutant whose old string does not occur exactly once is an error, not a pass. The unchanged copy must pass first.
Local only; a surviving mutant takes ~40 s, a killed one stops at the first failing test. JOBS copies run at once.
usage: python3 -I -B mutants_g0_produce.py [--validate]"""
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
P = "g0_produce.py"
JOBS = 3
# (name, old, new)
MUTANTS = [
    ("A-absent-as-present", 'emit("A", pl, sample, "file", "present" if present else "absent")',
     'emit("A", pl, sample, "file", "present")'),
    ("A-type-unread", 'leaf_type(tree[b]) if b in tree else "MISSING"', '"Double_t" if b in tree else "MISSING"'),
    ("A-missing-unsaid", 'leaf_type(tree[b]) if b in tree else "MISSING"', 'leaf_type(tree[b]) if b in tree else "Int_t"'),
    ("A-unsigned-unmarked", 'name = "U" + name', "pass"),
    ("A-first-file-not-checked", "present = os.path.isfile(first)", "present = True"),
    ("manifest-relative-ok", ' or not all(p.startswith("/") for p in paths)', ""),
    ("L-fixed-as-var", 'return "fixed", int(leaf.member("fLen")), None', 'return "var", None, "x"'),
    ("ids-range-unchecked", 'if c.size and (c.min() < 0 or c.max() >= (1 << bits)):', "if False:"),
    ("ids-aliasing", "return (run << 39) | (sub << 23) | nth", "return (run << 39) | (sub << 16) | nth"),
    ("sel-failed-reco-kept", 'ks = (sig["sim_pass"] != 0) & inrun(sig, "mc_run")', 'ks = inrun(sig, "mc_run")'),
    ("sel-sig-other-runs", 'ks = (sig["sim_pass"] != 0) & inrun(sig, "mc_run")', 'ks = sig["sim_pass"] != 0'),
    ("sel-bkg-other-runs", 'kb = inrun(bkg, "mc_run")', 'kb = np.ones(len(bkg["mc_run"]), bool)'),
    ("sel-bkg-dropped", 'cols = [np.concatenate([sig[k][ks], bkg[k][kb]]) for k in IDENTITY["mc"]]',
     'cols = [sig[k][ks] for k in IDENTITY["mc"]]'),
    ("sel-data-other-runs", 'kd = inrun(d, "ev_run")', 'kd = np.ones(len(d["ev_run"]), bool)'),
    ("U-dup-sel-uncounted", "n_dup_sel = int(sel.size - np.unique(sel).size)", "n_dup_sel = 0"),
    ("U-dup-ana-uncounted", "n_dup_ana = int((skey[1:] == skey[:-1]).sum())", "n_dup_ana = 0"),
    ("U-unmatched-uncounted", '"n_unmatched=%d" % int((~hit).sum())', '"n_unmatched=0"'),
    ("U-sha-not-selset", '"dump_sha256=" + selset_sha', '"dump_sha256=" + "0" * 64'),
    ("G-alone-without-sel-count", "if in_gate[i] == 1 and near.size == 1:", "if near.size == 1:"),
    ("G-alone-without-ana-count", "if in_gate[i] == 1 and near.size == 1:", "if in_gate[i] == 1:"),
    ("G-vertex-x-only", "hits = near[(ana_vtx[near] == sel_vtx[i]).all(axis=1)]",
     "hits = near[ana_vtx[near][:, 0] == sel_vtx[i][0]]"),
    ("G-vertex-any-coordinate", "(ana_vtx[near] == sel_vtx[i]).all(axis=1)", "(ana_vtx[near] == sel_vtx[i]).any(axis=1)"),
    ("G-vertex-rounded", "(ana_vtx[near] == sel_vtx[i])", "(abs(ana_vtx[near] - sel_vtx[i]) < 1)"),
    ("G-no-vertex-graded", "elif hits.size == 0:", "elif False:"),
    ("G-two-anatuple-vertices-ok", "elif hits.size > 1 or same[", "elif same["),
    ("G-two-selected-vertices-ok", " or same[(int(sel[i]), *sel_vtx[i].tolist())] > 1:", ":"),
    ("G-differs-uncounted", 'n["n_alone_vtx_differs"] += hits.size == 0', "pass"),
    ("G-by-vertex-though-none-agrees", 'if n["n_alone"] and n["n_alone_vtx_differs"] == n["n_alone"]:', "if False:"),
    ("G-by-vertex-dropped", "np.asarray(alone + by_vertex,", "np.asarray(alone,"),
    ("G-wrong-row", "by_vertex.append(hits[0])", "by_vertex.append(near[0])"),
    ("G-all-rows-graded", "rows, how = match_data(sel, sel_vtx, key, ana_vtx)",
     "how = match_data(sel, sel_vtx, key, ana_vtx)[1]"),
    ("G-vertex-of-other-runs", "np.column_stack([d[k][kd] for k in SEL_VERTEX])",
     "np.column_stack([d[k][:kd.sum()] for k in SEL_VERTEX])"),
    ("C-var-len-unchecked", "bad = stored != sz", "bad = np.zeros(sz.shape, bool)"),
    ("C-fixed-cap-unchecked", "bad = (sz < 0) | (sz > cap)", "bad = sz < 0"),
    ("B-nonfinite-counted-as-values", "finite = np.isfinite(vals) if vals.dtype.kind == \"f\" else np.ones(vals.shape, bool)",
     "finite = np.ones(vals.shape, bool)"),
    ("R-bkgaware-counts-failed-reco", '(fh["mc_signal_reco"]["sim_pass"].array(library="np") != 0).sum()',
     '(fh["mc_signal_reco"]["sim_pass"].array(library="np") >= 0).sum()'),
    ("R-bkgaware-absent-unsaid", "if os.path.isfile(bkgaware):", "if True:"),
    ("R-json-any-playlist", 'any("1B" in p for p in path) and ', ""),
    ("R-json-any-tree", ' and any("mc_background" in p for p in path)', ""),
    ("R-json-two-files-ok", 'state = "ambiguous:%d_json" % len(names) if names else "absent"\n        if len(names) == 1:',
     'state = "absent"\n        if len(names) >= 1:'),
    ("R-json-two-counts-ok", "                if len(hits) == 1:", "                if len(hits) >= 1:"),
    ("R-json-cap-ignored", "if len(raw) > JSON_CAP:", "if False:"),
    ("D-absent-as-present", 'emit("D", label, path, "absent", "size=NA", "mtime=NA")',
     'emit("D", label, path, "present", "size=NA", "mtime=NA")'),
    ("D-relative-ok", ' or not row[1].startswith("/")', ""),
    ("D-follows-symlinks", "st = os.lstat(path)", "st = os.stat(path)"),
    ("D-second-stat", "if not stat.S_ISREG(st.st_mode):", "if not os.path.isfile(path):"),
    ("H-no-header-ok", "if rc == 0 and header and len(rows) == 1:", "if rc == 0 and len(rows) == 1:"),
    ("H-empty-dir-unread", "(rc == 0 and header and not rows) or ", ""),
    ("H-any-error-absent", " and any(HSI_ABSENT.search(l) for l in lines)", ""),
    ("H-rc-not-last", " or lines[-1] != rcs[0]", ""),
    ("H-any-file-name", "if m and m.group(2) == os.path.basename(HPSS_TAR)]", "if m]"),
    ("parts-not-independent", "                rc = 1", "                rc = 1\n                break"),
    ("rc-not-set", "                rc = 1", "                pass"),
    ("never-overwrites-dropped", 'with open(out, "x", encoding="utf-8") as fh:', 'with open(out, "w", encoding="utf-8") as fh:'),
]
COPY = ("g0_produce.py", "read_g0.py", "test_g0_produce.py")


def main(argv):
    srcs = {f: (HERE / f).read_text(encoding="utf-8") for f in COPY}
    bad = [(n, srcs[P].count(o)) for n, o, _ in MUTANTS if srcs[P].count(o) != 1]
    for n, c in bad:
        print("MUTANT %s ERROR old string occurs %d times in %s" % (n, c, P))
    if argv == ["--validate"]:
        print("validate: %d of %d mutants apply exactly once" % (len(MUTANTS) - len(bad), len(MUTANTS)))
        return 1 if bad else 0
    if argv:
        print(__doc__)
        return 2
    n_bad = len(bad)

    def passes(change):
        with tempfile.TemporaryDirectory() as d:
            for f, text in srcs.items():
                Path(d, f).write_text(text.replace(*change) if change and f == P else text, encoding="utf-8")
            return subprocess.run([sys.executable, "-I", "-B", str(Path(d, "test_g0_produce.py")), "--failfast"],
                                  capture_output=True, text=True, timeout=300).returncode == 0

    if not passes(None):
        print("BASELINE FAILED: the unchanged copy does not pass; no mutant was run")
        return 2
    print("BASELINE passes", flush=True)
    todo = [(name, (old, new)) for name, old, new in MUTANTS if srcs[P].count(old) == 1]
    with ThreadPoolExecutor(JOBS) as pool:
        for (name, _), survived in zip(todo, pool.map(passes, [c for _, c in todo])):
            print("MUTANT %s %s" % (name, "SURVIVED" if survived else "KILLED"), flush=True)
            n_bad += survived
    print("MUTANTS %d/%d killed" % (len(MUTANTS) - n_bad, len(MUTANTS)))
    return 1 if n_bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
