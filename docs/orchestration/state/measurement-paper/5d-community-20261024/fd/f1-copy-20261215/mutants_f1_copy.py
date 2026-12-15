#!/usr/bin/env python3
"""Mutants of the F1 CFS copy package: one per refusal and fail-closed gate of f1_copy.py, of connect_f1_copy.sh's gates
and of make_f1_copy.py --check, plus the fence's static rules (no listing outside DEST, O_NOATIME on every source open,
the exact remote command). LR's mutants_gen5d_refs.py (../../../v2-20261130/gen5d-refs-cfs-20261215/, PR #2211) with
the F1 names; PASS1_MTIME is gone with the mtime pin; SRC_LISTED, OPEN_DIR_NOFOLLOW and (read 1) SRC_LISTED_F1B3,
PAR_ONCE, STILL_SRC*, PREHASH_*, PREP_OPATH and READ_WRONG_DIR are new; PIN became PREHASH_PIN; read 2 added
WALK_REALPATH and re-pointed PAR_ONCE, PASS1_SIZE, READ_WRONG_DIR and STILL_SRC_LEAF's tests. The scoring is binding 3's (named-target), as mutants_2k.py's, whose runner this is.

Each run makes ONE `git clone --shared` of this checkout's HEAD into a temporary directory, sparse to the paths the
tests read (the source tree is never written; the records and the protected-path union are read with `git show HEAD:`
and `git grep HEAD`, which a sparse clone answers). Each mutant is applied to the clone's copy of its file, the named
test's CLASS runs there through a unittest result class that records every test's outcome, and the file is restored.
A mutant counts as killed only if:
- its anchor occurs exactly once in its target file (and the mutated .py file compiles);
- its NAMED test reports FAIL (an assertion), not merely some test;
- no test reports ERROR and no line starts with a broken-class name.
The BASELINE (the unmutated clone) must pass every test first, with no skip (the launcher tests skip off the fleet).
Results are keyed by test method name, so the runner refuses a test file that repeats one (rc 2).

    mutants_f1_copy.py [--names A,B] OUT.json        (a fleet host; under an ops slot)
exit 0 only if every baseline passes and every selected mutant is killed.
"""
import hashlib
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
K = "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/f1-copy-20261215"
SPARSE = [f"{K}/", "docs/orchestration/fleet-power/", "docs/orchestration/fleet-hosts.txt"]
BROKEN = re.compile(r"^(NameError|UnboundLocalError|ImportError|ModuleNotFoundError|SyntaxError|IndentationError)\b",
                    re.M)
TARGETS = {"copy": ("f1_copy.py", "test_f1_copy.py"),
           "connect": ("connect_f1_copy.sh", "test_f1_copy.py"),
           "make": ("make_f1_copy.py", "test_f1_copy.py")}
ALLOWED_SKIPS = set()
WRAPPER = r"""
import json, sys, unittest
sys.path.insert(0, ".")
t = __import__(sys.argv[1])
res = {}
class R(unittest.TextTestResult):
    def addSuccess(self, x): super().addSuccess(x); res[x._testMethodName] = "ok"
    def addFailure(self, x, e): super().addFailure(x, e); res[x._testMethodName] = "FAIL"
    def addError(self, x, e): super().addError(x, e); res[getattr(x, "_testMethodName", str(x))] = "ERROR"
    def addSkip(self, x, r): super().addSkip(x, r); res[x._testMethodName] = "SKIP"
    def addSubTest(self, x, sub, e):
        super().addSubTest(x, sub, e)
        if e is not None:
            res[x._testMethodName] = "FAIL" if issubclass(e[0], x.failureException) else "ERROR"
L = unittest.defaultTestLoader
suite = L.loadTestsFromName(sys.argv[2], t) if sys.argv[2] else L.loadTestsFromModule(t)
r = unittest.TextTestRunner(resultclass=R, verbosity=0).run(suite)
json.dump(res, open(sys.argv[3], "w"))
sys.exit(0 if r.wasSuccessful() else 1)
"""

# (target, name, old, new, named test). Each `old` occurs exactly once in the target file.
M = [
    # --- copy, pass 1: every source is the pinned regular file, by size, one link and its own realpath
    ("copy", "PASS1_SIZE", "or s.st_nlink != 1 or s.st_size != size:", "or s.st_nlink != 1:", "test_pass1_size"),
    # --- copy: the 3 source directories, each opened through its parent's O_PATH descriptor, never listed
    ("copy", "SRC_LISTED", "    RFD[0] = walk(SRC_ROOT)\n", "    RFD[0] = walk(SRC_ROOT); os.listdir(SRC_ROOT)\n",
     "test_the_source_root_and_f1b3_are_never_listed"),
    ("copy", "SRC_LISTED_F1B3", "            PAR[par] = descend(RFD[0], par)\n",
     "            PAR[par] = descend(RFD[0], par); os.listdir(SRC_ROOT + '/' + par)\n",
     "test_the_source_root_and_f1b3_are_never_listed"),
    # --- read 1: one source tree as opened, still named at the end; the protected sibling never touched
    ("copy", "DESCEND_NOFOLLOW", "nxt = os.open(c, OPATH | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)",
     "nxt = os.open(c, OPATH | os.O_DIRECTORY, dir_fd=fd)", "test_pass1_a_linked_f1b3"),
    ("copy", "PAR_ONCE", "        if par not in PAR:\n", "        if par:\n",       # read 2: f1b3 re-descended for gst
     "test_a_source_tree_swapped_between_directory_opens_refuses"),
    ("copy", "STILL_SRC", "    still_src()\n", "", "test_a_source_parent_rebuilt_during_the_copy"),
    ("copy", "STILL_SRC_PARENT", "if (a.st_ino, a.st_dev) != (b.st_ino, b.st_dev):", "if False:",
     "test_a_source_parent_rebuilt_during_the_copy"),
    ("copy", "STILL_SRC_LEAF", "if (s.st_ino, s.st_dev) != (o.st_ino, o.st_dev):", "if False:",
     "test_a_source_directory_replaced_during_the_verify"),
    ("copy", "PREP_OPATH", "            PAR[par] = descend(RFD[0], par)\n",
     "            PAR[par] = descend(RFD[0], par); os.close(descend(RFD[0], par + '/pr' + 'ep'))\n",
     "test_the_trace_stays_in_scope"),
    ("copy", "READ_WRONG_DIR", "os.O_NONBLOCK, dir_fd=SFD[sub])",
     "os.O_NONBLOCK, dir_fd=SFD[SUBDIRS[(SUBDIRS.index(sub) + 1) % 3]])", "test_the_trace_stays_in_scope"),
    # --- read 1: every source against its pin before DEST exists
    ("copy", "PREHASH_PIN", "if got_n != size or got != pin:", "if False:", "test_a_wrong_pin_takes_no_final"),
    ("copy", "PREHASH_PIN_SWAP", "if got_n != size or got != pin:", "if False:",        # director 12-15: the STOP
     "test_a_retained_parent_swap_with_other_bytes_writes_nothing"),                      # for read 2's BLOCKER (2)
    ("copy", "PREHASH_ABSENT", '    if mode == "copy":\n        for sub, n, size, pin in FILES:   # pass 2',
     '    if False:\n        for sub, n, size, pin in FILES:   # pass 2',
     "test_a_source_with_the_pinned_size_but_other_bytes_writes_nothing"),
    ("copy", "OPEN_DIR_NOFOLLOW", "fd = os.open(leaf, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=pfd)",
     "fd = os.open(leaf, os.O_RDONLY | os.O_DIRECTORY, dir_fd=pfd)", "test_pass1_a_linked_source_subdir"),
    ("copy", "PASS1_NLINK", "or s.st_nlink != 1 or s.st_size", "or s.st_size", "test_pass1_link_missing_and_hardlink"),
    ("copy", "WALK_REALPATH", "    parts = path.strip(\"/\").split(\"/\")\n",
     "    parts = path.strip(\"/\").split(\"/\"); os.path.realpath(path)\n", "test_the_trace_stays_in_scope"),
    ("copy", "WALK_NOFOLLOW", "nfd = os.open(c, OPATH | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)",
     "nfd = os.open(c, OPATH | os.O_DIRECTORY, dir_fd=fd)", "test_a_dest_parent_component_swapped_to_a_link_refuses"),
    # --- copy: a fresh DEST only, one instance
    ("copy", "DEST_RESUMABLE",
     '        if there:\n            end(9, "%s exists: copy needs a fresh DEST (there is no resume; a human '
     'looks)" % DEST)\n        os.mkdir(LEAF, 0o750, dir_fd=PFD[0])',
     "        if not there:\n            os.mkdir(LEAF, 0o750, dir_fd=PFD[0])",
     "test_copy_refuses_an_existing_dest"),
    ("copy", "NO_LOCK", "        fcntl.lockf(lk, fcntl.LOCK_EX | fcntl.LOCK_NB)\n", "        pass\n",
     "test_another_instance_holds_the_lock"),
    # --- copy_one: the source unchanged at the open, during and after the read; never past the pin; pin == CFS
    ("copy", "FRESH_FINAL_OK", "    for q in (n, shaf):\n        try:", "    for q in ():\n        try:",
     "test_a_final_present_before_its_copy"),
    ("copy", "PARTIAL_NOT_EXCL", "out = os.open(part, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW",
     "out = os.open(part, os.O_WRONLY | os.O_CREAT | os.O_NOFOLLOW", "test_a_partial_name_taken_before_the_open"),
    ("copy", "OPEN_KEY", "if key(os.fstat(fd)) != key(before[n]):", "if False:", "test_a_source_changed_before_the_open"),
    ("copy", "GROW", "if got + len(b) > size:", "if False:", "test_a_source_grown_during_the_read"),
    ("copy", "READ_KEY", "    if key(after) != key(before[n]):\n", "    if False:\n", "test_a_source_touched_during_the_read"),
    ("copy", "CFS_REREAD", "if dst_sha != src_sha or dst_n != size or dkey[:2] != pkey:", "if False:",
     "test_a_corrupted_partial_fails_the_verify"),
    ("copy", "PARTIAL_ID", "if (q.st_ino, q.st_dev) != pkey or not stat.S_ISREG(q.st_mode):", "if False:",
     "test_a_replaced_partial_takes_no_final"),
    ("copy", "RENAME", "os.link(part, n, src_dir_fd=DFD[0], dst_dir_fd=DFD[0], follow_symlinks=False)",
     "os.rename(part, n, src_dir_fd=DFD[0], dst_dir_fd=DFD[0])", "test_a_final_that_appears_before_the_link"),
    ("copy", "POSTLINK", "ok = got == pin and got_n == size and gkey[:2] == pkey", "ok = True",
     "test_a_partial_edited_in_place_after_its_hash"),
    ("copy", "POSTLINK_ID", "ok = got == pin and got_n == size and gkey[:2] == pkey", "ok = got == pin and got_n == size",
     "test_a_final_replaced_after_its_link"),
    ("copy", "NO_SUMS", "        write_small(SUMSNAME, sums_text())\n", "", "test_copy_then_verify"),
    ("copy", "END_KEY", '        if key(s) != key(before[n]):\n            end(1, "%s changed after the',
     '        if False:\n            end(1, "%s changed after the', "test_a_source_changed_during_the_closing_check"),
    ("copy", "USAGE", 'if sys.argv[1:] not in (["copy"], ["verify"]):', "if not sys.argv[1:]:", "test_usage"),
    # --- verify: exactly the 20 names; each final == its record == the pin; the source key; the sums file
    ("copy", "V_LISTDIR", "    if got != want:\n", "    if False:\n", "test_an_extra_name"),
    ("copy", "V_NLINK", "if not stat.S_ISREG(s.st_mode) or s.st_nlink != 1 or s.st_uid != UID:",
     "if not stat.S_ISREG(s.st_mode) or s.st_uid != UID:", "test_a_final_with_two_links"),
    ("copy", "V_HARDLINK_READ", "if not stat.S_ISREG(s.st_mode) or s.st_nlink != 1 or s.st_uid != UID:",
     "if not stat.S_ISREG(s.st_mode) or s.st_uid != UID:", "test_a_hard_linked_sums_file_is_refused_unread"),
    ("copy", "V_LOCK_CREATED", "lk = os.open(LOCKNAME, os.O_RDWR | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=DFD[0])",
     "lk = os.open(LOCKNAME, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW | os.O_NONBLOCK, 0o640, dir_fd=DFD[0])",
     "test_a_missing_lock_is_not_recreated"),
    ("copy", "V_REVERIFY", '        end(1, "%s changed while it was verified (a human looks)" % DEST)', "        pass",
     "test_a_final_deleted_during_the_verify"),
    ("copy", "V_RECORD", '    if not ok:\n        end(1, "%s/%s is empty or malformed',
     '    if False:\n        end(1, "%s/%s is empty or malformed', "test_a_record_with_a_third_line"),
    ("copy", "V_PIN", "if want != pin:", "if False:", "test_a_final_and_record_that_agree_off_the_pin"),
    ("copy", "V_KEY", "if rec_key != key(before[n]):", "if False:", "test_a_source_changed_since_the_copy"),
    ("copy", "V_HASH", "if got != want or got_n != size:", "if False:", "test_a_changed_final"),
    ("copy", "V_SUMS", '!= sums_text():\n        end(1, "%s/%s', '!= sums_text() and False:\n        end(1, "%s/%s',
     "test_a_changed_sums_file"),
    # --- the fence's static rules
    ("copy", "NO_NOATIME", "os.O_RDONLY | NOATIME | os.O_NOFOLLOW", "os.O_RDONLY | os.O_NOFOLLOW",
     "test_every_filesystem_call_goes_through_a_checked_descriptor"),
    ("copy", "LIST_PARENT", "    d = os.fstat(PFD[0])   # recorded",
     "    d = os.fstat(PFD[0]); os.listdir(DEST_PARENT)   # recorded",
     "test_every_filesystem_call_goes_through_a_checked_descriptor"),
    ("copy", "PATH_OPEN", "    h = hashlib.sha256(); n = 0\n    fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=DFD[0])",
     "    h = hashlib.sha256(); n = 0\n    fd = os.open(DEST + '/' + name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)",
     "test_every_filesystem_call_goes_through_a_checked_descriptor"),
    ("connect", "RCMD_NO_NICE", "LC_ALL=C nice -n 19 /global", "LC_ALL=C /global",
     "test_the_launcher_makes_one_connect_with_the_exact_command"),
    ("connect", "OTHER_HOST", "HOST_L=saul.nersc.gov\n", "HOST_L=dtn01.nersc.gov\n",
     "test_the_launcher_makes_one_connect_with_the_exact_command"),
    # --- connect: usage, GO sha, token family, snapshot pin (before the power gate)
    ("connect", "USAGE_LOOSE", '[ "$#" -eq 3 ] || { [ "$#" -eq 4 ] && [ "$4" = --check-only ]; } ||', '[ "$#" -ge 3 ] ||',
     "test_launcher_usage"),
    ("connect", "GO_SHA", '[ "${l%% *}" = "$GOSHA" ] ||', "true ||", "test_a_launcher_that_is_not_the_gos_refuses"),
    ("connect", "TOKEN_FAMILY", "[[ $t =~ ^F1CFS${FAM}-[0-9]{8}", "[[ $t =~ ^F1CFS[A-Z]+-[0-9]{8}",
     "test_go_sha_and_token"),
    ("connect", "TOKEN_PREFIX", '[[ "$TOKEN" =~ ^ACK-COV2D-[A-Z0-9-]+$ ]] ||', "true ||", "test_go_sha_and_token"),
    ("connect", "SNAP_PIN", '[ "${s%% *}" = "$SCRIPT_SHA" ] ||', "true ||", "test_a_changed_script_refuses"),
    # --- connect: power (the Linux arm: the runner is a fleet host), window rev 13, cert, .tape
    ("connect", "POWER_ALLOWLIST", '[ "$pp_n" -eq 1 ] ||', "true ||", "test_power_refused"),
    ("connect", "WINDOW_ONE_BLOCK", "END { if (n != 1) exit 1; print b }", "END { if (n < 1) exit 1; print b }",
     "test_window_refusals"),
    ("connect", "WINDOW_LAUNCH_BY", '[ "$LBE" -gt "$now" ] ||', "true ||", "test_window_refusals"),
    ("connect", "WINDOW_NOT_A_TIME",
     'LBE=$(pf_epoch "${lb%Z}" 2>/dev/null) && [[ $LBE =~ ^[0-9]+$ ]] || { echo "REFUSED: the window\'s launch_by_utc $lb is not a real UTC time"; exit 3; }\n'
     'back=$(date -u -d "@$LBE" +%Y-%m-%dT%H:%M:%SZ 2>/dev/null || date -u -r "$LBE" +%Y-%m-%dT%H:%M:%SZ 2>/dev/null) || back=\n'
     '[ "$back" = "$lb" ] || { echo "REFUSED: the window\'s launch_by_utc $lb is not a real UTC time"; exit 3; }\n',
     'LBE=$(pf_epoch "${lb%Z}" 2>/dev/null) || LBE=4102444800\n', "test_window_refusals"),   # a valid past date still parses
    ("connect", "WINDOW_LOCK_SYMLINK", '[ -f "$LOCK" ] && [ ! -L "$LOCK" ] ||', '[ -f "$LOCK" ] ||', "test_window_refusals"),
    ("connect", "WINDOW_STEP_RECHECK", '[ "$nw" -lt "$LBE" ]; }; then', '[ "$nw" -lt 9999999999 ]; }; then',
     "test_the_window_closing_before_the_connect_stops_it"),
    ("connect", "WINDOW_FAMILIES", '[ "$fams" = - ] ||', "true ||", "test_window_refusals"),
    ("connect", "CERT_GATE", '[ "$left" -ge $(( WALL + 900 )) ] ||', '[ "$left" -ge 0 ] ||', "test_cert_refusals"),
    ("connect", "CERT_RC", 'out=$(TZ=UTC ssh-keygen -L -f "$CERT" 2>/dev/null) || { echo -1; return; }',
     'out=$(TZ=UTC ssh-keygen -L -f "$CERT" 2>/dev/null)', "test_cert_refusals"),
    ("connect", "CERT_ONCE", ' && "${out#*Valid:*Valid:}" == "$out" ]]', " ]]", "test_cert_refusals"),
    ("connect", "STEP_RECHECK", '[ "$lft" -ge $(( wall + 300 )) ]; }; then', '[ "$lft" -ge 0 ]; }; then',
     "test_the_step_rechecks_the_cert_before_its_connect"),
    ("connect", "TAPE", '[ "$rc" -eq 1 ] || { echo "REFUSED: blinding', 'true || { echo "REFUSED: blinding',
     "test_tape_in_the_script_refuses"),
    ("connect", "TAPE_OLD_BOUNDS", "TAPE_RE='(^|[^A-Za-z0-9_.-])[.]tape([^A-Za-z0-9_.-]|$)'",
     "TAPE_RE='(^|[/\"[:space:]=])[.]tape([/\"[:space:]]|$)'", "test_tape_in_the_script_refuses"),
    ("connect", "SNAPROOT_UNSAFE", 'bad=$(safe_dir "$SNAPROOT") ||', "bad=$(true) ||",
     "test_snaproot_must_be_a_private_plain_directory"),
    ("connect", "BATTERY_IGNORED", '[ -z "$pp_b" ] || { echo "REFUSED: power: battery', 'true || { echo "REFUSED: power: battery',
     "test_a_battery_refuses_on_linux"),
    ("connect", "SECOND_CONNECT", 'step "$X" "$HOST_L" "$RCMD" "$SNAP" "$WALL"; rc=$?',
     '"$SSH" -F /dev/null -T "$HOST_L" true < /dev/null > /dev/null 2>&1\nstep "$X" "$HOST_L" "$RCMD" "$SNAP" "$WALL"; rc=$?',
     "test_copy_sends_the_snapshot_and_the_exact_command"),
    # --- connect: --check-only, the connect itself, its exit, the snapshot's removal, umask
    ("connect", "CHECK_ONLY", '[ "$FLAG" = --check-only ] && { echo "check-only: no connect made"; exit 0; }\n', "",
     "test_check_only"),
    ("connect", "STDIN_NULL", '< "$script" > "$OUT/copy.jsonl"', '< /dev/null > "$OUT/copy.jsonl"',
     "test_copy_sends_the_snapshot_and_the_exact_command"),
    ("connect", "SSH_RC", '  return "$rc"\n}', "  return 0\n}", "test_ssh_rc_is_the_exit"),
    ("connect", "SNAP_KEPT", "trap '[ -n \"$SNAPDIR\" ] && { rm -f -- \"$SNAPDIR/s.py\"; rmdir -- \"$SNAPDIR\"; }' EXIT",
     "trap '' EXIT", "test_copy_sends_the_snapshot_and_the_exact_command"),
    ("connect", "NO_UMASK", "\numask 077\n", "\n", "test_copy_sends_the_snapshot_and_the_exact_command"),
    # --- make --check
    ("make", "G_CRLF", "    if crlf:\n", "    if False:\n", "test_check_refuses_drift_crlf_and_mode"),
    ("make", "G_MODE", " and CONNECT.stat().st_mode & 0o111 == 0o111", "", "test_check_refuses_drift_crlf_and_mode"),
    # --- read 2 (2026-12-15): each fix and the case read 2 named
    ("copy", "WITHDRAW", "            os.unlink(n, dir_fd=DFD[0])\n            end(1, \"%s changed after its link: withdrawn",
     "            end(1, \"%s changed after its link: withdrawn", "test_a_verified_final_edited_after_its_link_is_withdrawn"),
    ("copy", "STILL_DEST", "    still_dest()\n", "", "test_dest_renamed_away_during_the_copy"),
    ("copy", "STILL_DEST_V", "    still_dest()\n", "", "test_dest_renamed_away_during_the_verify"),
    ("copy", "STILL_DEST_ID", "if (t.st_ino, t.st_dev) != (d.st_ino, d.st_dev):", "if False:",
     "test_dest_replaced_during_the_copy"),
    ("copy", "COPY_NO_CLOSING", "        write_small(SUMSNAME, sums_text())\n",
     "        write_small(SUMSNAME, sums_text()); os.close(lk); end(0, 'skipped')\n", "test_copy_runs_the_closing_check"),
    ("copy", "SECOND_LIST", "    if sorted(os.listdir(DFD[0])) != want or key(", "    if key(",
     "test_copy_runs_the_closing_check"),
    ("copy", "CLOSE_SUMS_KEY", "key(os.lstat(SUMSNAME, dir_fd=DFD[0])) != ks or ", "",
     "test_the_sums_file_replaced_after_its_read"),
    ("copy", "RECORD_KEY_FROM_NAME", "    return kf, kr ", "    return kf, key(os.lstat(n + '.sha256', dir_fd=DFD[0])) ",
     "test_a_record_replaced_while_its_final_is_hashed"),
    ("connect", "BLANK_RECEIPT_TIME", 'st=$(date -u +%FT%TZ) && [ -n "$st" ] || { echo "REFUSED: date"; exit 3; }',
     'st=$(date -u +%FT%TZ)', "test_a_blank_receipt_time_refuses_before_the_connect"),
    ("connect", "GREP_RC", '[ "$rc" -eq 1 ] || { echo "REFUSED: blinding', '[ "$rc" -ne 0 ] || { echo "REFUSED: blinding',
     "test_a_snapshot_that_cannot_be_scanned_refuses"),
    ("connect", "CERT_TRAILING", "[0-9]{2}:[0-9]{2}:[0-9]{2})'$'\\n'\n", "[0-9]{2}:[0-9]{2}:[0-9]{2})'\n",
     "test_cert_refusals"),
    ("make", "G_NO_FILL", "    new = filled(old, script_sha)\n", "    new = old\n", "test_check_refuses_drift_crlf_and_mode"),
]
# Not mutants, by design:
# - equivalent (a second refusal of the same case precedes or follows, with the same exit and the same files):
#   walk()'s lexical path check (the per-component O_NOFOLLOW refuses a link: WALK_NOFOLLOW; read 2 removed the
#   realpath() pre-check, and WALK_REALPATH puts it back for the trace to catch); pass 1's S_ISREG (an lstat through a source directory's descriptor of a symlink
#   is not the pinned size, and copy_one's open has O_NOFOLLOW). (open_dir's O_NOFOLLOW on the leaf was equivalent in
#   #2211; here a linked source subdirectory makes it the only refusal: OPEN_DIR_NOFOLLOW);
#   verify's "DEST does not exist" (open_dir's OSError is also rc 9 with nothing written); the window's 7-line shape
#   (a block that fails it leaves lb empty, which the real-time check refuses; a reordered or extra field is tested);
#   certleft's whole-line regex (a malformed single Valid: line leaves the expiry empty, which pf_epoch refuses: tested);
#   on GNU date, the round-trip of launch_by_utc (date -d already refuses 2099-99-99; the round-trip is for BSD date,
#   so WINDOW_NOT_A_TIME removes both and maps a parse failure to 2100: a valid past date still parses and refuses);
#   still() after each read (run 5 at 9469550b: STILL_RELSTAT and STILL_RELSTAT_COPY survived). Its two halves back
#   each other: on Linux a rename over, or a link to, the inode being read moves that inode's ctime, so the fstat half
#   sees what the name half sees, and the closing check compares every name with the descriptor keys anyway. still()
#   refuses earlier with a sharper message; the closing check is the tested gate (CLOSE_SUMS_KEY, RECORD_KEY_FROM_NAME,
#   COPY_NO_CLOSING, V_REVERIFY);
#   the step's end-receipt guard and the final end-receipt guard (each backs the other: a failed utc.txt append trips
#   both, so test_a_failed_end_receipt_is_not_exit_0 tests the pair, not one alone).
# - backs another gate (read 1): copy_one's own pin check. The pre-copy hash read the same bytes under the same
#   key moments before; a change between the two reads without a key change cannot be made in a test (ctime moves).
#   PREHASH_PIN and PREHASH_ABSENT test the gate that fires first; CFS_REREAD tests the copy against what was read.
# - unreachable in a test: the uid checks, safe_dir's owner check included (one uid on a test host, and root-owned
#   directories are allowed); open_dir's "the one just checked" (a race between mkdir and open); still_dest()'s
#   DEST_PARENT identity (the walk's O_NOFOLLOW refuses a swapped parent first); write_small's link EEXIST (its temp
#   name carries host.pid and the final name is checked fresh); certleft's arithmetic-error path; the six preflight
#   receipt writes (reachable only by a fake mkdir that plants a file in the fresh OUT: read 2 is right that it is
#   reachable in principle; the && chain is one refusal, tested by inspection, not a mutant).
# - not fixed here, a class across every launcher (disclosed in README.md): the GO sha is taken of the launcher's path
#   while bash reads its open file, so a rename of the launcher during a run is not detected.

def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def run(cdir, test, res, only=None):
    if res.exists():
        res.unlink()
    argv = [sys.executable, "-I", "-B", "-c", WRAPPER, test[:-3], only or "", str(res)]
    p = subprocess.run(argv, cwd=cdir, capture_output=True, text=True)
    out = p.stdout + p.stderr
    try:
        r = json.loads(res.read_text())
    except (OSError, ValueError):
        r = {}
    return p.returncode, out, r


def class_of(test_file_text, name):
    cls = None
    for line in test_file_text.splitlines():
        m = re.match(r"class (\w+)\(", line)
        if m:
            cls = m.group(1)
        if re.match(rf"    def {name}\(", line):
            return cls
    return None


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    names = None
    if argv[:1] == ["--names"]:
        names = argv[1].split(",")
        argv = argv[2:]
    if len(argv) != 1:
        print(__doc__.strip().splitlines()[-2], file=sys.stderr)
        return 2
    out = Path(argv[0])
    if out.exists() or out.is_symlink():
        print(f"refusing to overwrite {out}", file=sys.stderr)
        return 2
    top = Path(subprocess.run(["git", "-C", str(HERE), "rev-parse", "--show-toplevel"], capture_output=True, text=True,
                              check=True).stdout.strip())
    head = subprocess.run(["git", "-C", str(top), "rev-parse", "HEAD"], capture_output=True, text=True,
                          check=True).stdout.strip()
    mutants = [m for m in M if names is None or m[1] in names]
    if names is not None and sorted(m[1] for m in mutants) != sorted(names):
        print(f"unknown mutant names: {sorted(set(names) - {m[1] for m in mutants})}", file=sys.stderr)
        return 2
    if len({m[1] for m in M}) != len(M):
        print("duplicate mutant names", file=sys.stderr)
        return 2
    for tf in sorted({t[1] for t in TARGETS.values()}):      # results are keyed by method name: a repeat would merge
        defs = re.findall(r"^    def (test_\w+)\(", (HERE / tf).read_text(), re.M)
        if len(set(defs)) != len(defs):
            print(f"{tf}: repeated test method names {sorted({d for d in defs if defs.count(d) > 1})}", file=sys.stderr)
            return 2
    rec = {"schema": "f1-copy-mutation/1", "head": head, "names": names, "harness_sha256": sha(Path(__file__)),
           "files": {f: sha(HERE / f) for t in TARGETS.values() for f in t}, "baseline": {}, "mutants": []}
    with tempfile.TemporaryDirectory(prefix="f1c-mut-") as td:
        clone = Path(td) / "clone"
        subprocess.run(["git", "clone", "-q", "--shared", "--no-checkout", str(top), str(clone)], check=True)
        subprocess.run(["git", "-C", str(clone), "sparse-checkout", "set", "--no-cone", *SPARSE], check=True)
        subprocess.run(["git", "-C", str(clone), "checkout", "-q", "--detach", head], check=True)
        cdir = clone / K
        RES = Path(td) / "results.json"
        baseline, ok = {}, True
        for test in sorted({t[1] for t in TARGETS.values()}):
            rc, output, res = run(cdir, test, RES)
            baseline[test] = res
            skipped_ok = sorted(k for k, v in res.items() if v == "SKIP" and k in ALLOWED_SKIPS)
            not_ok = sorted(k for k, v in res.items() if v != "ok" and k not in skipped_ok)
            rec["baseline"][test] = {"rc": rc, "tests": len(res), "not_ok": not_ok, "skipped_allowed": skipped_ok,
                                     "tail": output.splitlines()[-3:]}
            print(f"baseline {test}: rc={rc} tests={len(res)} not_ok={not_ok}", flush=True)
            if rc != 0 or not res or not_ok:
                ok = False
        if not ok:
            out.write_text(json.dumps(rec, indent=1) + "\n")
            print("a baseline failed", file=sys.stderr)
            return 3
        killed = 0
        for t, name, old, new, target in mutants:
            src, test = TARGETS[t]
            text = (cdir / src).read_text()
            n = text.count(old)
            cls = class_of((cdir / test).read_text(), target)
            v = why = None
            if n != 1:
                v, why = "INVALID", f"anchor occurs {n} times"
            elif target not in baseline[test] or cls is None:
                v, why = "INVALID", f"no test named {target}"
            mt = text.replace(old, new, 1)
            if v is None and src.endswith(".py"):
                try:
                    compile(mt, src, "exec")
                except SyntaxError as e:
                    v, why = "INVALID", f"does not compile: {e}"
            if v is None:
                (cdir / src).write_text(mt)
                try:
                    rc, output, res = run(cdir, test, RES, only=cls)
                finally:
                    (cdir / src).write_text(text)
                b = BROKEN.search(output)
                fails = sorted(k for k, x in res.items() if x == "FAIL")
                errors = sorted(k for k, x in res.items() if x == "ERROR")
                if rc == 0:
                    v, why = "SURVIVED", "every test passed"
                elif b:
                    v, why = "INVALID", f"the output names {b.group(0)}"
                elif errors:
                    v, why = "INVALID", f"ERROR in {errors[:3]}"
                elif res.get(target) == "FAIL":
                    v, why = "killed", f"{target} FAIL" + (f" (+{len(fails) - 1} more)" if len(fails) > 1 else "")
                else:
                    v, why = "INVALID", f"{target} is {res.get(target)!r}, not FAIL"
            killed += v == "killed"
            rec["mutants"].append({"target": t, "name": name, "test": target, "verdict": v, "why": why})
            print(f"{t}:{name}: {v} ({why})", flush=True)
        st = subprocess.run(["git", "-C", str(clone), "status", "--porcelain"], capture_output=True, text=True).stdout
        rec["clone_clean_after"] = st == ""
    rec["summary"] = {"mutants": len(mutants), "killed": killed}
    out.write_text(json.dumps(rec, indent=1) + "\n")
    print(f"mutants: {killed}/{len(mutants)} killed; clone clean after: {rec['clone_clean_after']}")
    return 0 if killed == len(mutants) and rec["clone_clean_after"] else 1


if __name__ == "__main__":
    sys.exit(main())
