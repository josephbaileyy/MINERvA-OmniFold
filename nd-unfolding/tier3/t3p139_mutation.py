#!/usr/bin/env python3
"""Planted faults for t3p139_probe.py: each must make test_t3p139.py fail.

    nice -n 19 python3 -B nd-unfolding/tier3/t3p139_mutation.py [--lanes 4] [--timeout 200]

Every fault is one replacement in a copy of the program; the copy is put in place of the program for that test run only (T3P139_PROGRAM). The files of
the checkout are not touched. The unchanged program runs first and must pass.
"""
import argparse
import concurrent.futures
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
FAULTS = [
    ("C-PAIR reads the last iteration", 'f"xs_k{PAIR_K}"', '"xsec_flat"'),
    ("C-PAIR reads iteration 10", "PAIR_K = 5", "PAIR_K = 10"),
    ("C-PAIR leaves out the truth", ', ((ours, "xtrue_flat"), (closed, "xtrue_flat"))))', "))"),
    ("a closed file's sum isn't checked", "if is_file(closed, PAIRS[s]):", "if True:"),
    ("one comparison is enough", "    ok += [zero_answer(product_path(run_dir, *t)) for t in JOBS[job]]\n    return all(ok)", "    ok += [zero_answer(product_path(run_dir, *t)) for t in JOBS[job]]\n    return any(ok)"),
    ("C-X compares a product with itself", 'product_path(run_dir, "B0", truth, s)', "product_path(run_dir, arm, truth, s)"),
    ("C-X leaves out a job", 'if (job, arm) != ("first", "B0"):', 'if job != "splits":'),
    ("values instead of bits", 'T.same(load(*ours), load(*other))["pass"] is True', "np.array_equal(load(*ours), load(*other).astype(np.float32).astype(float)) or np.allclose(load(*ours), load(*other), rtol=1e-12, atol=0)"),
    ("an unreadable file counts as equal", "    except Exception:\n        ok = False\n    print(f\"{name}", "    except Exception:\n        ok = True\n    print(f\"{name}"),
    ("the reason is printed", "    except Exception:\n        ok = False\n    print(f\"{name}", "    except Exception as e:\n        ok = False\n        print(e)\n    print(f\"{name}"),
    ("the exit code is lost", "return 0 if compare(a.run_dir, a.job, a.pairs) else 1", "return compare(a.run_dir, a.job, a.pairs) and 0"),
    ("C-ZERO isn't decided", "ok = bool(np.all(change <= ZERO_LIMIT))", "ok = True"),
    ("C-ZERO's limit is ten times higher", "FOR_ZERO, ZERO_LIMIT = 1e-4, 1e-5", "FOR_ZERO, ZERO_LIMIT = 1e-4, 1e-4"),
    ("C-ZERO takes a record without number", "(n == 0 and change.any())", "False"),
    ("C-ZERO takes a negative change", "(change < 0).any()", "False"),
    ("the weight for 0 is ten times higher", "FOR_ZERO, ZERO_LIMIT = 1e-4, 1e-5", "FOR_ZERO, ZERO_LIMIT = 1e-3, 1e-5"),
    ("the tracer gets the 0", "    return np.where(r_rows == 0, FOR_ZERO, r_rows), ", "    return r_rows, "),
    ("negative weights are replaced too", "np.where(r_rows == 0, FOR_ZERO, r_rows), ", "np.where(r_rows <= 0, FOR_ZERO, r_rows), "),
    ("a 0 in the tilt is accepted", "if n and truth != GIBUU:", "if False:"),
    ("the recorder's weights are changed", "        zero.update(entries)", "        zero.update(entries)\n        rec.r = np.where(rec.r == 0, 0.5, rec.r)\n        rec.out['fn_true_A'] = rec.fn(rec.wt * rec.r)"),
    ("the old GiBUU file", "return (GIBUU, HYBRID, None, None, None)", "return SPEC_135(GIBUU)"),
    ("the old first split", "(T, \"PRIMARY_SEED\", SPLITS[0]), ", ""),
    ("the ratio's reader is left out", "ratio = ratios139.read_ratio(REPO / HYBRID)", 'ratio = {**ratio, "schema": "s5p-fine-ratio/1", "rho_npz": ratio["rho_npz_def139"]}'),
    ("the settings stay behind", "        for mod, name, value in saved:\n            setattr(mod, name, value)", "        pass"),
    ("this program's pins aren't used", '(T, "CODE_PINS", CODE_PINS), ', ""),
    ("cv.npz isn't checked", ' or T.sha256_path(run_dir / "bank/cv.npz") != BANK_CV[1]', ""),
    ("an existing product isn't refused", "    if product_path(run_dir, arm, truth, split).exists():", "    if False:"),
    ("the access time moves", "    noatime139.install()  # before any file is read\n", ""),
    ("the record doesn't name this program", "Path(__file__).name: T.sha256_path(Path(__file__).resolve())", ""),
    ("an unpinned file", '    "nd-unfolding/s5e_trace.py": ', '    "nd-unfolding/s5e_trace.py.": '),
    ("a wrong sum for a closed file", '2170403: "5', '2170403: "6'),
    ("a wrong sum for the background", '"d1ea28f5', '"d1ea28f6'),
    ("a wrong sum for cv.npz", '"a91ada46', '"a91ada47'),
    ("a wrong path of the events", "/eav139-b1-run2/out/of_inputs", "/eav139-b1-run1/out/of_inputs"),
    ("a wrong path of the background", "/eav139-u1a/lane4/", "/eav139-u1a/lane5/"),
    ("a wrong path of cv.npz", "/out/bank_v2/cv.npz", "/out/bank/cv.npz"),
    ("a wrong sum for the rules", '"8a0cdad3', '"8a0cdad4'),
    ("a wrong sum for the clarification", '"3b9d7bf8', '"3b9d7bf9'),
    ("B0 on one split only in the first job", '[("B0", GIBUU, s) for s in SPLITS] + ', '[("B0", GIBUU, SPLITS[0])] + '),
    ("a longer limit", '"splits": 4.0', '"splits": 5.75'),
]


def run(name: str, text: str, timeout: int) -> tuple[bool, str]:
    with tempfile.TemporaryDirectory(prefix="t3p139-mutant-") as d:
        program = Path(d) / "t3p139_probe.py"
        program.write_text(text)
        env = {**os.environ, "T3P139_PROGRAM": str(program), "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "TMPDIR": d}
        try:
            r = subprocess.run([sys.executable, "-B", str(HERE / "test_t3p139.py"), "-f"], capture_output=True, text=True, env=env, timeout=timeout)
        except subprocess.TimeoutExpired:
            return False, "no answer in time"
    last = [ln for ln in r.stderr.splitlines() if ln.startswith(("FAIL:", "ERROR:"))]
    return r.returncode == 0, last[0][:110] if last else f"rc {r.returncode}"


def main() -> int:
    ap = argparse.ArgumentParser(allow_abbrev=False)
    ap.add_argument("--lanes", type=int, default=4)
    ap.add_argument("--timeout", type=int, default=200)
    a = ap.parse_args()
    text = (HERE / "t3p139_probe.py").read_text()
    for name, old, new in FAULTS:
        if text.count(old) != 1:
            raise SystemExit(f"STOP {name!r}: its text is there {text.count(old)} times")
    ok, why = run("unchanged", text, a.timeout)
    if not ok:
        raise SystemExit(f"STOP the unchanged program fails: {why}")
    print("unchanged: passes")
    with concurrent.futures.ThreadPoolExecutor(a.lanes) as pool:
        res = list(pool.map(lambda f: run(f[0], text.replace(f[1], f[2]), a.timeout), FAULTS))
    for (name, _, _), (passed, why) in zip(FAULTS, res):
        print(f"{'NOT FOUND' if passed or why.startswith(('rc', 'no answer')) else 'found'}: {name}: {why}")
    found = sum(not p and not w.startswith(("rc", "no answer")) for p, w in res)
    print(f"{found} of {len(FAULTS)} faults found")
    return 0 if found == len(FAULTS) else 1


if __name__ == "__main__":
    sys.exit(main())
