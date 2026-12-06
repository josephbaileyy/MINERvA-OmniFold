#!/usr/bin/env python3
"""Mutation driver for cov2d_condb_guard.sh rev 8a.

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
FAM = "FAMILIES='rdx|geanttw|oofvc|ptmc|precharge|ibuchi|covfix|center2d|ibucovf|c2dnoise|eav139'"
REF = 'echo "GUARD REFUSED: a family job is queued or running, or a row is unclassifiable or malformed"; fin 3; }'


def drop_family(f):
    names = FAM[len("FAMILIES='"):-1].split("|")
    return "FAMILIES='" + "|".join(n for n in names if n != f) + "'"


MUTANTS = [(f"drop family {f}", FAM, drop_family(f)) for f in
           ("rdx", "geanttw", "oofvc", "ptmc", "precharge", "ibuchi", "covfix", "center2d", "ibucovf", "c2dnoise", "eav139")]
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
# Rev 3's pinned exemption, as a list of pairs since rev 4.
XC = 'xid[k] != "" && ($1 "") == (xid[k] "") && ($2 "") == (xname[k] "")'
NAMEOK = '    case " $EXEMPT_NAMES " in *" $nm "*) ;; *) return 1 ;; esac\n'
RE = "local re='^([0-9]+:[a-z0-9_]+( [0-9]+:[a-z0-9_]+)*)?$'"
MUTANTS += [
    ("exempt by name only (any JobID)", XC, '($2 "") == (xname[k] "")'),
    ("exempt by JobID only (any name)", XC, 'xid[k] != "" && ($1 "") == (xid[k] "")'),
    ("empty-JobID rows admitted", "$1 !~ /^[0-9]+([_+].*)?$/", "$1 !~ /^[0-9]*([_+].*)?$/"),
    ("numeric JobID compare", '($1 "") == (xid[k] "")', "$1 == xid[k]"),
    ("JobID prefix match", '($1 "") == (xid[k] "")', "index($1, xid[k]) == 1"),
    ("case-insensitive exempt name", '($2 "") == (xname[k] "")', "tolower($2) == tolower(xname[k])"),
    ("exempt name as prefix", '($2 "") == (xname[k] "")', "index($2, xname[k]) == 1"),
    ("exempt row also state-checked", 'print "exempt: " $0; next }', 'print "exempt: " $0 }'),
    ("exempt row not printed", 'hit[e]++; print "exempt: " $0; next', "hit[e]++; next"),
    ("exempt row not counted", "{ x++; hit[e]++;", "{ n--; x++; hit[e]++;"),
    ("exempt count line dropped", 'print "exempt rows: " x + 0\n', "\n"),
    ("several rows per pair allowed",
     '        for (k = 1; k <= np; k++) if (hit[k] > 1) { print "more than one row for exempt pair " xid[k] ":" xname[k]; bad = 1 }\n', ""),
    ("one exempt row in all (not per pair)", "if (hit[k] > 1)", "if (x > 1)"),
    ("only the first pair matched", "for (k = 1; k <= np; k++) if (xid[k]", "for (k = 1; k <= 1; k++) if (xid[k]"),
    ("only the last pair matched", "for (k = 1; k <= np; k++) if (xid[k]", "for (k = np; k <= np; k++) if (xid[k]"),
    ("match flag not reset per row", "    e = 0\n", ""),
    ("pair split on _", 'split(P[k], q, ":")', 'split(P[k], q, "_")'),
    ("pairs not passed", ' -v pairs="$EXEMPT_PAIRS"', ' -v pairs=""'),
    ("pairs passed as names", ' -v pairs="$EXEMPT_PAIRS"', ' -v pairs="$EXEMPT_NAMES"'),
    ("drop pin validation", "pins_ok || {", "true || {"),
    ("unanchored list regex", RE, "local re='([0-9]+:[a-z0-9_]+( [0-9]+:[a-z0-9_]+)*)?'"),
    ("names lose digits (rev 7 class)", RE, "local re='^([0-9]+:[a-z_]+( [0-9]+:[a-z_]+)*)?$'"),
    ("ids not digits-only", RE, "local re='^([^: ]+:[a-z0-9_]+( [^: ]+:[a-z0-9_]+)*)?$'"),
    ("several spaces allowed", RE, "local re='^([0-9]+:[a-z0-9_]+( +[0-9]+:[a-z0-9_]+)*)?$'"),
    ("regex result ignored", "  [[ $EXEMPT_PAIRS =~ $re ]] || return 1\n", "  [[ $EXEMPT_PAIRS =~ $re ]]\n"),
    ("closed-set check dropped", NAMEOK, ""),
    ("closed-set check by substring", '*" $nm "*) ;; *) return 1', '*"$nm"*) ;; *) return 1'),
    ("repeated id allowed", '    case $ids in *" $id "*) return 1 ;; esac\n', ""),
    ("repeated name allowed", '    case $nms in *" $nm "*) return 1 ;; esac\n', ""),
    ("malformed pins exit 0", "exemption pins malformed: '$EXEMPT_PAIRS'\"; fin 3; }",
     "exemption pins malformed: '$EXEMPT_PAIRS'\"; fin 0; }"),
    ('closed set widened', "EXEMPT_NAMES='ibucovf_manifest ptmc_reps ibucovf_gpurepro ibucovf_gpu_smoke eav139_b3p eav139_u1a ibucovf_gpu_bulk_1 ibucovf_gpu_bulk_2 ibucovf_gpu_bulk_3 ibucovf_gpu_bulk_4'", "EXEMPT_NAMES='ibucovf_manifest ptmc_reps ibucovf_gpurepro ibucovf_gpu_smoke eav139_b3p eav139_u1a ibucovf_gpu_bulk_1 ibucovf_gpu_bulk_2 ibucovf_gpu_bulk_3 ibucovf_gpu_bulk_4 ibucovf_gpu_bulk_5'"),
    ('closed set narrowed', "EXEMPT_NAMES='ibucovf_manifest ptmc_reps ibucovf_gpurepro ibucovf_gpu_smoke eav139_b3p eav139_u1a ibucovf_gpu_bulk_1 ibucovf_gpu_bulk_2 ibucovf_gpu_bulk_3 ibucovf_gpu_bulk_4'", "EXEMPT_NAMES='ibucovf_manifest'"),
    ('closed set loses eav139_u1a', "EXEMPT_NAMES='ibucovf_manifest ptmc_reps ibucovf_gpurepro ibucovf_gpu_smoke eav139_b3p eav139_u1a ibucovf_gpu_bulk_1 ibucovf_gpu_bulk_2 ibucovf_gpu_bulk_3 ibucovf_gpu_bulk_4'", "EXEMPT_NAMES='ibucovf_manifest ptmc_reps ibucovf_gpurepro ibucovf_gpu_smoke eav139_b3p ibucovf_gpu_bulk_1 ibucovf_gpu_bulk_2 ibucovf_gpu_bulk_3 ibucovf_gpu_bulk_4'"),
    ('closed set loses eav139_b3p', "EXEMPT_NAMES='ibucovf_manifest ptmc_reps ibucovf_gpurepro ibucovf_gpu_smoke eav139_b3p eav139_u1a ibucovf_gpu_bulk_1 ibucovf_gpu_bulk_2 ibucovf_gpu_bulk_3 ibucovf_gpu_bulk_4'", "EXEMPT_NAMES='ibucovf_manifest ptmc_reps ibucovf_gpurepro ibucovf_gpu_smoke eav139_u1a ibucovf_gpu_bulk_1 ibucovf_gpu_bulk_2 ibucovf_gpu_bulk_3 ibucovf_gpu_bulk_4'"),
    ('closed set loses ibucovf_gpu_bulk_1', "EXEMPT_NAMES='ibucovf_manifest ptmc_reps ibucovf_gpurepro ibucovf_gpu_smoke eav139_b3p eav139_u1a ibucovf_gpu_bulk_1 ibucovf_gpu_bulk_2 ibucovf_gpu_bulk_3 ibucovf_gpu_bulk_4'", "EXEMPT_NAMES='ibucovf_manifest ptmc_reps ibucovf_gpurepro ibucovf_gpu_smoke eav139_b3p eav139_u1a ibucovf_gpu_bulk_2 ibucovf_gpu_bulk_3 ibucovf_gpu_bulk_4'"),
    ('closed set loses ibucovf_gpu_bulk_2', "EXEMPT_NAMES='ibucovf_manifest ptmc_reps ibucovf_gpurepro ibucovf_gpu_smoke eav139_b3p eav139_u1a ibucovf_gpu_bulk_1 ibucovf_gpu_bulk_2 ibucovf_gpu_bulk_3 ibucovf_gpu_bulk_4'", "EXEMPT_NAMES='ibucovf_manifest ptmc_reps ibucovf_gpurepro ibucovf_gpu_smoke eav139_b3p eav139_u1a ibucovf_gpu_bulk_1 ibucovf_gpu_bulk_3 ibucovf_gpu_bulk_4'"),
    ('closed set loses ibucovf_gpu_bulk_3', "EXEMPT_NAMES='ibucovf_manifest ptmc_reps ibucovf_gpurepro ibucovf_gpu_smoke eav139_b3p eav139_u1a ibucovf_gpu_bulk_1 ibucovf_gpu_bulk_2 ibucovf_gpu_bulk_3 ibucovf_gpu_bulk_4'", "EXEMPT_NAMES='ibucovf_manifest ptmc_reps ibucovf_gpurepro ibucovf_gpu_smoke eav139_b3p eav139_u1a ibucovf_gpu_bulk_1 ibucovf_gpu_bulk_2 ibucovf_gpu_bulk_4'"),
    ('closed set loses ibucovf_gpu_bulk_4', "EXEMPT_NAMES='ibucovf_manifest ptmc_reps ibucovf_gpurepro ibucovf_gpu_smoke eav139_b3p eav139_u1a ibucovf_gpu_bulk_1 ibucovf_gpu_bulk_2 ibucovf_gpu_bulk_3 ibucovf_gpu_bulk_4'", "EXEMPT_NAMES='ibucovf_manifest ptmc_reps ibucovf_gpurepro ibucovf_gpu_smoke eav139_b3p eav139_u1a ibucovf_gpu_bulk_1 ibucovf_gpu_bulk_2 ibucovf_gpu_bulk_3'"),
    ('committed pair 1 id changed', "EXEMPT_PAIRS='62744020:ibucovf_gpu_bulk_1 62744027:ibucovf_gpu_bulk_2 62744035:ibucovf_gpu_bulk_3 62744044:ibucovf_gpu_bulk_4'", "EXEMPT_PAIRS='62744021:ibucovf_gpu_bulk_1 62744027:ibucovf_gpu_bulk_2 62744035:ibucovf_gpu_bulk_3 62744044:ibucovf_gpu_bulk_4'"),
    ('committed list emptied', "EXEMPT_PAIRS='62744020:ibucovf_gpu_bulk_1 62744027:ibucovf_gpu_bulk_2 62744035:ibucovf_gpu_bulk_3 62744044:ibucovf_gpu_bulk_4'", "EXEMPT_PAIRS=''"),
    ('committed list loses pair 4', "EXEMPT_PAIRS='62744020:ibucovf_gpu_bulk_1 62744027:ibucovf_gpu_bulk_2 62744035:ibucovf_gpu_bulk_3 62744044:ibucovf_gpu_bulk_4'", "EXEMPT_PAIRS='62744020:ibucovf_gpu_bulk_1 62744027:ibucovf_gpu_bulk_2 62744035:ibucovf_gpu_bulk_3'"),
    ('committed list loses pair 1', "EXEMPT_PAIRS='62744020:ibucovf_gpu_bulk_1 62744027:ibucovf_gpu_bulk_2 62744035:ibucovf_gpu_bulk_3 62744044:ibucovf_gpu_bulk_4'", "EXEMPT_PAIRS='62744027:ibucovf_gpu_bulk_2 62744035:ibucovf_gpu_bulk_3 62744044:ibucovf_gpu_bulk_4'"),
    ('committed pair 1 set to the test id', "EXEMPT_PAIRS='62744020:ibucovf_gpu_bulk_1 62744027:ibucovf_gpu_bulk_2 62744035:ibucovf_gpu_bulk_3 62744044:ibucovf_gpu_bulk_4'", "EXEMPT_PAIRS='99999:ibucovf_gpu_bulk_1 62744027:ibucovf_gpu_bulk_2 62744035:ibucovf_gpu_bulk_3 62744044:ibucovf_gpu_bulk_4'"),
    ('committed pairs 1 and 2 swap names', "EXEMPT_PAIRS='62744020:ibucovf_gpu_bulk_1 62744027:ibucovf_gpu_bulk_2 62744035:ibucovf_gpu_bulk_3 62744044:ibucovf_gpu_bulk_4'", "EXEMPT_PAIRS='62744020:ibucovf_gpu_bulk_2 62744027:ibucovf_gpu_bulk_1 62744035:ibucovf_gpu_bulk_3 62744044:ibucovf_gpu_bulk_4'"),
    ('committed list keeps the spent U-A pair', "EXEMPT_PAIRS='62744020:ibucovf_gpu_bulk_1 62744027:ibucovf_gpu_bulk_2 62744035:ibucovf_gpu_bulk_3 62744044:ibucovf_gpu_bulk_4'", "EXEMPT_PAIRS='62744020:ibucovf_gpu_bulk_1 62744027:ibucovf_gpu_bulk_2 62744035:ibucovf_gpu_bulk_3 62744044:ibucovf_gpu_bulk_4 62732369:eav139_u1a'"),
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
