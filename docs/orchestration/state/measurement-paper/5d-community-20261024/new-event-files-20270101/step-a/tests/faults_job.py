#!/usr/bin/env python3
"""Planted faults: each changes one place of the package in a copy, and the named cases of test_job.py have to fail.   python3 -B tests/faults_job.py [FIRST LAST]
Needs the variables of test_job.py. A run that takes too long counts as not decided, never as noticed."""
import os
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
H, T, J, C = "StepATables.h", "tables.py", "job.sh", "noatime.c"
FAULTS = [
    (H, "y) < -1. / std::sqrt(3.)", "y) < 1. / std::sqrt(3.)", "good"),
    (H, "z <= maxZ", "z <= maxZ + 50", "good"),
    (H, "t->GetListOfFiles()->At(i)", "t->GetListOfFiles()->At(0)", "good"),
    (H, "while (row >= first[file + 1]) ++file;", "while (row > first[file + 1]) ++file;", "good"),
    (H, 'Three(u.GetVecDouble("ANN_vtx"), r.ann);', 'Three(u.GetVecDouble("vtx"), r.ann);', "good"),
    (H, "std::numeric_limits<double>::quiet_NaN()", "0.", "good"),
    (H, 'u.GetInt("n_slices") > 0 ?', "true ?", "good"),
    (H, "for (Long64_t k = 0; k < meta->GetEntries(); ++k)", "for (Long64_t k = 0; k < 1; ++k)", "good"),
    (H, "r.w_minos = minos->GetWeight(*u, e);", "r.w_minos = 0 * minos->GetWeight(*u, e) + 1;", "good"),
    (H, "{   // every true event\n    out->cd();", "{   // every true event\n    out->cd(); cutter.c[0]->k = 5;", "good"),
    (H, "      Universe::SetTruth(false);\n", "      Universe::SetTruth(true);\n", "good"),
    (H, "      Universe::SetTruth(true);\n", "      Universe::SetTruth(false);\n", "good"),
    (H, "q3 = truthCV->Getq3True() / 1000.0;", "q3 = truthCV->Getq3True() / 1000.0; if (!(q3 > 0)) q3 = 0;", "good"),
    (H, 'r.subrun = u->GetInt("ev_subrun");', 'r.subrun = u->GetInt("ev_run");', "good"),
    (H, "r.hcal = u.GetDouble(\"blob_recoil_E_hcal\")", "r.hcal = u.GetDouble(\"blob_recoil_E_nucl\")", "good"),
    (H, "if (is_signal) known.insert(", "known.insert(", "good"),
    (H, "signal && known.count(key(r.run, r.subrun, r.event))", "signal", "good"),
    (H, "again = agrees && !seen", "again = agrees && r.selected && !seen", "good"),
    (H, "background ? 2 : !agrees ? 3 : again ? 4 : 1", "background ? 2 : !agrees ? 3 : again ? 1 : 1", "good"),
    (H, "if (r.selected && background == signal)", "if (false)", "modes"),
    (H, "if (!(fcntl(fd, F_GETFL) & O_NOATIME)) ++loud;", "", "loud"),
    (H, "if (leaf->GetBranch()->GetEntry(k) <= 0 || !std::isfinite(leaf->GetValue()))", "leaf->GetBranch()->GetEntry(k); if (false)", "bad exposure"),
    (T, "(1, \"signal\", bits(", "(0, \"signal\", bits(", "good"),
    (T, 'stop(f"simulation: the {what} rows aren', 'print(f"simulation: the {what} rows aren', "background"),
    (T, "    if set(cols) != set(want):", "    if set(cols) - set(want):", "small"),
    (T, "    if set(cols) != set(want):", "    if set(want) - set(cols):", "small"),
    (T, '**(MC_TYPES if sample == "mc" else {})', "**MC_TYPES", "small"),
    (T, "if k.startswith(g)}) != 1", "if k.startswith(g)}) > 2", "small"),
    (T, '((use > 0) == cols["rec_selected"]) & ', "", "small"),
    (T, '4 if sample == "mc" else 1', "4", "small"),
    (T, "(use >= 0) & ", "", "small"),
    ("slim.py", "made[0].TestBit(m.ROOT.TFile.kWriteError)", "False", "small"),
    ("slim.py", "f.TestBit(m.ROOT.TFile.kRecovered)", "False", "small"),
    ("slim.py", "t.GetEntries() != rows", "False", "small"),
    ("slim.py", "t.GetEntry(rows - 1) <= 0", "False", "small"),
    ("choose.py", "    if key in to:", "    if False:", "small"),
    (T, '    agree(rec)\n', '    pass\n', "cut"),
    (T, 'not np.array_equal(bits({n: a[n][s]', 'not len(v) and np.array_equal(bits({n: a[n][s]', "truth"),
    (T, 'stop("true events: the signal rows aren\'t version 2\'s", "true-events-differ")', "pass", "truth"),
    (T, 'stop("data: the selected rows aren\'t version 2\'s", "data-rows-differ")', "pass", "data"),
    (T, 'if not len(theirs) or not np.array_equal(', 'if len(theirs) != (m["use"] == use).sum() and not np.array_equal(', "weight"),
    (T, "first = np.sort(np.unique(", "first = (np.unique(", "good"),
    (T, "if moved:", "if False:", "atime"),
    (T, 'stop(f"the times of {len(moved)}', 'print(f"the times of {len(moved)}', "late atime"),
    (T, '        print(f"CODE {code}", flush=True)', "        pass", "cut"),
    (T, 'np.full(len(pairs), np.nan)', 'np.zeros(len(pairs))', "good"),
    (T, 'INTS + ["slice"]], 1)))}', 'INTS], 1)))}', "good"),
    (T, 'if want != got:', "if want - got:", "small"),
    (T, 'if want != got:', "if got - want:", "small"),
    (T, "> 1e-4 * parts.sum()", "> 1e-3 * parts.sum()", "small"),
    (T, "abs(pot - parts.sum())", "(pot - parts.sum())", "small"),
    (T, "if k in (\"rec_w\", \"ref_w_truth\")", "if k in (\"rec_w\",)", "small"),
    (T, "np.isfinite(pot) and pot > 0", "pot > 0 or pot != pot", "small"),
    (T, '(version, sample, r["use"]) == ("old", "data", "step0") and not usable(pot)', "not usable(pot)", "no exposure in A"),
    (T, '(version, sample, r["use"]) == ("old", "data", "step0") and not usable(pot)', "False", "good"),
    (T, "exposure=not named", "exposure=True", "good"),
    (T, '"rows": n, **line', '"rows": 0, **line', "good"),
    (T, "{'with' if n else 'no'}", "no", "good"),
    (T, "                    continue\n", "", "good"),
    (T, "    if wrong:", "    if False:", "small"),
    (T, ' or v["no_table"] != k]', "]", "small"),
    (T, " if k not in named}", "}", "small"),
    (T, "{'with' if v['rows'] else 'no'}", "no", "small"),
    (T, "if v.dtype != want[k]:", "if v.dtype.kind not in 'ifb':", "small"),
    (T, 'if "_" in period:', "if False:", "small"),
    (T, '(cols["rec_slice"] < -1)', '(cols["rec_slice"] < -2)', "small"),
    (T, '(cols["rec_slice"] < -1)', '(cols["rec_slice"] < 0)', "small"),
    (T, '                sound(r["name"], sample, cols, pot, exposure=not named)\n', "", "no weight"),
    (T, '"rows_read": {"frag": len(pairs), ', '"rows_read": {', "good"), (T, '"cuts": CUTS}', '"cuts": ["cut_" + c for c in CUTS]}', "good"), (T, "for c in INTS}, len(first) ", "for c in INTS}, n "  , "good"),
    (J, "cp \"$PKG/StepATables.h\" \"$T/src/event/\"", "cp \"$PKG/noatime.c\" \"$T/src/event/StepATables.h\"", "good"),
    (J, 'LD_PRELOAD="$T/noatime.so" ', "", "good"),
    (J, '[ "$size" = "$3" ] ||', "true ||", "other size"),
    (J, '"$@" > "$W/why/$n.txt" 2>&1; rc=$?', '"$@" 2>&1 | tee "$W/why/$n.txt"; rc=${PIPESTATUS[0]}', "rows"),
    (J, '"$@" > "$W/why/$n.txt" 2>&1; rc=$?', '"$@" > "$W/why/$n.txt"; rc=$?', "raw error"),
    (J, "  return $rc\n}\nbg()", "  return 0\n}\nbg()", "no weight"),
    (J, "|| stop \"period 1L moved a time of our event files; the others weren't started\"", "|| true", "atime"),
    (J, 'echo number-of-rows ||', 'tail -n 1 "$why" ||', "slim rows"),
    (J, 'echo "RUN $n rc=$rc"; echo "$n $((SECONDS - t1)) s" >> "$W/why/seconds.txt"', 'echo "RUN $n rc=$rc seconds=$((SECONDS - t1))"', "good"),
    (J, '|| echo "CODE its log says: $w, in $n"; done', '|| cat "$W/evlogs/$n.log"; done', "crash"),
    (J, """ && ! grep -qF "Can't find" "$W/evlogs/$n.log" && return 0""", " && return 0", "late column"),
    (H, "chain->LoadTree(row) == 0 ? chain->GetTree() : nullptr", "row < 0 ? nullptr : chain->GetTree()", "good"),
    (J, 'side check 1L || stop', 'side check 1L || say', "weight"),
    (J, 'side "" $REST || stop', 'side "" $REST || say', "crash"),
    (J, '[ ! -e "$W/flux-times.json" ] || flux check || { rc=2; word=STOP; }', "", "flux moved"),
    (J, '= "$PATCHED" ] ||', '= "$PATCHED" ] || true ||', "other patch"),
    (J, "sha256sum -c --quiet --strict PACKAGE.sha256", "true", "changed file"),
    (J, "export TMPDIR=$T MPARAMFILESROOT=$OWN MPARAMFILES=$OWN/data", "export TMPDIR=$T", "good"),
    (J, 'rm -rf -- "${T:?}"; [', "true; [", "good"),
    (J, "local rc=$1 word=$2; tree $$; wait", "local rc=$1 word=$2", "signal"),
    (J, 'echo "SAME AS VERSION 2: $1 $2"; } || return 1', 'echo "SAME AS VERSION 2: $1 $2"; } || true', "weight"),
    (C, "flags | O_NOATIME : flags, mode); \\\n  }\n#undef open\n", "flags : flags, mode); \\\n  }\n#undef open\n", "good"),
]


def one(k):
    name, old, new, cases = FAULTS[k]
    with tempfile.TemporaryDirectory(dir="/dev/shm", prefix="stepa-fault-") as d:
        p = Path(d, "step-a")
        shutil.copytree(PKG, p, ignore=shutil.ignore_patterns("__pycache__"))
        t = (p / name).read_text()
        if t.count(old) < 1:
            return k, "NOT PLANTED"
        (p / name).write_text(t.replace(old, new, 1))
        env = {**{a: b for a, b in os.environ.items() if a != "STEPA_KEEP"}, "STEPA_CASES": "good" if cases == "small" else cases, "STEPA_READ": os.environ.get("STEPA_READ") or str(PKG.parent / "read-test"),
               "STEPA_REPO": os.environ.get("STEPA_REPO") or str(PKG.parents[6])}
        try:
            r = subprocess.run([sys.executable, "-B", str(p / "tests/test_job.py"), "Small" if cases == "small" else "Job"], env=env, capture_output=True, text=True, timeout=240)
        except subprocess.TimeoutExpired:
            return k, "NOT DECIDED (time)"
        return k, "noticed" if r.returncode == 1 and "FAILED (" in r.stderr else "NOT NOTICED" if r.returncode == 0 else f"NOT DECIDED (rc {r.returncode}) {r.stderr[-300:]}"


def main(argv):
    a, b = (int(x) for x in argv) if argv else (0, len(FAULTS))
    with ThreadPoolExecutor(5) as ex:
        got = list(ex.map(one, range(a, min(b, len(FAULTS)))))
    for k, what in got:
        print(k, what, FAULTS[k][0], repr(FAULTS[k][1][:70]), flush=True)
    good = sum(w == "noticed" for _, w in got)
    print(f"{good} of {len(got)} planted faults noticed")
    return good != len(got)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
