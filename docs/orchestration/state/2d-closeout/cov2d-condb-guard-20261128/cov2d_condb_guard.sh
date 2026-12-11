#!/bin/bash
# cov2d_condb_guard.sh rev 11.1 (2026-12-09; rev 11 2026-12-09; rev 10.1 2026-12-08; rev 10 2026-12-08; rev 9 2026-12-06; rev 8b 2026-12-06; rev 8a 2026-12-06; rev 7.1 2026-12-06; rev 7 2026-12-06; rev 6 2026-12-03; rev 5 2026-12-01; rev 4 2026-11-30; rev 3 2026-11-30; rev 2 2026-11-29; rev 1 2026-11-28): cov2d's condition-(b) guard, run on a Perlmutter login node immediately
# before AND immediately after each cov2d atime-snapshot or fence connect. A snapshot counts only if both runs print
# "GUARD CLEAR". Condition (b), carried from RDX (2026-11-12) through geanttw P0 (2026-11-26): cov2d's atime snapshots
# refuse while another lane's job that reads cov2d's protected paths is queued or running, because a snapshot taken
# then would misattribute that job's reads.
# Rev 9 (the director, 2026-12-06, option (A)): the CLOSED WORLD. Every row of the user's listing counts, whatever
# its JobName: unended and not an exact EXEMPT_PAIRS id:name refuses. A prefix list drifted (the precharge lane's
# job is -J qpsign, never matched by "precharge"; FDBIAS's fdb_a0n and fdbias_n2* had no entry), and failing closed
# on an unknown name is the guard's purpose. FAMILIES below is now a label only (printed in the header line), no
# longer a filter.
# Families (job-name prefixes, matched case-insensitively at the start of JobName, until rev 9):
#   rdx geanttw oofvc ptmc precharge ibuchi covfix center2d ibucovf c2dnoise eav139
# (the director's list of 2026-11-28: geanttw_, oofvc_, ptmc_, precharge_c, ibuchi_, covfix_, center2d, plus rdx_; the
# prefixes are matched without the trailing "_" or "_c" so a variant spelling refuses rather than slips through;
# rev 2 adds ibucovf, IBUCOV-F's family, at the director's request of 2026-11-29, before any (F) connect; rev 5 adds
# c2dnoise, CENTER2D-NOISE b1's family (released by the director 2026-11-30), and eav139, EAVAIL139 Part 2's family,
# both before their first connect: each reads cov2d-protected inputs).
# Until rev 9 a new family was added by editing FAMILIES below; since rev 9 no edit is needed for a new name.
# Reads sacct only (no squeue: standing rule); its parsing is cov2d_fence.sh rev 3's (sha256 in this file's README).
# CLEAR (exit 0) only if sacct exits 0, every line it writes (stdout and stderr together) is a well-formed
# JobID|JobName|State row with a numeric JobID, and every row (rev 9: of any JobName) is in a terminal state or is
# an exact exempt pair. Anything else is exit 3: an unended or unclassifiable row, a malformed or stray line, sacct
# failing, or the start time failing.
# Known gap, sacct-only by rule: sacct's default listing omits a pending job with no EligibleTime (sbatch --hold,
# scontrol hold, array tasks held by a %limit) and can lag slurmdbd briefly. Running the guard after the snapshot as
# well as before narrows it; the director's GO for each family names its window, which covers the rest.
# State is classified against a closed terminal set (first word of State, so "CANCELLED by N" counts); any other
# state, including ones this file does not name, refuses. sacct -s is not used (Perlmutter rejects CF).
# Writes nothing. May be launched from a /dev/shm copy of itself whose path is $1. At exit it deletes $1 only if $1
# is under /dev/shm/, has no .. component, and is the running script itself ([ "$1" -ef "$0" ]); any other $1 is
# kept and named.
# Rev 3 adds one pinned exemption (the director, 2026-11-30): the single job whose JobID is EXEMPT_JOBID AND whose
# JobName is exactly EXEMPT_NAME, tier3-design's read-only ibucovf_manifest, whose read set overlaps no cov2d protected
# path and no atime list. Both fields must match as strings (case-sensitive; "099999", "99999_1" or "IBUCOVF_MANIFEST"
# do not match). The exempt row is still counted and printed as "exempt: <row>". More than one exempt row refuses
# (the job is --no-requeue). Every other family row, any other ibucovf_ job, and an ibucovf_manifest with another
# JobID refuse as before. EXEMPT_JOBID is empty until tier3-design submits and reports the id; an empty pin matches
# no row: the awk condition requires a non-empty pin, and a row with an empty JobID is already refused as malformed.
# A non-empty pin that is not all digits refuses.
# Rev 4 (the director, 2026-11-30) replaces that single pin with a fixed list, EXEMPT_PAIRS: space-separated 'id:name'
# entries. Each id is all digits. Each name is one of EXEMPT_NAMES, a closed set: ibucovf_manifest (tier3-design's
# read-only manifest job) and ptmc_reps (the PTMC replicas, whose read set cov2d checked on 2026-11-30). No id and no
# name may appear twice. Anything else, including a stray space, refuses before sacct runs; an empty list exempts
# nothing. A row is exempt only if its JobID and JobName equal one pair's id and name as strings (case-sensitive),
# and the pair's id must be non-empty (rev 3's layer, kept per pair). Each pair may match at most one row (the jobs
# are --no-requeue); a second row matching the same pair refuses. Two different pairs live at once clear. A pair is
# added only after its job is submitted and its read set is checked; the change goes to the director.
FAMILIES='rdx|geanttw|oofvc|ptmc|precharge|ibuchi|covfix|center2d|ibucovf|c2dnoise|eav139'
# Rev 6 (the director, 2026-12-03) adds ibucovf_gpurepro (tier3-design's IBUCOV-F GPU repro at M-triple-prime 523a7d18: cov2d's
# full fence found no protected relation and no CFS path; it reads only its namespace's stage copies (own inodes), deploy,
# conda and home, and writes only out-gpurepro and its slurm .out) to EXEMPT_NAMES, and pins
# its job. EXEMPT_NAMES is the allowed vocabulary; EXEMPT_PAIRS is the live record (spent pairs are dropped).
# Rev 7 (the director, 2026-12-06) adds ibucovf_gpu_smoke (tier3-design's IBUCOV-F GPU smoke at M6 6eff18d0: cov2d's full
# fence a6c23baa found no protected relation and no CFS path; it reads only its namespace's stage copies and deploy,
# conda and home, and writes only out-smoke, jobs/ and its slurm .out) to EXEMPT_NAMES, pins its job 62725464, and drops
# the spent pair 62555107:ibucovf_gpurepro (COMPLETED).
# Rev 7.1 (the director, 2026-12-06) adds eav139_b3p (ibu-chi's EAVAIL139 P job, binding 3, connect 073cb10e at M
# 95800673: cov2d's fence found one protected relation, the baseline_flux MC runEventLoopMC_MEFHC.root, read only through
# eavail139_patch.py copy (O_RDONLY|O_NOATIME|O_NOFOLLOW, no fallback), disjoint from the fetch-smoke and U-A read sets)
# to EXEMPT_NAMES, pins its job 62727334 for the IBUCOV-F fetch-smoke and EAVAIL139 U-A windows only, and drops the
# spent pair 62725464:ibucovf_gpu_smoke (COMPLETED). Rev 7.2 drops 62727334 after the U-A window's release.
# Rev 7.1 also widens the pins' name class from [a-z_] to [a-z0-9_]: eav139_b3p holds digits, and rev 7's class refused
# it as malformed (fail closed). The closed set EXEMPT_NAMES still bounds every name.
# Rev 8a (the director, 2026-12-06; rev 7.2 was never installed) drops the spent pair 62727334:eav139_b3p (FAILED; its
# patch receipts showed non-empty atime_changed on non-protected omnifiles, so the standing atime rule clears the list),
# adds eav139_u1a (ibu-chi's EAVAIL139 U-A job, binding U1, connect f0b45816 at M 1e30cb91: cov2d's fence found one
# protected relation, flux_integral_universes_MEFHC.root, read only through an O_NOATIME copy) to EXEMPT_NAMES, and pins
# its job 62732369 for the EAVAIL139 cv-read (only while it is PENDING, the director's ruling) and IBUCOV-F bulk windows.
# Rev 8b (the director, 2026-12-06) adds ibucovf_gpu_bulk_1..4 (tier3-design's IBUCOV-F GPU bulk at M6 6eff18d0, launcher
# 27a7a8a8, driver 1eadc334: cov2d's full fence found no protected relation and no CFS path; every unit kind reads only
# its namespace's staging root under ref_c2c1.tfile_guard, $UNI included as the staged copy, plus deploy, conda and
# home, and writes only out-bulk, jobs/ and its slurm .out) to EXEMPT_NAMES, pins the four printed jobs, and drops the
# spent pair 62732369:eav139_u1a (COMPLETED).
# Rev 9 empties EXEMPT_PAIRS: the four bulk jobs are terminal before it is installed (the director, 2026-12-06).
# Rev 10 (the director, 2026-12-08, option (A)) adds eav139_u1c (eav139's EAVAIL139 U-C (2b) job, binding U1, connect
# 8a0082d4 at M ab0b156b: cov2d's fence found one protected relation, flux_integral_universes_MEFHC.root, read only through
# the patch tool's O_NOATIME copy, as U-A's; it writes only /pscratch/sd/j/josephrb/eav139-u1c) to EXEMPT_NAMES and pins
# its job 62880831, the exact pair only, so that windows whose fenced sets are disjoint from U-C's may be issued while it
# is unended. The pair is dropped (rev 10.1) once sacct shows 62880831 terminal: cov2d checks at eav139's run-end message.
# Rev 10.1 empties EXEMPT_PAIRS: sacct shows 62880831|eav139_u1c|COMPLETED (eav139's defratio submit connect, sacct -X -n -P
# -u josephrb -S now-14days, 2026-12-08T23:05Z). EXEMPT_NAMES is unchanged; the closed world is rev 9's again.
# Rev 11 (the director, 2026-12-09: parallel windows). A second positional argument, REG, carries the pairs of cov2d's
# fenced-job registry (~/.cov2d/fenced-jobs.tsv, written only by cov2d-window-release.sh --register from a CLEAR fence and
# a committed OUT). REG obeys EXEMPT_PAIRS' grammar (digits:[a-z0-9_]+, single spaces); its names are not held to
# EXEMPT_NAMES, because the registry is their provenance. No id may repeat across EXEMPT_PAIRS and REG together; names
# may repeat in REG (two windows' jobs can share a name), never within EXEMPT_PAIRS. A row is exempt only by an exact
# (id, name) pair from either list; every other unended row still refuses (closed world). Each REG pair must match
# exactly one sacct row: a registered job with no row in the 14-day range refuses (r2, after the codex-school read).
# Rev 11 also prints, read-only, the balances the window wrapper sums reservations against (iris: m3246 and m3246_g,
# min of the user and project remainders; showquota: pscratch free; cfsquota m3246: free and quota), one line
# 'resource cpu=<node-h> gpu=<node-h> pscratch_gib=<GiB> cfs_gib=<GiB> cfs_quota_gib=<GiB>'. Any of them failing or
# unparsable refuses (the wrapper needs all five). Rows are held to their exact field counts (iris 5 columns, showquota's
# 7-column pipe table, cfsquota's 7 columns, as captured in ~/cov2d-data/purge-audit/listing-20261206T181445Z/quota.txt).
# Rev 11.1 (the director, 2026-12-09, after the pilot-c smoke incident): the window listing (-S/-E) omits a job PENDING on
# a dependency (no EligibleTime), so a registered afterany/afterok job had no row and every window refused. When REG is
# non-empty, a second read-only query, sacct -X -n -P -j <REG ids> (no -S/-E: Slurm's -j default range), lists the
# registry ids. Its rows are merged ONLY for JobIDs absent from the window listing (traced as "from -j: <row>") and
# are classified exactly as window rows (exempt by an exact pair, else unended refuses, malformed refuses). A JobID in
# both listings whose -j row differs (name or state moved between the queries) refuses; a retry settles it. A pair with
# no row in EITHER query still refuses; the closed world and the "exactly one exempt row per pair" rule are unchanged.
# Rev 12 (the director, 2026-12-11, after the arrays-a incident): sacct -X lists a job array only as task rows
# (62992538_0 ... _10, or a pending range 62992540_[10%11]), never under the parent id, so a registered array had "no
# row" and every window refused. A REGISTRY pair ID:NAME now matches the rows whose JobName is NAME and whose JobID is
# exactly ID, or ID "_" followed by a task number or a bracketed pending range ([digits % , -]); anchored on both
# ends, so a longer id that starts with ID (629925380) never matches. Each matching row prints "member: <row>"; a
# JobID seen twice for one pair refuses. After all rows, each registry pair prints ONE "exempt: ID|NAME|STATE (rows
# N)" line, the form the window wrapper counts and reads: STATE is the first unended row's state while any row is
# unended, else the first terminal state that is not COMPLETED, else COMPLETED. So a pair is terminal only when EVERY
# row is terminal, and a pair with no row at all still refuses. Committed pins (EXEMPT_PAIRS) keep the exact,
# single-row match.
EXEMPT_NAMES='ibucovf_manifest ptmc_reps ibucovf_gpurepro ibucovf_gpu_smoke eav139_b3p eav139_u1a ibucovf_gpu_bulk_1 ibucovf_gpu_bulk_2 ibucovf_gpu_bulk_3 ibucovf_gpu_bulk_4 eav139_u1c'
EXEMPT_PAIRS=''
SELF=${1-}
REG=${2-}
fin() {
  if [ -n "$SELF" ]; then
    case $SELF in
      */../*|*/..) echo "self-copy not removed: $SELF" ;;
      /dev/shm/*) if [ "$SELF" -ef "$0" ]; then rm -f -- "$SELF"; else echo "self-copy not removed: $SELF"; fi ;;
      *) echo "self-copy not removed: $SELF" ;;
    esac
  fi
  exit "$1"
}
echo "guard host=$(hostname) utc=$(date -u +%FT%TZ) families=$FAMILIES exempt=${EXEMPT_PAIRS:-none} registry=${REG:-none}"
pins_ok() {  # $1 a pair list: empty, or 'id:name' entries separated by single spaces; $2 = closed (names in EXEMPT_NAMES)
  local re='^([0-9]+:[a-z0-9_]+( [0-9]+:[a-z0-9_]+)*)?$' e id nm
  [[ $1 =~ $re ]] || return 1
  for e in $1; do
    id=${e%%:*}; nm=${e#*:}
    if [ "$2" = closed ]; then
      case " $EXEMPT_NAMES " in *" $nm "*) ;; *) return 1 ;; esac
      case $nms in *" $nm "*) return 1 ;; esac
      nms="$nms$nm "
    fi
    case $ids in *" $id "*) return 1 ;; esac
    ids="$ids$id "
  done
  return 0
}
ids=' '; nms=' '   # shared by both calls: no id repeats across EXEMPT_PAIRS and REG; registry names may repeat
pins_ok "$EXEMPT_PAIRS" closed || { echo "GUARD REFUSED: exemption pins malformed: '$EXEMPT_PAIRS'"; fin 3; }
pins_ok "$REG" open || { echo "GUARD REFUSED: registry pairs malformed or repeat a pin: '$REG'"; fin 3; }
PAIRS="$EXEMPT_PAIRS${EXEMPT_PAIRS:+${REG:+ }}$REG"
# sacct reads -S in the cluster's local time. 14 days covers the 48 h MaxWall with margin and is a range Perlmutter's
# sacct accepts (60 days was refused, cov2d_fence.sh rev 2).
start=$(date -d '14 days ago' +%FT%T) || { echo "GUARD REFUSED: start time failed"; fin 3; }
[[ $start =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}$ ]] || { echo "GUARD REFUSED: start time malformed: '$start'"; fin 3; }
user=$(id -un) || { echo "GUARD REFUSED: id -un failed"; fin 3; }
[ -n "$user" ] || { echo "GUARD REFUSED: empty user"; fin 3; }
echo "sacct -X -n -P -u $user -S $start -E now -o JobID,JobName,State 2>&1"
s=$(sacct -X -n -P -u "$user" -S "$start" -E now -o JobID,JobName,State 2>&1) || { echo "GUARD REFUSED: sacct failed"; printf '%s\n' "$s" | sed 's/^/sacct: /'; fin 3; }
nw=$(printf '%s\n' "$s" | awk 'END { print NR }')
sj=
if [ -n "$REG" ]; then   # rev 11.1: the registry ids by -j, merged below only where the window listing has no row
  jids=; for e in $REG; do jids="$jids${jids:+,}${e%%:*}"; done
  echo "sacct -X -n -P -j $jids -o JobID,JobName,State 2>&1"
  sj=$(sacct -X -n -P -j "$jids" -o JobID,JobName,State 2>&1) || { echo "GUARD REFUSED: sacct -j failed"; printf '%s\n' "$sj" | sed 's/^/sacct -j: /'; fin 3; }
fi
NE=0; for e in $EXEMPT_PAIRS; do NE=$((NE + 1)); done
v=$( { printf '%s\n' "$s"; [ -z "$REG" ] || printf '%s\n' "$sj"; } | awk -F'|' -v pairs="$PAIRS" -v ne="$NE" -v nw="$nw" '
  BEGIN { split("BOOT_FAIL CANCELLED COMPLETED DEADLINE FAILED NODE_FAIL OUT_OF_MEMORY PREEMPTED TIMEOUT", t, " ")
          for (i in t) term[t[i]] = 1
          np = split(pairs, P, " ")
          for (k = 1; k <= np; k++) { split(P[k], q, ":"); xid[k] = q[1]; xname[k] = q[2] } }
  function arr(j, id) { return index(j, id "_") == 1 && substr(j, length(id) + 2) ~ /^([0-9]+|\[[0-9%,-]+\])$/ }
  /^$/ { next }
  NF != 3 || $1 !~ /^[0-9]+([_+].*)?$/ { print "malformed: " $0; bad = 1; next }
  NR <= nw { seen[$1] = 1; wrow[$1] = $0 }
  NR > nw && ($1 in seen) { if ($0 != wrow[$1]) { print "differs between the two queries: " wrow[$1] " / " $0; bad = 1 }; next }
  NR > nw { j++; print "from -j: " $0 }
  { n++
    e = 0
    for (k = 1; k <= np; k++) if (xid[k] != "" && ($2 "") == (xname[k] "") && (($1 "") == (xid[k] "") || (k > ne && arr($1, xid[k])))) e = k
    if (e && e <= ne) { x++; hit[e]++; print "exempt: " $0; next }
    if (e) { x++; hit[e]++; print "member: " $0
             if ((e SUBSEP $1) in rid) { print "row twice for registry pair " xid[e] ":" xname[e] ": " $1; bad = 1 }
             rid[e, $1] = 1
             split($3, w, " ")
             if (!(w[1] in term)) { if (!(e in live)) live[e] = w[1] }
             else if (w[1] != "COMPLETED" && !(e in tbad)) tbad[e] = w[1]
             next }
    split($3, w, " "); if (!(w[1] in term)) { print "unended: " $0; bad = 1 } }
  END { print "matching rows: " n + 0; print "exempt rows: " x + 0; print "rows from the -j query only: " j + 0
        for (k = 1; k <= ne; k++) if (hit[k] > 1) { print "more than one row for exempt pair " xid[k] ":" xname[k]; bad = 1 }
        for (k = ne + 1; k <= np; k++) if (!hit[k]) { print "no row for registry pair " xid[k] ":" xname[k]; bad = 1 }
          else print "exempt: " xid[k] "|" xname[k] "|" ((k in live) ? live[k] : (k in tbad) ? tbad[k] : "COMPLETED") " (rows " hit[k] ")"
        exit bad }')
rc=$?
printf '%s\n' "$v" | sed 's/^/sacct /'
[ "$rc" -eq 0 ] || { echo "GUARD REFUSED: a job is queued or running and is not an exempt pair, or a row is unclassifiable or malformed"; fin 3; }
# Rev 11: the balances, read-only; every one must parse or the guard refuses.
ir=$(timeout 60 iris 2>&1) || { echo "GUARD REFUSED: iris failed"; printf '%s\n' "$ir" | sed 's/^/iris: /'; fin 3; }
sq=$(timeout 60 showquota 2>&1) || { echo "GUARD REFUSED: showquota failed"; printf '%s\n' "$sq" | sed 's/^/showquota: /'; fin 3; }
cq=$(timeout 60 cfsquota m3246 2>&1) || { echo "GUARD REFUSED: cfsquota failed"; printf '%s\n' "$cq" | sed 's/^/cfsquota: /'; fin 3; }
res=$( { printf '%s\n' "$ir" | sed 's/^/I /'; printf '%s\n' "$sq" | sed 's/^/S /'; printf '%s\n' "$cq" | sed 's/^/C /'; } | awk '
  function gib(x,  n, u) { if (!match(x, /^[0-9]+(\.[0-9]+)?(KiB|MiB|GiB|TiB|PiB)$/)) return -1
                           n = x + 0; u = substr(x, length(x) - 2)
                           return n * (u == "KiB" ? 1/1048576 : u == "MiB" ? 1/1024 : u == "GiB" ? 1 : u == "TiB" ? 1024 : 1048576) }
  function mn(a, b) { return a < b ? a : b }
  function num(x) { return x ~ /^[0-9]+(\.[0-9]+)?$/ }
  $1 == "I" && ($2 == "m3246" || $2 == "m3246_g") {
    if (NF != 6 || !(num($3) && num($4) && num($5) && num($6))) { bad = 1; next }
    if ($2 in B) { bad = 1; next }
    B[$2] = mn($4 - $3, $6 - $5); next }
  $1 == "S" { gsub(/\|/, " "); if ($2 == "pscratch") { if (ps != "" || NF != 8 || $5 !~ /^[0-9.]+%$/) { bad = 1; next }
      u = gib($3); q = gib($4); if (u < 0 || q < 0) { bad = 1; next } ps = q - u } next }
  $1 == "C" && $2 == "m3246" { if (cf != "" || NF != 8 || !num($3) || !num($4)) { bad = 1; next } cf = $4 - $3; cq = $4; next }
  END { if (bad || !("m3246" in B) || !("m3246_g" in B) || ps == "" || cf == "") exit 1
        printf "resource cpu=%.1f gpu=%.1f pscratch_gib=%.1f cfs_gib=%.1f cfs_quota_gib=%.1f\n", B["m3246"], B["m3246_g"], ps, cf, cq }') \
  || { echo "GUARD REFUSED: a balance did not parse (iris m3246/m3246_g, showquota pscratch, cfsquota m3246)"; fin 3; }
echo "$res"
echo "GUARD CLEAR"
fin 0
