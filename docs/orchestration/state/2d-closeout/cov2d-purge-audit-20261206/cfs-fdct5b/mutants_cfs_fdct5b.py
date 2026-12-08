"""Mutation run of the fd-ct-5b CFS copy (cfs_fdct5b_copy.py and connect_cfs_fdct5b.sh), ported from the set-1 runner:
each mutant is one exact substitution in a COPY in a temp dir (never the live tree); test_cfs_fdct5b.py, given the copies' paths, must FAIL for every mutant not
declared below. A baseline run of the unmutated copies must PASS first.
usage: REPO=<checkout holding the listing and inventory> nice -n 10 /usr/bin/python3 -I -B mutants_cfs_fdct5b.py
(exit 0 = baseline PASS, every undeclared mutant killed)"""
import os, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
PY, SH, TEST = (os.path.join(HERE, f) for f in ("cfs_fdct5b_copy.py", "connect_cfs_fdct5b.sh", "test_cfs_fdct5b.py"))

_S = open(PY).read()


def _cut(a, b):
    i = _S.index(a)
    return _S[i:_S.index(b, i) + len(b)]


LOCKFULL = _cut('    lockp = DEST + "/.cfs-fdct5b.lock"', '    say(step="lock", file=lockp)\n')
SUBFULL = _cut('    # the two subdirectories, under the lock', '            say(step="dest-subdir", dir=sd, state="created")\n')
LINKBLK = _cut("        write_small(shaf, ", "        os.unlink(part)\n")   # the record, the identity checks, the link, the unlink
_TRY = _cut("        try:\n            os.link(part, final)", "a human looks\" % final)\n")
LINK_RENAME = LINKBLK.replace(_TRY, "        os.rename(part, final)\n").replace("        os.unlink(part)\n", "")
_REC = LINKBLK.split("\n", 1)[0] + "\n"
REC_AFTER = LINKBLK[len(_REC):] + _REC                                 # the record written after the link and unlink
assert LINKBLK.count(_TRY) == 1 and LINK_RENAME != LINKBLK and _REC.startswith("        write_small(shaf, ")

MUTANTS = [  # (name, file, old, new)
    ("pass1-size", "py", "s.st_nlink != 1 or s.st_size != size or", "s.st_nlink != 1 or"),
    ("pass1-mtime", "py", " or s.st_mtime_ns != mtime:", ":"),
    ("pass1-nlink", "py", "or s.st_nlink != 1 or", "or"),
    ("pass1-reg", "py", "if not stat.S_ISREG(s.st_mode) or s.st_uid", "if s.st_uid"),
    ("pass1-uid", "py", " or s.st_uid != uid or", " or"),
    ("realpath", "py", "if os.path.realpath(p) != p:", "if False:"),
    ("dparent-dir", "py", "if not stat.S_ISDIR(dp.st_mode) or os.path", "if os.path"),
    ("dparent-realpath", "py", " or os.path.realpath(DEST_PARENT) != DEST_PARENT:", ":"),
    ("dparent-log", "py", '    dparent("before")\n', ""),
    ("dest-dir", "py", "if not stat.S_ISDIR(d.st_mode) or d.st_uid != uid:\n            end(9, \"%s exists and is not our directory\" % DEST)", "if d.st_uid != uid:\n            end(9, \"%s exists and is not our directory\" % DEST)"),
    ("dest-owner", "py", "if not stat.S_ISDIR(d.st_mode) or d.st_uid != uid:\n            end(9, \"%s exists and is not our directory\" % DEST)", "if not stat.S_ISDIR(d.st_mode):\n            end(9, \"%s exists and is not our directory\" % DEST)"),
    ("lock", "py", "        fcntl.lockf(lk, fcntl.LOCK_EX | fcntl.LOCK_NB)\n", "        pass\n"),
    ("lock-nb", "py", "fcntl.LOCK_EX | fcntl.LOCK_NB", "fcntl.LOCK_EX"),
    ("noatime-flag", "py", "fl = os.O_RDONLY | NOATIME | os.O_NOFOLLOW", "fl = os.O_RDONLY | os.O_NOFOLLOW"),
    ("open-vs-pass1", "py", "if key(f) != key(before[pl]):", "if False:"),
    ("after-key", "py", "if key(after) != key(before[pl]):", "if False:"),
    ("key-ctime", "py", "s.st_mtime_ns, s.st_ctime_ns)", "s.st_mtime_ns, 0)"),
    ("atime-count", "py", "        ATIME_MOVED[0] += 1\n", ""),
    ("atime-say", "py", '        say(step="atime-moved"', '        0 and say(step="atime-moved"'),
    ("atime-end", "py", '        atime_check(SRC_DIR + "/" + pl, before[pl], s, "end")\n', ""),
    ("record-before", "py", "uid=s.st_uid, ino=s.st_ino, dev=s.st_dev, mtime_ns=s.st_mtime_ns,\n            ctime_ns=s.st_ctime_ns, atime_ns", "uid=s.st_uid, atime_ns"),
    ("record-after", "py", '        say(step="source-after"', '        0 and say(step="source-after"'),
    ("heartbeat-copy", "py", 'say(step="progress", file=pl, phase="copy", bytes=copied); last = copied', "last = copied"),
    ("heartbeat-hash", "py", 'say(step="progress", file=os.path.relpath(p, DEST if p.startswith(DEST + "/") else SRC_DIR), phase=what, bytes=n); last = n', "last = n"),
    ("copied-size", "py", "if copied != size:", "if False:"),
    ("verify", "py", "if dst_sha != src_sha or dst_n != size:", "if False:"),
    ("resume-compare", "py", "if got != want or got_n != size:", "if False:"),
    ("resume-final-reg", "py", "            if not stat.S_ISREG(fs.st_mode):\n", "            if False:\n"),
    ("resume-no-record", "py", "            if not os.path.lexists(shaf):\n", "            if False:\n"),
    ("resume-key", "py", "if rec_key != key(before[pl]):", "if False:"),
    ("record-nofollow", "py", "fd = os.open(shaf, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)", "fd = os.open(shaf, os.O_RDONLY | os.O_NONBLOCK)"),
    ("record-reg", "py", '            end(1, "%s is not a regular file (a human looks)" % shaf)\n', "            pass\n"),
    ("record-format", "py", "    if not ok:\n", "    if False:\n"),
    ("record-two-lines", "py", "ok = len(lines) == 2 and", "ok = len(lines) >= 1 and"),
    ("hash-reg", "py", '            end(1, "%s is not a regular file" % p)\n', "            pass\n"),
    ("part-excl", "py", "out = os.open(part, os.O_WRONLY | os.O_CREAT | os.O_EXCL", "out = os.open(part, os.O_WRONLY | os.O_CREAT | os.O_TRUNC"),
    ("tmp-excl", "py", "fd = os.open(t, os.O_WRONLY | os.O_CREAT | os.O_EXCL", "fd = os.open(t, os.O_WRONLY | os.O_CREAT | os.O_TRUNC"),
    ("unique-part", "py", 'dd + "/" + n + ".partial." + TAG,', 'dd + "/" + n + ".partial",'),
    ("unique-tmp", "py", 't = p + ".tmp." + TAG', 't = p + ".tmp"'),
    ("link-not-rename", "py", LINKBLK, LINK_RENAME),
    ("link-eexist", "py", "        except FileExistsError:\n            end(1, \"%s exists: another instance", "        except ZeroDivisionError:\n            end(1, \"%s exists: another instance"),
    ("unlink-part", "py", "        os.unlink(part)\n", ""),
    ("clean-file", "py", '        clean(dd, (n + ".partial.", n + ".sha256.tmp."), exact=(n + ".partial",))\n', ""),
    ("clean-exact", "py", 'exact=(n + ".partial",))', 'exact=())'),
    ("clean-regular", "py", "                end(1, \"%s is a leftover name but not a regular file (a human looks)\" % q)\n", "                pass\n"),
    ("clean-sums", "py", '    clean(DEST, ("SOURCE.SHA256SUMS.tmp.",))\n', ""),
    ("verified-line", "py", '        say(step="verified", file=pl, sha256=src_sha)', '        0 and say(step="verified", file=pl, sha256=src_sha)'),
    ("record-lstat", "py", "    if not stat.S_ISREG(os.lstat(shaf).st_mode):       # before the open", "    if False:       # before the open"),
    ("record-cap", "py", "    if len(raw) > 4096:\n", "    if False:\n"),
    ("lock-created", "py", "        lk = os.open(lockp, os.O_RDWR | os.O_NOFOLLOW)\n", "        lk = os.open(lockp, os.O_RDWR | os.O_NOFOLLOW); WROTE[0] = True\n"),
    ("lockf-errno", "py", "        if e.errno in (errno.EAGAIN, errno.EACCES):", "        if True:"),
    ("oserror-rc9", "py", 'rc, msg = 9, "%s: %s" % (type(e).__name__, e)', 'rc, msg = 1, "%s: %s" % (type(e).__name__, e)'),
    ("pid-start", "py", 'say(step="start", host=os.uname()[1], pid=os.getpid(),', 'say(step="start", host=os.uname()[1],'),
    ("final-lstat", "py", "if key(s) != key(before[pl]):", "if False:"),
    ("record-after-link", "py", LINKBLK, REC_AFTER),
    ("write-all-loop", "py", "k = os.write(fd, v); v = v[k:]", "os.write(fd, v); v = v[len(v):]"),
    ("wrapper-oserror", "py", '    except OSError as e:\n        rc, msg = 9, "%s: %s" % (type(e).__name__, e)   # 9 if nothing was written, else 1 (below)\n', ""),
    ("wrapper-brokenpipe", "py", "    except BrokenPipeError:\n        os._exit(1)                        # the ssh pipe", "    except ZeroDivisionError:\n        os._exit(1)                        # the ssh pipe"),
    ("wrote-escalate", "py", "if rc == 9 and WROTE[0]:", "if False:"),
    ("fsync", "py", "                os.fsync(out)\n", ""),
    ("live-uid", "py", "UID = os.getuid()          #", "UID = 0                    #"),
    ("live-progress", "py", "PROGRESS_EVERY = 256 << 20  #", "PROGRESS_EVERY = 2 << 30   #"),
    ("go-sha", "sh", '[ "${l%% *}" = "$GOSHA" ] ||', "true ||"),
    ("script-sha", "sh", '[ "${s%% *}" = "$SCRIPT_SHA" ] ||', "true ||"),
    ("ac", "sh", '*) echo "REFUSED: not on AC power"; exit 3 ;;', "*) : ;;"),
    ("window-lock", "sh", '/usr/bin/grep -qx "token=$TOKEN" "$LOCK" ||', "true ||"),
    ("cert-5400", "sh", '[ "$left" -ge 5400 ]', '[ "$left" -ge 1800 ]'),
    ("check-only", "sh", '[ "$FLAG" = --check-only ] && { echo "check-only: no connect made"; exit 0; }', ":"),
    ("rcmd-nice", "sh", "LC_ALL=C nice -n 19 /global", "LC_ALL=C /global"),
    # B only: the committed pin, the two subdirectories, the cap and the shape of FILES, the launcher's wall
    ("pin-copy", "py", "        if src_sha != pin:\n", "        if False:\n"),
    ("pin-resume", "py", "            if want != pin:\n", "            if False:\n"),
    ("subdir-type", "py", "            if not stat.S_ISDIR(d.st_mode) or d.st_uid != uid:\n                end(9, \"%s exists and is not our directory\" % q)\n", "            if d.st_uid != uid:\n                end(9, \"%s exists and is not our directory\" % q)\n"),
    ("subdir-check-first", "py", "                end(9, \"%s exists and is not our directory\" % q)\n    for sd in SUBDIRS:\n        q = DEST + \"/\" + sd\n        if not os.path.lexists(q):\n", "                end(9, \"%s exists and is not our directory\" % q)\n        if not os.path.lexists(q):\n"),
    ("subdir-mkdir", "py", "            os.mkdir(q, 0o750); WROTE[0] = True\n            say(step=\"dest-subdir\"", "            WROTE[0] = True\n            say(step=\"dest-subdir\""),
    ("subdir-before-lock", "py", LOCKFULL + SUBFULL, SUBFULL + LOCKFULL),
    ("cap", "py", "== TOTAL <= CAP and", "== TOTAL and"),
    ("cap-value", "py", "CAP = 40 * 10 ** 9", "CAP = 50 * 10 ** 9"),
    ("twenty", "py", " and len(FILES) == 20 and", " and"),
    ("unique-rels", "py", " and len(set(f[0] for f in FILES)) == 20\n", "\n"),
    ("rel-one-slash", "py", "assert all(f[0].count(\"/\") == 1 and ", "assert all("),
    ("rel-subdir", "py", " and f[0].split(\"/\")[0] in SUBDIRS", ""),
    ("rel-dotdot", "py", 'not in ("", ".", "..")', 'not in ("", ".")'),
    ("pin-hex", "py", " and all(c in \"0123456789abcdef\" for c in f[3])", ""),
    ("pass1-mtime-seconds", "py", " or s.st_mtime_ns != mtime:", " or s.st_mtime_ns // 10 ** 9 != mtime // 10 ** 9:"),
    ("done-files", "py", 'end(0, "files=20 bytes=%d', 'end(0, "files=19 bytes=%d'),
    ("sums-relpath", "py", '"".join("%s  %s\\n" % (sums[pl], pl) for pl', '"".join("%s  %s\\n" % (sums[pl], name(pl)) for pl'),
    ("wall-3900", "sh", "alarm 3900; exec", "alarm 7500; exec"),
    ("rcmd-timeout", "sh", "timeout -k 10 3600 env", "timeout -k 10 7200 env"),
    # rev 2 (the codex-school read)
    ("sidecar-names", "py", "assert all(not f[0].split(\"/\")[1].endswith(\".sha256\") and", "assert True or all(not f[0].split(\"/\")[1].endswith(\".sha256\") and"),
    ("grow-bound", "py", "                    if copied + len(b) > size:      # never write past the pin", "                    if False:      # never write past the pin"),
    ("part-id-before-link", "py", "        if (q.st_dev, q.st_ino) != pkey or not stat.S_ISREG(q.st_mode):\n", "        if False:\n"),
    ("part-id-after-link", "py", "        if (q.st_dev, q.st_ino) != pkey:\n", "        if False:\n"),
    ("resume-fresh", "py", "            if key(os.lstat(src)) != key(before[pl]):\n", "            if False:\n"),
    ("final-nlink", "py", "            if fs.st_nlink != 1:\n", "            if False:\n"),
    ("record-nlink", "py", "            if stat.S_ISREG(rs.st_mode) and rs.st_nlink != 1:\n", "            if False:\n"),
    ("nonblock-src", "py", "fl = os.O_RDONLY | NOATIME | os.O_NOFOLLOW | os.O_NONBLOCK", "fl = os.O_RDONLY | NOATIME | os.O_NOFOLLOW"),
    ("nonblock-hash", "py", "    fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)\n", "    fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW)\n"),
    ("nonblock-record", "py", "fd = os.open(shaf, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)", "fd = os.open(shaf, os.O_RDONLY | os.O_NOFOLLOW)"),
    ("snapshot-sent", "sh", 'saul.nersc.gov "$RCMD" < "$SNAP"', 'saul.nersc.gov "$RCMD" < "$SCRIPT"'),
    ("snapshot-hashed", "sh", 's=$(shasum -a 256 "$SNAP")', 's=$(shasum -a 256 "$SCRIPT")'),
    ("snapshot-removed", "sh", "trap 'rm -f -- \"$SNAP\"' EXIT\n", ""),
    ("ssh-proxyjump", "sh", "-o ProxyJump=none -o ProxyCommand=none ", "-o ProxyCommand=none "),
    ("ssh-proxycommand", "sh", "-o ProxyJump=none -o ProxyCommand=none ", "-o ProxyJump=none "),
    ("ssh-agent", "sh", " -o ForwardAgent=no", ""),
    ("ssh-cert", "sh", ' -o CertificateFile="$CERT"', ""),
]
SURVIVORS = {
    'part-id-after-link': "a backstop: the partial's identity is checked just before the link (mutant part-id-before-link is killed), so the final can differ only by a swap between that lstat and the link, which cannot be timed in a test",
    'nonblock-src': "a backstop: a source FIFO is refused by pass 1's lstat (regular, nlink 1) and by the fstat key check after the open; O_NONBLOCK only keeps the open from blocking if a FIFO is swapped in between them, which cannot be timed in a test",
    'nonblock-hash': "a backstop: hash_file opens a final already lstat'ed as regular, or this process's own new partial; O_NONBLOCK only keeps the open from blocking on a FIFO swapped in after that lstat (fstat then refuses it), which cannot be timed in a test",
    'nonblock-record': "a backstop: a static FIFO record is refused by the lstat before the open (the test's FIFO case); O_NONBLOCK only keeps the open from blocking on a FIFO swapped in after that lstat, which cannot be timed in a test",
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
    d = tempfile.mkdtemp(prefix="cfsb-mut-")
    killed, survived, bad = [], [], []
    try:
        def place(sub, py_text, sh_text):
            dd = os.path.join(d, sub); os.makedirs(dd)
            p, s = os.path.join(dd, "cfs_fdct5b_copy.py"), os.path.join(dd, "connect_cfs_fdct5b.sh")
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
            try:
                if f == "py":
                    compile(t["py"], "m-" + name, "exec")
                elif subprocess.run(["/bin/bash", "-n"], input=t["sh"], text=True, capture_output=True).returncode != 0:
                    raise SyntaxError("bash -n")
            except SyntaxError as e:
                bad.append(name); print("MUTANT %s: not valid code (%s): not counted" % (name, e), flush=True); continue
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
