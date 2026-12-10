"""Mutants of the LL5D pilot part, on a COPY: one shared clone (``git clone --shared``) at a committed head, never
the live tree.

    python3 -I -B mutants_pilot_part.py --clone DIR --head SHA [--only ID,...]

Each mutant edits make_pilot_part.py (a change-class block or a table rule), regenerates the package in the clone
(``--write``) and runs test_pilot_part.py there. Mutating the generated files directly would only test the byte checks,
so the mutants live in the generator and reach the driver, the tables and the scripts through it. The baseline (no
mutant) must pass first. A mutant is KILLED when the tests fail. It is INVALID when the generator itself refuses, and
SURVIVED when the tests pass.
"""
import argparse
import os
import re
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[6]
REL = HERE.relative_to(REPO).as_posix()
GEN = "make_pilot_part.py"

#: (id, what it breaks, old, new): each old occurs exactly once in make_pilot_part.py
MUTANTS = [
    ("which", "S4: gates() called with which=main", 'which="debug", set="rerun"', 'which="main", set="rerun"'),
    ("set", "S4: gates() on set new", 'which="debug", set="rerun"', 'which="debug", set="new"'),
    ("cmd", "S4: the cmd check skipped", 'if x["cmd"] != want or x.get("repeat")', 'if False and x.get("repeat")'),
    ("rehash", "S4: an endpoint's re-hash ignored", 'if got != r["sha256"]:\n            raise Refused(f"endpoint',
     'if False:\n            raise Refused(f"endpoint'),
    ("link", "S4: a linked endpoint accepted", "        if p.is_symlink() or not p.is_file():\n            raise Refused(f\"endpoint",
     "        if not p.exists():\n            raise Refused(f\"endpoint"),
    ("fence", "S4: the endpoint fence check skipped", 'if not os.path.isabs(r["path"]) or fenced(r["path"], roots):',
     'if not os.path.isabs(r["path"]):'),
    ("count", "S4: a short endpoint list accepted",
     '            or len({r["path"] for r in rows}) != N_ENDPOINTS:\n        raise Refused(f"the endpoint manifest lists',
     '            or len({r["path"] for r in rows}) != N_ENDPOINTS:\n        pass  # (f"the endpoint manifest lists'),
    ("checks", "S5: member checks never run", "            if att.get(\"writer\") == rll.WRITER:\n                row[\"checks\"]",
     "            if False:\n                row[\"checks\"]"),
    ("stop", "S5: a failed member check left PASS",
     'if row["verdict"] == "PASS" and not row["checks"]["pass"]:\n                    row["verdict"] = "STOP"',
     'if row["verdict"] == "PASS" and not row["checks"]["pass"]:\n                    pass'),
    ("raise", "S5: a member check that raises counts as a pass", 'return {"pass": False, "error": f"{type(exc).__name__}: {exc}"}',
     'return {"pass": True, "error": f"{type(exc).__name__}: {exc}"}'),
    ("sealed", "S3: --sealed under --root accepted", 'ap.error("--sealed must be absolute and outside --root and --main-root',
     'print("--sealed must be absolute and outside --root and --main-root'),
    ("member", "tables: member 8 written as a string", 'picks = [(8, declared_member(8))', 'picks = [("8", declared_member(8))'),
    ("pairs", "tables: the central's pair moved", "[('\"--pairs=1:101\"', '\"--pairs=-:-\"', 1)], \"m1-float32/argv.json\")",
     "[('\"--pairs=1:101\"', '\"--pairs=1:-\"', 1)], \"m1-float32/argv.json\")"),
    ("mkseal", "login: the sealed directory not reserved", "'mkdir -m 0700 \"$SEALED\" || stop \"could not reserve $SEALED (exists?)\"\\n'",
     "''"),
    ("sumsck", "login: the pilot part's tables not checked", "'(cd \"$PW/tables/part\" && sha256sum -c \"$W/$HPP/tables/SHA256SUMS\")",
     "'(cd \"$PW/tables/part\" && true \"$W/$HPP/tables/SHA256SUMS\")"),
    ("specck", "sbatch: the table specs not checked", "|| stop \"$s is not <PW>/tables/...:<sha256>\"; done\\n'",
     "|| true; done\\n'"),
    ("xargs", "sbatch: the driver's options dropped", "('--roster \"$ROSTER\" \"${T[@]}\"\\n', '--roster \"$ROSTER\" \"${T[@]}\" \"${X[@]}\"\\n', 2)",
     "('--roster \"$ROSTER\" \"${T[@]}\"\\nfi', '--roster \"$ROSTER\" \"${T[@]}\"\\nfi', 1)"),
    # S7 (C-LAT and C-SURR): each through the fixture with the real bound modules, or the record/bound tests
    ("s7lat", "S7: C-LAT never run", '        c_lat[b] = lat.check_lat(b, du[b], UE, FE, ins["U16"], ins["delta16"][b])\n',
     '        c_lat[b] = {"band": b, "max_rel": 0.0, "rtol": 1e-12, "vanished": False, "pass": True}\n'),
    ("s7rtol", "S7: C-SURR's bound widened", "    ok = bool(max_rel <= SURR_RTOL)\n", "    ok = bool(max_rel <= 1e-6)\n"),
    ("s7ref", "S7: the reference takes the endpoint-ordered Δ_b, not rm[\"deltas\"]",
     'reference = fs.surrogate(X_raw, [draw], rm_deltas, ins["s1"]["f"], X_T)',
     'reference = fs.surrogate(X_raw, [draw], ins["delta16"], ins["s1"]["f"], X_T)'),
    ("s7f", "S7: f^∪ swapped for x_T^∪", "x_T_u.ravel(), f_u.ravel(),", "x_T_u.ravel(), x_T_u.ravel(),"),
    ("s7seal", "S7: the arrays written beside the toy (a fetched root)", 'np.savez(sealed / "c_surr.npz"',
     'np.savez(toy.parent / "c_surr.npz"'),
    ("s7argmin", "S7: the mirror's pivot is the argmin", "k = int(np.argmax(np.diag(B)))", "k = int(np.argmin(np.diag(B)))"),
    ("s7sign", "S7: the mirror's endpoint order swapped (deltas negated)", "deltas[b] = 2 * v\n", "deltas[b] = -2 * v\n"),
    ("s7stop", "S7: a failed check is not a STOP", '"stop": not (ok and all(r["pass"] for r in c_lat.values())),',
     '"stop": False,'),
    ("s7catch", "S7: a SystemExit refusal escapes the step", "except (Exception, SystemExit) as exc:", "except Exception as exc:"),
    ("s7tar", "s7_refs: the tar's size and md5 not compared", '    if (size, h.hexdigest()) != (ref["tar_bytes"], ref["tar_md5"]):\n',
     "    if False:\n"),
    ("s7tarcall", "s7_refs: check_tar never called", "'                check_tar(tars[ref[\"hpss_tar\"]], ref)\\n'", "''"),
    ("s7fence", "S7: S1's staged file not fenced", "    if fenced(p, fence_roots(wrapper, fence)):\n", "    if False:\n"),
    ("s7origin", "S7: a module loaded from elsewhere accepted",
     '        if Path(m.__file__).resolve().parent not in (nd, nd / "ensemble"):\n', "        if False:\n"),
    ("s7pin", "S7: the bound sha256 not compared",
     '        if got != want:\n            raise Refused(f"S7: {n}.py is {got}, not the bound {want}")',
     '        if False:\n            raise Refused(f"S7: {n}.py is {got}, not the bound {want}")'),
    ("s7s1sha", "S7: S1's digest not compared", "    if got != want:\n        raise Refused(f\"S7: {p} is {got}, not S1's {want}\")",
     "    if False:\n        raise Refused(f\"S7: {p} is {got}, not S1's {want}\")"),
    ("s7skip", "S7: run after a failed attempt",
     '        if not all(r.get("verdict") == "PASS" for r in record["attempts"].values()):\n', "        if False:\n"),
    ("s7reread", "S7: an endpoint's re-read hash ignored", '        if got != r["sha256"]:\n            raise Refused(f"S7: endpoint',
     '        if False:\n            raise Refused(f"S7: endpoint'),
    ("s7call", "S7: called in every pass",
     '        if a.which == "main":\n            record["c_surr"] = c_surr_step(a, wrapper, attempts, root, record)\n',
     '        if True:\n            record["c_surr"] = c_surr_step(a, wrapper, attempts, root, record)\n'),
]


def sh(cmd, cwd, **kw):
    return subprocess.run(cmd, cwd=cwd, stdin=subprocess.DEVNULL, capture_output=True, text=True, **kw)


def failed_tests(out):
    return sorted(set(re.findall(r"^(?:FAIL|ERROR): (test_\w+)", out, re.M)))


def run_tests(pkg, env):
    t = time.monotonic()
    r = sh(["nice", "-n", "19", sys.executable, "-B", "test_pilot_part.py"], pkg, env=env)
    return r.returncode, failed_tests(r.stdout + r.stderr), round(time.monotonic() - t, 1)


def reset(clone, head):
    for cmd in (["git", "checkout", "-q", "-f", "--detach", head], ["git", "clean", "-q", "-fdx", "--", REL]):
        r = sh(cmd, clone)
        if r.returncode:
            raise SystemExit(f"REFUSED: {' '.join(cmd)}: {r.stderr.strip()}")


def main(argv=None):
    ap = argparse.ArgumentParser(allow_abbrev=False)
    ap.add_argument("--clone", type=Path, required=True)
    ap.add_argument("--head", required=True)
    ap.add_argument("--only", default="")
    a = ap.parse_args(argv)
    if not re.fullmatch(r"[0-9a-f]{40}", a.head):
        raise SystemExit("REFUSED: --head is not a 40-hex commit")
    clone = a.clone.resolve()
    if clone == REPO or REPO in clone.parents or clone in REPO.parents:
        raise SystemExit("REFUSED: the clone must be outside the live tree")
    if not clone.exists():
        r = sh(["git", "clone", "-q", "--shared", "--no-checkout", str(REPO), str(clone)], REPO.parent)
        if r.returncode:
            raise SystemExit(f"REFUSED: clone: {r.stderr.strip()}")
    env = {**os.environ, "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "MKL_NUM_THREADS": "1",
           "PYTHONDONTWRITEBYTECODE": "1"}
    pkg = clone / REL
    only = {x for x in a.only.split(",") if x}
    reset(clone, a.head)
    rc, failed, secs = run_tests(pkg, env)
    print(f"baseline head={a.head} rc={rc} failed={failed} seconds={secs}", flush=True)
    if rc != 0:
        print("BASELINE FAILED: no mutant is run")
        return 2
    killed = survived = invalid = 0
    for mid, what, old, new in MUTANTS:
        if only and mid not in only:
            continue
        reset(clone, a.head)
        gen = pkg / GEN
        src = gen.read_text()
        if src.count(old) != 1:
            print(f"{mid}\tINVALID\tits text occurs {src.count(old)} times in {GEN}\t{what}", flush=True)
            invalid += 1
            continue
        gen.write_text(src.replace(old, new))
        w = sh([sys.executable, "-I", "-B", GEN, "--write"], pkg, env=env)
        if w.returncode:
            print(f"{mid}\tINVALID\tthe generator refused (rc {w.returncode}): {w.stderr.strip()[-200:]}\t{what}", flush=True)
            invalid += 1
            continue
        rc, failed, secs = run_tests(pkg, env)
        verdict = "KILLED" if rc else "SURVIVED"
        killed += rc != 0
        survived += rc == 0
        print(f"{mid}\t{verdict}\trc={rc} by={','.join(failed) or '-'} seconds={secs}\t{what}", flush=True)
    reset(clone, a.head)
    print(f"mutants: {killed} killed, {survived} survived, {invalid} invalid, of {killed + survived + invalid}")
    return 0 if survived == 0 and invalid == 0 else 3


if __name__ == "__main__":
    sys.exit(main())
