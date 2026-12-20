"""Mutants of read_g0.py: each applies one source change to a temporary copy, and test_read_g0.py must FAIL against it.
A mutant whose old string does not occur exactly once is an error, not a pass. Local only, a few seconds in all.
usage: python3 -I -B mutants_read_g0.py"""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
MUTANTS = [
    ("A-absent-ignored", 'probs.append("%s/%s file absent" % (pl, s))', "pass"),
    ("A-type-not-compared", "elif got != t:", "elif False:"),
    ("A-extra-ignored", "if extra:\n        probs.append(\"unexpected", "if False:\n        probs.append(\"unexpected"),
    ("A-stop-does-not-halt", 'if out[-1][1] == "STOP":', 'if False:'),
    ("U-dup-ignored", '("n_dup_sel", "n_dup_anatuple", "n_unmatched")', '("n_dup_anatuple", "n_unmatched")'),
    ("U-zero-sel-ok", 'if u["n_sel"] == 0:', "if False:"),
    ("B-nonfinite-ignored", 'if r["n_nonfinite"]:', "if False:"),
    ("B-constant-ok", 'if r["n_distinct"] <= 1:', 'if r["n_distinct"] < 1:'),
    ("B-mode-everywhere-ok", 'elif r["top"][0][1] == r["n_sel"]:', "elif False:"),
    ("B-nsel-unchecked", 'probs.append("B %s %s n_sel=%d != U %d"', 'str("B %s %s n_sel=%d != U %d"'),
    ("C-len-ignored", '("n_len_mismatch", "n_cross_mismatch")', '("n_cross_mismatch",)'),
    ("C-cross-ignored", '("n_len_mismatch", "n_cross_mismatch")', '("n_len_mismatch",)'),
    ("C-hist-unchecked", 'if sum(r["sz_hist"]) != r["n_sel"]:', "if False:"),
    ("D-absent-stops", '("G0-D", "CARRY"', '("G0-D", "STOP"'),
    ("D-wrong-path-ok", 'rec["D"][l]["path"] != generators[l]', "False"),
    ("rc-ignored", "if rc != 0 or", "if"),
    ("dup-allowed", "if key in d:\n        raise", "if False:\n        raise"),
    ("playlist-dropped", '"1N", "1O", "1P")', '"1N", "1O")'),
    ("truth-in-data", 'if sample == "mc":\n        out.update', 'if True:\n        out.update'),
    ("exit-stop-0", '{"PASS": 0, "STOP": 1}', '{"PASS": 0, "STOP": 0}'),
]


def main():
    src = (HERE / "read_g0.py").read_text()
    bad = 0
    for name, old, new in MUTANTS:
        if src.count(old) != 1:
            print("MUTANT %s ERROR old string occurs %d times" % (name, src.count(old)))
            bad += 1
            continue
        with tempfile.TemporaryDirectory() as d:
            Path(d, "read_g0.py").write_text(src.replace(old, new))
            shutil.copy(HERE / "test_read_g0.py", d)
            p = subprocess.run([sys.executable, "-I", "-B", str(Path(d, "test_read_g0.py"))],
                               capture_output=True, text=True, timeout=120)
        killed = p.returncode != 0
        print("MUTANT %s %s" % (name, "KILLED" if killed else "SURVIVED"))
        bad += not killed
    print("MUTANTS %d/%d killed" % (len(MUTANTS) - bad, len(MUTANTS)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
