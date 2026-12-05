"""Mutation run for IBUCOV-F's GPU reproduction package: each mutant must make the test suite fail.

Each mutant is applied to a COPY laid out at the repository depth (nothing here is edited): this directory, the bound
package files the tests and the driver use, and a link to the repository's nd-unfolding. A template mutant re-renders
the driver in the copy. The runner refuses (exit 7, CLASS-LIST) unless the test file's TestCase classes are CLASSES.
usage: OMP_NUM_THREADS=1 nice -n 10 python3 -I -B mutants_ibucovf_gpu.py [NAME ...]
"""
import ast
import re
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
CLASSES = ("Layout", "Gate", "Compare", "Driver")
OWN = ("ibucovf_gpu.py", "ibucovf_gpu_connect.template.sh", "ibucovf_gpu_connect.sh", "make_gpu_driver.py",
       "test_ibucovf_gpu.py")
BOUND = ("ibucov_f_decide.py", "ibucov_f_jobs.py", "ibucov_f_remote.py", "config.json", "ibucov_f_unit.py",
         "ibucov_f_core.py")   # rev 3.1: the XSEC_COLS test reads core.NX * core.NY
G, T = "ibucovf_gpu.py", "ibucovf_gpu_connect.template.sh"
# Amendment 4: the comparator's tests read the two recorded products (CPU pilot 62468058, GPU repro 62555107).
RECORDED = tuple("receipts/connects-%s/%s/central_G18.%s" % (day, sub, ext)
                 for day, sub in (("20261202", "fetch-pilot-20261203T041251Z/pilot"),
                                  ("20261204", "fetch-repro-20261204T002721Z/gpu"))
                 for ext in ("npz", "done"))

MUTANTS = [
    ("g-account-off", G, 'text = _swap(text, "#SBATCH -A m3246\\n", "#SBATCH -A %s\\n" % ACCOUNT_GPU)', "pass"),
    ("g-constraint-off", G, 'text = _swap(text, "#SBATCH -C cpu\\n", "#SBATCH -C gpu\\n#SBATCH --gpus-per-node=%d\\n" % GPUS_PER_NODE)',
     "pass"),
    ("g-gpus-off", G, '"#SBATCH -C gpu\\n#SBATCH --gpus-per-node=%d\\n" % GPUS_PER_NODE', '"#SBATCH -C gpu\\n"'),
    ("g-lanes-off", G, "if sum(1 for ln in lanes if ln) > LANES_GPU or not any(lanes):", "if False:"),
    ("g-family-off", G, "if not job_name.startswith(GPU_FAMILY):", "if False:"),
    ("g-swap-count-off", G, "if text.count(old) != 1:", "if False:"),
    ("g-python-off", G, "return _swap(text, \"set -eo pipefail\\n\", \"set -eo pipefail\\nexport IBUCOVF_PYTHON=%s\\n\" % decide.PYTHON)",
     "return text"),
    ("g-repro-out", G, 'REPRO_LIMIT, cfg_path, deploy, ns + "/out-gpurepro"))', 'REPRO_LIMIT, cfg_path, deploy, ns + "/out"))'),
    ("g-mem-256-off", G, "NODE_MEM_KB_GPU = 256 * 1024 * 1024", "NODE_MEM_KB_GPU = 512 * 1024 * 1024"),
    ("g-lanes-cap-off", G, "return min(LANES_GPU, jobs.lanes_allowed(maxrss_kb, node_mem_kb=NODE_MEM_KB_GPU))",
     "return jobs.lanes_allowed(maxrss_kb, node_mem_kb=NODE_MEM_KB_GPU)"),
    ("g-billing-count-off", G, "if len(hits) != 1 or hits[0] is None:", "if not hits:"),
    ("g-billing-pending", G, '    if "billing=" not in tres:\n        return None', '    if "billing=" not in tres:\n        raise ValueError("x")'),
    ("g-gate-unlogged-off", G, '            raise ValueError("%s is a %s job not in the submission log" % (p[0], GPU_FAMILY))',
     "            continue"),
    ("g-gate-terminal-off", G, "secs = int(p[3]) if jobs.terminal(p[2]) else gpu[p[0]][0]", "secs = int(p[3])"),
    ("g-gate-nodes-off", G, "nodes = max(1.0, b / per_node) if b is not None else 1.0", "nodes = 1.0"),
    ("g-gate-missing-off", G, "used += sum(lim for j, (lim, _n) in gpu.items() if j not in seen) / 3600", "pass"),
    ("g-gate-next-off", G, "used += next_limit_s / 3600", "pass"),
    ("a5-log-dup-off", G, "            if jid in out:\n", "            if False:\n"),
    ("a5-log-limit-off", G, "            if not lim.isdigit() or int(lim) <= 0:\n", "            if False:\n"),
    ("a5-gate-name-off", G, "        if gpu[p[0]][1] != p[1]:", "        if False:"),
    ("a5-gate-elapsed-off", G, "        if jobs.terminal(p[2]) and not p[3].isdigit():", "        if False:"),
    ("g-gate-cap", G, 'return {"used_node_h": used, "cap": cap, "pass": used <= cap}',
     'return {"used_node_h": used, "cap": cap, "pass": used <= cap + 1}'),
    ("g-cmp-bytes-off", G, "if k1.dtype != k2.dtype or k1.shape != k2.shape or k1.tobytes() != k2.tobytes():",
     "if k1.dtype != k2.dtype or k1.shape != k2.shape:"),
    ("g-cmp-dtype-off", G, "if k1.dtype != k2.dtype or k1.shape != k2.shape or k1.tobytes() != k2.tobytes():",
     "if k1.shape != k2.shape or k1.tobytes() != k2.tobytes():"),
    ("g-cmp-keys-off", G, 'if set(m) != set(SCIENCE) | set(EXCLUDED):', "if False:"),
    ("g-cmp-science-off", G, 'if json.dumps(ma.get(k), sort_keys=True) != json.dumps(mb.get(k), sort_keys=True):', "if False:"),
    ("g-cmp-done-off", G, 'if d.get("verdict") != "PASS":', "if False:"),
    ("g-cmp-done-unit-off", G, 'if d.get("unit") != REPRO_UNIT:', "if False:"),
    ("g-billing-multi-off", G, 'if len(m) != 1 or tres.count("billing=") != 1 or int(m[0]) <= 0:', "if not m:"),
    ("g-gate-negative-off", G, "if next_limit_s < 0:", "if False:"),
    ("g-gate-dup-off", G, "if p[0] in seen:", "if False:"),
    ("g-cmp-unit-off", G, 'if ma.get("unit") != REPRO_UNIT:', "if False:"),
    ("g-cmp-npzkeys-off", G, 'if set(z.files) != {"ks", "xsec", "meta"}:', "if False:"),
    ("g-cmp-pickle", G, "allow_pickle=False", "allow_pickle=True"),
    ("g-cmp-exit", G, 'return 0 if r["reproduces"] else 7', "return 0"),   # amendment 4: re-anchored
    ("r31-empty-object-leaf-off", G, "        if not obj:                 # rev 3.1: an empty object is itself a leaf, so the pin sees it\n            yield path, obj\n            return\n", ""),
    ("r31-xsec-cols-off", G, "    elif x.shape[1] != XSEC_COLS:", "    elif False:"),
    ("r31-xsec-cols-value", G, "XSEC_COLS = 224      # rev 3.1", "XSEC_COLS = 225      # rev 3.1"),
    ("r31-main-badzip", G, ", EOFError,\n            zipfile.BadZipFile) as e:", ") as e:"),
    ("a5-step-gres-off", G, '    text = _swap(text, "set -eo pipefail\\n", "set -eo pipefail\\n%s\\n" % STEP_GRES)\n', ""),
    ("a5-step-gres-value", G, 'STEP_GRES = "export SLURM_STEP_GRES=none"', 'STEP_GRES = "export SLURM_STEP_GRES_X=none"'),
    # amendment 4: the tolerance comparator
    ("a4-xsec-rtol", G, "XSEC_RTOL = 1e-10", "XSEC_RTOL = 1e-8"),
    ("a4-nonres-rtol", G, "NONRESIDUAL_RTOL = 1e-10", "NONRESIDUAL_RTOL = 1.0"),
    ("a4-deploy-head-science", G, '"refinement_random_state", "hflux_pt", "runner_sha256")\nEXCLUDED = ("job", "seconds", "env", "deploy_head")',
     '"refinement_random_state", "hflux_pt", "deploy_head", "runner_sha256")\nEXCLUDED = ("job", "seconds", "env")'),
    ("a4-finite-off", G, "elif not (np.all(np.isfinite(x)) and np.all(np.isfinite(y))):", "elif False:"),
    ("a4-over-off", G, 'if xsec["n_over_rtol"]:', "if False:"),
    ("a4-rel-scale", G, "d, m = np.abs(x - y), np.maximum(np.abs(x), np.abs(y))",
     "d, m = np.abs(x - y), np.maximum(np.abs(x), np.abs(y)) * 1e6"),
    ("a4-rel-zero", G, "np.divide(d, m, out=out, where=m > 0)", "np.divide(d, m, out=out, where=m > 1e-200)"),
    ("a4-controls-route-off", G, 'if k == "controls":', 'if k == "controls-never":'),
    ("a4-residual-thr", G, "0 <= w <= thr[p]", "0 <= w <= 10 * thr[p]"),
    ("a4-residual-negative", G, "0 <= w <= thr[p]", "w <= thr[p]"),
    ("a4-residual-one-side", G, 'for side, w in (("cpu", u), ("gpu", v)):', 'for side, w in (("gpu", v),):'),
    ("a4-bool-true-off", G, "if u is not True or v is not True:", "if u != v:"),
    ("a4-nonres-off", G, "if not numbers_agree(u, v):", "if False:"),
    ("a4-nonres-finite-off", G, "return _finite(u) and _finite(v) and float(_rel(u, v)) <= NONRESIDUAL_RTOL",
     "return float(_rel(u, v)) <= NONRESIDUAL_RTOL"),
    ("a4-other-exact-off", G, "        elif u != v:\n            diffs.append(\"controls %s differs\" % p)",
     "        elif False:\n            diffs.append(\"controls %s differs\" % p)"),
    ("a4-config-range-off", G, "if not all(_num(v) and 0 < v < 1 for v in out.values()):", "if False:"),
    ("a4-config-injected-ignored", G, "thr = residual_thresholds(CONFIG.read_bytes() if config_bytes is None else config_bytes)",
     "thr = residual_thresholds(CONFIG.read_bytes())"),
    ("a4-config-key", G, '"/C-ROO/max_rel": "c_roo_rtol"', '"/C-ROO/max_rel": "c_fill_rtol"'),
    # the two reads of amendment 4 (codex-school2, grok): structure, keys, dtype, shapes, numbers, boundaries
    ("r-central-set-off", G, "if set(ca) != set(CENTRAL_CONTROLS) or set(cb) != set(CENTRAL_CONTROLS):", "if set(ca) != set(cb):"),
    ("r-control-object-off", G, "            if not isinstance(c[k], dict):\n", "            if False:\n"),
    ("r-pass-is-true", G, 'elif c[k].get("pass") is not True:', 'elif c[k].get("pass") != True:  # noqa: E712'),
    ("r-pass-cpu-only", G, 'for side, c in (("cpu", ca), ("gpu", cb)):', 'for side, c in (("cpu", ca),):'),
    ("r-pass-gpu-only", G, 'for side, c in (("cpu", ca), ("gpu", cb)):', 'for side, c in (("gpu", cb),):'),
    ("r-key-check-off", G, "if not isinstance(k, str) or not KEY_RE.fullmatch(k):", "if False:"),
    ("r-key-re-wide", G, 'KEY_RE = re.compile(r"[A-Za-z0-9_.-]+")', 'KEY_RE = re.compile(r"[A-Za-z0-9_./\\[\\]-]+")'),
    ("r-xsec-float64", G, "if x.dtype != np.float64 or y.dtype != np.float64:", 'if x.dtype != y.dtype or x.dtype.kind != "f":'),
    ("r-xsec-shape-off", G, "    elif x.shape != y.shape:\n", "    elif False:\n"),
    ("r-xsec-ndim-off", G, "    elif x.ndim != 2:\n", "    elif False:\n"),
    ("r-xsec-size-off", G, "    elif x.size == 0:\n", "    elif False:\n"),
    ("r-xsec-rows-off", G, "    elif x.shape[0] != nk:", "    elif False:"),
    ("r-ks-empty-off", G, "    elif k1.shape[0] == 0 or k2.shape[0] == 0:\n", "    elif False:\n"),
    ("r-num-bool", G, "return isinstance(v, (int, float)) and not isinstance(v, bool)", "return isinstance(v, (int, float))"),
    ("r-xsec-ge", G, "int(np.sum(r > XSEC_RTOL))", "int(np.sum(r >= XSEC_RTOL))"),
    ("r-nonres-lt", G, "float(_rel(u, v)) <= NONRESIDUAL_RTOL\n", "float(_rel(u, v)) < NONRESIDUAL_RTOL\n"),
    ("r-residual-lt", G, "0 <= w <= thr[p]", "0 <= w < thr[p]"),
    ("r-residual-cpu-only", G, 'for side, w in (("cpu", u), ("gpu", v)):', 'for side, w in (("cpu", u),):'),
    ("r-done-object-off", G, "        if not isinstance(d, dict):\n", "        if False:\n"),
    ("r-meta-object-off", G, '    if not isinstance(ma, dict) or not isinstance(mb, dict):\n        raise ValueError("an npz meta is not a JSON object")\n', ""),
    # rev 3 (round 2 of the reads): the pinned leaves and kinds, exact integers, ks, duplicate keys, mappings
    ("r-leaf-pin-off", G, "        if set(lv) != set(CENTRAL_LEAVES):\n", "        if False:\n"),
    ("r-kind-bool", G, '"bool": lambda v: isinstance(v, bool),', '"bool": lambda v: True,'),
    ("r-kind-str", G, '"str": lambda v: isinstance(v, str),', '"str": lambda v: True,'),
    ("r-kind-number", G, '"number": _num,', '"number": lambda v: True,'),
    ("r-kind-int", G, '"int": _int}', '"int": _num}'),
    ("r-int-exact-off", G, "    if _int(u) and _int(v):\n        return u == v\n", ""),
    ("r-int-guard-off", G, "    if any(_int(w) and abs(w) > EXACT_INT for w in (u, v)):\n        return False\n", ""),
    ("r-int-guard-ge", G, "abs(w) > EXACT_INT", "abs(w) >= EXACT_INT"),
    ("r-ks-ndim-off", G, "    if k1.ndim != 1 or k2.ndim != 1:\n", "    if False:\n"),
    ("r-ks-shape-off", G, "if k1.dtype != k2.dtype or k1.shape != k2.shape or k1.tobytes() != k2.tobytes():",
     "if k1.dtype != k2.dtype or k1.tobytes() != k2.tobytes():"),
    ("r-ks-rows-quantity", G, "x.shape[0] != nk:", "x.shape[0] > nk:"),
    ("r-dup-hook-off", G, '        if k in d:\n            raise ValueError("duplicate JSON key', '        if False:\n            raise ValueError("duplicate JSON key'),
    ("r-fill-map", G, '"/C-FILL/max_rel": "c_fill_rtol"', '"/C-FILL/max_rel": "c_roo_rtol"'),
    ("r-sim-map", G, '"/C-SIM/max_rel": "c_sim_rtol"', '"/C-SIM/max_rel": "c_roo_rtol"'),
    ("r-main-recursion", G, "AttributeError, RecursionError, EOFError,", "AttributeError, EOFError,"),
    ("r-c2-object-off", G, '    if not isinstance(c2, dict) or not all(k in c2 for k in RESIDUALS.values()):\n', "    if False:\n"),

    ("t-gpu-pin-off", T, 'pin "$GPU" "$GPU_SHA"; pin "$DECIDE"', 'pin "$DECIDE"'),
    ("t-remote-pin-off", T, 'pin "$REMOTE" "$REMOTE_SHA"', "true"),
    ("t-clean-off", T, '[ -z "$st" ] || refuse 3', "true || refuse 3"),
    ("t-cert-off", T, '[ "$left" -gt 1800 ] 2>/dev/null', "true"),
    ("t-check-only-off", T, '[ "$FLAG" = --check-only ] && { echo "check-only: every local gate passed; no connect made"; exit 0; }',
     "true"),
    ("t-estimate-off", T, '|| refuse 6 "sbatch --test-only refused $s.sbatch; see test-only-$s.txt"', "|| true"),
    ("t-fence-off", T, '|| refuse 5 "the fence: $(tail -1 "$OUT/fence.txt")"', "|| true"),
    ("t-first-gpu-off", T, '[ "$g" = 1 ] || refuse 5', "true || refuse 5"),
    ("t-gpu-since-off", T, "-S $GPU_SINCE -o JobID,JobName", "-S now-14days -o JobID,JobName"),
    ("t-pilot-log-off", T, '|| refuse 3 "job $PJ is not exactly one logged ibucovf_pilot row"', "|| true"),
    ("t-pilot-row-off", T, '|| refuse 5 "the CPU pilot $PJ is not one', '|| true "the CPU pilot $PJ is not one'),
    ("t-pilot-done-off", T, "else echo PILOT-MISSING; fi", "else echo PILOT-DONE; fi"),
    ("t-sbatch-env", T, '"${SSH[@]}" "$HOST" "sbatch --parsable $JOBF"',
     '"${SSH[@]}" "$HOST" "${RB[*]} \\"sbatch --parsable $JOBF\\""'),
    ("t-sums-man-off", T, 'if man.get("SHA256SUMS-" + jid) != hashlib.sha256(got["SHA256SUMS-" + jid]).hexdigest():',
     "if False:"),
    ("t-deploy-off", T, '[ "$(cat "$OUT/deploy-check.txt")" = "$want" ] \\', "true \\"),
    ("t-test-only-off", T, '|| refuse 6 "sbatch --test-only refused the script (rc $?; 124 = local wall); see test-only.txt"', "|| true"),
    # --- amendment 2: the explicit CPU pilot, per-submit job-file names, test ! -L, the local wall
    ("t2-others-skipped", T, '  if [ -n "$OTHERS" ]; then\n', '  if false; then\n'),
    ("t2-others-terminal-off", T, ' and j.terminal(got[w][2]) for w in want)', ' for w in want)'),
    ("t2-others-name-off", T, 'all(got[w][1] == "ibucovf_pilot" and j.terminal', 'all(j.terminal'),
    ("t2-fixed-jobfile", T, 'JOBF="$NS/jobs/$NAME-$(date -u +%Y%m%dT%H%M%SZ).sbatch"', 'JOBF="$NS/jobs/$NAME.sbatch"'),
    ("t2-no-link-out", T, 'test ! -L $NS/out-gpurepro && test ! -e', 'test ! -e'),
    ("t2-no-link-f", T, r'f=$JOBF; test ! -L \\\$f; test ! -e', r'f=$JOBF; test ! -e'),
    ("t2-wall-no-term", T, '    kill -TERM "$pid" 2>/dev/null; sleep 10\n', '    sleep 10\n'),
    ("t2-wall-no-kill", T, 'kill -KILL "$pid" 2>/dev/null; fi', 'fi'),
    ("t2-wall-rc", T, 'then return 124; fi', 'then return 0; fi'),
    ("t-out-exists-off", T, "test ! -e $NS/out-gpurepro; } || exit 1; mkdir -m 700", "true; } || exit 1; mkdir -p -m 700"),
    ("t-regex-loose", T, '[[ "$raw" =~ ^([0-9]+)(;[A-Za-z0-9_-]+)?$ ]]', '[[ "$raw" =~ ([0-9]+) ]]'),
    ("t-log-off", T, 'echo "$jid $LIMIT_S $NAME" >> "$LOG" || refuse 7', "true || refuse 7"),
    ("t-one-repro-off", T, '|| refuse 3 "more than one $NAME job is logged"', "|| true"),
    ("t-ref-off", T, '[ -f "$REF/$UNIT.$e" ] && [ ! -L "$REF/$UNIT.$e" ] || refuse 3', "true || refuse 3"),
    ("t-sacct-off", T, 'and rows[0][2] == "COMPLETED" and rows[0][3] == "0:0"\nif ok and role', "and True\nif ok and role"),
    ("t-exit-off", T, ' and rows[0][3] == "0:0"\nif ok and role', "\nif ok and role"),
    ("t-pilot-link-off", T, "test -f $NS/out/$UNIT.done && test ! -L $NS/out/$UNIT.done", "test -f $NS/out/$UNIT.done"),
    ("t-repro-account", T, 'is not None and rows[0][6] == "m3246_g"', 'is not None and rows[0][6] in ("m3246_g", "m3246")'),
    # --- amendment 3: the routed QOS per role, gres/gpu, the row printed pass or fail
    ("t3-cpu-eq-regular", T, 'ok = rows[0][5] in ("regular", "regular_1") and', 'ok = rows[0][5] == "regular" and'),
    ("t3-cpu-any-qos", T, 'ok = rows[0][5] in ("regular", "regular_1") and', "ok ="),
    ("t3-cpu-startswith", T, 'ok = rows[0][5] in ("regular", "regular_1") and', 'ok = rows[0][5].startswith("regular") and'),
    ("t3-cpu-account", T, 'and rows[0][6] == "m3246"\n', 'and rows[0][6] in ("m3246", "m3246_g")\n'),
    ("t3-gpu-eq-regular", T, 're.fullmatch(r"(gpu_)?regular(_[0-9]+)?", rows[0][5]) is not None', 'rows[0][5] == "regular"'),
    ("t3-gpu-startswith", T, 're.fullmatch(r"(gpu_)?regular(_[0-9]+)?", rows[0][5]) is not None',
     'rows[0][5].lstrip("gpu_").startswith("regular")'),
    ("t3-gpu-unanchored", T, 're.fullmatch(r"(gpu_)?regular(_[0-9]+)?", rows[0][5])', 're.search(r"(gpu_)?regular(_[0-9]+)?", rows[0][5])'),
    ("t3-gpu-accept-debug", T, 'r"(gpu_)?regular(_[0-9]+)?"', 'r"(gpu_)?(regular|debug)(_[0-9]+)?"'),
    ("t3-gpu-any-qos", T, 'ok = re.fullmatch(r"(gpu_)?regular(_[0-9]+)?", rows[0][5]) is not None and rows', 'ok = rows'),
    ("t3-gpu-gres-off", T, ' \\\n        and any(re.fullmatch(r"gres/gpu=[1-9][0-9]*", x) for x in rows[0][7].split(","))', ""),
    ("t3-gpu-gres-zero", T, 'r"gres/gpu=[1-9][0-9]*"', 'r"gres/gpu=[0-9]+"'),
    ("t3-gpu-gres-substr", T, 'any(re.fullmatch(r"gres/gpu=[1-9][0-9]*", x) for x in rows[0][7].split(","))', '"gres/gpu" in rows[0][7]'),
    ("t3-pilot-role", T, 'row_ok "$OUT/sacct-pilot.txt" "$PJ" ibucovf_pilot cpu', 'row_ok "$OUT/sacct-pilot.txt" "$PJ" ibucovf_pilot gpu'),
    ("t3-repro-role", T, 'row_ok "$OUT/sacct-repro.txt" "$jid" "$NAME" gpu', 'row_ok "$OUT/sacct-repro.txt" "$jid" "$NAME" cpu'),
    ("t3-print-pilot-off", T, '  echo "sacct row of the CPU pilot $PJ: $(head -3 "$OUT/sacct-pilot.txt")"', "  :"),
    ("t3-print-repro-off", T, '  echo "sacct row of $NAME $jid: $(head -3 "$OUT/sacct-repro.txt")"', "  :"),
    # --- amendment 3 follow-up: an unknown role fails closed (cov2d's mutant)
    ("c-role-else-pass", T, "else:\n    ok = False\n", "else:\n    ok = ok\n"),
    ("t-billing-off", T, '|| refuse 7 "the GPU node\'s billing value: $(tail -1 "$OUT/gpu-node-billing.txt")"', "|| true"),
    ("t-fetch-out-dir-joined", T, "fetch $NS out-gpurepro $UNIT.npz", "fetch $NS/out-gpurepro $UNIT.npz"),
    ("t-fetch-done-off", T, '[ "$(tail -n 1 "$OUT/fetch.err")" = "FETCH-DONE 3 files" ] || refuse 7', "true || refuse 7"),
    ("t-digest-off", T, '    if man.get(n) != h or node.get(n) != h:', "    if False:"),
    ("t-compare-off", T, '[ "$crc" = 0 ] || refuse 7 "the GPU reproduction differs from the CPU pilot: the bulk stays on CPU"',
     "true"),
    ("t-wrap-off", T, "RB=(/usr/bin/env -i PATH=/usr/bin:/bin HOME=/tmp /bin/bash --noprofile --norc -c)",
     "RB=(bash --noprofile --norc -c)"),
]


def test_classes(path):
    tree = ast.parse(Path(path).read_text())
    local = {n.name: [b.attr if isinstance(b, ast.Attribute) else getattr(b, "id", "") for b in n.bases]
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
    os.symlink(ROOT / "nd-unfolding", root / "nd-unfolding")
    return d


def n_tests(path: Path) -> int:
    """The test methods of CLASSES in the test file (what a full run must report)."""
    tree = ast.parse(path.read_text())
    return sum(1 for n in tree.body if isinstance(n, ast.ClassDef) and n.name in CLASSES
               for f in n.body if isinstance(f, ast.FunctionDef) and f.name.startswith("test_"))


def run_suite(d):
    """(rc, ran, skipped, tail), as the bulk runner: a kill counts only when every test ran and none was skipped."""
    env = dict(os.environ, OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1",
               VECLIB_MAXIMUM_THREADS="1")
    try:
        r = subprocess.run([sys.executable, "-I", "-B", str(d / "test_ibucovf_gpu.py"), *CLASSES], cwd=d, env=env,
                           capture_output=True, timeout=1800)
    except subprocess.TimeoutExpired:
        return 124, -1, False, "the suite timed out (1800 s)"
    err = r.stderr.decode()
    m = re.search(r"^Ran (\d+) tests? in ", err, re.M)
    return r.returncode, int(m.group(1)) if m else -1, "skipped=" in err, r.stdout.decode()[-300:] + err[-600:]


def main(argv):
    got = test_classes(HERE / "test_ibucovf_gpu.py")
    if set(got) != set(CLASSES):
        print("CLASS-LIST: the test file defines %s, the runner runs %s" % (sorted(got), sorted(CLASSES)))
        return 7
    names = [m[0] for m in MUTANTS]
    if len(set(names)) != len(names):
        print("REFUSED: duplicate mutant names")
        return 2
    chosen = [m for m in MUTANTS if not argv or m[0] in argv]
    unknown = sorted(set(argv) - set(names))
    if unknown or not chosen:
        print("REFUSED: unknown mutant names %s, or none selected" % unknown)
        return 2
    want = n_tests(HERE / "test_ibucovf_gpu.py")
    with tempfile.TemporaryDirectory() as td:
        rc, ran, skipped, tail = run_suite(mirror(td))
    if rc != 0 or ran != want or skipped:
        print("REFUSED: the unmutated suite fails, ran %d of %d tests, or skipped some:\n%s" % (ran, want, tail))
        return 7
    print("baseline suite passes (%s, %d tests, none skipped); %d mutants; start %s" % (", ".join(CLASSES), want, len(chosen),
                                                                 time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())),
          flush=True)
    survivors, broken = [], []
    for name, f, old, new in chosen:
        with tempfile.TemporaryDirectory() as td:
            try:
                d = mirror(td)
            except (OSError, shutil.Error) as e:
                print("%-26s BROKEN (mirror: %s)" % (name, e), flush=True)
                broken.append(name)
                continue
            text = (d / f).read_text()
            if text.count(old) != 1:
                print("REFUSED: %s: the target occurs %d times in %s" % (name, text.count(old), f))
                return 2
            (d / f).write_text(text.replace(old, new))
            if f == T:
                r = subprocess.run([sys.executable, "-I", "-B", str(d / "make_gpu_driver.py"), str(d)], capture_output=True)
                if r.returncode != 0:
                    print("REFUSED: %s: the driver did not re-render" % name)
                    return 2
            elif f == G:
                r = subprocess.run([sys.executable, "-I", "-B", str(d / "make_gpu_driver.py"), str(d)], capture_output=True)
                if r.returncode != 0:
                    print("REFUSED: %s: the driver did not re-render" % name)
                    return 2
            rc, ran, skipped, tail = run_suite(d)
        if rc == 0:
            verdict = "SURVIVED"
            survivors.append(name)
        elif ran == want and not skipped:
            verdict = "killed"
        else:
            verdict = "BROKEN (ran %d of %d)" % (ran, want)
            broken.append(name)
        print("%-26s %s" % (name, verdict), flush=True)
    killed = len(chosen) - len(survivors) - len(broken)
    print("end %s: %d/%d killed%s%s" % (time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), killed, len(chosen),
                                       "" if not survivors else "; survivors: " + ", ".join(survivors),
                                       "" if not broken else "; broken (not counted as killed): " + ", ".join(broken)))
    return 0 if not survivors and not broken else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
