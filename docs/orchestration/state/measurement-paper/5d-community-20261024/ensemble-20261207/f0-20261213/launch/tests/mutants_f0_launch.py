#!/usr/bin/env python3
"""Mutants of login_f0.sh, each run against tests/test_f0_launch.py in a mirror (never the live tree).

    python3 -I tests/mutants_f0_launch.py [--only NAME[,NAME...]]

The mirror is a temp base laid out like the checkout: this package at its repo-relative path, every file the login's
BOUND block names, the stand-in bank verdict the tests use, docs/orchestration/fleet-power/ WHOLE (the director's
baseline gate DIR-RULING-MIRROR-FLEETPOWER-20261214; the launcher's fill will load it), and an empty .git directory
(the pin filler refuses a base without one). The baseline runs first; if it fails, nothing runs. An anchor that does
not occur exactly once prints ANCHOR-MISSING and counts as a SURVIVOR, never as killed. One line per mutant; the last
line is `MUTANTS killed=<k>/<n> survivors=<names>`. Exit 0 only if the baseline passes and every mutant is killed."""
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
LAUNCH = os.path.dirname(HERE)
REPO = subprocess.run(["git", "-C", LAUNCH, "rev-parse", "--show-toplevel"], check=True, stdout=subprocess.PIPE,
                      text=True).stdout.strip()
REL = os.path.relpath(LAUNCH, REPO)
L = "login_f0.sh"

MUTANTS = [
    ("C1-cancel-no-ids", L, 'then timeout 20 scancel "${JOBS[@]}" || rc=1; fi', "then :; fi"),
    ("C2-cancel-no-names", L, 'timeout 20 scancel -u josephrb -n "$n" || rc=1', ":"),
    ("A1-bankv-dotdot", L, ' && [[ $BANKV != *..* ]] \\', " \\"),
    ("A2-M-not-hex", L, '[[ $M =~ ^[0-9a-f]{40}$ ]] || {', "true || {"),
    ("A3-dry-run", L, '[ -z "${ENS_DRY_RUN+x}" ] || { echo "STOP ENS_DRY_RUN is set in the login', 'true || { echo "STOP ENS_DRY_RUN is set in the login'),
    ("A4-slurm-vars", L, "SBATCH_*|SALLOC_*|SRUN_*|SLURM_JOB_ID|SLURM_JOBID) bad=", "SALLOC_*|SRUN_*) bad="),
    ("Q1-queued", L, '[ "$nq" = 0 ] || stop', 'true || stop'),
    ("Q2-cov2d", L, '[ -z "$cv" ] || stop', 'true || stop'),
    ("D1-wrapper-dirty", L, '[ -z "$st" ] && [ "$h" = "$M" ] || stop', 'true || stop'),
    ("D2-bound", L, '(cd "$W" && sha256sum -c "$PW/bound.sha256") || stop', 'true || stop'),
    # D3: the pre-fold code (d8b8705a) with its separate count line removed; the director's condition for the fold
    ("D3-fold-reverted", L,
     '[[ $TH =~ ^[0-9a-f]{64}$ ]] || stop "tables/SHA256SUMS does not name f0-members.json exactly once with a 64-hex sha"\n'
     '[ "$(sha256sum "$T" | cut -d\' \' -f1)" = "$TH" ] || stop "the table is not tables/SHA256SUMS\' line"',
     '[[ $TH =~ ^[0-9a-f]{64}$ ]] && [ "$(sha256sum "$T" | cut -d\' \' -f1)" = "$TH" ] || stop "the table is not '
     'tables/SHA256SUMS\' line"'),
    ("D4-once-gate-off", L, '|| stop "tables/SHA256SUMS does not name f0-members.json exactly once', '|| true #'),
    ("P1-pf-failed-row", L, 'd["postfetch"] == "PASS" and d["failed"] == 0, d', 'd["postfetch"] == "PASS", d'),
    ("P2-pf-rc", L, '"$last" && [ "$prc" = 0 ] \\', '"$last" \\'),
    ("P3-pf-zero-rows", L, 'assert type(d["n"]) is int and d["n"] >= 1, d', 'assert True'),
    ("B1-producer-fallback", L, 'v = pc["f0r4"]\n', 'v = pc["f0r4"] or next((x for x in pc.values() if x), None)\n'),
    ("B2-producer-dirty", L, '[ -z "$st" ] && [ "$h" = "$PRODUCER" ] || stop', 'true || stop'),
    ("B3-bankv-file", L, '[ -f "$W/$BV" ] && [ ! -L "$W/$BV" ] || stop', 'true || stop'),
    ("S1-census-digest", L, 'd.get("preflight") == "OK" and d.get("census_sha256") == sys.argv[2], d', 'd.get("preflight") == "OK", d'),
    ("S2-census-mode", L, '&& chmod 0444 "$PW/census.json" "$PW/census.sha256" ||', '||'),
    ("S3-one-pool-only", L, "for acct in m3246 m3246_g; do", "for acct in m3246_g; do"),
    ("S4-whole-balance", L, "<= b / 2 else 3)", "<= b else 3)"),
    ("S5-headroom", L, '[ "$head" -ge "$SMOKE_NEED_KIB" ] || stop', '[ "$head" -ge 0 ] || stop'),
    ("S6-job-copy", L, '= "$want" ] || stop "the job script copy is not the bound one"', '= "$want" ] || true'),
    ("S7-sbatch-gate", L, '|| stop "the $pool line fails f0_gates.py sbatch"', "|| true"),
    ("S8-name-gate", L, '[[ $n =~ $NAME_RE ]] && [ "$n" = "${J}s_$pool" ] || stop', 'true || stop'),
    ("R1-two-records", L, '[ "$n" = 1 ] || stop "job $1 has $n records, not one"', 'true'),
    ("R2-time-limit", L, '[[ $kv == *" TimeLimit=$SMOKE_TL "* ]] || stop', 'true || stop'),
    ("R3-qos", L, '[[ $kv == *" QOS=debug "* || $kv == *" QOS=gpu_debug "* ]] || stop', 'true || stop'),
    ("R4-account", L, '[[ $kv == *" JobName=$2 "* && $kv == *" Account=$3 "* ]]', '[[ $kv == *" JobName=$2 "* ]]'),
    ("R5-one-node", L, "[[ $kv =~ \\ NumNodes=1(-1)?\\  ]] || stop", "true || stop"),
    ("R6-array", L, '[[ $kv != *" ArrayJobId="* && $kv != *" ArrayTaskId="* ]] || stop', 'true || stop'),
    ("X1-exempt-own", L, '[[ ${x#*:} != eav139_* ]] || { echo "STOP EXEMPT may not', 'true || { echo "STOP EXEMPT may not'),
    ("X2-fence-off", L, '[ -z "$left" ] || stop "a job of ours', 'true || stop "a job of ours'),
    ("X3-fence-name", L, '[ "$name" = "$xn" ] || continue', 'true || continue'),
    # X4: an id_N entry exempts every task of id (the guard dropped, bases compared); the 1b1b9503 X4 kept the guard
    ("X4-fence-task-base", L, '[[ $xi != *_* ]] && [ "${id%%_*}" = "$xi" ]', '[ "${id%%_*}" = "${xi%%_*}" ]'),
    ("X5-exempt-regex", L, "[A-Za-z0-9_.-]+)*$'", "[A-Za-z0-9_.-]+)*,?$'"),
    ("N1-name-re", L, "NAME_RE='^eav139_f0s_(cpu|gpu)$'", "NAME_RE='^eav139_f0'"),
]


def bound_and_extras():
    sys.path.insert(0, LAUNCH)
    import fill_f0_launch_pins as fill
    text = open(os.path.join(LAUNCH, L)).read()
    rows = text[text.index(fill.BEGIN) + len(fill.BEGIN):text.index(fill.END)].splitlines()
    f0 = os.path.dirname(REL)
    return [r.split("  ", 1)[1] for r in rows] + [f"{f0}/gates/README.md"]


def copy_dir():
    base = os.path.realpath(tempfile.mkdtemp(prefix="f0lm-", dir=os.environ.get("TMPDIR")))
    d = os.path.join(base, REL)
    shutil.copytree(LAUNCH, d, ignore=shutil.ignore_patterns("__pycache__"))
    for f in bound_and_extras():
        os.makedirs(os.path.dirname(os.path.join(base, f)), exist_ok=True)
        shutil.copy2(os.path.join(REPO, f), os.path.join(base, f))
    fp = os.path.join("docs", "orchestration", "fleet-power")
    shutil.copytree(os.path.join(REPO, fp), os.path.join(base, fp), ignore=shutil.ignore_patterns("__pycache__"))
    os.mkdir(os.path.join(base, ".git"))
    return base, d


def run_tests(d):
    env = dict(os.environ)
    tmp = tempfile.mkdtemp(prefix="f0lt-", dir=os.environ.get("TMPDIR"))
    env["TMPDIR"] = tmp
    try:
        r = subprocess.run([sys.executable, "-B", os.path.join(d, "tests", "test_f0_launch.py")], cwd=d,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=env, timeout=900)
        return r.returncode, r.stdout.strip().splitlines()[-1:]
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main(argv):
    names = [m[0] for m in MUTANTS]
    only = set(argv[argv.index("--only") + 1].split(",")) if "--only" in argv else None
    if len(set(names)) != len(names) or (only is not None and not only <= set(names) and only != {"__baseline_only__"}):
        print("--only names unknown mutants, or two mutants share a name")
        return 2
    base, d = copy_dir()
    try:
        rc, tail = run_tests(d)
    finally:
        shutil.rmtree(base, ignore_errors=True)
    print(f"BASELINE rc={rc} {tail}", flush=True)
    if rc != 0:
        print("MUTANTS baseline failed; nothing run")
        return 2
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
            rc, tail = run_tests(d)
        finally:
            shutil.rmtree(base, ignore_errors=True)
        state = "KILLED" if rc != 0 else "SURVIVED"
        killed += rc != 0
        if rc == 0:
            surv.append(name)
        print(f"{name} {state} rc={rc} {tail}", flush=True)
    print(f"MUTANTS killed={killed}/{n} survivors={','.join(surv) or '-'}")
    return 0 if killed == n and n == len(MUTANTS if only is None else [m for m in MUTANTS if m[0] in only]) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
