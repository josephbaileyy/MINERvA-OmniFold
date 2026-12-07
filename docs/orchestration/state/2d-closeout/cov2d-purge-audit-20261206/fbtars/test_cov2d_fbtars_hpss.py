"""Tests of cov2d_fbtars_hpss.sh against a fake ssh / hsi / hpssquota / GNU tar. No network, no NERSC.

The script under test is a copy whose environment-bound block (SSH .. PMSET) is rewritten; every other byte is the
original's (checked). The 4 real tars are copied ONCE into a fixture dir (the originals are only read) and hard-linked
from there into each case; a case that corrupts a member copies it first.
usage: /usr/bin/python3 -I -B test_cov2d_fbtars_hpss.py [script]   (exit 0 = all pass)"""
import hashlib, os, shutil, stat, subprocess, sys, tempfile, time

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(HERE, "cov2d_fbtars_hpss.sh")
REAL_SRC = "/Users/josephbailey/ibucov-data/connects/fetch-bulk-20261206T235621Z/tar"
JIDS = ["62744020", "62744027", "62744035", "62744044"]
H = "/home/j/josephrb/ibucovf-fetchbulk-tars-20261206"
R = "fetch-bulk-tars-20261206T235621Z"
BLOCK_START, BLOCK_END = "# --- environment-bound constants (the test rewrites only this block)\n", "# --- end of the block\n"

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
import os, shlex, shutil, sys
root, mode = os.environ["FAKE_HPSS"], os.environ.get("FAKE_MODE", "")
a = sys.argv[1:]
if a and a[0] == "-q": a = a[1:]
w = shlex.split(" ".join(a))
p = lambda x: os.path.join(root, x.lstrip("/"))
op = w[0]
if op != "put":
    sys.stdin.buffer.read()   # the worst case (the director's review): every non-put verb drains its stdin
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
    data = sys.stdin.buffer.read()
    open(dst, "wb").write(data)
elif op == "get":
    src = p(w[3]); data = open(src, "rb").read()
    if mode == "pilot-bad" and src.endswith("put-pilot"): data += b"x"
    if mode == "get-corrupt" and src.endswith(".part"): data = data[:-1] + bytes([data[-1] ^ 1])
    sys.stdout.buffer.write(data)
elif op == "rm":
    os.remove(p(w[1]))
elif op == "hashcreate":
    pass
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
if [ "${FAKE_MODE:-}" = quota-after-fail ] && [ -e "$FAKE_HPSS/home/j/josephrb/ibucovf-fetchbulk-tars-20261206/fetch-bulk-tars-20261206T235621Z.tar" ]; then exit 1; fi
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


def wr(path, text, mode=0o755):
    with open(path, "w") as f: f.write(text)
    os.chmod(path, mode)


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


class Env:
    def __init__(self, base, fixture, certs, case):
        self.d = os.path.join(base, case); os.makedirs(self.d)
        self.bin = os.path.join(self.d, "bin"); os.makedirs(self.bin)
        for n, t in (("ssh", FAKE_SSH), ("hsi", FAKE_HSI), ("hpssquota", FAKE_QUOTA), ("tar", FAKE_TAR), ("pmset", FAKE_PMSET)):
            wr(os.path.join(self.bin, n), t)
        self.src = os.path.join(self.d, "src"); os.makedirs(self.src)
        for j in JIDS:
            os.link(os.path.join(fixture, j + ".tar"), os.path.join(self.src, j + ".tar"))
        self.hpss = os.path.join(self.d, "hpss"); os.makedirs(self.hpss)
        self.out = os.path.join(self.d, "out")
        self.lock = os.path.join(self.d, "window.lock")
        self.log = os.path.join(self.d, "ssh.log"); open(self.log, "w").close()
        self.certs = certs
        self.script = os.path.join(self.d, "cov2d_fbtars_hpss.sh")
        self.cert = certs["good"]

    def build(self):
        s = open(SCRIPT).read()
        a = s.index(BLOCK_START) + len(BLOCK_START); b = s.index(BLOCK_END)
        block = ("SSH=%s/ssh\nSRC=%s\nOUTROOT=%s\nLOCK=%s\nCERT=%s\nREPO=/Users/josephbailey/local-research/MINERvA-OmniFold\n"
                 "PMSET=%s/pmset\n") % (self.bin, self.src, self.out, self.lock, self.cert, self.bin)
        t = s[:a] + block + s[b:]
        assert t[:a] == s[:a] and t[a + len(block):] == s[b:]
        wr(self.script, t)
        return sha(self.script)

    def run(self, token="ACK-COV2D-FBTARS-TEST", lock=True, gosha=None, mode="", extra=(), env=None):
        g = self.build()
        if lock:
            wr(self.lock, "token=%s\nlane=test\n" % token, 0o600)
        e = {"PATH": "/usr/bin:/bin:/usr/sbin:/sbin", "HOME": self.d, "FAKE_LOG": self.log, "FAKE_BIN": self.bin,
             "FAKE_HPSS": self.hpss, "FAKE_MODE": mode}
        e.update(env or {})
        r = subprocess.run(["/bin/bash", self.script, gosha or g, token] + list(extra), capture_output=True, text=True,
                           env=e, timeout=600)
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
    for name, v in (("good", "-5m:+3h"), ("short", "-5m:+10m")):
        shutil.copy(os.path.join(d, "k.pub"), os.path.join(d, name + ".pub"))
        subprocess.run(["ssh-keygen", "-q", "-s", os.path.join(d, "ca"), "-I", "t", "-n", "josephrb", "-V", v,
                        os.path.join(d, name + ".pub")], check=True)
        out[name] = os.path.join(d, name + "-cert.pub")
    return out


def main():
    base = tempfile.mkdtemp(prefix="fbtars-test-")
    results = []
    def check(name, cond, detail=""):
        results.append((name, bool(cond)))
        print(("PASS " if cond else "FAIL ") + name + ("" if cond else " :: " + detail[-1500:]))
    try:
        fixture = os.path.join(base, "fixture"); os.makedirs(fixture)
        for j in JIDS:
            shutil.copyfile(os.path.join(REAL_SRC, j + ".tar"), os.path.join(fixture, j + ".tar"))
        certs = make_certs(base)
        n = [0]
        def env(case):
            n[0] += 1
            return Env(base, fixture, certs, "%02d-%s" % (n[0], case))
        final, part = R + ".tar", R + ".tar.part"

        e = env("happy"); rc, o = e.run(); od = e.outdir()
        check("happy: rc 0", rc == 0, o)
        check("happy: the final name only on HPSS (no part, no pilot)", e.hfiles() == [final], str(e.hfiles()))
        check("happy: the HPSS copy equals bundle.tar", od and e.hfiles() == [final] and
              sha(os.path.join(e.hpss, H.lstrip("/"), final)) == sha(os.path.join(od, "bundle.tar")), o)
        check("happy: listed with the bundle's size", "listed with 92139520 bytes" in o, o)
        check("happy: rc.txt 0, tvf EQUAL, read-back removed", od and open(os.path.join(od, "rc.txt")).read() == "0\n"
              and "EQUAL to the bundle" in open(os.path.join(od, "tvf-check.txt")).read()
              and not os.path.exists(os.path.join(od, "readback.tar")), o)
        import tarfile
        with tarfile.open(os.path.join(od, "bundle.tar")) as t:
            mem = [(m.name, m.size, hashlib.sha256(t.extractfile(m).read()).hexdigest(), m.uid, m.gid, m.mode) for m in t]
        check("happy: bundle members are the 4 tars, names/order/uid/mode as stated",
              [m[0] for m in mem] == ["fetch-bulk-20261206T235621Z/%s.tar" % j for j in JIDS]
              and all(m[2] == sha(os.path.join(REAL_SRC, j + ".tar")) for m, j in zip(mem, JIDS))
              and all(m[3:] == (0, 0, 0o644) for m in mem), str(mem))
        check("happy: 6 ssh calls (prep, put, hash, read-back, tvf, mv)", len(e.calls()) == 6, "\n".join(e.calls()))
        check("happy: the originals unchanged", all(sha(os.path.join(fixture, j + ".tar")) == sha(os.path.join(REAL_SRC, j + ".tar")) for j in JIDS))

        e = env("check-only"); rc, o = e.run(extra=["--check-only"])
        check("check-only: rc 0, no OUT, no ssh", rc == 0 and not os.path.exists(e.out) and e.calls() == [], o)

        cases9 = [
            ("wrong GO sha", dict(gosha="0" * 64)),
            ("no window lock", dict(lock=False)),
            ("bad token form", dict(token="ACK-cov2d-x")),
            ("battery", dict(mode="battery")),
            ("usage: extra argument", dict(extra=["--bogus"])),
        ]
        for name, kw in cases9:
            e = env(name.replace(" ", "-").replace(":", "")); rc, o = e.run(**kw)
            check(name + ": rc 9, no ssh, no OUT", rc == 9 and e.calls() == [] and not os.path.exists(e.out), o)

        e = env("lock-other-token"); e.build(); wr(e.lock, "token=ACK-COV2D-OTHER\n", 0o600)
        rc, o = e.run(lock=False)
        check("lock holds another token: rc 9, no ssh", rc == 9 and e.calls() == [], o)

        e = env("cert-short"); e.cert = certs["short"]; rc, o = e.run()
        check("cert under 1800 s: rc 9, no ssh", rc == 9 and "under 1800" in o and e.calls() == [], o)

        e = env("member-corrupt"); p = os.path.join(e.src, JIDS[2] + ".tar"); os.remove(p)
        shutil.copyfile(os.path.join(fixture, JIDS[2] + ".tar"), p)
        with open(p, "r+b") as f: f.seek(1000); b = f.read(1); f.seek(1000); f.write(bytes([b[0] ^ 1]))
        rc, o = e.run()
        check("a member's bytes differ: rc 9, no ssh, no OUT", rc == 9 and "tars.tsv says" in o and e.calls() == [] and not os.path.exists(e.out), o)

        e = env("member-missing"); os.remove(os.path.join(e.src, JIDS[1] + ".tar")); rc, o = e.run()
        check("a member missing: rc 9, no ssh", rc == 9 and e.calls() == [], o)

        e = env("member-symlink"); p = os.path.join(e.src, JIDS[0] + ".tar"); os.remove(p)
        os.symlink(os.path.join(fixture, JIDS[0] + ".tar"), p); rc, o = e.run()
        check("a member is a symlink: rc 9, no ssh", rc == 9 and "not a regular file" in o and e.calls() == [], o)

        e = env("member-truncated"); p = os.path.join(e.src, JIDS[3] + ".tar"); os.remove(p)
        shutil.copyfile(os.path.join(fixture, JIDS[3] + ".tar"), p)
        with open(p, "r+b") as f: f.truncate(1024)
        rc, o = e.run()
        check("a member truncated: rc 9, no ssh", rc == 9 and e.calls() == [], o)

        e = env("quota-full"); rc, o = e.run(env={"FAKE_USED": "511.95GiB"})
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

        for m, what in (("hashverify-fail", "hashverify fails"), ("get-corrupt", "read-back differs"), ("tvf-size", "tar -tvf size differs")):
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

        e = env("second-run"); rc1, _ = e.run(); n1 = len(e.calls()); time.sleep(1.2)   # a new OUT name; prep must refuse
        rc, o = e.run()
        check("a second run after success: rc 9 at prep (one more ssh call), HPSS unchanged",
              rc1 == 0 and rc == 9 and len(e.calls()) == n1 + 1 and "already holds a name" in o and e.hfiles() == [final], o)
    finally:
        shutil.rmtree(base, ignore_errors=True)
    bad = [n for n, ok in results if not ok]
    print("%d checks, %d FAIL%s" % (len(results), len(bad), "" if not bad else ": " + "; ".join(bad)))
    print("ALL PASS" if not bad else "FAILED")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
