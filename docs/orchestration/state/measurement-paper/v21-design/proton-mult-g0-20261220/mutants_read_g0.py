"""Mutants of read_g0.py and of the declaration's section 3a table: each applies one change to a temporary copy, and
test_read_g0.py must FAIL against it.
A mutant whose old string does not occur exactly once is an error, not a pass. Local only, a few seconds in all.
usage: python3 -I -B mutants_read_g0.py"""
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
R, D = "read_g0.py", "G0-DECLARATION-DRAFT.md"
# (name, file, old, new). Declaration mutants prove that the section 3a table and the code cannot drift apart.
MUTANTS = [
    ("A1-absent-ignored", R, 'probs.append("A1 %s/%s file absent" % (pl, s))', "pass"),
    ("A2-missing-ok", R, 'elif got == "MISSING":', 'elif False:'),
    ("A3-type-not-compared", R, "elif got != t:", "elif False:"),
    ("A4-extra-ignored", R, "if extra:\n        probs.append(\"A4", "if False:\n        probs.append(\"A4"),
    ("A-stop-does-not-halt", R, 'if out[-1][1] == "STOP":', 'if False:'),
    ("U1-zero-sel-ok", R, 'if u["n_sel"] == 0:', "if False:"),
    ("U2-dup-ignored", R, '(("U2", "n_dup_sel"), ', '('),
    ("U3-dup-ignored", R, '("U3", "n_dup_anatuple"), ', ''),
    ("U4-unmatched-ignored", R, ', ("U4", "n_unmatched"))', ',)'),
    ("U5a-data-unchecked", R, 'if nat(sd["data"], "U5a") != nat(bk["data"], "U5a"):', "if False:"),
    ("U5b-unchecked", R, "if d_sig < 0:", "if False:"),
    ("U5b-inclusion-reversed", R, "if d_sig < 0:", "if d_sig > 0:"),
    ("U5b-made-exact", R, "if d_sig < 0:", "if d_sig != 0:"),
    ("U5c-unchecked", R, "if d_bkg > 0:", "if False:"),
    ("U5c-inclusion-reversed", R, "if d_bkg > 0:", "if d_bkg < 0:"),
    ("U5c-not-checkable-unsaid", R, 'notes.append("U5c NOT CHECKABLE (merge-completeness JSON %s); declared as a limit" % mj["state"])', "pass"),
    ("U5-no-r-line-passes", R, 'missing.append("U5: an R line (selset_mc, selset_data, bkgaware, mergejson)")', "pass"),
    ("U5-bkgaware-absent-passes", R, 'missing.append("U5a/U5b: the bkgaware 1B reference is %s" % bk["state"])', "pass"),
    ("U5-mc-consistency-unchecked", R, """missing.append("R selset_mc sig_pass + bkg is not U's mc n_sel (inconsistent rows)")""", "pass"),
    ("U5-data-consistency-unchecked", R, """missing.append("R selset_data data is not U's data n_sel (inconsistent rows)")""", "pass"),
    ("report-gates", R, '("G0-U-REPORT", "REPORT",', '("G0-U-REPORT", "INCOMPLETE",'),
    ("union-sign", R, '- nat(bk["sig_pass"], "sig_pass") - nat(mj["bkg"], "bkg")', '- nat(bk["sig_pass"], "sig_pass") + nat(mj["bkg"], "bkg")'),
    ("union-dropped", R, '                    reports.append("union FPS', '                    0 and reports.append("union FPS'),
    ("B1-nonfinite-ignored", R, 'if r["n_nonfinite"]:', "if False:"),
    ("B2-constant-ok", R, 'if r["n_distinct"] <= 1:', 'if r["n_distinct"] < 1:'),
    ("B2-mode-everywhere-ok", R, 'elif r["top"][0][1] == n:', "elif False:"),
    ("B3-nsel-unchecked", R, 'probs.append("B3 %s %s n_sel=%d, graded rows %d" % (s, b, r["n_sel"], graded[s]))\n            fill(',
     'pass\n            fill('),
    ("B3-list-nsel-unchecked", R, 'probs.append("B3 %s %s n_sel=%d, graded rows %d" % (s, b, r["n_sel"], graded[s]))\n            _,',
     'pass\n            _,'),
    ("B3-top-unchecked", R, 'or sum(c for _, c in r["top"]) > n:', ':'),
    ("C1-len-ignored", R, '(("C1", "n_len_mismatch"), ', '('),
    ("C2-cross-ignored", R, ', ("C2", "n_cross_mismatch"))', ',)'),
    ("C3-hist-unchecked", R, 'probs.append("C3 %s %s sz_hist sums to %d, n_sel %d" % (s, a,', 'str("C3 %s %s sz_hist sums to %d, n_sel %d" % (s, a,'),
    ("C3-nsel-unchecked", R, 'probs.append("C3 %s %s n_sel=%d, graded rows %d"', 'str("C3 %s %s n_sel=%d, graded rows %d"'),
    ("C3-list-hist-unchecked", R, 'probs.append("C3 %s %s sz_hist sums to %d, n_sel %d" % (s, b,',
     'str("C3 %s %s sz_hist sums to %d, n_sel %d" % (s, b,'),
    ("C1-list-len-ignored", R, 'probs.append("C1 %s %s n_len_mismatch=%d"', 'str("C1 %s %s n_len_mismatch=%d"'),
    ("B4-empty-list-ok", R, 'probs.append("B4 ', 'str("B4 '),
    ("B3-list-too-few-values-ok", R, 'r["n_values"] < least or ', ""),
    ("B3-list-too-many-values-ok", R, ' or (not more and r["n_values"] != least)', ""),
    ("list-graded-against-events", R, 'fill(s, b, r, r["n_values"], "entry")', 'fill(s, b, r, r["n_sel"], "entry")'),
    ("list-fill-ungraded", R, 'fill(s, b, r, r["n_values"], "entry")', "pass"),
    ("V-missing-passes-B", R, 'missing.append("V %s %s" % (s, b))\n                continue\n            if s in graded',
     'continue\n            if s in graded'),
    ("V-missing-passes-C", R, 'missing.append("V %s %s" % (s, b))\n                continue\n            if sum(',
     'continue\n            if sum('),
    ("S-missing-passes", R, '("G0-S", "INCOMPLETE", "the shapes were not compared")', '("G0-S", "PASS", "")'),
    ("S-count-ignored", R, 'elif a["differ"] or n or not a["checked"]:', 'elif n or not a["checked"]:'),
    ("S-lines-ignored", R, 'elif a["differ"] or n or not a["checked"]:', 'elif a["differ"] or not a["checked"]:'),
    ("S-nothing-checked-passes", R, 'elif a["differ"] or n or not a["checked"]:', 'elif a["differ"] or n:'),
    ("S-difference-stops", R, '("G0-S", "INCOMPLETE", "%d of', '("G0-S", "STOP", "%d of'),
    ("S-two-summaries-ok", R, 'if rec["S_all"] is not None:', "if False:"),
    ("sz-bins-unchecked", R, 'if [h.split(":")[0] for h in hist] != ["0", "1", "2", "3+"]:', "if False:"),
    ("D1-wrong-path-ok", R, 'rec["D"][l]["path"] != generators[l]', "False"),
    ("D1-extra-ok", R, "if wrong or extra:", "if wrong:"),
    ("D-absent-hpss-stops", R, '("G0-D", "CARRY", "absent, carried to G3 (O2) with a known', '("G0-D", "STOP", "absent, carried to G3 (O2) with a known'),
    ("D-absent-regen-stops", R, '("G0-D", "CARRY", "absent, carried to G3 (O2) as a REGENERATION', '("G0-D", "STOP", "absent, carried to G3 (O2) as a REGENERATION'),
    ("id-mislabelled", R, 'probs.append("B1 %s %s n_nonfinite', 'probs.append("B2 %s %s n_nonfinite'),
    ("rule-dropped-from-map", R, '    "C2": ("G0-C", "the secondary-candidate arrays differ in length"),\n', ''),
    ("rule-moved-check", R, '"D1": ("G0-D",', '"D1": ("G0-C",'),
    ("rc-ignored", R, "if rc != 0 or", "if"),
    ("dup-allowed", R, "if key in d:\n        raise", "if False:\n        raise"),
    ("playlist-dropped", R, '"1N", "1O", "1P")', '"1N", "1O")'),
    ("truth-in-data", R, 'if sample == "mc":\n        out.update', 'if True:\n        out.update'),
    ("exit-stop-0", R, '{"PASS": 0, "STOP": 1}', '{"PASS": 0, "STOP": 0}'),
    ("U2-U3-stop-data-too", R, '(rid == "U4" or s == "mc")', "True"),
    ("U2-U3-mc-ignored", R, '(rid == "U4" or s == "mc")', 'rid == "U4"'),
    ("U4-data-ignored", R, '(rid == "U4" or s == "mc")', 's == "mc"'),
    ("U6-unchecked", R, 'if 4 * graded["data"] < ud["n_sel"]:', "if False:"),
    ("U6-floor-a-fifth", R, 'if 4 * graded["data"] < ud["n_sel"]:', 'if 5 * graded["data"] < ud["n_sel"]:'),
    ("U6-quarter-stops", R, 'if 4 * graded["data"] < ud["n_sel"]:', 'if 4 * graded["data"] <= ud["n_sel"]:'),
    ("U7-unchecked", R, 'and 100 * g["n_alone_vtx_differs"] > g["n_alone"]:', "and False:"),
    ("U7-one-percent-stops", R, 'and 100 * g["n_alone_vtx_differs"] > g["n_alone"]:',
     'and 100 * g["n_alone_vtx_differs"] >= g["n_alone"]:'),
    ("U7-none-agrees-stops", R, 'if g["n_alone_vtx_differs"] < g["n_alone"] and 100', "if 100"),
    ("G-missing-passes", R, 'missing.append("G data")', "pass"),
    ("G-sum-unchecked", R, 'if graded["data"] + left_out + ud["n_unmatched"] != ud["n_sel"] or', "if"),
    ("G-differs-above-alone-ok", R, ' or g["n_alone_vtx_differs"] > g["n_alone"] or', " or"),
    ("G-alone-with-repeats-ok", R, '(ud["n_dup_sel"] and g["n_alone"] >= ud["n_sel"] - ud["n_dup_sel"])', "False"),
    ("G-by-vertex-without-agreement-ok", R,
     'if g["n_alone"] and g["n_alone_vtx_differs"] == g["n_alone"] and g["n_by_vertex"]:', "if False:"),
    ("G-graded-without-by-vertex", R, 'graded["data"] = g["n_alone"] + g["n_by_vertex"]', 'graded["data"] = g["n_alone"]'),
    ("G-for-mc-or-twice-ok", R, 'if f[1:3] != [FILL_PLAYLIST, "data"] or rec["G"] is not None:', "if False:"),
    ("G-report-unsaid", R, 'reports.append("data rows graded', 'str("data rows graded'),
    ("decl-row-dropped", D, "| U6 | G0-U | fewer than a quarter of the selected data rows can be graded |\n", ""),
    ("decl-row-added", D, "| D1 | G0-D |", "| D2 | G0-D | an extra rule with no case |\n| D1 | G0-D |"),
    ("decl-check-changed", D, "| C2 | G0-C |", "| C2 | G0-B |"),
]
COPY = ("read_g0.py", "test_read_g0.py", "G0-DECLARATION-DRAFT.md")


def main():
    srcs = {f: (HERE / f).read_text(encoding="utf-8") for f in COPY}
    bad = 0
    with tempfile.TemporaryDirectory() as d:
        for f, text in srcs.items():
            Path(d, f).write_text(text, encoding="utf-8")
        if subprocess.run([sys.executable, "-I", "-B", str(Path(d, "test_read_g0.py"))],
                          capture_output=True, text=True, timeout=120).returncode != 0:
            print("BASELINE FAILED: the unchanged copy does not pass; no mutant was run")
            return 2
    print("BASELINE passes")
    for name, target, old, new in MUTANTS:
        n = srcs[target].count(old)
        if n != 1:
            print("MUTANT %s ERROR old string occurs %d times in %s" % (name, n, target))
            bad += 1
            continue
        with tempfile.TemporaryDirectory() as d:
            for f, text in srcs.items():
                Path(d, f).write_text(text.replace(old, new) if f == target else text, encoding="utf-8")
            p = subprocess.run([sys.executable, "-I", "-B", str(Path(d, "test_read_g0.py"))],
                               capture_output=True, text=True, timeout=120)
        killed = p.returncode != 0
        print("MUTANT %s %s" % (name, "KILLED" if killed else "SURVIVED"))
        bad += not killed
    print("MUTANTS %d/%d killed" % (len(MUTANTS) - bad, len(MUTANTS)))
    return 1 if bad else 0

if __name__ == "__main__":
    sys.exit(main())
