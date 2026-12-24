"""k2-root-cleanup.sh tests on the fleet, no NERSC contact (DIR-RULING-2K-ROOT-CLEANUP-1218).
    python3 -I -B cleanup_tests.py <k2-root-cleanup.sh> <new work dir>
Remote half: the script's `plan` body with the root, deploy's HEAD, squeue and sacct rewritten per case to a fake root
and stubs; the out/ listing pin is NOT rewritten (the fixture rebuilds the receipt's 7 entries on ext4). Local half: the
script run in place with a stub `ssh` first on PATH that records its argv and stdin and never connects.
Every refusal case asserts the exit code AND that nothing was removed (remote) or that ssh was never called (local)."""
import hashlib, os, re, shutil, subprocess, sys
from pathlib import Path

S = Path(sys.argv[1]).resolve()
W = Path(sys.argv[2]); W.mkdir()
R0 = "/pscratch/sd/j/josephrb/eav139-2k-pvl139-20261215"
M0 = "e32cf89482d329f2fa68a6f8e29467e007615cc5"
PIN = "9ba4926ae8e3cee38fef3d6bccb982bd34b7887a9fb60e24b544e4b7675ab084"
RCPT = ("7c144022e60031dbe9c45de4856e99060999f83e",
        "docs/orchestration/state/v2-20261130/eavail139/binding-2k/receipts/fetch-20261218T004918Z/out-listing.txt")
plan = subprocess.run(["bash", str(S), "plan"], capture_output=True, text=True, check=True).stdout
body = plan.split("remote script:\n", 1)[1]
results = []

def check(name, ok, detail=""):
    results.append((name, bool(ok)))
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else "  :: " + detail[-600:]))

# --- static: the pin is the receipt's, the literal path is the only removal, the body names no other root
rec = subprocess.run(["git", "-C", str(Path(__file__).resolve().parent), "show", "%s:%s" % RCPT], capture_output=True, check=True).stdout
lines = rec.decode().splitlines()
srt = "".join(l + "\n" for l in sorted(lines, key=lambda x: x.encode()))
check("pin == sha256 of the receipt's out-listing.txt sorted (LC_ALL=C), 7 entries",
      hashlib.sha256(srt.encode()).hexdigest() == PIN and len(lines) == 7 and body.count(PIN) == 1)
rms = re.findall(r"^rm .*$", body, re.M)
check("exactly one rm, `rm -rf -- <literal root>`", rms == ["rm -rf -- %s || die \"rm -rf failed\"" % R0], str(rms))
check("the body's only /pscratch paths are the literal root (R= and rm)",
      re.findall(r"/pscratch/\S*", body) == [R0, R0], str(re.findall(r"/pscratch/\S*", body)))
check("the deploy pin is #2250's M e32cf894 (once)", body.count(M0) == 1)

ENV = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t")

def make_root(d):
    r = d / "root"; r.mkdir()
    dep = r / "deploy"; dep.mkdir()
    subprocess.run(["git", "init", "-q", str(dep)], check=True)
    (dep / "f").write_text("x\n"); subprocess.run(["git", "-C", str(dep), "add", "f"], check=True)
    subprocess.run(["git", "-C", str(dep), "commit", "-q", "-m", "x"], check=True, env=ENV)
    o = r / "out"
    for x in ("prep/cells", "tmp", "inventory", "logs"): (o / x).mkdir(parents=True)
    (o / "inventory/prep-cdef.jsonl").write_bytes(b"j" * 8188); (o / "logs/env-prep-63390091.log").write_bytes(b"")
    for x in ("job-63390091.out", "job-63390091.err", "binding-files.sha256"): (r / x).write_text("x\n")
    head = subprocess.run(["git", "-C", str(dep), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    return r, head

OK_SQ = "63399999|ensll5d_x|RUNNING\n"     # a foreign job: allowed
OK_SA = "63390091|eav139_pvl139|FAILED"

def remote(case, mode="dry", tweak=None, sq=OK_SQ, sq_rc=0, sa=OK_SA, sa_rc=0):
    d = W / case; d.mkdir()
    r, head = make_root(d)
    outside = d / "outside"; outside.mkdir(); (outside / "keep").write_text("k\n")
    os.symlink(str(outside), r / "deploy/link_out")             # rm -rf must not follow it
    subprocess.run(["git", "-C", str(r / "deploy"), "status", "-s"], capture_output=True)
    b = body.replace(R0, str(r)).replace(M0, head)
    for name, out, rc in (("squeue", sq, sq_rc), ("sacct", sa, sa_rc)):
        (d / (name + ".data")).write_text(out)                     # real newlines; the stub prints the bytes as-is
        st = d / name; st.write_text("#!/bin/bash\ncat %s\nexit %d\n" % (d / (name + ".data"), rc)); st.chmod(0o755)
        assert b.count("$(%s " % name) == 1
        b = b.replace("$(%s " % name, "$(%s " % st)
    if tweak: tweak(r, d)
    (d / "remote.sh").write_text(b)
    p = subprocess.run(["/usr/bin/env", "-i", "PATH=/usr/bin:/bin", "HOME=/tmp", "/bin/bash", "--noprofile", "--norc",
                        "-s", "--", mode], stdin=open(d / "remote.sh"), capture_output=True, text=True)
    return p, r, outside

def intact(r):
    return (r / "deploy/f").is_file() and (r / "out/inventory/prep-cdef.jsonl").is_file() and (r / "job-63390091.out").is_file()

p, r, o = remote("dry-pass")
check("dry: rc 0, DRY OK, WOULD REMOVE the root, nothing removed",
      p.returncode == 0 and "DRY OK" in p.stdout and ("WOULD REMOVE %s" % r) in p.stdout and intact(r), p.stdout + p.stderr)
p, r, o = remote("run-pass", "run")
check("run: rc 0, RUN OK, ABSENT, root gone, a symlink target outside the root survives",
      p.returncode == 0 and "RUN OK" in p.stdout and not os.path.lexists(r) and (o / "keep").is_file(), p.stdout + p.stderr)

def mv_root_to_link(r, d):
    real = d / "real"; os.rename(r, real); os.symlink(str(real), r)
def deploy_link(r, d):
    os.rename(r / "deploy", d / "dep"); os.symlink(str(d / "dep"), r / "deploy")
def out_link(r, d):
    os.rename(r / "out", d / "o"); os.symlink(str(d / "o"), r / "out")
def new_commit(r, d):
    (r / "deploy/g").write_text("y\n"); subprocess.run(["git", "-C", str(r / "deploy"), "add", "g"], check=True)
    subprocess.run(["git", "-C", str(r / "deploy"), "commit", "-q", "-m", "y"], check=True, env=ENV)
def extra_out(r, d): (r / "out/prep/genie_mec.json").write_text("{}\n")
def size_out(r, d): (r / "out/inventory/prep-cdef.jsonl").write_bytes(b"j" * 8187)
def missing_out(r, d): (r / "out/logs/env-prep-63390091.log").unlink()
def extra_top(r, d): (r / "STAGE-PASS.txt").write_text("x\n")
def no_deploy(r, d): shutil.rmtree(r / "deploy")
def no_root(r, d): shutil.rmtree(r); (d / "gone").write_text("")
def deploy_not_git(r, d): shutil.rmtree(r / "deploy/.git")

REFUSALS = [
    ("root-symlink", dict(tweak=mv_root_to_link)),
    ("deploy-symlink", dict(tweak=deploy_link)),
    ("out-symlink", dict(tweak=out_link)),
    ("deploy-head-moved", dict(tweak=new_commit)),
    ("deploy-not-git", dict(tweak=deploy_not_git)),
    ("deploy-missing", dict(tweak=no_deploy)),
    ("out-extra-file", dict(tweak=extra_out)),
    ("out-size-changed", dict(tweak=size_out)),
    ("out-entry-missing", dict(tweak=missing_out)),
    ("top-level-extra-entry", dict(tweak=extra_top)),
    ("squeue-eav139-running", dict(sq=OK_SQ + "63400001|eav139_pvl139|PENDING\n")),
    ("squeue-fails", dict(sq_rc=1)),
    ("sacct-completed", dict(sa="63390091|eav139_pvl139|COMPLETED")),
    ("sacct-empty", dict(sa="")),
    ("sacct-two-rows", dict(sa=OK_SA + "\n" + OK_SA)),
    ("sacct-other-name", dict(sa="63390091|eav139_order3|FAILED")),
    ("sacct-fails", dict(sa_rc=1)),
]
for name, kw in REFUSALS:
    for mode in ("dry", "run"):
        p, r, o = remote("%s-%s" % (name, mode), mode, **kw)
        kept = (o / "keep").is_file() and (name == "root-symlink" and intact(r.parent / "real")
                                           or name in ("deploy-missing",) and (r / "out").is_dir()
                                           or name in ("deploy-symlink",) and (r.parent / "dep/f").is_file() and (r / "out").is_dir()
                                           or name in ("out-symlink",) and (r / "deploy/f").is_file()
                                           or intact(r))
        check("%s (%s): rc 7, REMOTE-REFUSED, nothing removed" % (name, mode),
              p.returncode == 7 and "REMOTE-REFUSED" in p.stdout and kept and "ABSENT" not in p.stdout, p.stdout + p.stderr)
p, r, o = remote("root-missing", "run", tweak=no_root)
check("root missing (run): rc 7", p.returncode == 7 and "root is missing" in p.stdout, p.stdout + p.stderr)
p, r, o = remote("bad-mode", "go")
check("unknown remote mode: rc 7, nothing removed", p.returncode == 7 and intact(r), p.stdout + p.stderr)

# --- local half: the script in place (its checkout holds fleet-hosts.txt), a stub ssh first on PATH
SB = W / "stubbin"; SB.mkdir()
LOG = W / "ssh-calls"
def stub(rc, text):
    (SB / "ssh").write_text("#!/bin/bash\nprintf '%%s\\n' \"$*\" >> %s\ncat > %s.stdin\nprintf '%%s\\n' %r\nexit %d\n"
                            % (LOG, LOG, text, rc))
    (SB / "ssh").chmod(0o755)
GOOD = dict(CLEANUP_GO="DIR-GO-2KROOTCLEAN-20261218", EAV139_COV2D_ACK="ACK-COV2D-2KCLEAN-20261218T080000Z")
def local(case, args, env_over=None, rc=0, text="DRY OK"):
    if LOG.exists(): LOG.unlink()
    stub(rc, text)
    env = {k: v for k, v in os.environ.items() if k not in ("CLEANUP_GO", "EAV139_COV2D_ACK")}
    env["PATH"] = "%s:/usr/bin:/bin" % SB
    env.update(env_over or {})
    a = [x.replace("@OUT", str(W / ("out-" + case))) for x in args]
    p = subprocess.run(["bash", str(S)] + a, capture_output=True, text=True, env=env)
    return p, LOG.exists()
stub(0, "")
assert subprocess.run(["bash", "-c", "command -v ssh"], capture_output=True, text=True,
                      env={"PATH": "%s:/usr/bin:/bin" % SB}).stdout.strip() == str(SB / "ssh")

LOCAL_REFUSALS = [
    ("no-args", [], GOOD, 2),
    ("bad-mode", ["go", "@OUT"], GOOD, 2),
    ("dry-no-out", ["dry"], GOOD, 2),
    ("extra-arg", ["dry", "@OUT", "x"], GOOD, 2),
    ("no-go", ["dry", "@OUT"], dict(EAV139_COV2D_ACK=GOOD["EAV139_COV2D_ACK"]), 3),
    ("order3-go-token", ["run", "@OUT"], dict(GOOD, CLEANUP_GO="DIR-GO-ORDER3CLEAN-20261218"), 3),
    ("go-trailing-text", ["run", "@OUT"], dict(GOOD, CLEANUP_GO="DIR-GO-2KROOTCLEAN-20261218x"), 3),
    ("no-ack", ["run", "@OUT"], dict(CLEANUP_GO=GOOD["CLEANUP_GO"]), 3),
    ("bad-ack", ["run", "@OUT"], dict(GOOD, EAV139_COV2D_ACK="ACK-COV2D-x"), 3),
]
for name, args, env, want in LOCAL_REFUSALS:
    p, called = local(name, args, env)
    check("local %s: rc %d, ssh never called" % (name, want), p.returncode == want and not called, p.stdout + p.stderr)
(W / "out-exists").mkdir()
p, called = local("exists", ["run", str(W / "out-exists")], GOOD)
check("local OUT exists: rc 3, ssh never called", p.returncode == 3 and not called, p.stdout + p.stderr)

p, called = local("dry-ok", ["dry", "@OUT"], GOOD, 0, "DRY OK")
sent = LOG.with_name(LOG.name + ".stdin").read_text() if called else ""
argv = LOG.read_text() if called else ""
check("local dry with stub ssh: rc 0, ONE ssh call to saul with mode dry, stdin == plan body, OUT holds start/remote/rc",
      p.returncode == 0 and argv.count("\n") == 1 and argv.startswith("-o ControlPath=none") and " saul.nersc.gov " in argv
      and argv.rstrip().endswith("-s -- dry") and sent == body
      and all((W / "out-dry-ok" / f).is_file() for f in ("start.txt", "remote.sh", "remote.txt", "rc.txt")),
      p.stdout + p.stderr + argv)
p, called = local("remote-7", ["run", "@OUT"], GOOD, 7, "REMOTE-REFUSED: x")
check("local: remote rc 7 -> rc 7", p.returncode == 7 and LOG.read_text().rstrip().endswith("-s -- run"), p.stdout + p.stderr)
p, called = local("remote-255", ["run", "@OUT"], GOOD, 255, "")
check("local: ssh rc 255 -> rc 6", p.returncode == 6, p.stdout + p.stderr)

n_fail = sum(1 for _, ok in results if not ok)
print("TOTAL %d PASS %d FAIL %d" % (len(results), len(results) - n_fail, n_fail))
sys.exit(1 if n_fail else 0)
