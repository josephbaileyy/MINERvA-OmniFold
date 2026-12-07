#!/usr/bin/env python3
"""Mutation driver for cov2d_stage5_hpss.sh and connect_stage5_hpss.sh (adapted from purge audit B's
mutants_cov2d_protected_hpss.py): one exact-string replacement per mutant in a temporary copy (the old string must occur
exactly once in its file); the test runs against it (SRC=<copy> for the script, LSRC=<copy> for the launcher); KILLED
iff the test exits non-zero. A baseline run of the unmutated files must PASS first. Never the live tree.
Usage: nice -n 10 python3 -I -B mutants_cov2d_stage5_hpss.py   (exit 0 = baseline PASS, every MUTANT killed, every
declared survivor still applies)"""
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
FILES = {"S": ("SRC", "cov2d_stage5_hpss.sh"), "L": ("LSRC", "connect_stage5_hpss.sh")}
TEST = os.path.join(HERE, "test_cov2d_stage5_hpss.py")
DN = " < /dev/null"
MUTANTS = [
    # from B, carried over
    ("S", "FILE opened without O_NOATIME", "fd = os.open(path, os.O_RDONLY | NA | os.O_NOFOLLOW)", "fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)"),
    ("S", "FILE opened following links", "fd = os.open(path, os.O_RDONLY | NA | os.O_NOFOLLOW)", "fd = os.open(path, os.O_RDONLY | NA)"),
    ("S", "atime not compared", "if ident(st1) != ident(st0) or st1.st_atime_ns != st0.st_atime_ns:", "if ident(st1) != ident(st0):"),
    ("S", "realpath check dropped", '  [ "$rp" = "$f" ] || bail', '  true || bail'),
    ("S", "protected list sha not checked", '[ "$s" = "$PROTECTED_SHA256" ] || bail', 'true || bail'),
    ("S", "existing lane accepted", 'for x in "$LANE" "$LANE.partial"; do [ ! -e "$x" ] && [ ! -L "$x" ] || bail "$x exists"; done\n', ""),
    ("S", "staged step failure ignored", "|| bail \"the staged copy step refused (see hpss.log); no HPSS write\"", "|| true"),
    ("S", "tar made from the FILES' tree", 'cd "$LANE/stage" || bail "cd stage"', 'cd "$P" || bail "cd stage"'),
    ("S", "local tar listing not compared", '|| bail "the local tar does not list exactly the staged files"', '|| true'),
    ("S", "quota not enforced", '[ $(( used + need )) -le "$quota" ] || bail', 'true || bail'),
    ("S", "existing archive name accepted", '0) bail "$H already holds an archive name";;', '0) echo "ignored";;'),
    ("S", "hsi put failure ignored", '[ "$r" -eq 0 ] || { echo "STOP: hsi put rc $r (any part name $TARP is left)"; fin 1; }', 'true'),
    ("S", "hashverify ignored", '[ "$hc" -eq 0 ] && [ "$hv" -eq 0 ] || bad=1', 'true'),
    ("S", "retrieved tar cmp ignored", '|| { echo "STOP: the retrieved tar differs"; bad=1; }', '|| true'),
    ("S", "final FILES check ignored", '"$PY" -I -B -S - "$O/originals.json" > "$O/originals-after.txt" <<\'PYEOF\' || bad=1',
     '"$PY" -I -B -S - "$O/originals.json" > "$O/originals-after.txt" <<\'PYEOF\' || true'),
    ("S", "rename failure ignored", '    echo "FAILED: the rename or its listing; see hsi-mv.log"; bad=1', '    echo "FAILED: the rename or its listing; see hsi-mv.log"'),
    ("S", "renamed despite a failed check", 'if [ "$bad" -eq 0 ]; then\n  if hsi -q "mv $TARP $TAR"', 'if true; then\n  if hsi -q "mv $TARP $TAR"'),
    # new in this variant: the pins and the stage/protected gates
    ("S", "pin not compared", "    if (n, h.hexdigest()) != (int(pin_size), pin_sha):\n", "    if False:\n"),
    ("S", "pin size not compared", "    if (n, h.hexdigest()) != (int(pin_size), pin_sha):\n", "    if h.hexdigest() != pin_sha:\n"),
    ("S", "pin sha not compared", "    if (n, h.hexdigest()) != (int(pin_size), pin_sha):\n", "    if n != int(pin_size):\n"),
    ("S", "protected check dropped", '  [ "$hit" = 0 ] || bail', '  true || bail'),
    ("S", "protected check: only equality", '[ "${f#"$q"/}" != "$f" ] && hit=1; done <<< "$PROT"', 'done <<< "$PROT"'),
    ("S", "under-stage check dropped", '  case "$f" in "$S"/*) ;; *) bail "$f is not under $S";; esac\n', ""),
    ("S", "direct-child check dropped", '  case "${f#"$S"/}" in */*|"") bail "$f is not a direct child of $S";; esac\n', ""),
    ("S", "PINS count not checked", '[ "$(printf \'%s\\n\' "$PINS" | wc -l)" -eq "$N_PINS" ] || bail', 'true || bail'),
    ("S", "PINS field count not checked", '[ "$(printf \'%s\\n\' "$PINS" | awk \'{ print NF }\' | sort -u)" = 4 ] || bail', 'true || bail'),
    ("S", "duplicate FILE accepted", '[ "$(printf \'%s\\n\' "$FILES" | sort -u | wc -l)" -eq "$N_PINS" ] || bail', 'true || bail'),
    ("S", "PINS size/sha format not checked", '[ -z "$(printf \'%s\\n\' "$PINS" | awk \'$2 !~ /^[0-9]+$/ || length($3) != 64 || $3 ~ /[^0-9a-f]/\')" ] || bail', 'true || bail'),
    ("S", "PINS sha: uppercase accepted", '|| $3 ~ /[^0-9a-f]/', '|| $3 ~ /[^0-9a-fA-F]/'),
    ("S", "PINS sha: length not checked", '|| length($3) != 64 ', ''),
    ("S", "non-regular FILE accepted", "    if not stat.S_ISREG(st0.st_mode):\n", "    if False:\n"),
    ("S", "protected list count not checked", '[ "$(printf \'%s\\n\' "$PROT" | wc -l)" -eq 36 ] || bail', 'true || bail'),
    ("S", "unreadable quota line accepted", 'case "$used$quota" in *BAD*|"") bail', 'case "$used$quota" in NEVER) bail'),
    ("S", "hashcreate rc ignored", '[ "$hc" -eq 0 ] && [ "$hv" -eq 0 ] || bad=1', '[ "$hv" -eq 0 ] || bad=1'),
    ("S", "hsi get rc ignored", '[ "$gr" -eq 0 ] || bad=1', 'true'),
    ("S", "TOTAL not checked", '| awk \'{ t += $2 } END { printf "%.0f\\n", t }\')" = "$TOTAL" ] || bail', '| awk \'{ t += $2 } END { printf "%.0f\\n", t }\')" = "$TOTAL" ] || true'),
    # stdin: every remote tool reads /dev/null (the script itself is bash's stdin)
    ("S", "stdin: quota before", 'hpssquota' + DN + ' > "$O/quota-before.txt"', 'hpssquota > "$O/quota-before.txt"'),
    ("S", "stdin: hsi mkdir", 'hsi -q "mkdir -p $H"' + DN, 'hsi -q "mkdir -p $H"'),
    ("S", "stdin: hsi ls before", 'hsi -q "ls -l $H"' + DN, 'hsi -q "ls -l $H"'),
    ("S", "stdin: hsi put", 'hsi -q "put $LANE/$R.tar : $TARP"' + DN, 'hsi -q "put $LANE/$R.tar : $TARP"'),
    ("S", "stdin: hashcreate", 'hsi -q "hashcreate $TARP"' + DN, 'hsi -q "hashcreate $TARP"'),
    ("S", "stdin: hashverify", 'hsi -q "hashverify $TARP"' + DN, 'hsi -q "hashverify $TARP"'),
    ("S", "stdin: hsi get", 'hsi -q "get $T/$R.tar : $TARP"' + DN, 'hsi -q "get $T/$R.tar : $TARP"'),
    ("S", "stdin: hsi mv", 'hsi -q "mv $TARP $TAR"' + DN, 'hsi -q "mv $TARP $TAR"'),
    ("S", "stdin: hsi ls after", 'hsi -q "ls -l $TAR"' + DN, 'hsi -q "ls -l $TAR"'),
    ("S", "stdin: quota after", 'hpssquota' + DN + ' > "$O/quota-after.txt"', 'hpssquota > "$O/quota-after.txt"'),
    # the launcher
    ("L", "launcher: GO sha not compared", '[ "${l%% *}" = "$GOSHA" ] || {', 'true || {'),
    ("L", "launcher: script pin not compared", '[ "${s%% *}" = "$SCRIPT_SHA" ] || {', 'true || {'),
    ("L", "launcher: AC not required", "*) echo \"REFUSED: not on AC power\"; exit 3 ;;", "*) : ;;"),
    ("L", "launcher: window token not required", '[ -f "$LOCK" ] && /usr/bin/grep -qx "token=$TOKEN" "$LOCK" || {', 'true || {'),
    ("L", "launcher: cert margin 1 s", '[ "$left" -ge 3600 ]', '[ "$left" -ge 1 ]'),
    ("L", "launcher: check-only connects", '[ "$FLAG" = --check-only ] && { echo "check-only: no connect made"; exit 0; }', ':'),
    ("L", "launcher: GO sha format not checked", '[[ "$GOSHA" =~ ^[0-9a-f]{64}$ ]] || {', 'true || {'),
    ("L", "launcher: token format not checked", '[[ "$TOKEN" =~ ^ACK-COV2D-[A-Z0-9-]+$ ]] || {', 'true || {'),
    ("L", "launcher: cert parse not checked", '[[ "$end" =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}$ ]] || {', 'true || {'),
    ("L", "launcher: no remote timeout", "RCMD='exec timeout -k 10 2400 nice -n 19 bash -s'", "RCMD='exec nice -n 19 bash -s'"),
]
# Declared expected survivors (not counted as failures): no harness can force them, or they remove one of two
# deliberately redundant checks. Each reason is printed in mutants-stage5.txt.
EXPECTED = [
    ("S", "fstat not compared (a race between lstat and open)", "        if ident(os.fstat(fd)) != ident(st0):\n", "        if False:\n"),
    ("S", "short read accepted (redundant: the pin compare checks the bytes read against the pinned size)", "    if n != st0.st_size:\n", "    if False:\n"),
    ("S", "staged copies checked against the run's own digests, not the pins (redundant: the staging step already "
          "compared every FILE's bytes with its pin, and the staged copy is written from those bytes)",
     'sha256sum --strict -c "$O/pins.sha256" > "$O/staged-check.log"', 'sha256sum --strict -c "$O/staged.sha256" > "$O/staged-check.log"'),
    ("S", "extracted-member sha ignored (redundant: the retrieved tar is cmp'ed byte for byte with the local tar first)",
     '( cd "$T/x" && sha256sum --strict -c "$O/pins.sha256" ) > "$O/retrieve.log" 2>&1 || bad=1',
     '( cd "$T/x" && sha256sum --strict -c "$O/pins.sha256" ) > "$O/retrieve.log" 2>&1 || true'),
    ("S", "extracted members checked against the run's own digests (redundant with the cmp and the staging pin compare)",
     '( cd "$T/x" && sha256sum --strict -c "$O/pins.sha256" ) > "$O/retrieve.log"', '( cd "$T/x" && sha256sum --strict -c "$O/staged.sha256" ) > "$O/retrieve.log"'),
    ("S", "extracted count ignored (redundant with the cmp and the member sha)",
     '[ "$ne" -eq "$nf" ] && [ "$nall" -eq "$nf" ] || bad=1', 'true'),
]


def run(kind, text, td):
    env_name, base = FILES[kind]
    m = os.path.join(td, kind, base)
    os.makedirs(os.path.dirname(m), exist_ok=True)
    with open(m, "w") as fh:
        fh.write(text)
    r = subprocess.run([sys.executable, "-I", "-B", TEST], env={**os.environ, env_name: m}, capture_output=True, text=True)
    return r.returncode != 0


def main():
    srcs = {k: open(os.path.join(HERE, b)).read() for k, (_, b) in FILES.items()}
    base = subprocess.run([sys.executable, "-I", "-B", TEST], capture_output=True, text=True)
    print("baseline: rc %d :: %s" % (base.returncode, (base.stderr.strip().splitlines() or ["(none)"])[-1]), flush=True)
    if base.returncode != 0:
        print("BASELINE FAILED"); print(base.stderr[-3000:]); return 2
    killed, bad, still = 0, [], 0
    with tempfile.TemporaryDirectory() as td:
        for kind, name, old, new in MUTANTS:
            if srcs[kind].count(old) != 1:
                print(f"ERROR {name}: old string occurs {srcs[kind].count(old)} times", flush=True); bad.append(name); continue
            if run(kind, srcs[kind].replace(old, new), td):
                killed += 1; print("KILLED", name, flush=True)
            else:
                print("SURVIVED", name, flush=True); bad.append(name)
        for kind, name, old, new in EXPECTED:
            if srcs[kind].count(old) != 1:
                print(f"ERROR {name}: old string occurs {srcs[kind].count(old)} times", flush=True); bad.append(name); continue
            k = run(kind, srcs[kind].replace(old, new), td)
            still += not k
            print("EXPECTED-%s %s" % ("KILLED" if k else "SURVIVOR", name), flush=True)
    print(f"total {len(MUTANTS)} killed {killed}; declared expected survivors {len(EXPECTED)} ({still} survived)")
    print("MUTANTS OK" if not bad else "MUTANTS NOT OK: " + "; ".join(bad))
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
