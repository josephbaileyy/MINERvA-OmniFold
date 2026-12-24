#!/usr/bin/env python3
"""Mutants of connect_f0.sh and fetch_f0.sh, each run against tests/test_f0_connect.py in a mirror (never the live tree).

    python3 -I tests/mutants_f0_connect.py [--only NAME[,NAME...] | --only __baseline_only__ | --plant-no-git]

SKIPS (DIR-RULING-POWER-SKIP-20261214): every suite runs with -v and its skipped tests are counted BY REASON. The
live tree's suite runs first; the baseline is BAD (rc 2, nothing run) if it has any power-predicate skip, skips other
than the live tree's (reason by reason), or no unittest summary (an incomplete suite), and a mutant run that fails any
of those is a survivor (SKIPS-CHANGED), never a kill: a suite killed before it finished is not a kill. --plant-no-git builds the baseline mirror with no repository and must end BAD or
failed (rc 2); a pass there is rc 1.

The mirror is a temp base laid out like the checkout: this package at its repo-relative path, every file the login's
BOUND block names, docs/orchestration/fleet-power/ WHOLE, and a REAL git repository whose HEAD commits
docs/orchestration/fleet-hosts.txt as this checkout's HEAD has it. fleet_test_support reads that blob to decide whether
the launcher's power predicate can pass here. Without it the launcher tests would SKIP, so a skipped test fails the
baseline and every mutant run.
A fetch_f0.sh mutant is followed by fill_f0_launch_pins.py in the mirror, so connect_f0.sh pins the mutated fetch and
only behaviour can kill it. A connect_f0.sh mutant is not re-filled: render_power.apply would rewrite a rendered block,
and no mutant here touches one. The baseline runs first; if it fails, nothing runs. An anchor that does not occur
exactly once prints ANCHOR-MISSING and counts as a SURVIVOR. One line per mutant; the last line is
`MUTANTS killed=<k>/<n> survivors=<names>`. Exit 0 only if the baseline passes and every mutant is killed."""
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
C, F = "connect_f0.sh", "fetch_f0.sh"
HOSTS = "docs/orchestration/fleet-hosts.txt"
GIT_ENV = {"PATH": "/usr/bin:/bin", "HOME": "/nonexistent", "GIT_CONFIG_NOSYSTEM": "1"}

MUTANTS = [
    ("K1-gosha", C, '[ "${l%% *}" = "$GOSHA" ] || {', 'true || {'),
    ("K2-token-re", C, '[[ "$TOKEN" =~ ^ACK-COV2D-[A-Z0-9-]+$ ]] ||', 'true ||'),
    # DIR-RULING-EAV139-LOG-POT-1218: the submission log
    ("LG1-log-not-required", C, '  [[ "$LOG" == /* ]] && [ -f "$LOG" ] && [ ! -L "$LOG" ] && [ -w "$LOG" ] \\', '  true \\'),
    ("LG2-log-only-on-success", C, '; src=$?\n', ' || exit $?; src=0\n'),
    ("LG3-malformed-ok", C, '  [ "$bad" = 0 ] || {', '  true || {'),
    ("LG4-logged-twice", C, '"$LOG" && continue', '"$LOG" && false'),
    ("LG5-step-rc-lost", C, '[ "$src" -eq 0 ] || exit "$src"', 'true || exit "$src"'),
    ("LG6-not-logged", C, '  printf \'%s %s %s\\n\' "$id" "$s" "$nm" >> "$LOG" \\', '  true \\'),
    ("K3-lock", C, '[ -f "$LOCK" ] && /usr/bin/grep -qx "token=$TOKEN" "$LOCK" || { echo "REFUSED: no held', 'true || { echo "REFUSED: no held'),
    ("K4-snapcheck", C, '[ "${s%% *}" = "$3" ] || {', 'true || {'),
    ("K5-cert-margin", C, '[ "$left" -ge $(( WALL + 900 )) ]', '[ "$left" -ge 0 ]'),
    ("K6-dry-run", C, '[ -z "${ENS_DRY_RUN+x}" ] || {', 'true || {'),
    ("K7-blind-sha", C, '[ "${s%% *}" = "$want" ] || {', 'true || {'),
    ("K8-blind-scan", C, '[ "$rc" -eq 1 ] || { echo "REFUSED: blinding: $rel', 'true || { echo "REFUSED: blinding: $rel'),
    ("K9-blind-rows", C, 'index($2, "/ensemble-20261207/f0-20261213/")', 'index($2, "/ensemble-20261207/f0-20261213/gates/")'),
    ("K10-postfetch-exempt", C, '[ -z "${EAV139_EXEMPT_JOBS+x}" ] || { echo "REFUSED: EAV139_EXEMPT_JOBS is set: postfetch',
     'true || { echo "REFUSED: EAV139_EXEMPT_JOBS is set: postfetch'),
    ("K11-fetch-exempt", C, '[ -z "${EAV139_EXEMPT_JOBS+x}" ] || { echo "REFUSED: EAV139_EXEMPT_JOBS is set: fetch',
     'true || { echo "REFUSED: EAV139_EXEMPT_JOBS is set: fetch'),
    ("K12-exempt-re", C, '[[ "$EXEMPT" =~ $XRE ]] ||', 'true ||'),
    ("K13-exempt-own", C, '[[ "${x#*:}" != eav139_* ]] ||', 'true ||'),
    ("K14-exempt-commas", C, 'EXA=${EXEMPT// /,}', 'EXA=$EXEMPT'),
    ("K15-bankv-dotdot", C, ' && [[ "$BANKV" != *..* ]] \\', ' \\'),
    ("K16-postfetch-M", C, 'WALL=1800\n          [[ "$M" =~ ^[0-9a-f]{40}$ ]] ||', 'WALL=1800\n          true ||'),
    ("K17-fetch-pw-re", C, '[[ "$PWN" =~ ^eav139-f0-(smoke|packsmoke|submit)-', '[[ "$PWN" =~ ^eav139-f0-[a-z]+-'),
    ("K18-pool-free", C, '[[ "$ARG5" =~ ^(cpu|gpu)$ ]] || {', 'true || {'),
    ("K19-params-free", C, '[[ "$ARG5" =~ ^docs/orchestration/state/[A-Za-z0-9_./+-]+:[0-9a-f]{64}$ ]] && [[ "$ARG5" != *..* ]] \\',
     'true \\'),
    ("K20-arg5-dropped", C, 'bash -s $M $MODE $BANKV $EXA $ARG5"', 'bash -s $M $MODE $BANKV $EXA"'),
    ("K18-postfetch-wall", C, 'exec timeout -k 150 1500 nice', 'exec timeout -k 150 15000 nice'),
    ("K19-ssh-config", C, '"$SSH" -F /dev/null -T', '"$SSH" -T'),
    ("K20-ssh-rc", C, '  return "$rc"\n}', '  return 0\n}'),
    ("K21-postfetch-empty-exempt", C, '"${EAV139_EXEMPT_JOBS+x}" ] || { echo "REFUSED: EAV139_EXEMPT_JOBS is set: postfetch',
     '"${EAV139_EXEMPT_JOBS-}" ] || { echo "REFUSED: EAV139_EXEMPT_JOBS is set: postfetch'),
    ("K22-blind-path", C, 'rd=$(cd "$ROOT/${rel%/*}" && pwd -P) && [ "$rd" = "$ROOT/${rel%/*}" ] && [ -f "$ROOT/$rel" ] && [ ! -L "$ROOT/$rel" ] \\',
     'true \\'),
    ("K23-tape-quote", C, "TAPE_RE=$'(^|[/\"\\'[:space:]=])[.]tape([/\"\\'[:space:]]|$)'",
     "TAPE_RE='(^|[/\"[:space:]=])[.]tape([/\"[:space:]]|$)'"),
    ("K24-src-link", C, '[ -f "$1" ] && [ ! -L "$1" ] || { echo "REFUSED: $1 is not a regular file"', 'true || { echo "REFUSED: $1 is not a regular file"'),
    ("F1-npz", F, '  case "$rel" in *.[nN][pP][zZ]*) return 1 ;; esac\n', ''),
    ("F14-pw-replaced", F, '  [ -d "$PW" ] && [ ! -L "$PW" ] && [ "$(stat -c %d:%i "$PW")" = "$PWID" ] || return 1', '  true'),
    ("K25-step-record", C, '|| { echo "STEP RECORD FAILED: could not write $x-rc.txt', '|| true || { echo "STEP RECORD FAILED: could not write $x-rc.txt'),
    # F7: the read-1 finding (both guards off): a path is walked as the parts before its first newline
    # F7-newline-walk (walk's newline refusal removed) is dropped as EQUIVALENT (read-4 run at d0ed0b84): since read 4
    # every path walk is given is built from validated words (the NRE names, digit ids, members [A-Za-z0-9_.-]+, the
    # pool, fixed names), so none can hold a newline; the MANIFEST loop refuses newline names itself. The check stays.
    ("F8-logs-dir-link", F, 'if [ -d "$PW/logs" ] && [ ! -L "$PW/logs" ]; then', 'if [ -d "$PW/logs" ]; then'),
    # read 4 finding 6: member artifacts from the bound SubmitLines only (a glob back in), the rows filtered, the
    # script at its position
    ("F9-log-glob", F, '  for m in "${BMEMS[@]}"; do logs+=("$PW/logs/member-${m%%:*}-${m#*:}.log"); done', '  logs+=("$PW"/logs/member-*.log)'),
    ("F10-member-glob", F, '"$PW"/census.json "$PW"/census.sha256 "$PW"/job/jobs.tsv; do', '"$PW"/census.json "$PW"/census.sha256 "$PW"/job/jobs.tsv "$PW"/rerun-*-*.json; do'),
    ("F20-status-glob", F, '  for m in "${BMEMS[@]}"; do logs+=("$PW/status/member-${m%%:*}-${m#*:}.rc"); done', '  logs+=("$PW"/status/member-*.rc)'),
    ("F21-sacct-rows-unfiltered", F, ' && " ${BIDS[*]} " == *" $base "* ]]; then echo "$row"', ' || true ]]; then echo "$row"'),
    ("F22-script-anywhere", F, '  [[ $sl == *" -J $name -o $PW/logs/%x_%j.out $PW/job/sbatch_f0_"* ]] || return 1\n  read -r -a w <<< "${sl#*" -J $name -o $PW/logs/%x_%j.out $PW/job/sbatch_f0_"}"',
     '  [[ $sl == *" $PW/job/sbatch_f0_"* ]] || return 1\n  read -r -a w <<< "${sl#*" $PW/job/sbatch_f0_"}"'),
    ("F23-member-pool-free", F, '    member.sh) [ "${#w[@]}" = 6 ] && [ "${w[5]}" = "$pool" ] || return 1', '    member.sh) [ "${#w[@]}" -ge 6 ] || return 1'),
    ("F24-script-pw-free", F, '  [ "${w[1]}" = "$PW" ] && [[', '  [['),
    # read 4 finding 7: the ledger's byte count
    ("F25-ledger-bytes-unchecked", F, '  if [ -z "$js" ] || [ "$jb" != "$js" ]; then', '  if false; then'),
    ("F11-show-same", F, '  if ! same "$1" 4 5; then', '  if false; then'),
    ("F12-manifest-same", F, '      elif ! same "$PW/$rel" 4; then', '      elif false; then'),
    ("F13-pair-name-unchecked", F, '        [ "${rest%%|*}" = "$name" ] && mems=', '        mems='),
    ("F17-pair-pw-unchecked", F, ' && mems=$(bindline "$name" "${rest#*|}") && ok=1', ' && ok=1'),
    ("F18-pair-two-rows-ok", F, '      if [ "$hit" = 1 ] && [ "$ok" = 1 ]; then', '      if [ "$ok" = 1 ]; then'),
    ("F19-ledger-descriptors-unchecked", F, 'elif ! same "$J" 6 7; then', 'elif false; then'),
    ("F14-jobline-form-free", F, 'if [[ $id =~ ^[0-9]+$ && $name =~ $NRE ]]; then', 'if [[ $id =~ ^[0-9]+$ ]]; then'),
    ("F15-bad-line-still-asks", F, '  if [ -n "$bad" ] || [ -z "$jh" ]; then fail', '  if false; then fail'),
    ("F16-jobids-not-plain", F, 'elif ! plain "$J"; then', 'elif false; then'),
    ("F2-symlink", F, '[ ! -L "$cur" ] || return 1; done', 'true; done'),
    ("F3-hardlink", F, '[ -f "$cur" ] && [ "$(stat -c %h "$cur")" = 1 ]', '[ -f "$cur" ]'),
    ("F4-pw-re", F, '[[ $2 =~ ^eav139-f0-(smoke|packsmoke|submit)-', '[[ $2 =~ ^eav139-f0-([a-z]+)-'),
    ("F5-sacct-ids", F, '  sa=$(sacct -j "$(IFS=,; echo "${BIDS[*]}")" -P', '  sa=$(sacct -j "${BIDS[0]}" -P'),
    ("F6-no-pw-dir", F, '[ -d "$PW" ] && [ ! -L "$PW" ] || {', 'true || {'),
    # D02 (B): the bound members' run records (DIR-RULING-F0-D02-SCOPE-1219)
    ('F7-rr-linked-outdir-listed', F, '  if [ ! -d "$od" ] || [ -L "$od" ]; then echo "== SKIPPED ${od#$PW/}', '  if [ ! -d "$od" ]; then echo "== SKIPPED ${od#$PW/}'),
    ('F8-rr-plain-unchecked', F, '    if ! plain "$f"; then echo "== SKIPPED ${f#$PW/}', '    if false; then echo "== SKIPPED ${f#$PW/}'),
    ('F9-rr-64k-read', F, '  if [ "$n" -ge 65536 ]; then echo "== SKIPPED', '  if [ "$n" -gt 65536 ]; then echo "== SKIPPED'),
    ('F10-rr-read-cap-short', F, '  b=$(set -o pipefail; head -c 65536 <&5 | base64 -w0)', '  b=$(set -o pipefail; head -c 65535 <&5 | base64 -w0)'),
    ('F11-rr-bytes-uncounted', F, '  RRN=$((RRN + 1)); RRB=$((RRB + n))', '  RRN=$((RRN + 1))'),
    ('F12-rr-json-not-read', F, '  for f in "$od"/RUN-* ${uok:+"$ud"/RUN-*}; do', '  for f in "$od"/RUN-*; do'),
    ('F13-rr-absent-outdir-skipped', F, '  { [ -e "$od" ] || [ -L "$od" ]; } || continue', '  true || continue'),
    # rev 2 (read 1, findings 11-14): each fix reverted
    ('F26-rr-union-checked-after-glob', F, '(not a plain directory; nothing under it listed)"; uok=\n', '(not a plain directory; nothing under it listed)"\n'),
    ('F27-rr-count-queued', F, 'for f in "${RRS[@]}"; do showrr "$f"; done\n', 'for f in "${RRS[@]}"; do showrr "$f"; done; RRN=${#RRS[@]}\n'),
    ('F28-rr-name-grammar-off', F, '    if [[ ! $b =~ $rx ]]; then', '    if false; then'),
    ('F29-rr-summary-before-records', F, 'for f in "${RRS[@]}"; do showrr "$f"; done\necho "== RUN RECORDS v2 ', 'echo "== RUN RECORDS v2 '),
    ('F30-manifest-tab-name-listed', F, "    case \"$rel\" in *$'\\t'*) echo \"FETCH-ERROR a file name holds a tab (not read)\"; lrc=3; continue ;; esac", '    true'),
    # the delta read of 2189f870 (findings 12-13): each fix reverted
    ('F31-rr-read-status-base64s', F, '  b=$(set -o pipefail; head -c 65536 <&5 | base64 -w0)', '  b=$(head -c 65536 <&5 | base64 -w0)'),
    ('F32-rr-emission-unchecked', F, '  { echo "== FILE ${1#$PW/} sha256=$h bytes=$n" && (set -o pipefail; printf %s "$b" | base64 -d) && echo; } \\\n    || { fail "print $1 (the section may be partial; not counted)"; return 1; }', '  echo "== FILE ${1#$PW/} sha256=$h bytes=$n"; printf %s "$b" | base64 -d; echo'),
    ('F33-rr-odd-name-silent', F, '      if [[ $b =~ ^RUN-[A-Za-z0-9_.-]+$ ]]; then echo "== SKIPPED ${f#$PW/} (a RUN- name not of the run-record form; not read here, listed in the MANIFEST)"', '      if [[ $b =~ ^RUN-[A-Za-z0-9_.-]+$ ]]; then :'),
]


GATE = os.path.join(os.path.dirname(os.path.relpath(LAUNCH, REPO)), "gates", "f0_preverdict.py")


def bound_files():
    sys.path.insert(0, LAUNCH)
    import fill_f0_launch_pins as fill
    text = open(os.path.join(LAUNCH, "login_f0.sh")).read()
    rows = text[text.index(fill.BEGIN) + len(fill.BEGIN):text.index(fill.END)].splitlines()
    return [r.split("  ", 1)[1] for r in rows]


def copy_dir(git=True):
    base = os.path.realpath(tempfile.mkdtemp(prefix="f0cm-", dir=os.environ.get("TMPDIR")))
    d = os.path.join(base, REL)
    shutil.copytree(LAUNCH, d, ignore=shutil.ignore_patterns("__pycache__"))
    for f in bound_files() + [GATE]:   # GATE: test_f0_connect imports its RUNREC (the line fetch_f0.sh prints)
        os.makedirs(os.path.dirname(os.path.join(base, f)), exist_ok=True)
        shutil.copy2(os.path.join(REPO, f), os.path.join(base, f))
    fp = os.path.join("docs", "orchestration", "fleet-power")
    shutil.copytree(os.path.join(REPO, fp), os.path.join(base, fp), ignore=shutil.ignore_patterns("__pycache__"))
    if not git:             # --plant-no-git: the mirror fs4 found (no repository); its baseline must be BAD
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
    tmp = tempfile.mkdtemp(prefix="f0ct-", dir=os.environ.get("TMPDIR"))
    env["TMPDIR"] = tmp
    try:
        r = subprocess.run([sys.executable, "-B", os.path.join(d, "tests", "test_f0_connect.py"), "-v"], cwd=d,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=env, timeout=900)
        tail = r.stdout.strip().splitlines()[-1:]
        by = skips_of(r.stdout)
        if by:      # kept from the first draft: any skip fails the run (the gate below also names them)
            return 99, tail + ["(a test SKIPPED: the mirror cannot run the launcher here)"], by
        return r.returncode, tail, by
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
            if f == F:
                fr = subprocess.run([sys.executable, "-I", "-B", os.path.join(d, "fill_f0_launch_pins.py")],
                                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
                if fr.returncode != 0:
                    print(f"{name} REFILL-FAILED {fr.stdout.strip()[-200:]}", flush=True)
                    surv.append(name)
                    continue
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
