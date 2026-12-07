"""Tests of cov2d_peta_hpss.sh against a fake ssh / hsi / hpssquota / GNU tar. No network, no NERSC.

The script under test is a copy in which only two blocks are rewritten: the environment-bound block (SSH .. PMSET) and,
for the synthetic cases, the members-and-records block (C_REC .. MEMBERS). Every other byte is the original's
(checked). The synthetic cases use small member files and records committed in a temporary git repository.
Real-input checks:
- static: the REAL members block against the real committed records at its C_REC (blob pins, one record line per
  member with the same sha256) and against the 17 real files (regular, size, sha256), read in place and never changed;
- one end-to-end run of the unmodified members block against clones (cp -c, copy-on-write) of the 17 real files,
  unless PETA_TEST_REAL=0 (the mutant runner sets it; that run writes about 2.5 GB of temporary files).
usage: /usr/bin/python3 -I -B test_cov2d_peta_hpss.py [script]   (exit 0 = all pass)"""
import hashlib, os, re, shutil, subprocess, sys, tempfile, time

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(HERE, "cov2d_peta_hpss.sh")
REAL_SRC = "/Users/josephbailey/ibucov-data/connects"
REAL_REPO = "/Users/josephbailey/local-research/MINERvA-OmniFold"
H = "/home/j/josephrb/ibucovf-peta-records-20261201"
R = "ibucovf-peta-records-20261130-20261201"
ENV_START, ENV_END = "# --- environment-bound constants (the test rewrites only this block)\n", "# --- end of the block\n"
MEM_START = "# --- members and records (the test's synthetic cases rewrite only this block; its static check reads the real one)\n"
MEM_END = "# --- end of the members block\n"
REAL = os.environ.get("PETA_TEST_REAL", "1") != "0"

FAKE_SSH = r'''#!/usr/bin/python3 -I
import os, subprocess, sys
a = sys.argv[1:]
with open(os.environ["FAKE_LOG"], "a") as f: f.write(" ".join(a) + "\n")
i = 0
while i < len(a) and a[i].startswith("-"):
    i += 2 if a[i] == "-o" else 1
host, cmd = a[i], " ".join(a[i + 1:])
assert host == "saul.nersc.gov", host
env = dict(os.environ); env["PATH"] = os.environ["FAKE_BIN"] + ":/usr/bin:/bin:/usr/sbin:/sbin"
sys.exit(subprocess.call(["/bin/bash", "-c", cmd], env=env))
'''

FAKE_HSI = r'''#!/usr/bin/python3 -I
import os, shlex, shutil, stat, sys
root, mode = os.environ["FAKE_HPSS"], os.environ.get("FAKE_MODE", "")
a = sys.argv[1:]
if a and a[0] == "-q": a = a[1:]
w = shlex.split(" ".join(a))
p = lambda x: os.path.join(root, x.lstrip("/"))
op = w[0]
if op != "put":
    sys.stdin.buffer.read()   # the worst case: every non-put verb drains its stdin
if op == "mkdir":
    os.makedirs(p(w[-1]), exist_ok=True)
elif op == "ls":
    d = p(w[-1])
    if os.path.isdir(d):
        print(w[-1] + ":")
        for n in sorted(os.listdir(d)):
            print("-rw-r-----    1 josephrb  josephrb  %d Dec  7 10:11 %s" % (os.path.getsize(os.path.join(d, n)), n))
    elif os.path.isfile(d):
        if mode == "ls-missing": sys.exit(0)
        print("-rw-r-----    1 josephrb  josephrb  %d Dec  7 10:11 %s" % (os.path.getsize(d) + (1 if mode == "ls-size" else 0), os.path.basename(d)))
    else:
        sys.exit("no such path")
elif op == "put":
    dst = p(w[3])
    if mode == "put-fail" and not dst.endswith("put-pilot"): sys.exit(72)
    with open(dst, "wb") as f:
        shutil.copyfileobj(sys.stdin.buffer, f, 1 << 20)
elif op == "get":
    src = p(w[3])
    if mode in ("pilot-bad", "get-corrupt"):
        data = open(src, "rb").read()
        if mode == "pilot-bad" and src.endswith("put-pilot"): data += b"x"
        if mode == "get-corrupt" and src.endswith(".part"): data = data[:-1] + bytes([data[-1] ^ 1])
        sys.stdout.buffer.write(data)
    else:
        with open(src, "rb") as f:
            shutil.copyfileobj(f, sys.stdout.buffer, 1 << 20)
        # get-rc: the bytes arrive whole but hsi fails, in the read-back only (the tvf step's stdout is a pipe)
        if mode == "get-rc" and src.endswith(".part") and not stat.S_ISFIFO(os.fstat(1).st_mode): sys.exit(3)
elif op == "rm":
    os.remove(p(w[1]))
elif op == "hashcreate":
    if mode == "hashcreate-fail": sys.exit(1)
elif op == "hashverify":
    if mode == "hashverify-fail": sys.exit(1)
elif op == "mv":
    if mode == "mv-fail": sys.exit(1)
    os.rename(p(w[1]), p(w[2]))
else:
    sys.exit("fake hsi: unknown %r" % w)
'''

FAKE_QUOTA = r'''#!/bin/bash
cat > /dev/null   # drains its stdin (the worst case)
if [ "${FAKE_MODE:-}" = quota-after-fail ] && [ -e "$FAKE_HPSS/home/j/josephrb/ibucovf-peta-records-20261201/ibucovf-peta-records-20261130-20261201.tar" ]; then exit 1; fi
u=${FAKE_USED:-464.00GiB}
echo "| User | ..."
echo "| josephrb usage on HPSS charged to m3246 |  $u |   512.00GiB |          90.6% |          - |           - |              - |"
'''

FAKE_TAR = r'''#!/usr/bin/python3 -I
import os, sys, tarfile, time
mode = os.environ.get("FAKE_MODE", "")
if sys.argv[1:] == ["--version"]:
    sys.stdin.buffer.read()   # drains its stdin (the worst case)
    print("bsdtar 3.5.3 - libarchive" if mode == "not-gnu" else "tar (GNU tar) 1.34"); sys.exit(0)
assert sys.argv[1:] == ["-tvf", "-"], sys.argv
with tarfile.open(fileobj=sys.stdin.buffer, mode="r|") as t:
    for m in t:
        size = m.size + (1 if mode == "tvf-size" else 0)
        print("-rw-r--r-- 0/0 %d %s %s" % (size, time.strftime("%Y-%m-%d %H:%M", time.gmtime(m.mtime)), m.name))
'''

FAKE_PMSET = r'''#!/bin/bash
if [ "${FAKE_MODE:-}" = battery ]; then echo "Now drawing from 'Battery Power'"; else echo "Now drawing from 'AC Power'"; fi
'''

# the synthetic members: (path below SRC, bytes, record, the record's name); two share their bytes, as the real ones do
SYN = [("mf-20261130/out.tar", b"T" * 3000 + b"tar", "M", "./out.tar"),
       ("mf-20261130/out/a.manifest", b"manifest rows\n" * 50, "M", "./out/a.manifest"),
       ("mf-20261130/out/a.manifest.twin", b"manifest rows\n" * 50, "M", "./out/a.manifest.twin"),
       ("rf-20261201/out/removal.log", b"removed x\n" * 80, "F", "out/removal.log"),
       ("rs-20261201/removal-list.tsv", b"f\t1\tpath\n" * 40, "S", "removal-list.tsv")]
RB = "docs/rec"
RECP = {"M": RB + "/m/ALL-FILES.sha256", "F": RB + "/f/ALL-FILES.sha256", "S": RB + "/s/remote-sha.txt"}


def wr(path, text, mode=0o755):
    with open(path, "w") as f: f.write(text)
    os.chmod(path, mode)


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def git(repo, *a):
    return subprocess.run(["git", "-C", repo] + list(a), capture_output=True, text=True, check=True).stdout.strip()


def make_repo(base, rec_override=None):
    """A git repo with the three synthetic records at one commit; returns (repo, commit, {k: blob})."""
    repo = os.path.join(base, "repo-%d" % len(os.listdir(base))); os.makedirs(repo)
    git(repo, "init", "-q")
    lines = {"M": ["e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855  ./check.txt"],
             "F": ["e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855  check.txt"],
             "S": ["e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855  code.txt"]}
    for path, data, k, ent in SYN:
        lines[k].append("%s  %s" % (hashlib.sha256(data).hexdigest(), ent))
    if rec_override:
        rec_override(lines)
    for k, p in RECP.items():
        full = os.path.join(repo, p); os.makedirs(os.path.dirname(full), exist_ok=True)
        open(full, "w").write("\n".join(sorted(lines[k], key=lambda l: l.split("  ")[1])) + "\n")
    git(repo, "add", "-A")
    git(repo, "-c", "user.name=t", "-c", "user.email=t@t.invalid", "commit", "-q", "-m", "records")
    c = git(repo, "rev-parse", "HEAD")
    return repo, c, {k: git(repo, "rev-parse", "%s:%s" % (c, p)) for k, p in RECP.items()}


def syn_block(c, blobs, members=None, n=None, total=None):
    rows = members if members is not None else ["%s %d %s %s %s" % (p, len(d), hashlib.sha256(d).hexdigest(), k, e)
                                                for p, d, k, e in SYN]
    return ("C_REC=%s\nRB=%s\nREC_M=$RB/m/ALL-FILES.sha256\nBLOB_M=%s\nREC_F=$RB/f/ALL-FILES.sha256\nBLOB_F=%s\n"
            "REC_S=$RB/s/remote-sha.txt\nBLOB_S=%s\nN_MEMBERS=%d\nTOTAL=%d\n"
            "# <path below SRC> <size> <sha256> <record M|F|S> <the record's name for it>\nMEMBERS='%s'\n"
            % (c, RB, blobs["M"], blobs["F"], blobs["S"], len(SYN) if n is None else n,
               sum(len(d) for _, d, _, _ in SYN) if total is None else total, "\n".join(rows)))


class Env:
    def __init__(self, base, certs, case, repo, block, real_src=None):
        self.d = os.path.join(base, case); os.makedirs(self.d)
        self.bin = os.path.join(self.d, "bin"); os.makedirs(self.bin)
        for n, t in (("ssh", FAKE_SSH), ("hsi", FAKE_HSI), ("hpssquota", FAKE_QUOTA), ("tar", FAKE_TAR), ("pmset", FAKE_PMSET)):
            wr(os.path.join(self.bin, n), t)
        self.src = os.path.join(self.d, "src"); os.makedirs(self.src)
        if real_src is None:
            for p, data, _, _ in SYN:
                f = os.path.join(self.src, p); os.makedirs(os.path.dirname(f), exist_ok=True)
                open(f, "wb").write(data); os.utime(f, (1796000000, 1796000000))
        else:
            for p in real_src:   # copy-on-write clones of the real files; the originals are only read
                f = os.path.join(self.src, p); os.makedirs(os.path.dirname(f), exist_ok=True)
                subprocess.run(["/bin/cp", "-c", "-p", os.path.join(REAL_SRC, p), f], check=True)
        self.hpss = os.path.join(self.d, "hpss"); os.makedirs(self.hpss)
        self.out = os.path.join(self.d, "out")
        self.lock = os.path.join(self.d, "window.lock")
        self.log = os.path.join(self.d, "ssh.log"); open(self.log, "w").close()
        self.script = os.path.join(self.d, "cov2d_peta_hpss.sh")
        self.cert = certs["good"]
        self.repo, self.block = repo, block

    def build(self):
        s = open(SCRIPT).read()
        a = s.index(ENV_START) + len(ENV_START); b = s.index(ENV_END)
        env = ("SSH=%s/ssh\nSRC=%s\nOUTROOT=%s\nLOCK=%s\nCERT=%s\nREPO=%s\nPMSET=%s/pmset\n"
               % (self.bin, self.src, self.out, self.lock, self.cert, self.repo, self.bin))
        t = s[:a] + env + s[b:]
        if self.block is not None:
            c = t.index(MEM_START) + len(MEM_START); d = t.index(MEM_END)
            t = t[:c] + self.block + t[d:]
        rest = lambda x: x[x.index(MEM_END):]
        assert t[:a] == s[:a] and t[t.index(ENV_END):t.index(MEM_START)] == s[s.index(ENV_END):s.index(MEM_START)] \
            and rest(t) == rest(s)
        wr(self.script, t)
        return sha(self.script)

    def run(self, token="ACK-COV2D-PETA-TEST", lock=True, gosha=None, mode="", extra=(), env=None):
        g = self.build()
        if lock:
            wr(self.lock, "token=%s\nlane=test\n" % token, 0o600)
        e = {"PATH": "/usr/bin:/bin:/usr/sbin:/sbin", "HOME": self.d, "FAKE_LOG": self.log, "FAKE_BIN": self.bin,
             "FAKE_HPSS": self.hpss, "FAKE_MODE": mode}
        e.update(env or {})
        r = subprocess.run(["/bin/bash", self.script, gosha or g, token] + list(extra), capture_output=True, text=True,
                           env=e, timeout=1800)
        return r.returncode, r.stdout + r.stderr

    def calls(self):
        return [l for l in open(self.log).read().splitlines() if l.strip()]

    def hfiles(self):
        d = os.path.join(self.hpss, H.lstrip("/"))
        return sorted(os.listdir(d)) if os.path.isdir(d) else []

    def outdir(self):
        if not os.path.isdir(self.out): return None
        x = os.listdir(self.out)
        return os.path.join(self.out, x[0]) if len(x) == 1 else None


def make_certs(base):
    d = os.path.join(base, "certs"); os.makedirs(d)
    subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", os.path.join(d, "ca")], check=True)
    subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", os.path.join(d, "k")], check=True)
    out = {}
    for name, v in (("good", "-5m:+3h"), ("short", "-5m:+10m"), ("under-hour", "-5m:+50m"), ("under-floor", "-5m:+2h")):
        shutil.copy(os.path.join(d, "k.pub"), os.path.join(d, name + ".pub"))
        subprocess.run(["ssh-keygen", "-q", "-s", os.path.join(d, "ca"), "-I", "t", "-n", "josephrb", "-V", v,
                        os.path.join(d, name + ".pub")], check=True)
        out[name] = os.path.join(d, name + "-cert.pub")
    return out


def real_block():
    s = open(SCRIPT).read()
    blk = s[s.index(MEM_START) + len(MEM_START):s.index(MEM_END)]
    v = dict(re.findall(r"^(C_REC|RB|BLOB_M|BLOB_F|BLOB_S|N_MEMBERS|TOTAL)=(\S+)$", blk, re.M))
    recs = dict(re.findall(r"^REC_([MFS])=\$RB/(\S+)$", blk, re.M))
    rows = [l.split(" ") for l in re.search(r"^MEMBERS='(.*?)'$", blk, re.M | re.S).group(1).splitlines()]
    return v, recs, rows


def main():
    base = tempfile.mkdtemp(prefix="peta-test-")
    results = []
    def check(name, cond, detail=""):
        results.append((name, bool(cond)))
        print(("PASS " if cond else "FAIL ") + name + ("" if cond else " :: " + str(detail)[-1500:]))
    try:
        # --- static: the real members block against the real records and the real files
        v, recs, rows = real_block()
        check("real block: 17 rows of 5 fields, N_MEMBERS 17, TOTAL 1221190522 = the sum of the sizes",
              len(rows) == 17 and all(len(r) == 5 for r in rows) and v["N_MEMBERS"] == "17" and v["TOTAL"] == "1221190522"
              and sum(int(r[1]) for r in rows) == 1221190522, rows)
        blobs_ok, rec_txt = True, {}
        for k in "MFS":
            p = "%s/%s" % (v["RB"], recs[k])
            b = subprocess.run(["git", "-C", REAL_REPO, "rev-parse", "%s:%s" % (v["C_REC"], p)], capture_output=True, text=True).stdout.strip()
            blobs_ok &= b == v["BLOB_" + k]
            rec_txt[k] = subprocess.run(["git", "-C", REAL_REPO, "show", "%s:%s" % (v["C_REC"], p)], capture_output=True, text=True).stdout
        check("real block: the three blob pins are the committed records at C_REC", blobs_ok, v)
        miss = [r[0] for r in rows if [l.split("  ")[0] for l in rec_txt[r[3]].splitlines() if l.split("  ")[1:] == [r[4]]] != [r[2]]]
        check("real block: each member's sha256 is its record's one line for its name", not miss, miss)
        check("real block: the members are the three folders' paths, each once",
              len({r[0] for r in rows}) == 17 and all(r[0].split("/")[0] in ("manifest-fetch-20261130T200328Z",
              "remove-fetch-20261201T110248Z", "remove-submit-20261201T065340Z") for r in rows), rows)
        bad = []
        for r in rows:
            f = os.path.join(REAL_SRC, r[0]); st = os.lstat(f)
            if not (os.path.isfile(f) and not os.path.islink(f) and st.st_size == int(r[1]) and sha(f) == r[2]):
                bad.append(r[0])
        check("real files: each of the 17 is a regular file with the block's size and sha256 (read in place)", not bad, bad)
        allreal = sorted(os.path.relpath(os.path.join(dp, f), REAL_SRC) for top in ("manifest-fetch-20261130T200328Z",
                         "remove-fetch-20261201T110248Z", "remove-submit-20261201T065340Z")
                         for dp, _, fs in os.walk(os.path.join(REAL_SRC, top)) for f in fs)
        check("real files: the three folders hold exactly the 17 members (no file left out)", allreal == sorted(r[0] for r in rows), allreal)

        certs = make_certs(base)
        RB_ = os.path.join(base, "repos"); os.makedirs(RB_)
        repo, c, blobs = make_repo(RB_)
        n = [0]
        def env(case, block=None, repo_=None):
            n[0] += 1
            return Env(base, certs, "%02d-%s" % (n[0], case), repo_ or repo, block if block is not None else syn_block(c, blobs))
        final, part = R + ".tar", R + ".tar.part"
        names = [p for p, _, _, _ in SYN]

        e = env("happy"); rc, o = e.run(); od = e.outdir()
        check("happy: rc 0", rc == 0, o)
        check("happy: the final name only on HPSS (no part, no pilot)", e.hfiles() == [final], str(e.hfiles()))
        check("happy: the HPSS copy equals bundle.tar", od and e.hfiles() == [final] and
              sha(os.path.join(e.hpss, H.lstrip("/"), final)) == sha(os.path.join(od, "bundle.tar")), o)
        bsz = os.path.getsize(os.path.join(od, "bundle.tar")) if od else -1
        check("happy: listed with the bundle's size", "listed with %d bytes" % bsz in o, o)
        check("happy: rc.txt 0, tvf EQUAL, read-back removed", od and open(os.path.join(od, "rc.txt")).read() == "0\n"
              and "EQUAL to the bundle" in open(os.path.join(od, "tvf-check.txt")).read()
              and not os.path.exists(os.path.join(od, "readback.tar")), o)
        import tarfile
        with tarfile.open(os.path.join(od, "bundle.tar")) as t:
            mem = [(m.name, m.size, hashlib.sha256(t.extractfile(m).read()).hexdigest(), m.uid, m.gid, m.mode, m.mtime) for m in t]
        check("happy: bundle members are the members, names/order/bytes/uid/mode/mtime as stated",
              [m[0] for m in mem] == names and all(m[2] == hashlib.sha256(d).hexdigest() for m, (_, d, _, _) in zip(mem, SYN))
              and all(m[3:] == (0, 0, 0o644, 1796000000) for m in mem), str(mem))
        check("happy: 6 ssh calls (prep, put, hash, read-back, tvf, mv)", len(e.calls()) == 6, "\n".join(e.calls()))
        check("happy: the sources unchanged", all(open(os.path.join(e.src, p), "rb").read() == d for p, d, _, _ in SYN))

        e = env("check-only"); rc, o = e.run(extra=["--check-only"])
        check("check-only: rc 0, no OUT, no ssh", rc == 0 and not os.path.exists(e.out) and e.calls() == [], o)

        for name, kw in (("wrong GO sha", dict(gosha="0" * 64)), ("no window lock", dict(lock=False)),
                         ("bad token form", dict(token="ACK-cov2d-x")), ("battery", dict(mode="battery")),
                         ("usage: extra argument", dict(extra=["--bogus"]))):
            e = env(name.replace(" ", "-").replace(":", "")); rc, o = e.run(**kw)
            check(name + ": rc 9, no ssh, no OUT", rc == 9 and e.calls() == [] and not os.path.exists(e.out), o)

        e = env("lock-other-token"); e.build(); wr(e.lock, "token=ACK-COV2D-OTHER\n", 0o600)
        rc, o = e.run(lock=False)
        check("lock holds another token: rc 9, no ssh", rc == 9 and e.calls() == [], o)

        for cn in ("short", "under-hour", "under-floor"):
            e = env("cert-" + cn); e.cert = certs[cn]; rc, o = e.run()
            check("cert %s (under 9000 s): rc 9, no ssh" % cn, rc == 9 and "under 9000" in o and e.calls() == [], o)

        def rc9(name, setup=None, block=None, repo_=None, want=""):
            e = env(name.replace(" ", "-").replace("'", ""), block=block, repo_=repo_)
            if setup: setup(e)
            rc, o = e.run()
            check(name + ": rc 9, no ssh, no OUT" + (" ('%s')" % want if want else ""),
                  rc == 9 and e.calls() == [] and not os.path.exists(e.out) and want in o, o)

        def flip(e, i=0):
            p = os.path.join(e.src, SYN[i][0]); d = bytearray(open(p, "rb").read()); d[10] ^= 1; open(p, "wb").write(bytes(d))
        rc9("a member's bytes differ", flip, want="the members block says")
        rc9("a member missing", lambda e: os.remove(os.path.join(e.src, SYN[1][0])), want="not a regular file")
        def symlink_member(e):
            p = os.path.join(e.src, SYN[3][0]); keep = os.path.join(e.d, "keep"); os.rename(p, keep); os.symlink(keep, p)
        rc9("a member is a symlink", symlink_member, want="is a symlink")
        def symlink_dir(e):
            dd = os.path.join(e.src, "mf-20261130/out"); real = os.path.join(e.d, "realout"); os.rename(dd, real); os.symlink(real, dd)
        rc9("a directory on a member's path is a symlink", symlink_dir, want="is a symlink")
        def symlink_src(e):
            real = e.src + "-real"; os.rename(e.src, real); os.symlink(real, e.src)
        rc9("SRC is a symlink", symlink_src, want="is not a directory")
        def trunc(e):
            p = os.path.join(e.src, SYN[0][0]); open(p, "r+b").truncate(100)
        rc9("a member truncated", trunc, want="the members block says")

        def bad_rec(lines):
            lines["F"] = [l if not l.endswith("  out/removal.log") else "0" * 64 + "  out/removal.log" for l in lines["F"]]
        r2, c2, b2 = make_repo(RB_, bad_rec)
        rc9("a record's sha256 differs from the member", block=syn_block(c2, b2), repo_=r2, want="record F says")
        def dup_rec(lines):
            lines["M"].append(lines["M"][1])
        r3, c3, b3 = make_repo(RB_, dup_rec)
        rc9("a record has two lines for a member's name", block=syn_block(c3, b3), repo_=r3, want="rows for")
        def no_rec(lines):
            lines["S"] = [l for l in lines["S"] if not l.endswith("  removal-list.tsv")]
        r4, c4, b4 = make_repo(RB_, no_rec)
        rc9("a record has no line for a member", block=syn_block(c4, b4), repo_=r4, want="has 0 rows")
        wb = dict(blobs); wb["S"] = "0" * 40
        rc9("a blob pin differs from git", block=syn_block(c, wb), want="is blob")
        rc9("C_REC unknown to git", block=syn_block("1" * 40, blobs), want="git cannot resolve")
        rc9("N_MEMBERS differs", block=syn_block(c, blobs, n=len(SYN) + 1), want="members, not")
        rc9("TOTAL differs", block=syn_block(c, blobs, total=1), want="bytes, not")
        rows_ = ["%s %d %s %s %s" % (p, len(d), hashlib.sha256(d).hexdigest(), k, ee) for p, d, k, ee in SYN]
        rc9("a member listed twice", block=syn_block(c, blobs, members=rows_ + [rows_[0]], n=len(SYN) + 1,
            total=sum(len(d) for _, d, _, _ in SYN) + len(SYN[0][1])), want="listed twice")
        dot = list(rows_); dot[1] = dot[1].replace("mf-20261130/out/a.manifest ", "mf-20261130/out/../out/a.manifest ", 1)
        rc9("a member name with '..'", block=syn_block(c, blobs, members=dot), want="not a plain relative path")
        unk = list(rows_); unk[0] = unk[0].replace(" M ./out.tar", " X ./out.tar")
        rc9("a member's record letter unknown", block=syn_block(c, blobs, members=unk), want="unknown")
        bsz = list(rows_); p0, s0, rest = bsz[0].split(" ", 2); bsz[0] = "%s %d %s" % (p0, int(s0) + 1, rest)
        rc9("a block size differs from the file with the sha equal", block=syn_block(c, blobs, members=bsz),
            want="bytes; the members block says")

        e = env("quota-full"); rc, o = e.run(env={"FAKE_USED": "511.9999999GiB"})
        check("quota does not fit: rc 9, nothing on HPSS, 1 ssh call", rc == 9 and e.hfiles() == [] and len(e.calls()) == 1, o)
        e = env("quota-unreadable"); rc, o = e.run(env={"FAKE_USED": "lots"})
        check("quota unreadable: rc 9, nothing on HPSS", rc == 9 and e.hfiles() == [] and "cannot read" in o, o)

        for nm in (final, part, "." + R + ".put-pilot"):
            e = env("name-exists-" + nm.split(".")[-1]); d = os.path.join(e.hpss, H.lstrip("/")); os.makedirs(d)
            open(os.path.join(d, nm), "w").write("old")
            rc, o = e.run()
            check("HPSS already holds %s: rc 9, it is untouched, nothing new" % nm,
                  rc == 9 and e.hfiles() == [nm] and open(os.path.join(d, nm)).read() == "old", o)

        e = env("pilot-bad"); rc, o = e.run(mode="pilot-bad")
        check("pilot round trip differs: rc 9, pilot removed, no part", rc == 9 and e.hfiles() == [] and len(e.calls()) == 1, o)
        e = env("not-gnu-tar"); rc, o = e.run(mode="not-gnu")
        check("login tar not GNU: rc 9, no put", rc == 9 and e.hfiles() == [] and len(e.calls()) == 1, o)
        e = env("put-fail"); rc, o = e.run(mode="put-fail")
        check("put fails: rc 1, no final name, stops after the put", rc == 1 and final not in e.hfiles() and len(e.calls()) == 2, o)

        for m, what in (("hashverify-fail", "hashverify fails"), ("hashcreate-fail", "hashcreate fails"), ("get-corrupt", "read-back differs"),
                        ("get-rc", "read-back rc not 0 with whole bytes"), ("tvf-size", "tar -tvf size differs")):
            e = env(m); rc, o = e.run(mode=m); od = e.outdir()
            check(what + ": rc 1, the part stays, no rename call", rc == 1 and e.hfiles() == [part] and len(e.calls()) == 5, o)
            if m == "get-corrupt":
                check("read-back differs: readback.tar kept", od and os.path.exists(os.path.join(od, "readback.tar")), o)

        for m, what in (("ls-missing", "the final name is not listed"), ("ls-size", "the listed size differs")):
            e = env(m); rc, o = e.run(mode=m)
            check(what + " after the mv: rc 1, not reported as listed", rc == 1 and "listed with" not in o
                  and "FAILED: the rename or its listing" in o and e.hfiles() == [final], o)
        e = env("quota-after-fail"); rc, o = e.run(mode="quota-after-fail")
        check("hpssquota fails after the rename and listing: rc 1, not reported as listed",
              rc == 1 and "listed with" not in o and "FAILED: the rename or its listing" in o and e.hfiles() == [final], o)
        e = env("mv-fail"); rc, o = e.run(mode="mv-fail")
        check("mv fails: rc 1, the part stays", rc == 1 and e.hfiles() == [part] and "FAILED: the rename" in o, o)

        e = env("second-run"); rc1, _ = e.run(); n1 = len(e.calls()); time.sleep(1.2)
        rc, o = e.run()
        check("a second run after success: rc 9 at prep (one more ssh call), HPSS unchanged",
              rc1 == 0 and rc == 9 and len(e.calls()) == n1 + 1 and "already holds a name" in o and e.hfiles() == [final], o)

        # --- the unmodified script (real members block, real records) against clones of the real files
        if REAL:
            e = Env(base, certs, "%02d-real-end-to-end" % (n[0] + 1), REAL_REPO, None, real_src=[r[0] for r in rows])
            rc, o = e.run(); od = e.outdir()
            ok = rc == 0 and e.hfiles() == [final] and od is not None
            if ok:
                with tarfile.open(os.path.join(od, "bundle.tar")) as t:
                    got = [(m.name, m.size) for m in t]
                ok = got == [(r[0], int(r[1])) for r in rows] and \
                    sha(os.path.join(e.hpss, H.lstrip("/"), final)) == open(os.path.join(od, "bundle.sha256")).read().split()[0]
            check("real end to end (unmodified members block, 17 cloned real files): rc 0, the 17 in order, HPSS copy = bundle",
                  ok, o)
            shutil.rmtree(e.d, ignore_errors=True)
            check("real end to end: the 17 real files unchanged", all(sha(os.path.join(REAL_SRC, r[0])) == r[2] for r in rows))
        else:
            print("SKIP real end to end (PETA_TEST_REAL=0)")
    finally:
        shutil.rmtree(base, ignore_errors=True)
    bad = [n for n, ok in results if not ok]
    print("%d checks, %d FAIL%s" % (len(results), len(bad), "" if not bad else ": " + "; ".join(bad)))
    print("ALL PASS" if not bad else "FAILED")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
