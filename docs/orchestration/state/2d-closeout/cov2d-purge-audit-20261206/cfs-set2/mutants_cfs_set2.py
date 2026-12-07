"""Mutation run of the set-2 CFS copy (cfs_set2_copy.py and connect_cfs_set2.sh): each mutant is one exact substitution
in a COPY in a temp dir (never the live tree); test_cfs_set2.py, given the copies' paths, must FAIL for every mutant not
declared below. A baseline run of the unmutated copies must PASS first.
usage: nice -n 10 /usr/bin/python3 -I -B mutants_cfs_set2.py   (exit 0 = baseline PASS, every undeclared mutant killed)"""
import os, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
PY, SH, TEST = (os.path.join(HERE, f) for f in ("cfs_set2_copy.py", "connect_cfs_set2.sh", "test_cfs_set2.py"))

MUTANTS = [  # (name, file, old, new)
    ("pass1-size", "py", "s.st_nlink != 1 or s.st_size != size or", "s.st_nlink != 1 or"),
    ("pass1-mtime", "py", " or s.st_mtime_ns // 10**9 != mtime:", ":"),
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
    ("open-vs-pass1", "py", "if key(f) != key(before[n]):", "if False:"),
    ("after-key", "py", "if key(after) != key(before[n]):", "if False:"),
    ("key-ctime", "py", "s.st_mtime_ns, s.st_ctime_ns)", "s.st_mtime_ns)"),
    ("atime-count", "py", "        ATIME_MOVED[0] += 1\n", ""),
    ("atime-say", "py", '        say(step="atime-moved"', '        0 and say(step="atime-moved"'),
    ("atime-end", "py", '        atime_check(SRC_DIR + "/" + n, before[n], s, "end")\n', ""),
    ("record-before", "py", "uid=s.st_uid, ino=s.st_ino, dev=s.st_dev, nlink=s.st_nlink,\n            mtime_ns=s.st_mtime_ns, ctime_ns=s.st_ctime_ns, atime_ns", "uid=s.st_uid, atime_ns"),
    ("record-after", "py", '        say(step="source-after"', '        0 and say(step="source-after"'),
    ("heartbeat-copy", "py", 'say(step="progress", file=n, phase="copy", bytes=copied); last = copied', "last = copied"),
    ("heartbeat-hash", "py", 'say(step="progress", file=os.path.basename(p), phase=what, bytes=n); last = n', "last = n"),
    ("copied-size", "py", "if copied != size:", "if False:"),
    ("verify", "py", "if dst_sha != src_sha or dst_n != size:", "if False:"),
    ("resume-compare", "py", "if got != want or got_n != size:", "if False:"),
    ("resume-final-reg", "py", "            if not stat.S_ISREG(fs.st_mode):\n", "            if False:\n"),
    ("resume-no-record", "py", "            if not os.path.lexists(shaf):\n", "            if False:\n"),
    ("resume-key", "py", "if rec_key != key(before[n]):", "if False:"),
    ("record-nofollow", "py", "fd = os.open(shaf, os.O_RDONLY | os.O_NOFOLLOW)", "fd = os.open(shaf, os.O_RDONLY)"),
    ("record-reg", "py", '            end(1, "%s is not a regular file (a human looks)" % shaf)\n', "            pass\n"),
    ("record-format", "py", "    if not ok:\n", "    if False:\n"),
    ("record-two-lines", "py", "ok = len(lines) == 2 and", "ok = len(lines) >= 1 and"),
    ("hash-reg", "py", '            end(1, "%s is not a regular file" % p)\n', "            pass\n"),
    ("part-excl", "py", "out = os.open(part, os.O_WRONLY | os.O_CREAT | os.O_EXCL", "out = os.open(part, os.O_WRONLY | os.O_CREAT | os.O_TRUNC"),
    ("tmp-excl", "py", "fd = os.open(t, os.O_WRONLY | os.O_CREAT | os.O_EXCL", "fd = os.open(t, os.O_WRONLY | os.O_CREAT | os.O_TRUNC"),
    ("unique-part", "py", 'DEST + "/" + n + ".partial." + TAG,', 'DEST + "/" + n + ".partial",'),
    ("unique-tmp", "py", 't = p + ".tmp." + TAG', 't = p + ".tmp"'),
    ("link-not-rename", "py", '        write_small(shaf, "%s  %s\\nsource-key %d %d %d %d %d\\n" % ((src_sha, n) + key(after)))\n        if HOOK:\n            HOOK("before-link", part)\n        s3 = os.lstat(src)\n        if key(s3) != key(before[n]):\n            end(1, "%s: the source changed after the record, before the link (before %s, now %s); no link" % (src, key(before[n]), key(s3)))\n        try:\n            os.link(part, final)                # never replaces an existing final (os.rename would)\n        except FileExistsError:\n            end(1, "%s exists: another instance finished this file; a human looks" % final)\n        os.unlink(part)\n', '        write_small(shaf, "%s  %s\\nsource-key %d %d %d %d %d\\n" % ((src_sha, n) + key(after)))\n        if HOOK:\n            HOOK("before-link", part)\n        s3 = os.lstat(src)\n        if key(s3) != key(before[n]):\n            end(1, "%s: the source changed after the record, before the link (before %s, now %s); no link" % (src, key(before[n]), key(s3)))\n        os.rename(part, final)\n'),
    ("link-eexist", "py", "        except FileExistsError:\n            end(1, \"%s exists: another instance", "        except ZeroDivisionError:\n            end(1, \"%s exists: another instance"),
    ("unlink-part", "py", "        os.unlink(part)\n", ""),
    ("clean-file", "py", '        clean((n + ".partial.", n + ".sha256.tmp."), exact=(n + ".partial",))\n', ""),
    ("clean-exact", "py", 'exact=(n + ".partial",))', 'exact=())'),
    ("clean-regular", "py", "                end(1, \"%s is a leftover name but not a regular file (a human looks)\" % q)\n", "                pass\n"),
    ("clean-sums", "py", '    clean(("SOURCE.SHA256SUMS.tmp.",))\n', ""),
    ("verified-line", "py", '        say(step="verified", file=n, sha256=src_sha)', '        0 and say(step="verified", file=n, sha256=src_sha)'),
    ("record-lstat", "py", "    if not stat.S_ISREG(os.lstat(shaf).st_mode):       # before the open", "    if False:       # before the open"),
    ("record-cap", "py", "    if len(raw) > 4096:\n", "    if False:\n"),
    ("lock-created", "py", "        lk = os.open(lockp, os.O_RDWR | os.O_NOFOLLOW)\n", "        lk = os.open(lockp, os.O_RDWR | os.O_NOFOLLOW); WROTE[0] = True\n"),
    ("lockf-errno", "py", "        if e.errno in (errno.EAGAIN, errno.EACCES):", "        if True:"),
    ("oserror-rc9", "py", 'rc, msg = 9, "%s: %s" % (type(e).__name__, e)', 'rc, msg = 1, "%s: %s" % (type(e).__name__, e)'),
    ("pid-start", "py", 'say(step="start", host=os.uname()[1], pid=os.getpid(),', 'say(step="start", host=os.uname()[1],'),
    ("final-lstat", "py", "if key(s) != key(before[n]):", "if False:"),
    ("record-after-link", "py", '        write_small(shaf, "%s  %s\\nsource-key %d %d %d %d %d\\n" % ((src_sha, n) + key(after)))\n        if HOOK:\n            HOOK("before-link", part)\n        s3 = os.lstat(src)\n        if key(s3) != key(before[n]):\n            end(1, "%s: the source changed after the record, before the link (before %s, now %s); no link" % (src, key(before[n]), key(s3)))\n        try:\n            os.link(part, final)                # never replaces an existing final (os.rename would)\n        except FileExistsError:\n            end(1, "%s exists: another instance finished this file; a human looks" % final)\n        os.unlink(part)\n', '        if HOOK:\n            HOOK("before-link", part)\n        s3 = os.lstat(src)\n        if key(s3) != key(before[n]):\n            end(1, "%s: the source changed after the record, before the link (before %s, now %s); no link" % (src, key(before[n]), key(s3)))\n        try:\n            os.link(part, final)                # never replaces an existing final (os.rename would)\n        except FileExistsError:\n            end(1, "%s exists: another instance finished this file; a human looks" % final)\n        os.unlink(part)\n        write_small(shaf, "%s  %s\\nsource-key %d %d %d %d %d\\n" % ((src_sha, n) + key(after)))\n'),
    ("write-all-loop", "py", "k = os.write(fd, v); v = v[k:]", "os.write(fd, v); v = v[len(v):]"),
    ("wrapper-oserror", "py", '    except OSError as e:\n        rc, msg = 9, "%s: %s" % (type(e).__name__, e)   # 9 if nothing was written, else 1 (below)\n', ""),
    ("wrapper-brokenpipe", "py", "    except BrokenPipeError:\n        os._exit(1)                        # the ssh pipe", "    except ZeroDivisionError:\n        os._exit(1)                        # the ssh pipe"),
    ("wrote-escalate", "py", "if rc == 9 and WROTE[0]:", "if False:"),
    ("fsync", "py", "                os.fsync(out)\n", ""),
    ("live-uid", "py", "UID = os.getuid()          #", "UID = 0                    #"),
    ("live-progress", "py", "PROGRESS_EVERY = 256 << 20  #", "PROGRESS_EVERY = 2 << 30   #"),
    ("p7-ino", "py", "        if s.st_ino == P7_INO:\n", "        if False:\n"),
    ("pin-gate", "py", "        if src_sha != PIN:\n", "        if False:\n"),
    ("pin-gate-hex", "py", "        if src_sha != PIN:\n", "        if src_sha[:8] != PIN[:8]:\n"),
    ("pin-resume", "py", "            if want != PIN:\n", "            if False:\n"),
    ("pin-line", "py", '        say(step="pin", file=n, sha256=src_sha, equal=True)\n', ""),
    ("pin-start", "py", "files=len(FILES), bytes=TOTAL, pin=PIN)", "files=len(FILES), bytes=TOTAL)"),
    ("prerecord-key", "py", "        if key(s2) != key(before[n]):\n", "        if False:\n"),
    ("prelink-key", "py", "        if key(s3) != key(before[n]):\n", "        if False:\n"),
    ("srcdir-component", "py", "        if not stat.S_ISDIR(cs.st_mode):\n", "        if False:\n"),
    ("gate-incident", "py", '            end(9, "LSTAT GATE: %s has inode %d, protected path 7\'s (an incident: the director first)" % (p, s.st_ino))',
     '            end(9, "LSTAT GATE: %s has inode %d, protected path 7\'s" % (p, s.st_ino))'),
    ("done-pin", "py", 'end(0, "files=%d bytes=%d sha256=%s atime_moved=%d" % (len(FILES), TOTAL, PIN, ATIME_MOVED[0]))',
     'end(0, "files=%d bytes=%d atime_moved=%d" % (len(FILES), TOTAL, ATIME_MOVED[0]))'),
    ("live-pin", "py", 'PIN = "220c479e', 'PIN = "220c479f'),
    ("live-p7ino", "py", "P7_INO = 882725391507234642", "P7_INO = 882725391507234643"),
    ("live-files", "py", '171117087867, 1796218097)]', '171117087867, 1783523295)]'),
    ("go-sha", "sh", '[ "${l%% *}" = "$GOSHA" ] ||', "true ||"),
    ("script-sha", "sh", '[ "${s%% *}" = "$SCRIPT_SHA" ] ||', "true ||"),
    ("ac", "sh", '*) echo "REFUSED: not on AC power"; exit 3 ;;', "*) : ;;"),
    ("window-lock", "sh", '/usr/bin/grep -qx "token=$TOKEN" "$LOCK" ||', "true ||"),
    ("cert-9000", "sh", '[ "$left" -ge 9000 ]', '[ "$left" -ge 1800 ]'),
    ("check-only", "sh", '[ "$FLAG" = --check-only ] && { echo "check-only: no connect made"; exit 0; }', ":"),
    ("rcmd-nice", "sh", "LC_ALL=C nice -n 19 /global", "LC_ALL=C /global"),
]
SURVIVORS = {
    "realpath": "a backstop since rev 2: the no-follow walk lstats every component of SRC_DIR and refuses a non-directory "
                "(cases 'SRC_DIR reached through a symlink' and 'SRC_DIR is a symlink to path 7's directory', rc 9), and the file "
                "itself is lstat'ed as regular with the listed size (a symlink at the file is refused by both); no path reaches "
                "realpath that is not already its own realpath",
    "final-lstat": "a backstop with one file: the before-link key check s3 (cases 'after the record, before the link'; mutant prelink-key is killed) runs on "
                   "the same source just before os.link; between them are only os.link and os.unlink, where no hook exists, "
                   "and a change there leaves a final that already equals the pin; W-B's key check against the record refuses it",
    'pass1-reg': "redundant by construction: a non-regular source (a symlink) is refused by the size check beside it and by the realpath check after it (the test's symlink case still refuses with rc 9)",
    'dest-owner': 'the test cannot make a directory owned by another user, and a UID other than ours is refused first by pass 1 (mutant pass1-uid is killed); mutant dest-dir, the type check beside it, is killed',
    'copied-size': 'a backstop: a source whose size changes during the read is refused first by the after-read lstat (mutant after-key is killed); a short read with an unchanged lstat cannot be made in a test',
    'hash-reg': "a backstop: hash_file reads only a final already lstat'ed as regular (mutant resume-final-reg is killed) or the .partial this process just created with O_CREAT|O_NOFOLLOW; a swap between lstat and open cannot be timed in a test",
    'write-all-loop': 'a short write to a regular local file does not happen, so a loop that drops the remainder writes the same bytes in the test; on CFS a short write would be caught by the re-read and sha256 compare (mutant verify is killed)',
    'wrapper-brokenpipe': "mutual backstop: BrokenPipeError is an OSError, so without its own clause the OSError clause takes it, and the FAIL print then raises BrokenPipeError again into the print guard's os._exit(1): the same rc 1 and the same files (the broken-pipe case passes either way)",
    'fsync': 'durability on a crash of the node is not observable in a local test; the CFS re-read and hash after the copy is the check that the bytes are there',
    'record-after-link': "ordering inside one success path: with every step succeeding the end state is the same; only a crash between the link and the record differs, and then a final without its record refuses on rerun, which the test's resume no-record case covers",
    'part-excl': "unreachable by construction: the partial name carries this process's host and pid, and the clean before each file removes every leftover <name>.partial.* by exact name (or refuses one that is not a regular file), so no file of that name can exist at the open; O_EXCL is the guard if that ever changes (mutants unique-part and clean-file are killed)",
    'tmp-excl': 'unreachable by construction, as part-excl: the record and SOURCE.SHA256SUMS temp names carry the host and pid and their leftovers are cleaned first (mutants unique-tmp, clean-file and clean-sums are killed)',
    'record-nofollow': 'a backstop: the lstat S_ISREG check before the open refuses a symlink, FIFO or directory record first (mutant record-lstat is killed); O_NOFOLLOW and the fstat check after the open close a swap between that lstat and the open, which cannot be timed in a test',
    'record-reg': 'a backstop: the lstat S_ISREG check before the open refuses a symlink, FIFO or directory record first (mutant record-lstat is killed); O_NOFOLLOW and the fstat check after the open close a swap between that lstat and the open, which cannot be timed in a test',
}


def run_test(py, sh):
    r = subprocess.run(["/usr/bin/python3", "-I", "-B", TEST, py, sh], capture_output=True, text=True, timeout=1200)
    last = (r.stdout.strip().splitlines() or ["(no output)"])[-2:]
    return r.returncode, " | ".join(last)


def main():
    src = {"py": open(PY).read(), "sh": open(SH).read()}
    d = tempfile.mkdtemp(prefix="cfs2-mut-")
    killed, survived, bad = [], [], []
    try:
        def place(sub, py_text, sh_text):
            dd = os.path.join(d, sub); os.makedirs(dd)
            p, s = os.path.join(dd, "cfs_set2_copy.py"), os.path.join(dd, "connect_cfs_set2.sh")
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
