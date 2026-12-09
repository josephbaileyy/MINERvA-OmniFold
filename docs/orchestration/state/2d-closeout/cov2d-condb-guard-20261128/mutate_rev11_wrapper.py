#!/usr/bin/env python3
"""Mutation driver for guard rev 11's local side: cov2d-window-guard.sh, cov2d-window-release.sh (run by
wl-r11-run.sh, the rev 11 harness cases, then, if that passes, the full wl-harness.sh: final, the rev 10 cases
such as the same-token refusal live only there) and cov2d_ssh_gate.py / cov2d_overlap_set.py (run by test_rev11_helpers.py).

Each mutant is one exact-string replacement (the old string must occur exactly once) in a copy of ONE file, placed in a
fresh temp dir with unmutated copies of the others (the wrapper pins guard-main.sh's sha, so guard-main.sh sits beside
it). KILLED iff the runner exits non-zero AND reached its summary with a failure (wl-r11-run.sh: last line
"R11 pass N fail M", M > 0; test_rev11_helpers.py: last line "SOME FAILED (M)"); any other non-zero exit is an ERROR
(r2: a crash is not a kill). A mutant is one exact-string replacement, or a list of them applied together (each old
string must occur exactly once). Declared mutants (equivalent, or outside what a local harness can observe) are
listed with the reason and not run. Exit 0 iff every run mutant is killed.
Usage: python3 mutate_rev11_wrapper.py
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
FILES = ["cov2d-window-guard.sh", "cov2d-window-release.sh", "guard-main.sh", "cov2d_ssh_gate.py",
         "cov2d_overlap_set.py", "wl-r11-run.sh", "wl-harness-r11.sh", "wl-harness.sh", "test_rev11_helpers.py", "backup-44b70ea5.py"]
W, R, G, O = "cov2d-window-guard.sh", "cov2d-window-release.sh", "cov2d_ssh_gate.py", "cov2d_overlap_set.py"

MUTANTS = [
    # the wrapper: blocks, PENDING, the lock
    (W, "same token not refused", 'if [ -f "$LOCK" ] && /usr/bin/grep -Eqx "token=$TOKEN|token=PENDING-$TOKEN-[0-9]+" "$LOCK"; then', 'if false; then'),
    (W, "malformed lock accepted", "    END { exit bad }' \"$LOCK\"\n}", "    END { exit 0 }' \"$LOCK\"\n}"),
    (W, "a 5-line block (r1 lock) accepted", "{ if (NF != 6 || $1 !~", "{ if (NF < 5 || $1 !~"),
    (W, "another block's reserve grammar not checked",
     "        $5 !~ /^reserve=cpu=[0-9]+(\\.[0-9]+)? gpu=[0-9]+(\\.[0-9]+)? pscratch=[0-9]+(\\.[0-9]+)? cfs=[0-9]+(\\.[0-9]+)?$/ ||\n        $6 !~ /^fence=",
     "        $6 !~ /^fence="),
    (W, "release_mine removes the whole lock", '    if write_lock "$o" ""; then', '    if rm -f "$LOCK"; then'),
    (W, "failure keeps the block", '  [ "$HELD" = 1 ] || release_mine', '  :'),
    (W, "DROPPED not in the ledger", '      ledger DROPPED "-" || echo', '      true || echo'),
    (W, "OPEN not in the ledger", 'ledger OPEN "lane=$LANE reserve=$RESERVE fence=$FSHA" || { mutex_drop; die "ledger OPEN append failed: $LEDGER"; }\n', ''),
    (W, "a failed OPEN append is not fatal", '|| { mutex_drop; die "ledger OPEN append failed: $LEDGER"; }', '|| true'),
    (W, "HELD not in the ledger", 'ledger HELD "launch_by=$LB" || { mutex_drop; echo "WINDOW GUARD: ledger HELD append failed; no ack"; exit 3; }\n', ''),
    (W, "a failed HELD append is not fatal", 'ledger HELD "launch_by=$LB" || { mutex_drop;', 'ledger HELD "launch_by=$LB" || true || { mutex_drop;'),
    (W, "my block replaces the others at open", 'write_lock "$OTH" "$(block "$PEND" "$ISSUED" "$(capped "$LB0")")"', 'write_lock "" "$(block "$PEND" "$ISSUED" "$(capped "$LB0")")"'),
    (W, "the other blocks lost at HELD", 'write_lock "$OTH" "$(block "$TOKEN" "$ISSUED" "$LB")"', 'write_lock "" "$(block "$TOKEN" "$ISSUED" "$LB")"'),
    (W, "no PENDING: the token is usable before HELD", 'write_lock "$OTH" "$(block "$PEND"', 'write_lock "$OTH" "$(block "$TOKEN"'),
    (W, "PENDING block does not name the pid", 'PEND="PENDING-$TOKEN-$$"', 'PEND="PENDING-$TOKEN"'),
    (W, "mutex not waited on at open", 'mutex_take || die "the mutex $MUTEX stayed held (or could not be taken)"', 'mkdir "$MUTEX" 2>/dev/null; MINE=1'),
    (W, "mutex owner file not written", "      if printf '%s\\n' \"$$\" > \"$MUTEX/owner\"; then MINE=1; loud; return 0; fi", "      MINE=1; loud; return 0"),
    # the wrapper: arguments and the fence
    (W, "reserve regex loosened", "RES_RE='^cpu=[0-9]+(\\.[0-9]+)? gpu=", "RES_RE='cpu=[0-9]+(\\.[0-9]+)? gpu="),
    (W, "fence symlink allowed", "[ -f \"$FENCE\" ] && [ ! -L \"$FENCE\" ] || die \"fence output '$FENCE' is not a regular file\"",
     "[ -e \"$FENCE\" ] || die \"fence output '$FENCE' is not a regular file\""),
    (W, "fence with two RESULT lines allowed",
     "[ \"$(/usr/bin/grep -c '^RESULT:' \"$FCOPY\")\" = 1 ] && [ \"$(/usr/bin/grep -cx 'RESULT: CLEAR' \"$FCOPY\")\" = 1 ] \\",
     "[ \"$(/usr/bin/grep -cx 'RESULT: CLEAR' \"$FCOPY\")\" = 1 ] \\"),
    (W, "fence CLEAR line not exact", "&& [ \"$(/usr/bin/grep -cx 'RESULT: CLEAR' \"$FCOPY\")\" = 1 ] \\",
     "&& [ \"$(/usr/bin/grep -c 'RESULT: CLEAR' \"$FCOPY\")\" = 1 ] \\"),
    (W, "fence sha not in the block", '"$1" "$LANE" "$2" "$3" "$RESERVE" "$FSHA"', '"$1" "$LANE" "$2" "$3" "$RESERVE" "$(printf %064d 0)"'),
    # the wrapper: registry pairs
    (W, "registry pairs not passed (stub path)", 'bash "$STUB" "" "$REG" < "$GUARD"', 'bash "$STUB" "" "" < "$GUARD"'),
    (W, "registry 14-day cut ignored", '    $7 >= cut && index(e, " " $1 ":" $2 " ") == 0 { printf', '    index(e, " " $1 ":" $2 " ") == 0 { printf'),
    (W, "ledger-TERMINAL pairs still passed", '    $7 >= cut && index(e, " " $1 ":" $2 " ") == 0 { printf', '    $7 >= cut { printf'),
    (W, "registry reserve grammar not checked",
     "      $6 !~ /^cpu=[0-9]+(\\.[0-9]+)? gpu=[0-9]+(\\.[0-9]+)? pscratch=[0-9]+(\\.[0-9]+)? cfs=[0-9]+(\\.[0-9]+)?$/ { bad = 1; exit }",
     "      0 { bad = 1; exit }"),
    (W, "registry duplicate id accepted", "    ($1 in seen) { bad = 1; exit }", "    ($1 in seen) { }"),
    (W, "registry malformed ignored", '"$REGF") || { echo "WINDOW GUARD: registry $REGF malformed or unreadable; no ack"; exit 3; }', '"$REGF")'),
    (W, "a passed pair without its sacct row accepted", '  [ "$n" = 1 ] || { echo "WINDOW GUARD: registry pair', '  true || { echo "WINDOW GUARD: registry pair'),
    # the wrapper: the sum
    (W, "held blocks not summed", "sed -n 's/^reserve=/held /p'", "sed -n 's/^reserveX=/held /p'"),
    (W, "registry jobs not summed", '{ t[$3] = 1; print "job " $6 }', '{ t[$3] = 1 }'),
    (W, "registry reserve per job, not per token", "&& !($3 in t) {", "{"),
    (W, "ledger-TERMINAL jobs still counted at the sum", ' && !index(l, " " $1 ":" $2 " ") && !($3 in t)', ' && !($3 in t)'),
    (W, "the sum reads only the pairs passed to the guard", [
        ('-v l="$LTERM" "$REGV"', '-v l="$LTERM" -v r=" $REG " "$REGV"'),
        ('    $7 >= cut && !index(l,', '    $7 >= cut && index(r, " " $1 ":" $2 " ") && !index(l,')]),
    (W, "a used token may be reused", '    0) mutex_drop; die "token $TOKEN was used before (it is in $LEDGER): tokens are single-use" ;;', '    0) ;;'),
    # r4
    (W, "token check: a ledger read error taken as 'absent'", '    *) mutex_drop; die "cannot read $LEDGER (awk rc $lr)" ;;', '    *) ;;'),
    (W, "sum: a registry read error ignored", '"$REGF") || { mutex_drop; echo "WINDOW GUARD: registry unreadable or malformed at the sum; no ack"; exit 3; }', '"$REGF")'),
    (W, "sum: a ledger read error ignored", '"$LEDGER")" || { mutex_drop; echo "WINDOW GUARD: ledger unreadable at the sum; no ack"; exit 3; }', '"$LEDGER" 2>/dev/null)"'),
    (W, "OUTFILE . / .. components accepted", 'case "/$OUT/" in */./*|*/../*) die "OUTFILE \'$OUT\' has a . or .. component" ;; esac', ':'),
    (W, "FENCE_OUT . / .. components accepted", 'case "/$FENCE/" in */./*|*/../*) die "FENCE_OUT \'$FENCE\' has a . or .. component" ;; esac', ':'),
    (W, "OUTFILE not re-checked before it is read", 'out_same || { echo "WINDOW GUARD: $OUT is no longer the file this wrapper wrote; no ack"; exit 3; }', ':'),
    (W, "OUTFILE check ignores the inode", '[ "$(stat -f %i "$OUT" 2>/dev/null)" = "$OINO" ]; }', 'true; }'),
    (W, "the last OUTFILE line reopened by name", 'echo "ssh rc $rc; local end $(now)" >&7', 'echo "ssh rc $rc; local end $(now)" >> "$OUT"'),
    (W, "signals not ignored from the HELD write", "SIGS=''; quiet   # r4:", ":   # r4:"),
    (W, "OUTFILE may sit in the state dir", 'case "$OUTDIR/" in "$DREAL/"*) die "OUTFILE $OUT is inside the state dir $D" ;; esac', ''),
    (W, "OUTFILE path grammar not checked", '[[ $OUT =~ $PATH_RE && $FENCE =~ $PATH_RE ]] || die', '[[ $FENCE =~ $PATH_RE ]] || die'),
    (W, 'a dangling-symlink OUTFILE accepted', [('esac\n[ -e "$OUT" ] || [ -L "$OUT" ] && die "$OUT exists"', 'esac\n[ -e "$OUT" ] && die "$OUT exists"'), ('cannot move OUTFILE\n[ -e "$OUT" ] || [ -L "$OUT" ] && die "$OUT exists"', 'cannot move OUTFILE\n[ -e "$OUT" ] && die "$OUT exists"')]),
    (W, "WROTE set only after the PENDING write", [
        ("WROTE=1   # before the write: a signal right after the rename must still find and remove my PENDING block\n", ""),
        ('  || { ledger DROPPED "-"; mutex_drop; die "cannot write $LOCK"; }\nmutex_drop', '  || { ledger DROPPED "-"; mutex_drop; die "cannot write $LOCK"; }\nWROTE=1\nmutex_drop')]),
    (W, "COMPLETING counted as terminal", "(BOOT_FAIL|CANCELLED|COMPLETED|", "(BOOT_FAIL|CANCELLED|COMPLETED|COMPLETING|"),
    (W, 'TERMINAL never ledgered', '    1) printf \'%s\\t%s\\t%s\\t%s\\n\' "$(now)" TERMINAL - "$e" >> "$LEDGER" ||', '    1) true ||'),
    (W, "cpu floor 0", "FLOOR_CPU=20;", "FLOOR_CPU=0;"),
    (W, "pscratch floor 0", "FLOOR_PSCRATCH=50;", "FLOOR_PSCRATCH=0;"),
    (W, "cfs floor 0", "FLOOR_CFS_FRAC=0.05", "FLOOR_CFS_FRAC=0"),
    (W, "gpu shortfall ignored", '        if (bg - g < fg - e) { printf "short: gpu %.2f < floor %s\\n", bg - g, fg; s = 1 }\n', ''),
    (W, "cpu compared without the sum", "if (bc - c < fc - e)", "if (bc < fc - e)"),
    (W, "sum strict (fits at the floor refused)", "if (bc - c < fc - e)", "if (bc - c <= fc)"),
    (W, "tolerance loose enough to round", "e = 1e-6", "e = 0.05"),
    (W, "a shortfall does not refuse", 'if [ "$src" != 0 ]; then mutex_drop;', 'if false; then mutex_drop;'),
    (W, "resource line count not checked", "[ \"$(printf '%s\\n' \"$RESL\" | /usr/bin/grep -c .)\" = 1 ] ||", "true ||"),
    (W, "mine counted twice", "printf 'mine %s\\n' \"$RESERVE\";", "printf 'mine %s\\nheld %s\\n' \"$RESERVE\" \"$RESERVE\";"),
    (W, "real ssh shares the control master", '/usr/bin/ssh -o ControlPath=none -o BatchMode=yes', '/usr/bin/ssh -o BatchMode=yes'),
    # the release script
    (R, "fence symlink allowed", '[ -f "$FENCE" ] && [ ! -L "$FENCE" ] || die', '[ -f "$FENCE" ] || die'),
    (R, "fence sha not the block's", '[ "$FSHA" = "$BFS" ] || die', 'true || die'),
    (R, "commit reachability not checked", '[ -n "$(git -C "$REPO" branch -r --contains "$C" 2>/dev/null)" ] || die', 'true || die'),
    (R, "a tree accepted as the OUT", '[ "$(git -C "$REPO" cat-file -t "$C:$P" 2>/dev/null)" = blob ] || die', 'git -C "$REPO" cat-file -e "$C:$P" 2>/dev/null || die'),
    (R, "id or name matched as a substring", "          if (b !~ /[A-Za-z0-9_]/ && a !~ /[A-Za-z0-9_]/) return 1", "          return 1"),
    (R, "left word boundary ignored (JobId=11 names 1)", "          if (b !~ /[A-Za-z0-9_]/ && a !~ /[A-Za-z0-9_]/) return 1", "          if (a !~ /[A-Za-z0-9_]/) return 1"),
    (R, "fence path grammar not checked", "  [[ $FENCE =~ ^/[A-Za-z0-9._/@+-]+$ ]] || die", "  true || die"),
    (R, "id and name may sit on different lines", "      w($0, i) && w($0, n) { f = 1 }", "      w($0, i) || w($0, n) { f = 1 }"),
    (R, "repeated id in --register allowed", '    case "$SEEN" in *" $id "*) die "job id $id repeats in --register" ;; esac\n', ''),
    (R, "registry rows lose the reserve", '$FSHA\t$OUTREF\t$RES\t$U', '$FSHA\t$OUTREF\tcpu=0 gpu=0 pscratch=0 cfs=0\t$U'),
    (R, "REGISTER not in the ledger", '  for e in $JOBS; do ledger REGISTER "$e" || die "ledger REGISTER append failed: $LEDGER (lock and registry unchanged)"; done\n', ''),
    (R, "release drops every block", 'if [ -z "$OTH" ]; then\n  rm -f "$LOCK"', 'if true; then\n  rm -f "$LOCK"'),
    (R, "release without a block allowed", "[ \"$(printf '%s\\n' \"$BLOCK\" | /usr/bin/grep -cx \"token=$TOKEN\")\" = 1 ] || {", "true || {"),
    (R, "malformed lock released", "    END { exit bad }' \"$LOCK\") || { echo \"$LOCK is malformed\"; return 1; }",
     "    END { exit 0 }' \"$LOCK\") || { echo \"$LOCK is malformed\"; return 1; }"),
    (R, "test vars honored without COV2D_TEST=1", "[ -z \"$(env | /usr/bin/grep '^COV2D_TEST')\" ] || die", "true || die"),
    # the ssh gate
    (G, "-S ignored", '                elif ch == "S" and tool == "ssh":', '                elif False:'),
    (G, "-J allowed", '                elif ch == "J" and val != "none":\n                    return False', '                elif ch == "J" and val != "none":\n                    pass'),
    (G, "quoted tool names not seen", "        for q in QCMD.finditer(code):", "        for q in []:"),
    (G, "any binding on the line hides the real ssh", "            if start1 in bstarts:", "            if bstarts:"),
    (G, "remote-command words parsed as options", "            break\n        j = 1", "            i += 1; continue\n        j = 1"),
    (G, "unsplittable words safe", "    if ws is None:\n        return False", "    if ws is None:\n        return True"),
    (G, "segments not split", "            cuts += [i, i + 1]", "            pass"),
    (G, "only the first invocation in a line checked", "        for start1, mend, tool0, pre0 in sorted(hits):", "        for start1, mend, tool0, pre0 in sorted(hits)[:1]:"),
    (G, "scp not checked", 'CMD = re.compile(POS + TOOLP + r"(ssh|scp|rsync)(?=', 'CMD = re.compile(POS + TOOLP + r"(ssh|rsync)(?='),
    (G, "rsync -e not inspected", "                if not ok:", "                if False:"),
    (G, 'quoted bindings not seen', '=(?:(\\(\\s*[\\"\']?|\\"|\')\\s*)?(?:" + TOOLP', '=(?:(\\(\\s*[\\"\']?)\\s*)?(?:" + TOOLP'),
    (G, "quotes not blanked (prose flagged)", "        b = blank(line)\n        code = blank(line, quotes=False)\n        if not b.strip():",
     "        b = blank(line, quotes=False)\n        code = blank(line, quotes=False)\n        if not b.strip():"),
    (G, "findings do not stop", "    return 1 if allf else 0", "    return 0"),
    # the overlap tool
    (O, "end before T0 still counted", "return iv[0] <= t1 and (iv[1] is None or iv[1] >= t0)", "return iv[0] <= t1"),
    (O, "open items dropped", "return iv[0] <= t1 and (iv[1] is None or iv[1] >= t0)", "return iv[0] <= t1 and iv[1] is not None and iv[1] >= t0"),
    (O, "touching ends not counted", "(iv[1] is None or iv[1] >= t0)", "(iv[1] is None or iv[1] > t0)"),
    (O, "jobs not reported", '    out += ["job %s', '    out += [] and ["job %s'),
    (O, "DROPPED does not end a window", 'elif ev in ("RELEASE", "DROPPED"):', 'elif ev == "RELEASE":'),
    (O, "a job starts at its REGISTER, not its token's OPEN", "                job[det] = [win[tok][0], None]", "                job[det] = [utc, None]"),
    (O, "REGISTER outside an open window accepted", "            if not PAIR.match(det) or tok not in win or win[tok][1] is not None:",
     "            if not PAIR.match(det) or tok not in win:"),
    (O, "an id under two tokens accepted", "            if jid in owner and (owner[jid] != (tok, det)):", "            if False:"),
    (O, "time order not checked", '            fail("line %d goes back in time" % n)', '            pass'),
    (O, "double open allowed", '                fail("line %d: token %s opened twice" % (n, tok))', '                pass'),
    # r4 (after the r3 delta read; generated from exact substrings of the r4 files)
    (W, 'TERMINAL de-duplication removed', '  awk -F\'\\t\' -v p="$e" \'$2 == "TERMINAL" && $4 == p { f = 1 } END { exit !f }\' "$LEDGER" 2>/dev/null; r=$?', '  r=1'),
    ('cov2d-window-guard.sh', 'my PENDING block gone before HELD not refused', '/usr/bin/grep -qx "token=$PEND" "$LOCK" || { mutex_drop; echo "WINDOW GUARD: my PENDING block is gone; no ack"; exit 3; }', ':'),
    ('cov2d-window-release.sh', 'already-registered id allowed', [('    ! reg_has "$id" || die "job $id is already registered"', '    :'), ('    ! reg_has "${e%%:*}" || die "job ${e%%:*} was registered meanwhile"', '    :')]),
    ('cov2d-window-release.sh', "reg_has: a registry read error taken as 'absent'", '  [ "$r" -le 1 ] || die "cannot read the registry $REGF (awk rc $r)"', '  [ "$r" -le 1 ] || return 1'),
    ('cov2d-window-release.sh', 'COMMIT:PATH grammar removed (a tab in a blob path)', '[[ $C =~ ^[0-9a-f]{40}$ ]] && [[ $P =~ ^[A-Za-z0-9._/@+-]+$ ]] && [ "$C:$P" = "$OUTREF" ]', '[[ $C =~ ^[0-9a-f]{40}$ ]] && [ "$C:$P" = "$OUTREF" ]'),
    ('cov2d-window-release.sh', 'the lock rewritten before the registry append (r3 order)', [('  printf \'%s\' "$ROWS" >> "$REGF" && chmod 600 "$REGF" \\\n    || die "the registry append to $REGF failed: the block is kept (the ledger has REGISTER rows: the audit counts them)"\n', ''), ('ledger RELEASE "-" || late', '[ -n "$ROWS" ] && { printf \'%s\' "$ROWS" >> "$REGF" || late "registry append failed"; }\nledger RELEASE "-" || late')]),
    ('cov2d_ssh_gate.py', '-F /dev/null not accepted', '    return nf0 > 0 and all(f == "/dev/null" for f in fvals)', '    return False'),
    ('cov2d_ssh_gate.py', 'only the first -F counts', '    return nf0 > 0 and all(f == "/dev/null" for f in fvals)', '    return nf0 > 0 and fvals[0] == "/dev/null"'),
    ('cov2d_ssh_gate.py', 'any ControlPath accepted', '        return ncp0 > 0 and all(c == "none" for c in cps)', '        return True'),
    ('cov2d_ssh_gate.py', 'only the first ControlPath counts', '        return ncp0 > 0 and all(c == "none" for c in cps)', '        return ncp0 > 0 and cps[0] == "none"'),
    ('cov2d_ssh_gate.py', 'a none after the host makes it safe', '        return ncp0 > 0 and all(c == "none" for c in cps)', '        return all(c == "none" for c in cps)'),
    ('cov2d_ssh_gate.py', 'ProxyJump/ProxyCommand allowed', '                    elif key in ("proxyjump", "proxycommand") and m.group(2) != "none":\n                        return False', '                    elif key in ("proxyjump", "proxycommand") and m.group(2) != "none":\n                        pass'),
    ('cov2d_ssh_gate.py', 'only /usr/bin/ paths seen', 'TOOLP = r"\\\\?(?:[A-Za-z0-9_.~${}-]*/)*"   # any path to the tool (/bin/ssh, $HOME/bin/ssh, ./ssh) or \\ssh, r3/r4', 'TOOLP = r"(?:/usr/bin/)?"'),
    ('cov2d_ssh_gate.py', 'a backslashed tool not seen', 'TOOLP = r"\\\\?(?:[A-Za-z0-9_.~${}-]*/)*"   # any path to the tool (/bin/ssh, $HOME/bin/ssh, ./ssh) or \\ssh, r3/r4', 'TOOLP = r"(?:[A-Za-z0-9_.~${}-]*/)*"   # any path to the tool (/bin/ssh, $HOME/bin/ssh, ./ssh) or \\ssh, r3/r4'),
    ('cov2d_ssh_gate.py', '$HOME/... tool paths not seen', 'TOOLP = r"\\\\?(?:[A-Za-z0-9_.~${}-]*/)*"   # any path to the tool (/bin/ssh, $HOME/bin/ssh, ./ssh) or \\ssh, r3/r4', 'TOOLP = r"\\\\?(?:[A-Za-z0-9_.~-]*/)*"   # any path to the tool (/bin/ssh, $HOME/bin/ssh, ./ssh) or \\ssh, r3/r4'),
    ('cov2d_ssh_gate.py', 'a safe array used as a scalar passes', '        full = braced and g1 == "[@]" and not g2', '        full = True'),
    ('cov2d_ssh_gate.py', 'rsync -e takes a safe array', 'ok = all(t0 == "ssh" and o is not None and not arr and opts_safe(', 'ok = all(t0 == "ssh" and o is not None and opts_safe('),
    (G, 'variables not tracked', '            binds.setdefault(m.group(1), []).append((m.group(3), ws[1:] if ws else None, op == "("))', '            pass'),
    (G, 'options after the host ignored', '            if to_end or tool == "scp" or nops == 1:', '            if to_end or tool == "scp":'),
    ('cov2d_ssh_gate.py', 'a quoted tool path with a space not seen', 'QCMD = re.compile(r"([\\"\'])((?:[^\\"\'\\n]*/)?)(ssh|scp|rsync)\\1(?=\\s|$|\\))")   # a quoted tool name: "ssh", "/a b/ssh"', 'QCMD = re.compile(r"([\\"\'])((?:[A-Za-z0-9_./-]*/)?)(ssh|scp|rsync)\\1(?=\\s|$|\\))")   # a quoted tool name: "ssh", "/a b/ssh"'),
    ('cov2d_ssh_gate.py', 'a binding in quoted text counted', '            if q_state(line, m.start(1)) is not None:\n                continue   # inside quoted text: prose, not a binding (r4)', '            if False:\n                continue'),
    ('cov2d_ssh_gate.py', 'bindings to bindings not followed', '    for _ in range(5):', '    for _ in range(0):'),
    (G, '( not a segment cut', '        if c in ";()`" or (c == "|"', '        if c in ";)`" or (c == "|"'),
    ('cov2d_ssh_gate.py', "words after a bound variable's use ignored", 'opts_safe(ref_pre(m, o, arr) + after, t0)', 'opts_safe(ref_pre(m, o, arr), t0, to_end=True)'),
    ('cov2d_ssh_gate.py', 'rsync -e: words after a bound variable ignored', 'opts_safe(o + ws[1:], "ssh", to_end=True)', 'opts_safe(o, "ssh", to_end=True)'),
    (G, 'a binding before ; not seen', '(ssh|scp)(?=[\\s\\"\');&|]|$)")', '(ssh|scp)(?=[\\s\\"\')]|$)")'),
    ('cov2d_ssh_gate.py', 'q_state: $( inside double quotes is prose', '            if c == \'"\':\n                st.pop()\n            elif c == "$" and line[i + 1:i + 2] == "(":\n                st.append("cs"); i += 2; continue\n', '            if c == \'"\':\n                st.pop()\n'),
    ('cov2d_ssh_gate.py', 'an -o value off the KEY grammar ignored', '                    if not m:\n                        return False   # r4:', '                    if not m:\n                        break   # r4:'),
    # final (r4 read: the BLOCKER reproduction R13m and the other probes)
    (W, 'sum: a non-regular ledger/registry not refused (the r4 BLOCKER)', 'regular "$LEDGER" && regular "$REGF" || { mutex_drop; echo "WINDOW GUARD: $LEDGER or $REGF is not a regular file at the sum; no ack"; exit 3; }\n', ''),
    (W, 'token check: a non-regular ledger/registry not refused', 'regular "$LEDGER" && regular "$REGF" || { mutex_drop; die "$LEDGER or $REGF is not a regular file"; }\n', ''),
    (W, 'regular(): a directory counts as regular', '{ [ -f "$1" ] && [ ! -L "$1" ]; }', '{ [ -e "$1" ] && [ ! -L "$1" ]; }'),
    (W, 'TERMINAL row grammar not checked', '{ if (NF != 4 || $4 !~ /^[0-9]+:[a-z0-9_]+$/) { bad = 1; exit } printf', '{ printf'),
    (W, 'OUTFILE read back by name after the inode check', 'OUTTXT=$(cat <&8)', 'OUTTXT=$(cat "$OUT")'),
    (W, 'OUTFILE not rebased on the physical directory', 'OUT=$OUTDIR/${OUT##*/}   # final', ':   # final'),
    (W, 'on_exit does not remove the temp OUTFILE name', '  [ -n "$OTMP" ] && rm -f "$OTMP"   # final: a signal between the link and its removal\n', ''),
    (G, 'seg_end: no nesting depth (a cut at the first ( ))', '        if c == "(":\n            depth += 1\n        elif c == ")":\n            if depth == 0:\n                return i\n            depth -= 1\n', '        if c in "()":\n            return i\n'),
    (G, 'seg_end: backslash escapes not skipped', '    depth, i, n = 0, p, len(b)\n    while i < n:\n        c = b[i]\n        if c == "\\\\":\n            i += 2; continue\n', '    depth, i, n = 0, p, len(b)\n    while i < n:\n        c = b[i]\n'),
    (G, 'segments: backslash escapes not skipped', '    cuts, i, n = [0], 0, len(b)\n    while i < n:\n        c = b[i]\n        if c == "\\\\":\n            i += 2; continue\n', '    cuts, i, n = [0], 0, len(b)\n    while i < n:\n        c = b[i]\n'),
    (G, 'rsync: the first -e wins', '        w = ws[i]\n        if w == "--":\n            break\n        if w.startswith("--rsh="):', '        w = ws[i]\n        if w == "--" or val is not None:\n            break\n        if w.startswith("--rsh="):'),
    (G, 'rsync: a value option before e in a cluster not checked', '            if any(ch in "BfTM@" for ch in w[1:k]):\n                return False\n', ''),
    (G, 'rsync: --rsh= not read', '            val = w[len("--rsh="):]', '            pass'),
    (G, 'rsync: -e value read by a text search again', 'rv = rsync_rsh(words(seg) or [])', 'rv = (lambda s: s.group(1).strip("\\"\'") if s else None)(re.search(r"(?:^|\\s)(?:-e\\s*|--rsh[= ])(\\"[^\\"]*\\"|\'[^\']*\'|\\S+)", seg))'),
    (G, 'scp -S program not checked', '                elif ch == "S" and tool == "scp" and not re.fullmatch(r"(?:.*/)?ssh", val):\n                    return False   # final: scp -S names the program scp runs in place of ssh\n', ''),
    (G, 'rsync -e path back to TOOLP (no space in a path)', 'if re.fullmatch(r"(?:.*/)?ssh", ws[0]):', 'if re.fullmatch(TOOLP + r"ssh", ws[0]):'),
    # final (agy gemini-4-hydrogen-high read of r4)
    (R, 'release: registry under the mutex not checked as a regular file', '  [ -f "$REGF" ] && [ ! -L "$REGF" ] || die "the registry $REGF is not a regular file"   # final: awk reads a directory as empty\n', ''),
    (W, "TERMINAL check: a ledger read error taken as 'not yet' (agy R13t)", '    1) printf', '    1|2) printf'),
    (W, 'regular(): a symlink to a file counts as regular', '{ [ -f "$1" ] && [ ! -L "$1" ]; }', '{ [ -f "$1" ]; }'),
    (W, 'regular(): a dangling symlink counts as absent', '{ [ ! -e "$1" ] && [ ! -L "$1" ]; }', '{ [ ! -e "$1" ]; }'),
    (W, 'sum: registry row grammar (REGV) not applied', 'JOBRES=$(awk -F\'\\t\' -v cut="$CUT" -v l="$LTERM" "$REGV"\'', 'JOBRES=$(awk -F\'\\t\' -v cut="$CUT" -v l="$LTERM" \''),
    (R, 'release: a symlinked registry accepted', '  [ -f "$REGF" ] && [ ! -L "$REGF" ] || die', '  [ -f "$REGF" ] || die'),
    (G, 'nohup/env/time before a quoted tool not seen', '(?:exec|command|nohup|time(?:\\s+-p)?|env(?:\\s+-i)?|nice', '(?:exec|command|nice'),
    (G, 'NAME= ssh read as a binding (whitespace without an opener)', '=(?:(\\(\\s*[\\"\']?|\\"|\')\\s*)?(?:" + TOOLP', '=(\\(\\s*[\\"\']?|\\"|\')?\\s*(?:" + TOOLP'),
    (G, 'NAME= ssh read as a comparison', 're.search(r"(?:^|\\s)(?:!=|==?)$", pre)', 're.search(r"!?=$", pre)'),
    (G, 'a here-string read as << (options after it missed)', '(?:<<<|<<-?|', '(?:<<-?|'),
    (G, '>| cut as a pipe in seg_end', '        elif depth == 0 and (c in ";`" or (c == "|" and not (i > 0 and b[i - 1] == ">"))', '        elif depth == 0 and (c in ";|`"'),
    (G, "-- does not end ssh's options (r4)", '        if w == "--":   # final: OpenSSH stops at --: what follows is the host and the command, never options\n            if nops == 0:\n                ncp0, nf0, nops = len(cps), len(fvals), 1\n            break\n', '        if w == "--":\n            i += 1; continue\n'),
    (G, '-o keyword without digits (r4)', '([A-Za-z][A-Za-z0-9]*)(?:\\s*=', '([A-Za-z]+)(?:\\s*='),
    (G, 'blank(): quotes inside a $( ) not tracked', '            if depth > 0 and c in "\'\\"":\n                iq = c; out.append(c); i += 1; continue\n', ''),
    (G, 'the binding value read from the tool, not after the opener', 'm.start(2) + 1 if op else m.end(1) + 1)', 'm.start(3))'),
    (G, 'a quoted binding path with a space not seen', '|(?<=[\\"\'])[^\\"\'\\n]*/)(ssh|scp)', ')(ssh|scp)'),
    (G, '${NAME2} matched as ${NAME} (r4 prefix match)', '((?:[^}A-Za-z0-9_\\[][^}]*)?)\\}|%s\\b)', '([^}]*)\\}|%s\\b)'),
    (G, 'rsync --rsh "$RSH" checked as an ssh use', '(?:-[a-zA-Z]|--rsh=?|!?=|', '(?:-[a-zA-Z]|!?=|'),
    (G, '-F /dev/null after the host makes it safe', '    return nf0 > 0 and all(f == "/dev/null" for f in fvals)', '    return bool(fvals) and all(f == "/dev/null" for f in fvals)'),
    (G, 'bindings to bindings: one pass only', '    for _ in range(5):', '    for _ in range(1):'),
    (G, 'an array used as a scalar in a binding keeps its options', '                    pre = o if (not arr or full_arr) else []', '                    pre = o'),
    (G, 'a quoted ${A[*]} taken as the full words', '        full = braced and g1 == "[@]" and not g2', '        full = braced and g1 in ("[@]", "[*]") and not g2'),
    (G, '${A[0]} of a string not the whole string', 'g1 in (None, "[@]", "[*]", "[0]"))', 'g1 in (None, "[@]", "[*]"))'),
    (G, 'q_state: a subshell inside $( ) not nested', '            elif c == "(" and top == "cs":\n                st.append("cs")\n', ''),
    # final: STATUS-ONLY window (director 2026-12-09)
    (W, 'status-only: zero reserve not exempt from the floors (R13v)', '        if (s && mz) { print "status-only window (zero reserve): the floors are not applied to it"; s = 0 }\n', ''),
    (W, 'status-only: only cpu checked for zero (R13v cfs=0.5)', 'mz = (kv(line, "cpu") + kv(line, "gpu") + kv(line, "pscratch") + kv(line, "cfs") == 0)', 'mz = (kv(line, "cpu") == 0)'),
]
DECLARED = [
    ("the real ssh line drops the registry pairs", "the harness runs the stub path; the real ssh line is held by the fence on this file "
     "(its argv is read in the review) and by the first real ack's guard output (registry=... in the header)"),
    ("mutex_drop's owner check removed", "changes behavior only if the mutex is deleted and re-created while its owner "
     "holds it (a stale-mutex clear at the wrong time). A PATH shim on mv or awk could stage that (agy read of r4); this "
     "harness does not, so it is read in the review, not run"),
    ("on_exit's 'jobs -p' fallback removed", "changes behavior only for a signal between '&' and 'pid=$!' (one shell step); "
     "not reproducible without a scheduler-level race; read in the review"),
    ("release: fence CLEAR / single RESULT checks removed", "equivalent: the fence must hash to the block's fence= sha, and r4's "
     "wrapper takes that sha from the same private copy it checked for one 'RESULT: CLEAR' line, so any file with that sha "
     "passes those checks (the sha mutant is run)"),
    ("release: the exit-5 branches (lock rewrite fails after the registry append; RELEASE append fails)", "need a fault "
     "between two commands under the mutex; a PATH shim on chmod/rm/mv could inject it (agy read of r4), this harness "
     "does not: read in the review, not run"),
    ("release: signals not ignored during the writes", "need a signal between two writes under the mutex; a PATH shim "
     "could send it (agy read of r4), this harness does not: read in the review, not run"),
    ("wrapper: fence checked and hashed by name instead of one copy", "differs only if the fence file changes between the "
     "check and the hash; a PATH shim on shasum could do it (agy read of r4), this harness does not: read in the review"),
    ("wrapper: out_same's ! -L removed", "equivalent: macOS stat -f %i reports a symlink's own inode (checked 2026-12-09), "
     "so a symlink at OUTFILE never matches the temp file's inode"),
    ("wrapper: guard output written by name instead of fd 7 (local start, the stub/ssh line)", "fail-closed equivalent: "
     "unswapped, the name is fd 7's inode; swapped and left, out_same refuses; swapped and put back, the read through fd 8 "
     "lacks the guard's output, so no GUARD CLEAR"),
    ("wrapper: the regular-file check before ENDED_LEDGER removed", "equivalent in outcome: the token check (exit 2) and the "
     "sum (exit 3, R13m) refuse a non-regular ledger or registry on either side of it"),
    ("wrapper: the watchdog's sleep not ended with the watchdog", "changes only an orphan 'sleep 120' left for up to "
     "120 s (no lock, ledger or exit status effect); checked by hand with pgrep after a harness run"),
    ("gate: re.S removed from the -o grammar", "only refuses more (a multi-line -o value would no longer parse): the "
     "fail-closed direction; no launcher uses one (188-file sweep unchanged)"),
]


def runner(d, target):
    if target in (G, O):
        return [sys.executable, "-I", os.path.join(d, "test_rev11_helpers.py"), d]
    return ["bash", os.path.join(d, "wl-r11-run.sh")]


def main():
    killed, bad = 0, []
    scratch = os.environ.get("TMPDIR") or tempfile.gettempdir()
    only = None
    if os.environ.get("MUT_ONLY"):   # a file of mutant names, one per line: rerun only those (post-campaign survivors)
        only = set(open(os.environ["MUT_ONLY"]).read().splitlines()) - {""}
        unknown = only - {m[1] for m in MUTANTS}
        if unknown:
            print(f"ERROR MUT_ONLY names no mutant: {sorted(unknown)}")
            return 1
    for target, name, *rest in MUTANTS:
        if only is not None and name not in only:
            continue
        src = open(os.path.join(HERE, target)).read()
        pairs = rest[0] if isinstance(rest[0], list) else [(rest[0], rest[1])]
        stale = [old for old, _ in pairs if src.count(old) != 1]
        if stale:
            print(f"ERROR {name}: an old string does not occur exactly once in {target}: {stale[0][:60]!r}")
            bad.append(name)
            continue
        mutated = src
        for old, new in pairs:
            mutated = mutated.replace(old, new)
        with tempfile.TemporaryDirectory(dir=scratch) as td:
            for f in FILES:
                shutil.copy2(os.path.join(HERE, f), os.path.join(td, f))
            with open(os.path.join(td, target), "w") as fh:
                fh.write(mutated)
            cmds = [runner(td, target)]
            if target not in (G, O):
                cmds.append(["bash", os.path.join(td, "wl-harness.sh")])   # final: the full harness if the fast one passes
            for cmd in cmds:
                try:
                    r = subprocess.run(cmd, env={**os.environ, "TMPDIR": td}, capture_output=True, text=True,
                                       stdin=subprocess.DEVNULL, timeout=1800)
                    last = (r.stdout.strip().splitlines() or [""])[-1]
                    rc = r.returncode
                except subprocess.TimeoutExpired:
                    rc, last = "timeout", ""
                if rc != 0:
                    break
        summ = re.fullmatch(r"(?:R11|HARNESS) pass \d+ fail ([1-9]\d*)", last) or re.fullmatch(r"SOME FAILED \(\d+\)", last)
        if rc not in (0, "timeout") and summ:
            killed += 1
            print(f"KILLED {target}: {name}")
        elif rc != 0:
            print(f"ERROR {target}: {name}: rc {rc}, last line {last!r}")
            bad.append(name)
        else:
            print(f"SURVIVED {target}: {name}")
            bad.append(name)
    for name, why in DECLARED:
        print(f"DECLARED {name}: {why}")
    n = len(MUTANTS) if only is None else len(only)
    print(f"total {n} run, killed {killed}; declared {len(DECLARED)}" + ("" if only is None else " (MUT_ONLY)"))
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
