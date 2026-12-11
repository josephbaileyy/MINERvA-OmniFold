#!/usr/bin/env python3
"""Mutation driver for cov2d_condb_guard.sh rev 11.1 (rev 11 + the -j registry query).

Each mutant is one exact-string replacement in a temporary copy of the guard (the old string must occur exactly once).
The stub test runs against the copy (GUARD=<copy>); a mutant is KILLED iff the test exits non-zero AND its last line
is "SOME FAILED" (it reached its summary with a FAIL); any other non-zero exit is an ERROR (r2, after the codex-school
read: a crash is not a kill). The staged guard is never modified. Prints one line per mutant and a total; exits 0 iff
every mutant is killed. MUT_GUARD may name the guard to mutate (default: guard-main.sh beside this file).
Usage: python3 mutate_cov2d_condb_guard.py
"""
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
GUARD = os.environ.get("MUT_GUARD") or os.path.join(HERE, "guard-main.sh")
TEST = os.path.join(HERE, "test_cov2d_condb_guard.sh")
FAM = "FAMILIES='rdx|geanttw|oofvc|ptmc|precharge|ibuchi|covfix|center2d|ibucovf|c2dnoise|eav139'"
REF = 'echo "GUARD REFUSED: a job is queued or running and is not an exempt pair, or a row is unclassifiable or malformed"; fin 3; }'


def drop_family(f):
    names = FAM[len("FAMILIES='"):-1].split("|")
    return "FAMILIES='" + "|".join(n for n in names if n != f) + "'"


MUTANTS = [(f"drop family {f}", FAM, drop_family(f)) for f in
           ("rdx", "geanttw", "oofvc", "ptmc", "precharge", "ibuchi", "covfix", "center2d", "ibucovf", "c2dnoise", "eav139")]
MUTANTS += [
    # rev 9, the closed world
    ("names with spaces skipped", "  { n++\n", "  $2 !~ / / { n++\n"),
    ("heterogeneous ids skipped", "  { n++\n", "  $1 !~ /[+]/ { n++\n"),
    ("array ids skipped", "  { n++\n", "  $1 !~ /_/ { n++\n"),
    ("exempt row resets bad", 'if (e) { x++; hit[e]++; print "exempt: " $0; next }', 'if (e) { bad = 0; x++; hit[e]++; print "exempt: " $0; next }'),
    ("prefix fallback restored", "  { n++\n", "  tolower($2) ~ /^(rdx|geanttw|oofvc|ptmc|precharge|ibuchi|covfix|center2d|ibucovf|c2dnoise|eav139)/ { n++\n"),
    ("unended rows printed but not refused", '{ print "unended: " $0; bad = 1 }', '{ print "unended: " $0 }'),
    ("only RUNNING refuses", "if (!(w[1] in term))", "if (w[1] == \"RUNNING\")"),
    ("empty JobName skipped", "  { n++\n", "  $2 != \"\" { n++\n"),
    ("unknown names skipped (cw names only)", "  { n++\n", "  $2 !~ /^(qpsign|fdb|rpd|zzq|x$)/ { n++\n"),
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
NAMEOK = '      case " $EXEMPT_NAMES " in *" $nm "*) ;; *) return 1 ;; esac\n'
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
    ("pairs not passed", ' -v pairs="$PAIRS"', ' -v pairs=""'),
    ("pairs passed as names", ' -v pairs="$PAIRS"', ' -v pairs="$EXEMPT_NAMES"'),
    ("drop pin validation", 'pins_ok "$EXEMPT_PAIRS" closed || {', "true || {"),
    ("unanchored list regex", RE, "local re='([0-9]+:[a-z0-9_]+( [0-9]+:[a-z0-9_]+)*)?'"),
    ("names lose digits (rev 7 class)", RE, "local re='^([0-9]+:[a-z_]+( [0-9]+:[a-z_]+)*)?$'"),
    ("ids not digits-only", RE, "local re='^([^: ]+:[a-z0-9_]+( [^: ]+:[a-z0-9_]+)*)?$'"),
    ("several spaces allowed", RE, "local re='^([0-9]+:[a-z0-9_]+( +[0-9]+:[a-z0-9_]+)*)?$'"),
    ("regex result ignored", "  [[ $1 =~ $re ]] || return 1\n", "  [[ $1 =~ $re ]]\n"),
    ("closed-set check dropped", NAMEOK, ""),
    ("closed-set check by substring", '*" $nm "*) ;; *) return 1', '*"$nm"*) ;; *) return 1'),
    ("repeated id allowed", '    case $ids in *" $id "*) return 1 ;; esac\n', ""),
    ("repeated name allowed", '    case $nms in *" $nm "*) return 1 ;; esac\n', ""),
    ("malformed pins exit 0", "exemption pins malformed: '$EXEMPT_PAIRS'\"; fin 3; }",
     "exemption pins malformed: '$EXEMPT_PAIRS'\"; fin 0; }"),
    ('closed set widened', "EXEMPT_NAMES='ibucovf_manifest ptmc_reps ibucovf_gpurepro ibucovf_gpu_smoke eav139_b3p eav139_u1a ibucovf_gpu_bulk_1 ibucovf_gpu_bulk_2 ibucovf_gpu_bulk_3 ibucovf_gpu_bulk_4 eav139_u1c'", "EXEMPT_NAMES='ibucovf_manifest ptmc_reps ibucovf_gpurepro ibucovf_gpu_smoke eav139_b3p eav139_u1a ibucovf_gpu_bulk_1 ibucovf_gpu_bulk_2 ibucovf_gpu_bulk_3 ibucovf_gpu_bulk_4 eav139_u1c qpsign'"),
    ('closed set narrowed', "EXEMPT_NAMES='ibucovf_manifest ptmc_reps ibucovf_gpurepro ibucovf_gpu_smoke eav139_b3p eav139_u1a ibucovf_gpu_bulk_1 ibucovf_gpu_bulk_2 ibucovf_gpu_bulk_3 ibucovf_gpu_bulk_4 eav139_u1c'", "EXEMPT_NAMES='ibucovf_manifest'"),
    ('closed set loses eav139_b3p', "EXEMPT_NAMES='ibucovf_manifest ptmc_reps ibucovf_gpurepro ibucovf_gpu_smoke eav139_b3p eav139_u1a ibucovf_gpu_bulk_1 ibucovf_gpu_bulk_2 ibucovf_gpu_bulk_3 ibucovf_gpu_bulk_4 eav139_u1c'", "EXEMPT_NAMES='ibucovf_manifest ptmc_reps ibucovf_gpurepro ibucovf_gpu_smoke eav139_u1a ibucovf_gpu_bulk_1 ibucovf_gpu_bulk_2 ibucovf_gpu_bulk_3 ibucovf_gpu_bulk_4 eav139_u1c'"),
    ('closed set loses ibucovf_gpu_bulk_2', "EXEMPT_NAMES='ibucovf_manifest ptmc_reps ibucovf_gpurepro ibucovf_gpu_smoke eav139_b3p eav139_u1a ibucovf_gpu_bulk_1 ibucovf_gpu_bulk_2 ibucovf_gpu_bulk_3 ibucovf_gpu_bulk_4 eav139_u1c'", "EXEMPT_NAMES='ibucovf_manifest ptmc_reps ibucovf_gpurepro ibucovf_gpu_smoke eav139_b3p eav139_u1a ibucovf_gpu_bulk_1 ibucovf_gpu_bulk_3 ibucovf_gpu_bulk_4 eav139_u1c'"),
    ('committed list keeps bulk pair 1', "EXEMPT_PAIRS=''", "EXEMPT_PAIRS='62744020:ibucovf_gpu_bulk_1'"),
    ('committed list keeps all four bulk pairs', "EXEMPT_PAIRS=''", "EXEMPT_PAIRS='62744020:ibucovf_gpu_bulk_1 62744027:ibucovf_gpu_bulk_2 62744035:ibucovf_gpu_bulk_3 62744044:ibucovf_gpu_bulk_4'"),
    ('committed list keeps the spent U-A pair', "EXEMPT_PAIRS=''", "EXEMPT_PAIRS='62732369:eav139_u1a'"),
    ('committed list set to the test id', "EXEMPT_PAIRS=''", "EXEMPT_PAIRS='99999:ibucovf_manifest'"),
    # rev 10.1: the spent U-C pair dropped from the committed list
    ('committed list keeps the spent U-C pair', "EXEMPT_PAIRS=''", "EXEMPT_PAIRS='62880831:eav139_u1c'"),
    ('committed list keeps the U-C name with another id', "EXEMPT_PAIRS=''", "EXEMPT_PAIRS='62880832:eav139_u1c'"),
    ('closed set loses eav139_u1c', " eav139_u1c'\nEXEMPT_PAIRS=", "'\nEXEMPT_PAIRS="),
    # rev 11: the registry argument
    ("registry pairs ignored", 'PAIRS="$EXEMPT_PAIRS${EXEMPT_PAIRS:+${REG:+ }}$REG"', 'PAIRS="$EXEMPT_PAIRS"'),
    ("registry pairs replace the pins", 'PAIRS="$EXEMPT_PAIRS${EXEMPT_PAIRS:+${REG:+ }}$REG"', 'PAIRS="${REG:-$EXEMPT_PAIRS}"'),
    ("registry validation dropped", 'pins_ok "$REG" open || {', 'true || {'),
    ("registry names held to the closed set", 'pins_ok "$REG" open || {', 'pins_ok "$REG" closed || {'),
    ("uniqueness not shared across lists", "  local re='^([0-9]+:[a-z0-9_]+( [0-9]+:[a-z0-9_]+)*)?$' e id nm\n",
     "  local re='^([0-9]+:[a-z0-9_]+( [0-9]+:[a-z0-9_]+)*)?$' e id nm ids=' ' nms=' '\n"),
    ("registry read from argument 3", "REG=${2-}", "REG=${3-}"),
    ("pair grammar loosened (name class)", "  local re='^([0-9]+:[a-z0-9_]+( [0-9]+:[a-z0-9_]+)*)?$' e id nm\n",
     "  local re='^([0-9]+:[^ ]+( [0-9]+:[^ ]+)*)?$' e id nm\n"),
    # rev 11: the balances
    ("iris failure ignored", 'ir=$(timeout 60 iris 2>&1) || {', 'ir=$(timeout 60 iris 2>&1) || true || {'),
    ("showquota failure ignored", 'sq=$(timeout 60 showquota 2>&1) || {', 'sq=$(timeout 60 showquota 2>&1) || true || {'),
    ("cfsquota failure ignored", 'cq=$(timeout 60 cfsquota m3246 2>&1) || {', 'cq=$(timeout 60 cfsquota m3246 2>&1) || true || {'),
    ("balance parse failure ignored", '|| { echo "GUARD REFUSED: a balance did not parse', '|| true || { echo "GUARD REFUSED: a balance did not parse'),
    ("iris: project remainder only", "B[$2] = mn($4 - $3, $6 - $5)", "B[$2] = $6 - $5"),
    ("iris: user remainder only", "B[$2] = mn($4 - $3, $6 - $5)", "B[$2] = $4 - $3"),
    ("iris: gpu row not required", ' || !("m3246_g" in B)', ""),
    ("iris: cpu row not required", ' || !("m3246" in B)', ""),
    ("iris: repeated row allowed", "    if ($2 in B) { bad = 1; next }\n", ""),
    ("iris: non-numeric allowed", "    if (NF != 6 || !(num($3) && num($4) && num($5) && num($6))) { bad = 1; next }\n", ""),
    ("iris: field count not checked", "if (NF != 6 || !(num($3)", "if (!(num($3)"),
    ("showquota: TiB as 1000 GiB", 'u == "TiB" ? 1024', 'u == "TiB" ? 1000'),
    ("showquota: repeated pscratch allowed", 'if (ps != "" || NF != 8 || $5 !~ /^[0-9.]+%$/) { bad = 1; next }', 'if (NF != 8 || $5 !~ /^[0-9.]+%$/) { bad = 1; next }'),
    ("showquota: field count not checked", 'if (ps != "" || NF != 8 || $5 !~ /^[0-9.]+%$/) { bad = 1; next }', 'if (ps != "" || $5 !~ /^[0-9.]+%$/) { bad = 1; next }'),
    ("showquota: percent column not checked", 'if (ps != "" || NF != 8 || $5 !~ /^[0-9.]+%$/) { bad = 1; next }', 'if (ps != "" || NF != 8) { bad = 1; next }'),
    ("showquota: bad unit allowed", "if (u < 0 || q < 0) { bad = 1; next }", ""),
    ("showquota: pscratch not required", ' || ps == ""', ""),
    ("cfsquota: used taken as free", "cf = $4 - $3", "cf = $3"),
    ("cfsquota: repeated row allowed", 'if (cf != "" || NF != 8 || !num($3)', 'if (NF != 8 || !num($3)'),
    ("cfsquota: field count not checked", 'if (cf != "" || NF != 8 || !num($3)', 'if (cf != "" || !num($3)'),
    ("registry: a pair with no sacct row passes", '        for (k = ne + 1; k <= np; k++) if (!hit[k]) { print "no row for registry pair " xid[k] ":" xname[k]; bad = 1 }\n', ''),
    ("registry: exempt count off by all (pins treated as registry)", 'NE=0; for e in $EXEMPT_PAIRS; do NE=$((NE + 1)); done', 'NE=0'),
    ("registry: ids may repeat", '    case $ids in *" $id "*) return 1 ;; esac\n', ''),
    ("registry: names may not repeat", '    ids="$ids$id "\n', '    case $nms in *" $nm "*) return 1 ;; esac\n    ids="$ids$id "; nms="$nms$nm "\n'),
    ("r11.1: the -j query is skipped", '  sj=$(sacct -X -n -P -j "$jids" -o JobID,JobName,State 2>&1) ||', '  sj=; true ||'),
    ("r11.1: -j rows are never merged", "v=$( { printf '%s\\n' \"$s\"; [ -z \"$REG\" ] || printf '%s\\n' \"$sj\"; } |", "v=$( { printf '%s\\n' \"$s\"; } |"),
    ("r11.1: a -j failure is ignored", '|| { echo "GUARD REFUSED: sacct -j failed";', '|| true || { echo "GUARD REFUSED: sacct -j failed";'),
    ("r11.1: a -j row already in the window listing is counted twice", '  NR > nw && ($1 in seen) { if ($0 != wrow[$1]) { print "differs between the two queries: " wrow[$1] " / " $0; bad = 1 }; next }\n', ''),
    ("r11.1: a -j row that differs from the window row is ignored", 'wrow[$1] " / " $0; bad = 1 }; next }', 'wrow[$1] " / " $0 }; next }'),
    ("r11.1: a pair absent from both queries passes (treated non-terminal)", '        for (k = ne + 1; k <= np; k++) if (!hit[k]) { print "no row for registry pair " xid[k] ":" xname[k]; bad = 1 }\n', '        for (k = ne + 1; k <= np; k++) if (!hit[k]) { print "no row for registry pair " xid[k] ":" xname[k] }\n'),
    ("r11.1: -j rows skip classification (all exempt)", '  NR > nw { j++; print "from -j: " $0 }\n', '  NR > nw { j++; print "from -j: " $0; print "exempt: " $0; x++; next }\n'),
    ("r11.1: -j called without a registry", 'if [ -n "$REG" ]; then   # rev 11.1', 'if true; then   # rev 11.1'),
    ("resource line not printed", 'echo "$res"\necho "GUARD CLEAR"', 'echo "GUARD CLEAR"'),
    ("balances read before the sacct verdict", '# Rev 11: the balances, read-only; every one must parse or the guard refuses.\nir=$(timeout 60 iris 2>&1)',
     '# Rev 11: the balances, read-only; every one must parse or the guard refuses.\nir=$(timeout 60 iris 2>&1); timeout 60 iris >/dev/null; ir=$(timeout 60 iris 2>&1)'),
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
                               capture_output=True, text=True, stdin=subprocess.DEVNULL)
            last = (r.stdout.strip().splitlines() or [""])[-1]
            if r.returncode != 0 and last == "SOME FAILED":
                killed += 1
                print(f"KILLED {name}")
            elif r.returncode != 0:
                print(f"ERROR {name}: rc {r.returncode}, last line {last!r}")
                bad.append(name)
            else:
                print(f"SURVIVED {name}")
                bad.append(name)
    print(f"total {len(MUTANTS)} killed {killed}")
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
