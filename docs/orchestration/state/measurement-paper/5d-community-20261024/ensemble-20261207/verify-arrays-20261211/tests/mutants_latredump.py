#!/usr/bin/env python3
"""Mutation run for the laterals latredump verify mode and the copy's latredump layout (ibu-chi's
lane/laterals-verify-20261212; the director's ruling 2026-12-11).

Run:  python3 -B tests/mutants_latredump.py --rev <commit> [--check] [--baseline-only] [--only NAME ...]
      [--out results.tsv]

Each mutant names a TARGET file and the suite that must kill it:
  H-   class_manifest_latredump.py    tests/test_class_manifest_latredump.py
  G-   verify_guard.py (latredump)    tests/test_verify_guard.py
  L-   login_verify.sh (latredump)    tests/test_scripts_latredump.py
  SB-  sbatch_verify.sh (latredump)   tests/test_scripts_latredump.py
  CN-  connect_verify.sh (latredump)  tests/test_scripts_latredump.py
  FT-  fetch_verify.sh (latredump)    tests/test_scripts_latredump.py
The copy's latredump layout mutants (LR1-LR5) live in copy-20261209/mutants_ensemble_copy.py, whose mirror refills
the copy package's pins after each mutation (a mutant here would be killed by the pins test alone).
Z-control-<prefix> changes bytes of its target without changing behaviour: it must SURVIVE, or the run is INVALID
(something in that suite pins the file's bytes, and every kill of that target would prove nothing).

Every case runs in ONE `git archive <rev>` copy of the paths the suites need, never in the live tree. For each mutant
the copy's target is replaced by the mutated text and its suite runs with -f (fail fast); the original bytes are
restored after.

Fail closed:
- each mutation must apply exactly as often as declared (default once), or the run stops before any suite runs;
- every suite must pass unmutated first (the baselines), and again after the loop;
- D01 (d01_census.py): the copy carries docs/orchestration/fleet-power/ whole, and each baseline is censused (BAD,
  exit 2, if "Ran N" is not the loader's count, a test skips on the power predicate, or the copy's skips differ from
  the live package's); --baseline-only stops after the baselines of all three suites (exit 0 on PASS);
- a mutant is KILLED when its suite exits non-zero; a timeout counts as killed but is marked.
EXPECTED_SURVIVORS names the mutants no test can kill, each with its reason. Any other survivor is a gap: exit 1.
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
import tarfile
import tempfile
import time
from pathlib import Path

import d01_census

ENS = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207"
PKG = ENS + "/verify-arrays-20261211"
PATHS = (ENS, "docs/orchestration/state/measurement-paper/5d-community-20261024/release-finegrid-20261207",
         "nd-unfolding/ensemble")
SUITES = {   # suite -> (test file, cwd, timeout s)
    "hook": (PKG + "/tests/test_class_manifest_latredump.py", PKG, 120),
    "guard": (PKG + "/tests/test_verify_guard.py", PKG, 300),
    "scripts": (PKG + "/tests/test_scripts_latredump.py", PKG, 120),
}
TARGETS = {   # prefix -> (file, suite)
    "H": (PKG + "/class_manifest_latredump.py", "hook"),
    "G": (PKG + "/verify_guard.py", "guard"),
    "L": (PKG + "/login_verify.sh", "scripts"),
    "SB": (PKG + "/sbatch_verify.sh", "scripts"),
    "CN": (PKG + "/connect_verify.sh", "scripts"),
    "FT": (PKG + "/fetch_verify.sh", "scripts"),
}

# (name, target prefix, old, new, expected count)
M = []


def mut(name, old, new, n=1, target=None):
    M.append((name, target or name.split("-", 1)[0], old, new, n))


# --- controls: bytes change, behaviour does not ---------------------------------------------------------------------
mut("Z-control-H", 'CLASS = "laterals"\n', 'CLASS = "laterals"  # control\n', target="H")
mut("Z-control-G", "# class_manifest_latredump.CLASS\n", "# class_manifest_latredump.CLASS (control)\n", target="G")
mut("Z-control-L", "  SRARGS=(latredump); JN=${J}_lat\n", "  SRARGS=(latredump); JN=${J}_lat  # control\n", target="L")
mut("Z-control-SB", "  GARGS=(--mode latredump)\n", "  GARGS=(--mode latredump)  # control\n", target="SB")
mut("Z-control-CN", "into a NEW verify-<UTC>/ of it)\n", "into a NEW verify-<UTC>/ of it) (control)\n", target="CN")
mut("Z-control-FT", 'F0 submit PW name: $2"; exit 2; }\n', 'F0 submit PW name: $2"; exit 2; }  # control\n',
    target="FT")


# --- the hook ------------------------------------------------------------------------------------------------------
mut("H-pw-path-check-dropped", "        if str(pw) != PW_PATH:", "        if False:")
mut("H-pw-clean-check-dropped", '    if not pw.is_absolute() or any(p in ("", ".", "..") for p in pw.parts[1:]):', "    if False:")
mut("H-dir-flags-rdonly", 'DIR_FLAGS = getattr(os, "O_PATH", os.O_RDONLY) | os.O_DIRECTORY', "DIR_FLAGS = os.O_RDONLY | os.O_DIRECTORY")
mut("H-component-open-follows", "fds[i] = os.open(p, DIR_FLAGS | os.O_NOFOLLOW, dir_fd=fds[i - 1])",
    "fds[i] = os.open(p, DIR_FLAGS, dir_fd=fds[i - 1])")
mut("H-component-open-by-path", "fds[i] = os.open(p, DIR_FLAGS | os.O_NOFOLLOW, dir_fd=fds[i - 1])",
    'fds[i] = os.open(os.path.join("/", *dirs[:i]), DIR_FLAGS)')
mut("H-leaf-open-follows", "fds[-1] = os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fds[-2])",
    "fds[-1] = os.open(parts[-1], os.O_RDONLY | os.O_NONBLOCK, dir_fd=fds[-2])")
mut("H-leaf-open-blocks", "fds[-1] = os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fds[-2])",
    "fds[-1] = os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW, dir_fd=fds[-2])")
mut("H-marker-own-files-unchecked", '    if (products.get("run.json"), marker.get("sha256sums_sha256")) != (', "    if False and (")
mut("H-marker-own-sums-unchecked", 'marker.get("sha256sums_sha256")) != (\n            ENDPOINT_FILES[f"{attempt}/run.json"], ENDPOINT_FILES[f"{attempt}/SHA256SUMS"]):',
    'ENDPOINT_FILES[f"{attempt}/SHA256SUMS"]) != (\n            ENDPOINT_FILES[f"{attempt}/run.json"], ENDPOINT_FILES[f"{attempt}/SHA256SUMS"]):')
mut("H-regular-check-dropped", "if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1:", "if st.st_nlink != 1:")
mut("H-nlink-check-dropped", "if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1:", "if not stat.S_ISREG(st.st_mode):")
mut("H-digest-check-dropped", "    if hashlib.sha256(raw).hexdigest() != digest:", "    if False:")
mut("H-clean-rel-check-dropped", '    if any(p in ("", ".", "..") for p in parts):', "    if False:")
mut("H-json-object-check-dropped", "    if not isinstance(d, dict):\n        raise Refused(f\"{pw / rel} is not a JSON object\")",
    "    if False:\n        raise Refused(f\"{pw / rel} is not a JSON object\")")
mut("H-run-job-check-dropped", 'if run.get("slurm_job") != job or run.get("node") != node:', 'if run.get("node") != node:')
mut("H-run-node-check-dropped", 'if run.get("slurm_job") != job or run.get("node") != node:', 'if run.get("slurm_job") != job:')
mut("H-sums-read-dropped", '    read_pinned(pw, f"{attempt}/SHA256SUMS", ENDPOINT_FILES[f"{attempt}/SHA256SUMS"])\n', "")
mut("H-products-map-check-dropped",
    "    if not isinstance(products, dict) or not all(isinstance(v, str) and cm.HEX.fullmatch(v) for v in products.values()):",
    "    if not isinstance(products, dict):")
mut("H-bitwise-side-fixed", "pair[side] == got", "pair[0] == got")
mut("H-bitwise-len-dropped", "isinstance(pair, list) and len(pair) == 2 and pair[side] == got",
    "isinstance(pair, list) and pair[side] == got")
mut("H-bitwise-side-file-unchecked", "for rel, got in ((sfile, side_sha), (column, column_sha)):",
    "for rel, got in ((column, column_sha),):")
mut("H-bitwise-column-unchecked", "for rel, got in ((sfile, side_sha), (column, column_sha)):",
    "for rel, got in ((sfile, side_sha),):")
for name, old in (("schema", 'rec.get("schema") == RUN_SCHEMA and '), ("pass", 'rec.get("pass") == which and '),
                  ("pass-all", 'rec.get("pass_all") is True\n                and '),
                  ("table", 'rec.get("table") == want_table and ')):
    mut(f"H-record-{name}-unchecked", old, "")
mut("H-record-job-unchecked", ' and rec.get("slurm_job") == job):', "):")
mut("H-record-table-path-not-record-pw", 'want_table = {"path": f"{RECORD_PW}/{TABLE_REL}"',
    'want_table = {"path": f"{PW_PATH}/{TABLE_REL}"')
mut("H-crep-schema-unchecked", 'crep.get("schema") == CREPEAT_SCHEMA and crep.get("pass") is True',
    'crep.get("pass") is True')
mut("H-crep-pass-unchecked", 'crep.get("schema") == CREPEAT_SCHEMA and crep.get("pass") is True',
    'crep.get("schema") == CREPEAT_SCHEMA')
mut("H-endpoint-count-unchecked", "    if len(names) != N_ENDPOINTS or len(set(names)) != N_ENDPOINTS or not all(",
    "    if len(set(names)) != len(names) or not all(")
mut("H-endpoint-unique-unchecked", "    if len(names) != N_ENDPOINTS or len(set(names)) != N_ENDPOINTS or not all(",
    "    if len(names) != N_ENDPOINTS or not all(")
mut("H-endpoint-name-unchecked", "            isinstance(n, str) and cm.NAME.fullmatch(n) for n in names):",
    "            isinstance(n, str) for n in names):")
mut("H-record-endpoints-unchecked", "        if sorted(obj(rec.get(\"endpoints\"))) != sorted(names):", "        if False:")
for name, old, new in (
        ("main-step", "if not (step_ok(m) and step_ok(r) and ", "if not (step_ok(r) and "),
        ("repeat-step", "if not (step_ok(m) and step_ok(r) and ", "if not (step_ok(m) and "),
        ("nodes-differ", "                and nodes[0] != nodes[1] and c.get(\"pass\") is True",
         "                and c.get(\"pass\") is True"),
        ("crep-row-pass", 'and nodes[0] != nodes[1] and c.get("pass") is True and c.get("nodes") == nodes',
         'and nodes[0] != nodes[1] and c.get("nodes") == nodes'),
        ("crep-row-nodes", ' and c.get("nodes") == nodes\n', "\n"),
        ("crep-row-jobs", 'and c.get("jobs") == jobs and ', "and ")):
    mut(f"H-{name}-unchecked", old, new)
mut("H-step-rc-unchecked", 'return obj(row.get("step")).get("rc") == 0 and obj(row.get("test_iv")).get("pass") is True',
    'return obj(row.get("test_iv")).get("pass") is True')
mut("H-step-iv-unchecked", 'return obj(row.get("step")).get("rc") == 0 and obj(row.get("test_iv")).get("pass") is True',
    'return obj(row.get("step")).get("rc") == 0')
mut("H-ref-npz-unchecked", ' and ref_name.endswith(".npz")', "")
mut("H-ref-sha-unchecked", "\n                and cm.HEX.fullmatch(str(ref_sha))):", "):")
mut("H-witness-job-is-main", 'jobs[1], nodes[1], c["bitwise"], 1)', 'jobs[0], nodes[1], c["bitwise"], 1)')
mut("H-witness-side-is-main", 'jobs[1], nodes[1], c["bitwise"], 1)', 'jobs[1], nodes[1], c["bitwise"], 0)')
mut("H-jobs-swapped", 'JOBS = ("62963095", "62963096")', 'JOBS = ("62963096", "62963095")')
mut("H-output-overwrites", 'with path.open("x", encoding="ascii") as fh:', 'with path.open("w", encoding="ascii") as fh:')
mut("H-class-choice-open", 'ap.add_argument("--class", dest="cls", required=True, choices=(CLASS,))',
    'ap.add_argument("--class", dest="cls", required=True)')

# --- the guard's latredump lines -----------------------------------------------------------------------------------
mut("G-latredump-loads-arrays-hook", '(LAT_MANIFEST, "class_manifest_latredump") if a.mode == "latredump"',
    '(LAT_MANIFEST, "class_manifest_latredump") if a.mode == "__never__"')
mut("G-verify-loads-lat-hook", '(LAT_MANIFEST, "class_manifest_latredump") if a.mode == "latredump"',
    '(LAT_MANIFEST, "class_manifest_latredump") if a.mode in ("latredump", "verify")')
mut("G-lat-pw-path-unchecked", '(a.mode == "latredump" and str(pw) != LAT_PW_PATH) or ', "")
mut("G-lat-pw-name-only", 'str(pw) != LAT_PW_PATH) or', 'pw.name != LAT_PW) or')
mut("G-other-mode-takes-lat-pw", ' or (a.mode != "latredump" and pw.name == LAT_PW):', ":")
mut("G-record-mode-dropped", '        rec["mode"] = "latredump"', "        pass")
mut("G-record-hook-path-arrays", 'str(LAT_MANIFEST if a.mode == "latredump" else CLASS_MANIFEST)', "str(CLASS_MANIFEST)")
mut("G-last-line-mode-dropped", '**({"mode": "latredump"} if a.mode == "latredump" else {})', "**{}")
mut("G-latredump-takes-sr-args", '(a.mode in ("verify", "latredump") and', '(a.mode in ("verify",) and')
mut("G-latredump-class-unchecked", "    if a.mode == \"latredump\" and a.cls != LAT_CLASS:", "    if False:")

# --- login_verify.sh's latredump lines -----------------------------------------------------------------------------
mut("L-ordered-ids-unchecked", '  [ "${ids[*]}" = "62963094 62963095 62963096" ] ||', "  true ||")
mut("L-jobid-files-first", '[ "$MODE" = latredump ] && JF=(dump main repeat)', '[ "$MODE" = __never__ ] && JF=(dump main repeat)')
mut("L-class-unchecked", '  [ "$CLS" = laterals ] || { echo "STOP latredump verifies', '  true || { echo "STOP latredump verifies')
mut("L-pw-name-unchecked", '  [ "$PWN" = ensemble-latredump-20261210b ] ||', "  true ||")
mut("L-job-names-swapped", "TAG=lat; JFIRST=enslat_dump; JMAIN=enslat_main; JREP=enslat_repeat",
    "TAG=lat; JFIRST=enslat_dump; JMAIN=enslat_repeat; JREP=enslat_main")
mut("L-usage-count-loose", '{ [ "$MODE" = latredump ] && [ "$#" -eq 4 ]; }', '{ [ "$MODE" = latredump ] && [ "$#" -ge 4 ]; }')
mut("L-guard-mode-verify", "  SRARGS=(latredump); JN=${J}_lat", "  SRARGS=(verify); JN=${J}_lat")
mut("L-job-name-plain", "  SRARGS=(latredump); JN=${J}_lat", "  SRARGS=(latredump); JN=${J}")
mut("L-publish-as-verify", 'publish "SUBMITTED latredump=$vj', 'publish "SUBMITTED verify=$vj')

# --- sbatch / connect / fetch --------------------------------------------------------------------------------------
mut("SB-class-unchecked", '  [ "$CLS" = laterals ] || stop "latredump', '  true || stop "latredump')
mut("SB-guard-args-dropped", "  GARGS=(--mode latredump)", "  GARGS=()")
mut("SB-pw-unchecked", '  [ "$PW" = /pscratch/sd/j/josephrb/ensemble-latredump-20261210b ] || stop', "  true || stop")
mut("SB-count-loose", 'elif [ "$#" -eq 5 ] && [ "$GMODE" = latredump ]; then', 'elif [ "$#" -ge 5 ] && [ "$GMODE" = latredump ]; then')
mut("CN-usage-unchecked", '[ "$#" -eq 4 ] || { [ "$#" -eq 5 ] && [ "$5" = --check-only ]; } || { echo "REFUSED: usage: <sha> <token> latredump',
    'true || { echo "REFUSED: usage: <sha> <token> latredump')
mut("CN-pw-name-other", "M=$4; CLS=laterals; PWN=ensemble-latredump-20261210b;", "M=$4; CLS=laterals; PWN=ensemble-latredump-20261210a;")
mut("CN-login-mode-verify", "bash -s $M latredump $CLS $PWN", "bash -s $M verify $CLS $PWN")
mut("CN-fetch-refuses-lat-pw", ' || "$PWN" = ensemble-latredump-20261210b || "$PWN" =~ ^eav139-f0-submit-',
    ' || "$PWN" =~ ^eav139-f0-submit-')   # F0 PR-2 added the f0 clause after it
mut("FT-refuses-lat-pw", " || $2 = ensemble-latredump-20261210b || $2 =~ ^eav139-f0-submit-", " || $2 =~ ^eav139-f0-submit-")

EXPECTED_SURVIVORS: dict = {
    "H-json-object-check-dropped": "equivalent: a pinned record, table or run.json that is not an object fails its first "
                                   ".get() with AttributeError, which main() also turns into STOP, rc 2",
    "H-endpoint-unique-unchecked": "equivalent: a repeated table name can never equal the records' endpoint keys (dict "
                                   "keys are unique), and the next check compares those sorted lists",
}
if not hasattr(os, "O_PATH"):
    EXPECTED_SURVIVORS["H-dir-flags-rdonly"] = ("this os has no O_PATH, so DIR_FLAGS is O_RDONLY | O_DIRECTORY either way; "
                                                "the search-only-ancestor test kills it on Linux")


def sh(cmd, **kw):
    return subprocess.run(cmd, check=True, **kw)


def suite_env():
    return {"PATH": "/usr/bin:/bin", "HOME": os.environ.get("HOME", "/tmp"),
            "TMPDIR": os.environ.get("TMPDIR", "/tmp"), "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1"}


def run_suite(root: Path, suite: str):
    test, cwd, timeout = SUITES[suite]
    env = suite_env()
    t0 = time.time()
    try:
        r = subprocess.run([sys.executable, "-B", str(root / test), "-f"], capture_output=True, text=True,
                           env=env, cwd=str(root / cwd), timeout=timeout)
    except subprocess.TimeoutExpired:
        return "timeout", time.time() - t0, ""
    first = next((l for l in r.stderr.splitlines() if l.startswith(("FAIL:", "ERROR:"))), "")
    return r.returncode, time.time() - t0, first


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--rev", required=True)
    ap.add_argument("--check", action="store_true", help="only verify that every mutation applies")
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--baseline-only", action="store_true", help="stop after the censused baselines (exit 0 on PASS)")
    ap.add_argument("--out")
    a = ap.parse_args()
    repo = Path(subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True,
                               check=True).stdout.strip())
    rev = subprocess.run(["git", "-C", str(repo), "rev-parse", "--verify", a.rev + "^{commit}"],
                         capture_output=True, text=True, check=True).stdout.strip()
    src = {p: subprocess.run(["git", "-C", str(repo), "show", f"{rev}:{f}"], capture_output=True, text=True,
                             check=True).stdout for p, (f, _) in TARGETS.items()}
    names = [m[0] for m in M]
    if len(set(names)) != len(names) or any(m[1] not in TARGETS for m in M):
        print("STOP: duplicate mutant names, or a name without a known target prefix", file=sys.stderr)
        return 2
    todo = [m for m in M if not a.only or m[0] in a.only]
    if a.only and len(todo) != len(a.only):
        print(f"STOP: unknown --only names: {sorted(set(a.only) - set(names))}", file=sys.stderr)
        return 2
    bad = [(n, src[t].count(o), k) for n, t, o, _, k in todo if src[t].count(o) != k]
    if bad:
        print(f"STOP: mutations that do not apply as declared (name, found, expected): {bad}", file=sys.stderr)
        return 2
    if a.check:
        print(f"OK: {len(todo)} mutations apply at {rev}")
        return 0
    suites = sorted(SUITES) if a.baseline_only else sorted({TARGETS[t][1] for _, t, _, _, _ in todo})
    with tempfile.TemporaryDirectory(prefix="latmut-") as td:
        root = Path(td)
        arc = root / "a.tar"
        with open(arc, "wb") as fh:
            sh(["git", "-C", str(repo), "archive", rev, *PATHS, d01_census.FLEET_POWER], stdout=fh)
        with tarfile.open(arc) as tf:
            tf.extractall(root, filter="tar")
        arc.unlink()
        for t, (f, _) in TARGETS.items():
            if (root / f).read_text() != src[t]:
                print(f"STOP: the archived {f} is not the file at rev", file=sys.stderr)
                return 2
        why = d01_census.fleet_power_whole(repo, rev, root)
        if why:
            print(f"STOP: {why}", file=sys.stderr)
            return 2
        for s in suites:
            rc, secs, first = run_suite(root, s)
            print(f"baseline:{s}\trc={rc}\t{secs:.1f}s\t{first}", flush=True)
            if rc != 0:
                print(f"STOP: the unmutated copy does not pass the {s} suite", file=sys.stderr)
                return 2
        for s in suites:
            test, cwd, timeout = SUITES[s]
            if cwd != PKG or not test.startswith(PKG + "/"):
                print(f"STOP: the {s} suite is not under {PKG}", file=sys.stderr)
                return 2
            bad, lines = d01_census.gate(root / PKG, repo / PKG, [test[len(PKG) + 1:]], suite_env(), timeout)
            for l in lines:
                print(l, flush=True)
            if bad:
                print(f"STOP: BASELINE BAD: {bad}", file=sys.stderr)
                return 2
        print("BASELINE PASS", flush=True)
        if a.baseline_only:
            return 0
        rows, gaps, invalid = [], [], []
        for name, t, old, new, k in todo:
            f, suite = TARGETS[t]
            path = root / f
            orig = path.read_bytes()
            path.write_text(src[t].replace(old, new))
            try:
                rc, secs, first = run_suite(root, suite)
            finally:
                path.write_bytes(orig)
            killed = rc != 0
            if name.startswith("Z-control-"):
                verdict = "INVALID" if killed else "CONTROL-SURVIVED"
                if killed:
                    invalid.append(name)
            else:
                verdict = "KILLED" if killed else ("SURVIVED-EXPECTED" if name in EXPECTED_SURVIVORS else "SURVIVED")
            if verdict == "SURVIVED":
                gaps.append(name)
            note = EXPECTED_SURVIVORS.get(name, "") if not killed else first
            rows.append(f"{name}\t{suite}\t{verdict}\t{rc}\t{secs:.1f}\t{note}")
            print(rows[-1], flush=True)
        for s in suites:
            rc, secs, first = run_suite(root, s)
            print(f"baseline-after:{s}\trc={rc}\t{secs:.1f}s\t{first}", flush=True)
            if rc != 0:
                print(f"STOP: the restored copy does not pass the {s} suite", file=sys.stderr)
                return 2
        summary = (f"# rev {rev}; {len(rows)} mutants; killed {sum(chr(9) + 'KILLED' + chr(9) in r for r in rows)}; "
                   f"expected survivors {sum('SURVIVED-EXPECTED' in r for r in rows)}; gaps {len(gaps)} {gaps}; "
                   f"controls survived {sum('CONTROL-SURVIVED' in r for r in rows)}; invalid {len(invalid)} {invalid}")
        print(summary)
        if a.out:
            Path(a.out).write_text(summary + "\nname\tsuite\tverdict\trc\tseconds\tnote\n" + "\n".join(rows) + "\n")
    return 2 if invalid else 1 if gaps else 0


if __name__ == "__main__":
    sys.exit(main())
