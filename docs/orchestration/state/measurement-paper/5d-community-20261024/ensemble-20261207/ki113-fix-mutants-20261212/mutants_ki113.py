#!/usr/bin/env python3
"""Mutants of the KNOWN_ISSUES 113 fix as merged (#2116 at a4fde1d9, ibu-chi's b2: the detector registry and
``completeness_forwarding``; s5e_trace is unchanged and has no mutants). tier3-design for the director, 2026-12-12.
Each replaces one exact text (present exactly once) in one producer file of a temporary ``git archive`` copy of
nd-unfolding at HEAD, runs nd-unfolding/tests/test_ki113_completeness.py, and restores the file. Never touches the
working tree. A mutant is killed when the suite exits non-zero; the CONTROL (no behaviour change) must survive.
Baseline first. Before anything runs, every mutated file is compiled: a mutant that is not valid Python would be
"killed" by its SyntaxError and prove nothing (K27 was such a mutant until 2026-12-25), so the runner stops there.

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
XCOV = "nd-unfolding/fd_xcov.py"
SUITES = ("nd-unfolding/tests/test_ki113_completeness.py",)
K = "   # KNOWN_ISSUES 113"

MUTANTS = {
    # s5c_unfold: the rule
    "K1 completeness_weights ignores the key": (S5C, "    if COMP_KEY in d:\n        return d[COMP_KEY]\n    if is_marked",
                                                "    if is_marked"),
    "K2 unfold's ofin back on w_truth": (S5C, f"weights=completeness_weights(d)[m]){K}", 'weights=d["w_truth"][m])'),
    "K5 the key is w_truth itself": (S5C, 'COMP_KEY = "w_truth_comp"', 'COMP_KEY = "w_truth"'),
    # s5c_unfold: the detector (registry) and its process-wide state
    "K20 a keyless replica does not refuse": (S5C, '    if is_marked_replica_truth(d["w_truth"]):\n        raise',
                                              "    if False:\n        raise"),
    "K21 mark_replica sets no key": (S5C, "    rep[COMP_KEY] = completeness_weights(source)\n", ""),
    "K22 mark_replica keys the resampled w": (S5C, "    rep[COMP_KEY] = completeness_weights(source)\n",
                                              '    rep[COMP_KEY] = rep["w_truth"]\n'),
    "K23 mark_replica registers nothing": (S5C, '    _register(rep["w_truth"])\n    return rep', "    return rep"),
    "K24 a private registry per import": (S5C, "_K113 = sys.modules.setdefault(_STATE_NAME, _new_state())",
                                          "_K113 = _new_state()"),
    "K25 a malformed state slot accepted": (S5C, 'if not (isinstance(getattr(_K113, "replica_truth", None), dict)',
                                            'if False and (isinstance(getattr(_K113, "replica_truth", None), dict)'),
    # s5c_unfold: load_inputs and permute
    "K26 load_inputs drops a serialized key": (S5C, "        out[COMP_KEY] = d[COMP_KEY]\n        _register(out[\"w_truth\"])                 # and stays",
                                               "        _register(out[\"w_truth\"])                 # and stays"),
    "K27 a loaded replica is not registered": (S5C, '        _register(out["w_truth"])                 # and stays a replica',
                                               "        pass                                      # and stays a replica"),
    "K3 permute drops the key": (S5C, "    if COMP_KEY in inputs:  ", "    out.pop(COMP_KEY, None)\n    if False:  "),
    "K4 permute carries the key unpermuted": (S5C, "out[COMP_KEY] = inputs[COMP_KEY][pm]", "out[COMP_KEY] = inputs[COMP_KEY]"),
    "K28 a permuted replica is not registered": (S5C, '        _register(out["w_truth"])                                        # the permuted',
                                                 "        pass                                        # the permuted"),
    "K29 permute does not check its input": (S5C, "    completeness_weights(inputs)          # KNOWN_ISSUES 113: refuses", "    pass          # KNOWN_ISSUES 113: refuses"),
    # s5c_unfold: the forwarding swap
    "K30 forward_completeness forwards nothing": (S5C, "        unf_in[COMP_KEY] = exp[COMP_KEY]\n    return unf_in", "        pass\n    return unf_in"),
    "K31 the swap is never installed": (S5C, "                mod.unf_inputs = unf_inputs\n", ""),
    "K32 the swap is never restored": (S5C, '                        mod.unf_inputs = slot["original"]', "                        pass"),
    "K33 scopes are not counted": (S5C, '            slot["depth"] += 1', '            slot["depth"] += 0'),
    "K34 a replaced binding is trusted": (S5C, 'mod.unf_inputs is live["wrapper"]:', "True:"),
    # the replica builders mark their replicas
    "K6 bootstrap_replica marks nothing": (S5N, "    s5c_unfold.mark_replica(rep, exp)   # KNOWN_ISSUES 113\n", ""),
    "K9 unfold_negweight drops the key": (S5N, '        unf_in[s5c_unfold.COMP_KEY] = exp[s5c_unfold.COMP_KEY]\n    unf_in["measured"] = feat',
                                          '        pass\n    unf_in["measured"] = feat'),
    "K10 run_bootstrap marks nothing": (S5CP, "        s5c_unfold.mark_replica(rep, exp_inputs)   # KNOWN_ISSUES 113\n", ""),
    "K15 replica_external marks nothing": (XCOV, "    s5c_unfold.mark_replica(rep, exp)   # KNOWN_ISSUES 113, as bootstrap_replica\n", ""),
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
        src = {f: (root / f).read_text() for f in {S5C, S5N, S5CP, XCOV}}
        for name, (f, old, new) in allm.items():
            if src[f].count(old) != 1:
                print(f"ANCHOR {name}: occurs {src[f].count(old)} times in {f}")
                return 2
            try:
                compile(src[f].replace(old, new), f, "exec")
            except SyntaxError as e:
                print(f"NOT PYTHON {name}: {e}")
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
