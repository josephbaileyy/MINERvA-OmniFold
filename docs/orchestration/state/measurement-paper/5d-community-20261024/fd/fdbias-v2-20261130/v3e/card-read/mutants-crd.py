"""Mutants for package (b) v1.1, built from package (a)'s bound mutants-tid.py. Each copies crd-remote.py, validate-crd.py,
connect-crd.sh and harness-crd.py outside the repository, mutates one file, REBINDS the copy's BOUND and VBOUND to the
(possibly mutated) files' sha256 so that no kill comes from the bound check, and runs the harness on the copy (CRD_PKG;
CRD_STEP0 points at the committed step-0 stdout, CRD_TIDRUN at package (a)'s committed run-1 listing). The harness then builds its own fixture-pinned copy from the mutated
files, so every mutation outside the PINS block reaches the cases. A mutation inside it is caught by production-pins.
The unmutated copy runs first: its case inventory is the BASELINE. A mutant is KILLED only if the harness exits nonzero,
prints exactly the baseline inventory, and fails the mutant's named case. Exact-count anchors; exit 0 only if the
baseline passes and every mutant is killed. Run: python3 -I mutants-crd.py

Before anything, the runner checks the PRODUCTION BOUND and VBOUND against the production files' sha256. Every kill must
also reconcile the harness's CASES tally with its per-case results.

An infrastructure error is never a verdict (v1.1, the director's rule of 2026-12-04). A mutant is INVALID, and the
campaign STOPS there (exit 3; nothing after it runs or is credited), if a full disk appears anywhere in the harness's
output, if the harness's own stderr shows an errno-bearing OSError, if the tally does not reconcile (an incomplete run),
or if preparing or running the mutant raises OSError. test_mutants_crd_runner.py tests this without running the harness.

Not mutated (stated), as in package (a):
- the validator's NUL/non-ASCII byte checks;
- the pre-ssh SENT-MISMATCH;
- O_NOFOLLOW, O_NONBLOCK and the post-open fstat type checks;
- the connector's own ssh-rc condition for exit 0;
- the post-OUT stderr redirect;
- group_ok's pgid check;
- the marker's order alone or cleanup_refuse's second quarantine alone;
- the elapsed-time source.
New in (b):
- remote_constants' shape checks in the validator (sorted PINS == CANDIDATES, three distinct candidates, 64-hex pins,
  a positive integer count). They are equivalent on every remote the harness can build, since the fixture copy rewrites
  only PINS values, and any remote whose constants break them already fails every VALID case through the walk itself."""
import errno
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

HERE = Path(__file__).resolve().parent
R, V, C = "crd-remote.py", "validate-crd.py", "connect-crd.sh"
FILES = (R, V, C, "harness-crd.py")
STEP0 = HERE / "step0" / "run" / "stdout.txt"
TIDRUN = HERE.parent / "tuneid-check" / "run-1" / "out-tid.divmXj" / "listing.out"
TREE_ANCHOR = 'TREE = ("GENIE-Generator",)   # the source-tree root under each flavour; CANDIDATES and COUNT_DIR are relative to it\n'
MUTANTS = [
    # v1.1: the source-tree root (TREE) under each flavour
    ("tree-dropped", R, "v1-layout-only", "        for name in TREE + tuple(parts[:-1]):\n", "        for name in parts[:-1]:\n"),
    ("count-tree-dropped", R, "no-tree", "        for name in TREE + COUNT_DIR:\n", "        for name in COUNT_DIR:\n"),
    ("tree-literal", R, "tree-root-proven", 'TREE = ("GENIE-Generator",)', 'TREE = ("GENIE",)'),
    # round 2 (read crd-v11, finding 4): any other binding or a non-literal value of TREE is refused
    ("tree-concat", R, "tree-root-proven", 'TREE = ("GENIE-Generator",)', 'TREE = ("GENIE-Generator",) + ()'),
    ("tree-augassign", R, "tree-root-proven", 'TREE = ("GENIE-Generator",)   # the source-tree root under each flavour; CANDIDATES and COUNT_DIR are relative to it\n',
     'TREE = ("GENIE-Generator",)   # the source-tree root under each flavour; CANDIDATES and COUNT_DIR are relative to it\nTREE += ()\n'),
    ("tree-global-rebind", R, "tree-root-proven", "def main(argv):\n", "def main(argv):\n    global TREE\n    TREE = TREE\n"),
    # round 2 (the director's canary condition): the cleanup restores every mode, so moved locked fixtures go too
    ("restore-modes-gone", "harness-crd.py", "cleanup-moved-lock",
     "            owner_rwx(os.path.join(dirpath, name))\n", "            pass\n"),
    # round 3 (read crd-v11r2, finding 2): a parameter named TREE, and a star import, are bindings too
    ("tree-param", R, "tree-root-proven", "def main(argv):\n", "def main(argv, TREE=TREE):\n"),
    ("tree-star-import", R, "tree-root-proven", TREE_ANCHOR, TREE_ANCHOR + "from os import *\n"),
    ("tree-follows", R, "link-tree",
     '        d = flavour_fd\n        for name in TREE + tuple(parts[:-1]):\n            d = open_dir(d, name, t, "ABSENT")\n'
     '            fds.append(d)\n',
     '        d = timed(t, os.open, TREE[0], os.O_RDONLY | os.O_DIRECTORY, dir_fd=flavour_fd)\n        fds.append(d)\n'
     '        for name in tuple(parts[:-1]):\n            d = open_dir(d, name, t, "ABSENT")\n            fds.append(d)\n'),
    # the remote: what it opens, and how
    ("cand-wander", R, "pass-exact-lines", '"config/G18_02b/TuneGeneratorList.xml")',
     '"config/G18_02b/G18_02b_02_11b/ModelConfiguration.xml")'),
    ("cand-extra", R, "pass", '"config/G18_02b/TuneGeneratorList.xml")',
     '"config/G18_02b/TuneGeneratorList.xml", "config/G18_02a/ModelConfiguration.xml")'),
    ("leaf-follows-links", R, "link-candidate",
     "        if stat.S_ISLNK(st.st_mode):\n            raise Stop(\"LINK\")\n        if not stat.S_ISREG(st.st_mode):\n"
     "            raise Stop(\"NOT-REGULAR\")\n        fd = timed(t, os.open, name, LEAF_FLAGS, dir_fd=parent)\n",
     "        fd = timed(t, os.open, name, os.O_RDONLY | os.O_NONBLOCK, dir_fd=parent)\n"),
    ("dir-follows-links", R, "link-g18b",
     "        st = timed(t, os.stat, name, dir_fd=parent, follow_symlinks=False)\n        if stat.S_ISLNK(st.st_mode):\n"
     "            raise Stop(\"LINK\")\n        if not stat.S_ISDIR(st.st_mode):\n            raise Stop(\"NOT-DIR\")\n"
     "        fd = timed(t, os.open, name, DIR_FLAGS, dir_fd=parent)\n",
     "        st = timed(t, os.stat, name, dir_fd=parent)\n        if not stat.S_ISDIR(st.st_mode):\n            raise Stop(\"NOT-DIR\")\n"
     "        fd = timed(t, os.open, name, os.O_RDONLY | os.O_DIRECTORY, dir_fd=parent)\n"),
    ("dangling-as-absent", R, "link-dangling",
     "        st = timed(t, os.stat, name, dir_fd=parent, follow_symlinks=False)\n        if stat.S_ISLNK(st.st_mode):\n"
     "            raise Stop(\"LINK\")\n        if not stat.S_ISREG(st.st_mode):\n",
     "        st = timed(t, os.stat, name, dir_fd=parent)\n        if not stat.S_ISREG(st.st_mode):\n"),
    ("not-dir-as-absent", R, "not-dir-g18b", "        if not stat.S_ISDIR(st.st_mode):\n            raise Stop(\"NOT-DIR\")\n",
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
    ("no-pin-check", R, "mismatch-model", '            m = "absent" if h is None else ("yes" if h == PINS[rel] else "no")\n',
     '            m = "absent" if h is None else "yes"\n'),
    ("nocand-ok", R, "no-candidate", '    if "absent" in ms:\n        return lines, "FAIL NO-CANDIDATE"\n', ''),
    ("count-ignored", R, "extra-file", '    if any(counts[f] != EXPECT_COUNT for f in FLAVOURS):\n        return lines, "FAIL COUNT"\n', ''),
    ("count-dirs", R, "pass", "            if not stat.S_ISDIR(st.st_mode):\n                n += 1\n", "            n += 1\n"),
    ("count-follows-links", R, "unit-count-value", "st = timed(t, os.stat, name, dir_fd=d, follow_symlinks=False)",
     "st = timed(t, os.stat, name, dir_fd=d)"),
    ("count-dir-wrong", R, "extra-file", 'COUNT_DIR = ("config", "G18_02b")', 'COUNT_DIR = ("config",)'),
    ("count-enoent-as-access", R, "no-g18b", '            d = open_dir(d, name, t, "NO-CANDIDATE")\n', '            d = open_dir(d, name, t, "ACCESS-ERROR")\n'),
    ("count-listdir-unmapped", R, "unit-listdir-eio", '            names = timed(t, os.listdir, d)\n        except OSError as e:\n            raise Stop(reason_of(e, "NO-CANDIDATE"))\n',
     '            names = timed(t, os.listdir, d)\n        except OSError as e:\n            raise\n'),
    ("count-lstat-unmapped", R, "unit-count-lstat-eio", '            except OSError as e:\n                raise Stop(reason_of(e, "ACCESS-ERROR"))\n',
     '            except OSError as e:\n                raise\n'),
    ("count-unprinted", R, "pass-exact-lines", '            say("COUNT", f, str(counts[f]))\n', ''),
    ("pin-literal", R, "production-pins", '"config/G18_02b/ModelConfiguration.xml": "b84eec93', '"config/G18_02b/ModelConfiguration.xml": "c84eec93'),
    ("expect-count-literal", R, "production-pins", "EXPECT_COUNT = 2 ", "EXPECT_COUNT = 3 "),
    ("stderr-kept", R, "pass", "    os.dup2(null, 2)\n", "    sys.stderr.write('remote noise\\n')\n"),
    ("py-unrecorded", R, "remote-python-recorded", '    say("HDR", "v1", "%d.%d" % tuple(sys.version_info[:2]))\n', '    say("HDR", "v1", "3.6")\n'),
    ("unit-leaf-fstat-unmapped", R, "unit-fstat-leaf-eio",
     '            regular = stat.S_ISREG(timed(t, os.fstat, fd).st_mode)\n        except OSError:\n            raise Stop("ACCESS-ERROR")\n',
     '            regular = stat.S_ISREG(timed(t, os.fstat, fd).st_mode)\n        except OSError:\n            raise\n'),
    ("unit-dir-fstat-unmapped", R, "unit-fstat-dir-eio", '    except OSError:\n        close(fd)\n        raise Stop("ACCESS-ERROR")\n',
     '    except OSError:\n        close(fd)\n        raise\n'),
    ("unit-read-unmapped", R, "unit-read-eio", '        except OSError as e:\n            raise Stop(reason_of(e, "ACCESS-ERROR"))\n        return h.hexdigest()',
     '        except OSError as e:\n            raise\n        return h.hexdigest()'),
    ("unit-close-unmapped", R, "unit-close-eio", '    except OSError:\n        raise Stop("ACCESS-ERROR")\n\n\ndef reason_of',
     '    except OSError:\n        raise\n\n\ndef reason_of'),
    # the validator
    ("val-no-recompute", V, "verdict-lie-only", "    if body[i:] != [want_verdict]:\n        return INVALID\n", "    want_verdict = body[-1]\n"),
    ("val-match-unchecked", V, "match-lie-only", "        if take() != m:\n            return INVALID\n", "        take()\n"),
    ("val-pin-unchecked", V, "mismatch-model", '            m = "absent" if h is None else ("yes" if h == k["PINS"][rel] else "no")\n',
     '            m = "absent" if h is None else "yes"\n'),
    ("val-count-unchecked", V, "count-lie-only", '    elif any(counts[f] != k["EXPECT_COUNT"] for f in k["FLAVOURS"]):\n        v = "FAIL COUNT"\n', ''),
    ("val-count-noncanonical", V, "count-noncanonical", '(0|[1-9][0-9]{{0,5}})', '([0-9]+)'),
    ("val-count-phase-wide", V, "cut-count-not-regular",
     '    "count": ("LINK", "NOT-DIR", "NO-CANDIDATE", "ACCESS-ERROR", "TIMEOUT", "INTERNAL"),\n',
     '    "count": ("LINK", "NOT-DIR", "NOT-REGULAR", "NO-CANDIDATE", "ACCESS-ERROR", "TIMEOUT", "INTERNAL"),\n'),
    ("val-count-phase-closed", V, "cut-count-no-candidate",
     '        if i < len(body) and body[i].startswith("CRD VERDICT FAIL "):\n            return fail_here(PHASE_REASONS["count"])\n', ''),
    ("val-stderr-ok", V, "stderr-with-valid-stdout", '        if rc.strip() != "0" or os.stat(f"{out}/listing.err").st_size != 0:\n', '        if rc.strip() != "0":\n'),
    ("val-rc-ok", V, "ssh-rc-nonzero", '        if rc.strip() != "0" or os.stat(f"{out}/listing.err").st_size != 0:\n', '        if os.stat(f"{out}/listing.err").st_size != 0:\n'),
    ("val-unterminated-ok", V, "damaged-unterminated", '    if not out_bytes.endswith(b"\\n"):\n        return INVALID\n    lines = out_bytes.decode("ascii")[:-1].split("\\n")\n',
     '    lines = out_bytes.decode("ascii").rstrip("\\n").split("\\n")\n'),
    ("val-blank-ok", V, "damaged-blank", '    lines = out_bytes.decode("ascii")[:-1].split("\\n")\n',
     '    lines = [x for x in out_bytes.decode("ascii")[:-1].split("\\n") if x]\n'),
    ("val-truncation-any", V, "forged-pass", '    hdr = re.fullmatch(r"CRD HDR v1 ([1-9][0-9]*)\\.(0|[1-9][0-9]*)", take() or "")\n',
     '    if not body[0].startswith("CRD HDR"):\n        return "transcript=VALID verdict=" + body[-1].split()[2] + " remote-python=3.6"\n'
     '    hdr = re.fullmatch(r"CRD HDR v1 ([1-9][0-9]*)\\.(0|[1-9][0-9]*)", take() or "")\n'),
    ("val-schema-loose", V, "damaged-leak", '    if lines[-1] != "CRD END":\n', '    lines = [x for x in lines if x.startswith("CRD ")]\n    if lines[-1] != "CRD END":\n'),
    ("val-old-python-ok", V, "old-python", "    if not hdr or (int(hdr.group(1)), int(hdr.group(2))) < (3, 6):\n", "    if not hdr:\n"),
    ("val-version-loose", V, "noncanonical-python", 'r"CRD HDR v1 ([1-9][0-9]*)\\.(0|[1-9][0-9]*)"', 'r"CRD HDR v1 (\\d+)\\.(\\d+)"'),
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
     '    for m in want_match:\n        if i < len(body) and body[i].startswith("CRD VERDICT FAIL "):\n            return fail_here(PHASE_REASONS["match"])\n',
     '    for m in want_match:\n'),
    ("val-dupend-ok", V, "damaged-dupend", "    if lines[-1] != \"CRD END\":\n", "    while lines[-2:] == [\"CRD END\", \"CRD END\"]:\n        lines.pop()\n    if lines[-1] != \"CRD END\":\n"),
    ("val-after-match-internal-refused", V, "cut-after-match-internal",
     '    if body[i:] == ["CRD VERDICT FAIL INTERNAL"] and want_verdict != "CRD VERDICT FAIL INTERNAL":\n        return f"transcript=VALID verdict=FAIL remote-python={py}"\n', ''),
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
    ("wall-unparsed-ok", C, "wall-not-integer", '  [[ $CRD_CONNECT_WALL =~ ^[1-9][0-9]{0,2}$ ]] && [ "$CRD_CONNECT_WALL" -le 180 ] || refuse USAGE\n', ''),
    ("wall-cap-gone", C, "wall-too-long", ' && [ "$CRD_CONNECT_WALL" -le 180 ] || refuse USAGE', ' || refuse USAGE'),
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
     '  J="transcript=VALID verdict=$(grep "^CRD VERDICT" "$OUT/listing.out" | cut -d" " -f3) remote-python=3.6"\n'),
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
    ("invalid-sums-include-listing", C, "damaged-leak",
     "remote-command.txt validator.py ssh-rc.txt connect.log INVALID-DO-NOT-READ > SHA256SUMS)",
     "remote-command.txt validator.py quarantine-do-not-read/listing.out ssh-rc.txt connect.log INVALID-DO-NOT-READ > SHA256SUMS)"),
    ("out-public", C, "out-private", "umask 077\n", "umask 022\n"),
    ("ssh-option-dropped", C, "ssh-once-exact-argv", " -o ForwardAgent=no", ""),
    ("host-key-unchecked", C, "ssh-once-exact-argv", " -o StrictHostKeyChecking=yes", ""),
    ("runas-changed", C, "production-runas", "RUNAS='exec timeout -k 10 120 env -i ", "RUNAS='exec timeout 120 env -i "),
    ("exit-zero-on-fail", C, "mismatch-model", '  case "$J" in *"verdict=PASS") exit 0 ;; esac\nfi\nexit 1\n',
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
    """Run the harness on the copy in d with TMPDIR set to a parent directory the runner allocated inside d (round 3,
    findings 10 and 12): the harness's own temporary tree lands there, the monitor watches that filesystem, and
    leftovers are judged only inside it. Returns (r, inventory or None, failing cases, entries left in the parent, the
    parent removed)."""
    parent = Path(tempfile.mkdtemp(prefix="crd-run.", dir=d))
    try:
        r = subprocess.run([sys.executable, "-I", str(d / "harness-crd.py")], capture_output=True, text=True,
                           env={"PATH": "/usr/bin:/bin", "HOME": str(Path.home()), "CRD_PKG": str(d),
                                "CRD_STEP0": str(STEP0), "CRD_TIDRUN": str(TIDRUN), "TMPDIR": str(parent)},
                           timeout=3600)
    finally:
        entries = sorted(str(q) for q in parent.iterdir()) if parent.is_dir() else ["<parent missing>"]
        removed = remove_own(parent)
    r, names, failed = parse(r)
    return r, names, failed, entries, removed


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


def remove_own(parent: Path) -> bool:
    """Remove a directory the runner allocated itself: directory modes restored top-down (never through a link, file
    modes untouched), then rmtree. True if it is gone."""
    def own_rwx(q):
        try:
            if not os.path.islink(q) and os.path.isdir(q):
                os.chmod(q, 0o700, **({"follow_symlinks": False} if os.chmod in os.supports_follow_symlinks else {}))
        except OSError:
            pass
    if os.path.lexists(parent) and not os.path.islink(parent):
        own_rwx(parent)
        for dirpath, dirnames, _ in os.walk(parent):
            for name in dirnames:
                own_rwx(os.path.join(dirpath, name))
        shutil.rmtree(parent, ignore_errors=True)
    return not os.path.lexists(parent)


# An infrastructure error is never a verdict (the director, 2026-12-04; rounds 2 and 3 of read crd-v11). A mutant is
# INVALID, and the campaign stops, on:
# - "No space left on device" or "Disk quota exceeded" anywhere in the harness's output (round 3: no bare token);
# - an exception line in the harness's own stderr carrying an infrastructure errno (INFRA_ERRNO_NAMES) or a negative
#   one, qualified names included (the cases' injected EIO faults stay inside their transcripts);
# - an unreconciled tally, a harness killed by a signal, or the runner's own timeout;
# - free bytes below FLOOR or free inodes below INODE_FLOOR at any 0.5 s sample of the runner's directory's and the
#   worktree's filesystems (a fill that comes and goes between two samples, and a hidden user quota, are stated limits);
# - a cleanup record that is not exactly one terminal CLEANUP line, a leftover other than the one expected, or a
#   runner directory that could not be removed (round 3, finding 11);
# - an OSError while preparing or running the mutant.
DISK_FULL = re.compile(r"No space left on device|Disk quota exceeded")
# Only an INFRASTRUCTURE errno makes an errno line INVALID (the director's ruling (a), 2026-12-04): resolved by symbolic
# name from this platform's errno module (an unknown name fails loudly), plus any negative errno. Any other errno line
# (ENOENT, EACCES, ...) counts nowhere: neither INVALID nor evidence of a kill.
INFRA_ERRNO_NAMES = ("EIO", "ENOMEM", "ENFILE", "EMFILE", "EFBIG", "ENOSPC", "EROFS", "ENOBUFS", "EDQUOT", "EAGAIN")
INFRA_ERRNOS = frozenset(getattr(errno, n) for n in INFRA_ERRNO_NAMES)
ERRNO_LINE = re.compile(r"^[\w.]+: \[Errno (-?\d+)\]", re.M)


def infra_errno(text: str) -> bool:
    """True if any errno-bearing exception line in text carries an infrastructure errno or a negative one."""
    return any(int(n) < 0 or int(n) in INFRA_ERRNOS for n in ERRNO_LINE.findall(text))


FLOOR = 2 * 1024 ** 3               # bytes; the least free space a run may see
INODE_FLOOR = 100_000               # free inodes (statvfs f_favail); the least a run may see (round 3, finding 5)
START_GATE = 30 * 1024 ** 3         # bytes; the campaign refuses to start below this
POLL = 0.5
# The one mutant whose harness cannot clean up after itself: it breaks restore_modes(), which the harness's own cleanup
# runs. For it alone exactly one leftover, inside the runner's own directory and named by the harness's terminal
# LEFTOVER record, is expected (the director, 2026-12-04, rounds 2 and 3). Any other leftover is INVALID.
EXPECTED_LEFTOVER = "restore-modes-gone"
CLEANUP_LINE = re.compile(r"^CLEANUP: (removed|LEFTOVER (\S+))$")


def free_now(paths) -> tuple:
    """(least free bytes, least free inodes) over the filesystems of paths; (0, 0) if any is unmeasurable."""
    try:
        st = [os.statvfs(p) for p in paths]
        return min(s.f_bavail * s.f_frsize for s in st), min(s.f_favail for s in st)
    except OSError:
        return 0, 0


def watched(fn, *a, paths=(str(HERE),), poll=POLL):
    """(fn(*a), (least free bytes, least free inodes) seen on paths, sampled before, every `poll` s during, and after)."""
    low, stop = [free_now(paths)], threading.Event()

    def loop():
        while not stop.wait(poll):
            low.append(free_now(paths))
    th = threading.Thread(target=loop, daemon=True)
    th.start()
    try:
        out = fn(*a)
    finally:
        stop.set()
        th.join()
    low.append(free_now(paths))
    return out, (min(b for b, _ in low), min(i for _, i in low))


def cleanup_ok(name: str, r, entries, removed) -> bool:
    """Exactly one CLEANUP line, and it is the last line; then either 'removed' with nothing left in the runner's
    directory, or, for EXPECTED_LEFTOVER only, exactly one LEFTOVER record naming the one entry left there. The runner's
    directory must be gone."""
    lines = r.stdout.splitlines()
    recs = [ln for ln in lines if ln.startswith("CLEANUP:")]
    m = CLEANUP_LINE.match(lines[-1]) if lines else None
    if not removed or len(recs) != 1 or m is None:
        return False
    if name == EXPECTED_LEFTOVER:
        return m.group(1) != "removed" and len(entries) == 1 and os.path.realpath(m.group(2)) == os.path.realpath(entries[0])
    return m.group(1) == "removed" and entries == []


def classify(r, inv, failed, baseline, target, low=None) -> str:
    """KILLED, SURVIVED or INVALID for one mutant's harness run (inv is None when the tally did not reconcile; low is
    (least free bytes, least free inodes))."""
    if DISK_FULL.search(r.stdout) or DISK_FULL.search(r.stderr) or infra_errno(r.stderr) or inv is None \
            or r.returncode < 0 or (low is not None and (low[0] < FLOOR or low[1] < INODE_FLOOR)):
        return "INVALID"
    return "KILLED" if r.returncode != 0 and inv == baseline and target in failed else "SURVIVED"


def campaign(mutants, td: Path, baseline, harness_fn=None, package_fn=None, out=print, watch=watched) -> int:
    """Run each mutant; stop at the first INVALID, its cleanup resolved before its verdict. Exit code: 0 every mutant
    killed, 1 a survivor or anchor error, 3 stopped INVALID (nothing after it is run or credited)."""
    harness_fn, package_fn = harness_fn or harness, package_fn or package
    surv = err = 0
    for name, f, target, old, new in mutants:
        if src[f].count(old) != 1:
            out(f"MUTANT {name}: ERROR (anchor count {src[f].count(old)} in {f})"); err += 1; continue
        d = td / name
        low = None
        try:
            package_fn(d, f, old, new)
            (r, inv, failed, entries, removed), low = watch(harness_fn, d, paths=(str(td), str(HERE)))
            verdict = "INVALID" if not cleanup_ok(name, r, entries, removed) else \
                classify(r, inv, failed, baseline, target, low)
        except (OSError, subprocess.TimeoutExpired) as e:
            r, inv, failed = subprocess.CompletedProcess([], -1, "", f"{type(e).__name__}: {e}"), None, []
            verdict = "INVALID"
        if verdict == "INVALID":
            out(f"MUTANT {name}: INVALID (an infrastructure error, an incomplete run or a cleanup failure; rc "
                f"{r.returncode}; least free {low}; tail {(r.stderr or r.stdout)[-200:]!r})")
            out(f"CAMPAIGN STOPPED at {name}: INVALID; nothing after it is run or credited")
            return 3
        if verdict == "KILLED":
            out(f"MUTANT {name}: KILLED by {target} ({len(failed) - 1} other failing cases)")
        else:
            out(f"MUTANT {name}: SURVIVED (target {target}; rc {r.returncode}; inventory "
                f"{'= baseline' if inv == baseline else 'DIFFERS'}; failing: {failed}; tail {r.stderr[-200:]!r})"); surv += 1
        shutil.rmtree(d, ignore_errors=True)
    out(f"MUTANTS {len(mutants)}; not killed by their target: {surv}; anchor errors: {err}")
    out(f"HARNESS CLEANUP: every harness run removed its temporary tree, except the one expected leftover "
        f"({EXPECTED_LEFTOVER}), which the runner removed with its own directory")
    return 1 if surv or err else 0


def main() -> int:
    for var, g in (("BOUND", R), ("VBOUND", V)):
        want = hashlib.sha256((HERE / g).read_bytes()).hexdigest()
        if not re.search(rf"^{var}={want} ", src[C], re.M):
            print(f"PRODUCTION {var}: does not bind {g} ({want}); refusing to run")
            return 2
    with tempfile.TemporaryDirectory() as td:
        free_b, free_i = free_now((td, str(HERE)))
        if free_b < START_GATE or free_i < INODE_FLOOR:
            print(f"START GATE: {free_b} bytes and {free_i} inodes free, below {START_GATE} / {INODE_FLOOR}; refusing")
            return 2
        try:
            package(Path(td) / "baseline")
            (r, baseline, failed, entries, removed), low = watched(harness, Path(td) / "baseline", paths=(td, str(HERE)))
        except (OSError, subprocess.TimeoutExpired) as e:
            print(f"BASELINE: INVALID ({type(e).__name__}: {e})")
            return 2
        if r.returncode != 0 or not baseline or failed or not cleanup_ok("baseline", r, entries, removed) \
                or classify(r, baseline, failed, baseline, "", low) == "INVALID":
            print(f"BASELINE: FAILED (rc {r.returncode}; failing {failed}; least free {low}; entries {entries}); "
                  f"{r.stdout[-300:]!r}")
            return 2
        print(f"BASELINE: {len(baseline)} cases, all PASS; cleaned up; least free {low[0]} bytes and {low[1]} inodes "
              f"(f_favail)")
        return campaign(MUTANTS, Path(td), baseline)


if __name__ == "__main__":
    sys.exit(main())
