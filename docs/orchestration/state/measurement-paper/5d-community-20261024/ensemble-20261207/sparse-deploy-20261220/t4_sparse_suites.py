"""T4 (DIR-OK-SPARSE-DEPLOY-DESIGN-1220): the package suites the class verification and the arrays-a deploys rest on, run
INSIDE a real sparse checkout built the logins' way at REV (sparse_deploy.Deploy), so a test that needs a file outside
the cone fails here.

    python3 -B t4_sparse_suites.py --rev REV [--out TXT] [--cone verify|wrapper] [--trace] [--drop FOLDER]

The verify suites run in a deploy of the verify cone; the arrays-a suites in a deploy of the wrapper cone. Each suite
runs as `python3 -B <file>` from its own directory in the sparse tree (its own TMPDIR, one BLAS thread, nice 19 inherited
from the caller), three at a time. The receipt holds each suite's command, rc and unittest summary line. The verify copy
is first checked against deploy-needs.txt, as login_verify.sh checks it. Exit 0 iff the copy and every suite are OK.

The verify cone holds no test and no fixture, so TEST_SUPPORT adds folders, which could hide a gap. --trace (strace)
answers that: it lists what each program OTHER than a test file (the guard, the verifiers, the logins' shell) opens in
the copy outside the bound cone, and any such path fails the run. It sees files opened by their full path; it does not
see a relative path, a file opened through an open folder, or a mere check that a file exists. --drop leaves one folder out: the run must fail and
name what is missing.
"""
from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import make_deploy_needs as mk  # noqa: E402
import sparse_deploy as sd  # noqa: E402

E = sd.E
#: dirs added to the cone for T4 ONLY, because a TEST module (not deploy code) imports or reads them; T1Imports and
#: --trace show the deploy code never reaches them (or reaches them only inside the cone)
TEST_SUPPORT = {
    "verify": ("nd-unfolding/evw5d", "nd-unfolding/ess_e",   # test_ensemble_class_verify imports ens_capture ->
                                                               # ensemble_data -> evw5d (the guard's (A) path never does)
               f"{E}/verify-arrays-20261211/tests", f"{E}/arrays-a-20261210/tests",
               "docs/orchestration/fleet-power",               # fill_verify_pins.py, which runs on the fleet
               f"{E}/pilot-20261208", f"{E}/ll5d-launch-20261209",   # the writers and logins the tests hold names to
               f"{E}/lateral-redump-20261209", f"{E}/arrays-a-run-20261211",   # real fetched records, as fixtures
               f"{E}/copy-20261209", f"{E}/v2-assembly-checker-20261222"),     # readers of the reports
    "wrapper": ("docs/orchestration/fleet-power",),            # test_arrays_a_scripts' fleet_test_support.py
}
#: tests that read the WHOLE repo by design, so they cannot pass in any sparse tree; they pass in the full tree
#: (the package's own run). T4 passes only if the failures are exactly a subset of these, each by name.
FULL_TREE_ONLY = {
    "test_arrays_a_scripts.py": {"test_the_cancel_names_reach_no_other_lanes_job":
                                 "reads every tracked *.sh in the repo for other lanes' job names"},
}
SUITES = {
    "verify": [*(f"{E}/verify-arrays-20261211/tests/test_{n}.py" for n in (
                   "verify_guard", "scripts_verify", "scripts_f0", "scripts_latredump", "scripts_ll5d",
                   "scripts_roster139", "scripts_second_reader", "verify_guard_f0", "verify_guard_ll5d",
                   "verify_guard_second_reader", "class_manifest_latredump", "periods_parts", "login_sparse_config",
                   "d01_census")),
               f"{E}/class-verifier-20261209/test_class_verify_roster139.py",
               f"{E}/f0-class-verify-20261219/test_verify_f0_class.py",
               f"{E}/class-verifier-20261209/test_class_verify_f0.py"],
    "wrapper": [f"{E}/arrays-a-20261210/tests/test_arrays_a_scripts.py",
                f"{E}/arrays-a-20261210/tests/test_universes139.py",
                f"{E}/arrays-a-20261210/tests/test_cap_arrays_a.py"],
}
#: --trace: what a test's own `python -c` program may open outside the cone: ens_capture's import, for --kind B
INLINE_OK = ("nd-unfolding", "nd-unfolding/evw5d", "nd-unfolding/evw5d/evw5d.py", "nd-unfolding/ess_e/ess_capture.py")
STRACE = ["strace", "-f", "--seccomp-bpf", "-qq", "-s", "4000", "-e", "trace=execve,open,openat", "-e", "signal=none", "-o"]


def outside(trace: Path, w: Path, cone: list[str], rev: str) -> tuple[int, dict[str, set]]:
    """(programs started that are not test files, {program: paths of the copy it opened, or looked for in vain, outside
    the cone}). A child that has not started a program of its own is the test's."""
    prog, seen, n = {}, {}, 0
    for line in trace.open(errors="replace"):
        m = re.match(r"(\d+) +(execve|openat|open)\((.*)", line)
        if not m:
            continue
        pid, call, rest = m.groups()
        text = re.findall(r'"((?:[^"\\]|\\.)*)"', rest)
        if call == "execve":
            if text and not re.search(r"\) = -1 ", line):
                argv = text[1:]
                name = next((a for a in argv[1:] if a.endswith((".py", ".sh"))), None)
                prog[pid] = name.rsplit("/", 1)[-1] if name and "-c" not in argv else "-c" if "-c" in argv else argv[0]
                n += not prog[pid].startswith("test_")
        elif text and f"{w}/" in text[0] and (" = -1 " not in line or "ENOENT" in line):
            rel = os.path.normpath(text[0].split(f"{w}/", 1)[1])
            who = prog.get(pid, "test_ (its own child)")
            if who.startswith("test_") or rel.split("/")[0] in (".git", "."):
                continue
            is_dir = (w / rel).is_dir()
            if sd.in_cone(rel, cone, is_dir) or not sd.types(rev, [rel]) or (who == "-c" and rel in INLINE_OK):
                continue
            seen.setdefault(who, set()).add(rel)
    return n, seen


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--rev", required=True)
    ap.add_argument("--out")
    ap.add_argument("--cone", choices=sorted(SUITES), help="this cone's suites only")
    ap.add_argument("--trace", action="store_true", help="also fail on a path a non-test program opens outside the cone")
    ap.add_argument("--drop", help="leave this one folder out of the cone: the run must then fail")
    a = ap.parse_args(argv)
    rev = sd.git("rev-parse", "--verify", a.rev + "^{commit}", cwd=sd.REPO).strip()
    lines = [f"# t4_sparse_suites.py --rev {rev} ({sd.git('--version').strip()})"]
    ok = True
    base = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    base.update({"OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "MKL_NUM_THREADS": "1"})
    cones = {c: sd.cone(rev, c) for c in SUITES if a.cone in (None, c)}
    if a.drop:
        if not any(a.drop in v for v in cones.values()):
            raise SystemExit(f"--drop {a.drop} is in none of the cones {sorted(cones)}")
        cones = {c: [x for x in v if x != a.drop] for c, v in cones.items()}
        lines.append(f"# WITHOUT {a.drop}")
    read_cone, sd.cone = sd.cone, lambda r, c: cones[c]
    try:
        for cone in cones:
            d = sd.Deploy(rev, cone, extra=TEST_SUPPORT[cone])
            try:
                lines.append(f"## cone {cone} + test support {list(TEST_SUPPORT[cone])}: {sd.count(d.w)} inodes; "
                             f"sparse-checkout list = {sd.git('-C', str(d.w), 'sparse-checkout', 'list').split()}")
                if cone == "verify":
                    lost = [p for p in sd.show(rev, mk.NEEDS).splitlines()
                            if not sd.in_cone(p.rstrip("/"), cones[cone], p.endswith("/"))]
                    lines += [f"THE COPY LACKS A NEEDED PATH: {p}" for p in lost] or ["the copy holds every needed path"]
                    ok = ok and not lost

                def run(rel):
                    t, tmp = d.w / rel, d.tmp / Path(rel).stem
                    if not t.is_file():
                        return rel, None, 0, {}
                    tmp.mkdir()
                    tr = d.tmp / (Path(rel).stem + ".trace")
                    r = subprocess.run([*([*STRACE, str(tr)] if a.trace else []), sys.executable, "-B", t.name],
                                       cwd=t.parent, env={**base, "TMPDIR": str(tmp)}, capture_output=True, text=True,
                                       timeout=3600)
                    return rel, r, *(outside(tr, d.w, cones[cone], rev) if a.trace else (0, {}))

                with ThreadPoolExecutor(3) as pool:
                    results = list(pool.map(run, SUITES[cone]))
                for rel, r, started, seen in results:
                    if r is None:
                        lines.append(f"{rel}: MISSING in the sparse tree")
                        ok = False
                        continue
                    out = r.stdout + r.stderr
                    summ = [l for l in out.splitlines() if l.startswith(("Ran ", "OK", "FAILED"))]
                    lines.append(f"{rel}: rc={r.returncode} {' | '.join(summ[-2:])}")
                    if a.trace:
                        lines.append(f"    {started} programs besides the tests, {sum(map(len, seen.values()))} paths "
                                     f"opened outside the cone")
                        lines += [f"    OUTSIDE THE CONE: {who} opened {p}" for who, ps in sorted(seen.items())
                                  for p in sorted(ps)]
                        ok = ok and not seen
                    if r.returncode != 0:
                        bad = sorted({l.split(" ", 2)[1] for l in out.splitlines() if l.startswith(("FAIL: ", "ERROR: "))})
                        known = FULL_TREE_ONLY.get(Path(rel).name, {})
                        if not bad or set(bad) - set(known):
                            ok = False
                        lines += [f"    {'FULL-TREE-ONLY (' + known[b] + ')' if b in known else 'UNEXPECTED'}: {b}"
                                  for b in bad][:20]
            finally:
                d.close()
    finally:
        sd.cone = read_cone
    lines.append(f"T4 {'OK' if ok else 'FAIL'}")
    text = "\n".join(lines) + "\n"
    print(text, end="")
    if a.out:
        Path(a.out).write_text(text)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
