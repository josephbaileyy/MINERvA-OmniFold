#!/usr/bin/env python3
"""Mutants of the E witness package, on a COPY: one shared clone (``git clone --shared --no-checkout``) of a committed
head in a private temporary directory, sparse-checked-out to this package and the two compare modules, never the live
tree (the form of fs4-t0-fleet's mutants_t0_fleet.py).

    python3 -B mutants_e_witness.py --head SHA [--only ID,...] [--baseline-only]
    python3 -B mutants_e_witness.py --validate      (each mutant's texts occur exactly once in the live files; no tests)

Run it with an interpreter that has numpy (on the fleet /home/agent/miniconda3/bin/python3, never the bare python3).

Each mutant edits e_witness.py, sbatch_e_witness.sh or make_e_witness.py in the clone and runs test_e_witness.py there
(its Generator class reads commits through the clone's shared object store). The baseline (no mutant) must pass first.
A mutant is KILLED when the tests fail, INVALID when one of its texts does not occur exactly once, and SURVIVED when the
tests pass. Exit 0 only if every mutant is killed; 2 on a failed or BAD baseline; 3 if any mutant survived or was
invalid.

The baseline is BAD (DIR-RULING-POWER-SKIP-20261214) when the direct run of test_e_witness.py runs a different number of
tests than unittest's loader finds, when the clone's skips (test id and reason) differ from the live tree's, when any
test skips on the fleet power predicate, or, on Linux, when any test skips at all. --baseline-only stops after the
baseline (exit 0 on PASS).

The clone's temporary directory is removed in a finally, whatever the outcome.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[8]
REL = HERE.relative_to(REPO).as_posix()
SPARSE = (f"/{REL}/", "/nd-unfolding/fs4_manifest.py", "/nd-unfolding/fs4t1_manifest.py")
E, S, G = "e_witness.py", "sbatch_e_witness.sh", "make_e_witness.py"
TESTS = "test_e_witness"
TEST_TIMEOUT = 900


def m(mid, target, what, old, new):
    return (mid, target, what, ((old, new),))


#: Left out as EQUIVALENT (no test can tell them from the original, by design):
#: - load_compare's "imported from nd" check and sys.path.insert -> append: under python3 -I nothing but --nd holds the
#:   compare modules, so the check cannot fire (it guards a future caller that drops -I)
#: - O_EXCL on the record: main refuses an existing record first; O_EXCL closes only the race
#: - the generator's regenerated-queue comparison: at the pinned commits it is equal, so disabling it changes no output
#:   (it fails closed on records that do not exist at these commits)
#: - the job's usage and 40-hex checks on M: any M that is not the deploy's HEAD is refused by the head check next
#: (id, file, what it breaks, ((old, new), ...)): each old occurs exactly once in its file
MUTANTS = [
    # step 4, the root-leaf check (LR's planted-meta refusals)
    m("roots-rowset", E, "a missing row accepted",
      'if set(found) != {"E1_-", "fs4_T0B0_C3_s800008", "fs4_T0B0_B_closure_nuwro"}:',
      'if not set(found) <= {"E1_-", "fs4_T0B0_C3_s800008", "fs4_T0B0_B_closure_nuwro"}:'),
    m("roots-e1-any", E, "E1's root places not compared with the four forcedbins",
      'want = sorted(E1_PLACES) if tid == "E1_-" else []', 'want = got if tid == "E1_-" else []'),
    m("roots-others-any", E, "a root leaf in C3 or closure accepted",
      'want = sorted(E1_PLACES) if tid == "E1_-" else []', 'want = sorted(E1_PLACES) if tid == "E1_-" else got'),
    m("roots-subset", E, "E1 with a forcedbins place missing accepted",
      '        if got != want:\n            raise Stop(f"{tid}: the run root occurs',
      '        if not set(got) <= set(want):\n            raise Stop(f"{tid}: the run root occurs'),
    m("places-lists", E, "values inside lists not walked",
      'return [p for i, v in enumerate(value) for p in places(v, root, f"{prefix}[{i}]")]', "return []"),
    m("places-dicts", E, "dicts inside lists not walked",
      'return [p for k, v in value.items() for p in places(v, root, f"{prefix}.{k}")]', "return []"),
    m("places-equal", E, "a string leaf matches only when it IS the root",
      "return [prefix] if isinstance(value, str) and names_root(value, root) else []",
      "return [prefix] if isinstance(value, str) and value == root else []"),
    m("excluded-kept", E, "EXCLUDED leaves checked too", "        if M._excluded(path):\n            continue\n", ""),
    m("excluded-all", E, "every leaf treated as excluded", "        if M._excluded(path):", "        if True:"),
    m("roots-first-only", E, "only the first run root searched", "        for root in ROOTS:\n",
      "        for root in ROOTS[:1]:\n"),
    m("step4-record", E, "a failed root-leaf check leaves no step-4 record",
      '        rec["steps"].append({"step": 4, "ok": False, "root_places": found})\n', ""),
    # step 3, code identity
    m("code-factors", E, "cell factors in code_sha256 read as digests",
      '            if where == "code_sha256" and k in FACTOR_KEYS:\n                continue\n', ""),
    m("code-digest", E, "a non-digest code value accepted",
      '            if not is_digest(v):\n                raise Stop(f"meta.{where}.{k}',
      '            if False:\n                raise Stop(f"meta.{where}.{k}'),
    m("code-twice", E, "two digests for one file accepted", "if k in out and out[k] != v:", "if False:"),
    m("code-probe", E, "the stability probe digest dropped", '        out["stability_probe.code_sha256"] = sp\n',
      "        pass\n"),
    m("code-none", E, "a reference with no code digest accepted",
      '    if not out:\n        raise Stop("the reference records no code digest")',
      '    if False:\n        raise Stop("the reference records no code digest")'),
    m("code-hex", E, "upper-case or short digests accepted",
      "return isinstance(v, str) and len(v) == 64 and set(v) <= _HEX64", "return isinstance(v, str)"),
    m("ident-unmapped", E, "an unmapped code key skipped",
      "            if rel is None:\n                raise Stop(", "            if rel is None:\n                continue\n                raise Stop("),
    m("ident-digest", E, "a code file off its recorded digest accepted",
      '            if got != digest:\n                raise Stop(f"{tid}: {rel} at',
      '            if False:\n                raise Stop(f"{tid}: {rel} at'),
    # steps 1, 2, 5 and the compare pin
    m("deploy-clean", E, "a dirty deploy accepted", "if head != pin or st:", "if head != pin:"),
    m("deploy-pin", E, "a deploy off its pin accepted", "if head != pin or st:", "if st:"),
    m("deploy-link", E, "a symlinked deploy accepted", "if os.path.islink(d) or not os.path.isdir(d):",
      "if not os.path.isdir(d):"),
    m("ref-sha", E, "a reference off its SHA256SUMS line accepted", '        if got != r["reference_sha256"]:',
      "        if False:"),
    m("edges-sha", E, "an edges file off its pin accepted", '        if got != digest:\n            raise Stop(f"edges/{name}',
      '        if False:\n            raise Stop(f"edges/{name}'),
    m("compare-pin", E, "compare files off their pins imported", '        if got != want:\n            raise Stop(f"compare file',
      '        if False:\n            raise Stop(f"compare file'),
    # compare and main
    m("compare-any", E, "one equal row makes the compare EQUAL",
      'out["equal"] = all(r["equal"] for r in out["rows"].values())',
      'out["equal"] = any(r["equal"] for r in out["rows"].values())'),
    m("compare-self", E, "the witness compared with itself", "n, o = M.read_product(new), M.read_product(old)",
      "n, o = M.read_product(new), M.read_product(new)"),
    m("main-exists", E, "an existing record not refused up front", "    if Path(a.record).exists():", "    if False:"),
    m("main-different-rc", E, "DIFFERENT exits 0", "        return 4\n", "        return 0\n"),
    m("main-stop-rc", E, "a STOP record exits 0", '    if rec.get("ok") is False:', "    if False:"),
    m("main-generic", E, "a non-Stop exception left unrecorded",
      '    except Exception as exc:  # any other failure is a stop too, recorded\n'
      '        rec.update(ok=False, stop=f"{type(exc).__name__}: {exc}")\n', ""),
    # argv
    m("argv-abs", E, "a relative witness root accepted",
      'if not witness.startswith("/") or witness.rstrip("/") != witness or not shm.startswith("/dev/shm/"):',
      'if witness.rstrip("/") != witness or not shm.startswith("/dev/shm/"):'),
    m("argv-slash", E, "a witness root with a trailing / accepted",
      'if not witness.startswith("/") or witness.rstrip("/") != witness or not shm.startswith("/dev/shm/"):',
      'if not witness.startswith("/") or not shm.startswith("/dev/shm/"):'),
    m("argv-shm", E, "a workdir outside /dev/shm accepted",
      'if not witness.startswith("/") or witness.rstrip("/") != witness or not shm.startswith("/dev/shm/"):',
      'if not witness.startswith("/") or witness.rstrip("/") != witness:'),
    m("argv-overlap-eq", E, "the witness root equal to a reference root accepted", "witness == r or ", ""),
    m("argv-overlap-child", E, "a witness root inside a reference root accepted", 'witness.startswith(r + "/") or ', ""),
    m("argv-overlap-parent", E, "a witness root above a reference root accepted",
      ' or r.startswith(witness + "/") for r in ROOTS', " for r in ROOTS"),
    m("argv-e1-shm", E, "E1 with two {SHM} accepted", 'if argv.count("{SHM}") != 1 or ', "if "),
    m("argv-e1-w", E, "E1 with two {W} accepted", 'sum(x.count("{W}") for x in argv) != 1 or ', ""),
    m("argv-e1-out", E, "E1's {W} elsewhere than --out accepted", '!= "{W}/runs/E1":', '!= argv[argv.index("--out") + 1]:'),
    m("argv-e1-script", E, "E1 with another script accepted", 'if argv[0] != "nd-unfolding/fb_pilot_s.py":', "if False:"),
    m("argv-e1-fill", E, "E1's {SHM} left unfilled", '(shm if x == "{SHM}" else x)', "x"),
    m("argv-t0-one-out", E, "a T0 row with two --out accepted", 'if argv.count("--out") != 1:', 'if argv.count("--out") < 1:'),
    m("argv-t0-out-root", E, "a T0 --out off its pinned dir accepted", "    if argv[i] != f\"{root}/{r['out_dir_rel']}\":",
      "    if False:"),
    m("argv-t0-root-else", E, "the T0 root elsewhere in the argv accepted",
      "if any(names_root(x, root) for j, x in enumerate(argv) if j != i):", "if False:"),
    m("argv-t0-bare", E, "a T0 script column with a path accepted", '    if "/" in argv[0]:', "    if False:"),
    m("argv-t0-prefix", E, "the T0 script not run as nd-unfolding/<name>", 'return [f"nd-unfolding/{argv[0]}", *argv[1:]]',
      "return argv"),
    # the job
    m("job-unset", S, "the lane keeps the step's SLURM_CPUS_PER_TASK", "k=$5; unset SLURM_CPUS_PER_TASK", "k=$5;"),
    m("job-source", S, "a row run without its deploy's setup",
      '( source "$d/setup_salloc_env.sh" > "$W/logs/$r.env.log" 2>&1\n', "( :\n"),
    m("job-cd", S, "a row not run from its deploy", '  cd "$d" && { env | LC_ALL=C sort', "  { env | LC_ALL=C sort"),
    m("job-deploy-swap", S, "E1 run from the T0 deploy", '-c "$L" _ E1_- "$D1"', '-c "$L" _ E1_- "$D0"'),
    m("job-pre-ignored", S, "a pre-step STOP ignored", ' 2>&1 || stop 3 "pre-step:', ' 2>&1 || true "pre-step:'),
    m("job-row-rc", S, "a failed row ignored", '[ "$(cat "$W/logs/$r.rc" 2>/dev/null)" = 0 ] || stop 4', "true || stop 4"),
    m("job-different-rc", S, "DIFFERENT exits 0", 'echo "[ew] DIFFERENT: see compare.json"; exit 5 ;;',
      'echo "[ew] DIFFERENT: see compare.json"; exit 0 ;;'),
    m("job-compare-stop", S, "a compare STOP exits 0", '    *) stop 6 "compare:', '    *) true "compare:'),
    m("job-equal-wide", S, "a compare STOP read as EQUAL", "    0) printf", "    0|3) printf"),
    m("job-env-record", S, "a failed environment record ignored",
      '>> "$W/node.txt" 2>&1 || stop 2 "the environment record for $d"', '>> "$W/node.txt" 2>&1 || true'),
    m("job-sums", S, "SHA256SUMS left empty",
      '( cd "$W" && find . -type f ! -name SHA256SUMS ! -name status.json -print0 | sort -z | xargs -0 sha256sum ) '
      '> "$W/SHA256SUMS"', ': > "$W/SHA256SUMS"'),
    m("job-stage", S, "a missing stage accepted", '[ -d "$STAGE" ] && [ ! -L "$STAGE" ] ||', "true ||"),
    m("job-w-exists", S, "an existing W not refused up front", '[ ! -e "$W" ] || { echo "[ew] STOP: $W exists',
      'true || { echo "[ew] STOP: $W exists'),
    m("job-cluster-path", S, "a local test may name a cluster path", "*/pscratch/*|*/global/*) echo", "*/nonesuch/*) echo"),
    m("job-m-head", S, "an M deploy off M accepted", '&& [ "$h" = "$M" ] ||', "||"),
    m("job-m-clean", S, "a dirty M deploy accepted", '&& [ -z "$st" ] ||', "||"),
    m("job-local-flag", S, "outside Slurm without EW_LOCAL_TEST accepted",
      '    [ "${EW_LOCAL_TEST:-}" = 1 ] || { echo "[ew] STOP: outside Slurm', '    true || { echo "[ew] STOP: outside Slurm'),
    # the generator
    m("gen-check-rc", G, "--check passes on drift",
      '            print(f"DRIFT: {PINS.name} differs from what the records give", file=sys.stderr)\n            return 1',
      '            print(f"DRIFT: {PINS.name} differs from what the records give", file=sys.stderr)\n            return 0'),
    m("gen-absent", G, "--check passes with no pins.json", "if not PINS.is_file() or PINS.read_text() != text:",
      "if PINS.is_file() and PINS.read_text() != text:"),
    m("gen-edges-dir", G, "E1's edges dir moved off the reference root", '"edges_dir": f"{E1_ROOT}/edges",',
      '"edges_dir": f"{E1_ROOT}/edges-copy",'),
    m("gen-out-dir", G, "a T0 out_dir_rel left absolute", '"out_dir_rel": out_dir[len(T0_ROOT):].lstrip("/")',
      '"out_dir_rel": out_dir'),
    # LR's owner read 2026-12-15: MAJOR 1, each lane under its reference's environment
    m("lane-t0-nousersite", S, "a t0 lane keeps the job's PYTHONNOUSERSITE",
      "for v in LC_ALL PYTHONDONTWRITEBYTECODE PYTHONNOUSERSITE GIT_CONFIG_NOSYSTEM", "for v in LC_ALL PYTHONDONTWRITEBYTECODE GIT_CONFIG_NOSYSTEM"),
    m("lane-t0-lcall", S, "a t0 lane keeps the job's LC_ALL",
      "for v in LC_ALL PYTHONDONTWRITEBYTECODE PYTHONNOUSERSITE", "for v in PYTHONDONTWRITEBYTECODE PYTHONNOUSERSITE"),
    m("lane-t0-ew", S, "a t0 lane keeps the job's EW_ variables", "GIT_CONFIG_GLOBAL $(compgen -e EW_); do t0u+=", "GIT_CONFIG_GLOBAL; do t0u+="),
    m("lane-e1-inherit", S, "the e1 lane inherits the job's environment", "e1i=(env -i PFBCLEAN=1", "e1i=(env PFBCLEAN=1"),
    m("lane-e1-marker", S, "the e1 lane lacks step (iii)'s PFBCLEAN", "e1i=(env -i PFBCLEAN=1 LC_ALL=C", "e1i=(env -i LC_ALL=C"),
    m("lane-e1-nousersite", S, "the e1 lane lacks PYTHONNOUSERSITE", "LC_ALL=C PYTHONDONTWRITEBYTECODE=1 PYTHONNOUSERSITE=1 GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null)",
      "LC_ALL=C PYTHONDONTWRITEBYTECODE=1 GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null)"),
    m("lane-e1-after", S, "the e1 lane does not export the four values again after the setup",
      '  [ "$k" = e1 ] && eval "$6"\n', ""),
    m("lane-after-all", S, "the t0 lanes also get the e1 values after the setup", '[ "$k" = e1 ] && eval "$6"', 'eval "$6"'),
    m("lane-swap", S, "the E1 row runs under the t0 environment", '"${e1[@]}" /bin/bash --noprofile --norc -c "$L" _ E1_-',
      '"${t0[@]}" /bin/bash --noprofile --norc -c "$L" _ E1_-'),
    m("lane-env-pre", S, "no record of the lane's environment before the setup",
      'env | LC_ALL=C sort > "$W/logs/$r.lane-env-pre.txt"', ":"),
    m("lane-env-post", S, "no record of the lane's environment after the setup",
      'env | LC_ALL=C sort > "$W/logs/$r.lane-env.txt";', ":;"),
    m("lane-site", S, "no site/numpy/lightgbm record per lane", 'python3 -c "$7" > "$W/logs/$r.site.txt" 2>&1', ":"),
    m("node-env", S, "node.txt's Python record not under the lane environment",
      '"${envp[@]}" /bin/bash --noprofile --norc -c \'d=$1', "/bin/bash --noprofile --norc -c 'd=$1"),
    m("node-e1-after", S, "node.txt's e1 record without the values after the setup", '[ "$k" = e1 ] && eval "$3"', ":"),
    m("node-site", S, "node.txt without the site line", 'python3 -VV; python3 -c "$4"', "python3 -VV"),
    # MINOR 2: a root matched as a whole path
    m("roots-substring", E, "a deploy path counts as naming the root",
      'return re.search(re.escape(root) + r"(?![A-Za-z0-9_.-])", s) is not None', "return root in s"),
    m("argv-substring", E, "a deploy path in a t0 argv counts as the root",
      "if any(names_root(x, root) for j, x in enumerate(argv) if j != i):", "if any(root in x for j, x in enumerate(argv) if j != i):"),
    # MINOR 3: step 6, the inputs no pin covers, recorded only
    m("inputs-none", E, "step 6 not recorded", 'rec["steps"].append({"step": 6,', '({"step": 6,'),
    m("inputs-root", E, "a path under a run root recorded", "\n                           and not any(names_root(x, root) for root in ROOTS)})",
      "})"),
    m("inputs-shm", E, "a /dev/shm path recorded", ' and not x.startswith("/dev/shm/")', ""),
    m("inputs-opened", E, "the reference's fs4.opened not recorded",
      '        cand += [x for x in ((m.get("fs4") or {}).get("opened") or []) if isinstance(x, str)]\n', ""),
    m("inputs-alt", E, "the closure's alternative not recorded", 'for k in ("hypothesis", "alternative")]', 'for k in ("hypothesis",)]'),
    m("inputs-cap", E, "a file over INPUT_SHA_MAX hashed", "    elif st.st_size > INPUT_SHA_MAX:", "    elif False:"),
    m("inputs-stops", E, "a missing input stops the job", '        return {"path": path, "error": e.strerror or str(e)}', "        raise"),
    m("gen-probe-map", G, "the probe digest left unmapped",
      '    out["stability_probe.code_sha256"] = "nd-unfolding/estimator_stability_probe.py"\n', ""),
    # DIR-RULING-EW-SRUN-EXPORT-1218: the srun steps under --export=NIL (job 63414737), and the revision on step 3's pairs
    m("srun-export-dropped", S, "srun's steps inherit SLURM_EXPORT_ENV=NIL (an empty environment)",
      'SRUN=(srun --export=ALL --nodes=1', 'SRUN=(srun --nodes=1'),
    m("srun-export-nil", S, "srun's steps get --export=NIL", 'SRUN=(srun --export=ALL --nodes=1', 'SRUN=(srun --export=NIL --nodes=1'),
    m("lane-step-bare-srun", S, "the lane step bypasses SRUN",
      '"${SRUN[@]}" bash -c "$ALL" _ ', 'srun --nodes=1 --ntasks=1 bash -c "$ALL" _ '),
    m("node-step-bare-srun", S, "the node record bypasses SRUN",
      '"${SRUN[@]}" bash -c \'lscpu', 'srun --nodes=1 bash -c \'lscpu'),
    m("srun-replaced", S, "SRUN replaced by the stand-in after the branch", "umask 022\n", "umask 022; SRUN=(env)\n"),
    m("revision-dropped", E, "step 3's pairs carry no revision (a fetched pre.json fails the binding check)",
      '"sha256": digest, "revision": r["deploy_pin"]}', '"sha256": digest}'),
    m("revision-one-pin", E, "every pair names the e1 pin", '"revision": r["deploy_pin"]}', '"revision": pins["e1"]["pin"]}'),
]


def sh(cmd, cwd, **kw):
    return subprocess.run(cmd, cwd=cwd, stdin=subprocess.DEVNULL, capture_output=True, text=True, **kw)


def failed_tests(out):
    return sorted(set(re.findall(r"^(?:FAIL|ERROR): (test_\w+)", out, re.M)))


def run_tests(pkg, env, out=None):
    t = time.monotonic()
    try:
        r = sh(["nice", "-n", "19", sys.executable, "-B", f"{TESTS}.py"], pkg, env=env, timeout=TEST_TIMEOUT)
    except subprocess.TimeoutExpired:
        return None, ["TIMEOUT"], round(time.monotonic() - t, 1)
    if out is not None:
        out.append(r.stdout + r.stderr)
    return r.returncode, failed_tests(r.stdout + r.stderr), round(time.monotonic() - t, 1)


POWER_SKIP = "power predicate refuses"
CENSUS_CODE = f"""
import json, os, sys, unittest
sys.path.insert(0, sys.argv[1])
import {TESTS} as t
def flat(x):
    return [x] if isinstance(x, unittest.TestCase) else [c for y in x for c in flat(y)]
suite = unittest.defaultTestLoader.loadTestsFromModule(t)
n = len(flat(suite))
with open(os.devnull, "w") as dn:
    sys.stdout = dn
    r = unittest.TextTestRunner(stream=dn, verbosity=0).run(suite)
    sys.stdout = sys.__stdout__
print(json.dumps({{"loader": n, "skipped": sorted([c.id(), str(m)] for c, m in r.skipped), "ok": r.wasSuccessful()}}))
"""


def census(pkg, env):
    """{"loader": N, "skipped": {(test id, reason)}} for the tests in pkg, or None if they failed."""
    r = sh(["nice", "-n", "19", sys.executable, "-B", "-c", CENSUS_CODE, str(pkg)], pkg, env=env, timeout=TEST_TIMEOUT)
    try:
        d = json.loads(r.stdout.strip().splitlines()[-1])
    except (IndexError, ValueError):
        return None
    if r.returncode or not d["ok"]:
        return None
    return {"loader": d["loader"], "skipped": {tuple(x) for x in d["skipped"]}}


def baseline_gate(direct_out, copy, live, linux):
    """None when the baseline is a real one; else why it is BAD."""
    if copy is None or live is None:
        return f"the census failed (clone {copy is not None}, live {live is not None})"
    ran = re.findall(r"(?m)^Ran (\d+) tests? in ", direct_out)
    if len(ran) != 1 or int(ran[0]) != copy["loader"]:
        return f"the direct run ran {ran} tests, the loader finds {copy['loader']}"
    if copy["loader"] != live["loader"]:
        return f"the clone loads {copy['loader']} tests, the live tree {live['loader']}"
    power = sorted(t for t, msg in copy["skipped"] | live["skipped"] if POWER_SKIP in msg)
    if power:
        return f"{len(power)} test(s) skip on the power predicate: {power[:3]}"
    if copy["skipped"] != live["skipped"]:
        return (f"the clone's skips differ from the live tree's: extra {sorted(copy['skipped'] - live['skipped'])[:3]}, "
                f"missing {sorted(live['skipped'] - copy['skipped'])[:3]}")
    if linux and copy["skipped"]:
        return f"{len(copy['skipped'])} test(s) skip on Linux: {sorted(copy['skipped'])[:3]}"
    return None


def reset(clone, head):
    for cmd in (["git", "checkout", "-q", "-f", "--detach", head], ["git", "clean", "-q", "-fdx", "--", REL]):
        r = sh(cmd, clone)
        if r.returncode:
            raise SystemExit(f"REFUSED: {' '.join(cmd)}: {r.stderr.strip()}")


_ids = [x[0] for x in MUTANTS]
assert len(_ids) == len(set(_ids)), sorted({i for i in _ids if _ids.count(i) > 1})


def validate(root: Path) -> list:
    bad = []
    for mid, target, _what, edits in MUTANTS:
        src = (root / target).read_text()
        counts = [src.count(old) for old, _ in edits]
        if counts != [1] * len(edits):
            bad.append((mid, target, counts))
    return bad


def run(head, only, baseline_only, base, linux):
    clone = base / "clone"
    for cmd, cwd in ((["git", "clone", "-q", "--shared", "--no-checkout", str(REPO), str(clone)], base),
                     (["git", "sparse-checkout", "set", "--no-cone", *SPARSE], None)):
        r = sh(cmd, cwd or clone)
        if r.returncode:
            raise SystemExit(f"REFUSED: {' '.join(cmd[:3])}: {r.stderr.strip()}")
    env = {**os.environ, "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "MKL_NUM_THREADS": "1",
           "PYTHONDONTWRITEBYTECODE": "1"}
    pkg = clone / REL
    reset(clone, head)
    tracked = sorted(sh(["git", "ls-tree", "-r", "--name-only", head, "--", REL], clone).stdout.split())
    on_disk = sorted(p.relative_to(clone).as_posix() for p in pkg.rglob("*") if p.is_file())
    if tracked != on_disk or not tracked:
        raise SystemExit(f"REFUSED: COPY-CHECK: the clone's package files are not git ls-tree's at {head}")
    print(f"copy-check: {len(on_disk)} package files = git ls-tree {head}", flush=True)
    out = []
    rc, failed, secs = run_tests(pkg, env, out)
    print(f"baseline head={head} rc={rc} failed={failed} seconds={secs}", flush=True)
    if rc != 0:
        print("BASELINE FAILED: no mutant is run")
        return 2
    live, copy = census(HERE, env), census(pkg, env)
    print(f"baseline census: clone {None if copy is None else (copy['loader'], sorted(copy['skipped']))}, "
          f"live {None if live is None else (live['loader'], sorted(live['skipped']))}", flush=True)
    bad = baseline_gate(out[0], copy, live, linux)
    if bad:
        print(f"BASELINE BAD: {bad}: no mutant is run")
        return 2
    print("BASELINE PASS", flush=True)
    if baseline_only:
        return 0
    killed = survived = invalid = timeout = 0
    for mid, target, what, edits in MUTANTS:
        if only and mid not in only:
            continue
        reset(clone, head)
        f = pkg / target
        src = f.read_text()
        counts = [src.count(old) for old, _ in edits]
        if counts != [1] * len(edits):
            print(f"{mid}\tINVALID\tits texts occur {counts} times in {target}\t{what}", flush=True)
            invalid += 1
            continue
        for old, new in edits:
            src = src.replace(old, new)
        f.write_text(src)
        rc, failed, secs = run_tests(pkg, env)
        if rc is None:
            print(f"{mid}\tTIMEOUT\tafter {secs} s (re-run it alone; not counted)\t{target}: {what}", flush=True)
            timeout += 1
            continue
        verdict = "KILLED" if rc else "SURVIVED"
        killed += rc != 0
        survived += rc == 0
        print(f"{mid}\t{verdict}\trc={rc} by={','.join(failed) or '-'} seconds={secs}\t{target}: {what}", flush=True)
    reset(clone, head)
    print(f"mutants: {killed} killed, {survived} survived, {invalid} invalid, {timeout} timeout, "
          f"of {killed + survived + invalid + timeout}")
    return 0 if survived == 0 and invalid == 0 and timeout == 0 else 3


def main(argv=None):
    ap = argparse.ArgumentParser(allow_abbrev=False)
    ap.add_argument("--head")
    ap.add_argument("--only", default="")
    ap.add_argument("--baseline-only", action="store_true")
    ap.add_argument("--validate", action="store_true")
    a = ap.parse_args(argv)
    if a.validate:
        bad = validate(HERE)
        for mid, target, counts in bad:
            print(f"INVALID {mid}: its texts occur {counts} times in {target}")
        print(f"validate: {len(MUTANTS) - len(bad)} of {len(MUTANTS)} mutants apply exactly once")
        return 1 if bad else 0
    if not a.head or not re.fullmatch(r"[0-9a-f]{40}", a.head):
        raise SystemExit("REFUSED: --head is not a 40-hex commit")
    only = {x for x in a.only.split(",") if x}
    unknown = only - set(_ids)
    if unknown:
        raise SystemExit(f"REFUSED: unknown mutant ids {sorted(unknown)}")
    base = Path(tempfile.mkdtemp(prefix="mut-ew-")).resolve()
    try:
        if base == REPO or REPO in base.parents:
            raise SystemExit("REFUSED: the clone must be outside the live tree")
        return run(a.head, only, a.baseline_only, base, sys.platform.startswith("linux"))
    finally:
        shutil.rmtree(base, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
