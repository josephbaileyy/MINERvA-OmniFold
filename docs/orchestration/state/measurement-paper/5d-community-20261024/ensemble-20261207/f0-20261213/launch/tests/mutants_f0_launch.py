#!/usr/bin/env python3
"""Mutants of login_f0.sh, each run against tests/test_f0_launch.py in a mirror (never the live tree).

    python3 -I tests/mutants_f0_launch.py [--only NAME[,NAME...] | --only __baseline_only__ | --plant-no-git]

SKIPS (DIR-RULING-POWER-SKIP-20261214): every suite runs with -v and its skipped tests are counted BY REASON. The
live tree's suite runs first; the baseline is BAD (rc 2, nothing run) if it has any power-predicate skip, skips other
than the live tree's (reason by reason), or no unittest summary (an incomplete suite), and a mutant run that fails any
of those is a survivor (SKIPS-CHANGED), never a kill: a suite killed before it finished is not a kill. --plant-no-git builds the baseline mirror with no repository and must end BAD or
failed (rc 2); a pass there is rc 1.

The mirror is a temp base laid out like the checkout: this package at its repo-relative path, every file the login's
BOUND block names, the stand-in bank verdict the tests use, docs/orchestration/fleet-power/ WHOLE (the director's
baseline gate DIR-RULING-MIRROR-FLEETPOWER-20261214; the launcher's fill will load it), and an empty .git directory
(the pin filler refuses a base without one). After a login mutant the mirror launcher's SL_SHA is re-pinned to the
mutated bytes (repin), so the pin test cannot kill a mutant on its own. The baseline runs first; if it fails, nothing runs. An anchor that does
not occur exactly once prints ANCHOR-MISSING and counts as a SURVIVOR, never as killed. One line per mutant; the last
line is `MUTANTS killed=<k>/<n> survivors=<names>`. Exit 0 only if the baseline passes and every mutant is killed."""
import os
import re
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
    # read 4 finding 3 (B3's KILLED mutant): a recorded id the name lookup does not show is cancelled anyway
    ("C1-cancel-recorded-ids", L, '[ -n "${seen[$x]}" ] || { rc=1; echo "recorded id $x is not queued under this run\'s names: never cancelled"; }',
     '[ -n "${seen[$x]}" ] || { seen[$x]=1; all+=("$x"); }'),
    ("C2-cancel-no-names", L, 'if [[ $id =~ ^[0-9]+$ ]] && inlist "$nm" "${safe[@]}"; then\n',
     'if false; then\n'),
    # read 4 finding 4 (B4's KILLED mutants): no kill-after on sbatch; the ambiguous flag or the marker dropped
    ("C5-sbatch-no-kill-after", L, 'c=$(timeout -k "$TO_K" "$TO_SB" sbatch "${ARGV[@]}")', 'c=$(timeout "$TO_SB" sbatch "${ARGV[@]}")'),
    ("C3-unresolved-not-written", L, '  [ "$rc" -eq 0 ] || unresolved "$msg"\n', ''),
    ("C4-ambiguous-ignored", L, '  [ -z "$AMBIG" ] || rc=1 ', '  : '),
    ("C6-sbatch-fail-not-ambiguous", L, '|| { AMBIG=1; stop "sbatch $name failed or timed out', '|| { stop "sbatch $name failed or timed out'),
    ("A1-bankv-dotdot", L, ' && [[ $BANKV != *..* ]] \\', " \\"),
    ("A2-M-not-hex", L, '[[ $M =~ ^[0-9a-f]{40}$ ]] || {', "true || {"),
    ("A3-dry-run", L, '[ -z "${ENS_DRY_RUN+x}" ] || { echo "STOP ENS_DRY_RUN is set in the login', 'true || { echo "STOP ENS_DRY_RUN is set in the login'),
    ("A4-slurm-vars", L, "SBATCH_*|SALLOC_*|SRUN_*|SQUEUE_*|SACCT_*|SCANCEL_*|SCONTROL_*|SLURM_JOB_ID|SLURM_JOBID) bad=",
     "SALLOC_*|SRUN_*|SQUEUE_*|SACCT_*|SCANCEL_*|SCONTROL_*) bad="),
    ("A5-query-vars", L, "SRUN_*|SQUEUE_*|SACCT_*|SCANCEL_*|SCONTROL_*|SLURM_JOB_ID", "SRUN_*|SLURM_JOB_ID"),
    ("A6-date-unchecked", L, '[[ $TS =~ ^[0-9]{8}T[0-9]{6}Z$ ]] || { echo "STOP date gave', 'true || { echo "STOP date gave'),
    ("Q1-queued", L, '[ "$nq" = 0 ] || stop', 'true || stop'),
    ("Q2-cov2d", L, '[ -z "$cv" ] || stop', 'true || stop'),
    ("D1-wrapper-dirty", L, '[ -z "$st" ] && [ "$h" = "$M" ] || stop', 'true || stop'),
    ("D2-bound", L, '(cd "$W" && sha256sum -c "$PW/bound.sha256") || stop', 'true || stop'),
    # D3: the pre-fold shape (d8b8705a, its separate count line removed: the once gate folded into the table-line
    # check), on this head's hashing lines; the director's condition for the fold
    ("D3-fold-reverted", L,
     '[[ $TH =~ ^[0-9a-f]{64}$ ]] || stop "tables/SHA256SUMS does not name f0-members.json exactly once with a 64-hex sha"\n'
     'th=$(sha256sum < "$T") || stop "hash the table"\n[ "${th%% *}" = "$TH" ]',
     'th=$(sha256sum < "$T") || stop "hash the table"\n[[ $TH =~ ^[0-9a-f]{64}$ ]] && [ "${th%% *}" = "$TH" ]'),
    ("D4-once-gate-off", L, '|| stop "tables/SHA256SUMS does not name f0-members.json exactly once', '|| true #'),
    ("P1-pf-failed-row", L, 'd["postfetch"] == "PASS" and d["failed"] == 0, d', 'd["postfetch"] == "PASS", d'),
    ("P2-pf-rc", L, '"$last" && [ "$prc" = 0 ] \\', '"$last" \\'),
    ("P3-pf-zero-rows", L, 'assert type(d["n"]) is int and d["n"] == 222, d', 'assert True'),
    ("B1-producer-fallback", L, '    assert pc[c] is not None, f"group {c} has no producer commit',
     '    pc[c] = pc[c] or next((x for x in pc.values() if x), None); assert pc[c] is not None, f"group {c} has no producer commit'),
    ("B2-producer-dirty", L, '[ -z "$st" ] && [ "$h" = "$pc" ] || stop', 'true || stop'),
    ("B4-blob-mode-any", L, '  [[ $t =~ $re ]] && [ "${BASH_REMATCH[2]}" = "$2" ] || return 1', '  [ -n "$t" ] || return 1'),
    ("B3-bankv-not-blob", L, 'blob "$BV" "$PW/job/bank-verdict.txt" || stop', 'cp "$W/$BV" "$PW/job/bank-verdict.txt" || stop'),
    ("S1-census-digest", L, 'd.get("preflight") == "OK" and d.get("census_sha256") == sys.argv[2], d', 'd.get("preflight") == "OK", d'),
    ("S2-census-mode", L, '&& chmod 0444 "$PW/census.json" "$PW/census.sha256" ||', '||'),
    # DIR-RULING-F0-CPU-LEG-POOL-1217: the cpu (CPU-code) leg is on a GPU node, account m3246_g, the gpu QOS form
    ("S3-pool-account", L, 'case $POOL in cpu|gpu) ACCT=m3246_g; QRE=',
     'case $POOL in cpu) ACCT=m3246; QRE="^$QW(_[0-9]+)?\\$" ;; gpu) ACCT=m3246_g; QRE='),
    ("R7-cpu-leg-takes-cpu-qos", L, 'cpu|gpu) ACCT=m3246_g; QRE="^gpu_$QW\\$";',
     'cpu|gpu) ACCT=m3246_g; QRE="^gpu_$QW(_[0-9]+)?\\$";'),
    ("S4-whole-balance", L, "<= b / 2 else 3)", "<= b else 3)"),
    ("S5-headroom", L, '[ "$head" -ge "$NEED_KIB" ] || stop', '[ "$head" -ge 0 ] || stop'),
    ("S6-job-copy", L, '= "$want" ] || stop "the job script copy $js is not the bound one"', '= "$want" ] || true'),
    ("S7-sbatch-gate", L, '|| stop "line $k fails f0_gates.py sbatch"', "|| true"),
    ("S8-plan-script-position", L, 'assert a[i - 4:i] == ["-J", n, "-o", "{PW}/logs/%x_%j.out"]', 'assert True'),
    ("S9-mode-name", L, '  esac || stop "job $k\'s name [$name] is not this mode\'s"', '  esac || true'),
    ("R1-two-records", L, '[ "$n" = 1 ] || stop "job $1 has $n records, not one"', 'true'),
    ("R2-time-limit", L, '[ "${V[TimeLimit]}" = "$TLW" ] || stop', 'true || stop'),
    ("R3-qos", L, '[[ ${V[QOS]} =~ $QRE ]] || stop', 'true || stop'),
    ("R4-account", L, '[ "${V[JobName]}" = "$2" ] && [ "${V[Account]}" = "$3" ]', '[ "${V[JobName]}" = "$2" ]'),
    ("R5-one-node", L, '[[ ${V[NumNodes]} =~ ^1(-1)?$ ]] || stop', 'true || stop'),
    ("R8-field-twice-ok", L, '[ "$c" = 1 ] || stop "job $1\'s record has', '[ "$c" -ge 1 ] || stop "job $1\'s record has'),
    ("R6-array", L, '[[ $kv != *" ArrayJobId="* && $kv != *" ArrayTaskId="* ]] || stop', 'true || stop'),
    ("X1-exempt-own", L, '[[ ${x#*:} != eav139_* ]] || { echo "STOP EXEMPT may not', 'true || { echo "STOP EXEMPT may not'),
    ("X2-fence-off", L, '[ -z "$left" ] || stop "a job of ours', 'true || stop "a job of ours'),
    ("X3-fence-name", L, '[ "$name" = "$xn" ] || continue', 'true || continue'),
    # X4: an id_N entry exempts every task of id (the guard dropped, bases compared); the 1b1b9503 X4 kept the guard
    ("X4-fence-task-base", L, '[[ $xi != *_* ]] && [ "${id%%_*}" = "$xi" ]', '[ "${id%%_*}" = "${xi%%_*}" ]'),
    ("X5-exempt-regex", L, "[A-Za-z0-9_.-]+)*$'", "[A-Za-z0-9_.-]+)*,?$'"),
    ("L1-no-lock", L, 'mkdir -- "$P/eav139-f0-submit.lock" \\', 'true \\'),
    ("L2-lock-kept", L, '[ -z "$LOCKD" ] || rmdir -- "$LOCKD" 2>/dev/null', 'true'),
    ("F1-fence-once", L, 'fence "before sbatch"\n', ''),
    # F2: the read-1 finding: the name read as one word, the rest of the line dropped
    ("F2-name-cut", L, '    ids+=("$id"); names+=("$name")\n  done <<< "$sq"', '    ids+=("$id"); names+=("${name%% *}")\n  done <<< "$sq"'),
    # F5: the read-2 finding: trailing spaces lost (what `read` did to a last field with no end mark)
    ("F5-trailing-space", L, '    ids+=("$id"); names+=("$name")\n  done <<< "$sq"',
     '    name=${name%"${name##*[! ]}"}; ids+=("$id"); names+=("$name")\n  done <<< "$sq"'),
    # F7, F8: read 3 finding 9 (a leading space stripped; an unvalidated array suffix)
    ("F7-leading-space", L, '    ids+=("$id"); names+=("$name")\n  done <<< "$sq"',
     '    name=${name#"${name%%[! ]*}"}; ids+=("$id"); names+=("$name")\n  done <<< "$sq"'),
    ("F8-id-unvalidated", L, '    [[ $id =~ ^[0-9]+(_[0-9]+|_\\[[0-9]+(-[0-9]+)?(,[0-9]+(-[0-9]+)?)*(%[0-9]+)?\\])?$ && $st', '    [[ $st'),
    ("F9-array-loose", L, '_\\[[0-9]+(-[0-9]+)?(,[0-9]+(-[0-9]+)?)*(%[0-9]+)?\\])?$ && $st', '_\\[[0-9,%-]+\\])?$ && $st'),
    ("F6-end-mark", L, '[[ $row == *"|" ]] || stop "squeue printed a row', 'true || stop "squeue printed a row'),
    ("A7-date-status", L, 'TS=$(date -u +%Y%m%dT%H%M%SZ) && [[ $TS', 'TS=$(date -u +%Y%m%dT%H%M%SZ); [[ $TS'),
    ("F3-names-before-sbatch", L, '  printf \'%s\\n\' "${ARGV[*]}" >> "$PW/logs/sbatch-lines.txt"',
     '  NAMES+=("$n")\n  printf \'%s\\n\' "${ARGV[*]}" >> "$PW/logs/sbatch-lines.txt"'),
    ("F4-fill-unchecked", L, '> "$PW/job/$k.argv" || stop "fill line $k (the plan\'s assertion is above)"', '> "$PW/job/$k.argv" || true'),
    ("T1-postfetch-no-publish", L, '  publish "POSTFETCH PASS PW=$PW"\n  finish\n', '  DONE=1\n  echo "POSTFETCH PASS PW=$PW"\n  exit 0\n'),
    ("G1-fill-skips-missing-connect", "fill_f0_launch_pins.py", '    conn_old = raw(CONNECT)\n    pairs.append(',
     '    if not CONNECT.exists():\n        return 0\n    conn_old = raw(CONNECT)\n    pairs.append('),
    ("G2-fill-text-mode", "fill_f0_launch_pins.py", '    return p.read_bytes().decode("utf-8")', '    return p.read_text()'),
    ("N1-name-re", L, "NAME_RE='^eav139_f0(s_(cpu|gpu)|k_(cpu|gpu)|p_(cpu|gpu)_[0-9]{3})$'", "NAME_RE='^eav139_f0'"),
    # step 4 (submit, packsmoke)
    ("P1-producer-not-group", L, '[ "${ARGV[$((i + 3))]}" = "${PCOF[$pk]}" ] || stop', 'true || stop'),
    ("P3-params-not-committed", L, 'blob "$PF" "$PW/job/params.json" || stop', 'cp "$W/$PF" "$PW/job/params.json" || stop'),
    ("P4-params-sha-unchecked", L, 'assert hashlib.sha256(b).hexdigest() == sys.argv[2], "the params are not their sha256"', 'pass'),
    ("P5-submit-qos-debug", L, "             QW=regular ;;", "             QW=debug ;;"),
    ("P6-submit-need-smoke", L, '    need = int(unit) * (1 + len(jobs[0]["members"])) if mode != "submit" else meta["need_kib"]',
     '    need = int(unit) * (1 + len(jobs[0]["members"]))'),   # read 1 of 7aef9bc9 finding 12: the need alone
    # read 3 of c4d0a6d6 (findings 2, 3, 4, 5, 12, 13)
    ("V1-verdict-not-blob", L, 'blob "$sv" "$PW/job/smoke-verdict.json" || stop', 'cp "$W/$sv" "$PW/job/smoke-verdict.json" || stop'),
    ("U1-quota-nine-fields", L, 'if (NF == 9 && $5 ~ /^(-|[0-9A-Za-z]+)$/', 'if ($5 ~ /^(-|[0-9A-Za-z]+)$/'),
    ("U4-quota-hard-limit-free", L, ' && $QL =~ ^[0-9]{1,15}$ ]] || stop', ' ]] || stop'),
    ("U5-quota-file-fields-free", L, '[[ $QF =~ ^[0-9]{1,15}$ && $QFQ =~ ^[0-9]{1,15}$ && $QFL =~ ^[0-9]{1,15}$ ]] || stop', 'true || stop'),
    ("U6-quota-limits-unordered", L, '[ "$QL" -ge "$QQ" ] && [ "$QFL" -ge "$QFQ" ] || stop', 'true || stop'),
    ("U7-quota-grace-free", L, '&& $9 ~ /^(-|[0-9A-Za-z]+)$/) r =', ') r ='),
    ("U2-quota-two-rows", L, 'END {if (n == 1 && !bad)', 'END {if (n >= 1 && !bad)'),
    ("U3-packsmoke-need-two", L, 'need = int(unit) * (1 + len(jobs[0]["members"])) if', 'need = int(unit) * 2 if'),
    ("H1-no-release", L, 'timeout -k "$TO_K" "$TO_SB" scontrol release "$(IFS=,; echo "${IDS[*]}")" \\\n', 'true \\\n'),
    ("H2-not-held-ok", L, '  [ "${V[JobState]}" = PENDING ] && [[ ${V[Reason]} =~ ^(JobHeldUser|JobHeld)$ ]] || stop', '  true || stop'),
    ("H3-jobid-unchecked", L, '  [[ $sj =~ ^JobId=([0-9]+)\\  ]] && [ "${BASH_REMATCH[1]}" = "$1" ] && [ "${V[JobId]}" = "$1" ] || stop', '  true || stop'),
    # read 4 finding 1 (login side): the fetch blob of an ancestor of M
    ("V2-fetch-not-ancestor", L, 'git -C "$W" merge-base --is-ancestor "$FC" "$M" || stop', 'true || stop'),
    ("V3-fetch-not-blob", L, 'blob_at "$FC" "$FP" "$PW/job/smoke-fetch.out" || stop', 'cp "$W/$FP" "$PW/job/smoke-fetch.out" || stop'),
    # read 4 finding 2 (B2's KILLED mutants): the hold, the in-memory sha, the coverage
    ("N2-plan-hold-free", L, 'assert a[:3] == ["sbatch", "--parsable", "--hold"],', 'assert a[:1] == ["sbatch"],'),
    ("N3-plan-sha-unchecked", L, 'assert hashlib.sha256(b).hexdigest() == h, "the plan is not', 'assert True, "the plan is not'),
    ("N4-plan-coverage-free", L, 'assert sorted(m for j in jobs for m in j["members"]) == sorted(tm),', 'assert True,'),
    ("M1-argv-from-file", L, '  eval "ARGV=(${LINES[$x]})" || stop', '  mapfile -d \'\' -t ARGV < "$PW/job/${KS[$x]}.argv" || stop'),
    ("M2-umask", L, "umask 077  ", "umask 022  "),
    ("E1-second-submit-pw", L, '  [ -z "$prev" ] || stop "an earlier step-4 PW exists', '  true || stop "an earlier step-4 PW exists'),
    ("E2-second-submit-sacct", L, '  [ -z "$pj" ] || stop "sacct shows', '  true || stop "sacct shows'),
    # read 1 of 7aef9bc9 (findings 2, 7, 8, 9) and DIR-RULING-EAV139-LOG-POT-1218
    ("J1-jobs-tsv-row-not-position", L, '  [ "$k" = "$(printf \'%03d\' "${#KS[@]}")" ] || stop', '  true || stop'),
    ("R11-qos-gpu-prefix-optional", L, 'QRE="^gpu_$QW\\$";', 'QRE="^(gpu_)?$QW\\$";'),
    ("R12-features-any", L, "FRE='^gpu(&a100)?$' ;;", "FRE='.*' ;;"),
    ("R13-features-twice", L, '  [ "$c" = 1 ] && [[ $kv =~ \\ Features=', '  [ -n "$c" ] && [[ $kv =~ \\ Features='),
    ("G1-postfetch-any-n", L, 'assert type(d["n"]) is int and d["n"] == 222, d', 'assert type(d["n"]) is int and d["n"] >= 1, d'),
    ("O1-plan-asserts-optional", L, 'if not __debug__:   # the checks below are asserts', 'if False:   # the checks below are asserts'),
    ("LG1-no-log-line", L, '  echo "EAV139-LOG $c $TLS $name"\n', '  :\n'),
    ("LG2-lost-reply-not-logged", L, 'inlist "$id" "${JOBS[@]}" || echo "EAV139-LOG', 'inlist "$id" "${JOBS[@]}" || : "EAV139-LOG'),
]


def bound_and_extras():
    sys.path.insert(0, LAUNCH)
    import fill_f0_launch_pins as fill
    text = open(os.path.join(LAUNCH, L)).read()
    rows = text[text.index(fill.BEGIN) + len(fill.BEGIN):text.index(fill.END)].splitlines()
    f0 = os.path.dirname(REL)
    return [r.split("  ", 1)[1] for r in rows] + [f"{f0}/gates/README.md"]


def copy_dir(git=True):
    base = os.path.realpath(tempfile.mkdtemp(prefix="f0lm-", dir=os.environ.get("TMPDIR")))
    d = os.path.join(base, REL)
    shutil.copytree(LAUNCH, d, ignore=shutil.ignore_patterns("__pycache__"))
    for f in bound_and_extras():
        os.makedirs(os.path.dirname(os.path.join(base, f)), exist_ok=True)
        shutil.copy2(os.path.join(REPO, f), os.path.join(base, f))
    fp = os.path.join("docs", "orchestration", "fleet-power")
    shutil.copytree(os.path.join(REPO, fp), os.path.join(base, fp), ignore=shutil.ignore_patterns("__pycache__"))
    if git:                 # --plant-no-git leaves it out: the pin filler then refuses, and the baseline must fail
        os.mkdir(os.path.join(base, ".git"))
    return base, d


def repin(d):
    """The mirror launcher pins the MUTATED login (SL_SHA only, by its bytes), as fill_f0_launch_pins.py would: without
    it test_fill_check_is_clean fails on the stale pin and kills every login mutant whatever it changed (read 1 of
    917c2389). Nothing else in the launcher depends on the login's bytes."""
    import hashlib
    import re
    c = os.path.join(d, "connect_f0.sh")
    with open(os.path.join(d, L), "rb") as fh:
        h = hashlib.sha256(fh.read()).hexdigest()
    text, n = re.subn(r"^SL_SHA=[0-9a-f]{64}$", f"SL_SHA={h}", open(c).read(), flags=re.M)
    assert n == 1, "connect_f0.sh has no single SL_SHA line"
    with open(c, "w") as fh:
        fh.write(text)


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
    elif summary != sum(by.values()):   # unittest's own count is the check on this parse
        by[f"(unittest's summary says skipped={summary}, the -v lines name {sum(by.values())})"] = 1
    return by


def skip_gate(by, live):
    """'' if the skips pass the gate, else why: no power-predicate skip, a complete suite, and exactly the live tree's
    skips (reason by reason, not only the total)"""
    power = sum(n for r, n in by.items() if POWER in r)
    why = [r for r in by if r.startswith("(")]
    if power:
        why.append(f"{power} power-predicate skips")
    if by != live:
        why.append(f"skips {by} are not the live tree's {live}")
    return "; ".join(why)


def run_tests(d):
    env = dict(os.environ)
    tmp = tempfile.mkdtemp(prefix="f0lt-", dir=os.environ.get("TMPDIR"))
    env["TMPDIR"] = tmp
    try:
        r = subprocess.run([sys.executable, "-B", os.path.join(d, "tests", "test_f0_launch.py"), "-v"], cwd=d,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=env, timeout=900)
        return r.returncode, r.stdout.strip().splitlines()[-1:], skips_of(r.stdout)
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
    lrc, ltail, lby = run_tests(LAUNCH)           # the live tree's own run: its skips are the bar
    live = lby
    print(f"LIVE rc={lrc} {ltail} skips={sum(lby.values())} by reason {lby}", flush=True)
    if lrc != 0 or skip_gate(lby, live):
        print(f"MUTANTS the live tree's suite is not clean ({skip_gate(lby, live) or 'rc ' + str(lrc)}); nothing run")
        return 2
    base, d = copy_dir(git="--plant-no-git" not in argv)
    try:
        rc, tail, by = run_tests(d)
    finally:
        shutil.rmtree(base, ignore_errors=True)
    bad = skip_gate(by, live)
    print(f"BASELINE rc={rc} {tail} skips={sum(by.values())} by reason {by}" + (f" BAD: {bad}" if bad else ""), flush=True)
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
            if f == L:
                repin(d)
            rc, tail, by = run_tests(d)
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
        print(f"{name} {state} rc={rc} {tail}", flush=True)
    print(f"MUTANTS killed={killed}/{n} survivors={','.join(surv) or '-'}")
    return 0 if killed == n and n == len(MUTANTS if only is None else [m for m in MUTANTS if m[0] in only]) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
