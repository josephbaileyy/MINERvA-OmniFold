"""Mutants of the copy package: each removes or weakens one check; the package's three test files must fail on every
one.

    python3 -B mutants_ensemble_copy.py [--out mutants-ensemble-copy.txt] [--only C1 H4 ...]

It works on a MIRROR, never the live tree: a temp directory holding a copy of this package and of
../class-verifier-20261209 at their repo paths, the protected-paths source, the worktree's .git file, and a symlink to
the repo's nd-unfolding. The BASELINE (the mirror unmutated) must pass first. After each mutation, fill_pins.py
refills the pins IN THE MIRROR, as an author would; otherwise the pins test alone would kill every mutant of a bound
file. A mutant SURVIVES if all three suites pass. Each line names the tests that failed. One mutant at a time, at
nice 19.
"""
import argparse
import collections
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[6]
REL = HERE.relative_to(REPO)
CVREL = REL.parent / "class-verifier-20261209"
FLEET_POWER = Path("docs/orchestration/fleet-power")   # the whole dir: its generators read more than one file
VFETCH = REL.parent / "verify-arrays-run-20261211/fetch-20261211T074107Z/s.out"
PFETCH = REL.parent / "arrays-a-run-20261211/fetch-20261211T051000Z/s.out"
PROTECTED_SOURCE = REL.parent.parent / "fd/rpd-reco/d2s0e1-20261127/production-config.ready.json"
INPUTS139 = REL.parent / "inputs-139-20261211/inputs-139.json"
UVERIFY = Path("docs/orchestration/state/v2-20261130/eavail139/binding-u1/receipts")
SUITES = ("test_ensemble_copy.py", "test_ensemble_hpss.py", "test_ensemble_copy_launch.py")
EC, ECL, EH, EHS = "ensemble_copy.py", "ensemble_copy_list.py", "ensemble_hpss.py", "ensemble_hpss.sh"
J, L, C, F, S = "sbatch_ensemble_copy.sh", "copy_login.sh", "connect_ensemble_copy.sh", "copy_fetch.sh", "copy_spec.py"

MUTANTS = [
    # ensemble_copy.py: the fence, the list, pass 1, the copy
    ("C1 the protected list's sha256 not checked", EC,
     '    if hashlib.sha256(text.encode()).hexdigest() != digest:\n        end(9, "FENCE: the embedded',
     '    if False:\n        end(9, "FENCE: the embedded'),
    ("C2 the protected list's count not checked", EC,
     'if len(paths) != 36 or len(set(paths)) != 36 or not all(p.startswith("/") for p in paths):', "if False:"),
    ("C3 ABOVE a protected path accepted", EC, '    if b.startswith(a + "/"):\n        return "ABOVE"',
     '    if False:\n        return "ABOVE"'),
    ("C4 UNDER a protected path accepted", EC, '    if a.startswith(b + "/"):\n        return "UNDER"',
     '    if False:\n        return "UNDER"'),
    ("C5 '..' components accepted", EC, '        if part in ("", ".", ".."):', '        if part in ("",):'),
    ("C6 .tape components accepted", EC, '        if part == ".tape":', "        if False:"),
    ("C7 the realpath not fenced", EC, "    if resolve:\n        check(os.path.realpath(path))", "    if False:\n        pass"),
    ("C8 the list's sha256 not checked", EC, '    if got != a.expect_list_sha256:\n        end(9, "LIST:',
     '    if False:\n        end(9, "LIST:'),
    ("C9 the CFS cap not checked", EC, "    if total > a.cap_bytes:", "    if False:"),
    ("C10 an existing destination accepted", EC, 'end(9, "DEST: %s exists (the copy goes to a NEW directory)" % dest)',
     "pass"),
    ("C11 pass 1: nlink not checked", EC, "s.st_uid != uid or s.st_nlink != 1 or s.st_size != size:\n            end(9,",
     "s.st_uid != uid or s.st_size != size:\n            end(9,"),
    ("C12 pass 1: size not checked", EC, "s.st_uid != uid or s.st_nlink != 1 or s.st_size != size:\n            end(9,",
     "s.st_uid != uid or s.st_nlink != 1:\n            end(9,"),
    ("C13 pass 1: realpath not checked", EC, "        if os.path.realpath(p) != p:", "        if False:"),
    ("C14 the key at the open not checked", EC, "            if key(os.fstat(fd)) != key(before[rel]):",
     "            if False:"),
    ("C15 the key after the read not checked", EC, "        if key(after) != key(before[rel]):", "        if False:"),
    ("C16 the copied size not checked", EC, "            if n != size:\n                end(1,",
     "            if False:\n                end(1,"),
    ("C17 the copied sha256 not checked", EC, '        if digest != "-" and sha != digest:', "        if False:"),
    ("C18 the CFS re-read not compared", EC, "        if (back, back_n) != (sha, n):", "        if False:"),
    ("C19 the last lstat not checked", EC, "            if key(s) != key(before[rel]):", "            if False:"),
    ("C20 the source opened without O_NOFOLLOW", EC, "os.open(fname, os.O_RDONLY | NOATIME | os.O_NOFOLLOW | os.O_NONBLOCK,",
     "os.open(fname, os.O_RDONLY | NOATIME | os.O_NONBLOCK,"),
    ("C21 an unsorted or repeated list accepted", EC,
     "    if not rows or paths != sorted(paths) or len(set(paths)) != len(paths):", "    if not rows:"),
    ("C22 '-' accepted for an evidence file", EC, 'if not (digest == "-" and kind == "rejected") and not',
     'if not (digest == "-") and not'),
    ("C23 a stop after a write reported as rc 9", EC, "    if rc == 9 and WROTE[0]:", "    if False:"),
    ("C24 a linked directory component accepted", EC,
     '        if not stat.S_ISDIR(s.st_mode):\n            end(9, "PASS 1: %s is not a directory',
     '        if False:\n            end(9, "PASS 1: %s is not a directory'),
    ("C25 a dest name with a slash accepted", EC, '    if "/" in a.dest_name:', "    if False:"),
    # ensemble_copy_list.py
    ("L1 a report that is not a PASS accepted", ECL,
     'if cc.get("pass") is not True or cr.get("pass") is not True or rep.get("failed") or rep.get("missing"):',
     "if False:"),
    ("L2 the roster sha not checked", ECL, '    if (rep.get("roster") or {}).get("sha256") != v.ROSTER_SHA:', "    if False:"),
    ("L3 the manifest sha not checked", ECL, '    if (rep.get("manifest") or {}).get("sha256") != manifest_sha:',
     "    if False:"),
    ("L4 the report's members not compared", ECL, "    if set(members) != set(rows):", "    if False:"),
    ("L5 the report's attempts not compared", ECL, '        if members[name].get("attempt") != row["attempt"]:',
     "        if False:"),
    ("L6 the witnesses not compared", ECL, "    if witnesses != sorted(", "    if False and witnesses != sorted("),
    ("L7 an unlisted file in the class root accepted", ECL,
     '            raise Refused("CENSUS: %s is neither evidence nor under a rejected attempt%s"',
     "            continue\n            raise Refused(\"%s%s\""),
    ("L8 an evidence file missing from the census accepted", ECL,
     '    if listed:\n        raise Refused("evidence files missing', '    if False:\n        raise Refused("evidence files missing'),
    ("L9 a special file in the census accepted", ECL,
     '                raise Refused("CENSUS: %s is neither a directory nor a regular file (mode %o)" % (r, s.st_mode))',
     "                pass"),
    ("L10 a receipt not at its pin accepted", ECL, "    if got != digest:\n        raise Refused(",
     "    if False:\n        raise Refused("),
    # ensemble_copy_list.py, the arrays-a layout (director, 2026-12-11)
    ("A1 a declared skip that is not a directory accepted", ECL,
     '                if not stat.S_ISDIR(s.st_mode):\n                    raise Refused("CENSUS: %s is a declared skip',
     '                if False:\n                    raise Refused("CENSUS: %s is a declared skip'),
    ("A2 the skips apply below the top level", ECL, "            if not rel and name in skip:",
     "            if name in skip:"),
    ("A3 the skip names matched by prefix", ECL, "            if not rel and name in skip:",
     "            if not rel and any(name.startswith(x) for x in skip):"),
    ("A4 a pinned path absent from the census accepted", ECL, "    if pins:\n        raise Refused(",
     "    if False:\n        raise Refused("),
    ("A5 a context file outside the pins accepted", ECL, "        elif rel in pins:",
     '        elif rel in pins or rel.split("/")[0] in ("tables", "logs", "main", "repeat", "first", "verify-20261399T999999Z"):'),
    ("A6 a context digest not compared with the pin", ECL, "    if got != pin:\n        raise Refused(",
     "    if False:\n        raise Refused("),
    ("A8 a context file's identity not checked at the open", ECL,
     "        if ident(st) != ident(census_st):", "        if False:"),
    ("A8b a context file's identity not re-checked after the hash", ECL,
     "        if ident(os.fstat(fd)) != ident(census_st) or n != census_st.st_size:", "        if False:"),
    ("A8c a context path not re-checked after the hash", ECL,
     "    if ident(after) != ident(census_st):", "    if False:"),
    ("A8d a hard-linked context file read", ECL, '        if not stat.S_ISREG(st.st_mode) or st.st_uid != os.getuid() or st.st_nlink != 1:',
     '        if not stat.S_ISREG(st.st_mode) or st.st_uid != os.getuid():'),
    ("A8e a FIFO context file opened blocking", ECL, "fd = os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | ec.NOATIME, dir_fd=dfd)", "fd = os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW | ec.NOATIME, dir_fd=dfd)"),
    ("A9 an arrays-a root other than the stage accepted", ECL,
     '        if plain(a.root, "--root") != stage:', '        if False:'),
    ("A10 an unknown layout accepted by build()", ECL, "    if a.layout not in LAYOUTS:", "    if False:"),
    ("A11 an unlocked PW entry accepted", ECL, "            if locked and s.st_mode & 0o222 and not stat.S_ISLNK(s.st_mode):",
     "            if False:"),
    ("A11b an unlocked PW root accepted", ECL, "    if locked and os.lstat(root_path).st_mode & 0o222:", "    if False:"),
    ("A12 the PW lock not required under arrays-a", ECL, "skip, a.skipped, locked=arrays)", "skip, a.skipped)"),
    ("A13 the context kind not in the copy's kinds", EC,
     'KINDS = ("evidence", "rejected", "receipt", "context")', 'KINDS = ("evidence", "rejected", "receipt")'),
    ("A14 any layout accepted by the row", S, 'LAYOUT = re.compile(r"^(reruns|arrays-a|latredump|files)$")',
     'LAYOUT = re.compile(r"^.*$")'),
    ("A14b a row value matched with a trailing newline", S, "            if not isinstance(v, str) or not pat.fullmatch(v):",
     "            if not isinstance(v, str) or not pat.match(v):"),
    ("A14c a reruns row may pin skips or context", S, '    elif skip != [] or ctx != {}:', "    elif False:"),
    ("A14d an unclean context path accepted", S,
     '            if not RELPATH.fullmatch(p) or any(x in (".", "..", ".tape") for x in p.split("/")) or \\\n                    not isinstance(h, str)',
     '            if False and \\\n                    not isinstance(h, str)'),
    ("A14e a context path in a skipped dir accepted", S, '            if p.split("/")[0] in skip:', "            if False:"),
    ("A15 the job does not pass the row's layout", J, '--layout "$S_layout" ', '--layout reruns '),
    ("A16 the row need not agree with the arguments", ECL,
     '    if (r["layout"], r["stage"], r["root"]) != (a.layout, a.stage, a.root):', "    if False:"),
    ("A17 --out inside the root accepted", ECL, '    if (a.out + "/").startswith(root_abs + "/"):', "    if False:"),
    ("A18 an attempt of another shape accepted", ECL, "            if not PW_LAYOUTS[a.layout].fullmatch(att):",
     "            if False:"),
    ("A19 a rejected attempt accepted under arrays-a", ECL, "        if rej:\n", "        if False:\n"),
    ("A21 a context file of another uid read", ECL,
     "        if not stat.S_ISREG(st.st_mode) or st.st_uid != os.getuid() or st.st_nlink != 1:\n            raise Refused(\"the context",
     "        if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1:\n            raise Refused(\"the context"),
    ("A22 a context leaf link followed", ECL, "fd = os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | ec.NOATIME, dir_fd=dfd)", "fd = os.open(parts[-1], os.O_RDONLY | os.O_NONBLOCK | ec.NOATIME, dir_fd=dfd)"),
    ("A23 a receipt or the specs read through a hard link", ECL, '        if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1 or st.st_uid != os.getuid():', '        if not stat.S_ISREG(st.st_mode) or st.st_uid != os.getuid():'),
    ("A23b a receipt or the specs of another uid read", ECL, '        if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1 or st.st_uid != os.getuid():', '        if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1:'),
    ("A24 a receipt opened blocking", ECL, "fd = os.open(name, ec.NOATIME | os.O_NONBLOCK | os.O_NOFOLLOW | os.O_RDONLY, dir_fd=dfd)", "fd = os.open(name, ec.NOATIME | os.O_NOFOLLOW | os.O_RDONLY, dir_fd=dfd)"),
    ("A24b a receipt's leaf link followed", ECL, "fd = os.open(name, ec.NOATIME | os.O_NONBLOCK | os.O_NOFOLLOW | os.O_RDONLY, dir_fd=dfd)", "fd = os.open(name, ec.NOATIME | os.O_NONBLOCK | os.O_RDONLY, dir_fd=dfd)"),
    ("A25 the specs path not fenced", ECL, '    ec.fence(path, protected, "--specs", resolve=False)', "    pass"),
    ("A26 the specs directories not lstat'd", ECL, '    ec.lstat_dirs("/" + parts[0], parts[1:], "--specs", keys)', "    keys = None"),
    ("A27 the row's receipts not compared", ECL,
     '            raise Refused("the class row\'s %s is %r, not the %r given" % (k, recs[k], given[k]))', "            pass"),
    ("A27b the row's report sha256 not compared", ECL, "    for k in sorted(given):",
     '    for k in sorted(set(given) - {"report_sha256"}):'),
    ("A28 the specs bytes not at the bound digest", ECL, "    if got != a.expect_specs_sha256:", "    if False:"),
    ("A29 the root's chain not lstat'd before the census", ECL,
     '    ec.lstat_dirs(root_abs, [], "--root")', "    pass"),
    ("A30b a census file of another uid accepted", ECL,
     "                if locked and (s.st_nlink != 1 or s.st_uid != os.getuid()):",
     "                if locked and (s.st_nlink != 1):"),
    ("A31 a done marker read before it is a census file", ECL,
     '            raise Refused("the done marker %s is not an eligible census file" % done_rel)', "            pass"),
    ("A25b the specs fence resolves before the walk", ECL, '    ec.fence(path, protected, "--specs", resolve=False)',
     '    ec.fence(path, protected, "--specs")'),
    ("A27c the row's manifest path not compared", ECL, "    for k in sorted(given):",
     '    for k in sorted(set(given) - {"manifest"}):'),
    ("A27d the row's repeats path not compared", ECL, "    for k in sorted(given):",
     '    for k in sorted(set(given) - {"repeats"}):'),
    ("A30 a census file of another uid or with links accepted", ECL,
     "                if locked and (s.st_nlink != 1 or s.st_uid != os.getuid()):", "                if False:"),
    ("A20 a rejected attempt present only by evidence", ECL,
     '        if not any(r[0] == "rejected" and r[1].startswith(at(att) + "/") for r in out):',
     '        if not any(r[1].startswith(at(att) + "/") for r in out):'),
    ("L11 a path at two digests accepted", ECL, "                if listed.setdefault(rel, digest) != digest:",
     "                if False:"),
    ("L12 a receipt outside the stage accepted", ECL, '    if not p.startswith(stage + "/"):', "    if False:"),
    ("L13 an existing --out overwritten", ECL, "        if os.path.lexists(a.out):", "        if False:"),
    # ensemble_hpss.py
    ("H1 COPY.SHA256SUMS not at its pin accepted", EH, "    if hashlib.sha256(raw).hexdigest() != digest:", "    if False:"),
    ("H2 sums need not list exactly the list's paths", EH,
     'if not sums_raw.endswith(b"\\n") or sorted(sums) != [r[1] for r in rows]:', 'if not sums_raw.endswith(b"\\n"):'),
    ("H3 the sums need not agree with the list", EH, '        if digest != "-" and sums[rel] != digest:', "        if False:"),
    ("H4 the record's list_sha256 not checked", EH, 'record.get("list_sha256") != a.expect_list_sha256 or ', ""),
    ("H5 pass 1: nlink not checked", EH, "s.st_uid != uid or s.st_nlink != 1 or s.st_size != size:",
     "s.st_uid != uid or s.st_size != size:"),
    ("H6 pass 1: realpath not checked", EH, "        if os.path.realpath(path) != path:", "        if False:"),
    ("H7 a member's digest not checked in the stream", EH, "            if h.n != size or h.h.hexdigest() != digest:",
     "            if h.n != size:"),
    ("H8 the key at the open not checked", EH, "                if key(st0) != keys[name]:", "                if False:"),
    ("H9a the read-back's stream digest not compared", EH, "    ok = got == man and src.h.hexdigest() == want",
     "    ok = got == man"),
    ("H9b the read-back's members not compared", EH, "    ok = got == man and src.h.hexdigest() == want",
     "    ok = src.h.hexdigest() == want"),
    ("H10 tar -tvf not compared", EH, '    if got != want:\n        raise Fail("tar -tvf differs',
     '    if False:\n        raise Fail("tar -tvf differs'),
    ("H11 a changed member accepted after", EH, '    if changed:\n        raise Fail("a member changed")',
     '    if False:\n        raise Fail("a member changed")'),
    # ensemble_hpss.sh
    ("S1 the code pins not checked", EHS, '  [ "$s" = "${f#*:}" ] || bail', "  true || bail"),
    ("S2 outside a Slurm job accepted", EHS, '[ -n "$SLURM_JOB_ID" ] || bail', "true || bail"),
    ("S3 an existing LANE accepted", EHS,
     'for x in "$LANE" "$LANE.partial"; do [ ! -e "$x" ] && [ ! -L "$x" ] || bail "$x exists"; done', ":"),
    ("S4 the quota not checked", EHS, '[ $(( used + need )) -le "$quota" ] || bail', "true || bail"),
    ("S5 an existing archive name accepted", EHS, 'case "$g" in 0) bail "$H already holds an archive or pilot name";;',
     'case "$g" in 0) echo "held";;'),
    ("S6 a failed pilot accepted", EHS, '[ "$pr" -eq 0 ] || bail "the hsi put/get pilot failed', 'true || bail "the hsi put/get pilot failed'),
    ("S7 a failed stream or put accepted", EHS,
     '[ "${ps[0]}" -eq 0 ] && [ "${ps[1]}" -eq 0 ] && [ -s "$O/stream.sha256" ] || {', "true || {"),
    ("S8a a failed hashverify accepted", EHS, '[ "$hc" -eq 0 ] && [ "$hv" -eq 0 ] || bad=1', '[ "$hc" -eq 0 ] || bad=1'),
    ("S8b a failed hashcreate accepted", EHS, '[ "$hc" -eq 0 ] && [ "$hv" -eq 0 ] || bad=1', '[ "$hv" -eq 0 ] || bad=1'),
    ("S9 a failed read-back accepted", EHS,
     '[ "${ps[0]}" -eq 0 ] && [ "${ps[1]}" -eq 0 ] && [ "${ps[2]}" -eq 0 ] && [ "$trc" -eq 0 ] || bad=1', "true || bad=1"),
    ("S10 the tvf step's verdict ignored", EHS, 'step tvf > "$O/tvf-check.txt" 2>&1 || bad=1', 'step tvf > "$O/tvf-check.txt" 2>&1'),
    ("S11 the after step's verdict ignored", EHS, 'step after > "$O/after.txt" 2>&1 || bad=1', 'step after > "$O/after.txt" 2>&1'),
    ("S12 an unfilled placeholder accepted", EHS, '  case "$v" in ""|__*__) bail', '  case "$v" in "") bail'),
    ("S13 any archive name accepted", EHS, "[[ $R =~ ^[A-Za-z0-9][A-Za-z0-9._-]{0,99}$ ]] || bail", "true || bail"),
    ("S14 the dot not escaped in the name check", EHS, "Re=$(printf '%s' \"$R\" | sed 's/[.]/[.]/g')", "Re=$R"),
    # sbatch_ensemble_copy.sh
    ("J1 the job's bound blobs not checked", J, '(cd "$W" && sha256sum -c --quiet "$PW/bound.sha256") || stop', "true || stop"),
    ("J2 the job's wrapper need not be clean", J, '[ "$h" = "$M" ] && [ -z "$st" ] || stop', "true || stop"),
    # J3 retired (s7.3 read 1, BLOCKER 4): the job no longer pre-hashes the list; C8 and
    # test_b4_a_list_one_byte_off_its_sha256_refuses_before_anything_is_written hold the check in ensemble_copy.py
    ("J4 the hpss job's sums need not be at the GO's sha", J,
     '    [ "${s%% *}" = "$SSHA" ] || stop "the copy phase\'s COPY.SHA256SUMS', '    true || stop "the copy phase\'s COPY.SHA256SUMS'),
    ("J5 the job runs outside Slurm", J, '[ -n "$SLURM_JOB_ID" ] || stop "not inside a Slurm job"', "true"),
    ("J6 PW need not be the phase's directory", J, '[ "$PW" = "$CR/$C/$MODE" ] || stop', "true || stop"),
    ("J7 the job's argument count not checked", J, '  list) [ "$#" -eq 4 ] || stop', "  list) true || stop"),
    # copy_login.sh
    ("G1 the login's list need not be at the GO's sha", L,
     '  [ "${s%% *}" = "$LSHA" ] || { echo "STOP the list phase\'s list.tsv is', '  true || { echo "STOP the list phase\'s list.tsv is'),
    ("G2 the login's sums need not be at the GO's sha", L,
     '  [ "${s%% *}" = "$SSHA" ] || { echo "STOP the copy phase\'s COPY.SHA256SUMS is', '  true || { echo "STOP the copy phase\'s COPY.SHA256SUMS is'),
    ("G3 the copy phase need not have ended DONE", L, "  [[ $last =~ ^ENS-COPY\\ DONE\\ .*\\ sums_sha256=$SSHA\\  ]] || {",
     "  true || {"),
    ("G4 a queued enscopy_ job accepted", L, '[ "$nq" = "0" ] || stop', "true || stop"),
    ("G5 an unended cov2d job accepted", L, '[ -z "$cv" ] || stop', "true || stop"),
    ("G6 the pscratch headroom not checked", L, '[ "$head" -ge "$NEED_KIB" ] || stop', "true || stop"),
    ("G7 an existing PW accepted", L, '{ [ -e "$PW" ] || [ -L "$PW" ]; } && { echo "STOP $PW exists"; exit 2; }', ":"),
    ("G8 the login's bound blobs not checked", L, '(cd "$W" && sha256sum -c "$PW/bound.sha256") || stop', "true || stop"),
    ("G9 the job script copy not checked", L,
     '[[ $want =~ ^[0-9a-f]{64}$ ]] && [ "$(sha256sum "$JOB" | cut -d\' \' -f1)" = "$want" ] || stop', "true || stop"),
    ("G10 the time limit not read back", L, 'kv["TimeLimit"] == tl and ', ""),
    ("G11 the job is not xfer", L, "-A m3246 -q xfer -C cron --licenses=SCRATCH", "-A m3246 -q regular -C cron --licenses=SCRATCH"),
    ("G11c the xfer job names no constraint", L, "-q xfer -C cron --licenses=SCRATCH", "-q xfer --licenses=SCRATCH"),
    ("G12 a submitted job not cancelled on failure", L, '[[ $id =~ ^[0-9]+$ ]] && JOBS+=("$id")', '[[ $id =~ ^[0-9]+$ ]] && :'),
    # connect_ensemble_copy.sh
    ("K1 the GO sha not checked", C, '[ "${l%% *}" = "$GOSHA" ] || {', "true || {"),
    ("K2 the snapshot pin not checked", C, '  [ "${s%% *}" = "$3" ] || {', "  true || {"),
    ("K3 the window token not checked", C, '[ -f "$LOCK" ] && /usr/bin/grep -qx "token=$TOKEN" "$LOCK" || {', "true || {"),
    ("K4 battery power accepted", C, 'case "$batt" in "Now drawing from \'AC Power\'"*) ;; *) echo "REFUSED: not on AC power"; exit 3 ;; esac',
     ":"),
    ("K5 a short cert accepted", C, '[ "$left" -ge $(( WALL + 900 )) ] || {', "true || {"),
    ("K6 a control socket used", C, "-o ControlPath=none", "-o ControlPath=auto"),
    ("K7 a non-hex sums sha passed on", C, '[ "$#" -eq 8 ] && [[ "$7" =~ $HEX64 ]] && [[ "$8" =~ $HEX64 ]] ||',
     '[ "$#" -eq 8 ] && [[ "$7" =~ $HEX64 ]] ||'),
    ("K8 --check-only connects", C, '[ "$FLAG" = --check-only ] && { echo "check-only: no connect made"; exit 0; }', ":"),
    # copy_fetch.sh
    ("F1 a failed sacct not reported", F, '|| fail "sacct rc $?"', "|| true"),
    ("F2 the manifest sorted by the locale", F, "export LC_ALL=C ", "export LC_ALL=en_US.UTF-8 "),
    # copy_spec.py
    ("P1 '..' and .tape in a row path accepted", S, 'any(p in (".", "..", ".tape") for p in v.split("/")[1:])', "False"),
    ("P2 a receipt outside the stage accepted", S, '        if not (out[k] + "/").startswith(out["stage"] + "/"):',
     "        if False:"),
    ("P3 half a repeats pair accepted", S, '    if (out["repeats"] == "") != (out["repeats_sha256"] == ""):', "    if False:"),
    ("P4 a non-int cap accepted", S, "    if type(c) is not int or c <= 0:", "    if c <= 0:"),
    ("P5 unknown or missing keys accepted", S, "    if set(r) != set(KEYS):", "    if False:"),
    ("D1 DEST_PARENT back at .../josephrb (ABOVE protected; cov2d B1)", J,
     "DEST_PARENT=/global/cfs/cdirs/m3246/josephrb/ensemble-copy-20261209 ", "DEST_PARENT=/global/cfs/cdirs/m3246/josephrb "),
    ("D2 the login's CR at the user's pscratch root", L, "CR=$P/ensemble-copy-20261209\n", "CR=$P\n"),
    ("D3 the fetch's CR at the user's pscratch root", F, "CR=/pscratch/sd/j/josephrb/ensemble-copy-20261209\n",
     "CR=/pscratch/sd/j/josephrb\n"),
    ("D4 the class row's paths not fenced", S, "    fenced(out, ec.protected_paths() if protected is None else protected)\n", ""),
    ("D5 DEST_PARENT never created", EC,      # re-anchored with read 3 (it matched 0 times after read 2's B1)
     '            fd, k = open_new_dir(base, ufd, os.getuid(), "--dest-parent " + dest_parent)\n',
     '            fd, k = None, None\n'),
    # read 1 (codex-school, abe194e3): one mutant per fix
    ("R1 F1 a receipt opened following symlinks", ECL,
     '    keys = {}\n    ec.lstat_dirs(stage, rel.split("/")[:-1], what, keys)\n    raw = read_own(stage + "/" + rel, what, keys)',
     '    raw = open(stage + "/" + rel, "rb").read()'),
    ("R2 F1 a '..' spelling folded, not refused", ECL,
     '    if not p.startswith("/") or os.path.normpath(p) != p:\n        raise Refused("%s %r is not an absolute, normalized',
     '    p = os.path.normpath(os.path.abspath(p))\n    if False:\n        raise Refused("%s %r is not an absolute, normalized'),
    ("R3 F1 --out not fenced", ECL, '        ec.fence(plain(a.out, "--out"), protected, "--out", resolve=False)\n', ""),
    ("R4 F2 a census directory not fenced", ECL,
     '        ec.fence(here, protected, "the census directory " + (rel or "."))\n', ""),
    ("R5 F3 realpath before the lexical fence", EC, "    check(path)                                   # as written",
     "    check(os.path.realpath(path))\n    check(path)                                   # as written"),
    ("R6 F3 --list opened following a symlink", EC, '    raw = read_regular(a.list, "--list", lkeys)',
     '    raw = open(a.list, "rb").read()'),
    ("R7 F4 a symlinked --dest accepted", EH, '    ec.lstat_dirs(dest, (), "--dest")', '    pass'),
    ("R8 F4 the record's dest not checked", EH, '\\\n            or record.get("dest") != dest or record.get("files") != len(rows):',
     ':'),
    ("R9 F5 '..' or .tape in the HPSS dir accepted", EHS,
     'case "/$H/" in */./*|*/../*|*/.tape/*) bail', 'case "/$H/" in */NEVER/*) bail'),
    ("R10 F6 copy_spec realpath()s a row value on the login", S, "ec.fence(out[k], protected, k, resolve=False)",
     "ec.fence(out[k], protected, k)"),
    ("R11 F6 a stage outside the pscratch root accepted", S,
     '    if not out["stage"].startswith(stage_root + "/"):\n        raise Refuse("stage',
     '    if False:\n        raise Refuse("stage'),
    ("R12 F6 the login reads a symlinked list.tsv", L, '  pdir "$CR/$C/list"; pfile "$CR/$C/list/list.tsv"\n', ""),
    ("R13 F6 the login follows a symlinked class directory", L,
     '  [ -L "$d" ] && { echo "STOP $d is a symlink"; exit 2; }\n', ""),
    ("R14 F6 the hpss login reads a symlinked COPY.SHA256SUMS", L,
     '  pdir "$CR/$C/copy"; pfile "$CR/$C/copy/COPY.SHA256SUMS"; pfile "$CR/$C/copy/copy.out"\n', ""),
    ("R15 F6 the fetch checks only PW for symlinks", F, 'for d in "$CR" "$CR/$C" "$PW"; do            # top-down',
     'for d in "$PW"; do            # top-down'),
    ("R16 F6 the fetch walks a .tape directory", F, '-o -name .tape -printf \'/TAPE\\t%P\\n\' -prune ', ''),
    ("R16b F6 the fetch's .tape report dropped", F, '  [ "$rel" = /TAPE ] && { fail ".tape directory $size: not walked"; continue; }\n', ''),
    ("R17 F6 the fetch follows a symlinked jobid", F,
     '[ ! -L "$PW/$MODE.jobid" ] && [ -f "$PW/$MODE.jobid" ] && id=$(cat', '[ -f "$PW/$MODE.jobid" ] && id=$(cat'),
    ("R18 F6 the job follows a symlinked class directory", J, 'for d in "$CR" "$CR/$C" "$PW"; do pdir "$d"; done\n', ""),
    ("R19 F6 the copy job reads a symlinked list.tsv", J, '    L=$CR/$C/list/list.tsv\n    pdir "$CR/$C/list"; pfile "$L"\n',
     '    L=$CR/$C/list/list.tsv\n'),
    ("R20 F7 a shortened bound.sha256 accepted", J,
     '| LC_ALL=C sort | tr \'\\n\' \' \')" ] || stop "bound.sha256 does not list exactly', ' | LC_ALL=C sort | tr \'\\n\' \' \')" ] || true "bound.sha256 does not list exactly'),
    # R21 retired (s7.3 read 2, MAJOR 1): the job no longer hashes PW's records by path, so it has no pfile to drop;
    # it echoes ensemble_copy.py's DONE-line digests (M1a-M1c, J8, J9 below)
    ("R22 F7 the job overwrites files in PW", J, "set -o noclobber                  # every file", ":                  # every file"),
    ("R23 F8 a launch slug not resolved", ECL, "    a.klass = resolve_class(a.klass)\n", ""),
    # read 2 (delta, codex-school): N1-N3
    ("R24 N1 the login's pfile stats a link's target first", L,
     'pfile() { [ -L "$1" ] && { echo "STOP $1 is a symlink"; exit 2; }; [ -f "$1" ] || { echo "STOP $1 is not a regular file"; exit 2; }; }',
     'pfile() { [ -f "$1" ] || { echo "STOP $1 is not a regular file"; exit 2; }; [ -L "$1" ] && { echo "STOP $1 is a symlink"; exit 2; }; }'),
    ("R25 N1 the login's pdir stats a link's target first", L,
     'pdir() { [ -L "$1" ] && { echo "STOP $1 is a symlink"; exit 2; }; [ -d "$1" ] || { echo "STOP $1 is not a directory"; exit 2; }; }',
     'pdir() { [ -d "$1" ] || { echo "STOP $1 is not a directory"; exit 2; }; [ -L "$1" ] && { echo "STOP $1 is a symlink"; exit 2; }; }'),
    ("R26 N1 the job's pfile stats a link's target first", J,
     'pfile() { [ -L "$1" ] && stop "$1 is a symlink"; [ -f "$1" ] || stop "$1 is not a regular file"; }',
     'pfile() { [ -f "$1" ] || stop "$1 is not a regular file"; [ -L "$1" ] && stop "$1 is a symlink"; }'),
    ("R27 N1 the job's pdir stats a link's target first", J,
     'pdir() { [ -L "$1" ] && stop "$1 is a symlink"; [ -d "$1" ] || stop "$1 is not a directory"; }',
     'pdir() { [ -d "$1" ] || stop "$1 is not a directory"; [ -L "$1" ] && stop "$1 is a symlink"; }'),
    ("R28 N1 the fetch stats a link's target first", F,
     '  [ -L "$d" ] && { echo "STOP no $PW ($d is a symlink)"; exit 2; }\n  [ -d "$d" ] || { echo "STOP no $PW ($d is not a directory)"; exit 2; }',
     '  [ -d "$d" ] || { echo "STOP no $PW ($d is not a directory)"; exit 2; }\n  [ -L "$d" ] && { echo "STOP no $PW ($d is a symlink)"; exit 2; }'),
    ("R29 N2 the fetch globs a linked logs/", F,
     'if [ -L "$PW/logs" ]; then fail "logs is a symlink: not read"; else files+=("$PW"/logs/*); fi', 'files+=("$PW"/logs/*)'),
    ("R29b N2 the fetch globs a linked lane/hpss/", F,
     'if [ -L "$PW/lane" ] || [ -L "$PW/lane/hpss" ]; then fail "lane/hpss is a symlink: not read"; else files+=("$PW"/lane/hpss/*); fi',
     'files+=("$PW"/lane/hpss/*)'),
    ("R30 N2 the fetch hashes a record without its lstat walk", F,
     '  plain "$rel" || { fail "$rel: a symlinked component, or not a regular file: not hashed"; continue; }\n', ""),
    ("R31 N2 the .tape marker is a name a file can have", F, '  [ "$rel" = /TAPE ] && {', '  [ "${rel#/}" = TAPE ] && {'),
    ("R32 N3 --out's directory not lstat'd", ECL,
     '        ec.lstat_dirs(os.path.dirname(a.out), (), "--out\'s directory", okeys)    # no link followed, no realpath()\n',
     "        okeys = None\n"),
    ("R33 N3 the copy's --list directory not lstat'd", EC,
     '    lstat_dirs(os.path.dirname(a.list), (), "--list\'s directory", lkeys)\n', "    lkeys = None\n"),
    ("R34 N3 the hpss --list directory not lstat'd", EH,
     '    ec.lstat_dirs(os.path.dirname(a.list), (), "--list\'s directory")\n', ""),
    ("R35 N3 the hpss --dest realpath()ed before its lexical fence", EH,
     '    ec.fence(dest, protected, "--dest", resolve=False)        # lexically first',
     '    ec.fence(dest, protected, "--dest")        # lexically first'),
    ("R36 N3 --out realpath()ed before its existence check", ECL,
     'ec.fence(plain(a.out, "--out"), protected, "--out", resolve=False)', 'ec.fence(plain(a.out, "--out"), protected, "--out")'),
    ("R37 N3 the copy's --list realpath()ed before its O_NOFOLLOW open", EC,
     '    fence(a.list, protected, "--list", resolve=False)', '    fence(a.list, protected, "--list")'),
    ("P6 any name accepted", S, 'NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,99}$")', 'NAME = re.compile(r"^.+$")'),
    # copy_login.sh revision after tier3-design's parity review (N1 env gate, N3 hold/jobcheck/release, N4 cancel; N5)
    ("V1 N1 a Slurm input variable accepted", L, '[ -z "$bad" ] || { echo "STOP Slurm input variables', 'true || { echo "STOP Slurm input variables'),
    ("V2 N1 SBATCH_* not in the gate", L, 'SBATCH_*|SALLOC_*|', 'SALLOC_*|'),
    ("V3 N1 SLURM_CONF not in the gate", L, '|SLURM_CONF|SLURM_CONF_SERVER|', '|SLURM_CONF_SERVER|'),
    ("V4 N3 the job submitted unheld", L, 'sbatch --parsable --hold -A m3246', 'sbatch --parsable -A m3246'),
    ("V5 N3 released before the jobcheck", L,
     'jobcheck "$id" "$tl" "${J}_$MODE"\n$TO 20 scontrol release "$id" || stop "release $id"\n',
     '$TO 20 scontrol release "$id" || stop "release $id"\njobcheck "$id" "$tl" "${J}_$MODE"\n'),
    ("V6 N3 no jobcheck", L, 'jobcheck "$id" "$tl" "${J}_$MODE"\n', ''),
    ("V7 N3 a running (unheld) record accepted", L,
     'assert kv["JobState"] == "PENDING" and kv["Reason"] in ("JobHeld", "JobHeldUser"), "not held"', 'pass'),
    ("V8 N3 the job name not compared", L, 'assert kv["JobName"] == name and kv["Account"] == "m3246"', 'assert kv["Account"] == "m3246"'),
    ("V9 N3 the account not compared", L, 'kv["JobName"] == name and kv["Account"] == "m3246", "name or account"',
     'kv["JobName"] == name, "name or account"'),
    ("V10 N3 the QOS not compared", L, 'assert kv["QOS"] == "xfer" and ', 'assert '),
    ("V11 N3 more than one node accepted", L, ' and kv["NumNodes"] in ("1", "1-1"), "QOS/TL/nodes"', ', "QOS/TL/nodes"'),
    ("V12 N3 an array accepted", L, 'assert "ArrayJobId" not in vals and "ArrayTaskId" not in vals, "an array"', 'pass'),
    ("V13 N3 another job's record accepted", L, 'assert kv["JobId"] == jid, "JobId " + kv["JobId"]', 'pass'),
    ("V14 N3 a checked key twice accepted", L, 'assert len(vals.get(k, [])) == 1, f"{k} occurs', 'assert len(vals.get(k, [])) >= 1, f"{k} occurs'),
    ("V15 N3 a free-text field may supply a key", L, 'assert k not in FREE and k not in WHOLE', 'assert k not in WHOLE'),
    ("V16 N3 a whole-line field twice accepted", L, 'assert all(n == 1 for n in seen.values())', 'assert True'),
    ("V17 N3 a cluster-routed id released", L, '[ -z "$ROUTED" ] || stop "sbatch printed [$id]: a cluster-routed',
     'ROUTED=; JOBS+=("${id%%;*}"); id=${id%%;*}; true || stop "sbatch printed [$id]: a cluster-routed'),
    ("V18 N3 a non-id accepted", L, '[[ $id =~ ^[0-9]+$ ]] || stop "sbatch printed [$id], not a job id', 'true || stop "sbatch printed [$id], not a job id'),
    ("V19 N4 no cancel of what the look finds", L, '  if rows=$(mine); then ids=$(printf', '  if rows=$(mine); then rows=; ids=$(printf'),
    ("V20 N4 the job's name not armed for the cancel", L, 'NAMES=("${J}_$MODE")\n', 'NAMES=()\n'),
    ("V21 N4 a failed cancel reported as done", L, '  if [ "$rc" -eq 0 ]; then msg="cancelled', '  rc=0; if [ "$rc" -eq 0 ]; then msg="cancelled'),
    ("V22 N4 a released job cancelled on exit", L, '  DONE=1\n  echo "$1" >> "$PW/logs/login.log"', '  echo "$1" >> "$PW/logs/login.log"'),
    ("V23 N4 the jobcheck's scontrol without a timeout", L, 'sj=$($TO 20 scontrol show job "$1")', 'sj=$(scontrol show job "$1")'),
    ("V24 N4 sbatch without a timeout", L, 'out=$($TO 60 sbatch --parsable', 'out=$(sbatch --parsable'),
    ("V25 N4 a failed release not stopped", L, '$TO 20 scontrol release "$id" || stop "release $id"', '$TO 20 scontrol release "$id" || true'),
    ("V26 N5 the copy reads without O_NOATIME on Linux", EC, '        require_noatime()\n        copy(a, protected, hook)', '        copy(a, protected, hook)'),
    ("V27 N5 the list reads without O_NOATIME on Linux", ECL, '        ec.require_noatime()\n', ''),
    ("V28 N5 the O_NOATIME rule never refuses", EC, '    if NEED_NOATIME and not NOATIME:', '    if False:'),
    # revision read 1's findings B1-B8 (copy_login.sh)
    ("W1 B1 the query clients' settings kept", L, 'echo "login env: $v unset (a Slurm client setting)"; unset "$v"', 'echo "login env: $v unset (a Slurm client setting)"'),
    ("W2 B1 SLURM_HINT not gated", L, '|SLURM_CONF_SERVER|SLURM_HINT)', '|SLURM_CONF_SERVER)'),
    ("W3 B2 the name cancel ignores the working directory", L, 'index(names, " " $2 " ") && $4 == pw)', 'index(names, " " $2 " "))'),
    ("W4 B3 an id printed before a failed sbatch not armed", L,
     '[[ $id =~ ^[0-9]+$ ]] && JOBS+=("$id")              # armed before sbatch\'s rc is read (B3)\n[[ $id =~ ^[0-9]+\\;[A-Za-z0-9_-]+$ ]] && ROUTED=$id # held on another cluster: cancelled there (B4)\n[ "$src" = 0 ] || stop "sbatch rc $src, printed [$id]"\n',
     '[[ $id =~ ^[0-9]+\\;[A-Za-z0-9_-]+$ ]] && ROUTED=$id # held on another cluster: cancelled there (B4)\n[ "$src" = 0 ] || stop "sbatch rc $src, printed [$id]"\n[[ $id =~ ^[0-9]+$ ]] && JOBS+=("$id")\n'),
    ("W5 B3 no second look", L, '    sleep "$PAUSE"\n    if rows=$(mine); then', '    if false; then'),
    ("W6 B3 the armed ids skipped when the look fails", L, '  ids=$(printf \'%s\\n\' "${JOBS[@]}")  ', '  ids=  '),
    ("W7 B4 a cluster-routed job not cancelled", L, '    $TO 20 scancel -M "${ROUTED#*;}" "${ROUTED%%;*}" || rc=1', '    :'),
    ("W8 B4 a cluster-routed id not recorded", L, '&& ROUTED=$id # held on another cluster', '&& : # held on another cluster'),
    ("W9 B5 no KILL after the timeout", L, 'TO="timeout -k 5"', 'TO="timeout"'),
    ("W10 B6 the first line need not be the job's header", L, 'assert text and re.match(r"JobId="', 'assert True or re.match(r"JobId="'),
    ("W11 B6 more than one record accepted", L, 'if l.startswith("JobId=")) == 1, "not exactly one record"', 'if l.startswith("JobId=")) >= 1, "not exactly one record"'),
    ("W12 B7 no --chdir", L, '--chdir "$PW" -o "$PW/logs/%x_%j.out"', '-o "$PW/logs/%x_%j.out"'),
    ("W13 B7 the WorkDir not compared", L, 'assert whole.get("WorkDir") == pw', 'assert True'),
    ("W14 B8 the tee not drained", L, '    [ -s "$PW/logs/tee.rc" ] && { TRC=', '    false && { TRC='),
    ("W15 B8 a dead tee reported as a clean exit", L, '[ "$TRC" = 0 ] && exit 0\n', 'exit 0\n'),
    ("W16 B8 SUBMITTED only through the tee", L, '  exec 1>&3 2>&3\n', ''),
    # the real NERSC xfer record (cov2d's raw quote of job 63018083, 2026-12-11)
    ("W17 a comment line of its own refused", L, '    if m and m.group(1) in FREE:\n        seen[m.group(1)] = seen.get(m.group(1), 0) + 1\n        continue\n', ''),
    ("W18 Licenses not checked", L, 'assert any(re.fullmatch(r"scratch:[1-9][0-9]*", x)', 'assert True or any(re.fullmatch(r"scratch:[1-9][0-9]*", x)'),
    ("W19 Licenses compared case-sensitively", L, 'vals["Licenses"][0].lower().split(",")', 'vals["Licenses"][0].split(",")'),
    ("W20 Licenses may repeat", L, 'assert len(vals.get("Licenses", [])) == 1,', 'assert len(vals.get("Licenses", [])) >= 1,'),
    # revision read 2 (codex-school2 HIGH, the last read)
    ("W21 r2 a bar in a WorkDir poses as this PW", L, '(NF == 4 && index(names,', '(index(names,'),
    ("W22 r2 an id found on the first look left out of the report", L, "; ids=${ids//$'\\n'/ }\n", "; ids=\n"),
    ("W23 r2 the second look's re-cancel rc not reported", L, '$TO 20 scancel $left; r2=$?; }', '$TO 20 scancel $left; }'),
    ("W24 r2 end= written to the tee after the release", L, '$TO 20 scontrol release "$id" || stop "release $id"\n',
     '$TO 20 scontrol release "$id" || stop "release $id"\necho "end=$(date -u +%FT%TZ)"\n'),
    ("W25 r2 a record extended past a blank line", L, 'assert all(text), "a blank line inside', 'assert True, "a blank line inside'),
    ("W26 r2 the record keeps its blank lines out of sight", L, 'sys.stdin.read().strip().split("\\n")]', 'sys.stdin.read().strip().split("\\n") if l.strip()]'),
    # the files layout (inputs139: cv.npz and the 8 139 denominators, the director 2026-12-11)
    ("X1 a files row may name receipts", S, '    if files and any(r[k] is not None for k in RECEIPT_KEYS):', '    if False:'),
    ("X2 a files row may skip", S, '        if skip != []:\n            raise Refuse("a files row pins no skip")',
     '        if False:\n            raise Refuse("a files row pins no skip")'),
    ("X3 a files row may pin nothing", S, '        if not isinstance(ctx, dict) or not ctx:\n            raise Refuse("context must be a non-empty object for a files row")',
     '        if not isinstance(ctx, dict):\n            raise Refuse("context must be a non-empty object for a files row")'),
    ("X4 a pin's size not an int", S, 'type(pin["size"]) is not int or pin["size"] < 0:', 'pin["size"] is None:'),
    ("X5 a negative size accepted", S, 'type(pin["size"]) is not int or pin["size"] < 0:', 'type(pin["size"]) is not int or pin["size"] < -1:'),
    ("X6 a pin's '..' component accepted", S,
     '.tape") for x in p.split("/")) or \\\n                    not isinstance(pin, dict)',
     '.tape") for x in []) or \\\n                    not isinstance(pin, dict)'),
    ("X7 a files root other than the stage", S, '        if out["root"] != out["stage"]:', '        if False:'),
    ("X8 the pinned sizes may exceed the cap", S, 'if out["layout"] == "files" and sum(pin["size"] for pin in ctx.values()) > c:', 'if False:'),
    ("X9 other layouts may leave receipts null", S, '(k in ("repeats", "repeats_sha256") or (files and k in RECEIPT_KEYS))',
     '(k in ("repeats", "repeats_sha256") or k in RECEIPT_KEYS)'),
    ("Y1 the files list takes receipt arguments", ECL, '    if any(getattr(a, k) is not None for k in RECEIPT_ARGS):', '    if False:'),
    ("Y2 the files list takes another root", ECL, '    if plain(a.root, "--root") != stage:\n        raise Refused("the files',
     '    if False:\n        raise Refused("the files'),
    ("Y3 the files list written inside the stage", ECL,
     '    if (a.out + "/").startswith(stage + "/"):', '    if False:'),
    ("Y4 the files stage not fenced before the specs are read", ECL,
     '    ec.fence(stage, protected, "--stage", resolve=False)', '    pass'),
    ("Y5 a pin looked up before its directories are lstat'd", ECL,
     '        ec.lstat_dirs(stage, rel.split("/")[:-1], "the pinned file " + rel)', '        pass'),
    ("Y6 a pinned file need not be regular", ECL, '        if not stat.S_ISREG(st.st_mode):\n            raise Refused("the pinned file', '        if False:\n            raise Refused("the pinned file'),
    ("Y7 a pinned file's size not checked", ECL, '        if st.st_size != pin["size"]:', '        if False:'),
    ("Y8 the files layout not dispatched", ECL, '    if a.layout == "files":\n        return build_files(a, protected)\n', ''),
    ("Y9 the other layouts' receipts not required", ECL, '        if getattr(a, k) is None:\n            raise Refused("the %s layout needs',
     '        if False:\n            raise Refused("the %s layout needs'),
    ("Y10 a files class name not checked", ECL, '    if not copy_spec.CLASS.fullmatch(a.klass):\n        raise Refused("class %r is not a class name" % a.klass)',
     '    if False:\n        raise Refused("class %r is not a class name" % a.klass)'),
    ("Z1 the job passes receipts for a files row", J, '    [ "$S_layout" = files ] && rec=()', '    :'),
    ("Z2 the job never passes receipts", J, '    [ "$S_layout" = files ] && rec=()', '    rec=()'),
    # read 1 of the files layout (codex-school2, high): B1 list half (Y5 above), M1, M2
    ("X10 a files row has no canonical list sha", S, '        if out["layout"] == "files" else ""', '        if False else ""'),
    ("Z3 the copy takes any list the GO names", J, '    [ "$S_layout" != files ] || [ "$LSHA" = "$S_files_list_sha256" ]',
     '    true || [ "$LSHA" = "$S_files_list_sha256" ]'),
    ("C26 the source open may block on a FIFO", EC, "| os.O_NOFOLLOW | os.O_NONBLOCK,   # a FIFO", "| os.O_NOFOLLOW,   # a FIFO"),
    ("C27 a growing source streamed past its listed size", EC, "                            if n > size:         # a growing",
     "                            if False:         # a growing"),
    # the latredump layout (ibu-chi's laterals branch; tier3 tests, 2026-12-12)
    ("LR1 a latredump attempt may nest", ECL, 'ATTEMPT_LATREDUMP = re.compile(r"(main|repeat)/[A-Za-z0-9_+-]+")',
     'ATTEMPT_LATREDUMP = re.compile(r"(main|repeat)/.+")'),
    ("LR2 a latredump attempt may name any pass", ECL, 'ATTEMPT_LATREDUMP = re.compile(r"(main|repeat)/[A-Za-z0-9_+-]+")',
     'ATTEMPT_LATREDUMP = re.compile(r"[A-Za-z0-9_+-]+/[A-Za-z0-9_+-]+")'),
    ("LR3 latredump takes the arrays-a attempt shape", ECL,
     'PW_LAYOUTS = {"arrays-a": ATTEMPT_ARRAYS_A, "latredump": ATTEMPT_LATREDUMP}',
     'PW_LAYOUTS = {"arrays-a": ATTEMPT_ARRAYS_A, "latredump": ATTEMPT_ARRAYS_A}'),
    ("LR4 latredump is not a PW layout", ECL, 'PW_LAYOUTS = {"arrays-a": ATTEMPT_ARRAYS_A, "latredump": ATTEMPT_LATREDUMP}',
     'PW_LAYOUTS = {"arrays-a": ATTEMPT_ARRAYS_A}'),
    ("LR5 a latredump spec keeps no skip or context", S, 'if out["layout"] in ("arrays-a", "latredump"):',
     'if out["layout"] in ("arrays-a",):'),
    # D01 (the director, 2026-12-13/14): a STOP before any printed job id sets this login's PW aside
    ("D01 a STOP does not set PW aside", L,
     '  setaside                                           # D01: acts only while PWINO is set (no sbatch output yet)\n', ''),
    ("D02 the aside is not bound to PW's inode", L, '[ "$(ls -di -- "$PW" | awk \'NR == 1 {print $1}\')" = "$PWINO" ]', 'true'),
    ("D03 sbatch output does not keep PW", L, '[ -z "$out" ] || PWINO=', '[ -z "$out" ] || true'),
    ("D04 a silent sbatch needs no clean cancel", L, 'if [ -n "$SBRAN" ] && [ -z "$CANCEL_CLEAN" ]; then', 'if false; then'),
    ("D05 a failed cancel counts as clean", L, '[ "$rc" -eq 0 ] && CANCEL_CLEAN=1', 'CANCEL_CLEAN=1'),
    ("D06 sbatch is never marked as run", L, 'SBRAN=1 ', 'SBRAN= '),
    # CFS-copy read 1 BLOCKER 2: every open/mkdir/link/unlink relative to a directory descriptor (s7.3, 2026-12-13)
    ("B2a directories opened without O_NOFOLLOW", EC, "DIRFLAGS = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW",
     "DIRFLAGS = os.O_RDONLY | os.O_DIRECTORY"),
    ("B2b an opened directory need not be pass 1's", EC,
     "            if keys is not None and dkey(os.fstat(fd)) != keys.get(path):", "            if False:"),
    ("B2c the source opened by its full path", EC, "                fd = os.open(fname, os.O_RDONLY | NOATIME",
     "                fd = os.open(src, os.O_RDONLY | NOATIME"),
    ("B2d the source's directory reached without pass 1's keys", EC,
     "            sfd = open_dirs(stage, parts[:-1], rel, keys)\n            try:\n                fd = os.open(",
     "            sfd = open_dirs(stage, parts[:-1], rel)\n            try:\n                fd = os.open("),
    ("B2e the after-read stat by the full path", EC, "                after = os.stat(fname, dir_fd=sfd, follow_symlinks=False)",
     "                after = os.lstat(src)"),
    ("B2f the partial created by its full path", EC,
     "out = os.open(pname, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o640, dir_fd=ofd)",
     "out = os.open(part, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o640)"),
    ("B2g the partial re-read by its full path", EC, "back, back_n = hash_file(pname, ofd, part)",
     "back, back_n = hash_file(part, None, part)"),
    ("B2h the partial published by its full path", EC,
     "os.link(pname, fname, src_dir_fd=ofd, dst_dir_fd=ofd, follow_symlinks=False)", "os.link(part, final)"),
    ("B2i the partial removed by its full path", EC, "os.unlink(pname, dir_fd=ofd)", "os.unlink(part)"),
    ("B2j the last lstat by the full path", EC, "                s = os.stat(parts[-1], dir_fd=sfd, follow_symlinks=False)",
     '                s = os.lstat(stage + "/" + rel)'),
    ("B2k the destination directories not re-reached at the end", EC,
     '            os.close(open_dirs(dest, sub, "the destination", dkeys))', "            pass"),
    ("B2l the list read by its full path", EC, "fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW, dir_fd=dfd)",
     "fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)"),
    ("B2m the destination's parent reached without pass 1's keys", EC,
     'dpfd = open_dirs(a.dest_parent, (), "--dest-parent", keys)', 'dpfd = open_dirs(a.dest_parent, (), "--dest-parent")'),
    ("B2n a directory this run made opened following a link", EC,
     "    fd = os.open(name, DIRFLAGS, dir_fd=pfd)\n    try:\n        s = os.fstat(fd)",
     "    fd = os.open(name, os.O_RDONLY | os.O_DIRECTORY, dir_fd=pfd)\n    try:\n        s = os.fstat(fd)"),
    ("B2o DEST_PARENT made by its full path", EC,
     '            fd, k = open_new_dir(base, ufd, os.getuid(), "--dest-parent " + dest_parent)\n',
     "            os.mkdir(dest_parent, 0o750)\n            fd = os.open(base, DIRFLAGS, dir_fd=ufd)\n"
     "            k = dkey(os.fstat(fd))\n"),
    ("B2p the list's receipts and specs read by their full path", ECL,
     "fd = os.open(name, ec.NOATIME | os.O_NONBLOCK | os.O_NOFOLLOW | os.O_RDONLY, dir_fd=dfd)",
     "fd = os.open(path, ec.NOATIME | os.O_NONBLOCK | os.O_NOFOLLOW | os.O_RDONLY)"),
    ("B2q the list's context file opened by its full path", ECL,
     "fd = os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | ec.NOATIME, dir_fd=dfd)",
     'fd = os.open(root_abs + "/" + rel, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | ec.NOATIME)'),
    ("B2r the list written by its full path", ECL,
     "fd = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o666, dir_fd=dfd)",
     "fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o666)"),
    ("B2s the list's context file not re-reached after the hash", ECL,
     "        after = os.stat(parts[-1], dir_fd=dfd, follow_symlinks=False)\n",
     "        after = census_st\n"),
    ("B2t the list's context directory re-reached without the lstat's keys", ECL,
     "        dfd = ec.open_dirs(root_abs, parts[:-1], what, keys)\n    except ec.Stop as exc:",
     "        dfd = ec.open_dirs(root_abs, parts[:-1], what)\n    except ec.Stop as exc:"),
    # s7.3 read 1 (codex-school2 at f51f7e30; director rulings 13T16:2xZ): a mutant per BLOCKER fix and MAJOR test gap
    ("B1a a substitute directory accepted after a mkdir", EC,
     "        if s.st_uid != uid or s.st_nlink != 2 or os.listdir(fd):", "        if False:"),
    ("B2u a re-observed directory re-baselined", EC, "            if keys.setdefault(path, dkey(s)) != dkey(s):",
     "            keys[path] = dkey(s)\n            if False:"),
    ("B2v the made DEST_PARENT's key not bound", EC,      # re-anchored with read 3 (0 matches after read 2's B1)
     '            fd, k = open_new_dir(base, ufd, os.getuid(), "--dest-parent " + dest_parent)\n',
     '            fd, k = open_new_dir(base, ufd, os.getuid(), "--dest-parent " + dest_parent)\n'
     '            os.close(fd)\n            return\n'),
    ("B2w the list's ancestry not keyed", EC, '    raw = read_regular(a.list, "--list", lkeys)',
     '    raw = read_regular(a.list, "--list")'),
    ("B2x a receipt not re-reached after its read", ECL,
     '    still(head, name, st, what, path, keys, "was replaced while it was read")\n', ""),
    ("B2y --out not re-reached after the write", ECL,
     '    still(head, name, st, "--out", path, keys, "moved while the list was written")\n', ""),
    ("B4a the records not written into --record-dir", EC,
     '                wrote = {"COPY.SHA256SUMS": write_new("COPY.SHA256SUMS", sums_text, rfd),\n'
     '                         "COPY-RECORD.json": write_new("COPY-RECORD.json", record_text, rfd)}',
     '                wrote = {"COPY.SHA256SUMS": None,\n'
     '                         "COPY-RECORD.json": None}'),
    ("B4b --record-dir written by its path", EC, 'rfd = open_dirs(a.record_dir, (), "--record-dir", rkeys)\n            try:\n                wrote = {',
     'rfd = os.open(a.record_dir, os.O_RDONLY | os.O_DIRECTORY)\n            try:\n                wrote = {'),
    ("B4c the job passes no --record-dir", J, ' --cap-bytes "$S_cap_bytes" --record-dir "$PW"\n', ' --cap-bytes "$S_cap_bytes"\n'),
    ("B4d an existing record in --record-dir accepted", EC,
     '                    end(9, "RECORD: %s/%s exists (the records go to NEW files)" % (a.record_dir, x))', "                    pass"),
    # s7.3 read 2 (codex-school2 at 0feb44aa): a mutant per BLOCKER/MAJOR fix and the MINOR fd fix
    ("B1b an existing DEST_PARENT not keyed from its descriptor", EC,
     "                k = dkey(os.fstat(fd))\n            finally:\n                os.close(fd)\n            fd = None\n"
     "        if fd is not None:\n            os.close(fd)\n        if keys.setdefault(dest_parent, k) != k:",
     "                k = None\n            finally:\n                os.close(fd)\n            fd = None\n"
     "        if fd is not None:\n            os.close(fd)\n        if k is not None and keys.setdefault(dest_parent, k) != k:"),
    ("B1c an existing DEST_PARENT opened following a link", EC, "            fd = os.open(base, DIRFLAGS, dir_fd=ufd)",
     "            fd = os.open(base, os.O_RDONLY | os.O_DIRECTORY, dir_fd=ufd)"),
    ("M1a the records not re-hashed after the writes", EC,
     '                    if hash_file(x, rfd, "RECORD: %s/%s" % (a.record_dir, x), wrote[x]) != (',
     '                    if False and hash_file(x, rfd, "RECORD: %s/%s" % (a.record_dir, x), wrote[x]) != ('),
    ("M1b --record-dir re-reached without its keys after the writes", EC,
     'rfd = open_dirs(a.record_dir, (), "--record-dir", rkeys)\n            try:\n                for x, text in',
     'rfd = open_dirs(a.record_dir, (), "--record-dir")\n            try:\n                for x, text in'),
    ("M1c the DONE line's record digest not the record's", EC,
     "hashlib.sha256(record_text.encode()).hexdigest(), ATIME_MOVED[0]))", "sums_sha, ATIME_MOVED[0]))"),
    ("J8 the job hashes PW's record by path", J, '      echo "${BASH_REMATCH[2]}  $PW/COPY-RECORD.json"',
     '      sha256sum "$PW/COPY-RECORD.json"'),
    ("J9 the job hashes PW's list by path", J, '      echo "${BASH_REMATCH[2]}  $PW/list.tsv"', '      sha256sum "$PW/list.tsv"'),
    ("J10 the lister's closing line need not name PW's list", J,
     ' && [ "${BASH_REMATCH[1]}" = "$PW/list.tsv" ] \\\n', ' \\\n'),
    ("C28 read_regular leaks its descriptor when fdopen fails", EC,
     "    except BaseException:                         # read 2, MINOR: the descriptor never leaks\n        os.close(fd)\n",
     "    except BaseException:                         # read 2, MINOR: the descriptor never leaks\n"),
    # s7.3 read 3 (codex-school2 at 0c695ef6): the BLOCKER (the job's verdict line) and both MAJORs
    ("J11 the job reads its verdict line back from the log by path", J,
     '  last=$(set -o pipefail; "$@" 2> "$out.err" | tee /dev/fd/3 | tail -n 1)\n  rc=$?\n',
     '  "$@" 2> "$out.err" >&3\n  rc=$?\n  last=$(tail -n 1 "$out.out")\n'),
    ("J12 the phase-log check ignored", J, '\' "$out.out" "$last" || stop "the phase log check failed (read 3, BLOCKER)"',
     '\' "$out.out" "$last" || true'),
    ("J13 a DONE line with trailing fields accepted", J, "atime_moved=[0-9]+$ ]]", "atime_moved=[0-9]+ ]]"),
    ("M1d a record read back without its identity", EC,
     "        if want is not None and (dkey(st), st.st_uid, st.st_nlink, st.st_size) != want:", "        if False:"),
    ("M1e the record names not re-checked after the read-back", EC,
     "                    if (dkey(s), s.st_uid, s.st_nlink, s.st_size) != wrote[x]:", "                    if False:"),
    ("M1f --record-dir re-reached without its keys after the read-back", EC,
     'rfd = open_dirs(a.record_dir, (), "--record-dir", rkeys)\n            try:\n                for x in ("COPY.SHA256SUMS", "COPY-RECORD.json"):\n                    try:',
     'rfd = open_dirs(a.record_dir, (), "--record-dir")\n            try:\n                for x in ("COPY.SHA256SUMS", "COPY-RECORD.json"):\n                    try:'),
    ("M2a the list written in another encoding than the one hashed", ECL, "        ec.write_all(fd, raw)\n",
     '        ec.write_all(fd, raw.decode("utf-8").encode("latin-1"))\n'),
    ("C29 make_dest_parent leaks the leaf descriptor when fstat fails", EC,
     "            try:\n                k = dkey(os.fstat(fd))\n            finally:\n                os.close(fd)\n",
     "            k = dkey(os.fstat(fd))\n            os.close(fd)\n"),
    # s7.3 read 4 (NEW MAJOR): the phase-log check compares bytes, as tail and $(...) see them
    ("J14 the phase-log check compares decoded text", J,
     'body = data[:-1] if data.endswith(b"\\n") else data   # as tail -n 1 then $(...): LF lines, bytes, NULs dropped\n'
     'if body.rsplit(b"\\n", 1)[-1].replace(b"\\0", b"") != os.fsencode(last):    # read 4: bytes, never decoded text\n',
     'lines = data.decode("utf-8", "replace").splitlines()\nif (lines[-1] if lines else "") != last:\n'),
    # not mutated: hash_file without O_NONBLOCK. Its kill is a hang on the FIFO test (the runner's 1800 s suite
    # timeout), so the FIFO test is the guard: test_major1_a_record_swapped_for_a_fifo_refuses_without_blocking
]


def mirror(root):
    dst = root / "repo"
    for rel in (REL, CVREL, FLEET_POWER):   # FLEET_POWER: fill_pins.py renders from it (#2167; fs4, 2026-12-14)
        (dst / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(REPO / rel, dst / rel, ignore=shutil.ignore_patterns("__pycache__", "mutants-*.txt", "read-*"))
    steps = sorted(p.relative_to(REPO) for p in (REPO / UVERIFY).glob("fetch-u[ac]-*/out/lane*/out/steps.json"))
    for rel in (VFETCH, PFETCH, INPUTS139, *steps):    # the universes and inputs139 receipts (Spec; ArraysARealPW)
        (dst / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(REPO / rel, dst / rel)
    (dst / PROTECTED_SOURCE).parent.mkdir(parents=True)
    shutil.copy(REPO / PROTECTED_SOURCE, dst / PROTECTED_SOURCE)
    shutil.copy(REPO / ".git", dst / ".git") if (REPO / ".git").is_file() else os.symlink(REPO / ".git", dst / ".git")
    os.symlink(REPO / "nd-unfolding", dst / "nd-unfolding")
    return dst / REL


SKIPPED = re.compile(r" \.\.\. skipped (['\"])(.*)\1$")   # the reason's repr: double quotes when it holds a '
SUMMARY_SKIPS = re.compile(r"^(?:OK|FAILED) \(.*\bskipped=(\d+)")
UNPARSED = "UNPARSED: skips the summary counts but no reason line names"
POWER_SKIP = "power predicate"      # fleet_test_support.fleet_checkout's SkipTest (DIR-RULING-POWER-SKIP-20261214)


MIRROR_GIT = "the worktree's .git file copied (a gitfile to its gitdir) or a symlink to the repo's .git dir"


def run(pkg, suites=SUITES, skips=None):
    """Each suite verbose, so every skip is counted BY REASON into ``skips`` (a Counter of (suite, reason))."""
    # FLEET_HOSTS_REPO: the real checkout fleet_test_support reads fleet-hosts.txt from in a mirror (#2187,
    # DIR-RULING-POWER-SKIP-20261214: it then ERRORs, never skips); this mirror also carries the worktree's .git file
    env = dict(os.environ, OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1",
               FLEET_HOSTS_REPO=os.environ.get("FLEET_HOSTS_REPO", str(REPO)))
    fails, tails, ok = [], [], True
    for suite in suites:
        t = subprocess.run(["nice", "-n", "19", sys.executable, "-B", str(pkg / suite), "-v"], capture_output=True,
                           text=True, timeout=1800, env=env)
        ok = ok and t.returncode == 0
        fails += [l.split(" (")[0] for l in t.stderr.splitlines() if l.startswith(("FAIL:", "ERROR:"))]
        tails += ["%s %s" % (suite, " ".join(l for l in t.stderr.splitlines() if l.startswith(("Ran ", "OK", "FAILED"))))]
        if skips is not None:
            named = 0
            for l in t.stderr.splitlines():
                m = SKIPPED.search(l)
                if m:
                    skips[(suite, m.group(2))] += 1
                    named += 1
            total = sum(int(m.group(1)) for m in map(SUMMARY_SKIPS.match, t.stderr.splitlines()) if m)
            if total != named:          # fail closed: a reason the parser misses is still counted, and is BAD
                skips[(suite, UNPARSED)] += total - named
    return ok, "; ".join(fails + tails)


def skip_gate(mirror_skips, live_skips):
    """The baseline's skips: none from the power predicate, and the same total as the live tree's (a mirror without
    .git skips every launcher test on Linux and would still PASS: DIR-RULING-POWER-SKIP-20261214). '' when good."""
    power = sum(n for (_, r), n in mirror_skips.items() if POWER_SKIP in r)
    bad = ["%d skips without a parsed reason" % n for (_, r), n in mirror_skips.items() if r == UNPARSED]
    bad += ["live tree: %d skips without a parsed reason" % n for (_, r), n in live_skips.items() if r == UNPARSED]
    if power:
        bad.append("%d power-predicate skips" % power)
    if sum(mirror_skips.values()) != sum(live_skips.values()):
        bad.append("mirror skips %d != live tree skips %d" % (sum(mirror_skips.values()), sum(live_skips.values())))
    return "; ".join(bad)


def show_skips(skips):
    return "{%s}" % ", ".join("%s: %r x%d" % (s, r, n) for (s, r), n in sorted(skips.items()))


def one(tmp, i, mutant, suites=SUITES):
    name, rel, old, new = mutant
    pkg = mirror(tmp / ("m%d" % i))
    try:
        f = pkg / rel
        src = f.read_text()
        if src.count(old) != 1:
            return name, None, "NOT APPLIED (%d matches)" % src.count(old)
        f.write_text(src.replace(old, new))
        p = subprocess.run([sys.executable, "-B", str(pkg / "fill_pins.py")], capture_output=True, text=True)
        if p.returncode != 0:
            return name, None, "NOT APPLIED (fill_pins rc %d: %s)" % (p.returncode, p.stderr.strip()[-200:])
        return (name,) + run(pkg, suites)
    finally:
        shutil.rmtree(tmp / ("m%d" % i))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=HERE / "mutants-ensemble-copy.txt")
    ap.add_argument("--only", nargs="+", help="run only these mutants (their first token, e.g. C1)")
    ap.add_argument("--baseline-only", action="store_true", help="stop after the baseline (exit 0 on PASS)")
    ap.add_argument("--suites", nargs="+", choices=SUITES, default=list(SUITES),
                    help="run only these suites (the VM runs copy+hpss: the launch suite's safe_dir needs BSD stat)")
    a = ap.parse_args(argv)
    chosen = [m for m in MUTANTS if not a.only or m[0].split()[0] in a.only]
    if a.only and len(chosen) != len(set(a.only)):
        ap.error("--only names %s, which are not mutants" % sorted(set(a.only) - {m[0].split()[0] for m in chosen}))
    head = subprocess.run(["git", "-C", str(HERE), "rev-parse", "HEAD"], capture_output=True, text=True, check=True)
    st = subprocess.run(["git", "-C", str(HERE), "status", "--porcelain", "--", "."], capture_output=True, text=True,
                        check=True)
    only = " only=%s" % " ".join(a.only) if a.only else ""
    only += " suites=%s" % " ".join(a.suites) if a.suites != list(SUITES) else ""
    lines, survived = ["HEAD %s package porcelain=[%s]%s" % (head.stdout.strip(), st.stdout.strip(), only)], 0
    with tempfile.TemporaryDirectory(prefix="enscopy-mut-") as tmp:
        tmp = Path(tmp)
        live, mirrored = collections.Counter(), collections.Counter()
        run(HERE, a.suites, live)       # the live tree, unmutated, read-only: its skip count is the reference
        ok, info = run(mirror(tmp / "base"), a.suites, mirrored)
        bad = skip_gate(mirrored, live)
        lines.append("BASELINE %s  %s" % ("BAD (%s)" % bad if bad and ok else "PASS" if ok else "FAIL", info))
        lines.append("BASELINE SKIPS by reason: mirror total %d %s; live tree total %d %s; mirror .git: %s; FLEET_HOSTS_REPO=%s" % (
            sum(mirrored.values()), show_skips(mirrored), sum(live.values()), show_skips(live), MIRROR_GIT,
            os.environ.get("FLEET_HOSTS_REPO", str(REPO))))
        print("\n".join(lines[-2:]), flush=True)
        if not ok or bad:
            a.out.write_text("\n".join(lines) + "\n")
            return 2
        if a.baseline_only:
            a.out.write_text("\n".join(lines) + "\n")
            return 0
        for i, m in enumerate(chosen):
            name, ok, info = one(tmp, i, m, a.suites)
            survived += ok is not False
            lines.append("%s: %s  %s" % (name, "NOT APPLIED" if ok is None else "SURVIVED" if ok else "killed", info))
            print(lines[-1], flush=True)
    lines.append("mutants=%d survived_or_unapplied=%d" % (len(chosen), survived))
    a.out.write_text("\n".join(lines) + "\n")
    print(lines[-1])
    return 1 if survived else 0


if __name__ == "__main__":
    sys.exit(main())
