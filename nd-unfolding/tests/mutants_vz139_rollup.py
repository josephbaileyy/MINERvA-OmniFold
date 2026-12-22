"""Mutants for vz139_rollup: each is one edit, run in a temporary copy against test_vz139_rollup. Prints KILLED,
SURVIVED or INVALID per mutant and exits 1 unless the baseline passes and every mutant is KILLED by a test failure.

    python3 -B nd-unfolding/tests/mutants_vz139_rollup.py [--check]     (--check: only that each edit applies once)
"""
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ND = Path(__file__).resolve().parents[1]
SRC, TEST = (ND / "vz139_rollup.py").read_text(), (ND / "tests/test_vz139_rollup.py").read_text()
M = {
    "FLUX_UNWEIGHTED": ("w if b == sa.FLUX else None", "None"),
    "MINOS_NOT_RESCALED": ("x * scale[i][pti] if b == sa.MINOS else x", "x"),
    "STAT_DIVISOR_N": ("(X.shape[0] - 1)", "X.shape[0]"),
    "SEEDS_DROP_42": ("for s in sa.SEEDS]))", "for s in sa.SEEDS if s != 42]))"),
    "RESP_FULL_SPAN": ("d = (hi - lo) / 2.0", "d = hi - lo"),
    "RESP_LEFT_OUT": ("sup.add(SUPPORT_PREFIX + b, C)\n    files", "pass\n    files"),
    "XTALK_SUMMED": ('for s in bc.PRIMARY}, block', 'for s in bc.PRIMARY + bc.VARIANT}, block'),
    "NORM_FROM_ONE": ("sa.NORM_FRACTION * central[m.rows]", "sa.NORM_FRACTION * np.ones(m.rows.size)"),
    "ACTIVE_TOTAL_SHORT": ("            total += C\n", "            total = C\n"),
    "RVP1PI_KEPT": ("- {sa.DROPPED}) |", ") |"),
    "ROSTER_SET_UNCHECKED": ("        if got != want:\n", "        if False:\n"),
    "SAME_BYTES_ALLOWED": ('if r["sha256"] in seen:', "if False:"),
    "MEMBER_SHA_UNCHECKED": ('sa.require_sha(p, r["sha256"], what)', "pass"),
    "UNIVERSE_NAME_UNCHECKED": (', universe=f"{b}:{i}")', ")"),
    "REPLICA_UNCHECKED": ("seed=seed, bootstrap_seed=b, jitter_seed=100 + b", "seed=seed"),
    "FLUX_OWN_FLUX_UNCHECKED": ('member.startswith(sa.FLUX + "_")', "False"),
    "REAL_CALLED_SYNTHETIC": ("if real != (gate is not None):", "if False:"),
    "REAL_ROW_IGNORED": ('r["input_npz_sha256"] == REAL_INPUTS_SHA256 for', "False for"),
    "GATE_ANY_VERDICT": ('(g.get("reader"), g.get("verdict"),', '(g.get("reader"), "ACCEPT",'),
    "GATE_ANY_DECLARATION": ('g.get("declaration_sha256")) !=', "want) !="),
}


def run(src: str) -> tuple[int, str]:
    with tempfile.TemporaryDirectory() as t:
        (Path(t) / "tests").mkdir()
        (Path(t) / "vz139_rollup.py").write_text(src)
        (Path(t) / "tests/test_vz139_rollup.py").write_text(TEST)
        env = {**os.environ, "PYTHONPATH": str(ND), "PYTHONDONTWRITEBYTECODE": "1"}
        r = subprocess.run([sys.executable, "-B", str(Path(t) / "tests/test_vz139_rollup.py"), "-f"],
                           capture_output=True, text=True, env=env, cwd=t)
    return r.returncode, r.stderr


def main() -> int:
    bad = [k for k, (a, _) in M.items() if SRC.count(a) != 1]
    if bad:
        print("DOES NOT APPLY ONCE:", bad)
        return 1
    if "--check" in sys.argv[1:]:
        print(f"{len(M)} mutants apply")
        return 0
    rc, err = run(SRC)
    if rc:
        print("BASELINE FAILS\n" + err[-2000:])
        return 1
    print("BASELINE\tPASS")
    killed = 0
    for k, (a, b) in M.items():
        rc, err = run(SRC.replace(a, b))
        fails = re.findall(r"^(?:FAIL|ERROR): (\w+)", err, re.M)
        v = "KILLED" if rc and re.search(r"^FAIL: ", err, re.M) else ("INVALID" if rc else "SURVIVED")
        killed += v == "KILLED"
        print(f"{k}\t{v}\t{','.join(sorted(set(fails)))[:160]}", flush=True)
    print(f"{killed}/{len(M)} KILLED")
    return 0 if killed == len(M) else 1


if __name__ == "__main__":
    raise SystemExit(main())
