"""Mutants of the fs4 T0 fleet driver, on a COPY: one shared clone (``git clone --shared``) of a committed head in a
private temporary directory, never the live tree (the data-central runner's form, mutants_dc.py, with four targets).

    python3 -B mutants_t0_fleet.py --head SHA [--only ID,...] [--baseline-only]

Run it with an interpreter that has numpy (the Login tests generate a real queue with fs4_t0_queue.py): on the fleet,
/Users/josephbailey/miniconda3/bin/python3, never the bare python3.

Each mutant edits connect_fs4_t0.sh, login_t0.sh, fetch_t0.sh or make_t0_fleet.py in the clone, regenerates the package
there (``make_t0_fleet.py``, so a changed login or fetch reaches the launcher's SL_SHA/SF_SHA and only behaviour can kill
it) and runs test_t0_fleet.py. The baseline (no mutant) must pass first. A mutant is KILLED when the tests fail, INVALID
when one of its texts does not occur exactly once or the generator refuses, UNDONE when the regenerated target is its
bytes at the head again (the generator rewrote the mutation away, so the tests saw nothing), and SURVIVED when the tests
pass. Exit 0
only if every mutant is killed; 2 on a failed or BAD baseline; 3 if any mutant survived, was invalid or undone.

The baseline is BAD (DIR-RULING-POWER-SKIP-20261214) when the direct run of test_t0_fleet.py runs a different number of
tests than unittest's loader finds, when the clone's skips (test id and reason) differ from the live tree's, when any
test skips on the fleet power predicate, or, on Linux, when any test skips at all (the Login and Fetch classes are
Linux-only, and a skipped class would leave every login and fetch mutant alive for no reason). A skipped test passes,
so such a baseline proves nothing. --baseline-only stops after the baseline (exit 0 on PASS).

The clone's temporary directory is removed in a finally, whatever the outcome (a BASELINE stop included: the 12-14
/tmp/mut-pf-* leak came from runners that cleaned up only on success).
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[6]
REL = HERE.relative_to(REPO).as_posix()
C, L, F, G = "connect_fs4_t0.sh", "login_t0.sh", "fetch_t0.sh", "make_t0_fleet.py"
TESTS = "test_t0_fleet"


def m(mid, target, what, old, new):
    return (mid, target, what, ((old, new),))


#: Left out as EQUIVALENT (run 1, 2026-12-14, mutants-run1.txt; no test can tell them from the original):
#: - the power predicate's battery and allowlist rows: the generator re-renders the power block from render_power, so a
#:   mutant there is undone (the block's own mutants run in fleet-power's runners); the UNDONE verdict below now catches
#:   any such mutant
#: - "a login that binds no file accepted" ([ "$np" -gt 0 ]): an empty SUMS block reaches the loop as one empty row,
#:   refused as a malformed bound row first
#: - "fewer bound files OK than bound" and "fewer queue files OK than listed": sha256sum --strict -c exits non-zero
#:   unless every row is OK, and NB is the row count of the same file (the queue's rows are checked == QN just before)
#: (id, file, what it breaks, ((old, new), ...)): each old occurs exactly once in its file
MUTANTS = [
    # the launcher: refusals before any contact
    m("tokfam", C, "a token of another mode's family accepted",
      '[[ "$TOKEN" =~ ^ACK-COV2D-FS4T0${FAM}-[0-9]{8}T[0-9]{6}Z$ ]]', '[[ "$TOKEN" =~ ^ACK-COV2D-FS4T0[A-Z]+-[0-9]{8}T[0-9]{6}Z$ ]]'),
    m("gosha", C, "a GO sha other than the launcher's accepted", '[ "${l%% *}" = "$GOSHA" ] ||', "true ||"),
    m("snap", C, "a login or fetch off its pin sent", '[ "${s%% *}" = "$3" ] || { echo "REFUSED: $1 is',
      'true || { echo "REFUSED: $1 is'),
    m("linklock", C, "a symlinked window.lock read", '[ -f "$LOCK" ] && [ ! -L "$LOCK" ] ||', '[ -f "$LOCK" ] ||'),
    m("oneblock", C, "two blocks with the token accepted", "END { if (n != 1) exit 1; print b }",
      "END { if (n < 1) exit 1; print b }"),
    m("firstline", C, "the token found on a line other than the block's first", "$1 == t { n++; b = $0 }",
      "index($0, t) { n++; b = $0 }"),
    m("famanchor", C, "a families= line with trailing junk accepted",
      "families=(-|[a-z0-9_]+(,[a-z0-9_]+)*)$'", "families=(-|[a-z0-9_]+(,[a-z0-9_]+)*)'"),
    m("launchby", C, "a window past its launch_by_utc accepted", '[ "${lb//[!0-9]/}" -gt "${now//[!0-9]/}" ]',
      '[ "${lb//[!0-9]/}" -gt 0 ]'),
    m("famdash", C, "a mode that submits nothing accepts a window with families", '[ "$fams" = - ] ||', "true ||"),
    m("famname", C, "a window whose families do not name the job accepted", 'case ",$fams," in *",$JOBN,"*) ;;',
      'case ",$fams," in *) ;;'),
    m("certpipe", C, "ssh-keygen piped, so its rc no longer gates",
      '  out=$(TZ=UTC ssh-keygen -L -f "$CERT" 2>/dev/null) || { echo -1; return; }',
      '  out=$(TZ=UTC ssh-keygen -L -f "$CERT" 2>/dev/null | cat) || { echo -1; return; }'),
    m("certtwice", C, "two Valid: lines accepted",
      '  [[ "${out#*Valid:}" != "$out" && "${out#*Valid:*Valid:}" == "$out" ]] || { echo -1; return; }',
      '  [[ "${out#*Valid:}" != "$out" ]] || { echo -1; return; }'),
    m("certshape", C, "a Valid: line of another shape accepted",
      "Valid: from [0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2} to (", "Valid: from [^[:space:]]+ to ("),
    m("certmargin", C, "a cert with less than WALL+900 s left accepted", '[ "$left" -ge $(( WALL + 900 )) ] ||',
      '[ "$left" -ge 0 ] ||'),
    m("tape", C, "a .tape path in the snapshot accepted", '[ "$rc" -eq 1 ] || { echo "REFUSED: blinding',
      'true || { echo "REFUSED: blinding'),
    m("pinsblob", C, "a bound file off its blob at M accepted", '[ "${b%% *}" = "$want" ] ||', "true ||"),
    m("pinscommit", C, "an M that is not a commit accepted", '[ "$ty" = commit ] ||', "true ||"),
    m("godirty", C, "a full-go.txt with an uncommitted change accepted", '[ -z "$dirty" ] ||', "true ||"),
    m("gom", C, "a full-go.txt for another M accepted", '[ "$gm" = "$M" ] ||', "true ||"),
    m("gototal", C, "the repricing gate drops 1.4 x total <= 5.5", "1.4 * t <= 5.5 && x <= 0.5", "x <= 0.5"),
    m("gonode", C, "the repricing gate drops per node <= 0.5", "1.4 * t <= 5.5 && x <= 0.5", "1.4 * t <= 5.5"),
    m("gocap", C, "the repricing gate's bound moved off 5.5 (DIR-RULING-T0-FULL-PRICING-20261216)", "1.4 * t <= 5.5 &&",
      "1.4 * t <= 5.6 &&"),
    m("gocapold", C, "the repricing gate back at the superseded 4.0", "1.4 * t <= 5.5 &&", "1.4 * t <= 4.0 &&"),
    m("gonodestop", C, "a STOP/FAILED under log-smoke/ (a node's, or deeper) accepted (read2 BLOCKER)",
      "if (r ~ /(^|\\/)(STOP|FAILED)$/ || (r ~", "if ((r ~"),
    m("gorecord", C, "a full-go.txt with no reprice record accepted (read2 BLOCKER)",
      'rec=$("$GIT" -C "$top" show "HEAD:$rrel" 2> /dev/null) || {', 'rec=$("$GIT" -C "$top" show "HEAD:$rrel" 2> /dev/null) || true || {'),
    m("goblob", C, "a reprice record of another full-go.txt accepted (read2 BLOCKER)",
      """[[ "$rec" == *$'\\n "full_go_blob": "'"$gb"$'",\\n'* && """, "[[ "),
    m("gorecpass", C, "a failing reprice record accepted", """ && "$rec" == *$'\\n  "pass": true\\n }'* """, " "),
    m("gostamps", C, "a receipt without its 16 stamp pairs accepted (read3 BLOCKER)", '[ "$nst" = "16 16" ] ||', "true ||"),
    m("gonodedir", C, "a node directory other than node-0/node-1 accepted (read3)", "(r ~ /^node-/ && r !~ /^node-[01]\\//)", "0"),
    m("goline6", C, "a full-go.txt without the lanes-only gate line accepted",
      "\\ngate=lanes_only_excludes_pre_t0_300s_and_readout_600s$'", "(\\ngate=lanes_only_excludes_pre_t0_300s_and_readout_600s)?$'"),
    m("gopass", C, "a smoke fetch whose count disagrees accepted", '[ "${BASH_REMATCH[1]}" = "${BASH_REMATCH[2]}" ] \\',
      "true \\"),
    m("goreadout", C, "a smoke with READOUT other than 0 accepted", '[ "$ro" = 0 ] ||', "true ||"),
    m("godone", C, "a smoke DONE of another job or count accepted",
      '[ "$dn" = "{\\"mode\\": \\"smoke\\", \\"tasks\\": 16,', '[ "$dn" = "$dn" ] || [ "$dn" = "{\\"mode\\": \\"smoke\\", \\"tasks\\": 16,'),
    m("gostop", C, "a smoke that left STOP or FAILED accepted",
      '! "$GIT" -C "$top" cat-file -e "HEAD:$gr/root/log-smoke/$s" 2> /dev/null ||', "true ||"),
    m("godotdot", C, "a receipt= path with .. accepted", 'case "/$gr/" in */../*|*/./*|*//*) echo',
      'case "/$gr/" in */nonesuch/*) echo'),
    m("checkonly", C, "--check-only connects", '[ "$FLAG" = --check-only ] && { echo "check-only: no connect made"; exit 0; }',
      ':'),
    m("stepcert", C, "the step does not recheck the cert", '[ "$lft" -ge $(( wall + 300 )) ]; }; then',
      '[ "$lft" -ge 0 ]; }; then'),
    m("steprc", C, "a failed step exits 0", '[ "$MODE" = fetch ] || exit "$rc"', '[ "$MODE" = fetch ] || exit 0'),
    # the launcher: the fetch's pass check
    m("fsshrc", C, "a fetch whose ssh failed passes", '{ [ "$rc" = 0 ] && [ "$trc" = 0 ]', '{ [ "$trc" = 0 ]'),
    m("ftarrc", C, "a fetch with two tar_rc= lines passes", '[ "$nl" = 1 ] && [ "$t0" = 1 ]', '[ "$t0" -ge 1 ]'),
    m("fcount", C, "a fetch whose count disagrees with the tar passes", '[ "$said" = "$nm" ] && [ "$nm" -gt 0 ]',
      '[ "$nm" -gt 0 ]'),
    m("fmember", C, "a tar member off the fixed list unpacked", '[[ "$mb" =~ $MRE ]] && case', "case"),
    m("fdotdot", C, "a tar member with .. unpacked", 'case "/$mb/" in */../*|*/./*) false ;;',
      'case "/$mb/" in */nonesuch/*) false ;;'),
    m("fregular", C, "a tar member that is not a regular file unpacked", '[ "$ty" = - ] ||', "true ||"),
    m("preflight", C, "the gates line not written to preflight.txt", "printf '%s\\n' \"$GATES\" > \"$OUT/preflight.txt\"", ":"),
    m("tarname", C, "the fetch's tar written under a name git carries", '[ "$x" = fetch ] && so=fetch.out', ":"),
    m("renames", C, "root/ members named *.out|*.err|*.log left as names git drops", "    *.out|*.err|*.log)\n",
      "    *.nonesuch)\n"),
    m("clash", C, "a renamed member overwrites a member of that name", '[ ! -e "$OUT/root/$mb.txt" ] && [ ! -L "$OUT/root/$mb.txt" ] ||',
      "true ||"),
    # the login
    m("bhead", L, "a deploy not at M accepted", '[ "$h" = "$M" ] ||', "true ||"),
    m("bclean", L, "a dirty deploy accepted", '[ -z "$st" ] || stop 9', "true || stop 9"),
    m("bsums", L, "the bound files' sums not checked", 'ok=$(cd "$D" && sha256sum --strict -c "$T/bound.sha256" 2>&1) ||',
      'ok=$(cd "$D" && sha256sum --strict -c "$T/bound.sha256" 2>&1; true) ||'),
    m("qcount", L, "a queue sums file of another length accepted", '[ "$n" = "$QN" ] || stop 4 "fs4_t0_queue.sha256 lists',
      'true || stop 4 "fs4_t0_queue.sha256 lists'),
    m("qsums", L, "the queue's sums not checked",
      'ok=$(cd "$OUT" && sha256sum --strict -c "$D/nd-unfolding/fs4_t0_queue.sha256" 2>&1) ||',
      'ok=$(cd "$OUT" && sha256sum --strict -c "$D/nd-unfolding/fs4_t0_queue.sha256" 2>&1; true) ||'),
    m("qrc", L, "a failed fs4_t0_queue.py accepted", '[ "$qrc" = 0 ] ||', "true ||"),
    m("inpins", L, "an input off its pin accepted", "    if g != w: sys.exit(4)", "    if False: sys.exit(4)"),
    m("ancestor", L, "an M not on origin/main deployed", 'git -C "$D" merge-base --is-ancestor "$M" origin/main ||',
      "true ||"),
    m("dexists", L, "deploy over an existing root or deploy", 'for p in "$OUT" "$D"; do [ ! -e "$p" ] && [ ! -L "$p" ] ||',
      'for p in "$OUT" "$D"; do true ||'),
    m("qexists", L, "queue over an existing root", '[ ! -e "$OUT" ] && [ ! -L "$OUT" ] || stop 3 "$OUT exists"',
      'true || stop 3 "$OUT exists"'),
    m("injob", L, "the login runs inside a job", '[ -z "${SLURM_JOB_ID-}" ] || stop 3 "inside a job"', ":"),
    m("cvstop", L, "an unended cov2d job not refused", '[ -z "$cv" ] || stop 3 "a cov2d job is unended',
      'true || stop 3 "a cov2d job is unended'),
    m("cvfail", L, "a failed sacct read as no cov2d job", 'JobID,JobName,State) || stop 3 "sacct failed"',
      'JobID,JobName,State) || true'),
    m("cvanchor", L, "a job named with cov2d inside, not first, refused", "$2 ~ /^cov2d/", "$2 ~ /cov2d/"),
    m("cvfield", L, "the cov2d name matched on the JobID field", "$2 ~ /^cov2d/", "$1 ~ /^cov2d/"),
    m("cvstate", L, "DEADLINE not counted as ended", "|BOOT_FAIL|DEADLINE)/", "|BOOT_FAIL)/"),
    m("cvwindow", L, "sacct asked for 1 day, not 14", "-S now-14days -u josephrb", "-S now-1days -u josephrb"),
    m("queued", L, "a second fs4_t0_ job submitted while one is queued", '[ -z "$q" ] || stop 3 "an fs4_t0_',
      'true || stop 3 "an fs4_t0_'),
    m("rbname", L, "a readback with another job name kept", '[ "$j" = "$jn" ]', "true"),
    m("rbqos", L, "a readback with another QOS kept", "[[ $q =~ ^($qre)$ ]]", "true"),
    m("rbnodes", L, "a readback with another node count kept", "[[ $n =~ ^$nn(-$nn)?$ ]]", "[[ $n =~ ^[0-9]+(-[0-9]+)?$ ]]"),
    m("rbtime", L, "a readback with another time limit kept", '[ "$t" = "$tl" ]; then', "true; then"),
    m("rbacct", L, "a readback on another account kept", '[ "$a" = m3246_g ] &&', "true &&"),
    m("smokeqos", L, "the smoke also reads back debug and gpu_debug_<letters>", "submit fs4_t0_smoke gpu_debug 2", "submit fs4_t0_smoke 'gpu_debug|debug|gpu_debug_[a-z]+' 2"),
    m("fullqos", L, "the full run reads back regular too", "submit fs4_t0_full gpu_regular 8", "submit fs4_t0_full 'gpu_regular|regular|regular_[0-9]+' 8"),
    m("sbcpu", L, "the bind asks for CPU nodes", "SB=(-A m3246_g -C gpu --gpus-per-node=4", "SB=(-A m3246_g -C cpu --gpus-per-node=4"),
    m("sbacct", L, "the bind charges the CPU account", "SB=(-A m3246_g -C gpu", "SB=(-A m3246 -C gpu"),
    m("sbgpus", L, "the bind asks for no GPUs", "-C gpu --gpus-per-node=4 --exclusive", "-C gpu --exclusive"),
    m("smokesb", L, "the smoke is submitted without the bind", 'submit fs4_t0_smoke gpu_debug 2 00:30:00 "${SB[@]}" -N 2',
      "submit fs4_t0_smoke gpu_debug 2 00:30:00 -N 2"),
    m("fullsb", L, "the full run is submitted without the bind", 'submit fs4_t0_full gpu_regular 8 00:45:00 "${SB[@]}" -N 8',
      "submit fs4_t0_full gpu_regular 8 00:45:00 -N 8"),
    m("lanesenv", L, "T0_LANES not passed through env -i", 'PATH="$JPATH" T0_LANES="$LANES" sbatch', 'PATH="$JPATH" sbatch'),
    m("fullwant", L, "the full job told the GO is regular", '"$OUT" 4.0 gpu_regular 00:45:00', '"$OUT" 4.0 regular 00:45:00'),
    m("scancel", L, "a mismatched job not cancelled", 'if scancel "$id"; then sc=0;', 'if true; then sc=0;'),
    m("scancelrc", L, "a failed scancel reported as cancelled", '[ "$sc" = 0 ] || stop 5', 'true || stop 5'),
    m("rbfeat", L, "a readback with any Features kept", '[[ $f =~ $FRE ]] &&', 'true &&'),
    m("rbfeatgpu", L, "A2 reverted: Features must be exactly gpu (Perlmutter prints gpu&a100)", '[[ $f =~ $FRE ]] &&', '[ "$f" = gpu ] &&'),
    m("rbfeatre", L, "the Features pattern unanchored at the end", "FRE='^gpu(&a100)?$'", "FRE='^gpu(&a100)?'"),
    m("qsmoke", L, "the smoke submits without the quota gate", 'quota_ok "$SMOKE_NEED_B" "$SMOKE_NEED_I"\n', ''),
    m("qfull", L, "the full run submits without the quota gate", 'quota_ok "$FULL_NEED_B" "$FULL_NEED_I"\n', ''),
    m("qpct", L, "the quota limit 90% raised to 100%", "QUOTA_PCT=90 ", "QUOTA_PCT=100"),
    m("qinode", L, "the inode half of the quota gate dropped", " and 100 * (ui + ni) <= pct * qi", ""),
    m("qulp", L, "used counted without its display unit", "ub, qb, ui, qi = su[0] + su[1],", "ub, qb, ui, qi = su[0],"),
    m("qrows", L, "two pscratch rows read as one", "if len(ps) != 1:", "if len(ps) < 1:"),
    m("qsrc", L, "a failed showquota read as a pass", '[ "$rc" = 0 ] || stop 6 "showquota exited $rc"', 'true'),
    ("qunit", L, "an unknown byte unit read as bytes (read5: runnable, the map falls back to 1)",
     (('(B|KiB|MiB|GiB|TiB|PiB)" + c + num + "(B|KiB|MiB|GiB|TiB|PiB)"', '([A-Za-z]+)" + c + num + "([A-Za-z]+)"'),
      ("* units[u], q * units[u]", "* units.get(u, 1), q * units.get(u, 1)"))),
    # read4 / read5 (A2)
    m("qstrict", L, "read4: an inclusive 90% made strict (equality over)", "100 * (ub + nb) <= pct * qb", "100 * (ub + nb) < pct * qb"),
    m("qstderr", L, "director 12-17: showquota's stderr never read (a table on stderr alone refused)",
      'out, err = stream(opath, "stdout"), stream(epath, "stderr")', 'out, err = stream(opath, "stdout"), []'),
    m("qmerge", L, "read6: showquota captured 2>&1 (a stderr write can splice into a stdout cell)",
      'if showquota > "$T/showquota.out" 2> "$T/showquota.err"; then',
      ': > "$T/showquota.err"; if showquota > "$T/showquota.out" 2>&1; then'),
    m("qboth", L, "read6: a table on both streams accepted (stderr's taken)", "if len(has) != 1: no(", "if len(has) < 1: no("),
    m("qindent", L, "read6: an indented table line outside the table not seen", 'return l.lstrip(" ").startswith(("|", "+"))',
      'return l.startswith(("|", "+"))'),
    m("nocase", L, "read6: an inherited BASHOPTS=nocasematch left on", "shopt -u nocasematch nocaseglob", ":"),
    m("qbytes", L, "read4: bytes outside printable ASCII accepted in showquota",
      'if any(not (32 <= c < 127 or c == 10) for c in bytearray(raw)): no("showquota', 'if False: no("showquota'),
    m("qhead", L, "read4: two header lines accepted (the first taken)", "if len(hs) != 1:", "if len(hs) < 1:"),
    m("qcells", L, "read4: a row may run past its last cell (end anchor dropped, groups kept)", r'c + pc + "\\s*\\|$")',
      r'c + pc + "\\s*\\|")'),
    m("qrange", L, "read4: figures of any length accepted", r'num = r"(0|[1-9][0-9]{0,5})(?:\.([0-9]{1,4}))?"',
      r'num = r"([0-9]+)(?:\.([0-9]+))?"'),
    m("qagree", L, "read4: percents not checked against their figures", "if not (agrees(su, sq, spc) and agrees(iu, iq, ipc)):",
      "if False:"),
    m("qpyrc", L, "read4: the parser's exit not the gate (read5: a valid if)", '"$QUOTA_PCT" 2>&1); then rc=0; else rc=$?; fi',
      '"$QUOTA_PCT" 2>&1); then rc=0; else rc=0; fi'),
    m("qbig", L, "read4: showquota output of any size read", "if len(raw) > 65536: no(", "if False: no("),
    m("qoutside", L, "read5: a table line outside the one table accepted", "if (i < h - 1 or i > e) and tabled(l):",
      "if False:"),
    m("qclose", L, "read5: no closing border required", "if e >= len(lines): no(", "if False: no("),
    m("qborder", L, "read5: no border line above the header required", "or not border.match(lines[h - 1]) or", "or"),
    m("rbscrc", L, "read4: scontrol's exit not checked", '[ "$src" = 0 ] && [ "$prc" = 0 ]', '[ "$prc" = 0 ]'),
    m("rbone", L, "read4: a doubled readback key accepted (the first copy taken)",
      "bad = [k for k in K if len(seen[k]) != 1]", "bad = [k for k in K if len(seen[k]) < 1]"),
    m("rbstdout", L, "read5: scontrol's stderr parsed with its stdout", '> "$T/scontrol.out" 2> "$T/scontrol.err"',
      '> "$T/scontrol.out" 2>&1'),
    m("rbbytes", L, "read5: bytes outside printable ASCII accepted in the readback",
      'if any(not (32 <= c < 127 or c == 10) for c in bytearray(raw)):\n    print("readback', 'if False:\n    print("readback'),
    m("rbscancele", L, "read5: scancel's status taken outside an if (bash -e exits before STOP 5)",
      'if scancel "$id"; then sc=0; else sc=$?; fi', 'scancel "$id"; sc=$?'),
    m("smokecap", L, "the smoke's CAP moved", '"$OUT" 0.60 "$F0B"', '"$OUT" 0.90 "$F0B"'),
    m("smokelog", L, "a smoke over an existing log-smoke or log-full", 'for p in log-smoke log-full; do [ ! -e "$OUT/$p" ] ||',
      "for p in log-smoke log-full; do true ||"),
    m("fullnodes", L, "the full run's sbatch asks for 9 nodes", '-N 8 -q regular --time=00:45:00 --job-name=fs4_t0_full',
      '-N 9 -q regular --time=00:45:00 --job-name=fs4_t0_full'),
    m("fullcap", L, "the full run's CAP moved", '"$OUT" 4.0 gpu_regular 00:45:00', '"$OUT" 8.0 gpu_regular 00:45:00'),
    m("fullread", L, "a full run after a smoke with READOUT other than 0",
      '[ "$(cat "$OUT/log-smoke/READOUT" 2> /dev/null)" = 0 ] ||', "true ||"),
    m("fulldone", L, "a full run after a smoke that did not end 16 of 16",
      'grep -q "\\"tasks\\": $SMOKE_TASKS, \\"ended\\": $SMOKE_TASKS, \\"rc\\": 0" "$OUT/log-smoke/DONE" 2> /dev/null ||',
      "true ||"),
    m("fullstop", L, "a full run after a smoke that left STOP or FAILED",
      'for s in STOP FAILED; do [ ! -e "$OUT/log-smoke/$s" ] ||', "for s in STOP FAILED; do true ||"),
    ("nobrace", L, "the body not one { ...; exit; } group: a child that reads stdin eats the script",
     (("{\nset -u\n", "set -u\n"), ("exec < /dev/null\n", ""), ("exit\n}\n", "exit\n"))),
    # the fetch
    m("frecords", F, "sacct with other than one record accepted",
      "[ \"$(printf '%s\\n' \"$s\" | awk 'END { print NR }')\" = 1 ] || stop 3 \"sacct shows",
      'true || stop 3 "sacct shows'),
    m("fjobname", F, "a job of another name fetched", '[ "$jid" = "$JOB" ] && [ "$jn" = "fs4_t0_$KIND" ] ||',
      '[ "$jid" = "$JOB" ] ||'),
    m("fjobid", F, "a record of another job id fetched", '[ "$jid" = "$JOB" ] && [ "$jn" = "fs4_t0_$KIND" ] ||',
      '[ "$jn" = "fs4_t0_$KIND" ] ||'),
    m("fended", F, "a running job fetched", "PENDING|RUNNING|REQUEUED|", "REQUEUED|"),
    m("flink", F, "a linked file tarred", '[ -f "$p" ] && [ ! -L "$p" ] && f+=("$p")', '[ -f "$p" ] && f+=("$p")'),
    m("ftarrcline", F, "tar_rc=0 printed whatever tar returned", 'echo "tar_rc=$?" >&2', 'echo "tar_rc=0" >&2'),
    m("fsaid", F, "the fetch count off by one", 'echo "== fetch ${#f[@]} files" >&2',
      'echo "== fetch $(( ${#f[@]} + 1 )) files" >&2'),
    m("fnames", F, "the file names written to stdout, into the tar stream", "printf '%s\\n' \"${f[@]}\" >&2",
      "printf '%s\\n' \"${f[@]}\""),
    m("finjob", F, "the fetch runs inside a job", '[ -z "${SLURM_JOB_ID-}" ] || stop 3 "inside a job"', ":"),
    # the generator
    m("gclosure", G, "a closure module left unbound", '"uq_math", "xsec_nd"]', '"uq_math"]'),
    m("gtier3", G, "tier3's ratio-relocation.json left unbound",
      '"nd-unfolding/s5c_unfold.py", f"{STEP4}/t0-fix/ratio-relocation.json"]', '"nd-unfolding/s5c_unfold.py"]'),
    m("grender", G, "the launcher left unrendered", "    return render_power.apply(out)", "    return out"),
    m("gfromhead", G, "the pins taken from HEAD, not step-A's M", 'f"{STEP_A_M}:{rel}"', 'f"HEAD:{rel}"'),
    m("gcheck", G, "--check passes on drift", "        return 1 if drift else 0", "        return 0"),
]


def sh(cmd, cwd, **kw):
    return subprocess.run(cmd, cwd=cwd, stdin=subprocess.DEVNULL, capture_output=True, text=True, **kw)


def failed_tests(out):
    return sorted(set(re.findall(r"^(?:FAIL|ERROR): (test_\w+)", out, re.M)))


def run_tests(pkg, env, out=None):
    t = time.monotonic()
    r = sh(["nice", "-n", "19", sys.executable, "-B", f"{TESTS}.py"], pkg, env=env)
    if out is not None:
        out.append(r.stdout + r.stderr)
    return r.returncode, failed_tests(r.stdout + r.stderr), round(time.monotonic() - t, 1)


POWER_SKIP = "power predicate refuses"
CENSUS_CODE = f"""
import json, os, sys, unittest
sys.path.insert(0, sys.argv[1])
import {TESTS} as t
def flat(x):
    return [x] if isinstance(x, unittest.TestCase) else [c for y in x for c in flat(y)]
suite = unittest.defaultTestLoader.loadTestsFromModule(t)
n = len(flat(suite))
with open(os.devnull, "w") as dn:
    sys.stdout = dn
    r = unittest.TextTestRunner(stream=dn, verbosity=0).run(suite)
    sys.stdout = sys.__stdout__
print(json.dumps({{"loader": n, "skipped": sorted([c.id(), str(m)] for c, m in r.skipped), "ok": r.wasSuccessful()}}))
"""


def census(pkg, env):
    """{"loader": N, "skipped": {(test id, reason)}} for the tests in pkg, or None if they failed."""
    r = sh(["nice", "-n", "19", sys.executable, "-B", "-c", CENSUS_CODE, str(pkg)], pkg, env=env)
    try:
        d = json.loads(r.stdout.strip().splitlines()[-1])
    except (IndexError, ValueError):
        return None
    if r.returncode or not d["ok"]:
        return None
    return {"loader": d["loader"], "skipped": {tuple(x) for x in d["skipped"]}}


def baseline_gate(direct_out, copy, live, linux):
    """None when the baseline is a real one; else why it is BAD."""
    if copy is None or live is None:
        return f"the census failed (clone {copy is not None}, live {live is not None})"
    ran = re.findall(r"(?m)^Ran (\d+) tests? in ", direct_out)
    if len(ran) != 1 or int(ran[0]) != copy["loader"]:
        return f"the direct run ran {ran} tests, the loader finds {copy['loader']}"
    power = sorted(t for t, msg in copy["skipped"] | live["skipped"] if POWER_SKIP in msg)
    if power:
        return f"{len(power)} test(s) skip on the power predicate: {power[:3]}"
    if copy["skipped"] != live["skipped"]:
        return (f"the clone's skips differ from the live tree's: extra {sorted(copy['skipped'] - live['skipped'])[:3]}, "
                f"missing {sorted(live['skipped'] - copy['skipped'])[:3]}")
    if linux and copy["skipped"]:
        return f"{len(copy['skipped'])} test(s) skip on Linux: {sorted(copy['skipped'])[:3]}"
    return None


def reset(clone, head):
    for cmd in (["git", "checkout", "-q", "-f", "--detach", head], ["git", "clean", "-q", "-fdx", "--", REL]):
        r = sh(cmd, clone)
        if r.returncode:
            raise SystemExit(f"REFUSED: {' '.join(cmd)}: {r.stderr.strip()}")


_ids = [x[0] for x in MUTANTS]
assert len(_ids) == len(set(_ids)), sorted({i for i in _ids if _ids.count(i) > 1})


def run(head, only, baseline_only, base, linux):
    clone = base / "clone"
    r = sh(["git", "clone", "-q", "--shared", "--no-checkout", str(REPO), str(clone)], base)
    if r.returncode:
        raise SystemExit(f"REFUSED: clone: {r.stderr.strip()}")
    env = {**os.environ, "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "MKL_NUM_THREADS": "1",
           "PYTHONDONTWRITEBYTECODE": "1"}
    pkg = clone / REL
    reset(clone, head)
    out = []
    rc, failed, secs = run_tests(pkg, env, out)
    print(f"baseline head={head} rc={rc} failed={failed} seconds={secs}", flush=True)
    if rc != 0:
        print("BASELINE FAILED: no mutant is run")
        return 2
    live, copy = census(HERE, env), census(pkg, env)
    print(f"baseline census: clone {None if copy is None else (copy['loader'], sorted(copy['skipped']))}, "
          f"live {None if live is None else (live['loader'], sorted(live['skipped']))}", flush=True)
    bad = baseline_gate(out[0], copy, live, linux)
    if bad:
        print(f"BASELINE BAD: {bad}: no mutant is run")
        return 2
    print("BASELINE PASS", flush=True)
    if baseline_only:
        return 0
    killed = survived = invalid = undone = 0
    for mid, target, what, edits in MUTANTS:
        if only and mid not in only:
            continue
        reset(clone, head)
        f = pkg / target
        src = f.read_text()
        at_head = src
        counts = [src.count(old) for old, _ in edits]
        if counts != [1] * len(edits):
            print(f"{mid}\tINVALID\tits texts occur {counts} times in {target}\t{what}", flush=True)
            invalid += 1
            continue
        for old, new in edits:
            src = src.replace(old, new)
        f.write_text(src)
        w = sh([sys.executable, "-B", G], pkg, env=env)
        if w.returncode:
            print(f"{mid}\tINVALID\tthe generator refused (rc {w.returncode}): {(w.stdout + w.stderr).strip()[-200:]}"
                  f"\t{what}", flush=True)
            invalid += 1
            continue
        if f.read_text() == at_head:
            print(f"{mid}\tUNDONE\tthe generator rewrote {target} back to its bytes at the head\t{what}", flush=True)
            undone += 1
            continue
        rc, failed, secs = run_tests(pkg, env)
        verdict = "KILLED" if rc else "SURVIVED"
        killed += rc != 0
        survived += rc == 0
        print(f"{mid}\t{verdict}\trc={rc} by={','.join(failed) or '-'} seconds={secs}\t{target}: {what}", flush=True)
    reset(clone, head)
    print(f"mutants: {killed} killed, {survived} survived, {invalid} invalid, {undone} undone, "
          f"of {killed + survived + invalid + undone}")
    return 0 if survived == 0 and invalid == 0 and undone == 0 else 3


def main(argv=None):
    ap = argparse.ArgumentParser(allow_abbrev=False)
    ap.add_argument("--head", required=True)
    ap.add_argument("--only", default="")
    ap.add_argument("--baseline-only", action="store_true")
    a = ap.parse_args(argv)
    if not re.fullmatch(r"[0-9a-f]{40}", a.head):
        raise SystemExit("REFUSED: --head is not a 40-hex commit")
    only = {x for x in a.only.split(",") if x}
    unknown = only - set(_ids)
    if unknown:
        raise SystemExit(f"REFUSED: unknown mutant ids {sorted(unknown)}")
    base = Path(tempfile.mkdtemp(prefix="mut-t0-")).resolve()
    try:
        if base == REPO or REPO in base.parents:
            raise SystemExit("REFUSED: the clone must be outside the live tree")
        return run(a.head, only, a.baseline_only, base, sys.platform.startswith("linux"))
    finally:
        shutil.rmtree(base, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
