#!/usr/bin/env python3
"""Mutants of the definition-ratio package, each run against the test module that must kill it.

Each mutant is committed on a throwaway clone of HEAD (test_asc_connect's rig clones that commit); the live tree is
never edited. The unmutated clone must pass both modules first (the baseline). A mutant is KILLED when a named test
fails; a loader error is BROKEN and counts against the run. Each anchor must occur exactly once.
"""
from __future__ import annotations

import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
WT = Path(subprocess.run(["git", "-C", str(HERE), "rev-parse", "--show-toplevel"], capture_output=True, text=True,
                         check=True).stdout.strip())
REL = HERE.relative_to(WT)
S, C, J = "asc_defratio.py", "eav139_asc_connect.sh", "eav139_asc.sbatch"
T_S, T_C = "test_asc_defratio", "test_asc_connect"

MUTANTS = {
    # the definitions (README section 1)
    "ASC_PION_AT_135": (S, "contrib = np.where(a == 211, E - MPI_PM, contrib)", "contrib = np.where(a == 211, E - MPI_V1, contrib)", T_S),
    "STRANGE_BARYON_TOTAL_E": (S, "contrib = np.where(strange_b, E - M_P, contrib)", "contrib = np.where(strange_b, E, contrib)", T_S),
    "NEUTRONS_COUNTED": (S, "excluded = (a == 2112) | is_primary_mu", "excluded = is_primary_mu", T_S),
    "PRIMARY_MUON_COUNTED": (S, "excluded = (a == 2112) | is_primary_mu | ", "excluded = (a == 2112) | ", T_S),
    "NUCLEI_COUNTED": (S, " | (a >= 1000000000)\n", "\n", T_S),
    "ANTI_RULE_MISSING": (S, "anti = np.where(anti_b & ~excluded, E + M_P, contrib)", "anti = contrib", T_S),
    "CLAMP_OFF": (S, "asc_clamp = np.maximum(asc, 0.0)", "asc_clamp = asc", T_S),
    "V2_WRONG_SIGN": (S, "    v2 = v1 - D_V2 * npip\n", "    v2 = v1 + D_V2 * npip\n", T_S),
    "KAON_CLASS_DROPS_K0L": (S, "kaon = (a == 321) | (a == 311) | (pdg == 130) | (pdg == 310)", "kaon = (a == 321) | (a == 311) | (pdg == 310)", T_S),
    # the grid and the gates
    "PZ_GATE_INCLUSIVE": (S, '"pz_lt_20": base & (pz < PZ_MU_MAX)', '"pz_lt_20": base & (pz <= PZ_MU_MAX)', T_S),
    "Q3_UPPER_INCLUSIVE": (S, "(q3 >= lo_hi[0]) & (q3 < lo_hi[1])", "(q3 >= lo_hi[0]) & (q3 <= lo_hi[1])", T_S),
    "PMU_GATE_IS_PZ": (S, '"pmu_lt_20": base & (np.hypot(pt, pz) < PZ_MU_MAX)', '"pmu_lt_20": base & (pz < PZ_MU_MAX)', T_S),
    # the statistics
    "ERR_NO_SHARED_TERM": (S, "err = math.sqrt(oa2 + r * r * ob2 + (1.0 - r) ** 2 * vs) / sb", "err = math.sqrt(oa2 + r * r * ob2) / sb", T_S),
    # the controls and the refusals
    "SHA_UNCHECKED": (S, "            if got != PINS[p][0]:", "            if False:", T_S),
    "ROWS_UNCHECKED": (S, "                if int(z[\"n_rows\"]) != PINS[p][1] or int(z[\"mcgen_row0\"]) != PINS[p][2]:", "                if False:", T_S),
    "K3_UNCHECKED": (S, "    if nbit != n:", "    if False:", T_S),
    "K4_UNCHECKED": (S, "    if np.any(first < 0):", "    if False:", T_S),
    "K5_ROWS_UNCHECKED": (S, 'k5["rows_kept"] == STEP0["rows_kept"]\n', 'True\n', T_S),
    "K5_TOL_LOOSE": (S, "TOL_REL_CHANGE_ABS = 2e-6", "TOL_REL_CHANGE_ABS = 2e-5", T_S),
    "K6_UNCHECKED": (S, 'ctl["K6_pass"] = ctl["K6_pions_at_or_below_139p57"] == 0', 'ctl["K6_pass"] = True', T_S),
    "ATIME_UNCHECKED": (S, "            if (st1.st_atime_ns, st1.st_mtime_ns, st1.st_size) != (st0.st_atime_ns, st0.st_mtime_ns, st0.st_size):", "            if False:", T_S),
    "NOATIME_DROPPED": (S, "        flags |= noatime\n", "        pass\n", T_S),
    "OUTPUT_OVERWRITES": (S, "    if out.exists():\n", "    if False:\n", T_S),
    # the connect
    "FENCE_OFF": (C, 'sys.exit("a job of ours is pending or running: %s" % left[:3] if left else 0)', 'sys.exit(0)', T_C),
    "UNLOGGED_FENCE_OFF": (C, 'sys.exit("unlogged eav139_ jobs: %s" % bad[:3] if bad else 0)', 'sys.exit(0)', T_C),
    "EXEMPT_ANY_EAV139": (C, '    [ "${x#*:}" = eav139_u1c ] || refuse 3', '    true || refuse 3', T_C),
    "RECEIVED_UNCHECKED": (C, '  [ "$(head -n 1 "$4")" = "RECEIVED $n ${h%% *}" ] \\\n', '  true \\\n', T_C),
    "PURGE_OFF": (C, 'sys.exit("STAGE FIRST (within the purge margin): " + "; ".join(near) if near else 0)', 'sys.exit(0)', T_C),
    "REMOTE_SHA_OFF": (C, 'sys.exit(0 if got == want else "remote digests differ', 'sys.exit(0 if True else "remote digests differ', T_C),
    "IRIS_OFF": (C, 'sys.exit(0 if held <= left - 20 else', 'sys.exit(0 if True else', T_C),
    "FETCH_QOS_ANY": (C, 'rows[0][6] == "debug"', 'True', T_C),
    "FETCH_JSON_SHA_OFF": (C, "if line != [got]:", "if False:", T_C),
    "FETCH_CODE_OFF": (C, '    if ran.get(root + "/" + rel) != sha:', '    if False:', T_C),
    "FETCH_PINS_OFF": (C, 'if {p: v["sha256"] for p, v in d["inputs"].items()} != pins:', 'if False:', T_C),
    "FETCH_LISTING_OFF": (C, '[ "$(cat "$OUT/out-listing.txt")" = "f ./defratio.json" ] ||', 'true ||', T_C),
    "JOB_SCRIPT_ALLOW_ATIME": (J, '"$D/out/defratio.json"\n', '"$D/out/defratio.json" --allow-atime\n', T_C),
    "JOB_LIMIT_UP": (J, "#SBATCH -t 00:20:00", "#SBATCH -t 00:40:00", T_C),
}


def git(repo, *a, **kw):
    return subprocess.run(["git", "-C", str(repo), *a], capture_output=True, text=True, **kw)


def run_tests(clone: Path, module: str) -> tuple[int, str]:
    p = subprocess.run([sys.executable, "-B", "-m", "unittest", module], cwd=clone / REL, capture_output=True,
                       text=True, timeout=1800)
    first = next((l for l in p.stderr.splitlines() if l.startswith(("FAIL:", "ERROR:"))), "")
    return p.returncode, first


def main() -> int:
    head = git(WT, "rev-parse", "HEAD", check=True).stdout.strip()
    only = set(sys.argv[1:])
    with tempfile.TemporaryDirectory(prefix="asc-mut-") as tmp:
        clone = Path(tmp) / "repo"
        subprocess.run(["git", "clone", "-q", "--shared", str(WT), str(clone)], check=True)
        git(clone, "-c", "advice.detachedHead=false", "checkout", "-q", head, check=True)
        for module in (T_S, T_C):
            rc, first = run_tests(clone, module)
            print(f"BASELINE {module} head={head} rc={rc} {first}", flush=True)
            if rc != 0:
                return 1
        bad, n = 0, 0
        for name, (fn, old, new, module) in MUTANTS.items():
            if only and name not in only:
                continue
            n += 1
            p = clone / REL / fn
            cnt = p.read_text().count(old)
            if cnt != 1:
                print(f"{name} ANCHOR {cnt}", flush=True)
                bad += 1
                continue
            p.write_text(p.read_text().replace(old, new))
            git(clone, "-c", "user.name=mutant", "-c", "user.email=m@m", "commit", "-q", "-am", name, check=True)
            rc, first = run_tests(clone, module)
            git(clone, "-c", "advice.detachedHead=false", "checkout", "-q", head, check=True)
            loader = "_FailedTest" in first
            state = ("KILLED" if first and not loader else "BROKEN") if rc != 0 else "SURVIVED"
            bad += state != "KILLED"
            print(f"{name} {state} [{module}] {first}", flush=True)
        print(f"{n - bad}/{n} killed", flush=True)
        return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
