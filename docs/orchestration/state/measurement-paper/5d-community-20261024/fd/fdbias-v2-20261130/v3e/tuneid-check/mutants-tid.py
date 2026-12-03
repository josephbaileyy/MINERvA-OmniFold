"""Mutants for package (a) v2: each copies tid-remote.py, validate-tid.py, connect-tid.sh and harness-tid.py outside the
repository, mutates one file, REBINDS the copy's BOUND and VBOUND to the (possibly mutated) files' sha256 so that no
kill comes from the bound check, runs the harness on the copy (TID_PKG), and is KILLED only if its named target case
FAILS and the harness printed its full case inventory. Exact-count anchors; exit 0 only if every mutant is killed.
Run: python3 -I mutants-tid.py"""
import hashlib
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
R, V, C = "tid-remote.py", "validate-tid.py", "connect-tid.sh"
FILES = (R, V, C, "harness-tid.py")
MUTANTS = [
    # the remote: what it opens, and how
    ("cand-wander", R, "pass-six-files", '"GENIE-Generator/src/Framework/Utils/TuneId.cxx")',
     '"GENIE-Generator/src/Framework/Utils/Other/TuneId.h")'),
    ("leaf-follows-links", R, "link-candidate",
     "        if stat.S_ISLNK(st.st_mode):\n            raise Stop(\"LINK\")\n        fd = timed(t, os.open, name, LEAF_FLAGS, dir_fd=parent)\n",
     "        fd = timed(t, os.open, name, os.O_RDONLY | os.O_NONBLOCK, dir_fd=parent)\n"),
    ("dir-follows-links", R, "link-intermediate",
     "        st = timed(t, os.stat, name, dir_fd=parent, follow_symlinks=False)\n        if stat.S_ISLNK(st.st_mode):\n"
     "            raise Stop(\"LINK\")\n        if not stat.S_ISDIR(st.st_mode):\n            raise Stop(\"NOT-DIR\")\n"
     "        fd = timed(t, os.open, name, DIR_FLAGS, dir_fd=parent)\n",
     "        st = timed(t, os.stat, name, dir_fd=parent)\n        if not stat.S_ISDIR(st.st_mode):\n            raise Stop(\"NOT-DIR\")\n"
     "        fd = timed(t, os.open, name, os.O_RDONLY | os.O_DIRECTORY, dir_fd=parent)\n"),
    ("not-dir-as-absent", R, "not-dir", "        if not stat.S_ISDIR(st.st_mode):\n            raise Stop(\"NOT-DIR\")\n",
     "        if not stat.S_ISDIR(st.st_mode):\n            raise Absent()\n"),
    ("release-not-walked", R, "link-ancestor-genie", "        for name in RELEASE:\n            nxt = open_dir(d, name, t, \"MISSING-RELEASE\")\n",
     "        for name in (\"/\".join(RELEASE),):\n            nxt = timed(t, os.open, name, DIR_FLAGS, dir_fd=d)\n"),
    ("not-regular-ok", R, "fifo-leaf", "        if not stat.S_ISREG(timed(t, os.fstat, fd).st_mode):\n", "        if False:\n"),
    ("blocking-open", R, "fifo-leaf", "LEAF_FLAGS = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK",
     "LEAF_FLAGS = os.O_RDONLY | os.O_NOFOLLOW"),
    ("eacces-as-absent", R, "eacces-not-absent", '    return "ACCESS-ERROR"\n', '    return "ABSENT"\n'),
    ("no-alarm", R, "slow-op", "    signal.alarm(seconds)\n", "    signal.alarm(0)\n"),
    ("flavour-enoent-absent", R, "flavours", 'flavour_fds[f] = open_dir(d, f, t, "FLAVOURS")', 'flavour_fds[f] = open_dir(d, f, t, "MISSING-RELEASE")'),
    ("no-hpin-check", R, "mismatch-h", 'all(h == H_PIN for h in hs)', 'True'),
    ("no-cpin-check", R, "mismatch-cxx", '("yes" if c == C_PIN else "no")', '"yes"'),
    ("partial-ok", R, "cxx-partial", '    return lines, "FAIL CXX-PARTIAL"\n', '    return lines, "PASS -"\n'),
    ("nocand-ok", R, "no-candidate", '    if "absent" in hm.values():\n        return lines, "FAIL NO-CANDIDATE"\n', ''),
    ("pin-literal", R, "production-pins", 'H_PIN = "61e3704d', 'H_PIN = "71e3704d'),
    ("stderr-kept", R, "pass", "    os.dup2(null, 2)\n", "    sys.stderr.write('remote noise\\n')\n"),
    # the validator
    ("val-no-recompute", V, "lie-recomputed", "    if body[i:] != want_match + [want_verdict]:\n        return INVALID\n",
     "    want_verdict = body[-1]\n"),
    ("val-stderr-ok", V, "stderr-with-valid-stdout", "    if rc_text.strip() != \"0\" or err_bytes:\n", "    if rc_text.strip() != \"0\":\n"),
    ("val-rc-ok", V, "ssh-rc-nonzero", "    if rc_text.strip() != \"0\" or err_bytes:\n", "    if err_bytes:\n"),
    # (the validator's byte checks for NUL and non-ASCII are defence in depth: the exact line schema rejects any line
    # holding such a byte, so no non-equivalent mutant of them exists; the nul-byte and non-ascii cases still run)
    ("val-unterminated-ok", V, "unterminated", '    if not out_bytes.endswith(b"\\n"):\n        return INVALID\n    lines = out_bytes.decode("ascii")[:-1].split("\\n")\n',
     '    lines = out_bytes.decode("ascii").rstrip("\\n").split("\\n")\n'),
    ("val-blank-ok", V, "blank-lines", '    lines = out_bytes.decode("ascii")[:-1].split("\\n")\n',
     '    lines = [x for x in out_bytes.decode("ascii")[:-1].split("\\n") if x]\n'),
    ("val-truncation-any", V, "forged-pass", '    hdr = re.fullmatch(r"TID HDR v2 (\\d+)\\.(\\d+)", take() or "")\n',
     '    if not body[0].startswith("TID HDR"):\n        return "transcript=VALID verdict=" + body[-1].split()[2] + " remote-python=3.6"\n    hdr = re.fullmatch(r"TID HDR v2 (\\d+)\\.(\\d+)", take() or "")\n'),
    ("val-schema-loose", V, "off-list-line", '    if lines[-1] != "TID END":\n', '    lines = [x for x in lines if x.startswith("TID ")]\n    if lines[-1] != "TID END":\n'),
    # the connector
    ("go-unchecked", C, "go-mismatch", '[ "$GO" = "$HAVE" ] || refuse GO-MISMATCH\n', ''),
    ("bound-unchecked", C, "bound-mismatch", '[ "$BOUND" = "$HAVE" ] || refuse BOUND-MISMATCH\n', ''),
    ("vbound-unchecked", C, "validator-bound-mismatch", '[ "$VBOUND" = "$(sha "$HERE/validate-tid.py")" ] || refuse BOUND-MISMATCH\n', ''),
    ("ac-unchecked", C, "no-ac", '''case "$P" in *"'AC Power'"*) ;; *) refuse NO-AC ;; esac\n''', ''),
    ("pmset-status-ignored", C, "pmset-fails", 'if ! P=$(pmset -g batt 2>>"$LOG"); then refuse NO-AC; fi\n',
     'P="Now drawing from \'AC Power\'"\n'),
    ("usage-go-unchecked", C, "usage-go-format", '[[ $GO =~ ^[0-9a-f]{64}$ ]] || refuse USAGE\n', ''),
    ("sent-recheck-gone", C, "sent-changed", 'if [ "$(sha "$OUT/remote-command.txt")" = "$BOUND" ] && [ "$(sha "$OUT/validator.py")" = "$VBOUND" ]; then',
     'if true; then'),
    ("wall-unparsed-ok", C, "wall-not-integer", '  [[ $TID_CONNECT_WALL =~ ^[1-9][0-9]{0,2}$ ]] && [ "$TID_CONNECT_WALL" -le 180 ] || refuse USAGE\n', ''),
    ("wall-cap-gone", C, "wall-too-long", ' && [ "$TID_CONNECT_WALL" -le 180 ] || refuse USAGE', ' || refuse USAGE'),
    ("val-old-python-ok", V, "old-python", "    if not hdr or (int(hdr.group(1)), int(hdr.group(2))) < (3, 6):\n", "    if not hdr:\n"),
    ("py-unrecorded", R, "remote-python-recorded", '    say("HDR", "v2", "%d.%d" % tuple(sys.version_info[:2]))\n', '    say("HDR", "v2", "3.6")\n'),
    ("no-wall", C, "wall-term", '  if [ "$i" -ge "$WALL" ]; then\n', '  if [ "$i" -ge 100000 ]; then\n'),
    ("no-kill-escalation", C, "wall-kill", '      kill -KILL -- "-$SPID" 2>/dev/null || true\n', '      true\n'),
    ("verdict-trusted", C, "forged-pass", '  J=$(/usr/bin/python3 -I -B -S "$OUT/validator.py" "$OUT" 2>>"$LOG")\n',
     '  J="transcript=VALID verdict=$(grep "^TID VERDICT" "$OUT/listing.out" | cut -d" " -f3) remote-python=3.6"\n'),
    ("stderr-to-session", C, "wall-term", 'exec 2>>"$LOG"     #', ':     #'),
    ("out-public", C, "out-private", "umask 077\n", "umask 022\n"),
    ("ssh-option-dropped", C, "ssh-once-exact-argv", " -o ForwardAgent=no", ""),
    ("runas-changed", C, "production-runas", "RUNAS='exec timeout -k 10 120 env -i ", "RUNAS='exec timeout 120 env -i "),
    ("exit-zero-on-fail", C, "mismatch-h", ' *) exit 1 ;; esac\n', ' *) exit 0 ;; esac\n'),
]
src = {f: (HERE / f).read_text() for f in FILES}
inventory = None
surv = err = 0
with tempfile.TemporaryDirectory() as td:
    for name, f, target, old, new in MUTANTS:
        if src[f].count(old) != 1:
            print(f"MUTANT {name}: ERROR (anchor count {src[f].count(old)} in {f})"); err += 1; continue
        d = Path(td) / name
        d.mkdir()
        for g in FILES:
            (d / g).write_text(src[g].replace(old, new) if g == f else src[g])
        conn = (d / C).read_text()
        for var, g in (("BOUND", R), ("VBOUND", V)):
            conn = re.sub(rf"^{var}=[0-9a-f]{{64}}", f"{var}={hashlib.sha256((d / g).read_bytes()).hexdigest()}", conn,
                          count=1, flags=re.M)
        (d / C).write_text(conn)
        r = subprocess.run([sys.executable, "-I", str(d / "harness-tid.py")], capture_output=True, text=True,
                           env={"PATH": "/usr/bin:/bin", "HOME": str(Path.home()), "TID_PKG": str(d)}, timeout=1800)
        inv = re.search(r"^INVENTORY (.*)$", r.stdout, re.M)
        complete = inv is not None and target in inv.group(1).split() and re.search(r"^CASES (\d+) ", r.stdout, re.M) \
            and int(re.search(r"^CASES (\d+) ", r.stdout, re.M).group(1)) == len(inv.group(1).split())
        failed = re.findall(r"^CASE (\S+): FAIL", r.stdout, re.M)
        if complete and target in failed:
            print(f"MUTANT {name}: KILLED by {target} ({len(failed) - 1} other failing cases)")
        else:
            print(f"MUTANT {name}: SURVIVED (target {target}; inventory {'complete' if complete else 'INCOMPLETE'}; "
                  f"failing: {failed}; tail {r.stdout[-200:]!r} {r.stderr[-300:]!r})"); surv += 1
        shutil.rmtree(d, ignore_errors=True)
print(f"MUTANTS {len(MUTANTS)}; not killed by their target: {surv}; anchor errors: {err}")
sys.exit(1 if surv or err else 0)
