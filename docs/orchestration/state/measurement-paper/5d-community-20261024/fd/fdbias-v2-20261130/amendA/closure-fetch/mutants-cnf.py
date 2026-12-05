"""Mutants for the closure_nuwro fetch (Amendment A, R1 item 2), built from package (b)'s mutants-crd.py. Each copies
cnf-remote.py, validate-cnf.py, connect-cnf.sh and harness-cnf.py outside the repository, mutates one file, REBINDS the
copy's BOUND and VBOUND, and runs the harness on the copy (CNF_PKG; CNF_REPO names this repository for the production
cases). The unmutated copy runs first as the BASELINE. A mutant is KILLED only if the harness exits nonzero, prints
exactly the baseline inventory with a reconciled tally, and fails the mutant's named case. Exact-count anchors.
Run: python3 -I mutants-cnf.py

Not mutated (stated), as in packages (a) and (b):
- the validator's NUL/non-ASCII byte checks;
- the pre-ssh SENT-MISMATCH;
- O_NOFOLLOW and O_NONBLOCK and the post-open fstat checks (here: still regular, and the same ino and dev as the
  lstat);
- the connector's ssh-rc condition for exit 0;
- the post-OUT stderr redirect;
- group_ok's pgid check;
- the marker's order alone;
- the elapsed-time source.
New here:
- the pre-read size check alone and the read loop's size check alone: each backs the other, and `size-unbounded`
  removes both;
- the validator's remote_pin shape check, equivalent on every remote the harness builds.

An infrastructure error is never a verdict (the director's rule of 2026-12-04, after a full disk). A mutant is INVALID,
and the campaign STOPS there (exit 3; nothing after it runs or is credited), if a full disk appears anywhere in the
harness's output, if the harness's own stderr shows an errno-bearing OSError, if the tally does not reconcile (an
incomplete run), or if preparing or running the mutant raises OSError. test_mutants_cnf_runner.py tests this without
running the harness."""
import errno
import hashlib
import re
import shutil
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

HERE = Path(__file__).resolve().parent
R, V, C = "cnf-remote.py", "validate-cnf.py", "connect-cnf.sh"
FILES = (R, V, C, "harness-cnf.py")
REPO = HERE.parents[8]
MUTANTS = [
    # the remote
    ("noatime-dropped", R, "unit-open-has-noatime", "os.O_RDONLY | os.O_NOFOLLOW | noatime | os.O_NONBLOCK", "os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK"),
    ("noatime-optional", R, "unit-no-noatime-opens-nothing", '    if noatime is None:\n        raise Stop("NO-NOATIME")\n', '    if noatime is None:\n        noatime = 0\n'),
    ("target-follows", R, "link-dangling", "        return timed(t, os.stat, TARGET, dir_fd=parent, follow_symlinks=False)\n",
     "        return timed(t, os.stat, TARGET, dir_fd=parent)\n"),
    ("target-link-unchecked", R, "link-target", '    if stat.S_ISLNK(st0.st_mode):\n        raise Stop("LINK")\n', ''),
    ("target-type-unchecked", R, "socket-target", '    if not stat.S_ISREG(st0.st_mode):\n        raise Stop("NOT-REGULAR")\n', ''),
    ("size-unbounded", R, "too-large", "MAX_BYTES = 64 * 1024 * 1024\n", "MAX_BYTES = 1 << 40\n"),
    ("guard-compare-gone", R, "mtime-changed", '        if after != before or len(data) != before[3]:\n            raise Stop("GUARD-CHANGED")\n', ''),
    ("atime-check-gone", R, "atime-moved", '        if after[0] != before[0]:\n            raise Stop("ATIME-MOVED")\n', ''),
    ("data-before-guard", R, "atime-moved",
     '        say("STAT", "before", *[str(x) for x in before])\n        say("STAT", "after", *[str(x) for x in after])\n',
     '        say("STAT", "before", *[str(x) for x in before])\n        say("STAT", "after", *[str(x) for x in after])\n'
     '        say("DATA", base64.b64encode(data[:57]).decode("ascii"))\n'),
    ("sha-check-gone", R, "sha-mismatch", '        if h != PIN:\n            raise Stop("MISMATCH")\n', ''),
    ("target-renamed", R, "target-derivation", 'TARGET = "nuwro.json"', 'TARGET = "nuwro_sq.json"'),
    ("ancestor-follows", R, "link-ancestor",
     "        st = timed(t, os.stat, name, dir_fd=parent, follow_symlinks=False)\n        if stat.S_ISLNK(st.st_mode):\n"
     "            raise Stop(\"LINK\")\n        if not stat.S_ISDIR(st.st_mode):\n            raise Stop(\"NOT-DIR\")\n"
     "        fd = timed(t, os.open, name, DIR_FLAGS, dir_fd=parent)\n",
     "        st = timed(t, os.stat, name, dir_fd=parent)\n        if not stat.S_ISDIR(st.st_mode):\n            raise Stop(\"NOT-DIR\")\n"
     "        fd = timed(t, os.open, name, os.O_RDONLY | os.O_DIRECTORY, dir_fd=parent)\n"),
    ("not-dir-as-missing", R, "not-dir-ancestor", "        if not stat.S_ISDIR(st.st_mode):\n            raise Stop(\"NOT-DIR\")\n        fd = timed",
     "        if not stat.S_ISDIR(st.st_mode):\n            raise Stop(\"MISSING\")\n        fd = timed"),
    ("eacces-as-missing", R, "eacces-dir-not-missing", '    return "ACCESS-ERROR"\n', '    return "MISSING"\n'),
    ("no-alarm", R, "slow-op", "    signal.alarm(seconds)\n", "    signal.alarm(0)\n"),
    ("stderr-kept", R, "pass", "    os.dup2(null, 2)\n", "    sys.stderr.write('remote noise\\n')\n"),
    ("py-unrecorded", R, "remote-python-recorded", '    say("HDR", "v1", "%d.%d" % tuple(sys.version_info[:2]))\n', '    say("HDR", "v1", "3.6")\n'),
    ("pin-literal", R, "production-pin", 'PIN = "38e47eb6', 'PIN = "48e47eb6'),
    ("data-line-wide", R, "pass", '        for i in range(0, len(enc), 76):\n            say("DATA", enc[i:i + 76])\n',
     '        for i in range(0, len(enc), 80):\n            say("DATA", enc[i:i + 80])\n'),
    ("stat-after-unprinted", R, "pass-exact-lines", '        say("STAT", "after", *[str(x) for x in after])\n', ''),
    ("unit-leaf-fstat-unmapped", R, "unit-fstat-leaf-eio", '            fs = timed(t, os.fstat, fd)\n        except OSError:\n            raise Stop("ACCESS-ERROR")\n',
     '            fs = timed(t, os.fstat, fd)\n        except OSError:\n            raise\n'),
    ("unit-dir-fstat-unmapped", R, "unit-fstat-dir-eio", '    except OSError:\n        close(fd)\n        raise Stop("ACCESS-ERROR")\n',
     '    except OSError:\n        close(fd)\n        raise\n'),
    ("unit-read-unmapped", R, "unit-read-eio", '        except OSError as e:\n            raise Stop(reason_of(e, "ACCESS-ERROR"))\n    finally:',
     '        except OSError as e:\n            raise\n    finally:'),
    ("unit-close-unmapped", R, "unit-close-eio", '    except OSError:\n        raise Stop("ACCESS-ERROR")\n\n\ndef reason_of',
     '    except OSError:\n        raise\n\n\ndef reason_of'),
    ("unit-lstat-unmapped", R, "unit-lstat-after-eio",
     '        return timed(t, os.stat, TARGET, dir_fd=parent, follow_symlinks=False)\n    except OSError as e:\n        raise Stop(reason_of(e, "MISSING"))\n',
     '        return timed(t, os.stat, TARGET, dir_fd=parent, follow_symlinks=False)\n    except OSError as e:\n        raise\n'),
    # the validator
    ("val-atime-rule", V, "cut-stat-atime-equal", '        if r == "ATIME-MOVED" and after[0] != before[0]:\n', '        if r == "ATIME-MOVED":\n'),
    ("val-guard-rule", V, "cut-stat-guard-atime-differs", '        if r == "GUARD-CHANGED" and after[0] == before[0]:\n', '        if r == "GUARD-CHANGED":\n'),
    ("val-stat-internal-refused", V, "cut-stat-internal", '        if r == "INTERNAL":\n            return fail, None\n', ''),
    ("val-stat-equal-unchecked", V, "cut-stat-unequal-sha", '    if after != before:\n        return INVALID, None\n', ''),
    ("val-mismatch-rule", V, "data-on-mismatch", '        return (fail, None) if rest == ["CNF VERDICT FAIL MISMATCH"] else (INVALID, None)\n', '        return (fail, None)\n'),
    ("val-pin-unchecked", V, "sha-line-lie", '    if h != pin:\n', '    if False:\n'),
    ("val-data-sha-unchecked", V, "data-lie", '    if len(data) != before[3] or hashlib.sha256(data).hexdigest() != pin:\n', '    if len(data) != before[3]:\n'),
    ("val-size-unchecked", V, "size-lie", '    if len(data) != before[3] or hashlib.sha256(data).hexdigest() != pin:\n', '    if hashlib.sha256(data).hexdigest() != pin:\n'),
    ("val-line-length-unchecked", V, "short-data-line", '    if any(len(c) != 76 for c in chunks[:-1]):\n        return INVALID, None\n', ''),
    ("val-walk-reasons-wide", V, "cut-walk-atime", 'WALK_REASONS = ("MISSING", ', 'WALK_REASONS = ("ATIME-MOVED", "MISSING", '),
    ("val-internal-after-sha-refused", V, "cut-data-internal",
     '    if rest[-1:] == ["CNF VERDICT FAIL INTERNAL"] and all(DATA_RE.fullmatch(x) for x in rest[:-1]):\n        return fail, None\n', ''),
    ("val-writes-on-fail", V, "sha-mismatch", '        if data is not None:\n', '        if True:\n'),
    ("val-stderr-ok", V, "stderr-with-valid-stdout", '        if rc.strip() != "0" or os.stat(f"{out}/listing.err").st_size != 0:\n', '        if rc.strip() != "0":\n'),
    ("val-rc-ok", V, "ssh-rc-nonzero", '        if rc.strip() != "0" or os.stat(f"{out}/listing.err").st_size != 0:\n', '        if os.stat(f"{out}/listing.err").st_size != 0:\n'),
    ("val-unterminated-ok", V, "damaged-unterminated", '    if not out_bytes.endswith(b"\\n"):\n        return INVALID, None\n    lines = out_bytes.decode("ascii")[:-1].split("\\n")\n',
     '    lines = out_bytes.decode("ascii").rstrip("\\n").split("\\n")\n'),
    ("val-blank-ok", V, "damaged-blank", '    lines = out_bytes.decode("ascii")[:-1].split("\\n")\n',
     '    lines = [x for x in out_bytes.decode("ascii")[:-1].split("\\n") if x]\n'),
    ("val-truncation-any", V, "forged-pass", '    hdr = re.fullmatch(r"CNF HDR v1 ([1-9][0-9]*)\\.(0|[1-9][0-9]*)", body[0] if body else "")\n',
     '    if not body[0].startswith("CNF HDR"):\n        return "transcript=VALID verdict=" + body[-1].split()[2] + " remote-python=3.6", None\n'
     '    hdr = re.fullmatch(r"CNF HDR v1 ([1-9][0-9]*)\\.(0|[1-9][0-9]*)", body[0] if body else "")\n'),
    ("val-schema-loose", V, "damaged-leak", '    if lines[-1] != "CNF END":\n', '    lines = [x for x in lines if x.startswith("CNF ")]\n    if lines[-1] != "CNF END":\n'),
    ("val-old-python-ok", V, "old-python", "    if not hdr or (int(hdr.group(1)), int(hdr.group(2))) < (3, 6):\n", "    if not hdr:\n"),
    ("val-version-loose", V, "noncanonical-python", 'r"CNF HDR v1 ([1-9][0-9]*)\\.(0|[1-9][0-9]*)"', 'r"CNF HDR v1 (\\d+)\\.(\\d+)"'),
    ("val-dupend-ok", V, "damaged-dupend", "    if lines[-1] != \"CNF END\":\n", "    while lines[-2:] == [\"CNF END\", \"CNF END\"]:\n        lines.pop()\n    if lines[-1] != \"CNF END\":\n"),
    ("val-reads-before-rc", V, "validator-skips-raw-on-bad-rc",
     '        if rc.strip() != "0" or os.stat(f"{out}/listing.err").st_size != 0:\n            print(INVALID)                    # judged without reading either raw capture\n            return 0\n'
     '        with open(f"{out}/listing.out", "rb") as fh:\n            o = fh.read()\n',
     '        with open(f"{out}/listing.out", "rb") as fh:\n            o = fh.read()\n'
     '        if rc.strip() != "0" or os.stat(f"{out}/listing.err").st_size != 0:\n            print(INVALID)\n            return 0\n'),
    # the connector
    ("go-unchecked", C, "go-mismatch", '[ "$GO" = "$HAVE" ] || refuse GO-MISMATCH\n', ''),
    ("bound-unchecked", C, "bound-mismatch", '[ "$BOUND" = "$HAVE" ] || refuse BOUND-MISMATCH\n', ''),
    ("vbound-unchecked", C, "validator-bound-mismatch", '[ "$VBOUND" = "$VHAVE" ] || refuse BOUND-MISMATCH\n', ''),
    ("ac-unchecked", C, "no-ac", """printf '%s\\n' "$P" | /usr/bin/grep -qx "Now drawing from 'AC Power'" || refuse NO-AC\n""", ''),
    ("ac-anywhere", C, "no-ac-elsewhere", """/usr/bin/grep -qx "Now drawing from 'AC Power'\"""", """/usr/bin/grep -q "'AC Power'\""""),
    ("pmset-status-ignored", C, "pmset-fails", 'if ! P=$(pmset -g batt); then refuse NO-AC; fi\n', 'P="Now drawing from \'AC Power\'"\n'),
    ("usage-args-unchecked", C, "usage-args", '[ $# -eq 2 ] || refuse USAGE\n', ''),
    ("usage-go-unchecked", C, "usage-go-format", '[[ $GO =~ ^[0-9a-f]{64}$ ]] || refuse USAGE\n', ''),
    ("usage-parent-unchecked", C, "usage-parent-missing", '[ -d "$PARENT" ] || refuse USAGE\n', ''),
    ("wall-unparsed-ok", C, "wall-not-integer", '  [[ $CNF_CONNECT_WALL =~ ^[1-9][0-9]{0,2}$ ]] && [ "$CNF_CONNECT_WALL" -le 180 ] || refuse USAGE\n', ''),
    ("wall-cap-gone", C, "wall-too-long", ' && [ "$CNF_CONNECT_WALL" -le 180 ] || refuse USAGE', ' || refuse USAGE'),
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
     '  J="transcript=VALID verdict=$(grep "^CNF VERDICT" "$OUT/listing.out" | cut -d" " -f3) remote-python=3.6"\n'),
    ("no-quarantine", C, "forged-pass", '    if [ -e "$OUT/$f" ]; then /bin/mv "$OUT/$f" "$OUT/quarantine-do-not-read/"; fi\n', '    true\n'),
    # the marker has two guards: it is written first, and cleanup_refuse re-runs quarantine with errexit off (so a
    # failed mkdir/mv still reaches the marker line). Either alone suffices; this mutant removes both.
    ("marker-unprotected", C, "quarantine-blocked",
     '  echo "INVALID transcript: quarantine-do-not-read/ is never read or committed; escalate to cov2d and the director" > "$OUT/INVALID-DO-NOT-READ"\n  [ -d "$OUT/quarantine-do-not-read" ] || /bin/mkdir -m 0700 "$OUT/quarantine-do-not-read"\n  for f in listing.out listing.err nuwro.json; do\n    if [ -e "$OUT/$f" ]; then /bin/mv "$OUT/$f" "$OUT/quarantine-do-not-read/"; fi\n  done\n}\n# group_ok: true unless ssh\'s leader is alive outside the recorded group (then only its own pid is signalled)\ngroup_ok() {\n  local g\n  kill -0 "$SPID" 2>/dev/null || return 0\n  g=$(/bin/ps -o pgid= -p "$SPID" 2>/dev/null | /usr/bin/tr -d \' \') || return 1\n  [ -n "$PG" ] && [ "$g" = "$PG" ]\n}\nsignal_group() {   # signal_group TERM|KILL\n  if group_ok; then\n    kill -"$1" -- "-$PG" 2>/dev/null || true\n  else\n    echo "pgid-mismatch: $1 to pid $SPID only" >> "$LOG"\n    kill -"$1" "$SPID" 2>/dev/null || true\n  fi\n}\ncleanup_refuse() {   # an unexpected failure or an interruption: stop ssh\'s group, quarantine, one fixed line\n  [ "${BASH_SUBSHELL:-0}" -eq 0 ] || exit 4   # set -E runs this trap inside $(...) too: fail only that subshell\n  trap - ERR INT TERM HUP\n  if [ -n "$SPID" ]; then signal_group KILL; fi\n  if [ -n "$OUT" ] && [ -d "$OUT" ]; then quarantine 2>/dev/null || true; fi\n',
     '  [ -d "$OUT/quarantine-do-not-read" ] || /bin/mkdir -m 0700 "$OUT/quarantine-do-not-read"\n  echo "INVALID transcript: quarantine-do-not-read/ is never read or committed; escalate to cov2d and the director" > "$OUT/INVALID-DO-NOT-READ"\n  for f in listing.out listing.err nuwro.json; do\n    if [ -e "$OUT/$f" ]; then /bin/mv "$OUT/$f" "$OUT/quarantine-do-not-read/"; fi\n  done\n}\n# group_ok: true unless ssh\'s leader is alive outside the recorded group (then only its own pid is signalled)\ngroup_ok() {\n  local g\n  kill -0 "$SPID" 2>/dev/null || return 0\n  g=$(/bin/ps -o pgid= -p "$SPID" 2>/dev/null | /usr/bin/tr -d \' \') || return 1\n  [ -n "$PG" ] && [ "$g" = "$PG" ]\n}\nsignal_group() {   # signal_group TERM|KILL\n  if group_ok; then\n    kill -"$1" -- "-$PG" 2>/dev/null || true\n  else\n    echo "pgid-mismatch: $1 to pid $SPID only" >> "$LOG"\n    kill -"$1" "$SPID" 2>/dev/null || true\n  fi\n}\ncleanup_refuse() {   # an unexpected failure or an interruption: stop ssh\'s group, quarantine, one fixed line\n  [ "${BASH_SUBSHELL:-0}" -eq 0 ] || exit 4   # set -E runs this trap inside $(...) too: fail only that subshell\n  trap - ERR INT TERM HUP\n  if [ -n "$SPID" ]; then signal_group KILL; fi\n'),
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
    ("invalid-sums-include-listing", C, "damaged-leak",
     "remote-command.txt validator.py ssh-rc.txt connect.log INVALID-DO-NOT-READ > SHA256SUMS)",
     "remote-command.txt validator.py quarantine-do-not-read/listing.out ssh-rc.txt connect.log INVALID-DO-NOT-READ > SHA256SUMS)"),
    ("out-public", C, "out-private", "umask 077\n", "umask 022\n"),
    ("ssh-option-dropped", C, "ssh-once-exact-argv", " -o ForwardAgent=no", ""),
    ("host-key-unchecked", C, "ssh-once-exact-argv", " -o StrictHostKeyChecking=yes", ""),
    ("runas-changed", C, "production-runas", "RUNAS='exec timeout -k 10 120 env -i ", "RUNAS='exec timeout 120 env -i "),
    ("quarantine-nuwro-gone", C, "invalid-quarantines-nuwro", "  for f in listing.out listing.err nuwro.json; do\n", "  for f in listing.out listing.err; do\n"),
    ("sums-nuwro-gone", C, "pass-file-written", "listing.out listing.err ssh-rc.txt connect.log nuwro.json > SHA256SUMS)", "listing.out listing.err ssh-rc.txt connect.log > SHA256SUMS)"),
    ("exit-zero-on-fail", C, "sha-mismatch", '  case "$J" in *"verdict=PASS") exit 0 ;; esac\nfi\nexit 1\n',
     '  case "$J" in *"verdict=PASS") exit 0 ;; esac\nfi\nexit 0\n'),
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
    r = subprocess.run([sys.executable, "-I", str(d / "harness-cnf.py")], capture_output=True, text=True,
                       env={"PATH": "/usr/bin:/bin", "HOME": str(Path.home()), "CNF_PKG": str(d),
                            "CNF_REPO": str(REPO)}, timeout=3600)
    return parse(r)


def parse(r):
    """(r, the case inventory or None if the tally does not reconcile, the failing cases) from a harness run."""
    inv = re.search(r"^INVENTORY (.*)$", r.stdout, re.M)
    failed = re.findall(r"^CASE (\S+): FAIL", r.stdout, re.M)
    passed = re.findall(r"^CASE (\S+): PASS$", r.stdout, re.M)
    tally = re.search(r"^CASES (\d+) PASS (\d+) FAIL (\d+)$", r.stdout, re.M)
    names = inv.group(1).split() if inv else None
    if not (tally and names and int(tally.group(1)) == len(names) == len(passed) + len(failed)
            and int(tally.group(2)) == len(passed) and int(tally.group(3)) == len(failed)):
        names = None                     # an unreconciled tally never counts as the baseline inventory
    return r, names, failed


# An infrastructure error is never a verdict (the director, 2026-12-04; round 2 of read crd-v11, findings 8 and 9, applied
# to every runner). A mutant is INVALID, and the campaign stops, on:
# - a full disk or exceeded quota named anywhere in the harness's output;
# - an exception line in the harness's own stderr carrying an infrastructure errno (INFRA_ERRNO_NAMES) or a negative
#   one, qualified names included;
# - an unreconciled tally (an incomplete run), or the runner's own timeout;
# - free space on /tmp or the worktree's filesystem below FLOOR at any 0.5 s sample during the run (a fill that comes and
#   goes between two samples is a stated limit), since a connector's ENOSPC is hidden behind its closed stderr;
# - an OSError while preparing or running the mutant.
DISK_FULL = re.compile(r"No space left on device|Disk quota exceeded|\bENOSPC\b")
# Only an INFRASTRUCTURE errno makes an errno line INVALID (the director's ruling (a), 2026-12-04): resolved by symbolic
# name from this platform's errno module (an unknown name fails loudly), plus any negative errno. Any other errno line
# counts nowhere: neither INVALID nor evidence of a kill.
INFRA_ERRNO_NAMES = ("EIO", "ENOMEM", "ENFILE", "EMFILE", "EFBIG", "ENOSPC", "EROFS", "ENOBUFS", "EDQUOT", "EAGAIN")
INFRA_ERRNOS = frozenset(getattr(errno, n) for n in INFRA_ERRNO_NAMES)
ERRNO_LINE = re.compile(r"^[\w.]+: \[Errno (-?\d+)\]", re.M)


def infra_errno(text: str) -> bool:
    """True if any errno-bearing exception line in text carries an infrastructure errno or a negative one."""
    return any(int(n) < 0 or int(n) in INFRA_ERRNOS for n in ERRNO_LINE.findall(text))
FLOOR = 2 * 1024 ** 3               # bytes; the least free space a run may see
START_GATE = 30 * 1024 ** 3         # bytes; the campaign refuses to start below this
WATCH = ("/tmp", str(HERE))         # the harness's temporary tree, and the worktree's filesystem
POLL = 0.5


def free_now(paths=WATCH) -> int:
    try:
        return min(shutil.disk_usage(p).free for p in paths)
    except OSError:
        return 0


def watched(fn, *a, poll=POLL):
    """(fn(*a), the least free space seen on WATCH, sampled before, every `poll` seconds during, and after the call)."""
    low, stop = [free_now()], threading.Event()

    def loop():
        while not stop.wait(poll):
            low.append(free_now())
    th = threading.Thread(target=loop, daemon=True)
    th.start()
    try:
        out = fn(*a)
    finally:
        stop.set()
        th.join()
    return out, min(low + [free_now()])


def classify(r, inv, failed, baseline, target, low=None) -> str:
    """KILLED, SURVIVED or INVALID for one mutant's harness run (inv is None when the tally did not reconcile)."""
    if DISK_FULL.search(r.stdout) or DISK_FULL.search(r.stderr) or infra_errno(r.stderr) or inv is None \
            or (low is not None and low < FLOOR):
        return "INVALID"
    return "KILLED" if r.returncode != 0 and inv == baseline and target in failed else "SURVIVED"


def campaign(mutants, td: Path, baseline, harness_fn=None, package_fn=None, out=print, watch=watched) -> int:
    """Run each mutant; stop at the first INVALID. Exit code: 0 every mutant killed, 1 a survivor or anchor error,
    3 stopped INVALID (nothing after it is run or credited)."""
    harness_fn, package_fn = harness_fn or harness, package_fn or package
    surv = err = 0
    for name, f, target, old, new in mutants:
        if src[f].count(old) != 1:
            out(f"MUTANT {name}: ERROR (anchor count {src[f].count(old)} in {f})"); err += 1; continue
        d = td / name
        low = None
        try:
            package_fn(d, f, old, new)
            (r, inv, failed), low = watch(harness_fn, d)
            verdict = classify(r, inv, failed, baseline, target, low)
        except (OSError, subprocess.TimeoutExpired) as e:
            r, inv, failed = subprocess.CompletedProcess([], -1, "", f"{type(e).__name__}: {e}"), None, []
            verdict = "INVALID"
        if verdict == "INVALID":
            out(f"MUTANT {name}: INVALID (an infrastructure error or an incomplete run; rc {r.returncode}; least free "
                f"{low}; tail {(r.stderr or r.stdout)[-200:]!r})")
            out(f"CAMPAIGN STOPPED at {name}: INVALID; nothing after it is run or credited")
            return 3
        if verdict == "KILLED":
            out(f"MUTANT {name}: KILLED by {target} ({len(failed) - 1} other failing cases)")
        else:
            out(f"MUTANT {name}: SURVIVED (target {target}; rc {r.returncode}; inventory "
                f"{'= baseline' if inv == baseline else 'DIFFERS'}; failing: {failed}; tail {r.stderr[-200:]!r})"); surv += 1
        shutil.rmtree(d, ignore_errors=True)
    out(f"MUTANTS {len(mutants)}; not killed by their target: {surv}; anchor errors: {err}")
    return 1 if surv or err else 0


def main() -> int:
    for var, g in (("BOUND", R), ("VBOUND", V)):
        want = hashlib.sha256((HERE / g).read_bytes()).hexdigest()
        if not re.search(rf"^{var}={want} ", src[C], re.M):
            print(f"PRODUCTION {var}: does not bind {g} ({want}); refusing to run")
            return 2
    if free_now() < START_GATE:
        print(f"START GATE: {free_now()} bytes free on {WATCH}, below {START_GATE}; refusing to start")
        return 2
    with tempfile.TemporaryDirectory() as td:
        package(Path(td) / "baseline")
        (r, baseline, failed), low = watched(harness, Path(td) / "baseline")
        if r.returncode != 0 or not baseline or failed or classify(r, baseline, failed, baseline, "", low) == "INVALID":
            print(f"BASELINE: FAILED (rc {r.returncode}; failing {failed}; least free {low}); {r.stdout[-300:]!r}")
            return 2
        print(f"BASELINE: {len(baseline)} cases, all PASS; least free {low} bytes")
        return campaign(MUTANTS, Path(td), baseline)


if __name__ == "__main__":
    sys.exit(main())
