#!/usr/bin/env python3
"""Mutants of connect_f0.sh and fetch_f0.sh, each run against tests/test_f0_connect.py in a mirror (never the live tree).

    python3 -I tests/mutants_f0_connect.py [--only NAME[,NAME...]]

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
    ("K3-lock", C, '[ -f "$LOCK" ] && /usr/bin/grep -qx "token=$TOKEN" "$LOCK" || { echo "REFUSED: no held', 'true || { echo "REFUSED: no held'),
    ("K4-snapcheck", C, '[ "${s%% *}" = "$3" ] || {', 'true || {'),
    ("K5-cert-margin", C, '[ "$left" -ge $(( WALL + 900 )) ]', '[ "$left" -ge 0 ]'),
    ("K6-dry-run", C, '[ -z "${ENS_DRY_RUN+x}" ] || {', 'true || {'),
    ("K7-blind-sha", C, '[ "${s%% *}" = "$want" ] || {', 'true || {'),
    ("K8-blind-scan", C, '[ "$rc" -eq 1 ] || { echo "REFUSED: blinding: $rel', 'true || { echo "REFUSED: blinding: $rel'),
    ("K9-blind-rows", C, 'index($2, "/ensemble-20261207/f0-20261213/")', 'index($2, "/ensemble-20261207/f0-20261213/gates/")'),
    ("K10-postfetch-exempt", C, '[ -z "${EAV139_EXEMPT_JOBS-}" ] || { echo "REFUSED: EAV139_EXEMPT_JOBS is set: postfetch',
     'true || { echo "REFUSED: EAV139_EXEMPT_JOBS is set: postfetch'),
    ("K11-fetch-exempt", C, '[ -z "${EAV139_EXEMPT_JOBS-}" ] || { echo "REFUSED: EAV139_EXEMPT_JOBS is set: fetch',
     'true || { echo "REFUSED: EAV139_EXEMPT_JOBS is set: fetch'),
    ("K12-exempt-re", C, '[[ "$EXEMPT" =~ $XRE ]] ||', 'true ||'),
    ("K13-exempt-own", C, '[[ "${x#*:}" != eav139_* ]] ||', 'true ||'),
    ("K14-exempt-commas", C, 'EXA=${EXEMPT// /,}', 'EXA=$EXEMPT'),
    ("K15-bankv-dotdot", C, ' && [[ "$BANKV" != *..* ]] \\', ' \\'),
    ("K16-postfetch-M", C, 'WALL=1800\n          [[ "$M" =~ ^[0-9a-f]{40}$ ]] ||', 'WALL=1800\n          true ||'),
    ("K17-fetch-pw-re", C, '[[ "$PWN" =~ ^eav139-f0-smoke-', '[[ "$PWN" =~ ^eav139-f0-[a-z]+-'),
    ("K18-postfetch-wall", C, 'exec timeout -k 150 1500 nice', 'exec timeout -k 150 15000 nice'),
    ("K19-ssh-config", C, '"$SSH" -F /dev/null -T', '"$SSH" -T'),
    ("K20-ssh-rc", C, '  return "$rc"\n}', '  return 0\n}'),
    ("F1-npz", F, '  case "$rel" in *.npz) return 1 ;; esac\n', ''),
    ("F2-symlink", F, '[ ! -L "$cur" ] || return 1; done', 'true; done'),
    ("F3-hardlink", F, '[ -f "$cur" ] && [ "$(stat -c %h "$cur")" = 1 ]', '[ -f "$cur" ]'),
    ("F4-pw-re", F, '[[ $2 =~ ^eav139-f0-smoke-', '[[ $2 =~ ^eav139-f0-[a-z]+-'),
    ("F5-sacct-ids", F, 'ids=${ids:+$ids,}$id', 'ids=$id'),
    ("F6-no-pw-dir", F, '[ -d "$PW" ] && [ ! -L "$PW" ] || {', 'true || {'),
]


def bound_files():
    sys.path.insert(0, LAUNCH)
    import fill_f0_launch_pins as fill
    text = open(os.path.join(LAUNCH, "login_f0.sh")).read()
    rows = text[text.index(fill.BEGIN) + len(fill.BEGIN):text.index(fill.END)].splitlines()
    return [r.split("  ", 1)[1] for r in rows]


def copy_dir():
    base = os.path.realpath(tempfile.mkdtemp(prefix="f0cm-", dir=os.environ.get("TMPDIR")))
    d = os.path.join(base, REL)
    shutil.copytree(LAUNCH, d, ignore=shutil.ignore_patterns("__pycache__"))
    for f in bound_files():
        os.makedirs(os.path.dirname(os.path.join(base, f)), exist_ok=True)
        shutil.copy2(os.path.join(REPO, f), os.path.join(base, f))
    fp = os.path.join("docs", "orchestration", "fleet-power")
    shutil.copytree(os.path.join(REPO, fp), os.path.join(base, fp), ignore=shutil.ignore_patterns("__pycache__"))
    blob = subprocess.run(["git", "-C", REPO, "show", f"HEAD:{HOSTS}"], check=True, stdout=subprocess.PIPE,
                          env=GIT_ENV).stdout
    with open(os.path.join(base, HOSTS), "wb") as fh:
        fh.write(blob)
    g = ["git", "-c", "user.name=mutant-mirror", "-c", "user.email=mutant-mirror@invalid", "-C", base]
    subprocess.run(g + ["init", "-q"], check=True, env=GIT_ENV)
    subprocess.run(g + ["add", "-f", HOSTS], check=True, env=GIT_ENV)
    subprocess.run(g + ["commit", "-q", "-m", "fleet-hosts.txt"], check=True, env=GIT_ENV)
    return base, d


def run_tests(d):
    env = dict(os.environ)
    tmp = tempfile.mkdtemp(prefix="f0ct-", dir=os.environ.get("TMPDIR"))
    env["TMPDIR"] = tmp
    try:
        r = subprocess.run([sys.executable, "-B", os.path.join(d, "tests", "test_f0_connect.py")], cwd=d,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=env, timeout=900)
        tail = r.stdout.strip().splitlines()[-1:]
        if "skipped" in r.stdout.rsplit("\n----------", 1)[-1]:
            return 99, tail + ["(a test SKIPPED: the mirror cannot run the launcher here)"]
        return r.returncode, tail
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
            if f == F:
                fr = subprocess.run([sys.executable, "-I", "-B", os.path.join(d, "fill_f0_launch_pins.py")],
                                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
                if fr.returncode != 0:
                    print(f"{name} REFILL-FAILED {fr.stdout.strip()[-200:]}", flush=True)
                    surv.append(name)
                    continue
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
