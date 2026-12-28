"""Mutants of the fs4 T1 fleet driver (fs4-t1-fleet-20261220; derived from fs4-t0-fleet-20261214/mutants_t0_fleet.py),
on a COPY: one shared clone (``git clone --shared``) of a committed head in a private temporary directory, never the
live tree, checked out SPARSE (DIR-RULING-SPARSE-TEMP-CLONES-1220: only the package and the committed receipts the tests
read; every bound file is read from git objects at DEPLOY_M, never from the checkout).

    python3 -B mutants_t1_fleet.py --head SHA [--only ID,...] [--baseline-only] [--shard I/N]

Run it with an interpreter that has numpy (the Login tests generate a real queue with fs4_t1_queue.py at M): on the
fleet, /Users/josephbailey/miniconda3/bin/python3, never the bare python3. It is a run over 2 minutes: an ops slot GO
first, with START and END rows (FC1-FC4).

Each mutant edits one of the package's scripts in the clone, regenerates the package
there (``make_t1_fleet.py``, so a changed login or fetch reaches the launcher's SL_SHA/SF_SHA and only behaviour can kill
it) and runs test_t1_fleet.py. The baseline (no mutant) must pass first. A mutant is KILLED when a named test fails (its
run stops there), INVALID when the run fails without one (a timeout, an import error), when one of its texts does not occur exactly once or the generator refuses, UNDONE when the regenerated target is its
bytes at the head again (the generator rewrote the mutation away, so the tests saw nothing), and SURVIVED when the tests
pass. Exit 0 only if every mutant is killed; 2 on a failed or BAD baseline; 3 if any mutant survived, was invalid or
undone.

The baseline is BAD (DIR-RULING-POWER-SKIP-20261214) when the direct run of test_t1_fleet.py runs a different number of
tests than unittest's loader finds, when the clone's skips (test id and reason) differ from the live tree's, when any
test skips on the fleet power predicate, or, on Linux, when any test skips at all (the Login and Fetch classes are
Linux-only, and a skipped class would leave every login and fetch mutant alive for no reason). A skipped test passes,
so such a baseline proves nothing. --baseline-only stops after the baseline (exit 0 on PASS).

The clone's temporary directory is removed in a finally, whatever the outcome (a BASELINE stop included).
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
ENS = HERE.parent.relative_to(REPO).as_posix()
C, L, F, G = "connect_fs4_t1.sh", "login_t1.sh", "fetch_t1.sh", "make_t1_fleet.py"
B, K = "putback_t1.sh", "putback_pack.py"
TESTS = "test_t1_fleet"
#: the test classes each target's mutants run (the baseline runs the whole module). A login or fetch mutant can be seen
#: only by the classes that run that script (the Launcher sends it as bytes, regenerated into SL_SHA/SF_SHA); a
#: connect mutant only by the Launcher's; Generator always runs (it checks the regenerated package). The generator's
#: mutants run every class.
CLASSES = {C: ("Generator", "Launcher"), L: ("Generator", "Login"), F: ("Generator", "Fetch"),
           B: ("Generator", "Putback"), K: ("Launcher", "Putback"),
           G: ("Generator", "Bound", "Cone", "Launcher", "Login", "Fetch", "Putback")}
#: the sparse checkout: the package, the receipts test_t1_fleet.py reads from the tree (REAL_READBACK, REAL_DEPS,
#: REAL_SHOWQUOTA) and fleet-power (fleet_test_support, render_power). Everything else comes from git objects.
SPARSE = [REL, f"{ENS}/fs4-t0-fleet-20261214/receipts/full-20261220T040152Z",
          f"{ENS}/arrays-a-run-20261211/fetch-20261211T051000Z",
          "docs/orchestration/state/v2-20261130/eavail139/binding3/receipts/submit-20261212-p3",
          "docs/orchestration/fleet-power",
          # the readout's job itself, run by the tests of aside-readout, and what its queue is made from
          "nd-unfolding", f"{ENS}/fix-study-20261209/step3/rerun", f"{ENS}/fix-study-20261209/step4/t0-fix", f"{ENS}/ll5d-package/newpins-20261208",
          *(f"docs/orchestration/state/{x}" for x in (
              "measurement-paper/5d-community-20261024/fd/receipts-stab-a1r", "measurement-paper/5d-community-20261024/fd/stab",
              "measurement-paper/5d-design-20261023/stage0", "s5c", "s5e", "s5n", "s5p/ratios"))]


def m(mid, target, what, old, new):
    return (mid, target, what, ((old, new),))


#: Left out as EQUIVALENT (T0's run 1, 2026-12-14, mutants-run1.txt, carried over: no test can tell them apart):
#: - the power predicate's rows: the generator re-renders the power block, so such a mutant is UNDONE
#: - "a login that binds no file accepted" ([ "$np" -gt 0 ]): an empty SUMS block reaches the loop as one empty row,
#:   refused as a malformed bound row first
#: - "fewer bound files OK than bound" and "fewer queue files OK than listed": sha256sum --strict -c exits non-zero
#:   unless every row is OK
#: (id, file, what it breaks, ((old, new), ...)): each old occurs exactly once in its file
MUTANTS = [
    # the launcher: refusals before any contact
    m("tokfam", C, "a token of another mode's family accepted",
      '[[ "$TOKEN" =~ ^ACK-COV2D-FS4T1${FAM}-[0-9]{8}T[0-9]{6}Z$ ]]', '[[ "$TOKEN" =~ ^ACK-COV2D-FS4T1[A-Z]+-[0-9]{8}T[0-9]{6}Z$ ]]'),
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
    m("famname", C, "a window whose families do not name the jobs accepted", 'case ",$fams," in *",$jn,"*) ;;',
      'case ",$fams," in *) ;;'),
    m("famall", C, "only the first job of the set looked for in the window's families", "  for jn in $JOBN; do",
      "  for jn in ${JOBN%% *}; do"),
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
    # the launcher: t1-go (LR's rulings 1 and 3, 2026-12-20)
    m("godirty", C, "a t1-go.txt with an uncommitted change accepted", '[ -z "$dirty" ] ||', "true ||"),
    m("gom", C, "a t1-go.txt for another M accepted", '[ "$gm" = "$M" ] ||', "true ||"),
    m("gostep33", C, "a step_left over the ceiling accepted", '-v c="$gc" \'BEGIN { exit !(s > 0 && s <= c) }\'',
      '-v c="$gc" \'BEGIN { exit !(s > 0 && s <= c + 1) }\''),
    m("gostep0", C, "a step_left of 0 accepted", '-v c="$gc" \'BEGIN { exit !(s > 0 && s <= c) }\'',
      '-v c="$gc" \'BEGIN { exit !(s >= 0 && s <= c) }\''),
    m("goceil", C, "a t1-go.txt with another ceiling accepted", '\\nceiling=(40) ', '\\nceiling=([0-9]+) '),
    m("goceil38", C, "erratum 7's ceilings accepted", '\\nceiling=(40) ', '\\nceiling=(32|38|40) '),
    m("gotl", C, "a t1-go.txt with another TimeLimit accepted", '\\nrun_tl=(00:45:00)', '\\nrun_tl=([0-9:]+)'),
    m("gogate", C, "a t1-go.txt with another gate line accepted", '\\ngate=T1-ERRATUM-8\\n', '\\ngate=[A-Z0-9-]+\\n'),
    m("got0", C, "t1-go's T0 root and sha256 not checked against the login snapshot's",
      '[ "$sv" = "T0OUT=$gt"$\'\\n\'"T0M_SHA=$gmh"$\'\\n\'"T0R_SHA=$grh" ] ||', "true ||"),
    m("got0swap", C, "t1-go's two T0 sha256 accepted swapped",
      '"T0M_SHA=$gmh"$\'\\n\'"T0R_SHA=$grh" ] ||', '"T0M_SHA=$grh"$\'\\n\'"T0R_SHA=$gmh" ] || [ "$sv" = "T0OUT=$gt"$\'\\n\'"T0M_SHA=$gmh"$\'\\n\'"T0R_SHA=$grh" ] ||'),
    m("gofbmain", C, "the main submit accepts a t1-go.txt with the fallback lines",
      '[ -z "$gfb" ] || { echo "REFUSED: t1-go: the main submit', 'true || { echo "REFUSED: t1-go: the main submit'),
    m("gofbneed", C, "submit-fallback without the fallback lines accepted (refused later, for another reason)",
      '[ -n "$gfb" ] || { echo', 'true || { echo'),
    m("gofbdotdot", C, "a main_receipt= path with . or .. accepted",
      'case "/$gr/" in */../*|*/./*|*//*) echo', 'case "/$gr/" in */nonesuch/*) echo'),
    m("gofbpass", C, 'a main fetch whose count disagrees accepted', '[ "${BASH_REMATCH[1]}" = "${BASH_REMATCH[2]}" ] \\\n      || { echo "REFUSED: t1-go: the main fetch\'s',
      'true \\\n      || { echo "REFUSED: t1-go: the main fetch\'s'),
    m("gofbssh", C, 'a main fetch whose ssh failed accepted', 'ssh_rc=0\\ tar_rc_lines=1\\ tar_rc0=1\\ fetch_said=([0-9]+)\\ tar_members=([0-9]+)$ ]] && [ "${BASH_REMATCH[1]}" = "${BASH_REMATCH[2]}" ] \\\n      || { echo "REFUSED: t1-go: the main fetch\'s',
      'ssh_rc=[0-9]+\\ tar_rc_lines=1\\ tar_rc0=1\\ fetch_said=([0-9]+)\\ tar_members=([0-9]+)$ ]] && [ "${BASH_REMATCH[1]}" = "${BASH_REMATCH[2]}" ] \\\n      || { echo "REFUSED: t1-go: the main fetch\'s'),
    # the launcher: the second pilot's receipt (T1 erratum 8, section 4)
    m("gppass", C, 'a pilot fetch whose count disagrees accepted', '[ "${BASH_REMATCH[1]}" = "${BASH_REMATCH[2]}" ] \\\n    || { echo "REFUSED: t1-go: the pilot fetch\'s',
      'true \\\n    || { echo "REFUSED: t1-go: the pilot fetch\'s'),
    m("gptar", C, 'a pilot fetch whose tar failed accepted', 'tar_rc0=1\\ fetch_said=([0-9]+)\\ tar_members=([0-9]+)$ ]] && [ "${BASH_REMATCH[1]}" = "${BASH_REMATCH[2]}" ] \\\n    || { echo "REFUSED: t1-go: the pilot fetch\'s',
      'tar_rc0=[01]\\ fetch_said=([0-9]+)\\ tar_members=([0-9]+)$ ]] && [ "${BASH_REMATCH[1]}" = "${BASH_REMATCH[2]}" ] \\\n    || { echo "REFUSED: t1-go: the pilot fetch\'s'),
    m("gpdeleted", C, 'a pilot that never cleaned up accepted', '"$GIT" -C "$top" cat-file -e "HEAD:$gp/root/records/DELETED" 2> /dev/null ||',
      'true ||'),
    m("gpunfinished", C, 'a pilot with a row not finished accepted', 'ok = d["schema"] == "fs4-t1-pilot/2" and d["tasks"] == 5 and d["not_finished"] == [] and d["tasks_over_declared_peak"] == []',
      'ok = d["schema"] == "fs4-t1-pilot/2" and d["tasks"] == 5 and d["tasks_over_declared_peak"] == []'),
    m("gpover", C, 'a pilot over a declared peak accepted', 'ok = d["schema"] == "fs4-t1-pilot/2" and d["tasks"] == 5 and d["not_finished"] == [] and d["tasks_over_declared_peak"] == []',
      'ok = d["schema"] == "fs4-t1-pilot/2" and d["tasks"] == 5 and d["not_finished"] == []'),
    m("gptasks", C, 'a pilot of fewer rows accepted', 'ok = d["schema"] == "fs4-t1-pilot/2" and d["tasks"] == 5 and d["not_finished"] == [] and d["tasks_over_declared_peak"] == []',
      'ok = d["schema"] == "fs4-t1-pilot/2" and d["not_finished"] == [] and d["tasks_over_declared_peak"] == []'),
    m("gpschema", C, 'a REPORT of another schema accepted', 'ok = d["schema"] == "fs4-t1-pilot/2" and d["tasks"] == 5 and d["not_finished"] == [] and d["tasks_over_declared_peak"] == []',
      'ok = d["tasks"] == 5 and d["not_finished"] == [] and d["tasks_over_declared_peak"] == []'),
    m("gpline", C, "a TimeLimit the pilot's REPORT does not give accepted", '[ "$pt" = "$gtl" ] ||',
      'true ||'),
    m("gpanyline", C, "a REPORT whose line is a STOP accepted", 'if ok and d["line"] == "run jobs of 0:45" else', "if ok else"),
    m("gpdots", C, 'a pilot_receipt= with .. accepted', 'case "/$gp/" in */../*|',
      'case "/$gp/" in '),
    m("gofbreadout", C, "a main set with READOUT other than 0 accepted", '[ "$ro" = 0 ] ||', "true ||"),
    m("gofbdone", C, "a main set without its DONEs accepted",
      '"$GIT" -C "$top" cat-file -e "HEAD:$gr/root/$l/DONE" 2> /dev/null ||', "true ||"),
    m("gofbdonelist", C, "run job 3's DONE not required", "for l in log-prep log-run-0 log-run-1 log-run-2 log-run-3; do",
      "for l in log-prep log-run-0 log-run-1 log-run-2; do"),
    m("gofbstop", C, "a main set that left STOP or FAILED accepted", '[ -z "$ns" ] ||', "true ||"),
    m("gofbstopdeep", C, "only a log's top STOP/FAILED seen (a node's missed)", "\\/(.*\\/)?(STOP|FAILED)$/",
      "\\/(STOP|FAILED)$/"),
    m("gostepsend", C, 'the step_left not sent to the login', 'bash -s $MODE $M $STEP $RTL" ;; esac',
      'bash -s $MODE $M $RTL" ;; esac'),
    m("gotlsend", C, 'the TimeLimit not sent to the login', 'bash -s $MODE $M $STEP $RTL" ;; esac',
      'bash -s $MODE $M $STEP" ;; esac'),
    m("pbnotar", C, 'the put-back sent without its files', '"$HERE/putback_pack.py" "$ATHOME" "$ROOT" >> "$SNAP" ||',
      '"$HERE/putback_pack.py" "$ATHOME" "$ROOT" > /dev/null ||'),
    m("pbrc", C, 'a failed pack sent all the same', '|| { echo "REFUSED: putback: the files at home are not the copy receipt\'s"; exit 7; }',
      '|| true'),
    m("fpmember", C, "any member accepted in the pilot's tar", 'MRE="^(records/[A-Za-z0-9_.-]+|',
      'MRE="^(.+|'),
    m("checkonly", C, "--check-only connects", '[ "$FLAG" = --check-only ] && { echo "check-only: no connect made"; exit 0; }',
      ':'),
    m("stepcert", C, "the step does not recheck the cert", '[ "$lft" -ge $(( wall + 300 )) ]; }; then',
      '[ "$lft" -ge 0 ]; }; then'),
    m("steprc", C, "a failed step exits 0", '[ "$MODE" = fetch ] || exit "$rc"', '[ "$MODE" = fetch ] || exit 0'),
    # the launcher: the fetch's pass check
    m("cfidsre", C, "fetch ids that are not a comma list of job ids sent (infra-247 2026-12-20)",
      '[[ "$IDS" =~ ^[1-9][0-9]{0,11}(,[1-9][0-9]{0,11})*$ ]] ||', "true ||"),
    m("cfidsn", C, "a fetch with the wrong number of ids for its set sent", '[ "${#ida[@]}" = "$NIDS" ] ||', "true ||"),
    m("cfidsorder", C, "fetch ids out of submission order sent", '[ "${ida[$k]}" -gt "${ida[$((k-1))]}" ] ||', "true ||"),
    m("csincere", C, "a fetch since that is not the receipt's YYYY-MM-DDTHH:MM:SSZ sent",
      '[[ "$SINCE" =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$ ]] ||', "true ||"),
    m("cfidsfb", C, "a fallback fetch held to the main set's six ids", 'fallback) FAM=FETCHFB; NIDS=2 ;;',
      'fallback) FAM=FETCHFB; NIDS=6 ;;'),
    m("cvone", C, "a fetch with no or two chain-verdict: lines passes (LR's ruling 1b)", '[ "$cvn" = 1 ] ||', "true ||"),
    m("cvrecord", C, "the chain verdict not recorded",
      "/usr/bin/grep '^chain-verdict: ' \"$OUT/fetch.err.txt\" > \"$OUT/chain-verdict.txt\"", ": > \"$OUT/chain-verdict.txt\""),
    m("fsshrc", C, "a fetch whose ssh failed passes", '{ [ "$rc" = 0 ] && [ "$trc" = 0 ]', '{ [ "$trc" = 0 ]'),
    m("ftarrc", C, "a fetch with two tar_rc= lines passes", '[ "$nl" = 1 ] && [ "$t0" = 1 ]', '[ "$t0" -ge 1 ]'),
    m("fcount", C, "a fetch whose count disagrees with the tar passes", '[ "$said" = "$nm" ] && [ "$nm" -gt 0 ]',
      '[ "$nm" -gt 0 ]'),
    m("fmember", C, "a tar member off the fixed list unpacked", '[[ "$mb" =~ $MRE ]] && case', "case"),
    m("fdotdot", C, "a tar member with .. unpacked", 'case "/$mb/" in */../*|*/./*) false ;;',
      'case "/$mb/" in */nonesuch/*) false ;;'),
    m("fkind", C, "the other set's read/ files unpacked", "read/(products-$SETN[.]tsv|fs4t1-(manifest|readout)-$SETN[.]json)",
      "read/(products-[a-z]+[.]tsv|fs4t1-(manifest|readout)-[a-z]+[.]json)"),
    m("frunk", C, "a log-run-<two digits> member unpacked", "log-(prep|run-[0-9]|", "log-(prep|run-[0-9]+|"),
    m("fdepth", C, "a log member three deep unpacked", "[A-Za-z0-9_.-]+(/[A-Za-z0-9_.-]+)?|charge", "[A-Za-z0-9_./-]+|charge"),
    m("fregular", C, "a tar member that is not a regular file unpacked", '[ "$ty" = - ] ||', "true ||"),
    m("preflight", C, "the gates line not written to preflight.txt", "printf '%s\\n' \"$GATES\" > \"$OUT/preflight.txt\"", ":"),
    m("tarname", C, "the fetch's tar written under a name git carries", '[ "$x" = fetch ] && so=fetch.out', ":"),
    m("renames", C, "root/ members named *.out|*.err|*.log left as names git drops", "    *.out|*.err|*.log)\n",
      "    *.nonesuch)\n"),
    m("clash", C, "a renamed member overwrites a member of that name", '[ ! -e "$OUT/root/$mb.txt" ] && [ ! -L "$OUT/root/$mb.txt" ] ||',
      "true ||"),
    # the login: deploy, queue, cov2d
    m("bhead", L, "a deploy not at M accepted", '[ "$h" = "$M" ] ||', "true ||"),
    m("bclean", L, "a dirty deploy accepted", '[ -z "$st" ] || stop 9', "true || stop 9"),
    m("bsums", L, "the bound files' sums not checked", 'ok=$(cd "$D" && sha256sum --strict -c "$T/bound.sha256" 2>&1) ||',
      'ok=$(cd "$D" && sha256sum --strict -c "$T/bound.sha256" 2>&1; true) ||'),
    m("qcount", L, "a queue sums file of another length accepted", '[ "$n" = "$QN" ] || stop 4 "fs4_t1_queue.sha256 lists',
      'true || stop 4 "fs4_t1_queue.sha256 lists'),
    m("qsums", L, "the queue's sums not checked",
      'ok=$(cd "$OUT" && sha256sum --strict -c "$D/nd-unfolding/fs4_t1_queue.sha256" 2>&1) ||',
      'ok=$(cd "$OUT" && sha256sum --strict -c "$D/nd-unfolding/fs4_t1_queue.sha256" 2>&1; true) ||'),
    m("qrc", L, "a failed fs4_t1_queue.py accepted", '[ "$qrc" = 0 ] ||', "true ||"),
    m("inpins", L, "an input off its pin accepted", "    if g != w: sys.exit(4)", "    if False: sys.exit(4)"),
    m("inlink", L, 'an input pin read through a link', '    fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW | os.O_NOATIME); h = hashlib.sha256()\n',
      '    fd = os.open(p, os.O_RDONLY | os.O_NOATIME); h = hashlib.sha256()\n'),
    m("ancestor", L, "an M not on origin/main deployed", 'git -C "$D" merge-base --is-ancestor "$M" origin/main ||',
      "true ||"),
    m("pignrc", L, "a failed status --ignored counted as 0 (the piped form)",
      'pi=$(git -C "$D" --no-optional-locks status --porcelain --ignored) || stop 9 "git status --ignored in the deploy"',
      'pi=$(git -C "$D" --no-optional-locks status --porcelain --ignored; true) || stop 9 "git status --ignored in the deploy"'),
    m("dexists", L, "deploy over an existing deploy", '[ ! -e "$D" ] && [ ! -L "$D" ] ||', 'true ||'),
    m("qexists", L, "queue over an existing root", '[ ! -e "$OUT" ] && [ ! -L "$OUT" ] || stop 3 "$OUT exists"',
      'true || stop 3 "$OUT exists"'),
    m("injob", L, "the login runs inside a job", '[ -z "${SLURM_JOB_ID-}" ] || stop 3 "inside a job"', ":"),
    m("cvstop", L, "an unended cov2d job not refused", '[ -z "$cv" ] || stop 3 "a cov2d job is unended',
      'true || stop 3 "a cov2d job is unended'),
    m("cvfail", L, "a failed sacct read as no cov2d job", 'JobID,JobName,State) || stop 3 "sacct failed"',
      'JobID,JobName,State) || true'),
    m("cvanchor", L, "a job named with cov2d inside, not first, refused", "$2 ~ /^cov2d/", "$2 ~ /cov2d/"),
    m("cvfield", L, "the cov2d name matched on the JobID field", "$2 ~ /^cov2d/", "$1 ~ /^cov2d/"),
    m("cvstate", L, "DEADLINE not counted as ended", '|BOOT_FAIL|DEADLINE)/\' <<< "$sa") \\\n  || stop 3',
      '|BOOT_FAIL)/\' <<< "$sa") \\\n  || stop 3'),
    m("cvwindow", L, "sacct asked for 1 day, not 14", "-S now-14days -u josephrb", "-S now-1days -u josephrb"),
    m("nocase", L, "read6: an inherited BASHOPTS=nocasematch left on", "shopt -u nocasematch nocaseglob", ":"),
    ("nobrace", L, "the body not one { ...; exit; } group: a child that reads stdin eats the script",
     (("{\nset -u\n", "set -u\n"), ("exec < /dev/null\n", ""), ("exit\n}\n", "exit\n"))),
    # the login: STEP_LEFT
    m("steprange41", L, 'a STEP_LEFT over 40 sent to the jobs', 'awk -v s="$STEP" \'BEGIN { exit !(s > 0 && s <= 40) }\'',
      'awk -v s="$STEP" \'BEGIN { exit !(s > 0 && s <= 41) }\''),
    m("steprange0", L, 'a STEP_LEFT of 0 sent to the jobs', 'awk -v s="$STEP" \'BEGIN { exit !(s > 0 && s <= 40) }\'',
      'awk -v s="$STEP" \'BEGIN { exit !(s >= 0 && s <= 40) }\''),
    m("stepre", L, "a STEP_LEFT of any characters awk reads as a number", "[[ $STEP =~ ^[0-9]{1,2}(\\.[0-9]{1,4})?$ ]]",
      "[[ $STEP =~ ^[0-9.e+-]+$ ]]"),
    m("stepnone", L, 'a mode without STEP_LEFT given one', 'deploy|queue|pilot|pilot-clean|aside|aside-readout) [ -z "$STEP$RUN_TL" ] || stop 2',
      'deploy|queue|pilot|pilot-clean|aside|aside-readout) true || stop 2'),
    m("tlany", L, 'any TimeLimit sent to the run jobs', '[ "$RUN_TL" = 00:45:00 ] || stop 2',
      'true || stop 2'),
    # the login: the submit chain (LR's ruling 2; erratum 6's shapes)
    m("queued", L, "a second fs4t1_ chain submitted while one is queued", '[ -z "$q" ] || stop 3 "an fs4t1_',
      'true || stop 3 "an fs4t1_'),
    m("queuedrc", L, "a failed squeue read as none queued (login_t0.sh's pipe)",
      "q=$(squeue --me -h -o '%i %j') || stop 3 \"squeue\"", "q=$(squeue --me -h -o '%i %j' | cat) || stop 3 \"squeue\""),
    m("freshroot", L, "the main chain over a used root", '[ ! -e "$OUT/$p" ] && [ ! -L "$OUT/$p" ] || stop 3 "$OUT/$p exists: the main',
      'true || stop 3 "$OUT/$p exists: the main'),
    m("t0pins", L, "the main chain submitted without checking T0's read/ files",
      '\n  done\n  pins_ok "$NPZ" "$NPZ_SHA" "$BKG" "$BKG_SHA" "$T0OUT', '\n  done\n  pins_ok "$NPZ" "$NPZ_SHA" "$BKG" "$BKG_SHA" #"$T0OUT'),
    m("rbname", L, "a readback with another job name kept", '[ "$j" = "$jn" ]', "true"),
    m("rbqos", L, "a readback with another QOS kept", "[[ $q =~ ^($qre)$ ]]", "true"),
    m("rbnodes", L, "a readback with another node count kept", "[[ $n =~ ^$nn(-$nn)?$ ]]", "[[ $n =~ ^[0-9]+(-[0-9]+)?$ ]]"),
    m("rbtime", L, "a readback with another time limit kept", '[ "$t" = "$tl" ] &&', "true &&"),
    m("rbacct", L, "a readback on another account kept", '[ "$a" = m3246_g ] &&', "true &&"),
    m("rbdep", L, "a readback with any Dependency kept", "[[ $y =~ ^$dre$ ]]", "true"),
    m("rbdepnull", L, "a first job's readback with a Dependency kept", "dre='\\(null\\)'", "dre='.*'"),
    m("rbdepid", L, "a readback afterok on another job kept", 'dre="afterok:$dep(', 'dre="afterok:[0-9]+('),
    m("rbdepstate", L, "a readback with a failed dependency kept", "(\\((unfulfilled|fulfilled)\\))?", "(\\([a-z]+\\))?"),
    m("rbfeat", L, "a readback with any Features kept", '[[ $f =~ $FRE ]] &&', 'true &&'),
    m("rbfeatgpu", L, "A2 reverted: Features must be exactly gpu (Perlmutter prints gpu&a100)", '[[ $f =~ $FRE ]] &&', '[ "$f" = gpu ] &&'),
    m("rbfeatre", L, "the Features pattern unanchored at the end", "FRE='^gpu(&a100)?$'", "FRE='^gpu(&a100)?'"),
    m("rbscrc", L, "read4: scontrol's exit not checked", '[ "$src" = 0 ] && [ "$prc" = 0 ]', '[ "$prc" = 0 ]'),
    m("rbone", L, "read4: a doubled readback key accepted (the first copy taken)",
      "bad = [k for k in K if len(seen[k]) != 1]", "bad = [k for k in K if len(seen[k]) < 1]"),
    m("rbstdout", L, "read5: scontrol's stderr parsed with its stdout", '> "$T/scontrol.out" 2> "$T/scontrol.err"',
      '> "$T/scontrol.out" 2>&1'),
    m("rbbytes", L, "read5: bytes outside printable ASCII accepted in the readback",
      'if any(not (32 <= c < 127 or c == 10) for c in bytearray(raw)):\n    print("readback', 'if False:\n    print("readback'),
    m("rbkeys", L, "the Dependency key dropped from the readback", '"TimeLimit", "Features", "Dependency")',
      '"TimeLimit", "Features")'),
    m("scancel", L, "a mismatched chain not cancelled", 'if scancel "$id"; then sc=0;', 'if true; then sc=0;'),
    m("scancelrc", L, "a failed scancel reported as cancelled", '[ "$bad" = 0 ] || stop 5', 'true || stop 5'),
    m("scancele", L, "read5: scancel's status taken outside an if (bash -e exits before STOP 5)",
      'if scancel "$id"; then sc=0; else sc=$?; fi', 'scancel "$id"; sc=$?'),
    m("cancelorder", L, "the chain cancelled oldest first", "for (( k=${#SUBMITTED[@]}-1; k>=0; k-- )); do",
      "for (( k=0; k<${#SUBMITTED[@]}; k++ )); do"),
    m("cancelone", L, "only the mismatched job cancelled", "for (( k=${#SUBMITTED[@]}-1; k>=0; k-- )); do",
      "for (( k=${#SUBMITTED[@]}-1; k>=${#SUBMITTED[@]}-1; k-- )); do"),
    m("cancelnoid", L, "no job id midway: the earlier jobs left queued",
      '    cancel_all "no job id from sbatch for $jn (rc $rc); squeue by name: ${lost:-none}"',
      '    stop 5 "no job id from sbatch for $jn (rc $rc); squeue by name: ${lost:-none}"'),
    m("lostid", L, "a job sbatch made without printing its id not looked for (infra-247 F1)",
      'for x in $lost; do [[ $x =~ ^[0-9]+$ ]] && SUBMITTED+=("$x"); done', ":"),
    m("sigpipe", L, "a client gone mid-chain kills the login before the readback and the cancel (infra-247 F1)",
      "trap '' INT TERM HUP PIPE\n  case", "trap '' INT TERM HUP\n  case"),
    m("sbcpu", L, "the bind asks for CPU nodes", "SB=(-A m3246_g -C gpu --gpus-per-node=4", "SB=(-A m3246_g -C cpu --gpus-per-node=4"),
    m("sbacct", L, "the bind charges the CPU account", "SB=(-A m3246_g -C gpu", "SB=(-A m3246 -C gpu"),
    m("sbgpus", L, "the bind asks for no GPUs", "-C gpu --gpus-per-node=4 --exclusive", "-C gpu --exclusive"),
    m("lanesenv", L, "T0_LANES not passed through env -i", 'PATH="$JPATH" T0_LANES="$LANES" ${thr', 'PATH="$JPATH" ${thr'),
    m("lanes", L, "4 lanes per node, not erratum 6's 8", "LANES=8 ", "LANES=4 "),
    m("runq", L, "the run jobs submitted to debug", "RUN_Q=regular;", "RUN_Q=debug;"),
    m("runqre", L, "the run jobs' readback takes gpu_debug", 'RUN_QRE=gpu_regular\n',
      "RUN_QRE='gpu_regular|gpu_debug'\n"),
    m("tl60", L, "erratum 7's 1:00 sent to the run jobs", '[ "$RUN_TL" = 00:45:00 ] || stop 2',
      '[ "$RUN_TL" = 00:45:00 ] || [ "$RUN_TL" = 01:00:00 ] || stop 2'),
    m("runktl", L, 'the run jobs not told their TimeLimit', '"$STEP" "$k" "$RUN_TL"\n', '"$STEP" "$k"\n'),
    m("fbtl", L, 'the fallback run not told its TimeLimit', '"$STEP" fallback "$RUN_TL"\n',
      '"$STEP" fallback\n'),
    m("dbgq", L, "prep and the readouts submitted to regular", "DBG_Q=debug;", "DBG_Q=regular;"),
    m("dbgtl", L, "prep and the readouts at TL 00:45:00", "DBG_TL=00:30:00", "DBG_TL=00:45:00"),
    m("capprep", L, "prep's CAP_LEFT off LR's 2.4", "CAP_PREP=2.4;", "CAP_PREP=2.5;"),
    m("caprun", L, "the 10-node run jobs' cap still erratum 7's 4.8", "CAP_RUN=6.0;", "CAP_RUN=4.8;"),
    m("caprun3", L, "run 3's cap still erratum 7's 1.2", "CAP_RUN3=4.8;", "CAP_RUN3=1.2;"),
    m("capread", L, "the readouts' CAP_LEFT back at 0.3, off LR's 0.1", "CAP_READ=0.1", "CAP_READ=0.3"),
    m("capfb", L, "the fallback's cap off 0.6 a node at 0:45", 'CAP_FB=3.0\n',
      'CAP_FB=1.8\n'),
    m("prepsb", L, "prep submitted without the bind", 'submit fs4t1_prep "$DBG_QRE" 8 "$DBG_TL" - "${SB[@]}" -N 8',
      'submit fs4t1_prep "$DBG_QRE" 8 "$DBG_TL" - -N 8'),
    m("prepcap", L, "prep told the run jobs' CAP_LEFT", '"$JOB" prep "$D" "$M" "$OUT" "$CAP_PREP" "$STEP"',
      '"$JOB" prep "$D" "$M" "$OUT" "$CAP_RUN" "$STEP"'),
    m("prepstep", L, "prep told a fixed STEP_LEFT", '"$JOB" prep "$D" "$M" "$OUT" "$CAP_PREP" "$STEP"',
      '"$JOB" prep "$D" "$M" "$OUT" "$CAP_PREP" 30'),
    ("rundep", L, "the run jobs each afterok on the first job, not on the one before",
     (('dep=(--dependency="afterok:${SUBMITTED[-1]}"', 'dep=(--dependency="afterok:${SUBMITTED[0]}"'),
      ('"$RUN_QRE" "$nn" "$RUN_TL" "${SUBMITTED[-1]:--}"', '"$RUN_QRE" "$nn" "$RUN_TL" "${SUBMITTED[0]:--}"'))),
    m("runkill", L, "the run jobs without --kill-on-invalid-dep", 'dep=(--dependency="afterok:${SUBMITTED[-1]}" --kill-on-invalid-dep=yes)',
      'dep=(--dependency="afterok:${SUBMITTED[-1]}")'),
    m("runk", L, "every run job told it is job 0", '"$cap" "$STEP" "$k"', '"$cap" "$STEP" 0'),
    m("run3n", L, "run 3 submitted on 7 nodes", '|| { nn=8;', '|| { nn=7;'),
    m("run3cap", L, "run 3 with the other run jobs' cap", 'nn=8; cap=$CAP_RUN3;', 'nn=8;'),
    m("runn8", L, "run jobs 0-2 still on 8 nodes", "    nn=10; cap=$CAP_RUN;", "    nn=8; cap=$CAP_RUN;"),
    m("pilotfirst", L, "the first pilot's job counted by pilot-clean", ' && $1 != first {', ' {'),
    m("readkill", L, "the main readout without --kill-on-invalid-dep",
      '--job-name=fs4t1_readout_main --dependency="afterok:${SUBMITTED[-1]}" --kill-on-invalid-dep=yes',
      '--job-name=fs4t1_readout_main --dependency="afterok:${SUBMITTED[-1]}"'),
    m("readargs", L, "the main readout told T0's two sha256 swapped", '"$STEP" main "$T0OUT" "$T0M_SHA" "$T0R_SHA"\n}',
      '"$STEP" main "$T0OUT" "$T0R_SHA" "$T0M_SHA"\n}'),
    m("readset", L, "the main readout told the fallback set", '"$STEP" main "$T0OUT" "$T0M_SHA" "$T0R_SHA"\n}', '"$STEP" fallback "$T0OUT" "$T0M_SHA" "$T0R_SHA"\n}'),
    m("sreadargs", L, "the second readout told T0's two sha256 swapped", '"$STEP" main "$T0OUT" "$T0M_SHA" "$T0R_SHA"\n  echo',
      '"$STEP" main "$T0OUT" "$T0R_SHA" "$T0M_SHA"\n  echo'),
    m("sreadset", L, "the second readout told the fallback set", '"$STEP" main "$T0OUT" "$T0M_SHA" "$T0R_SHA"\n  echo', '"$STEP" fallback "$T0OUT" "$T0M_SHA" "$T0R_SHA"\n  echo'),
    m("qmain", L, "the main chain submits without the quota gate", 'quota_ok "$MAIN_NEED_B" "$MAIN_NEED_I" "${T1_LIM[@]}"\n  none_queued\n  submit fs4t1_prep', 'none_queued\n  submit fs4t1_prep'),
    m("qfb", L, 'the fallback submits without the quota gate', 'quota_ok "$FB_NEED_B" "$FB_NEED_I" "${FB_LIM[@]}"\n  none_queued\n  submit fs4t1_run_fallback',
      '  none_queued\n  submit fs4t1_run_fallback'),
    # the login: the second pilot and its clean-up (T1 erratum 8, section 3)
    m("qpilot", L, 'the pilot submits without the quota gate', 'quota_ok "$FB_NEED_B" "$FB_NEED_I" "${T1_LIM[@]}"\n  none_queued\n  submit fs4t1_pilot',
      '  none_queued\n  submit fs4t1_pilot'),
    m("pilotqueued", L, 'a pilot submitted while an fs4t1_ job is queued', 'quota_ok "$FB_NEED_B" "$FB_NEED_I" "${T1_LIM[@]}"\n  none_queued\n  submit fs4t1_pilot',
      'quota_ok "$FB_NEED_B" "$FB_NEED_I" "${T1_LIM[@]}"\n  submit fs4t1_pilot'),
    m("pilotonce", L, 'a second pilot into the same directory', 'for p in "$PILOT" "$PILOT"_*.out; do [ ! -e "$p" ]',
      'for p in; do [ ! -e "$p" ]'),
    m("pilotcon", L, 'a second pilot when only its console is there', 'for p in "$PILOT" "$PILOT"_*.out; do',
      'for p in "$PILOT"; do'),
    m("pilottl", L, 'the pilot at 0:45', 'PILOT_TL=01:15:00',
      'PILOT_TL=00:45:00'),
    m("pilotbound", L, 'the pilot from an unchecked deploy', 'pilot)\n  bound_ok\n',
      'pilot)\n'),
    m("pilotpins", L, 'the pilot without the input pins', 'the pilot runs once"; done\n  pins_ok "$NPZ" "$NPZ_SHA" "$BKG" "$BKG_SHA"\n',
      'the pilot runs once"; done\n'),
    m("cleanqueued", L, 'the products deleted while the pilot runs', 'pilot has ended and its products/ is still there. Nothing is opened\n  none_queued\n',
      'pilot has ended and its products/ is still there. Nothing is opened\n'),
    m("cleanlink", L, "a linked products/ taken as the pilot's", '[ -d "$CLEAN" ] && [ ! -L "$CLEAN" ] ||',
      '[ -d "$CLEAN" ] ||'),
    m("cleanended", L, 'the products deleted before sacct shows the pilot ended', '[ "$pj" = "1 0" ] || stop 3',
      '[ "${pj% *}" = 1 ] || stop 3'),
    m("cleanone", L, 'the products deleted with no pilot job, or two, in sacct', '[ "$pj" = "1 0" ] || stop 3',
      '[ "${pj#* }" = 0 ] || stop 3'),
    m("cleanroot", L, 'a linked pilot directory cleaned', '[ -d "$PILOT/records" ] && [ ! -L "$PILOT" ] &&',
      '[ -d "$PILOT/records" ] &&'),
    m("cleanlogs", L, 'the clean-up deletes the logs too', 'rm -rf -- "${CLEAN:?}" ||',
      'rm -rf -- "${CLEAN:?}" "${PILOT:?}/logs" ||'),
    # the login: the at-risk scratch files
    m("armain", L, 'the main chain without the at-risk check', 'atrisk_ok\n  quota_ok "$MAIN_NEED_B" "$MAIN_NEED_I" "${T1_LIM[@]}"\n  none_queued\n  submit fs4t1_prep',
      'quota_ok "$MAIN_NEED_B" "$MAIN_NEED_I" "${T1_LIM[@]}"\n  none_queued\n  submit fs4t1_prep'),
    m("arfb", L, 'the fallback without the at-risk check', 'atrisk_ok\n  quota_ok "$FB_NEED_B"',
      'quota_ok "$FB_NEED_B"'),
    m("arfirst", L, 'only the first bad at-risk file named', 'if why: print("%s\\t%s" % (why, r[5])); bad += 1',
      'if why: print("%s\\t%s" % (why, r[5])); bad += 1; break'),
    m("arrc", L, 'bad at-risk files named but let through', 'sys.exit(1 if bad else 0)\' "$PS"',
      'sys.exit(0)\' "$PS"'),
    m("arsha", L, 'a changed at-risk file accepted', 'if h.hexdigest() != r[1]: why = "DIFFERENT"',
      'pass'),
    m("arlink", L, 'an at-risk file read through a link', 'fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW | os.O_NOATIME)\n    except OSError as e:\n        why',
      'fd = os.open(p, os.O_RDONLY | os.O_NOATIME)\n    except OSError as e:\n        why'),
    m("aratime", L, "the check renews the files' access time", 'fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW | os.O_NOATIME)\n    except OSError as e:\n        why',
      'fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW)\n    except OSError as e:\n        why'),
    m("needmain", L, "the main set's inode NEED off LR's 12000", "MAIN_NEED_I=12000;", "MAIN_NEED_I=1200;"),
    m("needfb", L, "the fallback's inode NEED off LR's 1500", "FB_NEED_I=1500", "FB_NEED_I=150"),
    # the login: submit-fallback (LR's ruling 3)
    m("fbcharge", L, "the fallback without the main chain's charge ledger", '[ -d "$OUT/charge" ] && [ ! -L "$OUT/charge" ] || stop 4',
      'true || stop 4'),
    m("fbrundone", L, "the fallback without run 3's DONE", 'log-run-2 log-run-3; do log_done "$L"; done   #', 'log-run-2; do log_done "$L"; done   #'),
    m("fbprep", L, "the fallback without prep's DONE (infra-247 F4)", 'for L in log-prep log-run-0 log-run-1 log-run-2 log-run-3; do log_done "$L"; done   #', 'for L in log-run-0 log-run-1 log-run-2 log-run-3; do log_done "$L"; done   #'),
    m("fbrunstop", L, "a node's STOP not seen", 'for s in "$J/STOP" "$J/FAILED" "$J"/node-*/STOP "$J"/node-*/FAILED; do',
      'for s in "$J/STOP" "$J/FAILED" "$J"/node-*/FAILED; do'),
    m("fbrunfail", L, "a node's FAILED not seen", 'for s in "$J/STOP" "$J/FAILED" "$J"/node-*/STOP "$J"/node-*/FAILED; do',
      'for s in "$J/STOP" "$J/FAILED" "$J"/node-*/STOP; do'),
    m("fbdone", L, "a log without DONE accepted", '[ -s "$J/DONE" ] || stop 4', 'true || stop 4'),
    m("fbreadout", L, "the fallback after a main READOUT other than 0",
      '[ "$(cat "$OUT/log-readout-main/READOUT" 2> /dev/null)" = 0 ] ||', "true ||"),
    m("fbexists", L, "the fallback over its own logs", 'for p in log-run-fallback log-readout-fallback; do [ ! -e "$OUT/$p" ] && [ ! -L "$OUT/$p" ] ||',
      'for p in log-run-fallback log-readout-fallback; do true ||'),
    m("fbnodes", L, 'the fallback run job on 3 nodes', '-N 5 -q "$RUN_Q"',
      '-N 3 -q "$RUN_Q"'),
    m("fbdep", L, "the fallback readout not afterok on the fallback run job",
      '--job-name=fs4t1_readout_fallback --dependency="afterok:${SUBMITTED[-1]}" --kill-on-invalid-dep=yes',
      '--job-name=fs4t1_readout_fallback'),
    m("fbkill", L, "the fallback readout without --kill-on-invalid-dep (LR's ruling 1a)",
      '--job-name=fs4t1_readout_fallback --dependency="afterok:${SUBMITTED[-1]}" --kill-on-invalid-dep=yes',
      '--job-name=fs4t1_readout_fallback --dependency="afterok:${SUBMITTED[-1]}"'),
    # the partial deploy (the director, 2026-12-23)
    m("dquota", L, "the deploy clones without the quota gate", 'quota_ok "$DEPLOY_NEED_B" "$DEPLOY_CAP" "${T1_LIM[@]}"\n', ''),
    m("dcap", L, "a deploy over its file cap accepted", '[ "$ni" -le "$DEPLOY_CAP" ] ||', 'true ||'),
    m("dcapoff", L, "the file cap off by one", '[ "$ni" -le "$DEPLOY_CAP" ] ||', '[ "$ni" -le "$(( DEPLOY_CAP + 1 ))" ] ||'),
    m("dfull", L, "a full checkout",
      '  git -C "$D" sparse-checkout set --cone --no-sparse-index --stdin < "$T/cone.txt" || stop 3 "git sparse-checkout set"\n', ''),
    m("dgitver", L, "git 2.35 accepted", "-ge 2036 ]", "-ge 2035 ]"),
    m("dcone", L, "the deploy's folders not compared", '[ "$sl" = "$(cat "$T/cone.txt")" ] ||', 'true ||'),
    m("dconeok", L, "no cone check in any mode", '  cone_ok\n  st=$(git', '  st=$(git'),
    m("dindex", L, "a sparse index accepted", '[ "$si" = false ] ||', 'true ||'),
    # the quota gate (login_t0.sh's reading, absolute limits)
    m("qt1lim", L, "T1's file limit raised to the whole quota", "20231013951078 9200000 30000", "20231013951078 10000000 30000"),
    m("qt1b", L, "T1's space limit one byte up", "20231013951078 9200000", "20231013951079 9200000"),
    m("qspare", L, "no spare files kept", "9200000 30000)", "9200000 0)"),
    m("qsparelost", L, "the spare files not counted", "ub + nb, ui + ni + sp", "ub + nb, ui + ni"),
    m("qfblim", L, "the fallback at T1's limits", 'quota_ok "$FB_NEED_B" "$FB_NEED_I" "${FB_LIM[@]}"',
      'quota_ok "$FB_NEED_B" "$FB_NEED_I" "${T1_LIM[@]}"'),
    m("qunder", L, "a smaller quota than the limits were set on accepted", "if sq[0] < 20 * 2**40 or iq[0] < 10**7:", "if False:"),
    m("qinode", L, "the inode half of the quota gate dropped", " and ai <= li", ""),
    m("qspace", L, "the space half of the quota gate dropped", "ok = ab <= lb and ", "ok = "),
    m("qulp", L, "used counted without its display unit", "ub, ui = su[0] + su[1], iu[0] + iu[1]", "ub, ui = su[0], iu[0]"),
    m("qrows", L, "two pscratch rows read as one", "if len(ps) != 1:", "if len(ps) < 1:"),
    m("qsrc", L, "a failed showquota read as a pass", '[ "$rc" = 0 ] || stop 6 "showquota exited $rc"', 'true'),
    ("qunit", L, "an unknown byte unit read as bytes (read5: runnable, the map falls back to 1)",
     (('(B|KiB|MiB|GiB|TiB|PiB)" + c + num + "(B|KiB|MiB|GiB|TiB|PiB)"', '([A-Za-z]+)" + c + num + "([A-Za-z]+)"'),
      ("* units[u], q * units[u]", "* units.get(u, 1), q * units.get(u, 1)"))),
    m("qstrict", L, "an inclusive limit made strict (equality over)", "ai <= li", "ai < li"),
    m("qstderr", L, "director 12-17: showquota's stderr never read (a table on stderr alone refused)",
      'out, err = stream(opath, "stdout"), stream(epath, "stderr")', 'out, err = stream(opath, "stdout"), []'),
    m("qmerge", L, "read6: showquota captured 2>&1 (a stderr write can splice into a stdout cell)",
      'if showquota > "$T/showquota.out" 2> "$T/showquota.err"; then',
      ': > "$T/showquota.err"; if showquota > "$T/showquota.out" 2>&1; then'),
    m("qboth", L, "read6: a table on both streams accepted (stderr's taken)", "if len(has) != 1: no(", "if len(has) < 1: no("),
    m("qindent", L, "read6: an indented table line outside the table not seen", 'return l.lstrip(" ").startswith(("|", "+"))',
      'return l.startswith(("|", "+"))'),
    m("qbytes", L, "read4: bytes outside printable ASCII accepted in showquota",
      'if any(not (32 <= c < 127 or c == 10) for c in bytearray(raw)): no("showquota', 'if False: no("showquota'),
    m("qhead", L, "read4: two header lines accepted (the first taken)", "if len(hs) != 1:", "if len(hs) < 1:"),
    m("qcells", L, "read4: a row may run past its last cell (end anchor dropped, groups kept)", r'c + pc + "\\s*\\|$")',
      r'c + pc + "\\s*\\|")'),
    m("qrange", L, "read4: figures of any length accepted", r'num = r"(0|[1-9][0-9]{0,5})(?:\.([0-9]{1,4}))?"',
      r'num = r"([0-9]+)(?:\.([0-9]+))?"'),
    m("qagree", L, "read4: percents not checked against their figures", "if not (agrees(su, sq, spc) and agrees(iu, iq, ipc)):",
      "if False:"),
    m("qpyrc", L, "read4: the parser's exit not the gate (read5: a valid if)", '"$T/showquota.err" "$@" 2>&1); then rc=0; else rc=$?; fi',
      '"$T/showquota.err" "$@" 2>&1); then rc=0; else rc=0; fi'),
    m("qbig", L, "read4: showquota output of any size read", "if len(raw) > 65536: no(", "if False: no("),
    m("qoutside", L, "read5: a table line outside the one table accepted", "if (i < h - 1 or i > e) and tabled(l):",
      "if False:"),
    m("qclose", L, "read5: no closing border required", "if e >= len(lines): no(", "if False: no("),
    m("qborder", L, "read5: no border line above the header required", "or not border.match(lines[h - 1]) or", "or"),
    # the fetch
    m("frecords", F, "sacct with other than one record for a given job accepted",
      "[ \"$(printf '%s\\n' \"$s\" | awk 'END { print NR }')\" = 1 ] || stop 3 \"sacct shows",
      'true || stop 3 "sacct shows'),
    m("fjobname", F, "a given id whose job is of another family fetched", '[ "$jid" = "$id" ] && [ "$jn" = "$want" ] ||',
      '[ "$jid" = "$id" ] ||'),
    m("fjobid", F, "a record of another job id fetched", '[ "$jid" = "$id" ] && [ "$jn" = "$want" ] ||',
      '[ "$jn" = "$want" ] ||'),
    m("fended", F, "a running given job fetched", '[[ $state =~ $ENDED ]] ||', "true ||"),
    m("fidsre", F, "ids that are not a comma list of job ids taken (infra-247 2026-12-20)",
      '[[ $IDS =~ ^[1-9][0-9]{0,11}(,[1-9][0-9]{0,11})*$ ]] ||', "true ||"),
    m("fidsn", F, "a set fetched by too few or too many ids", '[ "${#chain_ids[@]}" = "${#chain_fams[@]}" ] ||', "true ||"),
    m("fidsorder", F, "ids out of submission order taken", '[ "${chain_ids[$k]}" -gt "${chain_ids[$((k-1))]}" ] ||',
      "true ||"),
    m("fargc", F, "a fourth argument ignored", '[ "$#" = 3 ] || stop 2', ': || stop 2'),
    m("fidsdup", F, "a duplicate id taken as in order (LR 2026-12-20)", '[ "${chain_ids[$k]}" -gt "${chain_ids[$((k-1))]}" ] ||',
      '[ "${chain_ids[$k]}" -ge "${chain_ids[$((k-1))]}" ] ||'),
    m("fsincere", F, "a since that is not YYYY-MM-DDTHH:MM:SSZ taken",
      '[[ $SINCE =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$ ]] ||', "true ||"),
    m("fsincelo", F, "an id submitted before since (an older chain) taken (LR 2026-12-20)", '[ "$e" -ge "$s0" ] &&', "true &&"),
    m("fsincehi", F, "an id submitted after the submit connect's wall taken", '[ "$e" -le $(( s0 + WALL_SUBMIT )) ] \\',
      'true \\'),
    m("fsubre", F, "an sacct Submit that is not a time taken",
      '[[ $jsub =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}$ ]] ||', "true ||"),
    m("ftz", F, "the given ids' Submit read in the cluster's local time (Pacific)", "TZ=UTC SLURM_TIME_FORMAT=standard sacct",
      "SLURM_TIME_FORMAT=standard sacct"),
    m("ftimefmt", F, "the given ids' Submit read in a user's SLURM_TIME_FORMAT", "TZ=UTC SLURM_TIME_FORMAT=standard sacct",
      "TZ=UTC sacct"),
    m("fledgerfam", F, "a ledger job of another family accepted", 'case " $FAMS " in *" $rn "*) ;;', 'case " $FAMS " in *) ;;'),
    m("fledgerended", F, "a running ledger job accepted", '[[ $rstate =~ $ENDED ]] ||', "true ||"),
    m("fledgerid", F, "sacct's answer for another job accepted", '[ "$rid" = "$id" ] ||', "true ||"),
    m("fledgerone", F, "a ledger job with two records accepted",
      "[ \"$(printf '%s\\n' \"$r\" | awk 'END { print NR }')\" = 1 ] || stop 3", "true || stop 3"),
    m("fledgerin", F, "the readout required in the ledger again: a stopped chain is never fetched (infra-247)",
      "for id in \"${ids[@]}\"; do\n", "printf '%s\\n' \"${ids[@]}\" | grep -qx \"$JOB\" || stop 3 \"the readout job $JOB is not in the charge ledger\"\nfor id in \"${ids[@]}\"; do\n"),
    m("fledgerchain", F, "a ledger job of this set's own chain outside the given ids accepted",
      'case ",$IDS," in *",$id,"*) ;; *) stop 3', 'case ",$IDS," in *) ;; *) stop 3'),
    m("fverdictledger", F, "the given jobs' states left out of the verdict",
      'rows+="$id|$jn|$state|$jexit"$\'\\n\'', ':'),
    m("fledgerplain", F, "a linked or directory ledger entry read", '[ -f "$c" ] && [ ! -L "$c" ] ||', '[ -e "$c" ] ||'),
    m("fledgerre", F, "a ledger entry that is not a job id read", '[[ ${c#charge/} =~ ^[1-9][0-9]{0,11}$ ]] ||', "true ||"),
    m("ffbfams", F, "the fallback set's ledger without the main families", 'fallback) FAMS="$MAIN_FAMS $FB_FAMS";',
      'fallback) FAMS="$FB_FAMS";'),
    m("fmainlogs", F, "run job 3's log left out of the main fetch",
      'CHAIN=$MAIN_FAMS; LOGS="log-prep log-run-0 log-run-1 log-run-2 log-run-3 log-readout-main"', 'CHAIN=$MAIN_FAMS; LOGS="log-prep log-run-0 log-run-1 log-run-2 log-readout-main"'),
    m("fsetread", F, "the main set's products list fetched for either set", '"read/products-$SET.tsv"', '"read/products-main.tsv"'),
    m("flink", F, "a linked log file tarred",
      '"$L"/node-*/*.end "$L"/node-*/tasks/*.time; do\n    [ -f "$p" ] && [ ! -L "$p" ] && f+=("$p")',
      '"$L"/node-*/*.end "$L"/node-*/tasks/*.time; do\n    [ -f "$p" ] && f+=("$p")'),
    m("fverdictok", F, "a job COMPLETED with a nonzero exit counted as completed (LR's ruling 1b)",
      'if (!(st[i] == "COMPLETED" && ex[i] == "0:0")) break', 'if (!(st[i] == "COMPLETED")) break'),
    m("fverdictcancel", F, "a job that ran after a failed one read as stopped behind it", "if (st[k] !~ /^CANCELLED/) {",
      "if (0) {"),
    m("fverdictset", F, "the fallback verdict read over the main jobs too", 'CHAIN=$FB_FAMS;', 'CHAIN="$MAIN_FAMS $FB_FAMS";'),
    m("fverdictline", F, "no chain-verdict: line printed", 'echo "chain-verdict: $v" >&2', ":"),
    m("ftarrcline", F, 'tar_rc=0 printed whatever tar returned', '"${t0f[@]}"\nfi\necho "tar_rc=$?" >&2',
      '"${t0f[@]}"\nfi\necho "tar_rc=0" >&2'),
    # the pilot's fetch
    m("fpdeleted", F, 'a missing clean-up not reported', 'if [ -f records/DELETED ] && [ ! -L records/DELETED ]; then',
      'if true; then'),
    m("fplink", F, 'a linked record tarred', 'for p in records/*; do [ -f "$p" ] && [ ! -L "$p" ] && f+=("$p"); done',
      'for p in records/*; do [ -f "$p" ] && f+=("$p"); done'),
    m("fplogs", F, "the pilot's logs tarred", 'for p in records/*; do [ -f "$p" ]',
      'for p in records/* logs/*; do [ -f "$p" ]'),
    m("fpcon", F, 'no console and no STOP', '[ -f "$PILOT/../$con" ] && [ ! -L "$PILOT/../$con" ] || stop 3 "no console $con"',
      ':'),
    m("fpsaid", F, "the pilot's count off by one", 'echo "== fetch $(( ${#f[@]} + 1 )) files" >&2',
      'echo "== fetch ${#f[@]} files" >&2'),
    # the put-back
    m("pblist", B, 'a tar with another receipt accepted', 'or sha(got[0][1]) != list_sha: stop(2,',
      'or False: stop(2,'),
    m("pborder", B, "files out of the receipt's order accepted", 'if len(rows) != n or [r[5] for r in rows] != [g[0] for g in got[1:]]:',
      'if len(rows) != n:'),
    m("pbbytes", B, 'files with other bytes written', 'if bad: stop(2,',
      'if False: stop(2,'),
    m("pbdiff", B, 'a different file on scratch does not stop it', 'if any(s not in (None, r[1]) for r, s in zip(rows, now)): stop(4,',
      'if False: stop(4,'),
    m("pbdiffname", B, 'a different file on scratch not named', 'if s not in (None, r[1]): print("DIFFERENT',
      'if False: print("DIFFERENT'),
    m("pblink", B, 'a link on scratch followed', 'os.O_RDONLY | os.O_NOFOLLOW | os.O_NOATIME',
      'os.O_RDONLY | os.O_NOATIME'),
    m("pbatime", B, "the files' access time renewed", 'os.O_RDONLY | os.O_NOFOLLOW | os.O_NOATIME',
      'os.O_RDONLY | os.O_NOFOLLOW'),
    m("pbskip", B, 'files that are there written again', '    if s is not None: continue\n',
      '    if s is not None: os.unlink(os.path.join(base, r[5]))\n'),
    m("pbtmp", B, 'the temporary name left behind', 'os.link(tmp, p); os.unlink(tmp)',
      'os.link(tmp, p)'),
    m("pbjob", B, 'run inside a job', '[ -z "${SLURM_JOB_ID-}" ] ||',
      'true ||'),
    m("pbrcline", B, 'the exit status lost', 'exit "$rc"',
      'exit 0'),
    m("pksha", K, 'a changed file at home packed', 'len(b) != int(size) or hashlib.sha256(b).hexdigest() != want',
      'False'),
    m("pklink", K, 'a link at home packed', 'p.is_file() and not p.is_symlink()',
      'p.is_file()'),
    m("pkrc", K, 'a pack with files missing sent', '        return 1\n    out',
      '        pass\n    out'),
    m("fsaid", F, "the fetch count off by one", 'echo "== fetch $(( ${#f[@]} + ${#t0f[@]} )) files" >&2',
      'echo "== fetch $(( ${#f[@]} + ${#t0f[@]} + 1 )) files" >&2'),
    # T1-SHAPE-1221 (i): the per-task GNU time records (the set's and T0 FULL's under t0/)
    m("ftasktime", F, "the set's task time records left out", '"$L"/node-*/*.end "$L"/node-*/tasks/*.time; do',
      '"$L"/node-*/*.end; do'),
    m("ft0times", F, "T0 FULL's task time records left out", 't0f+=("${p#"$T0OUT"/}")', ':'),
    m("ft0dirlink", F, "a linked T0OUT/log-full read", '[ -d "$T0OUT/log-full" ] && [ ! -L "$T0OUT/log-full" ]',
      '[ -d "$T0OUT/log-full" ]'),
    m("ft0filelink", F, "a linked T0 task time record tarred", '[ -f "$p" ] && [ ! -L "$p" ] && t0f+=',
      '[ -f "$p" ] && t0f+='),
    m("ft0prefix", F, "T0's records tarred without the t0/ prefix", "--transform='s,^log-full/,t0/log-full/,'",
      "--transform='s,^log-full/,log-full/,'"),
    m("ft0count", F, "the fetch count leaves T0's records out", 'echo "== fetch $(( ${#f[@]} + ${#t0f[@]} )) files" >&2',
      'echo "== fetch ${#f[@]} files" >&2'),
    m("ctrelog", C, "a task member other than a .time unpacked", 'tasks/[A-Za-z0-9_.-]+[.]time"',
      'tasks/[A-Za-z0-9_.-]+"'),
    m("ctrerunk", C, "a task time of a log-run-<two digits> unpacked", '(log-(run-[0-9]|prep|', '(log-(run-[0-9]+|prep|'),
    m("ctrefull", C, "a T0 task time without the t0/ prefix unpacked", '|t0/log-full)/node-', '|t0/log-full|log-full)/node-'),
    m("ctredeep", C, "a task time four deep unpacked", '/tasks/[A-Za-z0-9_.-]+[.]time"', '/tasks/[A-Za-z0-9_./-]+[.]time"'),
    m("fnames", F, "the file names written to stdout, into the tar stream", "printf '%s\\n' \"${f[@]}\" >&2",
      "printf '%s\\n' \"${f[@]}\""),
    m("finjob", F, "the fetch runs inside a job", '[ -z "${SLURM_JOB_ID-}" ] || stop 3 "inside a job"', ":"),
    m("fpartial", F, "a leftover .partial-* file fetched without a STOP", '[ "$np" = 0 ] || {', 'true || {'),
    m("fpartialfind", F, "a failed find over OUT taken as no partial file",
      "pl=$(find \"$OUT\" -name '*.partial-*') || stop 3", "pl=$(find \"$OUT\" -name '*.partial-*') || true"),
    m("fpartialname", F, "only .partial-*.npz names counted (another suffix missed)", "-name '*.partial-*')",
      "-name '*.partial-*.npz')"),
    m("fpartialone", F, "the count off by one (a single partial file passes)", "END { print n + 0 }", "END { print n - 1 }"),
    # T1-EXIT-1224: run job 1 set aside, and the rest of the chain
    m("asqueue", L, "run_1 set aside with a job queued", '  queue_ok\n  none_queued\n  r1=$(awk -F\'|\' -v id="$RUN1"', '  queue_ok\n  r1=$(awk -F\'|\' -v id="$RUN1"'),
    m("asstate", L, "run_1 set aside whatever its job's state", '[ "$r1" = "fs4t1_run_1|FAILED" ] ||', "true ||"),
    m("asdone", L, "a run_1 that is done set aside", '[ ! -e "$OUT/log-run-1/DONE" ] ||', "true ||"),
    m("asrun0", L, "run_1 set aside though run_0 isn't done", 'for L in log-prep log-run-0; do log_done "$L"; done\n  [ -d "$OUT/log-run-1" ]',
      '[ -d "$OUT/log-run-1" ]'),
    m("aslater", L, "run_1 set aside though a later job has started", '  for p in log-run-2 log-run-3 log-run-fallback log-readout-main',
      '  for p in log-run-3 log-run-fallback log-readout-main'),
    m("asonce", L, "the step runs into a folder that is there", '[ ! -e "$ASIDE" ] && [ ! -L "$ASIDE" ] ||', "true ||"),
    m("asqsums", L, "run_1 set aside by a changed product list", 'stop 3 "no root $OUT"\n  queue_ok\n  none_queued\n  r1=$(awk -F\'|\' -v id="$RUN1"', 'stop 3 "no root $OUT"\n  none_queued\n  r1=$(awk -F\'|\' -v id="$RUN1"'),
    m("aslink", L, "a linked product moved", "if os.path.lexists(q) and not stat.S_ISREG(os.lstat(q).st_mode):", "if False:"),
    m("aspartial", L, "run_1 set aside with a partial file there", "if part: no(", "if False: no("),
    m("ascompare", L, "a product that isn't its sidecar's called the same", '"SAME" if got == want else "DIFFERENT"', '"SAME"'),
    m("asside", L, "the sidecars left behind", "zip((p, s), have) if h]", "zip((p,), have) if h]"),
    m("asother", L, "the move takes a file that is not run_1's", 'move, table, count = [os.path.join(out, "log-run-1")], [], {}',
      'move, table, count = [os.path.join(out, "log-run-1"), os.path.join(out, "log-prep")], [], {}'),
    m("asdelete", L, "run_1's files deleted, not moved", "    os.rename(q, t)\n", "    os.rename(q, t); os.path.isfile(t) and os.unlink(t)\n"),
    m("asatime", L, "comparing changes the access times", "    fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW | os.O_NOATIME); h = hashlib.sha256(); keep = []",
      "    fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW); h = hashlib.sha256(); keep = []"),
    m("rsaside", L, "the rest submitted before run_1 is set aside", '[ -s "$ASIDE/DONE" ] ||', "true ||"),
    m("rslogs", L, "the rest submitted with run_1's log there", "  for p in log-run-1 log-run-2 log-run-3", "  for p in log-run-2 log-run-3"),
    m("rsprod", L, "the rest submitted with a product there", "  no_products 1 2 3\n", ""),
    m("rsprod3", L, "run_3's products not looked for", "  no_products 1 2 3\n", "  no_products 1 2\n"),
    m("rsside", L, "a sidecar without its product not seen", 'for p in "$OUT/$p" "$OUT/${p%.npz}.pfb.json"; do', 'for p in "$OUT/$p"; do'),
    m("rsledger", L, "the rest submitted on another ledger", '[ "$led" = "$CHAIN1 " ] ||', "true ||"),
    m("rsdone", L, "the rest submitted without prep's and run_0's DONE",
      'for L in log-prep log-run-0; do log_done "$L"; done\n  [ -s "$ASIDE/DONE" ]', '[ -s "$ASIDE/DONE" ]'),
    m("rsquota", L, "the rest submitted without the quota gate", 'quota_ok "$MAIN_NEED_B" "$MAIN_NEED_I" "${T1_LIM[@]}"\n  none_queued\n  run_tail 1 2 3', 'none_queued\n  run_tail 1 2 3'),
    m("rsqueued", L, "the rest submitted with a job queued", '  none_queued\n  run_tail 1 2 3', '  run_tail 1 2 3'),
    m("rsatrisk", L, "the rest submitted without the at-risk check", 'atrisk_ok\n  quota_ok "$MAIN_NEED_B" "$MAIN_NEED_I" "${T1_LIM[@]}"\n  none_queued\n  run_tail 1 2 3', 'quota_ok "$MAIN_NEED_B" "$MAIN_NEED_I" "${T1_LIM[@]}"\n  none_queued\n  run_tail 1 2 3'),
    m("rsrun0", L, "run_0 submitted again", "  run_tail 1 2 3\n", "  run_tail 0 1 2 3\n"),
    m("frold", F, "a rest fetch takes any state of the old run_1", '[ "$rn|$rstate" = "fs4t1_run_1|FAILED" ] ||', "true ||"),
    m("frany", F, "a rest fetch takes any other ledger job", '[ "$KIND" = rest ] && [ "$id" = "$OLDRUN" ]; then', '[ "$KIND" = rest ]; then'),
    m("frlogs", F, "prep's and run_0's logs left out of the rest fetch",
      'fs4t1_readout_main"; LOGS="log-prep log-run-0 log-run-1', 'fs4t1_readout_main"; LOGS="log-run-1'),
    m("crform", C, "submit-rest takes the fallback's form", 'if [ "$MODE" != submit-fallback ]; then', 'if [ "$MODE" = submit ]; then'),
    m("crjobs", C, "submit-rest's window need not name the readout", 'JOBN="fs4t1_run_1 fs4t1_run_2 fs4t1_run_3 fs4t1_readout_main"',
      'JOBN="fs4t1_run_1 fs4t1_run_2 fs4t1_run_3"'),
    m("crset", C, "a rest fetch's read/ files expected under another name", '{ [ "$KIND" != rest ] && [ "$KIND" != readout ]; } || SETN=main', '[ "$KIND" != readout ] || SETN=main'),
    # T1-READOUT-1227: the failed readout set aside, then one readout alone behind the two comparisons
    m("arqueue", L, "the readout's folders renamed with a job queued", '  queue_ok\n  none_queued\n  r1=$(awk -F\'|\' -v id="$READ1"', '  queue_ok\n  r1=$(awk -F\'|\' -v id="$READ1"'),
    m("arstate", L, "renamed whatever the readout's state", '[ "$r1" = "fs4t1_readout_main|FAILED" ] ||', "true ||"),
    m("ardone", L, "renamed though a run job isn't done", 'for L in log-prep log-run-0 log-run-1 log-run-2 log-run-3; do log_done "$L"; done\n  [ ! -e "$ASIDE_R" ]',
      '[ ! -e "$ASIDE_R" ]'),
    m("srdone", L, "submitted though a run job isn't done", 'for L in log-prep log-run-0 log-run-1 log-run-2 log-run-3; do log_done "$L"; done\n  [ -s "$ASIDE_R/DONE" ]',
      '[ -s "$ASIDE_R/DONE" ]'),
    m("aronce", L, "renamed though the target is there", '[ ! -e "$ASIDE_R" ] && [ ! -L "$ASIDE_R" ] || stop 3', "true || stop 3"),
    m("ardeadlink", L, "a dead link at the target not seen", '[ ! -e "$ASIDE_R" ] && [ ! -L "$ASIDE_R" ] || stop 3', '[ ! -e "$ASIDE_R" ] || stop 3'),
    m("arfolder", L, "a missing or linked folder not refused first", '[ -d "$OUT/$p" ] && [ ! -L "$OUT/$p" ] && [ -O "$OUT/$p" ] ||', "true ||"),
    m("arlinked", L, "a linked folder renamed", '[ -d "$OUT/$p" ] && [ ! -L "$OUT/$p" ] && [ -O "$OUT/$p" ] ||', '[ -d "$OUT/$p" ] && [ -O "$OUT/$p" ] ||'),
    m("arfiles", L, "renamed with a report there", "|| stop 3 \"the two folders do not hold exactly", "|| true \"the two folders do not hold exactly"),
    m("artasks", L, "the empty folder tasks not expected (the stop of 2026-12-26)", "$'d log-readout-main/tasks\\nf log-readout-main/READOUT", "$'f log-readout-main/READOUT"),
    m("artype", L, "a link or a file passes for what it replaces", "-printf '%y %p\\n' | LC_ALL=C sort) || stop 3 \"list", "-printf '%y %p\\n' | sed 's/^l /f /' | LC_ALL=C sort) || stop 3 \"list"),
    m("ardeep", L, "what lies in tasks not seen", "find log-readout-main read -mindepth 1 -printf", "find log-readout-main read -mindepth 1 -maxdepth 1 -printf"),
    m("arhidden", L, "a hidden file not seen", "find log-readout-main read -mindepth 1 -printf", "find log-readout-main read -mindepth 1 ! -name '.*' -printf"),
    m("arnames", L, "the refusal names nothing", "They hold (d folder, f file, l link): ${got//$'\\n'/, }", "They hold something else"),
    m("arzero", L, "renamed after a readout that ended with 0", '[ "$(cat "$OUT/log-readout-main/READOUT")" != 0 ] ||', "true ||"),
    m("arhalf", L, "a failed rename not noticed", '|| stop 5 "$p was not renamed;', '|| true "$p was not renamed;'),
    m("arorder", L, "a stop between the renames names nothing", '[ "$moved" = none ] && moved=$p || moved="$moved, $p"', ":"),
    m("ardonefile", L, "no DONE written", 'echo "$moved" > "$ASIDE_R/DONE" ||', "true ||"),
    m("sraside", L, "the readout submitted before the old one is set aside", '[ -s "$ASIDE_R/DONE" ] ||', "true ||"),
    m("srlogs", L, "submitted with a readout's log there", "  for p in log-run-fallback log-readout-main log-readout-fallback read; do\n    [ ! -e", "  for p in log-run-fallback log-readout-fallback read; do\n    [ ! -e"),
    m("srread", L, "submitted with a read/ there", "  for p in log-run-fallback log-readout-main log-readout-fallback read; do\n    [ ! -e", "  for p in log-run-fallback log-readout-main log-readout-fallback; do\n    [ ! -e"),
    m("srledger", L, "submitted on another ledger", '[ "$led" = "$CHAIN2 " ] ||', "true ||"),
    m("srpins", L, "submitted without T0's two pins", '  pins_ok "$T0OUT/read/fs4-manifest-full.json" "$T0M_SHA" "$T0OUT/read/fs4-readout-full.json" "$T0R_SHA"\n  atrisk_ok\n', "  atrisk_ok\n"),
    m("sratrisk", L, "submitted without the at-risk check", '  atrisk_ok\n  quota_ok "$RD_NEED_B"', '  quota_ok "$RD_NEED_B"'),
    m("srquota", L, "submitted without the quota gate", '  quota_ok "$RD_NEED_B" "$RD_NEED_I" "${T1_LIM[@]}"\n', ""),
    m("srqueued", L, "submitted with a job queued", "  none_queued\n  tie_ok\n", "  tie_ok\n"),
    m("srtie", L, "submitted without the two comparisons", "  none_queued\n  tie_ok\n", "  none_queued\n"),
    m("srdep", L, "the readout's readback expects a dependency", 'submit fs4t1_readout_main "$DBG_QRE" 1 "$DBG_TL" - "${SB[@]}"', 'submit fs4t1_readout_main "$DBG_QRE" 1 "$DBG_TL" "$READ1" "${SB[@]}"'),
    m("tierc", L, "the check's exit code ignored", '[ "$rc" = 0 ] && [ "$(cat "$T/tie.out")" = "$want" ] ||', '[ "$(cat "$T/tie.out")" = "$want" ] ||'),
    m("tietext", L, "the check's words ignored", '[ "$rc" = 0 ] && [ "$(cat "$T/tie.out")" = "$want" ] ||', '[ "$rc" = 0 ] ||'),
    m("tieshow", L, "every line of the check shown", 'grep -E "$form" "$T/tie.out"\n', 'cat "$T/tie.out"\n'),
    m("tieerr", L, "the check's stderr shown", '2> "$T/tie.err"\n  rc=$?\n  form', '\n  rc=$?; : > "$T/tie.err"\n  form'),
    m("tiethread", L, "the check run without its thread settings", 'PATH=/usr/bin:/bin "${ONE_THREAD[@]}" "$QBASH"', 'PATH=/usr/bin:/bin "$QBASH"'),
    m("jobthread", L, "the readout job without its thread settings", 'case "$jn" in fs4t1_readout_*) thr=("${ONE_THREAD[@]}") ;; esac', ":"),
    m("runthread", L, "the run jobs given one thread too", 'case "$jn" in fs4t1_readout_*) thr=', 'case "$jn" in fs4t1_*) thr='),
    m("fdold", F, "a readout fetch takes any state of the old readout", '[ "$rn|$rstate" = "fs4t1_readout_main|FAILED" ] ||', "true ||"),
    m("fdany", F, "a readout fetch takes any other readout in the ledger", '[ "$KIND" = readout ] && [ "$id" = "$OLDREAD" ]; then', '[ "$KIND" = readout ]; then'),
    m("fdcons", F, "the old console fetched too", '[ "$KIND" != readout ] || common=("fs4t1_readout_main_$JOB.out")', ":"),
    m("fdt0", F, "T0's time records fetched again", 'if [ "$KIND" != readout ] && [ -d "$T0OUT/log-full" ]', 'if [ -d "$T0OUT/log-full" ]'),
    m("fdset", F, "the readout's files looked for under another name", '{ [ "$KIND" != rest ] && [ "$KIND" != readout ]; } || SET=main', '[ "$KIND" != rest ] || SET=main'),
    m("cdjobs", C, "submit-readout's window need not name its job", "submit-readout) FAM=SUBMITREAD; JOBN=fs4t1_readout_main ;;", "submit-readout) FAM=SUBMITREAD; JOBN=- ;;"),
    m("cdset", C, "a readout fetch's files expected under another name", '{ [ "$KIND" != rest ] && [ "$KIND" != readout ]; } || SETN=main', '[ "$KIND" != rest ] || SETN=main'),
    m("cdstep", C, "submit-readout without the t1-go gate", ' || [ "$MODE" = submit-readout ] || [ "$MODE" = submit-fallback ]; then', ' || [ "$MODE" = submit-fallback ]; then'),
    m("gtie", G, "the check left unbound", '"nd-unfolding/fs4t1_tie_check.py", ', ""),
    # the generator
    m("gwrapper", G, "the row-exit wrapper left unbound", '"nd-unfolding/sbatch_fs4_t1.sh", "nd-unfolding/fs4_row_exit.py",', '"nd-unfolding/sbatch_fs4_t1.sh",'),
    m("gclosure", G, "a closure module left unbound", '"uq_math", "writer_temp", "xsec_nd", "z_assembly",',
      '"uq_math", "writer_temp", "z_assembly",'),
    m("gt0swap", G, "the T0 read/ pins generated swapped",
      'T0_READ = ("read/fs4-manifest-full.json", "read/fs4-readout-full.json")',
      'T0_READ = ("read/fs4-readout-full.json", "read/fs4-manifest-full.json")'),
    m("grender", G, "the launcher left unrendered", "    return render_power.apply(out)", "    return out"),
    m("gfromhead", G, "the pins taken from HEAD, not DEPLOY_M", 'f"{DEPLOY_M}:{rel}"', 'f"HEAD:{rel}"'),
    m("gjobsha", G, "the expected job sha moved off the job's", 'JOB_SHA256 = "3630d897',
      'JOB_SHA256 = "3630d898'),
    m("gcone", G, "a folder the job needs left out of the CONE list", '    "2d-unfolding",\n', ''),
    m("gconesort", G, "an unsorted CONE list accepted", "if CONE != sorted(set(CONE)) or", "if"),
    m("gcheck", G, "--check passes on drift", "        return 1 if drift else 0", "        return 0"),
]


def sh(cmd, cwd, **kw):
    return subprocess.run(cmd, cwd=cwd, stdin=subprocess.DEVNULL, capture_output=True, text=True, **kw)


def failed_tests(out):
    return sorted(set(re.findall(r"^(?:FAIL|ERROR): (test_\w+)", out, re.M)))


def run_tests(pkg, env, out=None, classes=None):
    t = time.monotonic()
    cmd = ["-m", "unittest", "-f", *(f"{TESTS}.{c}" for c in classes)] if classes else [f"{TESTS}.py"]
    r = sh(["nice", "-n", "19", sys.executable, "-B", *cmd], pkg, env=env)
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


def run(head, only, baseline_only, base, linux, shard=(0, 1)):
    clone = base / "clone"
    r = sh(["git", "clone", "-q", "--shared", "--no-checkout", str(REPO), str(clone)], base)
    if r.returncode:
        raise SystemExit(f"REFUSED: clone: {r.stderr.strip()}")
    # the clone never pushes; its origin is set to GitHub, never the live tree (a push to a --shared clone's
    # default origin would write a ref into the live repo)
    for cmd in (["git", "remote", "set-url", "origin", "https://github.com/josephbaileyy/MINERvA-OmniFold"],
                ["git", "sparse-checkout", "set", "--cone", *SPARSE]):
        r = sh(cmd, clone)
        if r.returncode:
            raise SystemExit(f"REFUSED: {' '.join(cmd[:3])}: {r.stderr.strip()}")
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
    for mid, target, what, edits in [x for x in MUTANTS if not only or x[0] in only][shard[0]::shard[1]]:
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
        rc, failed, secs = run_tests(pkg, env, classes=CLASSES[target])
        if rc and not failed:   # a kill counts only when a named test fails, never on a timeout or an import error
            print(f"{mid}\tINVALID\trc={rc} but no named test failed seconds={secs}\t{target}: {what}", flush=True)
            invalid += 1
            continue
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
    ap.add_argument("--shard", default="0/1", help="i/n: every n-th mutant from the i-th, 0 <= i < n")
    a = ap.parse_args(argv)
    sm = re.fullmatch(r"(\d{1,2})/(\d{1,2})", a.shard)
    if not sm or not int(sm[1]) < int(sm[2]):
        raise SystemExit("REFUSED: --shard is not i/n with i < n")
    if not re.fullmatch(r"[0-9a-f]{40}", a.head):
        raise SystemExit("REFUSED: --head is not a 40-hex commit")
    only = {x for x in a.only.split(",") if x}
    unknown = only - set(_ids)
    if unknown:
        raise SystemExit(f"REFUSED: unknown mutant ids {sorted(unknown)}")
    base = Path(tempfile.mkdtemp(prefix="mut-t1-")).resolve()
    try:
        if base == REPO or REPO in base.parents:
            raise SystemExit("REFUSED: the clone must be outside the live tree")
        return run(a.head, only, a.baseline_only, base, sys.platform.startswith("linux"),
                   (int(sm[1]), int(sm[2])))
    finally:
        shutil.rmtree(base, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
