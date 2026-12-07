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
    ("pass1-reg", "py", "if not stat.S_ISREG(s.st_mode) or s.st_uid", "if s.st_uid"),
    ("pass1-uid", "py", " or s.st_uid != uid or", " or"),
    ("realpath", "py", "if os.path.realpath(p) != p:", "if False:"),
    ("dparent-dir", "py", "if not stat.S_ISDIR(dp.st_mode) or os.path", "if os.path"),
    ("dparent-realpath", "py", " or os.path.realpath(DEST_PARENT) != DEST_PARENT:", ":"),
    ("dparent-log", "py", '    dparent("before")\n', ""),
    ("dest-dir", "py", "if not stat.S_ISDIR(d.st_mode) or d.st_uid", "if d.st_uid"),
    ("dest-owner", "py", " or d.st_uid != uid:", ":"),
    ("lock", "py", "        fcntl.lockf(lk, fcntl.LOCK_EX | fcntl.LOCK_NB)\n", "        pass\n"),
    ("lock-nb", "py", "fcntl.LOCK_EX | fcntl.LOCK_NB", "fcntl.LOCK_EX"),
    ("noatime-flag", "py", "fl = os.O_RDONLY | NOATIME | os.O_NOFOLLOW", "fl = os.O_RDONLY | os.O_NOFOLLOW"),
    ("open-vs-pass1", "py", "if key(f) != key(before[pl]):", "if False:"),
    ("after-key", "py", "if key(after) != key(before[pl]):", "if False:"),
    ("key-ctime", "py", "s.st_mtime_ns, s.st_ctime_ns)", "s.st_mtime_ns)"),
    ("atime-count", "py", "        ATIME_MOVED[0] += 1\n", ""),
    ("atime-say", "py", '        say(step="atime-moved"', '        0 and say(step="atime-moved"'),
    ("atime-end", "py", '        atime_check(SRC_DIR + "/" + name(pl), before[pl], s, "end")\n', ""),
    ("record-before", "py", "uid=s.st_uid, ino=s.st_ino, dev=s.st_dev, mtime_ns=s.st_mtime_ns,\n            ctime_ns=s.st_ctime_ns, atime_ns", "uid=s.st_uid, atime_ns"),
    ("record-after", "py", '        say(step="source-after"', '        0 and say(step="source-after"'),
    ("heartbeat-copy", "py", 'say(step="progress", file=n, phase="copy", bytes=copied); last = copied', "last = copied"),
    ("heartbeat-hash", "py", 'say(step="progress", file=os.path.basename(p), phase=what, bytes=n); last = n', "last = n"),
    ("copied-size", "py", "if copied != size:", "if False:"),
    ("verify", "py", "if dst_sha != src_sha or dst_n != size:", "if False:"),
    ("resume-compare", "py", "if got != want or got_n != size:", "if False:"),
    ("resume-final-reg", "py", "            if not stat.S_ISREG(fs.st_mode):\n", "            if False:\n"),
    ("resume-no-record", "py", "            if not os.path.lexists(shaf):\n", "            if False:\n"),
    ("resume-key", "py", "if rec_key != key(before[pl]):", "if False:"),
    ("record-nofollow", "py", "fd = os.open(shaf, os.O_RDONLY | os.O_NOFOLLOW)", "fd = os.open(shaf, os.O_RDONLY)"),
    ("record-reg", "py", '            end(1, "%s is not a regular file (a human looks)" % shaf)\n', "            pass\n"),
    ("record-format", "py", "    if not ok:\n", "    if False:\n"),
    ("record-two-lines", "py", "ok = len(lines) == 2 and", "ok = len(lines) >= 1 and"),
    ("hash-reg", "py", '            end(1, "%s is not a regular file" % p)\n', "            pass\n"),
    ("part-trunc", "py", "os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW, 0o640); WROTE", "os.O_WRONLY | os.O_CREAT | os.O_NOFOLLOW, 0o640); WROTE"),
    ("final-lstat", "py", "if key(s) != key(before[pl]):", "if False:"),
    ("rename-before-verify", "py",
     '        write_small(shaf, "%s  %s\\nsource-key %d %d %d %d %d\\n" % ((src_sha, n) + key(after)))\n        os.rename(part, final)\n',
     '        os.rename(part, final)\n        write_small(shaf, "%s  %s\\nsource-key %d %d %d %d %d\\n" % ((src_sha, n) + key(after)))\n'),
    ("write-all-loop", "py", "k = os.write(fd, v); v = v[k:]", "os.write(fd, v); v = v[len(v):]"),
    ("wrapper-oserror", "py", '    except OSError as e:\n        rc, msg = 1, "%s: %s" % (type(e).__name__, e)\n', ""),
    ("wrapper-brokenpipe", "py", "    except BrokenPipeError:\n        os._exit(1)                        # the ssh pipe", "    except ZeroDivisionError:\n        os._exit(1)                        # the ssh pipe"),
    ("wrote-escalate", "py", "if rc == 9 and WROTE[0]:", "if False:"),
    ("fsync", "py", "                os.fsync(out)\n", ""),
    ("live-uid", "py", "UID = os.getuid()          #", "UID = 0                    #"),
    ("live-progress", "py", "PROGRESS_EVERY = 2 << 30   #", "PROGRESS_EVERY = 1        #"),
    ("go-sha", "sh", '[ "${l%% *}" = "$GOSHA" ] ||', "true ||"),
    ("script-sha", "sh", '[ "${s%% *}" = "$SCRIPT_SHA" ] ||', "true ||"),
    ("ac", "sh", '*) echo "REFUSED: not on AC power"; exit 3 ;;', "*) : ;;"),
    ("window-lock", "sh", '/usr/bin/grep -qx "token=$TOKEN" "$LOCK" ||', "true ||"),
    ("cert-9000", "sh", '[ "$left" -ge 9000 ]', '[ "$left" -ge 1800 ]'),
    ("check-only", "sh", '[ "$FLAG" = --check-only ] && { echo "check-only: no connect made"; exit 0; }', ":"),
    ("rcmd-nice", "sh", "LC_ALL=C nice -n 19 /global", "LC_ALL=C /global"),
]
SURVIVORS = {
    "pass1-reg": "redundant by construction: a non-regular source (a symlink) is refused by the size check beside it "
                 "and by the realpath check after it (the test's symlink case still refuses with rc 9)",
    "dest-owner": "the test cannot make a directory owned by another user, and a UID other than ours is refused first "
                  "by pass 1 (mutant pass1-uid is killed); mutant dest-dir, the type check beside it, is killed",
    "copied-size": "a backstop: a source whose size changes during the read is refused first by the after-read lstat "
                   "(mutant after-key is killed); a short read with an unchanged lstat cannot be made in a test",
    "hash-reg": "a backstop: hash_file reads only a final already lstat'ed as regular (mutant resume-final-reg is killed) "
                "or the .partial this process just created with O_CREAT|O_NOFOLLOW; a swap between lstat and open cannot "
                "be timed in a test",
    "write-all-loop": "a short write to a regular local file does not happen, so a loop that drops the remainder writes the "
                      "same bytes in the test; on CFS a short write would be caught by the re-read and sha256 compare "
                      "(mutant verify is killed)",
    "wrapper-brokenpipe": "mutual backstop: BrokenPipeError is an OSError, so without its own clause the OSError clause takes "
                          "it, and the FAIL print then raises BrokenPipeError again into the print guard's os._exit(1): the "
                          "same rc 1 and the same files (the broken-pipe case passes either way)",
    "wrote-escalate": "a backstop: every exit-9 path runs before the first write except the lock refusal, and a lock can only "
                      "be held by another instance if the lock file already exists (so this instance wrote nothing); it "
                      "guards a future edit",
    "fsync": "durability on a crash of the node is not observable in a local test; the CFS re-read and hash after the "
             "copy is the check that the bytes are there",
    "rename-before-verify": "ordering inside one success path: with both steps succeeding the end state is the same; "
                            "a crash between them is the only difference (a final without .sha256 refuses on rerun, "
                            "which the test's resume no-record case covers)",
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
