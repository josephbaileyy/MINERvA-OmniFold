"""Mutants of the tape removal: each is one exact substitution in a temp copy, after which make_records.py re-pins the
script and rewrites both diff records IN THE COPY (so a mutant of the new code is judged by behaviour, not by its pin or
its recorded diff), and test_tape_removal.py runs there (ENS_REPO points the git-show checks at this checkout).
The carried helpers are not mutated here: test_carried_code holds them byte-identical to connect B, whose behaviour
mutants are the merged package's (mutants-ensemble-stage.txt). The unmutated copy runs first (BASELINE) and must pass.
Run: python3 -B mutants_tape_removal.py > mutants-tape-removal.txt"""
import os, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.dirname(HERE)
REPO = subprocess.run(["git", "-C", HERE, "rev-parse", "--show-toplevel"], capture_output=True, text=True,
                      check=True).stdout.strip()
FILES = ["remove_tape_login.py", "connect_ensemble_tape_removal.sh", "test_tape_removal.py", "make_records.py",
         "make_tape_table.py", "carryover-b7d47cb8.txt", "launcher-diff-f6efe2cc.txt", "tables/tape-table.json",
         "make_fence_paths.py", "fence-paths.txt"]
PARENT = ["test_ensemble_stage.py", "tables/stage-tables.json"]          # the merged harness the test imports
E, L = FILES[:2]
M = [
    ("E1 first listing not held exact", E, '    if got != want:\n        end(9, "%s holds %s, not exactly', '    if False:\n        end(9, "%s holds %s, not exactly'),
    ("E2 second listing not held exact", E, '    if got != want:\n        end(9, "%s changed during the checks', '    if False:\n        end(9, "%s changed during the checks'),
    ("E3 final listing not checked empty", E, '    if got:\n        end(1, "%s still holds', '    if False:\n        end(1, "%s still holds'),
    ("E4 pair: same inode not checked", E, " or not same(a, b) or a.st_nlink != 2 \\", " or a.st_nlink != 2 \\"),
    ("E5 pair: nlink not checked", E, " or not same(a, b) or a.st_nlink != 2 \\", " or not same(a, b) \\"),
    ("E6 pair: size not checked", E, ' or a.st_uid != os.getuid() or a.st_size != t["size"]:', ' or a.st_uid != os.getuid():'),
    ("E7 pair: owner not checked", E, ' or a.st_uid != os.getuid() or a.st_size != t["size"]:', ' or a.st_size != t["size"]:'),
    ("E8 pair: regular kind not checked", E, '    if not (st.S_ISREG(a.st_mode) and st.S_ISREG(b.st_mode)) or not same(a, b)', '    if False or not same(a, b)'),
    ("E9 digest not compared", E, '        if h != t["digest"]:', '        if False:'),
    ("E10 change during the hash not refused", E, "    if key(a) != key(s) or key(z) != key(s) or n != s.st_size:", "    if n != s.st_size:"),
    ("E11 algorithm ignored (sha256 always)", E, "        h = ALGOS[algo]()", "        h = hashlib.sha256()"),
    ("E12 a null part name accepted", E, ' or not all(t.get("part") for t in tars) \\', ' \\'),
    ("E13 table names not compared", E, '    if want != TABLE["names"] or len(set(want))', '    if len(set(want))'),
    ("E14 plain-name check dropped", E, ' or any("/" in n or n in (".", "..") for n in want):', ':'),
    ("E15 no re-lstat before an unlink", E, "            if not same(cur, s) or (cur.st_size, cur.st_mtime_ns) != (s.st_size, s.st_mtime_ns) or cur.st_nlink != nlink:", "            if False:"),
    ("E16 nlink not re-checked before an unlink", E, " or cur.st_nlink != nlink:", ":"),
    ("E17 tar name unlinked before its part", E, '((t["part"], 2), (t["name"], 1))', '((t["name"], 2), (t["part"], 1))'),
    ("E18 rc 9 after an unlink (WROTE not set)", E, "            WROTE[0] = True\n            if not guarded_unlink", "            if not guarded_unlink"),
    ("E19 names not re-checked gone", E, '        if os.path.lexists(tape + "/" + t["part"]) or os.path.lexists(tape + "/" + t["name"]):', "        if False:"),
    ("E20 .tape not held to our own directory", E, "        own_dir(d)\n    ns_check(\"after-dir\")", "        pass\n    ns_check(\"after-dir\")"),
    ("E21 missing dir not refused", E, '        if not os.path.lexists(d):\n            end(9, "%s does not exist"', '        if False:\n            end(9, "%s does not exist"'),
    ("E22 first namespace check dropped", E, '    ns_check("before")\n    if TABLE["dir"]', '    if TABLE["dir"]'),
    ("E23 table dir not checked", E, '    if TABLE["dir"] != TABLE_S + "/.tape" or len(tars)', '    if len(tars)'),
    ("L1 remote command without env -i", L, 'RCMD_E="exec timeout -k 10 1500 env -i PATH=/usr/bin:/bin LC_ALL=C nice', 'RCMD_E="exec timeout -k 10 1500 nice'),
    ("L2 snapshot not hash-checked", L, 'snapcheck "$SE" "$SNAP_E" "$SE_SHA" || exit 3', 'cat -- "$SE" > "$SNAP_E"'),
    ("L3 the checkout is sent, not the snapshot", L, 'step e "$HOST_L" "$RCMD_E" "$SNAP_E" 1800', 'step e "$HOST_L" "$RCMD_E" "$SE" 1800'),
    ("L4 snapshot not removed at exit", L, """rm -f -- "$SNAPDIR/e.py"; rmdir -- "$SNAPDIR";""", """:;"""),
    ("L5 OUT name of another launcher", L, "OUT=$OUTROOT/tape-removal-run-$TS", "OUT=$OUTROOT/flux-addendum-run-$TS"),
    ("L6 any cov2d token accepted", L, '/usr/bin/grep -qx "token=$TOKEN" "$LOCK"', '/usr/bin/grep -q "token=" "$LOCK"'),
    ("L7 step wall raised", L, 'step e "$HOST_L" "$RCMD_E" "$SNAP_E" 1800', 'step e "$HOST_L" "$RCMD_E" "$SNAP_E" 5700'),
    ("L8 remote-commands row labelled D", L, "printf 'E %s %s\\n' \"$HOST_L\" \"$RCMD_E\"", "printf 'D %s %s\\n' \"$HOST_L\" \"$RCMD_E\""),
]
DECLARED = {
    "E7": "a file of another user cannot be made in a local fixture without root; the merged package's B and C hold "
          "the same uid rule (own_dir, measure) and their mutants cover it",
    "E8": "a non-regular name cannot be the same inode as a regular one with nlink 2 (directories cannot be hard "
          "linked; a symlink is its own inode), so same() and the nlink check already refuse every case: defence in depth",
    "E19": "guarded_unlink has just unlinked each name, and refused (rc 1) otherwise; a name can reappear only by a "
           "create between the unlink and this check, which no local fixture can time without a hook there",
}


def copy(dst):
    for f in FILES:
        os.makedirs(os.path.dirname(os.path.join(dst, "tape-removal-20261208", f)), exist_ok=True)
        shutil.copy(os.path.join(HERE, f), os.path.join(dst, "tape-removal-20261208", f))
    for f in PARENT:
        os.makedirs(os.path.dirname(os.path.join(dst, f)), exist_ok=True)
        shutil.copy(os.path.join(PKG, f), os.path.join(dst, f))


def run_tests(d):
    env = dict(os.environ, ENS_REPO=REPO)
    w = os.path.join(d, "tape-removal-20261208")
    r = subprocess.run([sys.executable, "-B", "make_records.py"], cwd=w, capture_output=True, text=True, env=env)
    if r.returncode != 0:
        return "records-fail"
    r = subprocess.run([sys.executable, "-B", "test_tape_removal.py"], cwd=w, capture_output=True, text=True,
                       env=env, timeout=900)
    return "pass" if r.returncode == 0 else "fail"


def main():
    base = tempfile.mkdtemp(prefix="tapemut-")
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
            p = os.path.join(d, "tape-removal-20261208", f)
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
