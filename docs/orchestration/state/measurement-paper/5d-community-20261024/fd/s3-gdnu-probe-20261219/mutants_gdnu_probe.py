#!/usr/bin/env python3
"""Mutants of the S3 GDNu probe package (the director, 2026-12-19: a targeted run on an ops slot covering keydiff
printing a value, criterion_ii returning PASS on an incomplete listing, and the launcher gates): one per guard of
gdnu_probe.sh (keys only, no excluded value, comments/whitespace/repeats, links, usage, bounds), per refusal of
criterion_ii.py, per gate of connect_gdnu_probe.sh and make_gdnu_probe.py --check. Ported from
../s3-npz-fetch-20261217/mutants_s3_fetch.py (its runner and scoring unchanged); the fetch and unpack mutants are gone
with those scripts, the probe and criterion mutants are new, the connect mutants are the S3 list with the GDNU family,
the bash remote command and listing.out.

Each run makes ONE `git clone --shared` of this checkout's HEAD into a temporary directory, sparse to the paths the
tests read (the protected-path union is read with `git show HEAD:` and `git grep HEAD`, which a sparse clone answers).
Each mutant is applied to the clone's copy of its file, the named test's CLASS runs there through a unittest result
class that records every test's outcome, and the file is restored.
A mutant counts as killed only if:
- its anchor occurs exactly once in its target file (and the mutated .py file compiles);
- its NAMED test reports FAIL (an assertion), not merely some test;
- no test reports ERROR and no line starts with a broken-class name.
The BASELINE (the unmutated clone) must pass every test first, with no skip (the launcher tests skip off the fleet).
Results are keyed by test method name, so the runner refuses a test file that repeats one (rc 2).

    mutants_gdnu_probe.py [--names A,B] OUT.json        (a fleet host; under an ops slot)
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
K = "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/s3-gdnu-probe-20261219"
SPARSE = [f"{K}/", "docs/orchestration/fleet-power/", "docs/orchestration/fleet-hosts.txt"]
BROKEN = re.compile(r"^(NameError|UnboundLocalError|ImportError|ModuleNotFoundError|SyntaxError|IndentationError)\b",
                    re.M)
TARGETS = {"probe": ("gdnu_probe.sh", "test_gdnu_probe.py"),
           "crit": ("criterion_ii.py", "test_gdnu_probe.py"),
           "connect": ("connect_gdnu_probe.sh", "test_gdnu_probe.py"),
           "make": ("make_gdnu_probe.py", "test_gdnu_probe.py")}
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
    # --- probe: keydiff prints keys only and never an excluded file's value or bytes
    ("probe", "KD_PRINT_VALUE", 'c = 0; for (x in d) { print "K " x; c++ }',
     'c = 0; for (x in d) { print "K " x " " a[x] " " b[x]; c++ }', "test_the_key_diff_prints_only_keys_and_no_excluded_value"),
    ("probe", "KD_CAT_EXCLUDED", '  echo "== keydiff GDNu20_01a $e"\n', '  echo "== keydiff GDNu20_01a $e"\n  cat -- "$B"\n',
     "test_the_key_diff_prints_only_keys_and_no_excluded_value"),
    ("probe", "KD_ONE_SIDE", "      for (x in b) if (!(x in a)) d[x] = 1\n", "",
     "test_the_key_diff_prints_only_keys_and_no_excluded_value"),
    ("probe", "KD_COUNT_LINE", 'print "S params-a " (n[1] + 0)', 'print "S params-a " (n[2] + 0)',
     "test_the_key_diff_prints_only_keys_and_no_excluded_value"),
    ("probe", "KD_NO_COMMENT_STRIP", 'while ((i = index(s, "<!--")) > 0) {', "while (0) {",
     "test_the_key_diff_ignores_comments_and_whitespace_and_keeps_repeats"),
    ("probe", "KD_NO_WS_NORM", 'gsub(/[ \\t\\r\\n]+/, " ", val); ', "",
     "test_the_key_diff_ignores_comments_and_whitespace_and_keeps_repeats"),
    ("probe", "KD_REPEAT_OVERWRITE", 'm[name] = (name in m) ? m[name] "\\037" val : val', "m[name] = val",
     "test_the_key_diff_ignores_comments_and_whitespace_and_keeps_repeats"),
    ("probe", "KD_FOLLOWS_LINK", '  elif [ -L "$B" ] || [ ! -f "$B" ] || [ ! -s "$B" ]; then', '  elif [ ! -e "$B" ]; then',
     "test_a_missing_linked_or_empty_excluded_file_is_refused_not_read"),
    # --- probe: only the named files of C's tree; links not followed; bounds; usage; the xsec dir listed, not read
    ("probe", "NAMED_FOLLOWS_LINK", '    if [ -L "$1/$x" ]; then echo "== skip link $1/$x"',
     '    if false; then echo "== skip link $1/$x"', "test_a_linked_named_file_or_subdirectory_is_not_followed"),
    ("probe", "SUBDIR_FOLLOWS_LINK", '  [ -d "$C/$s" ] && [ ! -L "$C/$s" ] || continue', '  [ -d "$C/$s" ] || continue',
     "test_a_linked_named_file_or_subdirectory_is_not_followed"),
    ("probe", "MAXSUB_NONE", '  [ "$n" -le "$MAXSUB" ] ||', "  true ||", "test_at_most_maxsub_subdirectories"),
    ("probe", "USAGE_NONE", '[ "${1:-}" = probe ] ||', "true ||", "test_usage"),
    ("probe", "XSEC_READ", 'HEADN=100 run "ls -la $X" ls -la -- "$X"\n', 'HEADN=100 run "ls -la $X" ls -la -- "$X"\ncat -- "$X"/*\n',
     "test_the_probe_lists_and_reads_only_the_named_files"),
    ("probe", "NAMED_ANY_FILE", '    elif [ -f "$1/$x" ]; then HEADN=600 run "cat $1/$x" cat -- "$1/$x"',
     '    elif [ -f "$1/$x" ]; then HEADN=600 run "cat $1/$x" cat -- "$1/$x" "$1/Other.xml"',
     "test_the_probe_lists_and_reads_only_the_named_files"),
    # --- criterion_ii: never PASS on an incomplete or unclean listing; FSI-only fails
    ("crit", "C_DONE", '    if not text.endswith("PROBE DONE\\n"):', "    if False:", "test_incomplete_outputs_never_pass"),
    ("crit", "C_EXTRA", "    if extra:\n", "    if False:\n", "test_incomplete_outputs_never_pass"),
    ("crit", "C_ONE_BLOCK", "        if len(bl[e]) != 1:", "        if not bl[e]:", "test_incomplete_outputs_never_pass"),
    ("crit", "C_RC", 'rest[1] != "rc=0"', "False", "test_incomplete_outputs_never_pass"),
    ("crit", "C_UNPARSED", "or int(m.group(4)) != 0 ", "", "test_incomplete_outputs_never_pass"),
    ("crit", "C_COUNT", " or int(m.group(3)) != len(k)", "", "test_incomplete_outputs_never_pass"),
    ("crit", "C_EMPTY_SIDE", "or int(m.group(1)) == 0 or int(m.group(2)) == 0", "or False", "test_incomplete_outputs_never_pass"),
    ("crit", "C_FSI_COUNTS", "        other = [x for x in k if x != FSI]", "        other = k", "test_fsi_only_g18_10a_fails"),
    ("crit", "C_ALL_FOUR", "        ok = ok and this", "        ok = ok or this", "test_identical_fails"),
    # --- connect: the exact remote command, one host
    ("connect", "RCMD_NO_NICE", "LC_ALL=C nice -n 19 /bin/bash", "LC_ALL=C /bin/bash",
     "test_the_launcher_makes_one_connect_with_the_exact_command"),
    ("connect", "OTHER_HOST", "HOST_L=saul.nersc.gov\n", "HOST_L=dtn01.nersc.gov\n",
     "test_the_launcher_makes_one_connect_with_the_exact_command"),
    # --- connect: usage, GO sha, token family, snapshot pin (before the power gate)
    ("connect", "USAGE_LOOSE", '[ "$#" -eq 3 ] || { [ "$#" -eq 4 ] && [ "$4" = --check-only ]; } ||', '[ "$#" -ge 3 ] ||',
     "test_launcher_usage"),
    ("connect", "GO_SHA", '[ "${l%% *}" = "$GOSHA" ] ||', "true ||", "test_a_launcher_that_is_not_the_gos_refuses"),
    ("connect", "TOKEN_FAMILY", "[[ $t =~ ^GDNU${FAM}-[0-9]{8}", "[[ $t =~ ^GDNU[A-Z]+-[0-9]{8}",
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
     "test_probe_sends_the_snapshot_and_the_exact_command"),
    # --- connect: --check-only, the connect itself, its exit, the snapshot's removal, umask, receipts
    ("connect", "CHECK_ONLY", '[ "$FLAG" = --check-only ] && { echo "check-only: no connect made"; exit 0; }\n', "",
     "test_check_only"),
    ("connect", "STDIN_NULL", '< "$script" > "$OUT/listing.out"', '< /dev/null > "$OUT/listing.out"',
     "test_probe_sends_the_snapshot_and_the_exact_command"),
    ("connect", "SSH_RC", '  return "$rc"\n}', "  return 0\n}", "test_ssh_rc_is_the_exit"),
    ("connect", "SNAP_KEPT", "trap '[ -n \"$SNAPDIR\" ] && { rm -f -- \"$SNAPDIR/s.sh\"; rmdir -- \"$SNAPDIR\"; }' EXIT",
     "trap '' EXIT", "test_probe_sends_the_snapshot_and_the_exact_command"),
    ("connect", "NO_UMASK", "\numask 077\n", "\n", "test_probe_sends_the_snapshot_and_the_exact_command"),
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
    ("make", "G_MODE", " and m & 0o111 == 0o111 and m & 0o7002 == 0", "", "test_check_refuses_drift_crlf_and_mode"),
    ("make", "G_MODE_NO_SPECIAL", "m & 0o7002 == 0", "m & 0o0002 == 0", "test_check_refuses_drift_crlf_and_mode"),
    ("make", "G_MODE_EXEC_ONLY", " and m & 0o7002 == 0", "", "test_check_refuses_drift_crlf_and_mode"),
    ("make", "G_MODE_WORLD_WRITE", "m & 0o7002 == 0", "m & 0o7000 == 0", "test_check_refuses_drift_crlf_and_mode"),
    ("make", "G_NO_FILL", "    new = filled(old, script_sha)\n", "    new = old\n", "test_check_refuses_drift_crlf_and_mode"),
]
# Not mutants, by design:
# - out of the threat model (as ../s3-npz-fetch-20261217/README.md "Threat model"): a hostile process running as the
#   same user (it could edit these scripts or the checkout instead).
# - not fixed here, a class across every launcher: the GO sha is taken of the launcher's path while bash reads its open
#   file, so a rename of the launcher during a run is not detected.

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
    rec = {"schema": "s3-gdnu-probe-mutation/1", "head": head, "names": names, "harness_sha256": sha(Path(__file__)),
           "files": {f: sha(HERE / f) for t in TARGETS.values() for f in t}, "baseline": {}, "mutants": []}
    with tempfile.TemporaryDirectory(prefix="gdnu-mut-") as td:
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
