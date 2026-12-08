#!/usr/bin/env python3
"""Mutants of eavail139_2a_gates.py, each run against test_eavail139_2a_gates.py in a temporary copy.

The copy holds the gate, its tests, the three nd-unfolding modules it imports and the records it reads, at their
repository paths; the live tree is never edited. The unmutated copy must pass first (the baseline). Each mutant is one
anchored replacement that must occur exactly once. Prints one line per mutant and exits 1 if any survives.
"""
from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[5]
REL = HERE.relative_to(REPO)
GATE = "eavail139_2a_gates.py"
COPY = ["nd-unfolding/s1_assemble.py", "nd-unfolding/s1_controls.py", "nd-unfolding/s5p_stage1_inspect.py",
        "docs/orchestration/state/measurement-paper/5d-community-20261024/s1/tasks-pilot.tsv",
        f"{REL}/{GATE}", f"{REL}/test_eavail139_2a_gates.py"]

MUTANTS = {
    "PINS_NOOP": ("    sa.INPUT_NPZ_SHA256, sa.BKG_SHA256 = npz_sha, bkg_sha\n", "    pass\n"),
    "PINS_NOT_RESTORED": ("    finally:\n        sa.INPUT_NPZ_SHA256, sa.BKG_SHA256 = saved\n",
                          "    except BaseException:\n        raise\n"),
    "CV_WRONG_LANE_BKG": ("        with pins(a1, man[BKG[6]]):\n", "        with pins(a1, man[BKG[4]]):\n"),
    "UNIVERSE_LANE6_BKG": ("            with pins(a1, man[BKG[lane]]):\n", "            with pins(a1, man[BKG[6]]):\n"),
    "NO_CENTRAL_META": ("                          expect={\"construction\": \"data\", \"bootstrap_seed\": None, "
                        "\"jitter_seed\": None})\n",
                        "                          inputs=False)\n"),
    "CV_ALLCLOSE": ("np.array_equal(sa.xs(cv), sa.xs(central)) and same_bytes(*raw)",
                    "np.allclose(sa.xs(cv), sa.xs(central))"),
    "NO_FINITE": ("        good, why = sc.gate_finite(p)\n", "        good, why = True, \"\"\n"),
    "NO_MEASURED_CHECK": ("        if measured.get(s[\"path\"]) != (s[\"sha256\"], s[\"sha256\"]):\n",
                          "        if False:\n"),
    "MEASURED_SHA_ONLY": ("measured.get(s[\"path\"]) != (s[\"sha256\"], s[\"sha256\"])",
                          "measured.get(s[\"path\"], (None,))[0] != s[\"sha256\"]"),
    "NO_DTYPE": ("    return a.dtype == b.dtype and a.shape", "    return a.shape"),
    "STRIP_NOTHING": ("if k != \"seconds\"}", "}"),
    "STRIP_ALL": ("if k != \"seconds\"}", "if False}"),
    "NO_BKG_A1": ("m.get(\"npz_sha256\") == a1,", "True,"),
    "NO_PRODUCT_SHA": ("    if got != want:\n        raise Refused(f\"{rel}: sha256", "    if False:\n        raise Refused(f\"{rel}: sha256"),
    "SYMLINK_OK": ("if not p.is_file() or p.is_symlink():", "if not p.is_file():"),
    "NO_RECORD_SHA": ("    if got != want:\n        raise Refused(f\"record", "    if False:\n        raise Refused(f\"record"),
    "A1_FIRST_ROW": ("        if len(t) == 3 and t[0] == A1_NAME:\n", "        if len(t) == 3:\n"),
    "RECORD_PIN_CHANGED": ("\"d4870b891bdcb10fd0a44ab04410c63291db79afe89117fcc5a4103b391350f3\"",
                           "\"d4870b891bdcb10fd0a44ab04410c63291db79afe89117fcc5a4103b391350f4\""),
    "PILOT_SWAPPED_STEP": ("(\"MaCCQE\", \"1\", 7, 4)", "(\"MaCCQE\", \"1\", 7, 5)"),
    "NO_BKG_ND": ('BKG_ARRAYS = ("bkg_reco", "bkg_w", "bkg_nd")', 'BKG_ARRAYS = ("bkg_reco", "bkg_w")'),
    "BKG_NUMERIC_EQUAL": ("same = all(same_bytes(z[lane][k], z[ref][k]) for k in BKG_ARRAYS)",
                          "same = all(z[lane][k].dtype == z[ref][k].dtype and np.array_equal(z[lane][k], z[ref][k]) "
                          "for k in BKG_ARRAYS)"),
    "NO_CENTRAL_BOOTSTRAP": ('expect={"construction": "data", "bootstrap_seed": None, "jitter_seed": None}',
                             'expect={"construction": "data", "jitter_seed": None}'),
    "NO_UNIVERSE_IDENTITY": ('    if m.get("universe") != f"{band}:{idx}":\n', '    if False:\n'),
    "NO_NULL_REF": ("or want is None:", ":"),
    "NO_CV_IDENTITY": ('m.get("universe") != "CV" or ', ""),
    "NO_CV_FLAG": (' or (m.get("universe_info") or {}).get("cv_control") is not True', ""),
    "G4_NUMERIC_ONLY": ("np.array_equal(sa.xs(cv), sa.xs(central)) and same_bytes(*raw)",
                        "np.array_equal(sa.xs(cv), sa.xs(central))"),
    "G4_NO_DTYPE": ("if any(r.dtype != np.float64 or r.shape != (n,) for r in raw):", "if False:"),
    "MALFORMED_TRACEBACK": ("    except Exception as e:   # a malformed", "    except ZeroDivisionError as e:   # a malformed"),
    "REFUSED_IS_PASS": ("        ok = False\n    print(", "        ok = True\n    print("),
}


def records() -> list[str]:
    sys.path.insert(0, str(HERE))
    import eavail139_2a_gates as g  # noqa: E402
    return [rel for rel, _ in g.RECORDS.values()]


def run_tests(root: Path) -> tuple[int, str]:
    p = subprocess.run([sys.executable, "-B", "-m", "unittest", "-f", "test_eavail139_2a_gates"], cwd=root / REL,
                       capture_output=True, text=True, timeout=600)
    first = next((l for l in p.stderr.splitlines() if l.startswith(("FAIL:", "ERROR:"))), "")
    return p.returncode, first


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="g2a-mut-") as tmp:
        root = Path(tmp)
        for rel in COPY + records():
            (root / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(REPO / rel, root / rel)
        gate = root / REL / GATE
        clean = gate.read_text()
        rc, first = run_tests(root)
        print(f"BASELINE rc={rc} {first}", flush=True)
        if rc != 0:
            return 1
        survived = 0
        for name, (old, new) in MUTANTS.items():
            n = clean.count(old)
            if n != 1:
                print(f"{name} ANCHOR count={n}", flush=True)
                survived += 1
                continue
            gate.write_text(clean.replace(old, new))
            rc, first = run_tests(root)
            gate.write_text(clean)
            # a kill is a named test failing; an import or loader error is BROKEN, which counts against the run
            state = ("KILLED" if first and "_FailedTest" not in first else "BROKEN") if rc != 0 else "SURVIVED"
            survived += state != "KILLED"
            print(f"{name} {state} {first}", flush=True)
        print(f"{len(MUTANTS) - survived}/{len(MUTANTS)} killed", flush=True)
        return 1 if survived else 0


if __name__ == "__main__":
    raise SystemExit(main())
