"""Mutation run of the set-1 CFS copy (cfs_set1_copy.py and connect_cfs_set1.sh): each mutant is one exact substitution
in a COPY in a temp dir (never the live tree); test_cfs_set1.py, given the copies' paths, must FAIL for every mutant not
declared below. A baseline run of the unmutated copies must PASS first.
usage: nice -n 10 /usr/bin/python3 -I -B mutants_cfs_set1.py   (exit 0 = baseline PASS, every undeclared mutant killed)"""
import os, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
PY, SH, TEST = (os.path.join(HERE, f) for f in ("cfs_set1_copy.py", "connect_cfs_set1.sh", "test_cfs_set1.py"))

MUTANTS = [  # (name, file, old, new)
    ("pass1-size", "py", "s.st_nlink != 1 or s.st_size != size or", "s.st_nlink != 1 or"),
    ("pass1-mtime", "py", " or int(s.st_mtime) != mtime:", ":"),
    ("pass1-nlink", "py", "or s.st_nlink != 1 or", "or"),
    ("pass1-reg", "py", "if not stat.S_ISREG(s.st_mode) or s.st_nlink", "if s.st_nlink"),
    ("realpath", "py", "if os.path.realpath(p) != p:", "if False:"),
    ("dest-dir", "py", "if not stat.S_ISDIR(d.st_mode) or d.st_uid", "if d.st_uid"),
    ("dest-owner", "py", " or d.st_uid != os.getuid():", ":"),
    ("noatime-flag", "py", "fl = os.O_RDONLY | NOATIME | os.O_NOFOLLOW", "fl = os.O_RDONLY | os.O_NOFOLLOW"),
    ("open-vs-pass1", "py", "if key(f)[:5] != key(before[pl])[:5]:", "if False:"),
    ("after-key", "py", "if key(after) != key(before[pl]):", "if False:"),
    ("copied-size", "py", "if copied != size:", "if False:"),
    ("verify", "py", "if dst_sha != src_sha or dst_n != size:", "if False:"),
    ("resume-compare", "py", "if got != want or got_n != size:", "if False:"),
    ("resume-record", "py", "if not os.path.isfile(shaf) or os.path.islink(final):", "if False:"),
    ("part-trunc", "py", "os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW, 0o640); WROTE", "os.O_WRONLY | os.O_CREAT | os.O_NOFOLLOW, 0o640); WROTE"),
    ("final-lstat", "py", "if key(s) != key(before[pl]):", "if False:"),
    ("rename-before-verify", "py", "        write_small(shaf, \"%s  %s\\n\" % (src_sha, n))\n        os.rename(part, final)\n",
     "        os.rename(part, final)\n        write_small(shaf, \"%s  %s\\n\" % (src_sha, n))\n"),
    ("wrote-escalate", "py", "if rc == 9 and WROTE[0]:", "if False:"),
    ("fsync", "py", "                os.fsync(out)\n", ""),
    ("go-sha", "sh", '[ "${l%% *}" = "$GOSHA" ] ||', "true ||"),
    ("script-sha", "sh", '[ "${s%% *}" = "$SCRIPT_SHA" ] ||', "true ||"),
    ("ac", "sh", '*) echo "REFUSED: not on AC power"; exit 3 ;;', "*) : ;;"),
    ("lock", "sh", '/usr/bin/grep -qx "token=$TOKEN" "$LOCK" ||', "true ||"),
    ("cert-9000", "sh", '[ "$left" -ge 9000 ]', '[ "$left" -ge 1800 ]'),
    ("check-only", "sh", '[ "$FLAG" = --check-only ] && { echo "check-only: no connect made"; exit 0; }', ":"),
    ("rcmd-nice", "sh", "LC_ALL=C nice -n 19 /global", "LC_ALL=C /global"),
]
SURVIVORS = {
    "pass1-reg": "redundant by construction: a non-regular source (a symlink) is refused by the size check beside it "
                 "and by the realpath check after it (the test's symlink case still refuses with rc 9)",
    "dest-owner": "the test cannot make a directory owned by another user; the check refuses a DEST that is not ours "
                  "(mutant dest-dir, the type check beside it, is killed)",
    "copied-size": "a backstop: a source whose size changes during the read is refused first by the after-read lstat "
                   "(mutant after-key is killed); a short read with an unchanged lstat cannot be made in a test",
    "wrote-escalate": "a backstop: every exit-9 path runs before the first write, so the escalation to 1 never fires "
                      "in a reachable state; it guards a future edit",
    "fsync": "durability on a crash of the node is not observable in a local test; the CFS re-read and hash after the "
             "copy is the check that the bytes are there",
    "rename-before-verify": "ordering inside one success path: with both steps succeeding the end state is the same; "
                            "a crash between them is the only difference (a final without .sha256 refuses on rerun, "
                            "which the test resume-record case covers)",
}


def run_test(py, sh):
    r = subprocess.run(["/usr/bin/python3", "-I", "-B", TEST, py, sh], capture_output=True, text=True, timeout=1200)
    last = (r.stdout.strip().splitlines() or ["(no output)"])[-2:]
    return r.returncode, " | ".join(last)


def main():
    src = {"py": open(PY).read(), "sh": open(SH).read()}
    d = tempfile.mkdtemp(prefix="cfs1-mut-")
    killed, survived, bad = [], [], []
    try:
        def place(sub, py_text, sh_text):
            dd = os.path.join(d, sub); os.makedirs(dd)
            p, s = os.path.join(dd, "cfs_set1_copy.py"), os.path.join(dd, "connect_cfs_set1.sh")
            open(p, "w").write(py_text); open(s, "w").write(sh_text)
            return p, s
        p, s = place("baseline", src["py"], src["sh"])
        rc, tail = run_test(p, s)
        print("baseline: rc %d :: %s" % (rc, tail), flush=True)
        if rc != 0:
            print("BASELINE FAILED: no mutant run"); sys.exit(2)
        for name, f, old, new in MUTANTS:
            if src[f].count(old) != 1:
                bad.append(name); print("MUTANT %s: the target occurs %d times (not applied)" % (name, src[f].count(old)), flush=True); continue
            t = dict(src); t[f] = src[f].replace(old, new)
            if f == "py" and "SCRIPT_SHA=__SCRIPT_SHA__" not in t["sh"]:
                import hashlib  # the launcher pins the script's sha: re-pin it to the mutant so the launcher gate passes
                t["sh"] = t["sh"].replace(hashlib.sha256(src["py"].encode()).hexdigest(), hashlib.sha256(t["py"].encode()).hexdigest())
            p, s = place("m-" + name, t["py"], t["sh"])
            rc, tail = run_test(p, s)
            k = rc != 0
            (killed if k else survived).append(name)
            print("MUTANT %-22s %s :: %s" % (name, "KILLED" if k else "SURVIVED", tail), flush=True)
    finally:
        shutil.rmtree(d, ignore_errors=True)
    und = [n for n in survived if n not in SURVIVORS]
    print("%d mutants: %d killed, %d survived (%d declared), %d not applied" % (len(MUTANTS), len(killed), len(survived), len(survived) - len(und), len(bad)))
    for n in survived:
        print("  survivor %s: %s" % (n, SURVIVORS.get(n, "UNDECLARED")))
    ok = not und and not bad
    print("MUTANTS OK" if ok else "MUTANTS NOT OK")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
