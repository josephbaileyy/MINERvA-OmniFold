"""Mutants for package (a) v2: each copies tid-remote.py, validate-tid.py, connect-tid.sh and harness-tid.py outside the
repository, mutates one file, REBINDS the copy's BOUND and VBOUND to the (possibly mutated) files' sha256 so that no
kill comes from the bound check, and runs the harness on the copy (TID_PKG; TID_FIXTURES points at the committed GENIE
fixtures). The unmutated copy runs first: its case inventory is the BASELINE. A mutant is KILLED only if the harness
exits nonzero, prints exactly the baseline inventory, and fails the mutant's named case. Exact-count anchors; exit 0
only if the baseline passes and every mutant is killed. Run: python3 -I mutants-tid.py

Before anything, the runner checks the PRODUCTION BOUND and VBOUND against the production files' sha256; every kill must
also reconcile the harness's CASES tally with its per-case results.

Not mutated (stated): the validator's NUL/non-ASCII byte checks (equivalent: the exact line schema rejects such lines);
the pre-ssh SENT-MISMATCH (ruling (d): a race); O_NOFOLLOW and O_NONBLOCK and the post-open fstat type checks in open_dir and
hash_leaf (each backed by the lstat type checks before open, so only a race between lstat and open could tell them apart);
the connector's own ssh-rc condition for exit 0 (the validator already requires ssh rc 0); the redirect of stderr to the
log once OUT exists (stderr is already /dev/null from the first line, which pre-log-stderr mutates); group_ok's pgid check
(a process-group leader cannot be moved to another group, EPERM, so no local case can make it differ); the marker's order alone or cleanup_refuse's second quarantine alone
(each guard covers the other: `marker-unprotected` removes both; the one difference, a SIGKILL inside the
mkdir/mv window, cannot be trapped); the elapsed-time source (bash SECONDS)."""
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
FIXTURES = HERE / "fixtures" / "genie-R-3_00_04"
MUTANTS = [
    # the remote: what it opens, and how
    ("cand-wander", R, "pass-six-files", '"GENIE-Generator/src/Framework/Utils/TuneId.cxx")',
     '"GENIE-Generator/src/Framework/Utils/Other/TuneId.h")'),
    ("leaf-follows-links", R, "link-candidate",
     "        if stat.S_ISLNK(st.st_mode):\n            raise Stop(\"LINK\")\n        if not stat.S_ISREG(st.st_mode):\n"
     "            raise Stop(\"NOT-REGULAR\")\n        fd = timed(t, os.open, name, LEAF_FLAGS, dir_fd=parent)\n",
     "        fd = timed(t, os.open, name, os.O_RDONLY | os.O_NONBLOCK, dir_fd=parent)\n"),
    ("dir-follows-links", R, "link-intermediate",
     "        st = timed(t, os.stat, name, dir_fd=parent, follow_symlinks=False)\n        if stat.S_ISLNK(st.st_mode):\n"
     "            raise Stop(\"LINK\")\n        if not stat.S_ISDIR(st.st_mode):\n            raise Stop(\"NOT-DIR\")\n"
     "        fd = timed(t, os.open, name, DIR_FLAGS, dir_fd=parent)\n",
     "        st = timed(t, os.stat, name, dir_fd=parent)\n        if not stat.S_ISDIR(st.st_mode):\n            raise Stop(\"NOT-DIR\")\n"
     "        fd = timed(t, os.open, name, os.O_RDONLY | os.O_DIRECTORY, dir_fd=parent)\n"),
    ("dangling-as-absent", R, "link-dangling",
     "        st = timed(t, os.stat, name, dir_fd=parent, follow_symlinks=False)\n        if stat.S_ISLNK(st.st_mode):\n"
     "            raise Stop(\"LINK\")\n        if not stat.S_ISREG(st.st_mode):\n",
     "        st = timed(t, os.stat, name, dir_fd=parent)\n        if not stat.S_ISREG(st.st_mode):\n"),
    ("not-dir-as-absent", R, "not-dir", "        if not stat.S_ISDIR(st.st_mode):\n            raise Stop(\"NOT-DIR\")\n",
     "        if not stat.S_ISDIR(st.st_mode):\n            raise Absent()\n"),
    ("release-not-walked", R, "link-ancestor-larsoft", "        for name in RELEASE:\n            nxt = open_dir(d, name, t, \"MISSING-RELEASE\")\n",
     "        for name in (\"/\".join(RELEASE),):\n            nxt = timed(t, os.open, name, DIR_FLAGS, dir_fd=d)\n"),
    ("missing-release-as-flavours", R, "missing-release", 'nxt = open_dir(d, name, t, "MISSING-RELEASE")', 'nxt = open_dir(d, name, t, "FLAVOURS")'),
    ("leaf-type-after-open", R, "socket-leaf", "        if not stat.S_ISREG(st.st_mode):\n            raise Stop(\"NOT-REGULAR\")\n        fd = timed",
     "        fd = timed"),
    ("eacces-as-absent", R, "eacces-dir-not-absent", '    return "ACCESS-ERROR"\n', '    return "ABSENT"\n'),
    ("leaf-eacces-as-absent", R, "eacces-leaf", '        r = reason_of(e, "ABSENT")\n        if r == "ABSENT":\n            raise Absent()\n        raise Stop(r)\n    try:\n        try:\n',
     '        raise Absent()\n    try:\n        try:\n'),
    ("no-alarm", R, "slow-op", "    signal.alarm(seconds)\n", "    signal.alarm(0)\n"),
    ("flavour-enoent-absent", R, "flavours", 'flavour_fds[f] = open_dir(d, f, t, "FLAVOURS")', 'flavour_fds[f] = open_dir(d, f, t, "MISSING-RELEASE")'),
    ("no-hpin-check", R, "mismatch-h", 'all(h == H_PIN for h in hs)', 'True'),
    ("no-cpin-check", R, "mismatch-cxx", '("yes" if c == C_PIN else "no")', '"yes"'),
    ("partial-ok", R, "cxx-partial", '    return lines, "FAIL CXX-PARTIAL"\n', '    return lines, "PASS -"\n'),
    ("nocand-ok", R, "no-candidate", '    if "absent" in hm.values():\n        return lines, "FAIL NO-CANDIDATE"\n', ''),
    ("pin-literal", R, "production-pins", 'H_PIN = "61e3704d', 'H_PIN = "71e3704d'),
    ("stderr-kept", R, "pass", "    os.dup2(null, 2)\n", "    sys.stderr.write('remote noise\\n')\n"),
    ("py-unrecorded", R, "remote-python-recorded", '    say("HDR", "v2", "%d.%d" % tuple(sys.version_info[:2]))\n', '    say("HDR", "v2", "3.6")\n'),
    # the validator
    ("val-no-recompute", V, "verdict-lie-only", "    if body[i:] != [want_verdict]:\n        return INVALID\n", "    want_verdict = body[-1]\n"),
    ("val-match-unchecked", V, "match-lie-only", "        if take() != m:\n            return INVALID\n", "        take()\n"),
    ("val-stderr-ok", V, "stderr-with-valid-stdout", '        if rc.strip() != "0" or os.stat(f"{out}/listing.err").st_size != 0:\n', '        if rc.strip() != "0":\n'),
    ("val-rc-ok", V, "ssh-rc-nonzero", '        if rc.strip() != "0" or os.stat(f"{out}/listing.err").st_size != 0:\n', '        if os.stat(f"{out}/listing.err").st_size != 0:\n'),
    ("val-unterminated-ok", V, "damaged-unterminated", '    if not out_bytes.endswith(b"\\n"):\n        return INVALID\n    lines = out_bytes.decode("ascii")[:-1].split("\\n")\n',
     '    lines = out_bytes.decode("ascii").rstrip("\\n").split("\\n")\n'),
    ("val-blank-ok", V, "damaged-blank", '    lines = out_bytes.decode("ascii")[:-1].split("\\n")\n',
     '    lines = [x for x in out_bytes.decode("ascii")[:-1].split("\\n") if x]\n'),
    ("val-truncation-any", V, "forged-pass", '    hdr = re.fullmatch(r"TID HDR v2 ([1-9][0-9]*)\\.(0|[1-9][0-9]*)", take() or "")\n',
     '    if not body[0].startswith("TID HDR"):\n        return "transcript=VALID verdict=" + body[-1].split()[2] + " remote-python=3.6"\n'
     '    hdr = re.fullmatch(r"TID HDR v2 ([1-9][0-9]*)\\.(0|[1-9][0-9]*)", take() or "")\n'),
    ("val-schema-loose", V, "damaged-leak", '    if lines[-1] != "TID END":\n', '    lines = [x for x in lines if x.startswith("TID ")]\n    if lines[-1] != "TID END":\n'),
    ("val-old-python-ok", V, "old-python", "    if not hdr or (int(hdr.group(1)), int(hdr.group(2))) < (3, 6):\n", "    if not hdr:\n"),
    ("val-version-loose", V, "noncanonical-python", 'r"TID HDR v2 ([1-9][0-9]*)\\.(0|[1-9][0-9]*)"', 'r"TID HDR v2 (\\d+)\\.(\\d+)"'),
    ("val-release-phase-wide", V, "cut-release-not-regular",
     '    "release": ("MISSING-RELEASE", "FLAVOURS", "LINK", "NOT-DIR", "ACCESS-ERROR", "TIMEOUT", "INTERNAL"),\n',
     '    "release": ("MISSING-RELEASE", "FLAVOURS", "LINK", "NOT-DIR", "NOT-REGULAR", "ACCESS-ERROR", "TIMEOUT", "INTERNAL"),\n'),
    ("val-flavour-phase-wide", V, "cut-flavour-missing-release",
     '    "flavour": ("FLAVOURS", "LINK", "NOT-DIR", "ACCESS-ERROR", "TIMEOUT", "INTERNAL"),\n',
     '    "flavour": ("MISSING-RELEASE", "FLAVOURS", "LINK", "NOT-DIR", "ACCESS-ERROR", "TIMEOUT", "INTERNAL"),\n'),
    ("val-candidates-phase-wide", V, "cut-candidates-flavours",
     '    "candidates": ("LINK", "NOT-DIR", "NOT-REGULAR", "ACCESS-ERROR", "TIMEOUT", "INTERNAL"),\n',
     '    "candidates": ("FLAVOURS", "LINK", "NOT-DIR", "NOT-REGULAR", "ACCESS-ERROR", "TIMEOUT", "INTERNAL"),\n'),
    ("val-match-phase-wide", V, "cut-match-link", '    "match": ("INTERNAL",),\n', '    "match": ("INTERNAL", "LINK"),\n'),
    ("val-match-phase-closed", V, "cut-match-internal",
     '        if i < len(body) and body[i].startswith("TID VERDICT FAIL "):\n            return fail_here(PHASE_REASONS["match"])\n', ''),
    ("val-dupend-ok", V, "damaged-dupend", "    if lines[-1] != \"TID END\":\n", "    while lines[-2:] == [\"TID END\", \"TID END\"]:\n        lines.pop()\n    if lines[-1] != \"TID END\":\n"),
    # the connector
    ("go-unchecked", C, "go-mismatch", '[ "$GO" = "$HAVE" ] || refuse GO-MISMATCH\n', ''),
    ("bound-unchecked", C, "bound-mismatch", '[ "$BOUND" = "$HAVE" ] || refuse BOUND-MISMATCH\n', ''),
    ("vbound-unchecked", C, "validator-bound-mismatch", '[ "$VBOUND" = "$VHAVE" ] || refuse BOUND-MISMATCH\n', ''),
    ("ac-unchecked", C, "no-ac", '''printf '%s\\n' "$P" | /usr/bin/grep -qx "Now drawing from 'AC Power'" || refuse NO-AC\n''', ''),
    ("ac-anywhere", C, "no-ac-elsewhere", '''/usr/bin/grep -qx "Now drawing from 'AC Power'"''', '''/usr/bin/grep -q "'AC Power'"'''),
    ("pmset-status-ignored", C, "pmset-fails", 'if ! P=$(pmset -g batt); then refuse NO-AC; fi\n', 'P="Now drawing from \'AC Power\'"\n'),
    ("usage-args-unchecked", C, "usage-args", '[ $# -eq 2 ] || refuse USAGE\n', ''),
    ("usage-go-unchecked", C, "usage-go-format", '[[ $GO =~ ^[0-9a-f]{64}$ ]] || refuse USAGE\n', ''),
    ("usage-parent-unchecked", C, "usage-parent-missing", '[ -d "$PARENT" ] || refuse USAGE\n', ''),
    ("wall-unparsed-ok", C, "wall-not-integer", '  [[ $TID_CONNECT_WALL =~ ^[1-9][0-9]{0,2}$ ]] && [ "$TID_CONNECT_WALL" -le 180 ] || refuse USAGE\n', ''),
    ("wall-cap-gone", C, "wall-too-long", ' && [ "$TID_CONNECT_WALL" -le 180 ] || refuse USAGE', ' || refuse USAGE'),
    ("wall-zero-ok", C, "wall-zero", '=~ ^[1-9][0-9]{0,2}$ ]]', '=~ ^[0-9]{1,3}$ ]]'),
    ("pre-log-stderr", C, "unwritable-parent", 'exec 2>/dev/null   # nothing local reaches', ':                  # nothing local reaches'),
    ("sent-recheck-gone", C, "sent-changed", '[ "$R2" = "$BOUND" ] && [ "$V2" = "$VBOUND" ]', '[ "$V2" = "$VBOUND" ]'),
    ("validator-recheck-gone", C, "validator-copy-changed", '[ "$R2" = "$BOUND" ] && [ "$V2" = "$VBOUND" ]', '[ "$R2" = "$BOUND" ]'),
    ("no-wall", C, "wall-term", '  if [ $((SECONDS - START)) -ge "$WALL" ]; then\n', '  if [ $((SECONDS - START)) -ge 100000 ]; then\n'),
    ("no-setpgrp", C, "wall-kill", "'setpgrp(0, 0) or exit 126; exec @ARGV or exit 127'", "'exec @ARGV or exit 127'"),
    ("no-kill-escalation", C, "wall-kill", '      signal_group KILL\n      echo "wall-kill kill', '      true\n      echo "wall-kill kill'),
    ("kill-polls-leader", C, "wall-orphan", '    if kill -0 -- "-$PG" 2>/dev/null; then       # any member', '    if kill -0 "$SPID" 2>/dev/null; then       # any member'),
    ("expiry-ignored", C, "wall-orphan", '    EXPIRED=1\n', ''),
    ("verdict-trusted", C, "forged-pass", '  J=$(/usr/bin/perl -e \'alarm 60; exec @ARGV or exit 127\' /usr/bin/python3 -I -B -S "$OUT/validator.py" "$OUT" 2>>"$LOG") \\\n    || J="transcript=INVALID verdict=NONE remote-python=NONE"\n',
     '  J="transcript=VALID verdict=$(grep "^TID VERDICT" "$OUT/listing.out" | cut -d" " -f3) remote-python=3.6"\n'),
    ("no-quarantine", C, "forged-pass", '    if [ -e "$OUT/$f" ]; then /bin/mv "$OUT/$f" "$OUT/quarantine-do-not-read/"; fi\n', '    true\n'),
    # the marker has two guards: it is written first, and cleanup_refuse re-runs quarantine with errexit off (so a
    # failed mkdir/mv still reaches the marker line). Either alone suffices; this mutant removes both.
    ("marker-unprotected", C, "quarantine-blocked",
     '  echo "INVALID transcript: quarantine-do-not-read/ is never read or committed; escalate to cov2d and the director" > "$OUT/INVALID-DO-NOT-READ"\n  [ -d "$OUT/quarantine-do-not-read" ] || /bin/mkdir -m 0700 "$OUT/quarantine-do-not-read"\n  for f in listing.out listing.err; do\n    if [ -e "$OUT/$f" ]; then /bin/mv "$OUT/$f" "$OUT/quarantine-do-not-read/"; fi\n  done\n}\n# group_ok: true unless ssh\'s leader is alive outside the recorded group (then only its own pid is signalled)\ngroup_ok() {\n  local g\n  kill -0 "$SPID" 2>/dev/null || return 0\n  g=$(/bin/ps -o pgid= -p "$SPID" 2>/dev/null | /usr/bin/tr -d \' \') || return 1\n  [ -n "$PG" ] && [ "$g" = "$PG" ]\n}\nsignal_group() {   # signal_group TERM|KILL\n  if group_ok; then\n    kill -"$1" -- "-$PG" 2>/dev/null || true\n  else\n    echo "pgid-mismatch: $1 to pid $SPID only" >> "$LOG"\n    kill -"$1" "$SPID" 2>/dev/null || true\n  fi\n}\ncleanup_refuse() {   # an unexpected failure or an interruption: stop ssh\'s group, quarantine, one fixed line\n  [ "${BASH_SUBSHELL:-0}" -eq 0 ] || exit 4   # set -E runs this trap inside $(...) too: fail only that subshell\n  trap - ERR INT TERM HUP\n  if [ -n "$SPID" ]; then signal_group KILL; fi\n  if [ -n "$OUT" ] && [ -d "$OUT" ]; then quarantine 2>/dev/null || true; fi\n',
     '  [ -d "$OUT/quarantine-do-not-read" ] || /bin/mkdir -m 0700 "$OUT/quarantine-do-not-read"\n  echo "INVALID transcript: quarantine-do-not-read/ is never read or committed; escalate to cov2d and the director" > "$OUT/INVALID-DO-NOT-READ"\n  for f in listing.out listing.err; do\n    if [ -e "$OUT/$f" ]; then /bin/mv "$OUT/$f" "$OUT/quarantine-do-not-read/"; fi\n  done\n}\n# group_ok: true unless ssh\'s leader is alive outside the recorded group (then only its own pid is signalled)\ngroup_ok() {\n  local g\n  kill -0 "$SPID" 2>/dev/null || return 0\n  g=$(/bin/ps -o pgid= -p "$SPID" 2>/dev/null | /usr/bin/tr -d \' \') || return 1\n  [ -n "$PG" ] && [ "$g" = "$PG" ]\n}\nsignal_group() {   # signal_group TERM|KILL\n  if group_ok; then\n    kill -"$1" -- "-$PG" 2>/dev/null || true\n  else\n    echo "pgid-mismatch: $1 to pid $SPID only" >> "$LOG"\n    kill -"$1" "$SPID" 2>/dev/null || true\n  fi\n}\ncleanup_refuse() {   # an unexpected failure or an interruption: stop ssh\'s group, quarantine, one fixed line\n  [ "${BASH_SUBSHELL:-0}" -eq 0 ] || exit 4   # set -E runs this trap inside $(...) too: fail only that subshell\n  trap - ERR INT TERM HUP\n  if [ -n "$SPID" ]; then signal_group KILL; fi\n'),
    ("errtrace-gone", C, "quarantine-blocked", "set -Eeuo pipefail", "set -euo pipefail"),
    ("survivor-unchecked", C, "group-survivor", 'if [ "$EXPIRED" -eq 0 ] && kill -0 -- "-$PG" 2>/dev/null; then   # ssh exited', 'if false; then   # ssh exited'),
    ("no-interrupt-trap", C, "interrupted", "trap cleanup_refuse ERR INT TERM HUP\n", "trap cleanup_refuse ERR\n"),
    ("copies-chmod-gone", C, "copies-0600-from-0400", '/bin/chmod 0600 "$OUT/remote-command.txt" "$OUT/validator.py"\n', ''),
    ("sha-status-gone", C, "unreadable-remote",
     "  local out\n  out=$(/usr/bin/shasum -a 256 \"$1\") || return 1\n  out=${out%% *}\n  [[ $out =~ ^[0-9a-f]{64}$ ]] || return 1\n  printf '%s' \"$out\"\n",
     "  printf '%s' \"$(/usr/bin/shasum -a 256 \"$1\" | /usr/bin/cut -c1-64)\"\n"),
    ("validator-failure-trusted", C, "validator-fails-after-valid-line",
     '    || J="transcript=INVALID verdict=NONE remote-python=NONE"\n', '    || true\n'),
    ("subshell-cleanup", C, "validator-fails-after-valid-line",
     '  [ "${BASH_SUBSHELL:-0}" -eq 0 ] || exit 4   # set -E runs this trap inside $(...) too: fail only that subshell\n', ''),
    ("validator-alarm-gone", C, "validator-hangs",
     "'alarm 60; exec @ARGV or exit 127' /usr/bin/python3", "'exec @ARGV or exit 127' /usr/bin/python3"),
    ("val-after-match-internal-refused", V, "cut-after-match-internal",
     '    if body[i:] == ["TID VERDICT FAIL INTERNAL"] and want_verdict != "TID VERDICT FAIL INTERNAL":\n        return f"transcript=VALID verdict=FAIL remote-python={py}"\n', ''),
    ("val-reads-before-rc", V, "validator-skips-raw-on-bad-rc",
     '        if rc.strip() != "0" or os.stat(f"{out}/listing.err").st_size != 0:\n            print(INVALID)                    # judged without reading either raw capture\n            return 0\n'
     '        with open(f"{out}/listing.out", "rb") as fh:\n            o = fh.read()\n',
     '        with open(f"{out}/listing.out", "rb") as fh:\n            o = fh.read()\n'
     '        if rc.strip() != "0" or os.stat(f"{out}/listing.err").st_size != 0:\n            print(INVALID)\n            return 0\n'),
    ("unit-leaf-fstat-unmapped", R, "unit-fstat-leaf-eio",
     '            regular = stat.S_ISREG(timed(t, os.fstat, fd).st_mode)\n        except OSError:\n            raise Stop("ACCESS-ERROR")\n',
     '            regular = stat.S_ISREG(timed(t, os.fstat, fd).st_mode)\n        except OSError:\n            raise\n'),
    ("unit-dir-fstat-unmapped", R, "unit-fstat-dir-eio", '    except OSError:\n        close(fd)\n        raise Stop("ACCESS-ERROR")\n',
     '    except OSError:\n        close(fd)\n        raise\n'),
    ("unit-read-unmapped", R, "unit-read-eio", '        except OSError as e:\n            raise Stop(reason_of(e, "ACCESS-ERROR"))\n',
     '        except OSError as e:\n            raise\n'),
    ("unit-close-unmapped", R, "unit-close-eio", '    except OSError:\n        raise Stop("ACCESS-ERROR")\n\n\ndef reason_of',
     '    except OSError:\n        raise\n\n\ndef reason_of'),
    ("cand-extra", R, "pass", '"GENIE-Generator/src/Framework/Utils/TuneId.cxx")',
     '"GENIE-Generator/src/Framework/Utils/TuneId.cxx", "GENIE-Generator/config/G18_02a/TuneId.h")'),
    ("invalid-sums-include-listing", C, "damaged-leak",
     "remote-command.txt validator.py ssh-rc.txt connect.log INVALID-DO-NOT-READ > SHA256SUMS)",
     "remote-command.txt validator.py quarantine-do-not-read/listing.out ssh-rc.txt connect.log INVALID-DO-NOT-READ > SHA256SUMS)"),
    ("out-public", C, "out-private", "umask 077\n", "umask 022\n"),
    ("ssh-option-dropped", C, "ssh-once-exact-argv", " -o ForwardAgent=no", ""),
    ("host-key-unchecked", C, "ssh-once-exact-argv", " -o StrictHostKeyChecking=yes", ""),
    ("runas-changed", C, "production-runas", "RUNAS='exec timeout -k 10 120 env -i ", "RUNAS='exec timeout 120 env -i "),
    ("exit-zero-on-fail", C, "mismatch-h", '  case "$J" in *"verdict=PASS"|*"verdict=HEADER-ONLY") exit 0 ;; esac\nfi\nexit 1\n',
     '  case "$J" in *"verdict=PASS"|*"verdict=HEADER-ONLY") exit 0 ;; esac\nfi\nexit 0\n'),
]
src = {f: (HERE / f).read_text() for f in FILES}


def package(d: Path, f=None, old=None, new=None) -> None:
    d.mkdir()
    for g in FILES:
        (d / g).write_text(src[g].replace(old, new) if g == f else src[g])
    conn = (d / C).read_text()
    for var, g in (("BOUND", R), ("VBOUND", V)):
        conn = re.sub(rf"^{var}=[0-9a-f]{{64}}", f"{var}={hashlib.sha256((d / g).read_bytes()).hexdigest()}", conn,
                      count=1, flags=re.M)
    (d / C).write_text(conn)


def harness(d: Path):
    r = subprocess.run([sys.executable, "-I", str(d / "harness-tid.py")], capture_output=True, text=True,
                       env={"PATH": "/usr/bin:/bin", "HOME": str(Path.home()), "TID_PKG": str(d),
                            "TID_FIXTURES": str(FIXTURES)}, timeout=3600)
    inv = re.search(r"^INVENTORY (.*)$", r.stdout, re.M)
    failed = re.findall(r"^CASE (\S+): FAIL", r.stdout, re.M)
    passed = re.findall(r"^CASE (\S+): PASS$", r.stdout, re.M)
    tally = re.search(r"^CASES (\d+) PASS (\d+) FAIL (\d+)$", r.stdout, re.M)
    names = inv.group(1).split() if inv else None
    if not (tally and names and int(tally.group(1)) == len(names) == len(passed) + len(failed)
            and int(tally.group(2)) == len(passed) and int(tally.group(3)) == len(failed)):
        names = None                     # an unreconciled tally never counts as the baseline inventory
    return r, names, failed


for var, g in (("BOUND", R), ("VBOUND", V)):
    want = hashlib.sha256((HERE / g).read_bytes()).hexdigest()
    if not re.search(rf"^{var}={want} ", src[C], re.M):
        print(f"PRODUCTION {var}: does not bind {g} ({want}); refusing to run")
        sys.exit(2)
surv = err = 0
with tempfile.TemporaryDirectory() as td:
    package(Path(td) / "baseline")
    r, baseline, failed = harness(Path(td) / "baseline")
    if r.returncode != 0 or not baseline or failed:
        print(f"BASELINE: FAILED (rc {r.returncode}; failing {failed}); {r.stdout[-300:]!r}")
        sys.exit(2)
    print(f"BASELINE: {len(baseline)} cases, all PASS")
    for name, f, target, old, new in MUTANTS:
        if src[f].count(old) != 1:
            print(f"MUTANT {name}: ERROR (anchor count {src[f].count(old)} in {f})"); err += 1; continue
        d = Path(td) / name
        package(d, f, old, new)
        r, inv, failed = harness(d)
        if r.returncode != 0 and inv == baseline and target in failed:
            print(f"MUTANT {name}: KILLED by {target} ({len(failed) - 1} other failing cases)")
        else:
            print(f"MUTANT {name}: SURVIVED (target {target}; rc {r.returncode}; inventory "
                  f"{'= baseline' if inv == baseline else 'DIFFERS'}; failing: {failed}; tail {r.stderr[-200:]!r})"); surv += 1
        shutil.rmtree(d, ignore_errors=True)
print(f"MUTANTS {len(MUTANTS)}; not killed by their target: {surv}; anchor errors: {err}")
sys.exit(1 if surv or err else 0)
