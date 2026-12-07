#!/usr/bin/env python3
"""Mutants for eavail139_a9_hpss.sh: one exact replacement each in a temporary copy, run under
test_eavail139_a9_hpss.py; a baseline of the unmutated copy must pass first. Exit 0 only if every mutant is killed.
SAMPLE_VERIFY_OFF removes both the sample's sha check and its count check together: each alone backs up the other.
NO_RECURSION_DROPPED, NUMERIC_OWNER_DROPPED and FORMAT_DROPPED are killed by the recorded tar arguments: with a
list of regular files only, --no-recursion cannot change the archive (the director asked it be pinned anyway).
The per-entry lstat regular-file check after `find -type f` is not mutated alone: find -type f already lists only
regular files, so dropping it is an equivalent mutant (defence in depth, kept as the director asked)."""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC, TEST = "eavail139_a9_hpss.sh", "test_eavail139_a9_hpss.py"
M = [
    ("PROT_SHA_OFF", '[ "$s" = "$PROTECTED_SHA256" ] || bail', 'true || bail'),
    ("LEXICAL_OFF", 'while IFS= read -r q; do x=$(rel "$a" "$q"); [ -z "$x" ] || bail "root $a is $x protected $q"; done <<< "$PROT"',
     ':'),
    ("REALPATH_OFF", '[ "$rp" = "$a" ] || bail', 'true || bail'),
    ("SPECIAL_SCAN_OFF", 'spec=$(find $ROOTS ! -type f ! -type d ! -type l | head -5)', 'spec=""'),
    ("LINK_TARGET_CHECK_OFF", 'x=$(rel "$ta" "$q"); [ -z "$x" ] || bail "the link $l points at $ta', 'x=""; [ -z "$x" ] || bail "the link $l points at $ta'),
    ("LINK_TARGET_NOT_NORMALIZED", 'case "$t" in /*) ta=$(norm "$t");;', 'case "$t" in /*) ta=$t;;'),
    ("FIND_FOLLOWS_LINKS", 'find $ROOTS -type f | sort > "$O/htar_files.txt"', 'find -L $ROOTS -type f | sort > "$O/htar_files.txt"'),
    ("LINKS_NOT_RECORDED", "printf '%s' \"$LREC\" > \"$O/links.txt\"", ': > "$O/links.txt"'),
    ("LANE_EXISTS_OFF", '[ ! -e "$f" ] && [ ! -L "$f" ] || bail "$f exists"', 'true || bail "$f exists"'),
    ("WHITESPACE_OFF", "! grep -q '[[:space:]]' \"$O/htar_files.txt\" || bail", "true || bail"),
    ("QUOTA_OFF", '[ $(( used + need )) -le "$quota" ] || bail', 'true || bail'),
    ("QUOTA_PARSE_OFF", 'case "$used$quota" in *BAD*|"") bail', 'case "$used$quota" in NEVER) bail'),
    ("EXISTING_NAME_OFF", 'case "$g" in 0) bail "$H already holds an archive name";;', 'case "$g" in 0) echo "ignored";;'),
    ("PREPUT_REHASH_OFF", 'sha256sum --strict -c "$O/pinned.sha256" > "$O/scratch-before.log" 2>&1 || bail',
     'sha256sum --strict -c "$O/pinned.sha256" > "$O/scratch-before.log" 2>&1 || true'),
    ("TOOLCHECK_OFF", 'command -v "$t" > /dev/null || bail', 'true || bail'),
    ("PILOT_GATE_OFF", '[ "$pr" -eq 0 ] || bail "the hsi put/get pilot failed', 'true || bail "the hsi put/get pilot failed'),
    ("PILOT_NOT_REMOVED", 'hsi -q "rm $PILOT" >> "$O/pilot.log" 2>&1', ': >> "$O/pilot.log" 2>&1'),
    ("NO_RECURSION_DROPPED", 'TARFLAGS="--format=gnu --no-recursion --numeric-owner"', 'TARFLAGS="--format=gnu --numeric-owner"'),
    ("NUMERIC_OWNER_DROPPED", 'TARFLAGS="--format=gnu --no-recursion --numeric-owner"', 'TARFLAGS="--format=gnu --no-recursion"'),
    ("FORMAT_DROPPED", 'TARFLAGS="--format=gnu --no-recursion --numeric-owner"', 'TARFLAGS="--no-recursion --numeric-owner"'),
    ("PUT_RC_IGNORED", '[ "${ps1[0]}" -eq 0 ] && [ "${ps1[1]}" -eq 0 ] && [ "${ps1[2]}" -eq 0 ] && [ "$sw" -eq 0 ] && [ ${#LS} -eq 64 ] \\',
     'true \\'),
    ("STREAM_SHA_COMPARE_OFF", 'if [ "$(cat "$O/back.sha256")" = "$LS" ]; then', 'if true; then'),
    ("LIST_COMPARE_OFF", 'if [ -s "$O/tf-compare.txt" ]; then echo "STOP: (b)', 'if false; then echo "STOP: (b)'),
    ("SAMPLE_VERIFY_OFF", '( cd "$T" && sha256sum --strict -c "$O/sample.sha256" ) > "$O/retrieve.log" 2>&1 || bad=1',
     '( cd "$T" && sha256sum --strict -c "$O/sample.sha256" ) > "$O/retrieve.log" 2>&1; ne=0; ns=0'),
    ("RENAME_UNGATED", 'if [ "$bad" -eq 0 ]; then', 'if true; then'),
]


def main():
    src = (HERE / SRC).read_text()
    with tempfile.TemporaryDirectory(prefix="a9-mut-") as t:
        d = Path(t)
        shutil.copyfile(HERE / TEST, d / TEST)
        run = lambda: subprocess.run(["nice", "-n", "10", sys.executable, "-B", TEST], cwd=d,
                                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=900).returncode
        (d / SRC).write_text(src)
        if run() != 0:
            print("BASELINE FAILED"); return 2
        print("BASELINE ok")
        surv = []
        for name, old, new in M:
            if src.count(old) != 1:
                print(f"{name}: ANCHOR count {src.count(old)}"); return 2
            (d / SRC).write_text(src.replace(old, new))
            rc = run()
            print(f"{name}: {'KILLED' if rc else 'SURVIVED'}", flush=True)
            if rc == 0:
                surv.append(name)
    print(f"{len(M) - len(surv)}/{len(M)} killed" + (f"; survivors {surv}" if surv else ""))
    return 0 if not surv else 1


if __name__ == "__main__":
    sys.exit(main())
