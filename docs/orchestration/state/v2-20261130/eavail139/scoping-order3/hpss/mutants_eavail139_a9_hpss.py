#!/usr/bin/env python3
"""Mutants for eavail139_a9_hpss.sh: one exact replacement each in a temporary copy, run under
test_eavail139_a9_hpss.py; a baseline of the unmutated copy must pass first. Exit 0 only if every mutant is killed.
SAMPLE_VERIFY_OFF removes both the sample's sha check and its count check together: each alone backs up the other.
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
    ("HTAR_DEREFERENCES", 'htar -Hcrc -Hverify=1 -cvf "$TARP"', 'htar -h -Hcrc -Hverify=1 -cvf "$TARP"'),
    ("LINKS_NOT_RECORDED", 'printf \'%s\' "$LREC" > "$O/links.txt"', ': > "$O/links.txt"'),
    ("LANE_EXISTS_OFF", '[ ! -e "$f" ] && [ ! -L "$f" ] || bail "$f exists"', 'true || bail "$f exists"'),
    ("WHITESPACE_OFF", "! grep -q '[[:space:]]' \"$O/htar_files.txt\" || bail", "true || bail"),
    ("QUOTA_OFF", '[ $(( used + need )) -le "$quota" ] || bail', 'true || bail'),
    ("QUOTA_PARSE_OFF", 'case "$used$quota" in *BAD*|"") bail', 'case "$used$quota" in NEVER) bail'),
    ("EXISTING_NAME_OFF", 'case "$g" in 0) bail "$H already holds an archive name";;', 'case "$g" in 0) echo "ignored";;'),
    ("PREHTAR_REHASH_OFF", 'sha256sum --strict -c "$O/pinned.sha256" > "$O/scratch-before.log" 2>&1 || bail',
     'sha256sum --strict -c "$O/pinned.sha256" > "$O/scratch-before.log" 2>&1 || true'),
    ("HTAR_RC_OFF", '[ "$r" -eq 0 ] && grep -q \'HTAR SUCCESSFUL\' "$O/htar.log" || {', 'true || {'),
    ("TF_COMPARE_OFF", 'if [ "$tr" -ne 0 ] || [ -s "$O/htar-tf-compare.txt" ]; then', 'if false; then'),
    ("SAMPLE_VERIFY_OFF", '( cd "$T" && sha256sum --strict -c "$O/sample.sha256" ) > "$O/retrieve.log" 2>&1 || bad=1',
     '( cd "$T" && sha256sum --strict -c "$O/sample.sha256" ) > "$O/retrieve.log" 2>&1; ne=0; ns=0'),
    ("RENAME_UNGATED", 'if [ "$bad" -eq 0 ]; then', 'if true; then'),
    ("OLD_HTAR_PARSER", '''awk '$1 == "HTAR:" && $2 ~ /^[-dl][-rwxsStT]{9}$/ { print $NF }' "$@"; }''',
     '''awk '$1 ~ /^HTAR:/ { next } { print $NF }' "$@"; }'''),
    ("TOOLCHECK_OFF", 'command -v "$t" > /dev/null || bail', 'true || bail'),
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
