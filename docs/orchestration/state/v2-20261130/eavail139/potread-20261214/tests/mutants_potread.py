#!/usr/bin/env python3
"""Mutants of the POT_Total read package, each run against all three suites in a mirror (never the live tree).

    python3 -I tests/mutants_potread.py [--only NAME[,NAME...] | --only __baseline_only__ | --plant-no-git]

Suites: tests/test_pot_meta_sum.py, tests/test_potread_login.py, tests/test_potread_connect.py, each with -v. A mutant
is KILLED when any suite fails.
SKIPS (DIR-RULING-POWER-SKIP-20261214), carried from mutants_f0_connect.py (lane/eav139-f0-launch-20261214): every
suite's skipped tests are counted BY REASON (both repr quote forms) and checked against unittest's own skipped=N. The
live tree's suites run first and set the bar; the baseline is BAD (rc 2, nothing run) on any power-predicate skip,
skips other than the live tree's (reason by reason), or a suite with no unittest summary; a mutant run that fails any
of those is a survivor (SKIPS-CHANGED), never a kill. --plant-no-git builds the baseline mirror with no repository and
must end BAD or failed (rc 2); a pass there is rc 1.
CENSUS (ops, 2026-12-15): each suite's `Ran N` is recorded for the live tree and the mirror; the baseline is BAD unless
the three counts match pair by pair (mirror total = live total). Each count is printed with the LIVE and BASELINE lines.
The mirror is a temp base laid out like the checkout: this package at its repo-relative path, every file the login's
BOUND block names, docs/orchestration/fleet-power/ WHOLE, and a REAL git repository whose HEAD commits
docs/orchestration/fleet-hosts.txt as this checkout's HEAD has it (fleet_test_support reads that blob; without it the
launcher tests would SKIP). The two real-fence tests read a full checkout: the runner names this one as
POTREAD_LIVE_REPO (job_fence_check.py and make_readset.py are never mutated).
Every mutant but a connect_potread.sh one is followed by fill_potread_pins.py in the mirror, so the BOUND block and the
launcher's pins follow the mutated bytes and only behaviour can kill it. A connect_potread.sh mutant is not re-filled
(render_power.apply would rewrite a rendered block; no mutant here touches one). An anchor that does not occur
exactly once prints ANCHOR-MISSING and counts as a SURVIVOR. One line per mutant; the last line is
`MUTANTS killed=<k>/<n> survivors=<names>`. Exit 0 only if the baseline passes and every mutant is killed."""
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
PKGD = os.path.dirname(HERE)
REPO = subprocess.run(["git", "-C", PKGD, "rev-parse", "--show-toplevel"], check=True, stdout=subprocess.PIPE,
                      text=True).stdout.strip()
REL = os.path.relpath(PKGD, REPO)
R, LG, J, C, F = "pot_meta_sum.py", "login_potread.sh", "sbatch_potread.sh", "connect_potread.sh", "fetch_potread.sh"
SUITES = ("test_pot_meta_sum.py", "test_potread_login.py", "test_potread_connect.py")
HOSTS = "docs/orchestration/fleet-hosts.txt"
GIT_ENV = {"PATH": "/usr/bin:/bin", "HOME": "/nonexistent", "GIT_CONFIG_NOSYSTEM": "1"}

MUTANTS = [
    # ---- the reader: the frozen rule, its boundaries and its inputs
    ("R1-rel-tol-x10", R, "if not rel[pl] <= REL_TOL)", "if not rel[pl] <= REL_TOL * 10)"),
    ("R2-half-unit-strict", R, "if abs(t_sum - PRINTED) <= HALF_UNIT else", "if abs(t_sum - PRINTED) < HALF_UNIT else"),
    ("R3-stop-shows-t", R, 'show_t = s["self_check"] == "PASS"', "show_t = True"),
    ("R4-no-undetermined", R, "    if no_total:\n", "    if False:\n"),
    ("R5-undetermined-before-stop", R, "    if not show_t:\n        s[\"verdict\"] = \"STOP\"",
     "    if no_total:\n        s[\"verdict\"] = \"UNDETERMINED\"\n        s[\"no_pot_total\"] = {\"count\": len(no_total), \"paths\": no_total}\n"
     "        return s, tsv, 3\n    if not show_t:\n        s[\"verdict\"] = \"STOP\""),
    ("R6-errors-pass-self-check", R, '"self_check": "PASS" if not errors and not mismatch and not nonfinite else "FAIL"',
     '"self_check": "PASS" if not mismatch and not nonfinite else "FAIL"'),
    ("R7-total-assumed", R, '"total": total if b_total else None}', '"total": total}'),
    ("R8-entry-unchecked", R, "            if meta.GetEntry(i) <= 0:", "            if meta.GetEntry(i) < -1:"),
    ("R9-row-count-unchecked", R, "if len(rows) != N_ROWS or len({r[0] for r in rows}) != N_ROWS:",
     "if not rows:"),
    ("R10-path-unchecked", R, 'if not m or m.group(1) not in PLAYLISTS:', "if False:"),
    ("R11-read-mode-unchecked", R, 'if len(f) != 2 or f[1] != "plain":', "if len(f) != 2:"),
    ("R12-expected-int-ok", R, "if type(v) is not float or not math.isfinite(v) or v <= 0:",
     "if not math.isfinite(v) or v <= 0:"),
    ("R13-out-reused", R, "            if os.path.lexists(d):\n                raise InputError",
     "            if False:\n                raise InputError"),
    ("R14-workers-unbounded", R, "    if not 1 <= a.workers <= 64:", "    if False:"),
    ("R15-zombie-read", R, "        if f.IsZombie():\n            return {\"error\": \"open failed\"}\n", ""),
    ("R16-zombie-leaks", R, "    if not f:\n        return {\"error\": \"open failed\"}\n    try:\n        if f.IsZombie():",
     "    if not f or f.IsZombie():\n        return {\"error\": \"open failed\"}\n    try:\n        if False:"),
    ("R17-header-unchecked", R, 'if not lines or lines[0] != "path\\tread_mode":', "if not lines:"),
    # read-1 guards (finding numbers in brackets)
    ("R18-preflight-skipped", R, "    checks = [pre(p) for p, _ in rows]", "    checks = [{\"id\": None} for p, _ in rows]"),   # [1]
    ("R19-preflight-link-ok", R, "        if os.path.realpath(path) != path:\n            return {\"error\": \"preflight: not its own",
     "        if False:\n            return {\"error\": \"preflight: not its own"),                                         # [1]
    ("R20-preflight-nlink-ok", R, "    if st.st_nlink != 1:", "    if st.st_nlink < 1:"),                                # [1]
    ("R21-identity-unchecked", R, "if (st.st_dev, st.st_ino) != ident or", "if False or"),                              # [1]
    ("R22-used-status-unchecked", R, "            if b_used.GetEntry(i) <= 0:", "            if b_used.GetEntry(i) < -1:"),  # [2]
    ("R23-total-status-unchecked", R, "                if b_total.GetEntry(i) <= 0:",
     "                if b_total.GetEntry(i) < -1:"),                                                                     # [2]
    ("R24-used-nonfinite-ok", R, "            if not math.isfinite(u):", "            if False:"),                         # [2]
    ("R25-total-nonfinite-ok", R, "                if not math.isfinite(t):", "                if False:"),                 # [2]
    ("R26-exception-escapes", R, '        return {"error": f"exception {x.__class__.__name__}"}', "        raise"),          # [2]
    ("R27-dup-keys-ok", R, "json.load(fh, object_pairs_hook=_no_dup)", "json.load(fh)"),                                # [4]
    ("R28-not-atomic", R, '    part = out + ".partial"\n', "    part = out\n"),                                         # [12]
    ("R29-nan-written", R, "sort_keys=True, allow_nan=False)", "sort_keys=True, allow_nan=True)"),                                                         # [2]
    ("R30-pool-no-timeout", R, ".get(timeout=POOL_TIMEOUT_S)", ".get()"),                                                # [12]
    ("R31-nonfinite-passes", R, 'if not errors and not mismatch and not nonfinite else', 'if not errors and not mismatch else'),  # read 2
    ("R32-ident-dropped", R, 'results = reader([(p, c["id"]) for', 'results = reader([(p, None) for'),                  # read 2
    ("R33-nul-ok", R, '        if "\\x00" in ln:\n', '        if False:\n'),                                            # read 2
    ("R34-branch-entries-unchecked", R, '            if b and int(b.GetEntries()) != n:', '            if False:'),     # read 2
    ("G1-fill-validate-skipped", "fill_potread_pins.py", "    validate(rs_new, ex_new)\n", ""),                         # [4]
    # ---- the login
    ("L1-fence-rc-ignored", LG, 'assert "refused" not in d and d["atime_hits_remaining"] == [], d\' "$fc" && [ "$frc" = 0 ] \\',
     'assert "refused" not in d and d["atime_hits_remaining"] == [], d\' "$fc" \\'),
    ("L2-fence-hits-ignored", LG, 'assert d["hits"] == 0 and d["rows"] == 1818', 'assert d["rows"] == 1818'),
    ("L3-fence-rows-ignored", LG, 'assert d["hits"] == 0 and d["rows"] == 1818 and', 'assert d["hits"] == 0 and'),
    ("L4-fence-not-run", LG, 'fc=$(cd "$PW" && "$PYL" -I -B "$W/$A0N/job_fence_check.py" --repo "$W" --readset "$RS"); frc=$?',
     'fc=\'{"hits": 0, "rows": 1818, "read_mode_mismatch": [], "protected_paths": 36, "atime_hits_remaining": []}\'; frc=0'),
    ("L5-fence-mismatch-ignored", LG, 'and d["read_mode_mismatch"] == [] and', "and"),
    ("L6-pythonpath-kept", LG, "unset PYTHONPATH PYTHONHOME PYTHONSTARTUP PYTHONUSERBASE PYTHONINSPECT PYTHONEXECUTABLE\nTS=",
     "TS="),
    ("L7-name-after-sbatch", LG, 'NAMES+=("$J")\nc=$(sbatch "${ARGV[@]}") || stop "sbatch"',
     'c=$(sbatch "${ARGV[@]}") || stop "sbatch"\nNAMES+=("$J")'),
    ("L8-lock-not-exclusive", LG, 'mkdir -- "$P/eav139-potread-submit.lock"', 'mkdir -p -- "$P/eav139-potread-submit.lock"'),
    ("L9-no-second-queue-fence", LG, 'fence "before sbatch"\n', ""),
    ("L10-qos-unchecked", LG, '  [[ $kv == *" QOS=gpu_debug "* ]] || stop "job $1\'s QOS is not gpu_debug"', "  true"),
    ("L11-time-unchecked", LG, '  [[ $kv == *" TimeLimit=$TL "* ]] || stop "job $1\'s time limit is not $TL"\n', ""),
    ("L12-balance-whole", LG, "sys.exit(0 if Fraction(sys.argv[1]) <= b / 2 else 3)", "sys.exit(0 if Fraction(sys.argv[1]) <= b else 3)"),
    ("L13-headroom-unchecked", LG, '[ "$head" -ge "$NEED_KIB" ] || stop', 'true || stop'),
    ("L14-job-copy-unchecked", LG, '[[ $want =~ ^[0-9a-f]{64}$ ]] && [ "${jh%% *}" = "$want" ] || stop "the job script copy',
     'true || stop "the job script copy'),
    ("L15-bound-unchecked", LG, '(cd "$W" && sha256sum -c --strict "$PW/bound.sha256") || stop "bound blobs differ"',
     '(cd "$W" && sha256sum -c --strict "$PW/bound.sha256") || true'),
    ("L16-own-job-ignored", LG, '[ "$nq" = 0 ] || stop "an $J job is queued or running ($1)"', "true"),
    ("L17-exempt-own-job", LG, '[[ ${x#*:} != eav139_* ]] || { echo "STOP EXEMPT may not exempt our own job $x"; exit 2; }', "true"),
    ("L18-sbatch-id-loose", LG, '[[ $c =~ ^[0-9]+$ ]] || stop "sbatch printed [$c], not a bare job id"',
     'c=${c%%;*}; [[ $c =~ ^[0-9]+$ ]] || stop "sbatch printed [$c], not a bare job id"'),                               # [7]
    ("L19-cov2d-ignored", LG, '[ -z "$cv" ] || stop "a cov2d job is unended ($1)', 'true || stop "a cov2d job is unended ($1)'),
    ("L20-end-mark-ignored", LG, '[[ $name == *"|" ]] || stop "squeue printed a row without its end mark ($1): $id"', "true"),
    ("L21-date-form-unchecked", LG, 'TS=$(date -u +%Y%m%dT%H%M%SZ) && [[ $TS =~ ^[0-9]{8}T[0-9]{6}Z$ ]] || { echo "STOP date gave [$TS]"; exit 2; }',
     'TS=$(date -u +%Y%m%dT%H%M%SZ) || { echo "STOP date gave [$TS]"; exit 2; }'),
    ("L22-records-unchecked", LG, '  [ "$n" = 1 ] || stop "job $1 has $n records, not one"\n', ""),
    ("L23-array-unchecked", LG, '[[ $kv != *" ArrayJobId="* && $kv != *" ArrayTaskId="* ]] || stop "job $1 is an array"', "true"),
    ("L24-account-unchecked", LG, '[[ $kv == *" JobName=$J "* && $kv == *" Account=m3246_g "* ]] || stop', '[[ $kv == *" JobName=$J "* ]] || stop'),
    ("L25-slurm-env-allowed", LG, 'SBATCH_*|SALLOC_*|SRUN_*|SQUEUE_*|SACCT_*|SCANCEL_*|SCONTROL_*|SLURM_JOB_ID|SLURM_JOBID|SLURM_CLUSTERS|SLURM_CONF) bad=',
     'SLURM_JOB_ID|SLURM_JOBID) bad='),
    ("L26-qos-regular", LG, "-A m3246_g -C gpu --gpus-per-node=4 -q debug -t", "-A m3246_g -C gpu --gpus-per-node=4 -q regular -t"),
    # the GPU re-bind (m3246 -> m3246_g, the director's GPU-only rule, 2026-12-15)
    ("G1-iris-cpu-balance", LG, 'if l.split()[:1] == ["m3246_g"]]', 'if l.split()[:1] == ["m3246"]]'),
    ("G2-iris-cpu-row-printed", LG, "row=$(awk '$1 == \"m3246_g\" {print; exit}'", "row=$(awk '$1 == \"m3246\" {print; exit}'"),
    ("G3-argv-cpu-account", LG, "ARGV=(--parsable -A m3246_g -C gpu", "ARGV=(--parsable -A m3246 -C gpu"),
    ("G4-argv-cpu-constraint", LG, "-A m3246_g -C gpu --gpus-per-node=4 -q", "-A m3246_g -C cpu --gpus-per-node=4 -q"),
    ("G5-argv-no-gpus", LG, "-C gpu --gpus-per-node=4 -q debug", "-C gpu -q debug"),
    ("G6-features-unchecked", LG, '  [[ $kv == *" Features=gpu "* || $kv == *" Features=gpu&a100 "* ]] || stop "job $1\'s Features is not gpu or gpu&a100"', "  true"),
    ("G7-tres-unchecked", LG, '  [[ $kv == *" TresPerNode=gres/gpu:4 "* ]] || stop', "  true || stop"),
    ("G8-qos-debug-accepted", LG, '  [[ $kv == *" QOS=gpu_debug "* ]] ||', '  [[ $kv == *" QOS=gpu_debug "* || $kv == *" QOS=debug "* ]] ||'),
    ("G9-features-prefix", LG, '[[ $kv == *" Features=gpu "* ||', '[[ $kv == *" Features=gpu"* ||'),
    # D01 (the director, 2026-12-17): Perlmutter's real read-back is Features=gpu&a100 (receipt 3a52e673)
    ("G10-features-real-form-refused", LG, ' || $kv == *" Features=gpu&a100 "* ]] || stop', ' ]] || stop'),
    ("G11-features-any-gpu-compound", LG, '$kv == *" Features=gpu&a100 "* ]]', '$kv == *" Features=gpu&"* ]]'),
    ("G12-features-a100-prefix", LG, '$kv == *" Features=gpu&a100 "* ]]', '$kv == *" Features=gpu&a100"* ]]'),
    ("L27-prior-job-ok", LG, '[ -z "$pr" ] || stop "an $J job is in sacct', 'true || stop "an $J job is in sacct'),           # [8]
    ("L28-bound-count-unchecked", LG, '[ "$nb" -eq "$N_BOUND" ] || stop', 'true || stop'),                                 # [5]
    ("L29-bsha-not-sent", LG, '"$JOB" "$PW" "$M" "$BSHA")', '"$JOB" "$PW" "$M")'),                                        # [5]
    ("L30-queue-fence-before-scan", LG, 'RS=$W/$PKG/readset-potread.tsv\nfc=$(cd "$PW" && "$PYL" -I -B "$W/$A0N/job_fence_check.py" --repo "$W" --readset "$RS"); frc=$?\necho "job_fence_check rc=$frc: $fc"\n"$PYL" -I -B -c \'import json, sys\ndef nodup(p):\n    k = [a for a, _ in p]\n    assert len(k) == len(set(k)), ("duplicate keys", k)\n    return dict(p)\nd = json.loads(sys.argv[1], object_pairs_hook=nodup)\nassert all(type(d[k]) is int for k in ("hits", "rows", "protected_paths")) and type(d["read_mode_mismatch"]) is list, d\nassert d["hits"] == 0 and d["rows"] == 1818 and d["read_mode_mismatch"] == [] and d["protected_paths"] == 36, d\nassert "refused" not in d and d["atime_hits_remaining"] == [], d\' "$fc" && [ "$frc" = 0 ] \\\n  || stop "job_fence_check did not pass on the bound readset (rc $frc)"\nfence "before sbatch"\n',
     'fence "before sbatch"\nRS=$W/$PKG/readset-potread.tsv\nfc=$(cd "$PW" && "$PYL" -I -B "$W/$A0N/job_fence_check.py" --repo "$W" --readset "$RS"); frc=$?\necho "job_fence_check rc=$frc: $fc"\n"$PYL" -I -B -c \'import json, sys\ndef nodup(p):\n    k = [a for a, _ in p]\n    assert len(k) == len(set(k)), ("duplicate keys", k)\n    return dict(p)\nd = json.loads(sys.argv[1], object_pairs_hook=nodup)\nassert all(type(d[k]) is int for k in ("hits", "rows", "protected_paths")) and type(d["read_mode_mismatch"]) is list, d\nassert d["hits"] == 0 and d["rows"] == 1818 and d["read_mode_mismatch"] == [] and d["protected_paths"] == 36, d\nassert "refused" not in d and d["atime_hits_remaining"] == [], d\' "$fc" && [ "$frc" = 0 ] \\\n  || stop "job_fence_check did not pass on the bound readset (rc $frc)"\n'),  # [6]
    ("L31-bash-env-allowed", LG, '[ -z "${BASH_ENV+x}${ENV+x}" ] || { echo "STOP BASH_ENV or ENV',
     'true || { echo "STOP BASH_ENV or ENV'),                                                                             # [11]
    ("L32-jobid-unchecked", LG, '  [[ $sj == "JobId=$1 "* ]] || stop "job $1\'s record does not begin JobId=$1"\n', ""),
    ("L38-jobid-anywhere", LG, '[[ $sj == "JobId=$1 "* ]]', '[[ $kv == *" JobId=$1 "* ]]'),                       # read 2       # [7]
    ("L33-quota-any-fs", LG, 'NR==1 && NF>=4 && $1 == "/pscratch" &&', 'NR==1 && NF>=4 &&'),
    ("L39-quota-used-loose", LG, '$2 ~ /^[0-9]+[*]?$/ {u=$2; sub(/[*]$/,"",u);', '$2 != "" {u=$2; gsub(/[*]/,"",u);'),  # read 2
    ("L40-not-strict", LG, 'sha256sum -c --strict "$PW/bound.sha256"', 'sha256sum -c "$PW/bound.sha256"'),     # read 2                                # [10]
    ("L34-pw-default-mode", LG, 'mkdir -m 0700 "$PW"', 'mkdir "$PW"'),                                                   # [5]
    ("L36-fence-types-loose", LG, 'assert all(type(d[k]) is int for k in ("hits", "rows", "protected_paths")) and type(d["read_mode_mismatch"]) is list, d\n', ""),
    ("L37-fence-dup-keys-ok", LG, "d = json.loads(sys.argv[1], object_pairs_hook=nodup)", "d = json.loads(sys.argv[1])"),
    ("L35-sacct-only-at-start", LG, '  local sa cv pr\n  sa=$(sacct', '  local sa cv pr\n  [ "$1" = start ] || return 0\n  sa=$(sacct'),  # [6]
    # ---- the job script
    ("J1-pw-unchecked", J, '[[ $PW =~ ^/pscratch/sd/j/josephrb/eav139-potread-[0-9]{8}T[0-9]{6}Z$ ]] || stop', "true || stop"),
    ("J2-args-unchecked", J, '[ "$#" -eq 3 ] || stop "takes exactly <PW> <M> <BSHA>"', "true"),
    ("J3-m-unchecked", J, '[[ $M =~ ^[0-9a-f]{40}$ ]] || stop "M is not 40 hex"', "true"),
    ("J4-bsha-unchecked", J, '[ "${b%% *}" = "$BSHA" ] || stop', 'true || stop'),                                           # [5]
    ("J5-run-lock-reused", J, 'mkdir "$PW/run.lock" || stop', 'mkdir -p "$PW/run.lock" || stop'),                         # [12]
    ("J6-bound-count-unchecked", J, '[ "$n" -eq "$N_BOUND" ] || stop', 'true || stop'),                                   # [5]
    ("J7-not-strict", J, "sha256sum -c --strict --quiet", "sha256sum -c --quiet"),                                         # [5]
    ("J8-restart-ok", J, '[ "${SLURM_RESTART_COUNT:-0}" = 0 ] || stop', 'true || stop'),                                  # [12]
    ("J9-bash-env-ok", J, '[ -z "${BASH_ENV+x}${ENV+x}" ] || stop', 'true || stop'),                                      # [11]
    ("J10-bsha-format", J, '[[ $BSHA =~ ^[0-9a-f]{64}$ ]] || stop', 'true || stop'),                                      # [5]
    # ---- the launcher
    ("C1-exempt-not-sent", C, 'RCMD="exec env -u BASH_ENV -u ENV timeout -k 150 1500 nice -n 19 bash -s $M submit $EXA"',
     'RCMD="exec env -u BASH_ENV -u ENV timeout -k 150 1500 nice -n 19 bash -s $M submit -"'),
    ("C8-fetch-bash-env-kept", C, 'RCMD="exec env -u BASH_ENV -u ENV timeout -k 10 900', 'RCMD="exec timeout -k 10 900'),  # [11]
    ("C2-fetch-name-loose", C, '[[ "$PWN" =~ ^eav139-potread-[0-9]{8}T[0-9]{6}Z$ ]]', '[[ "$PWN" =~ ^eav139-[a-z0-9-]+$ ]]'),
    ("C3-blinding-rows-f0", C, 'on && index($2, "/eavail139/potread-20261214/")', 'on && index($2, "/f0-20261213/")'),
    ("C4-submit-wall-short", C, "M=$4; FLAG=${5:-}; SCRIPT=$SL; PIN=$SL_SHA; WALL=1800", "M=$4; FLAG=${5:-}; SCRIPT=$SL; PIN=$SL_SHA; WALL=600"),
    ("C5-fetch-takes-exempt", C, '[ -z "${EAV139_EXEMPT_JOBS+x}" ] || { echo "REFUSED: EAV139_EXEMPT_JOBS is set: fetch', 'true || { echo "REFUSED: EAV139_EXEMPT_JOBS is set: fetch'),
    ("C6-exempt-own-job", C, '[[ "${x#*:}" != eav139_* ]] || { echo "REFUSED: EAV139_EXEMPT_JOBS may not exempt our own job', 'true || { echo "REFUSED: EAV139_EXEMPT_JOBS may not exempt our own job'),
    ("C7-m-unchecked", C, '          [[ "$M" =~ ^[0-9a-f]{40}$ ]] || { echo "REFUSED: M is not 40 hex"; exit 2; }\n          EXEMPT=', "          EXEMPT="),
    # ---- the fetch
    ("F1-sacct-any-name", F, 'sacct -j "$id" -P --name=eav139_potread -o', 'sacct -j "$id" -P -o'),
    ("F2-pw-name-loose", F, "[[ $2 =~ ^eav139-potread-[0-9]{8}T[0-9]{6}Z$ ]]", "[[ $2 =~ ^eav139-[a-z0-9-]+[0-9]{8}T[0-9]{6}Z$ ]]"),
    ("F3-no-err-logs", F, 'logs+=("$PW/logs/job-$id.out" "$PW/logs/job-$id.err" "$PW/logs/env-$id.log")',
     'logs+=("$PW/logs/job-$id.out" "$PW/logs/env-$id.log")'),
    ("F4-no-summary", F, '"$PW"/out/potread.tsv "$PW"/out/potread-summary.json; do', '"$PW"/out/potread.tsv; do'),
    ("F5-walk-links", F, '  for part in "${parts[@]}"; do cur=$cur/$part; [ ! -L "$cur" ] || return 1; done\n',
     '  for part in "${parts[@]}"; do cur=$cur/$part; done\n'),
    ("F6-pw-identity", F, '[ -d "$PW" ] && [ ! -L "$PW" ] && [ "$(stat -c %d:%i "$PW")" = "$PWID" ] || return 1',
     '[ -d "$PW" ] && [ ! -L "$PW" ] || return 1'),
    ("F7-job-id-size-unchecked", F, '&& { [ "$sz" -eq "${#id}" ] || [ "$sz" -eq $((${#id} + 1)) ]; }; then', "; then"),  # read 2
    ("F13-job-id-loose", F, "$id =~ ^[0-9]{1,20}$ ]]", "$id =~ ^[0-9]+ ]]"),                                              # [14]
    ("F14-partial-ignored", F, '  && fail "out.partial is present:', '  && true "out.partial is present:'),             # read 2
    ("F15-half-result-ok", F, '[ "$nout" != 1 ] || fail', 'true || fail'),                                               # read 2
    ("F9-id-descriptor-unchecked", F, '    elif ! same "$PW/job.jobid" 6; then', "    elif false; then"),                  # [14]
    ("F11-npz-hashed", F, '    elif [[ $rel == *.[nN][pP][zZ]* ]]; then\n      d=npz-not-read\n', ""),               # [14]
    ("F12-no-sacct-by-name", F, '  sacct -X -P -S now-14days --name=eav139_potread', '  true'),                           # [8]
    ("F10-log-glob", F, '  logs=("$PW/logs/login.log" "$PW/logs/cancel.txt" "$PW/logs/sbatch-line.txt" "$PW/logs/tee.rc")',
     '  logs=("$PW"/logs/*.log "$PW"/logs/*.txt "$PW"/logs/*.out "$PW/logs/tee.rc")'),                                     # [14]
    ("F8-linked-pw", F, '[ -d "$PW" ] && [ ! -L "$PW" ] || { echo "STOP no $PW"; exit 2; }', '[ -d "$PW" ] || { echo "STOP no $PW"; exit 2; }'),
]


def bound_files():
    sys.path.insert(0, PKGD)
    import fill_potread_pins as fill
    text = open(os.path.join(PKGD, LG)).read()
    rows = text[text.index(fill.BEGIN) + len(fill.BEGIN):text.index(fill.END)].splitlines()
    return [r.split("  ", 1)[1] for r in rows]


def copy_dir(git=True):
    base = os.path.realpath(tempfile.mkdtemp(prefix="potm-", dir=os.environ.get("TMPDIR")))
    d = os.path.join(base, REL)
    shutil.copytree(PKGD, d, ignore=shutil.ignore_patterns("__pycache__"))
    for f in bound_files():
        os.makedirs(os.path.dirname(os.path.join(base, f)), exist_ok=True)
        shutil.copy2(os.path.join(REPO, f), os.path.join(base, f))
    fp = os.path.join("docs", "orchestration", "fleet-power")
    shutil.copytree(os.path.join(REPO, fp), os.path.join(base, fp), ignore=shutil.ignore_patterns("__pycache__"))
    if not git:             # --plant-no-git: a mirror with no repository; its baseline must be BAD
        return base, d
    blob = subprocess.run(["git", "-C", REPO, "show", f"HEAD:{HOSTS}"], check=True, stdout=subprocess.PIPE,
                          env=GIT_ENV).stdout
    with open(os.path.join(base, HOSTS), "wb") as fh:
        fh.write(blob)
    g = ["git", "-c", "user.name=mutant-mirror", "-c", "user.email=mutant-mirror@invalid", "-C", base]
    subprocess.run(g + ["init", "-q"], check=True, env=GIT_ENV)
    subprocess.run(g + ["add", "-f", HOSTS], check=True, env=GIT_ENV)
    subprocess.run(g + ["commit", "-q", "-m", "fleet-hosts.txt"], check=True, env=GIT_ENV)
    return base, d


SKIP_RE = re.compile(r""" \.\.\. skipped (['"])(.*)\1$""")   # repr() quotes a reason holding ' with "
SUMMARY_RE = re.compile(r"^(OK|FAILED) \(.*\bskipped=(\d+)")
POWER = "power predicate"           # fleet_test_support.fleet_checkout's SkipTest reason names it


def skips_of(out):
    """unittest -v output -> {reason: count} of every skipped test (DIR-RULING-POWER-SKIP-20261214)"""
    by, summary, done = {}, 0, False
    for line in out.splitlines():
        m = SKIP_RE.search(line)
        if m:
            by[m.group(2)] = by.get(m.group(2), 0) + 1
        if re.match(r"^Ran \d+ tests? in ", line):
            done = True
        m = SUMMARY_RE.match(line)
        if m:
            summary = int(m.group(2))
    if not done or not re.search(r"^(OK|FAILED)\b", out, re.M):
        by["(no unittest summary: the suite did not complete)"] = 1    # never a kill, never a clean baseline
    elif summary != sum(by.values()):
        by[f"(unittest's summary says skipped={summary}, the -v lines name {sum(by.values())})"] = 1
    return by


def skip_gate(by, live):
    """'' if the skips pass the gate, else why: no power-predicate skip, complete suites, and exactly the live tree's
    skips (reason by reason, not only the total)"""
    power = sum(n for r, n in by.items() if POWER in r)
    why = [r for r in by if r.split(": ", 1)[-1].startswith("(")]
    if power:
        why.append(f"{power} power-predicate skips")
    if by != live:
        why.append(f"skips {by} are not the live tree's {live}")
    return "; ".join(why)


def run_tests(d):
    """all three suites; rc is the first nonzero suite rc (0 if all pass); skips keyed '<suite>: <reason>'; ran maps
    each suite to its `Ran N` (None when the suite printed none)"""
    env = dict(os.environ, POTREAD_LIVE_REPO=REPO)
    env = {k: v for k, v in env.items() if not k.startswith("PYTHON") or k == "PYTHONDONTWRITEBYTECODE"}
    env["POTREAD_LIVE_REPO"] = REPO
    tmp = tempfile.mkdtemp(prefix="potmt-", dir=os.environ.get("TMPDIR"))
    env["TMPDIR"] = tmp
    rc, tails, by, ran = 0, [], {}, {}
    try:
        for s in SUITES:
            r = subprocess.run([sys.executable, "-B", os.path.join(d, "tests", s), "-v"], cwd=d,
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=env, timeout=900)
            tails.append(f"{s}: {(r.stdout.strip().splitlines() or [''])[-1]}")
            m = re.findall(r"^Ran (\d+) tests? in ", r.stdout, re.M)
            ran[s] = int(m[-1]) if len(m) == 1 else None
            for k, v in skips_of(r.stdout).items():
                by[f"{s}: {k}"] = v
            rc = rc or r.returncode
        return rc, tails, by, ran
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main(argv):
    names = [m[0] for m in MUTANTS]
    only = set(argv[argv.index("--only") + 1].split(",")) if "--only" in argv else None
    if "--plant-no-git" in argv:
        only = {"__baseline_only__"}
    if len(set(names)) != len(names) or (only is not None and not only <= set(names) and only != {"__baseline_only__"}):
        print("--only names unknown mutants, or two mutants share a name")
        return 2
    lrc, ltail, live, lran = run_tests(PKGD)      # the live tree's own run: its skips and counts are the bar
    print(f"LIVE rc={lrc} {ltail} ran={lran} skips={sum(live.values())} by reason {live}", flush=True)
    if None in lran.values():
        print(f"MUTANTS a live suite printed no single Ran line {lran}; nothing run")
        return 2
    if lrc != 0 or skip_gate(live, live):
        print(f"MUTANTS the live tree's suites are not clean ({skip_gate(live, live) or 'rc ' + str(lrc)}); nothing run")
        return 2
    base, d = copy_dir(git="--plant-no-git" not in argv)
    try:
        rc, tail, by, bran = run_tests(d)
    finally:
        shutil.rmtree(base, ignore_errors=True)
    bad = skip_gate(by, live)
    if bran != lran:
        bad = "; ".join(x for x in (bad, f"Ran counts {bran} are not the live tree's {lran}") if x)
    print(f"BASELINE rc={rc} {tail} ran={bran} skips={sum(by.values())} by reason {by}" + (f" BAD: {bad}" if bad else ""),
          flush=True)
    if rc != 0 or bad:
        print("MUTANTS baseline failed; nothing run")
        return 2
    if "--plant-no-git" in argv:
        print("PLANT the no-.git mirror PASSED its baseline: the skip gate is broken")
        return 1
    killed, surv, n = 0, [], 0
    for name, f, old, new in MUTANTS:
        if only is not None and name not in only:
            continue
        n += 1
        base, d = copy_dir()
        try:
            p = os.path.join(d, f)
            src = open(p).read()
            if src.count(old) != 1:
                print(f"{name} ANCHOR-MISSING (count {src.count(old)})", flush=True)
                surv.append(name)
                continue
            with open(p, "w") as fh:
                fh.write(src.replace(old, new))
            if f != C:
                fr = subprocess.run([sys.executable, "-I", "-B", os.path.join(d, "fill_potread_pins.py")],
                                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
                if fr.returncode != 0:
                    print(f"{name} REFILL-FAILED {fr.stdout.strip()[-200:]}", flush=True)
                    surv.append(name)
                    continue
            rc, tail, by, _ = run_tests(d)
            if skip_gate(by, live):                 # a mutant run that skips is never counted as a kill
                print(f"{name} SKIPS-CHANGED rc={rc} {tail} skips={sum(by.values())} by reason {by}", flush=True)
                surv.append(name)
                continue
        finally:
            shutil.rmtree(base, ignore_errors=True)
        state = "KILLED" if rc != 0 else "SURVIVED"
        killed += rc != 0
        if rc == 0:
            surv.append(name)
        print(f"{name} {state} rc={rc} {[t for t in tail if 'FAILED' in t] or tail}", flush=True)
    print(f"MUTANTS killed={killed}/{n} survivors={','.join(surv) or '-'}")
    return 0 if killed == n and n == len(MUTANTS if only is None else [m for m in MUTANTS if m[0] in only]) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
