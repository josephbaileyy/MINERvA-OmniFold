"""Mutation run of cov2d_fbtars_hpss.sh: each mutant is one exact substitution in a COPY in a temp dir (never the live
tree); the test (test_cov2d_fbtars_hpss.py, given the copy's path) must FAIL for every mutant not declared below.
A baseline run of the unmutated copy must PASS first.
usage: nice -n 10 /usr/bin/python3 -I -B mutants_cov2d_fbtars_hpss.py   (exit 0 = baseline PASS, every mutant killed)"""
import os, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "cov2d_fbtars_hpss.sh")
TEST = os.path.join(HERE, "test_cov2d_fbtars_hpss.py")

MUTANTS = [
    ("go-sha", '[ "${s%% *}" = "$GOSHA" ] || stop', 'true || stop'),
    ("ac", '*) stop "not on AC power" ;;', '*) : ;;'),
    ("lock", '/usr/bin/grep -qx "token=$TOKEN" "$LOCK" || stop', 'true || stop'),
    ("cert-1800", '[ "$left" -ge 1800 ]', '[ "$left" -ge 1 ]'),
    ("tsv-compare", '[ "$t" = "$sz $sh" ] || stop', 'true || stop'),
    ("sums-compare", '[ "$u" = "$sh" ] || stop', 'true || stop'),
    ("not-link", '[ -f "$f" ] && [ ! -L "$f" ] || stop', '[ -f "$f" ] || stop'),
    ("check-only-exit", '[ "$FLAG" = --check-only ] && { echo "check-only: no bundle, no connect"; exit 0; }', ':'),
    ("quota-fit", '|| { echo "does not fit the HPSS quota"; exit 9; }', '|| true'),
    ("quota-bad", 'case "\\$used\\$quota" in *BAD*|"") echo', 'case "\\$used\\$quota" in NEVER) echo'),
    ("name-exists", '0) echo "$H already holds a name"; exit 9;;', '0) ;;'),
    ("pilot-check", '[ "\\$pp\\$pg\\$pc\\$pr" = 0000 ] ||', 'true ||'),
    ("gnu-tar", "/usr/bin/grep -q '^tar (GNU tar)' \"$OUT/prep.txt\" || stop", 'true || stop'),
    ("put-rc", '[ "$urc" -eq 0 ] || {', 'true || {'),
    ("hash-check", "/usr/bin/grep -qx 'hashverify rc=0' \"$OUT/hash.txt\" || bad=1", 'true || bad=1'),
    ("readback-check", '[ "$grc" -eq 0 ] && [ "$crc" -eq 0 ] && [ "$RSH" = "$BSH" ] || bad=1', 'true || bad=1'),
    ("tvf-compare", 'cmp -s "$OUT/tvf-names.txt" "$OUT/expected-tvf.txt"; then', 'true; then'),
    ("mv-gate", 'if [ "$bad" -eq 0 ]; then\n  printf', 'if true; then\n  printf'),
    ("mv-rc", 'if [ "$mrc" -eq 0 ] && [ "$nl" = 1 ]', 'if true && [ "$nl" = 1 ]'),
    ("mv-listed", '[ "$nl" = 1 ] && [ "$(tail -n 1 "$OUT/mv.txt")" = MV-DONE ]', '[ "$(tail -n 1 "$OUT/mv.txt")" = MV-DONE ]'),
    ("mv-done", '[ "$nl" = 1 ] && [ "$(tail -n 1 "$OUT/mv.txt")" = MV-DONE ]', '[ "$nl" = 1 ]'),
    ("stdin-mv", 'hsi -q \\"mv $TARP $TAR\\" < /dev/null"', 'hsi -q \\"mv $TARP $TAR\\""'),
    ("stdin-mv-ls", 'hsi -q \\"ls -l $TAR\\" < /dev/null"', 'hsi -q \\"ls -l $TAR\\""'),
    ("stdin-hashcreate", 'hsi -q \\"hashcreate $TARP\\" < /dev/null;', 'hsi -q \\"hashcreate $TARP\\";'),
    ("stdin-prep-quota", 'q=\\$(hpssquota < /dev/null 2>&1)', 'q=\\$(hpssquota 2>&1)'),
    ("stdin-prep-mkdir", 'hsi -q "mkdir -p $H" < /dev/null 2>&1', 'hsi -q "mkdir -p $H" 2>&1'),
    ("stdin-prep-ls", 'ls=\\$(hsi -q "ls -l $H" < /dev/null 2>&1)', 'ls=\\$(hsi -q "ls -l $H" 2>&1)'),
    ("stdin-prep-get", 'put-pilot" < /dev/null > "\\$d/b"', 'put-pilot" > "\\$d/b"'),
    ("stdin-prep-rm", 'hsi -q "rm $H/.$R.put-pilot" < /dev/null 2>&1', 'hsi -q "rm $H/.$R.put-pilot" 2>&1'),
    ("stdin-prep-tar", 'tar --version < /dev/null | head -1', 'tar --version | head -1'),
    ("readback-keep", '[ "$crc" -eq 0 ] && rm -f -- "$OUT/readback.tar"', 'rm -f -- "$OUT/readback.tar"'),
    ("pilot-rm", 'hsi -q "rm $H/.$R.put-pilot" < /dev/null 2>&1; pr=\\$?', 'pr=0'),
    ("part-name", 'TARP=$H/$R.tar.part', 'TARP=$H/$R.tar'),
    ("prep-exit9", '[ "$prc" -eq 0 ] && [ "$(tail -n 1 "$OUT/prep.txt")" = PREP-OK ] || stop', 'true || stop'),
    ("bundle-uid", 'ti.uid, ti.gid, ti.uname, ti.gname = st.st_size, int(st.st_mtime), 0o644, 0, 0', 'ti.uid, ti.gid, ti.uname, ti.gname = st.st_size, int(st.st_mtime), 0o600, 0, 0'),
]
# declared expected survivors, with the reason the test cannot (or need not) kill them
SURVIVORS = {
    "sums-compare": "the second record check is redundant by construction: tars.tsv (blob ce212a3e at 2cd97bc8) and "
                    "SHA256SUMS (blob a49fc847 at f710ad58) carry the same 4 sha256 lines (checked: diff rc 0), both pinned "
                    "by blob id, so any member that passes the tars.tsv compare also passes this one; the test cannot "
                    "make them disagree without changing a pin outside the rewritable block",
    "mv-rc": "a mutual backstop with mv-done: mv.sh runs under set -e, so any remote failure ends before its MV-DONE "
             "marker AND gives a non-zero ssh rc; either check alone refuses (test quota-after-fail kills the pair; "
             "a single drop of either cannot be made to pass a real failure)",
    "mv-done": "the converse of mv-rc (see there); the marker also guards a tool that consumes the rest of mv.sh from "
               "stdin, which the < /dev/null redirects (mutants stdin-mv, stdin-mv-ls, killed) already prevent",
    "prep-exit9": "a backstop: the remote prep prints its GNU tar version line only after every prep check passed, so a "
                  "failed prep (exit 9 before that line) is still stopped by the next gate (no '^tar (GNU tar)' line); "
                  "mutant gnu-tar, the converse, is killed",
}


def run_test(path):
    r = subprocess.run(["/usr/bin/python3", "-I", "-B", TEST, path], capture_output=True, text=True, timeout=1800)
    last = (r.stdout.strip().splitlines() or ["(no output)"])[-2:]
    return r.returncode, " | ".join(last)


def main():
    src = open(SCRIPT).read()
    d = tempfile.mkdtemp(prefix="fbtars-mut-")
    killed, survived, bad = [], [], []
    try:
        base = os.path.join(d, "cov2d_fbtars_hpss.sh")
        open(base, "w").write(src)
        rc, tail = run_test(base)
        print("baseline: rc %d :: %s" % (rc, tail), flush=True)
        if rc != 0:
            print("BASELINE FAILED: no mutant run"); sys.exit(2)
        for name, old, new in MUTANTS:
            if src.count(old) != 1:
                bad.append(name); print("MUTANT %s: the target occurs %d times (not applied)" % (name, src.count(old)), flush=True); continue
            p = os.path.join(d, "m-" + name, "cov2d_fbtars_hpss.sh"); os.makedirs(os.path.dirname(p))
            open(p, "w").write(src.replace(old, new))
            rc, tail = run_test(p)
            k = rc != 0
            (killed if k else survived).append(name)
            print("MUTANT %-16s %s :: %s" % (name, "KILLED" if k else "SURVIVED", tail), flush=True)
    finally:
        shutil.rmtree(d, ignore_errors=True)
    undeclared = [n for n in survived if n not in SURVIVORS]
    print("%d mutants: %d killed, %d survived (%d declared), %d not applied" % (len(MUTANTS), len(killed), len(survived),
          len(survived) - len(undeclared), len(bad)))
    for n in survived:
        print("  survivor %s: %s" % (n, SURVIVORS.get(n, "UNDECLARED")))
    ok = not undeclared and not bad
    print("MUTANTS OK" if ok else "MUTANTS NOT OK")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
