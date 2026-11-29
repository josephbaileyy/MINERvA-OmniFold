#!/usr/bin/env python3
"""Mutation driver for cov2d_condb_guard.sh rev 2.

Each mutant is one exact-string replacement in a temporary copy of the guard (the old string must occur exactly once).
The stub test runs against the copy (GUARD=<copy>); a mutant is KILLED iff the test exits non-zero. The committed
guard is never modified. Prints one line per mutant and a total; exits 0 iff every mutant is killed.
Usage: python3 mutate_cov2d_condb_guard.py
"""
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
GUARD = os.path.join(HERE, "cov2d_condb_guard.sh")
TEST = os.path.join(HERE, "test_cov2d_condb_guard.sh")
FAM = "FAMILIES='rdx|geanttw|oofvc|ptmc|precharge|ibuchi|covfix|center2d|ibucovf'"
REF = 'echo "GUARD REFUSED: a family job is queued or running, or a row is unclassifiable or malformed"; fin 3; }'


def drop_family(f):
    names = FAM[len("FAMILIES='"):-1].split("|")
    return "FAMILIES='" + "|".join(n for n in names if n != f) + "'"


MUTANTS = [(f"drop family {f}", FAM, drop_family(f)) for f in
           ("rdx", "geanttw", "oofvc", "ptmc", "precharge", "ibuchi", "covfix", "center2d", "ibucovf")]
MUTANTS += [
    ("family needs trailing _", "-v fam=\"^(${FAMILIES})\"", "-v fam=\"^(${FAMILIES})_\""),
    ("unanchored family", "-v fam=\"^(${FAMILIES})\"", "-v fam=\"(${FAMILIES})\""),
    ("case-sensitive match", "tolower($2) ~ fam", "$2 ~ fam"),
    ("match State not JobName", "tolower($2) ~ fam", "tolower($3) ~ fam"),
    ("drop NF check", "NF != 3 || $1", "$1"),
    ("drop jobid check", " || $1 !~ /^[0-9]+([_+].*)?$/", ""),
    ("loose jobid", "$1 !~ /^[0-9]+([_+].*)?$/", "$1 !~ /./"),
    ("drop stderr merge", "-o JobID,JobName,State 2>&1) ||", "-o JobID,JobName,State) ||"),
    ("add COMPLETING terminal", "PREEMPTED TIMEOUT\"", "PREEMPTED TIMEOUT COMPLETING\""),
    ("add RUNNING terminal", "PREEMPTED TIMEOUT\"", "PREEMPTED TIMEOUT RUNNING\""),
    ("add PENDING terminal", "PREEMPTED TIMEOUT\"", "PREEMPTED TIMEOUT PENDING\""),
    ("drop TIMEOUT terminal", "PREEMPTED TIMEOUT\"", "PREEMPTED\""),
    ("state not first word", "if (!(w[1] in term))", "if (!($3 in term))"),
    ("blank line not skipped", "  /^$/ { next }\n", ""),
    ("ignore sacct rc", "-o JobID,JobName,State 2>&1) || {", "-o JobID,JobName,State 2>&1); false && {"),
    ("ignore awk rc", '[ "$rc" -eq 0 ] ||', "true ||"),
    ("refusal exits 0", REF, REF.replace("fin 3", "fin 0")),
    ("ignore date rc", "+%FT%T) || {", "+%FT%T); false && {"),
    ("no date regex", "[[ $start =~", "[[ x =~ x ]] || [[ $start =~"),
    ("ignore id rc", "user=$(id -un) || {", "user=$(id -un); false && {"),
    ("no empty user check", '[ -n "$user" ] ||', "true ||"),
    ("1 day window", "'14 days ago'", "'1 days ago'"),
    ("60 day window", "'14 days ago'", "'60 days ago'"),
    ("15 day window", "'14 days ago'", "'15 days ago'"),
    ("no -E", '-S "$start" -E now', '-S "$start"'),
    ("no -u", '-u "$user" -S', "-S"),
    ("no self delete", 'then rm -f -- "$SELF"; else', "then :; else"),
    ("drop -ef check", 'if [ "$SELF" -ef "$0" ]; then', "if true; then"),
    ("drop /dev/shm prefix check", "      /dev/shm/*) if", "      /dev/shm/*|*) if"),
    ("drop .. rule", '      */../*|*/..) echo "self-copy not removed: $SELF" ;;\n', ""),
    ("delete any $1", '      *) echo "self-copy not removed: $SELF" ;;', '      *) rm -f -- "$SELF" ;;'),
    ("not-removed message dropped", '      *) echo "self-copy not removed: $SELF" ;;', "      *) : ;;"),
    ("cleanup changes exit code", '  exit "$1"\n}', "  exit 0\n}"),
]


def main():
    src = open(GUARD).read()
    killed = 0
    bad = []
    with tempfile.TemporaryDirectory() as td:
        for name, old, new in MUTANTS:
            if src.count(old) != 1:
                print(f"ERROR {name}: old string occurs {src.count(old)} times")
                bad.append(name)
                continue
            m = os.path.join(td, "cov2d_condb_guard.sh")
            with open(m, "w") as fh:
                fh.write(src.replace(old, new))
            r = subprocess.run(["bash", TEST], env={**os.environ, "GUARD": m},
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL)
            if r.returncode != 0:
                killed += 1
                print(f"KILLED {name}")
            else:
                print(f"SURVIVED {name}")
                bad.append(name)
    print(f"total {len(MUTANTS)} killed {killed}")
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
