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
    (T, '    agree(rec)\n', '    pass\n', "cut"),
    (T, 'not np.array_equal(bits({n: a[n][s]', 'not len(v) and np.array_equal(bits({n: a[n][s]', "truth"),
    (T, 'stop("true events: the signal rows aren\'t version 2\'s")', "pass", "truth"),
    (T, 'stop("data: the selected rows aren\'t version 2\'s")', "pass", "data"),
    (T, 'stop("simulation: a selected row of version 2 isn\'t in the table")', "pass", "weight"),
    (T, "first = np.sort(np.unique(", "first = (np.unique(", "good"),
    (T, "if moved:", "if False:", "atime"),
    (T, 'np.full(len(pairs), np.nan)', 'np.zeros(len(pairs))', "good"),
    (T, 'INTS + ["slice"]], 1)))}', 'INTS], 1)))}', "good"),
    (T, 'if want != got:', "if want - got:", "small"),
    (T, 'if want != got:', "if got - want:", "small"),
    (T, "> 1e-4 * parts.sum()", "> 1e-3 * parts.sum()", "small"),
    (T, "abs(pot - parts.sum())", "(pot - parts.sum())", "small"),
    (T, "if k in (\"rec_w\", \"ref_w_truth\")", "if k in (\"rec_w\",)", "small"),
    (T, "np.isfinite(pot) and pot > 0", "pot > 0 or pot != pot", "small"),
    (T, "if v.dtype not in ok:", "if v.dtype.kind not in 'ifb':", "small"),
    (T, 'if "_" in period:', "if False:", "small"),
    (T, '                sound(r["name"], cols, pot)\n', "", "no weight"),
    (T, '"rows_read": {"frag": len(pairs), ', '"rows_read": {', "good"),
    (J, "cp \"$PKG/StepATables.h\" \"$T/src/event/\"", "cp \"$PKG/noatime.c\" \"$T/src/event/StepATables.h\"", "good"),
    (J, 'LD_PRELOAD="$T/noatime.so" ', "", "good"),
    (J, '[ "$size" = "$3" ] ||', "true ||", "other size"),
    (J, 'side check 1L || stop', 'side check 1L || say', "weight"),
    (J, 'side "" $REST || stop', 'side "" $REST || say', "crash"),
    (J, '[ ! -e "$W/flux-times.json" ] || flux check || { rc=2; word=STOP; }', "", "flux moved"),
    (J, '= "$PATCHED" ] ||', '= "$PATCHED" ] || true ||', "other patch"),
    (J, "sha256sum -c --quiet --strict PACKAGE.sha256", "true", "changed file"),
    (J, "export TMPDIR=$T MPARAMFILESROOT=$OWN MPARAMFILES=$OWN/data", "export TMPDIR=$T", "good"),
    (J, 'rm -rf -- "${T:?}"; [', "true; [", "good"),
    (J, "local rc=$1 word=$2; tree $$; wait", "local rc=$1 word=$2", "signal"),
    (J, '"$d/o/runEventLoopOmniFold.root"; } || return 1', '"$d/o/runEventLoopOmniFold.root"; } || true', "weight"),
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
