"""Mutants of the flux addendum: each is one exact substitution in a temp copy, after which make_records.py re-pins
the script and rewrites both diff records IN THE COPY (so a mutant of the new code is judged by behaviour, not by its
pin or its recorded diff), and test_flux_addendum.py runs there (ENS_REPO points the git-show checks at this checkout).
The carried helpers are not mutated here: test_carried_code holds them byte-identical to connect B and C, whose
behaviour mutants are the merged package's (mutants-ensemble-stage.txt, B1-B13, C1-C7). The unmutated copy runs
first (BASELINE) and must pass. Run: python3 -B mutants_flux_addendum.py > mutants-flux-addendum.txt"""
import os, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.dirname(HERE)
REPO = subprocess.run(["git", "-C", HERE, "rev-parse", "--show-toplevel"], capture_output=True, text=True,
                      check=True).stdout.strip()
FILES = ["stage_flux_addendum_login.py", "connect_ensemble_flux_addendum.sh", "test_flux_addendum.py",
         "make_records.py", "make_flux_table.py", "carryover-b7d47cb8.txt", "launcher-diff-f491032b.txt",
         "tables/flux-table.json", "make_fence_paths.py", "fence-paths.txt"]
PARENT = ["test_ensemble_stage.py", "tables/stage-tables.json"]          # the merged harness the test imports
D, L = FILES[:2]
M = [
    ("D1 whole-tar sha256 not compared", D, '    if got != tar["sha256"]:\n        end(1, "%s hashes to', '    if False:\n        end(1, "%s hashes to'),
    ("D2 tar member count/kind not checked", D, "        if len(ms) != N_TAR_MEMBERS or not all(m.isreg() for m in ms):", "        if False:"),
    ("D3 count only (a directory member accepted)", D, "        if len(ms) != N_TAR_MEMBERS or not all(m.isreg() for m in ms):", "        if len(ms) != N_TAR_MEMBERS:"),
    ("D4 destination not held to $S/inputs-flux", D, '    if os.path.dirname(final) != S + "/" + DEST_DIR or', '    if False and os.path.dirname(final) != S + "/" + DEST_DIR or'),
    ("D5 destination name not held to the member's", D, ' or os.path.basename(final) != os.path.basename(mem["member"]):', ':'),
    ("D6 staged root may be created", D, '        if not os.path.lexists(d):\n            end(9, "%s does not exist', '        if False:\n            end(9, "%s does not exist'),
    ("D7 receipt digest not compared", D, '    if got != mem["sha256"]:\n        end(1, "%s re-measures', '    if False:\n        end(1, "%s re-measures'),
    ("D8 exact listing not checked", D, "    if names != [os.path.basename(final)]:", "    if False:"),
    ("D9 receipt by rehash, not measure()", D, '    s, got = measure(final, mem["size"])', '    s, got = os.lstat(final), rehash(final, mem["size"])'),
    ("D10 first namespace check dropped", D, '    ns_check("before")\n    final = dest(', '    final = dest('),
    ("D11 RECEIPT row in the local spelling", D, '    print("RECEIPT\\t%s\\t%d\\t%d\\t%s" % (mem["dest"],', '    print("RECEIPT\\t%s\\t%d\\t%d\\t%s" % (final,'),
    ("D12 placed into inputs/", D, 'DEST_DIR = "inputs-flux"', 'DEST_DIR = "inputs"'),
    ("D13 hsi executable not checked", D, "    if not (os.path.isfile(HSI) and os.access(HSI, os.X_OK)):\n        end(9, \"%s is not executable here\" % HSI)\n    if not hasattr", "    if False:\n        end(9, \"%s is not executable here\" % HSI)\n    if not hasattr"),
    ("D14 member count pinned wrong", D, "N_TAR_MEMBERS = 5", "N_TAR_MEMBERS = 4"),
    ("L1 cert floor lowered", L, '[ "$left" -ge 2400 ]', '[ "$left" -ge 2000 ]'),
    ("L2 remote timeout changed", L, 'RCMD_D="exec timeout -k 10 1500 nice', 'RCMD_D="exec timeout -k 10 5400 nice'),
    ("L3 snapshot not hash-checked", L, 'snapcheck "$SD" "$SNAP_D" "$SD_SHA" || exit 3', 'cat -- "$SD" > "$SNAP_D"'),
    ("L4 the checkout is sent, not the snapshot", L, 'step d "$HOST_L" "$RCMD_D" "$SNAP_D" 1800', 'step d "$HOST_L" "$RCMD_D" "$SD" 1800'),
    ("L5 snapshot not removed at exit", L, """rm -f -- "$SNAPDIR/d.py"; rmdir -- "$SNAPDIR";""", """:;"""),
    ("L6 OUT name of the merged launcher", L, "OUT=$OUTROOT/flux-addendum-run-$TS", "OUT=$OUTROOT/run-$TS"),
    ("L7 any cov2d token accepted", L, '/usr/bin/grep -qx "token=$TOKEN" "$LOCK"', '/usr/bin/grep -q "token=" "$LOCK"'),
    ("L8 step wall raised", L, 'step d "$HOST_L" "$RCMD_D" "$SNAP_D" 1800', 'step d "$HOST_L" "$RCMD_D" "$SNAP_D" 5700'),
]
DECLARED = {
    "D7": "place() has already verified the partial's sha256 and linked that inode; measure() re-reads the same "
          "inode with size and mtime held, so no local fixture can change its bytes in between without also failing "
          "measure() (the compare is defence in depth)",
}


def copy(dst):
    for f in FILES:
        os.makedirs(os.path.dirname(os.path.join(dst, "flux-addendum-20261208", f)), exist_ok=True)
        shutil.copy(os.path.join(HERE, f), os.path.join(dst, "flux-addendum-20261208", f))
    for f in PARENT:
        os.makedirs(os.path.dirname(os.path.join(dst, f)), exist_ok=True)
        shutil.copy(os.path.join(PKG, f), os.path.join(dst, f))


def run_tests(d):
    env = dict(os.environ, ENS_REPO=REPO)
    w = os.path.join(d, "flux-addendum-20261208")
    r = subprocess.run([sys.executable, "-B", "make_records.py"], cwd=w, capture_output=True, text=True, env=env)
    if r.returncode != 0:
        return "records-fail"
    r = subprocess.run([sys.executable, "-B", "test_flux_addendum.py"], cwd=w, capture_output=True, text=True,
                       env=env, timeout=900)
    return "pass" if r.returncode == 0 else "fail"


def main():
    base = tempfile.mkdtemp(prefix="fluxmut-")
    try:
        d = os.path.join(base, "baseline")
        copy(d)
        b = run_tests(d)
        print("BASELINE", "PASS" if b == "pass" else "FAIL (%s)" % b, flush=True)
        if b != "pass":
            sys.exit(1)
        killed = surv = undeclared = na = 0
        for name, f, old, new in M:
            d = os.path.join(base, name.split()[0])
            copy(d)
            p = os.path.join(d, "flux-addendum-20261208", f)
            s = open(p).read()
            if s.count(old) != 1:
                print("%-4s NOT-APPLIED  %s" % (name.split()[0], name), flush=True)
                na += 1
                continue
            open(p, "w").write(s.replace(old, new))
            res = run_tests(d)
            key = name.split()[0]
            if res != "pass":
                killed += 1
                print("%-4s killed  %s" % (key, name), flush=True)
            elif key in DECLARED:
                surv += 1
                print("%-4s SURVIVED (declared: %s)  %s" % (key, DECLARED[key], name), flush=True)
            else:
                undeclared += 1
                print("%-4s SURVIVED (UNDECLARED)  %s" % (key, name), flush=True)
            shutil.rmtree(d)
        print("TOTAL %d: killed %d, declared survivors %d, undeclared %d, not applied %d"
              % (len(M), killed, surv, undeclared, na), flush=True)
        sys.exit(1 if undeclared or na else 0)
    finally:
        shutil.rmtree(base, ignore_errors=True)


main()
