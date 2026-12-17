#!/usr/bin/env python3
"""Mutants of the S3 npz fetch package: one per refusal of s3_fetch.py and s3_unpack.py, per gate of
connect_s3_fetch.sh and make_s3_fetch.py --check, plus the fence's static rules (no write call, every open and listing
through DEST's descriptor, the exact remote command). Ported from ../f1-copy-20261215/mutants_f1_copy.py (its runner
and scoring unchanged; port-vs-f1copy.diff); the copy-mode mutants are gone with copy mode, the fetch and unpack
mutants are new, the connect mutants are the F1 list with the S3NPZ family and fetch.jsonl.

Each run makes ONE `git clone --shared` of this checkout's HEAD into a temporary directory, sparse to the paths the
tests read (the records and the protected-path union are read with `git show HEAD:` and `git grep HEAD`, which a sparse
clone answers). Each mutant is applied to the clone's copy of its file, the named test's CLASS runs there through a
unittest result class that records every test's outcome, and the file is restored.
A mutant counts as killed only if:
- its anchor occurs exactly once in its target file (and the mutated .py file compiles);
- its NAMED test reports FAIL (an assertion), not merely some test;
- no test reports ERROR and no line starts with a broken-class name.
The BASELINE (the unmutated clone) must pass every test first, with no skip (the launcher tests skip off the fleet).
Results are keyed by test method name, so the runner refuses a test file that repeats one (rc 2).

    mutants_s3_fetch.py [--names A,B] OUT.json        (a fleet host; under an ops slot)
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
K = "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/s3-npz-fetch-20261217"
SPARSE = [f"{K}/", "docs/orchestration/fleet-power/", "docs/orchestration/fleet-hosts.txt"]
BROKEN = re.compile(r"^(NameError|UnboundLocalError|ImportError|ModuleNotFoundError|SyntaxError|IndentationError)\b",
                    re.M)
TARGETS = {"fetch": ("s3_fetch.py", "test_s3_fetch.py"),
           "unpack": ("s3_unpack.py", "test_s3_fetch.py"),
           "connect": ("connect_s3_fetch.sh", "test_s3_fetch.py"),
           "make": ("make_s3_fetch.py", "test_s3_fetch.py")}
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
    # --- fetch: DEST reached by a no-follow walk and one no-follow open, ours, exactly the F1 copy's 20 names
    ("fetch", "WALK_NOFOLLOW", "nfd = os.open(c, OPATH | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)",
     "nfd = os.open(c, OPATH | os.O_DIRECTORY, dir_fd=fd)", "test_a_dest_parent_component_is_a_symlink"),
    ("fetch", "WALK_LEXICAL", 'if not path.startswith("/") or path.endswith("/") or any(c in ("", ".", "..") for c in parts):',
     "if False:", "test_a_dotdot_component_in_dest_parent"),
    ("fetch", "DEST_NOFOLLOW", "lfd = os.open(LEAF, OPATH | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=PFD[0])",
     "lfd = os.open(LEAF, OPATH | os.O_DIRECTORY, dir_fd=PFD[0])", "test_dest_is_a_symlink"),
    ("fetch", "DEST_OWNER", "if not stat.S_ISDIR(s.st_mode) or s.st_uid != UID:", "if not stat.S_ISDIR(s.st_mode):",
     "test_a_dest_of_another_owner_is_refused"),
    ("fetch", "LISTING", "    if got != WANT:\n", "    if False:\n", "test_an_extra_or_missing_name"),
    # --- fetch: the sums line, the record, the final on its descriptor, its hash, unchanged across the read
    ("fetch", "SUMS_ONCE", 'if lines.count("%s  %s" % (pin, n)) != 1:', "if False:",
     "test_the_sums_file_without_or_with_a_doubled_line"),
    ("fetch", "RECORD", '    if not ok:\n        end(1, "%s/%s.sha256 is not the record',
     '    if False:\n        end(1, "%s/%s.sha256 is not the record', "test_a_record_off_the_pin"),
    ("fetch", "RECORD_SHAPE", "ok = len(lines) == 2 and lines[0] ==", "ok = len(lines) >= 2 and lines[0] ==",
     "test_a_malformed_record"),
    ("fetch", "RECORD_KEY", "and len(lines[1].split()) == 6 and all(", "and all(", "test_a_malformed_record"),
    ("fetch", "FD_SIZE", "if size is not None and s.st_size != size:", "if False:", "test_a_final_of_another_size"),
    ("fetch", "FD_NLINK", "if not stat.S_ISREG(s.st_mode) or s.st_nlink != 1 or s.st_uid != UID:",
     "if not stat.S_ISREG(s.st_mode) or s.st_uid != UID:", "test_a_final_with_two_links"),
    ("fetch", "FD_ISREG", "if not stat.S_ISREG(s.st_mode) or s.st_nlink != 1 or s.st_uid != UID:",
     "if s.st_nlink != 1 or s.st_uid != UID:", "test_a_fifo_at_the_sums_name"),
    ("fetch", "FD_UID", "if not stat.S_ISREG(s.st_mode) or s.st_nlink != 1 or s.st_uid != UID:",
     "if not stat.S_ISREG(s.st_mode) or s.st_nlink != 1:", "test_a_final_of_another_owner"),
    ("fetch", "SIZE_BOUND", "    if s.st_size > limit:\n", "    if False:\n",
     "test_a_sums_file_past_its_bound_with_valid_lines"),
    ("fetch", "PIN_HASH", "if len(raw) != size or h != pin:", "if False:",
     "test_a_final_with_other_bytes_and_the_pinned_size"),
    ("fetch", "FINAL_NOFOLLOW", "pfd = os.open(name, OPATH | os.O_NOFOLLOW, dir_fd=DFD[0])",
     "pfd = os.open(name, OPATH, dir_fd=DFD[0])", "test_a_final_that_is_a_symlink"),
    ("fetch", "REOPEN_KEY", "            if key(os.fstat(fd)) != k:     # the same inode",
     "            if False:     # the same inode", "test_a_final_grown_between_its_check_and_its_reopen"),
    ("fetch", "STILL", "if key(os.fstat(fd)) != k or key(os.lstat(name, dir_fd=DFD[0])) != k:", "if False:",
     "test_a_final_replaced_while_it_is_read"),
    # --- fetch: the closing check, DEST still the directory opened, no byte out before every check
    ("fetch", "CLOSE_LIST", "    if sorted(os.listdir(DFD[0])) != WANT or key(", "    if key(",
     "test_a_name_added_before_the_close"),
    ("fetch", "STILL_DEST", "    still_dest()\n", "", "test_dest_renamed_away_before_the_close"),
    ("fetch", "STILL_DEST_ID", "if (t.st_ino, t.st_dev) != (d.st_ino, d.st_dev):", "if False:",
     "test_dest_renamed_away_before_the_close"),
    ("fetch", "STILL_DEST_PARENT", "if (p.st_ino, p.st_dev) != (q.st_ino, q.st_dev):", "if False:",
     "test_dest_parent_replaced_around_the_original_dest"),
    ("fetch", "CLOSE_KEYS", " or any(\n            (key(os.lstat(n, dir_fd=DFD[0])), key(os.lstat(n + \".sha256\", dir_fd=DFD[0]))) != seen[n] for n in seen)",
     "", "test_a_record_rewritten_before_the_close"),
    ("fetch", "BYTES_EARLY", "        out.append((n, size, h, raw))\n",
     "        out.append((n, size, h, raw)); say(step=\"file\", name=n, size=size, sha256=h, "
     "b64=base64.b64encode(raw).decode(\"ascii\"))\n",
     "test_a_name_added_before_the_close"),
    ("fetch", "USAGE", 'if sys.argv[1:] != ["fetch"]:', "if not sys.argv[1:]:", "test_usage"),
    # --- fetch: the fence's static rules
    ("fetch", "LIST_PARENT", "    p, q, d = os.fstat(fd), os.fstat(PFD[0]), os.fstat(DFD[0])\n",
     "    p, q, d = os.fstat(fd), os.fstat(PFD[0]), os.fstat(DFD[0]); os.listdir(PFD[0])\n",
     "test_the_script_writes_nothing_and_opens_only_through_descriptors"),
    ("fetch", "PATH_OPEN", "        pfd = os.open(name, OPATH | os.O_NOFOLLOW, dir_fd=DFD[0])",
     "        pfd = os.open(DEST + '/' + name, OPATH | os.O_NOFOLLOW)",
     "test_the_script_writes_nothing_and_opens_only_through_descriptors"),
    ("fetch", "WRITE_DEST", "    still_dest()\n",
     "    still_dest()\n    os.close(os.open('x', os.O_WRONLY | os.O_CREAT, 0o600, dir_fd=DFD[0]))\n",
     "test_the_script_writes_nothing_and_opens_only_through_descriptors"),
    ("fetch", "WRITE_TRACED", "    still_dest()\n",
     "    still_dest()\n    os.close(os.open('x', os.O_WRONLY | os.O_CREAT, 0o600, dir_fd=DFD[0]))\n",
     "test_the_trace_stays_in_dest_and_opens_nothing_for_writing"),
    ("fetch", "OPEN_OTHER", "    sums, ks, _, _ = read_named(SUMSNAME, 4096)\n",
     "    os.close(os.open(OTHER[0], OPATH | os.O_NOFOLLOW, dir_fd=DFD[0]))\n"
     "    sums, ks, _, _ = read_named(SUMSNAME, 4096)\n",
     "test_the_trace_stays_in_dest_and_opens_nothing_for_writing"),
    # --- unpack: the verdict, the pairing, the bytes, the pins, a fresh --out
    ("unpack", "U_DONE", 'if not lines or lines[-1] != f"CFS-S3FETCH DONE files={len(rows)} bytes={total}":',
     "if not lines:", "test_no_done_line"),
    ("unpack", "U_VERIFIED", "if verified.get(n) != pin[n]:", "if False:", "test_a_file_line_without_its_verified_line"),
    ("unpack", "U_HASH", "if len(raw) != pin[n][0] or hashlib.sha256(raw).hexdigest() != pin[n][1]:", "if False:",
     "test_tampered_bytes"),
    ("unpack", "U_STRICT", "validate=True", "validate=False", "test_a_non_alphabet_character_in_the_payload"),
    ("unpack", "U_EXACT", "if sorted(data) != sorted(pin):", "if False:", "test_a_missing_or_doubled_file_line"),
    ("unpack", "U_REPEAT", "if n not in pin or n in data:", "if n not in pin:", "test_a_missing_or_doubled_file_line"),
    ("unpack", "U_JSON", '            raise Refused(f"line {i + 1} is not JSON")', "            continue",
     "test_a_line_that_is_not_json"),
    ("unpack", "U_OUT_EXISTS", "if out.exists() or out.is_symlink():", "if False:", "test_out_exists"),
    ("unpack", "U_PIN_SUMS", 'if committed.get(f"gen5d/{n}") != p:', "if False:", "test_a_pin_off_the_committed_sums"),
    ("unpack", "U_META_STRIP", 'o["b64_chars"] = len(o.pop("b64"))', 'o["b64_chars"] = len(o["b64"])',
     "test_unpack_writes_both_and_strips_the_bytes"),
    ("unpack", "U_FIELDS", 'if (o.get("size"), o.get("sha256")) != pin[n]:', "if False:",
     "test_a_wrong_size_field_with_the_pinned_bytes"),
    ("unpack", "U_B64_ONLY_FILE", 'if "b64" in o and (o.get("step") != "file" or not isinstance(o["b64"], str)):',
     "if False:", "test_b64_on_a_line_that_is_not_a_file_line"),
    ("unpack", "U_HEAD", '    env["GIT_NO_REPLACE_OBJECTS"] = "1"\n',
     '    env["GIT_NO_REPLACE_OBJECTS"] = "1"\n    return (REPO / path).read_text()\n',
     "test_uncommitted_edits_do_not_move_the_pins"),
    ("unpack", "U_TWO", "if len(rows) != 2 or tuple(sorted(n for n, _, _ in rows)) != NAMES:", "if False:",
     "test_pins_must_be_exactly_the_two_names"),
    ("unpack", "U_FILES", "if files is None or [tuple(r) for r in files] != rows:", "if False:",
     "test_pins_must_be_the_fetchs_files_at_head"),
    ("unpack", "U_EXEC", "    if files is None or [tuple(r) for r in files] != rows:\n",
     "    exec(t[t.index(B0):t.index(B1)], {\"os\": os})\n    if files is None or [tuple(r) for r in files] != rows:\n",
     "test_nothing_from_head_is_executed"),
    ("unpack", "U_GIT_ENV", '    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}\n',
     "    env = dict(os.environ)\n", "test_an_inherited_git_dir_is_ignored"),
    ("unpack", "U_CLEAN_REPORT", 'left = f"; and {a.out} could not be removed (a human looks)" if a.out in made and os.path.lexists(a.out) else ""',
     'left = ""', "test_a_cleanup_that_cannot_remove_out_says_so"),
    ("unpack", "U_READ_ONCE", "        data, objs = parse(lines, rows)\n",
     "        data, objs = parse(lines, rows)\n"
     "        objs = [json.loads(x) for x in a.jsonl.read_text().splitlines()[:-1]]\n",
     "test_the_jsonl_is_read_once"),
    ("unpack", "U_LINK_INO", "if not stat.S_ISREG(got.st_mode) or (got.st_ino, got.st_dev) != (mine.st_ino, mine.st_dev):",
     "if not stat.S_ISREG(got.st_mode):", "test_a_partial_name_swapped_before_the_link"),
    ("unpack", "U_READBACK_INO", "if (st.st_ino, st.st_dev) != ino[n] or len(b)", "if len(b)",
     "test_a_final_replaced_by_the_same_bytes_before_the_readback"),
    ("unpack", "U_EXCL", "        fd = os.open(part, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o644)\n",
     "        fd = os.open(part, os.O_WRONLY | os.O_CREAT | os.O_NOFOLLOW, 0o644)\n",
     "test_a_partial_name_planted_before_its_open"),
    ("unpack", "U_CLEAN", "        clean(made)\n", "", "test_a_failure_after_the_first_link_leaves_nothing"),
    ("unpack", "U_CHMOD", "    os.chmod(out, 0o755)\n", "", "test_unpack_writes_both_and_strips_the_bytes"),
    # --- connect: the exact remote command, one host
    ("connect", "RCMD_NO_NICE", "LC_ALL=C nice -n 19 /global", "LC_ALL=C /global",
     "test_the_launcher_makes_one_connect_with_the_exact_command"),
    ("connect", "OTHER_HOST", "HOST_L=saul.nersc.gov\n", "HOST_L=dtn01.nersc.gov\n",
     "test_the_launcher_makes_one_connect_with_the_exact_command"),
    # --- connect: usage, GO sha, token family, snapshot pin (before the power gate)
    ("connect", "USAGE_LOOSE", '[ "$#" -eq 3 ] || { [ "$#" -eq 4 ] && [ "$4" = --check-only ]; } ||', '[ "$#" -ge 3 ] ||',
     "test_launcher_usage"),
    ("connect", "GO_SHA", '[ "${l%% *}" = "$GOSHA" ] ||', "true ||", "test_a_launcher_that_is_not_the_gos_refuses"),
    ("connect", "TOKEN_FAMILY", "[[ $t =~ ^S3NPZ${FAM}-[0-9]{8}", "[[ $t =~ ^S3NPZ[A-Z]+-[0-9]{8}",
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
     'LBE=$(pf_epoch "${lb%Z}" 2>/dev/null) || LBE=4102444800\n', "test_window_refusals"),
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
     "test_fetch_sends_the_snapshot_and_the_exact_command"),
    # --- connect: --check-only, the connect itself, its exit, the snapshot's removal, umask, receipts
    ("connect", "CHECK_ONLY", '[ "$FLAG" = --check-only ] && { echo "check-only: no connect made"; exit 0; }\n', "",
     "test_check_only"),
    ("connect", "STDIN_NULL", '< "$script" > "$OUT/fetch.jsonl"', '< /dev/null > "$OUT/fetch.jsonl"',
     "test_fetch_sends_the_snapshot_and_the_exact_command"),
    ("connect", "SSH_RC", '  return "$rc"\n}', "  return 0\n}", "test_ssh_rc_is_the_exit"),
    ("connect", "SNAP_KEPT", "trap '[ -n \"$SNAPDIR\" ] && { rm -f -- \"$SNAPDIR/s.py\"; rmdir -- \"$SNAPDIR\"; }' EXIT",
     "trap '' EXIT", "test_fetch_sends_the_snapshot_and_the_exact_command"),
    ("connect", "NO_UMASK", "\numask 077\n", "\n", "test_fetch_sends_the_snapshot_and_the_exact_command"),
    ("connect", "STEP_RECEIPT_GUARD",
     '|| { echo "step $x ssh_rc=$rc, but its receipt could not be written"; [ "$rc" -ne 0 ] || rc=3; }',
     '|| { echo "step $x ssh_rc=$rc, but its receipt could not be written"; }',
     "test_a_failed_step_receipt_alone_is_not_exit_0"),
    ("connect", "FINAL_RECEIPT_GUARD", '|| { echo "the end receipt could not be written"; [ "$rc" -ne 0 ] || rc=3; }',
     '|| { echo "the end receipt could not be written"; }', "test_a_failed_final_receipt_alone_is_not_exit_0"),
    ("connect", "PREFLIGHT_CHAIN", '|| { echo "REFUSED: could not write the receipts in $OUT"; exit 3; }', "|| true",
     "test_a_failed_preflight_receipt_refuses_before_the_connect"),
    ("connect", "BLANK_NONEMPTY", 'st=$(date -u +%FT%TZ) && [ -n "$st" ] ||', "st=$(date -u +%FT%TZ) ||",
     "test_a_blank_receipt_time_refuses_before_the_connect"),
    ("connect", "FINAL_APPEND_UNCHECKED", '[ -n "$te" ] && echo "end $te" >> "$OUT/utc.txt"; }',
     '[ -n "$te" ] && { echo "end $te" >> "$OUT/utc.txt"; true; }; }', "test_a_failed_final_receipt_alone_is_not_exit_0"),
    ("connect", "CERT_LEFT_REGEX", '[[ $left =~ ^[0-9]{1,9}$ ]] && [ "$left" -ge $(( WALL + 900 )) ]',
     '[ "$left" -ge $(( WALL + 900 )) ]', "test_a_bad_clock_in_the_cert_arithmetic_refuses"),
    ("connect", "BLANK_RECEIPT_TIME", 'st=$(date -u +%FT%TZ) && [ -n "$st" ] || { echo "REFUSED: date"; exit 3; }',
     'st=$(date -u +%FT%TZ)', "test_a_blank_receipt_time_refuses_before_the_connect"),
    ("connect", "GREP_RC", '[ "$rc" -eq 1 ] || { echo "REFUSED: blinding', '[ "$rc" -ne 0 ] || { echo "REFUSED: blinding',
     "test_a_snapshot_that_cannot_be_scanned_refuses"),
    ("connect", "CERT_TRAILING", "[0-9]{2}:[0-9]{2}:[0-9]{2})'$'\\n'\n", "[0-9]{2}:[0-9]{2}:[0-9]{2})'\n",
     "test_cert_refusals"),
    # --- make --check
    ("make", "G_CRLF", "    if crlf:\n", "    if False:\n", "test_check_refuses_drift_crlf_and_mode"),
    ("make", "G_MODE", " and CONNECT.stat().st_mode & 0o7777 == 0o755", "", "test_check_refuses_drift_crlf_and_mode"),
    ("make", "G_MODE_MASK_0777", "CONNECT.stat().st_mode & 0o7777 == 0o755", "CONNECT.stat().st_mode & 0o777 == 0o755",
     "test_check_refuses_drift_crlf_and_mode"),
    ("make", "G_MODE_EXEC_ONLY", "CONNECT.stat().st_mode & 0o7777 == 0o755", "CONNECT.stat().st_mode & 0o111 == 0o111",
     "test_check_refuses_drift_crlf_and_mode"),
    ("make", "G_NO_FILL", "    new = filled(old, script_sha)\n", "    new = old\n", "test_check_refuses_drift_crlf_and_mode"),
]
# Killed by the named test's assertion of its OWN refusal while a later check would also refuse the same fixture
# (defence in depth; read 2, 2026-12-17, is right that these show the check fires first, not that it is the only
# guard). The later check is a mutant of its own: FD_SIZE (the pin hash: PIN_HASH); FD_ISREG (an empty FIFO read fails
# the sums line: SUMS_ONCE); FINAL_NOFOLLOW and STILL (the name's key after the read and the closing keys: STILL,
# CLOSE_KEYS); U_LINK_INO (the read-back by inode: U_READBACK_INO).
#
# Not mutants, by design:
# - not tested, by inspection: s3_unpack.py's per-final unlink of the partial after the link (a failure there is an
#   OSError, which the clean path handles: U_CLEAN tests that path).
# - out of the threat model (README.md "Threat model"): races by a hostile process running as the same user against our
#   own DEST or --out (it could edit these scripts or the checkout instead).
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
    rec = {"schema": "s3-npz-fetch-mutation/1", "head": head, "names": names, "harness_sha256": sha(Path(__file__)),
           "files": {f: sha(HERE / f) for t in TARGETS.values() for f in t}, "baseline": {}, "mutants": []}
    with tempfile.TemporaryDirectory(prefix="s3f-mut-") as td:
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
