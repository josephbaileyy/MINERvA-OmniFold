"""Mutation run for IBUCOV-F's bulk package (BINDING-3 amendment 5): each mutant must make the bulk test suite fail.

Each mutant is applied to a COPY laid out at the repository depth (nothing here is edited): this directory's files,
the bound package files, the stage receipt, the CPU pilot's verdict, the two recorded central_G18 products (which
test_ibucovf_gpu, imported by the bulk tests, reads), and links to the repository's nd-unfolding and 2d-unfolding. A
template mutant re-renders the bulk driver in the copy. The runner refuses (exit 7, CLASS-LIST) unless the test file's
TestCase classes are CLASSES.
usage: OMP_NUM_THREADS=1 nice -n 10 python3 -I -B mutants_ibucovf_bulk.py [NAME ...]
"""
import ast
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
PKG = HERE.parent
ROOT = PKG.parents[6]
CLASSES = ("Bulk", "BulkDriver")
OWN = ("ibucovf_gpu.py", "ibucovf_bulk.py", "bulk-plan-gpu.json", "bulk-plan-cpu.json",
       "ibucovf_bulk_connect.template.sh", "ibucovf_bulk_connect.sh", "make_bulk_driver.py", "test_ibucovf_bulk.py",
       "test_ibucovf_gpu.py", "ibucovf_gpu_connect.template.sh", "make_gpu_driver.py")
BOUND = ("ibucov_f_decide.py", "ibucov_f_jobs.py", "ibucov_f_remote.py", "config.json", "ibucov_f_unit.py")
RECORDED = ("receipts/connects-20261202/fetch-pilot-20261203T041251Z/pilot-verdict.txt",
            "receipts/connects-20261202/fetch-pilot-20261203T041251Z/pilot/central_G18.npz",
            "receipts/connects-20261202/fetch-pilot-20261203T041251Z/pilot/central_G18.done",
            "receipts/connects-20261204/fetch-repro-20261204T002721Z/gpu/central_G18.npz",
            "receipts/connects-20261204/fetch-repro-20261204T002721Z/gpu/central_G18.done")
STAGE = "receipts/connects-20261202/stage-20261202T130521Z"
B, T = "ibucovf_bulk.py", "ibucovf_bulk_connect.template.sh"

MUTANTS = [
    # ibucovf_bulk.py
    ("b-verdict-sha-off", B, "    if sha(raw) != VERDICT_SHA:\n", "    if False:\n"),
    ("b-verdict-go-off", B, 'if not last.startswith("GO: ") or v["pilot_check"]["pass"] is not True or v["reprice"]["stop"] is not False:',
     "if False:"),
    ("b-units-count-off", B, "if len(units) != N_UNITS or len(set(units)) != N_UNITS:", "if False:"),
    ("b-route-off", B, '    if route not in ROUTES:\n        raise ValueError("route %r is not gpu or cpu" % route)\n', ""),
    ("b-lanes-gpu-as-cpu", B, 'lanes = gpu.lanes_allowed_gpu(rss) if route == "gpu" else jobs.lanes_allowed(rss)',
     "lanes = jobs.lanes_allowed(rss)"),
    ("b-plan-once-off", B, "    if sorted(flat) != sorted(units):\n", "    if False:\n"),
    ("b-load-schema-off", B, 'if p.get("schema") != "ibucovf-bulk-plan/1" or p.get("route") not in ROUTES or p.get("n_units") != N_UNITS:',
     "if False:"),
    ("b-load-distinct-off", B, "    if len(flat) != N_UNITS or len(set(flat)) != N_UNITS:\n", "    if False:\n"),
    ("b-load-names-off", B, 'if names != ["%s%d" % (fam, i) for i in range(1, len(names) + 1)]:', "if False:"),
    ("b-job-of-off", B, "    if len(hits) != 1:\n", "    if not hits:\n"),
    ("b-sbatch-deploy-off", B, '        raise ValueError("DEPLOY must be a full 40-hex commit")\n    if qos not in CHARGE_FACTOR',
     '        pass\n    if qos not in CHARGE_FACTOR'),
    ("b-sbatch-route", B, 'if p["route"] == "gpu":\n        text = gpu.sbatch_gpu', 'if p["route"] != "cpu-never":\n        text = gpu.sbatch_gpu'),
    ("b-sbatch-python-off", B, "    return gpu._with_python(text)\n", "    return text\n"),
    ("b-out-dir", B, 'OUT_DIR = "out-bulk"', 'OUT_DIR = "out"'),
    ("b-smoke-lanes-one", B, 'SMOKE_LANES = [["rep_G18_s48_1"], ["rep_G18_s51_1"]]', 'SMOKE_LANES = [["rep_G18_s48_1", "rep_G18_s51_1"]]'),
    ("b-smoke-out", B, 'SMOKE_OUT = "out-smoke"', 'SMOKE_OUT = "out-bulk"'),
    ("b-steps-count-off", B, "        if len(hit) != 1 or len(hit[0]) != 7:\n", "        if not hit or len(hit[0]) != 7:\n"),
    ("b-steps-fields", B, "_j, _name, state, code, start, end, _elapsed = hit[0]", "_j, state, code, start, end, _name, _elapsed = hit[0]"),
    ("b-steps-state-off", B, 'if state != "COMPLETED" or code != "0:0":', 'if state != "COMPLETED":'),
    ("b-steps-order-off", B, "        if not a < b:\n", "        if False:\n"),
    ("b-steps-overlap-off", B, 'if not bad and not max(iv["0"][0], iv["1"][0]) < min(iv["0"][1], iv["1"][1]):', "if False:"),
    ("b-steps-touch", B, 'not max(iv["0"][0], iv["1"][0]) < min(iv["0"][1], iv["1"][1])',
     'not max(iv["0"][0], iv["1"][0]) <= min(iv["0"][1], iv["1"][1])'),
    ("b-staged-format-off", B, 'if len(f) != 5 or f[0] != "STAGED" or not f[4].isdigit():', "if False:"),
    ("b-remap-format-off", B, 'if len(rm) != 1 or len(rm[0]) != 7 or rm[0][0] != "REMAPPED" or not rm[0][3].startswith("/"):',
     "if False:"),
    ("b-staged-missing-off", B, 'bad = ["%s missing from the stat" % p for p in sorted(set(want) - set(got))]', "bad = []"),
    ("b-staged-extra-off", B, 'bad += ["%s is not in the staged set" % p for p in sorted(set(got) - set(want))]', "pass"),
    ("b-staged-size-off", B, 'elif (kind, size) != ("file", str(s)):', 'elif kind != "file":'),
    ("b-remap-nonempty-off", B, 'if kind != "file" or not size.isdigit() or int(size) <= 0:', 'if kind != "file":'),
    ("b-merge-jobmap-off", B, 'if sorted(jobmap) != sorted(j["name"] for j in p["jobs"]) or len(set(jobmap.values())) != len(jobmap):',
     "if False:"),
    ("b-merge-set-off", B, "        if set(node) != want or present != want:\n", "        if set(node) != want:\n"),
    ("b-merge-dup-off", B, "            if n in sums:\n", "            if False:\n"),
    ("b-merge-digest-off", B, "            if sha(b) != node[n]:\n", "            if False:\n"),
    ("b-merge-count-off", B, "    if len(done) != N_UNITS:\n", "    if False:\n"),
    # amendment 5, premium (the director's ruling of 2026-12-04)
    ('b-qos-swap-off', B, '    if qos == "premium":\n        text = gpu._swap(text, "#SBATCH -q regular\\n", "#SBATCH -q premium\\n")\n', ''),
    ('b-qos-route-off', B, 'if qos not in CHARGE_FACTOR or (qos == "premium" and p["route"] != "gpu"):', 'if qos not in CHARGE_FACTOR:'),
    ('b-charge-factor', B, 'CHARGE_FACTOR = {"premium": 2, "regular": 1}', 'CHARGE_FACTOR = {"premium": 1, "regular": 1}'),
    ('b-charged-factor-off', B, 'return sum(j["limit_s"] for j in p["jobs"]) * CHARGE_FACTOR[qos]', 'return sum(j["limit_s"] for j in p["jobs"])'),
    ('b-charged-qos-off', B, '    if qos not in CHARGE_FACTOR:\n        raise ValueError("qos %r" % qos)\n', ''),
    ('b-qos-path-strict', B, 'if raw == (q + "\\n").encode():', 'if raw.strip() == q.encode():'),
    ('b-qos-pin-premium', B, 'QOS_PIN = {"premium": "gpu_premium"', 'QOS_PIN = {"premium": "gpu_regular"'),
    ('t-qos-pin-set', T, 'sys.argv[5] in ("gpu_regular", "gpu_premium") and rows', 'True and rows'),
    ('t-premium-probe-grep', T, ' && grep -q "to start at" "$OUT/test-only-premium.txt"; then', '; then'),
    ('t-premium-probe-always', T, '  else\n    QP=regular\n  fi\n', '  else\n    QP=premium\n  fi\n'),
    ('t-qos-path-env-off', T, '[ -n "${IBUCOVF_SMOKE_DIR:-}" ] || refuse 3 "IBUCOVF_SMOKE_DIR (the qos path', 'true || refuse 3 "IBUCOVF_SMOKE_DIR (the qos path'),
    ('t-qos-path-read-off', T, '  QPP=$(python3 -I -B "$BULK" qos-path "$IBUCOVF_SMOKE_DIR/qos-path.txt") || refuse 3 "the qos path: $QPP"\n', '  QPP="premium gpu_premium"\n'),
    ('t-gate-charged', T, 'CHARGED=$(python3 -I -B "$BULK" charged "$PLAN" "$QP")', 'CHARGED=$NEXT'),
    ('t-bulk-qos-arg', T, '"$CONFIG" "$M" "$QP" > "$OUT/$name.sbatch"', '"$CONFIG" "$M" > "$OUT/$name.sbatch"'),
    ('t-fetch-pin', T, 'then rok=(gpu "$PIN");', 'then rok=(gpu gpu_regular);'),
    ('t-smoke-out-pairs-off', T, '[ "$(cat "$SD/exempt-pairs.txt" 2>/dev/null)" = "$SJ $SMOKE" ] || refuse 3', 'true || refuse 3'),
    ('t-smoke-out-env-off', T, '[ -n "$SD" ] || refuse 3 "IBUCOVF_SMOKE_SUBMIT_DIR', 'true || refuse 3 "IBUCOVF_SMOKE_SUBMIT_DIR'),
    ('t-qos-carry-off', T, '  echo "$QP" > "$OUT/qos-path.txt" || refuse 3 "qos-path.txt"\n  echo "SMOKE PASS $SJ"', '  echo "SMOKE PASS $SJ"'),
    ('t-smoke-row-pin', T, 'row_ok "$OUT/sacct-smoke.txt" "$SJ" "$SMOKE" gpu gpu_regular', 'row_ok "$OUT/sacct-smoke.txt" "$SJ" "$SMOKE" gpu gpu_premium'),
    # the bulk driver template
    ("t-route-off", T, 'case "$ROUTE" in gpu|cpu) ;; *) echo "REFUSED: IBUCOVF_ROUTE must be gpu or cpu"; exit 2 ;; esac', ":"),
    ("t-smoke-cpu-off", T, '[ "$ROUTE" = gpu ] || { echo "REFUSED: $MODE is for the gpu route only"; exit 2; }', "true"),
    ("t-plan-pin-off", T, 'if [ "$ROUTE" = gpu ]; then pin "$PLAN" "$PLAN_GPU_SHA"; else pin "$PLAN" "$PLAN_CPU_SHA"; fi', ":"),
    ("t-stage-sums-pin-off", T, 'pin "$STAGE/SHA256SUMS" "$STAGE_SUMS_SHA"', ":"),
    ("t-stage-verify-off", T, '( cd "$STAGE" && shasum -a 256 -c -s SHA256SUMS ) || refuse 3', 'true || refuse 3'),
    ("t-smoke-dir-off", T, '|| refuse 3 "no passing smoke: smoke-verdict.txt is not \'SMOKE PASS $SJ\'"', "|| true"),
    ("t-smoke-dir-env-off", T, '[ -n "${IBUCOVF_SMOKE_DIR:-}" ] || refuse 3 "IBUCOVF_SMOKE_DIR (the passing',
     'true || refuse 3 "IBUCOVF_SMOKE_DIR (the passing'),
    ("t-smoke-logged-off", T, '[[ "$SJ" =~ ^[0-9]+$ ]] || refuse 3 "not exactly one logged $SMOKE job"', "true"),
    ("t-fence-off", T, '|| refuse 5 "the fence: $(tail -1 "$OUT/fence.txt")"', "|| true"),
    ("t-smoke-once-off", T, '[ "$g" = 1 ] || refuse 5 "a smoke job exists already', 'true || refuse 5 "a smoke job exists already'),
    ("t-smoke-gate-off", T, '|| refuse 5 "the GPU gate: $(tail -1 "$OUT/gate.txt")"\n  echo "fence and gate clear',
     '|| true\n  echo "fence and gate clear'),
    ("t-staged-off", T, '|| refuse 7 "the staged copies: $(head -3 "$OUT/staged-check.txt")"', "|| true"),
    ("t-deploy-off", T, '|| refuse 7 "the deploy is not M, clean, with the bound unit and config"', "|| true"),
    ("t-mkdir-exist-off", T, "test ! -L $NS/$1 && test ! -e $NS/$1; }", "test ! -L $NS/$1; }"),
    ("t-mkdir-p", T, "mkdir -m 700 $NS/$1", "mkdir -p -m 700 $NS/$1"),
    ("t-submit-fail-off", T, '|| refuse 6 "submitting $name failed', '|| echo "submitting $name failed'),
    ("t-log-off", T, 'echo "$jid $lim $name" >> "$LOG" || refuse 7', 'true || refuse 7'),
    ("t-pairs-off", T, 'echo "$jid $name" >> "$OUT/exempt-pairs.txt" || refuse 7', 'true || refuse 7'),
    ("t-bulk-again-off", T, 'if grep -q "_bulk_" "$LOG" "$OUT/sacct.txt" "$OUT/squeue.txt"; then refuse 5 "a bulk job exists already"; fi', ":"),
    ("t-gpu-qos-any", T, 'and rows[0][5] == sys.argv[5] \\', 'and rows[0][5].endswith(sys.argv[5][-7:]) \\'),
    ("t-gpu-gres-off", T, ' \\\n        and any(re.fullmatch(r"gres/gpu=[1-9][0-9]*", x) for x in rows[0][7].split(","))', ""),
    ("t-gpu-account", T, 'and rows[0][6] == "m3246_g" \\', 'and rows[0][6] in ("m3246_g", "m3246") \\'),
    ("t-row-state-off", T, 'and rows[0][2] == "COMPLETED" and rows[0][3] == "0:0"\nif ok and role', 'and True\nif ok and role'),
    ("t-smoke-row-off", T, '|| refuse 5 "job $SJ is not one COMPLETED 0:0 $SMOKE row', '|| echo "job $SJ is not one COMPLETED 0:0 $SMOKE row'),
    ("t-steps-off", T, "|| refuse 7 \"$(grep -h '^STOP' \"$OUT/steps.txt\" || head -2 \"$OUT/steps.txt\")\"", "|| true"),
    ("t-smoke-pass-off", T, 'if d.get("unit") != u or d.get("verdict") != "PASS":', "if False:"),
    ("t-smoke-digest-off", T, '    if man.get(u + ".done") != h or node.get(u + ".done") != h:', "    if False:"),
    ("t-fetch-row-off", T, '|| refuse 5 "job $jid is not one COMPLETED 0:0 $name row for the $ROUTE route', '|| echo "job $jid'),
    ("t-fetch-logged-off", T, '|| refuse 3 "$name is not logged exactly once"', "|| true"),
    ("t-fetch-done-off", T, '[ "$(tail -n 1 "$OUT/fetch-$jid.err")" = "FETCH-DONE $n files" ] || refuse 7', 'true || refuse 7'),
    ("t-extract-off", T, '|| refuse 7 "extract of $name: $(tail -1 "$OUT/extract-$jid.txt")"', "|| true"),
    ("t-merge-off", T, '|| refuse 7 "merge: $(tail -1 "$OUT/merge.txt")"', "|| true"),
    ("t-bound-deploy", T, 'json.dump({"jobs": sorted(m.values()), "deploy_head": sys.argv[3]}',
     'json.dump({"jobs": sorted(m.values()), "deploy_head": "0" * 40}'),
    ("t-cpu-gate-off", T, '|| refuse 5 "the CPU gate: $(tail -1 "$OUT/gate.txt")"', "|| true"),
]


def test_classes(path: Path) -> tuple:
    tree = ast.parse(path.read_text())
    local = {n.name: [getattr(b, "id", getattr(b, "attr", "")) for b in n.bases]
             for n in tree.body if isinstance(n, ast.ClassDef)}

    def is_case(name, seen=()):
        return name not in seen and any(b == "TestCase" or (b in local and is_case(b, seen + (name,)))
                                        for b in local.get(name, []))
    return tuple(n for n in local if is_case(n))


def mirror(td):
    root = Path(td)
    pkg = root / PKG.relative_to(ROOT)
    d = pkg / HERE.name
    d.mkdir(parents=True)
    for f in OWN:
        shutil.copy2(HERE / f, d)
    for f in BOUND:
        shutil.copy2(PKG / f, pkg)
    for f in RECORDED:
        (pkg / f).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(PKG / f, pkg / f)
    shutil.copytree(PKG / STAGE, pkg / STAGE)
    for link in ("nd-unfolding", "2d-unfolding"):
        os.symlink(ROOT / link, root / link)
    return d


def run_suite(d):
    env = dict(os.environ, OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1",
               VECLIB_MAXIMUM_THREADS="1")
    r = subprocess.run([sys.executable, "-I", "-B", str(d / "test_ibucovf_bulk.py"), *CLASSES], cwd=d, env=env,
                       capture_output=True, timeout=3600)
    return r.returncode, r.stdout.decode()[-300:] + r.stderr.decode()[-600:]


def main(argv):
    got = test_classes(HERE / "test_ibucovf_bulk.py")
    if set(got) != set(CLASSES):
        print("CLASS-LIST: the test file defines %s, the runner runs %s" % (sorted(got), sorted(CLASSES)))
        return 7
    names = [m[0] for m in MUTANTS]
    if len(set(names)) != len(names):
        print("REFUSED: duplicate mutant names")
        return 2
    chosen = [m for m in MUTANTS if not argv or m[0] in argv]
    if argv and len(chosen) != len(set(argv)):
        print("REFUSED: unknown mutant names %s" % sorted(set(argv) - {m[0] for m in chosen}))
        return 2
    with tempfile.TemporaryDirectory() as td:
        rc, tail = run_suite(mirror(td))
    if rc != 0:
        print("REFUSED: the unmutated suite fails:\n" + tail)
        return 7
    print("baseline suite passes (%s); %d mutants; start %s" % (", ".join(CLASSES), len(chosen),
                                                                 time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())),
          flush=True)
    survivors = []
    for name, f, old, new in chosen:
        with tempfile.TemporaryDirectory() as td:
            d = mirror(td)
            text = (d / f).read_text()
            if text.count(old) != 1:
                print("REFUSED: %s: the target occurs %d times in %s" % (name, text.count(old), f))
                return 2
            (d / f).write_text(text.replace(old, new))
            r = subprocess.run([sys.executable, "-I", "-B", str(d / "make_bulk_driver.py"), str(d)], capture_output=True)
            if f == T and r.returncode != 0:
                print("REFUSED: %s: the driver did not re-render" % name)
                return 2
            rc, tail = run_suite(d)
        print("%-26s %s" % (name, "killed" if rc != 0 else "SURVIVED"), flush=True)
        if rc == 0:
            survivors.append(name)
    print("end %s: %d/%d killed%s" % (time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), len(chosen) - len(survivors),
                                     len(chosen), "" if not survivors else "; survivors: " + ", ".join(survivors)))
    return 0 if not survivors else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
