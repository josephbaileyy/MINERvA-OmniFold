"""Mutation run of the set-3 CFS copy (cfs_set3_copy.py and connect_cfs_set3.sh): each mutant is one or two exact
substitutions in a COPY in a temp dir (never the live tree); test_cfs_set3.py, given the copies' paths, must FAIL for
every mutant not declared below. A baseline run of the unmutated copies must PASS first. The launcher pins the script's
sha256, so for a script mutant the launcher copy is re-pinned to the mutant (the launcher gate is then not what kills it).
usage: nice -n 10 /usr/bin/python3 -I -B mutants_cfs_set3.py   (exit 0 = baseline PASS, every undeclared mutant killed)"""
import hashlib, os, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
PY, SH, TEST = (os.path.join(HERE, f) for f in ("cfs_set3_copy.py", "connect_cfs_set3.sh", "test_cfs_set3.py"))

LINK = ('        if HOOK:\n            HOOK("before-link", part)\n        try:\n'
        '            os.link(part, n, src_dir_fd=dfd, dst_dir_fd=dfd, follow_symlinks=False)   # never replaces a final\n'
        '        except FileExistsError:\n'
        '            end(1, "%s/%s exists: another instance finished this file; a human looks" % (DEST, n))\n'
        '        os.unlink(part, dir_fd=dfd)\n')
VERIFIED = '        say(step="verified", file=n, sha256=src_sha)   # before the link: a dead pipe ends the process here\n'
RECORD = '        new_small(dfd, shaf, "%s  %s\\nsource-key %d %d %d %d %d\\n" % ((src_sha, n) + key(before[n])))\n'

MUTANTS = [  # (name, file, [(old, new), ...])
    # pass 1
    ("pass1-size", "py", [("or s.st_nlink != 1 or s.st_size != size \\\n", "or s.st_nlink != 1 \\\n")]),
    ("pass1-mtime", "py", [("or s.st_mtime_ns != mtime_ns or s.st_ctime_ns != ctime_ns:", "or s.st_ctime_ns != ctime_ns:")]),
    ("pass1-ctime", "py", [("or s.st_mtime_ns != mtime_ns or s.st_ctime_ns != ctime_ns:", "or s.st_mtime_ns != mtime_ns:")]),
    ("pass1-nlink", "py", [("s.st_uid != uid or s.st_nlink != 1 or", "s.st_uid != uid or")]),
    ("pass1-uid", "py", [("or s.st_uid != uid or s.st_nlink", "or s.st_nlink")]),
    ("pass1-reg", "py", [("if not stat.S_ISREG(s.st_mode) or s.st_uid != uid", "if s.st_uid != uid")]),
    ("srcdir-isdir", "py", [("if not stat.S_ISDIR(sd0.st_mode) or os.path.realpath(SRC_DIR)", "if os.path.realpath(SRC_DIR)")]),
    ("srcdir-realpath", "py", [(" or os.path.realpath(SRC_DIR) != SRC_DIR:", ":")]),
    ("srcdir-log-before", "py", [('    sd0 = srcdir("before")\n', "")]),
    ("dparent-dir", "py", [("if not stat.S_ISDIR(dp.st_mode) or os.path", "if os.path")]),
    ("dparent-realpath", "py", [(" or os.path.realpath(DEST_PARENT) != DEST_PARENT:", ":")]),
    ("dparent-log", "py", [('    dparent("before")\n', "")]),
    # DEST, its descriptor, the lock
    ("dest-dir", "py", [("if not stat.S_ISDIR(d.st_mode) or d.st_uid != uid:", "if d.st_uid != uid:")]),
    ("dest-owner", "py", [("if not stat.S_ISDIR(d.st_mode) or d.st_uid != uid:", "if not stat.S_ISDIR(d.st_mode):")]),
    ("dfd-identity", "py", [("if (df.st_ino, df.st_dev) != (dl.st_ino, dl.st_dev) or df.st_uid != uid:", "if False:")]),
    ("lock", "py", [("        fcntl.lockf(lk, fcntl.LOCK_EX | fcntl.LOCK_NB)\n", "        pass\n")]),
    ("lock-nb", "py", [("fcntl.LOCK_EX | fcntl.LOCK_NB", "fcntl.LOCK_EX")]),
    ("lockf-errno", "py", [("        if e.errno in (errno.EAGAIN, errno.EACCES):", "        if True:")]),
    # the protected atime
    ("atime-before-open", "py", [('        if a != a0:\n            atime_moved(src, a0, a, "before-open")', '        if False:\n            atime_moved(src, a0, a, "before-open")')]),
    ("atime-heartbeat", "py", [('                if a != a0:\n                    atime_moved(src, a0, a, "heartbeat")', '                if False:\n                    atime_moved(src, a0, a, "heartbeat")')]),
    ("atime-before-read", "py", [('        if b4["atime_ns"] != a0:\n', "        if False:\n")]),
    ("atime-after-read", "py", [('        if af["atime_ns"] != a0 or entry["atime_changed"]:', "        if False:")]),
    ("atime-changed-flag", "py", [('        if af["atime_ns"] != a0 or entry["atime_changed"]:', '        if af["atime_ns"] != a0:')]),
    ("atime-end", "py", [("        if s.st_atime_ns != before[n].st_atime_ns:\n", "        if False:\n")]),
    ("atime-srcdir", "py", [("    if sd1.st_atime_ns != sd0.st_atime_ns:\n", "    if False:\n")]),
    ("srcdir-changed", "py", [("    if (sd1.st_ino, sd1.st_mtime_ns, sd1.st_ctime_ns) != (sd0.st_ino, sd0.st_mtime_ns, sd0.st_ctime_ns):", "    if False:")]),
    ("atime-line", "py", [('print("PROTECTED-ATIME-MOVED %s %d %d"', 'print("ATIME-MOVED %s %d %d"')]),
    ("atime-rc7", "py", [('rc, msg = 7, "a protected atime moved', 'rc, msg = 1, "a protected atime moved')]),
    ("atime-uncaught", "py", [("    except AtimeMoved as e:\n", "    except ZeroDivisionError as e:\n")]),
    # the read, the copy, the verify
    ("key-ctime", "py", [("    return (s.st_ino, s.st_dev, s.st_size, s.st_mtime_ns, s.st_ctime_ns)", "    return (s.st_ino, s.st_dev, s.st_size, s.st_mtime_ns)")]),
    ("read-vs-pass1", "py", [('if tuple(b4[k] for k in ("ino", "dev", "size", "mtime_ns", "ctime_ns")) != key(before[n]):', "if False:")]),
    ("read-entry", "py", [('if entry["path"] != src or "error" in entry:', "if False:")]),
    ("patch-refused", "py", [("            except PatchRefused as e:\n", "            except ZeroDivisionError as e:\n")]),
    ("wrote-size", "py", [('        if prog["n"] != size:\n', "        if False:\n")]),
    ("verify", "py", [("if dst_sha != src_sha or dst_n != size:", "if False:")]),
    ("fsync", "py", [("            os.fsync(out)\n", "")]),
    ("write-all-loop", "py", [("k = os.write(fd, v); v = v[k:]", "os.write(fd, v); v = v[len(v):]")]),
    ("heartbeat-copy", "py", [('say(step="progress", file=n, phase="copy", bytes=prog["n"])', '0 and say(step="progress", file=n, phase="copy", bytes=prog["n"])')]),
    ("heartbeat-hash", "py", [('say(step="progress", file=n, phase=what, bytes=got); last = got', "last = got")]),
    ("hash-reg", "py", [('            end(1, "%s/%s is not a regular file" % (DEST, n))\n', "            pass\n")]),
    ("carried-noatime", "py", [("    return os.O_RDONLY | na | os.O_NOFOLLOW\n", "    return os.O_RDONLY | os.O_NOFOLLOW\n")]),
    # verified line, link, record
    ("verified-line", "py", [(VERIFIED, "")]),
    ("verified-after-link", "py", [(VERIFIED + LINK, LINK + VERIFIED)]),
    ("link-not-rename", "py", [("            os.link(part, n, src_dir_fd=dfd, dst_dir_fd=dfd, follow_symlinks=False)   # never replaces a final\n",
                                "            os.rename(part, n, src_dir_fd=dfd, dst_dir_fd=dfd); os.link(n, part, src_dir_fd=dfd, dst_dir_fd=dfd)\n")]),
    ("link-eexist", "py", [('        except FileExistsError:\n            end(1, "%s/%s exists: another instance', '        except ZeroDivisionError:\n            end(1, "%s/%s exists: another instance')]),
    ("unlink-part", "py", [("        os.unlink(part, dir_fd=dfd)\n", "")]),
    ("record-before-link", "py", [(LINK, RECORD + LINK), ('            HOOK("before-record", shaf)\n' + RECORD, '            HOOK("before-record", shaf)\n')]),
    ("record-clobber", "py", [("        os.link(t, n, src_dir_fd=dfd, dst_dir_fd=dfd, follow_symlinks=False)\n",
                               "        os.rename(t, n, src_dir_fd=dfd, dst_dir_fd=dfd); os.link(n, t, src_dir_fd=dfd, dst_dir_fd=dfd)\n")]),
    ("record-eexist", "py", [('    except FileExistsError:\n        end(1, "%s/%s appeared before its link', '    except ZeroDivisionError:\n        end(1, "%s/%s appeared before its link')]),
    ("unique-part", "py", [('part, shaf = n + ".partial." + TAG, n + ".sha256"', 'part, shaf = n + ".partial", n + ".sha256"')]),
    ("unique-tmp", "py", [('t = n + ".tmp." + TAG', 't = n + ".tmp"')]),
    ("part-excl", "py", [("out = os.open(part, os.O_WRONLY | os.O_CREAT | os.O_EXCL", "out = os.open(part, os.O_WRONLY | os.O_CREAT | os.O_TRUNC")]),
    ("tmp-excl", "py", [("fd = os.open(t, os.O_WRONLY | os.O_CREAT | os.O_EXCL", "fd = os.open(t, os.O_WRONLY | os.O_CREAT | os.O_TRUNC")]),
    # clean
    ("clean-call", "py", [("        clean(dfd, n)\n", "")]),
    ("clean-sums", "py", [('    clean(dfd, SUMS_NAME, kinds=r"tmp")\n', "")]),
    ("tag-re", "py", [('TAG_RE = r"[A-Za-z0-9.-]+\\.[0-9]+"', 'TAG_RE = r".*"')]),
    ("tag-anchor", "py", [('+ TAG_RE + r"\\Z")', "+ TAG_RE)")]),
    ("clean-regular", "py", [('                end(1, "%s/%s is a leftover name but not a regular file (a human looks)" % (DEST, x))\n', "                pass\n")]),
    ("clean-enoent", "py", [("        except FileNotFoundError:\n            say(step=\"leftover-gone\"", "        except ZeroDivisionError:\n            say(step=\"leftover-gone\"")]),
    ("clean-log", "py", [('        say(step="removed-leftover"', '        0 and say(step="removed-leftover"')]),
    # resume
    ("resume-final-reg", "py", [("            if not stat.S_ISREG(os.lstat(n, dir_fd=dfd).st_mode):\n", "            if False:\n")]),
    ("resume-no-record", "py", [('            except FileNotFoundError:\n                end(1, "%s/%s exists without', '            except ZeroDivisionError:\n                end(1, "%s/%s exists without')]),
    ("resume-key", "py", [("            if rec_key != key(before[n]):", "            if False:")]),
    ("resume-compare", "py", [("            if got != want or got_n != size:", "            if False:")]),
    ("record-lstat", "py", [("    if not stat.S_ISREG(os.lstat(n, dir_fd=dfd).st_mode):      # before the open", "    if False:      # before the open")]),
    ("record-nofollow", "py", [("        fd = os.open(n, os.O_RDONLY | os.O_NOFOLLOW, dir_fd=dfd)\n    except OSError as e:", "        fd = os.open(n, os.O_RDONLY, dir_fd=dfd)\n    except OSError as e:")]),
    ("record-fstat", "py", [('        if not stat.S_ISREG(os.fstat(fd).st_mode):\n            end(1, "%s/%s is not a regular file (a human looks)" % (DEST, n))\n        raw', "        raw")]),
    ("record-cap", "py", [("    if len(raw) > cap:\n", "    if False:\n")]),
    ("record-format", "py", [("    if not ok:\n", "    if False:\n")]),
    ("record-two-lines", "py", [("ok = len(lines) == 2 and", "ok = len(lines) >= 1 and")]),
    ("end-key", "py", [('        if key(s) != key(before[n]):\n            end(1, "%s changed after the copy" % n)', '        if False:\n            end(1, "%s changed after the copy" % n)')]),
    ("sums-compare", "py", [("        if read_small(dfd, SUMS_NAME, cap=1 << 20) != text.encode():", "        if False:")]),
    ("source-after-log", "py", [('        say(step="source-after"', '        0 and say(step="source-after"')]),
    # the wrapper
    ("oserror-rc9", "py", [('rc, msg = 9, "%s: %s" % (type(e).__name__, e)', 'rc, msg = 1, "%s: %s" % (type(e).__name__, e)')]),
    ("wrapper-oserror", "py", [('    except OSError as e:\n        rc, msg = 9, "%s: %s" % (type(e).__name__, e)   # 9 if nothing was written, else 1 (below)\n', "")]),
    ("wrapper-brokenpipe", "py", [("    except BrokenPipeError:\n        os._exit(1)                        # the ssh pipe", "    except ZeroDivisionError:\n        os._exit(1)                        # the ssh pipe")]),
    ("wrote-escalate", "py", [("if rc == 9 and WROTE[0]:", "if False:")]),
    ("lock-created", "py", [("        lk = os.open(LOCK_NAME, os.O_RDWR | os.O_NOFOLLOW, dir_fd=dfd)\n", "        lk = os.open(LOCK_NAME, os.O_RDWR | os.O_NOFOLLOW, dir_fd=dfd); WROTE[0] = True\n")]),
    ("pid-start", "py", [('say(step="start", host=os.uname()[1], pid=os.getpid(),', 'say(step="start", host=os.uname()[1],')]),
    # the live block
    ("live-uid", "py", [("UID = os.getuid()", "UID = 0")]),
    ("live-progress", "py", [("PROGRESS_EVERY = 256 << 20", "PROGRESS_EVERY = 2 << 30")]),
    ("live-hook", "py", [("\nHOOK = None", "\nHOOK = print")]),
    ("live-row", "py", [("('cv.npz', 2163648810, 1784034785000000000, 1784034785000000000),", "('cv.npz', 2163648810, 1784034785000000000, 1784034785000000001),")]),
    # the launcher
    ("go-sha", "sh", [('[ "${l%% *}" = "$GOSHA" ] ||', "true ||")]),
    ("script-sha", "sh", [('[ "${s%% *}" = "$SCRIPT_SHA" ] ||', "true ||")]),
    ("ac", "sh", [('*) echo "REFUSED: not on AC power"; exit 3 ;;', "*) : ;;")]),
    ("window-lock", "sh", [('/usr/bin/grep -qx "token=$TOKEN" "$LOCK" ||', "true ||")]),
    ("cert-9000", "sh", [('[ "$left" -ge 9000 ]', '[ "$left" -ge 1800 ]')]),
    ("check-only", "sh", [('[ "$FLAG" = --check-only ] && { echo "check-only: no connect made"; exit 0; }', ":")]),
    ("rcmd-nice", "sh", [("LC_ALL=C nice -n 19 /global", "LC_ALL=C /global")]),
]
SURVIVORS = {
    "pass1-reg": "redundant by construction: a non-regular source (a symlink, a directory) has an lstat size, mtime_ns and ctime_ns of its own, which the pinned row's checks beside it refuse (the test's symlink case still refuses rc 9)",
    "srcdir-isdir": "redundant by construction: SRC_DIR as a symlink fails its own realpath check beside it; as a regular file, every pass-1 lstat of SRC_DIR/<name> fails (ENOTDIR) and is rc 9 with nothing written",
    "dest-owner": "the test cannot make a directory owned by another user; the descriptor check after the open also compares the owner with UID (a backstop to a backstop); mutant dest-dir, the type check beside it, is killed",
    "dfd-identity": "a swap of DEST between its lstat and its O_DIRECTORY|O_NOFOLLOW open cannot be timed in a test; O_NOFOLLOW still refuses a symlink there",
    "atime-changed-flag": "redundant by construction: read_noatime sets atime_changed to after != before, and the checks beside it require before == pass 1 and after == pass 1, so atime_changed cannot be true when both pass",
    "read-entry": "a backstop: read_noatime raises (and the run stops) whenever it records an error, and READS[-1] is the entry it appended for this path; a mismatch cannot be made without changing the carried code",
    "wrote-size": "a backstop: read_noatime refuses a read whose byte count differs from the lstat size (and the size is pinned in pass 1), and the sink writes every block it is given; a short write is caught by the CFS verify (mutant verify is killed)",
    "fsync": "durability on a crash of the node is not observable in a local test; the CFS re-read and hash after the copy is the check that the bytes are there",
    "write-all-loop": "a short write to a regular local file does not happen, so a loop that drops the remainder writes the same bytes in the test; on CFS a short write would be caught by the re-read and sha256 compare (mutant verify is killed)",
    "hash-reg": "a backstop: hash_at opens O_NOFOLLOW (a symlink is ELOOP) only a final already lstat'ed as regular (mutant resume-final-reg is killed) or the partial this process just created O_EXCL; a swap between lstat and open cannot be timed in a test",
    "unique-tmp": "visible only after a crash inside new_small, between its temp's creation and its unlink: the untagged temp then stops the rerun at clean (rc 1, a human looks), which is fail-closed; with no crash the temp is linked and unlinked in the same call. O_EXCL keeps two instances from sharing one temp",
    "part-excl": "unreachable by construction: the partial name carries this process's host and pid, and the clean before each file removes every tag-valid leftover by exact name (or refuses any other), so no file of that name can exist at the open; O_EXCL is the guard if that ever changes (mutants unique-part and clean-call are killed)",
    "tmp-excl": "unreachable by construction, as part-excl: the record and SOURCE.SHA256SUMS temp names carry the host and pid and their tag-valid leftovers are cleaned first (mutants clean-call and clean-sums are killed)",
    "record-nofollow": "a backstop: the lstat S_ISREG check before the open refuses a symlink, FIFO or directory record first (mutant record-lstat is killed); O_NOFOLLOW and the fstat check after the open close a swap between that lstat and the open, which cannot be timed in a test",
    "record-fstat": "a backstop, as record-nofollow",
    "wrapper-brokenpipe": "mutual backstop: BrokenPipeError is an OSError, so without its own clause the OSError clause takes it, and the FAIL print then raises BrokenPipeError again into the print guard's os._exit(rc or 1): the same rc 1 and the same files (the broken-pipe cases pass either way)",
}


def run_test(py, sh):
    r = subprocess.run(["/usr/bin/python3", "-I", "-B", TEST, py, sh], capture_output=True, text=True, timeout=1800)
    last = (r.stdout.strip().splitlines() or ["(no output)"])[-2:]
    return r.returncode, " | ".join(last)


def main():
    src = {"py": open(PY).read(), "sh": open(SH).read()}
    pysha = hashlib.sha256(src["py"].encode()).hexdigest()
    if "SCRIPT_SHA=%s\n" % pysha not in src["sh"]:
        print("the launcher does not pin this script's sha256: pin it first"); sys.exit(2)
    d = tempfile.mkdtemp(prefix="cfs3-mut-")
    killed, survived, bad = [], [], []
    try:
        def place(sub, py_text, sh_text):
            dd = os.path.join(d, sub); os.makedirs(dd)
            p, s = os.path.join(dd, "cfs_set3_copy.py"), os.path.join(dd, "connect_cfs_set3.sh")
            open(p, "w").write(py_text); open(s, "w").write(sh_text)
            return p, s
        p, s = place("baseline", src["py"], src["sh"])
        rc, tail = run_test(p, s)
        print("baseline: rc %d :: %s" % (rc, tail), flush=True)
        if rc != 0:
            print("BASELINE FAILED: no mutant run"); sys.exit(2)
        for name, f, subs in MUTANTS:
            t = dict(src)
            miss = [old for old, _ in subs if src[f].count(old) != 1]
            for old, new in ([] if miss else subs):
                t[f] = t[f].replace(old, new)
            if miss or t[f] == src[f]:
                bad.append(name); print("MUTANT %s: a target does not occur exactly once (not applied)" % name, flush=True); continue
            if f == "py":
                t["sh"] = src["sh"].replace(pysha, hashlib.sha256(t["py"].encode()).hexdigest())
            p, s = place("m-" + name, t["py"], t["sh"])
            rc, tail = run_test(p, s)
            k = rc != 0
            (killed if k else survived).append(name)
            print("MUTANT %-22s %s :: %s" % (name, "KILLED" if k else "SURVIVED", tail), flush=True)
    finally:
        shutil.rmtree(d, ignore_errors=True)
    und = [n for n in survived if n not in SURVIVORS]
    stale = [n for n in SURVIVORS if n not in survived]
    print("%d mutants: %d killed, %d survived (%d declared), %d not applied" % (len(MUTANTS), len(killed), len(survived), len(survived) - len(und), len(bad)))
    for n in survived:
        print("  survivor %s: %s" % (n, SURVIVORS.get(n, "UNDECLARED")))
    for n in stale:
        print("  declared survivor %s was KILLED (or not applied): remove its declaration" % n)
    ok = not und and not bad and not stale
    print("MUTANTS OK" if ok else "MUTANTS NOT OK")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
