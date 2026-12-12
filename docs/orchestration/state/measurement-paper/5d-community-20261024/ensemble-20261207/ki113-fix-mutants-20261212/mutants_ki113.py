#!/usr/bin/env python3
"""Mutants of the KNOWN_ISSUES 113 fix (ibu-chi, lane/ki113-fix-20261212; tier3-design for the director, 2026-12-12).
Each replaces one exact text (present exactly once) in one producer file of a temporary ``git archive`` copy of
nd-unfolding at HEAD, runs nd-unfolding/tests/test_ki113_completeness.py, and restores the file. Never touches the
working tree. A mutant is killed when the suite exits non-zero; the CONTROL (no behaviour change) must survive.
Baseline first.

    python3 -B docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/ki113-fix-mutants-20261212/mutants_ki113.py [--only NAME]...

Exit 0 only when the baseline passes, every mutant is killed and the control survives.
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

REPO = Path(subprocess.run(["git", "-C", str(Path(__file__).resolve().parent), "rev-parse", "--show-toplevel"],
                           capture_output=True, text=True, check=True).stdout.strip())
S5C = "nd-unfolding/s5c_unfold.py"
S5N = "nd-unfolding/s5n_pseudo.py"
S5CP = "nd-unfolding/s5c_pseudo.py"
S5E = "nd-unfolding/s5e_trace.py"
XCOV = "nd-unfolding/fd_xcov.py"
SUITES = ("nd-unfolding/tests/test_ki113_completeness.py",)
K = "   # KNOWN_ISSUES 113"

MUTANTS = {
    # s5c_unfold: the rule and the extraction
    "K1 completeness_weights prefers w_truth": (S5C, 'return d[COMP_KEY] if COMP_KEY in d else d["w_truth"]',
                                                'return d["w_truth"]'),
    "K2 unfold's ofin back on w_truth": (S5C, f"weights=completeness_weights(d)[m]){K}", 'weights=d["w_truth"][m])'),
    "K3 permute drops the key": (S5C, "    if COMP_KEY in inputs:  ", "    out.pop(COMP_KEY, None)\n    if False:  "),
    "K4 permute carries the key unpermuted": (S5C, "out[COMP_KEY] = inputs[COMP_KEY][pm]", "out[COMP_KEY] = inputs[COMP_KEY]"),
    "K5 the key is w_truth itself": (S5C, 'COMP_KEY = "w_truth_comp"', 'COMP_KEY = "w_truth"'),
    # s5n_pseudo: the replica and the negweight forwarder
    "K6 bootstrap_replica sets no key": (S5N, f"    rep[s5c_unfold.COMP_KEY] = s5c_unfold.completeness_weights(exp){K}\n    return rep",
                                         "    return rep"),
    "K7 a replica of a replica takes the resampled w": (S5N, f"    rep[s5c_unfold.COMP_KEY] = s5c_unfold.completeness_weights(exp){K}\n    return rep",
                                                        '    rep[s5c_unfold.COMP_KEY] = exp["w_truth"]\n    return rep'),
    "K8 bootstrap_replica keys its own resampled w": (S5N, f"    rep[s5c_unfold.COMP_KEY] = s5c_unfold.completeness_weights(exp){K}\n    return rep",
                                                      '    rep[s5c_unfold.COMP_KEY] = rep["w_truth"]\n    return rep'),
    "K9 unfold_negweight drops the key": (S5N, '        unf_in[s5c_unfold.COMP_KEY] = exp[s5c_unfold.COMP_KEY]\n    unf_in["measured"] = feat',
                                          '        pass\n    unf_in["measured"] = feat'),
    # s5c_pseudo
    "K10 run_bootstrap sets no key": (S5CP, f"        rep[s5c_unfold.COMP_KEY] = s5c_unfold.completeness_weights(exp_inputs){K}\n", ""),
    "K11 run_bootstrap keys the resampled w": (S5CP, f"        rep[s5c_unfold.COMP_KEY] = s5c_unfold.completeness_weights(exp_inputs){K}\n",
                                               '        rep[s5c_unfold.COMP_KEY] = rep["w_truth"]\n'),
    # s5e_trace
    "K12 xs_from_push's ofin back on w_truth": (S5E, f"weights=s5c_unfold.completeness_weights(d)[m]){K}", 'weights=d["w_truth"][m])'),
    "K13 Recorder's ofin back on w_truth": (S5E, f"        wc = np.asarray(s5c_unfold.completeness_weights(unf_in), float)[m]{K}",
                                            "        wc = self.wt"),
    "K14 unf_inputs drops the key": (S5E, '        unf_in[s5c_unfold.COMP_KEY] = exp[s5c_unfold.COMP_KEY]\n    unf_in["measured"], unf_in["measured_weights"]',
                                     '        pass\n    unf_in["measured"], unf_in["measured_weights"]'),
    # fd_xcov
    "K15 replica_external sets no key": (XCOV, f"    rep[s5c_unfold.COMP_KEY] = s5c_unfold.completeness_weights(exp){K}, as bootstrap_replica\n", ""),
    "K16 replica_external keys the resampled w": (XCOV, f"    rep[s5c_unfold.COMP_KEY] = s5c_unfold.completeness_weights(exp){K}, as bootstrap_replica\n",
                                                  '    rep[s5c_unfold.COMP_KEY] = rep["w_truth"]\n'),
}
CONTROLS = {"C1 comment": (S5C, "# KNOWN_ISSUES 113. The completeness", "# KNOWN_ISSUES 113 (control). The completeness")}


def run_suites(root: Path) -> tuple[bool, str]:
    env = dict(os.environ, PYTHONHASHSEED="0", PYTHONDONTWRITEBYTECODE="1")
    for s in SUITES:
        p = subprocess.run([sys.executable, "-B", "-m", "unittest", Path(s).stem], cwd=str((root / s).parent), env=env,
                           capture_output=True, text=True, timeout=900)
        if p.returncode != 0:
            tail = [x for x in p.stderr.splitlines() if x.startswith(("FAIL:", "ERROR:"))][:4] or \
                (p.stderr + p.stdout).splitlines()[-12:]
            return False, f"{Path(s).name} rc={p.returncode} {tail}"
    return True, ""


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", action="append", default=[])
    a = ap.parse_args(argv)
    head = subprocess.run(["git", "-C", str(REPO), "rev-parse", "HEAD"], capture_output=True, text=True,
                          check=True).stdout.strip()
    allm = {**MUTANTS, **CONTROLS}
    unknown = [n for n in a.only if n not in allm]
    if unknown:
        print(f"unknown mutants {unknown}")
        return 2
    chosen = {n: allm[n] for n in (a.only or allm)}
    with tempfile.TemporaryDirectory(prefix="k113m-") as tmp:
        root = Path(tmp)
        arch = subprocess.run(["git", "-C", str(REPO), "archive", "--format=tar", head, "nd-unfolding",
                               "2d-unfolding/uq"],   # fd_1b_score loads 2d-unfolding/uq's scorer
                              capture_output=True, check=True).stdout
        subprocess.run(["tar", "-x", "-C", str(root)], input=arch, check=True)
        src = {f: (root / f).read_text() for f in {S5C, S5N, S5CP, S5E, XCOV}}
        for name, (f, old, new) in allm.items():
            if src[f].count(old) != 1:
                print(f"ANCHOR {name}: occurs {src[f].count(old)} times in {f}")
                return 2
        print(f"HEAD {head}; {len(chosen)} of {len(MUTANTS)} mutants + {len(CONTROLS)} controls", flush=True)
        t0 = time.time()
        ok, why = run_suites(root)
        print(f"BASELINE {'PASS' if ok else 'FAIL ' + why} ({time.time() - t0:.0f}s)", flush=True)
        if not ok:
            return 1
        survived, controls_killed = [], []
        for name, (f, old, new) in chosen.items():
            (root / f).write_text(src[f].replace(old, new))
            try:
                ok, why = run_suites(root)
            finally:
                (root / f).write_text(src[f])
            control = name in CONTROLS
            print(f"{'SURVIVED' if ok else 'killed'}{' (control)' if control else ''} {name} {why}", flush=True)
            if control and not ok:
                controls_killed.append(name)
            if not control and ok:
                survived.append(name)
        n_mut = sum(1 for n in chosen if n not in CONTROLS)
        print(f"RESULT killed {n_mut - len(survived)}/{n_mut}; survivors {survived}; controls killed {controls_killed}",
              flush=True)
        return 0 if not survived and not controls_killed else 1


if __name__ == "__main__":
    sys.exit(main())
