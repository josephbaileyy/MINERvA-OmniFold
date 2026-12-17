"""o3r7-cleanup-2.sh tests on the fleet, no NERSC contact. Remote half: the script's `plan` body with the root, the
expected shas and squeue rewritten per case to a fake root and a stub; local half: the gates with ssh replaced."""
import hashlib, os, re, shutil, subprocess, sys, tempfile
from pathlib import Path

S = Path(sys.argv[1]).resolve()
W = Path(sys.argv[2]); W.mkdir()
R0 = "/pscratch/sd/j/josephrb/eav139-order3-20261215"
plan = subprocess.run(["bash", str(S), "plan"], capture_output=True, text=True, check=True).stdout
body = plan.split("remote script:\n", 1)[1]
M = re.search(r'test "\$h" = ([0-9a-f]{40})', body).group(1)
results = []

def h(b): return hashlib.sha256(b).hexdigest()

def make_root(d):
    r = Path(d, "root"); r.mkdir()
    (r / "STAGE-PASS.txt").write_text("STAGE PASS\n")
    (r / "staged/sub").mkdir(parents=True); (r / "staged/sub/a.root").write_bytes(b"A" * 100)
    (r / "stage").mkdir(); (r / "stage/stage.log").write_text("log\n")
    (r / "job-63352965.out").write_text("out\n"); (r / "job-63352965.err").write_text("")
    dep = r / "deploy"; dep.mkdir()
    env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t")
    subprocess.run(["git", "init", "-q", str(dep)], check=True)
    (dep / "f").write_text("x\n"); subprocess.run(["git", "-C", str(dep), "add", "f"], check=True)
    subprocess.run(["git", "-C", str(dep), "commit", "-q", "-m", "x"], check=True, env=env)
    for x in ("code/135", "env/probe", "env/nuwro", "env/genie_compat", "tmp", "cnull", "gen5d/nuwro_flat5d", "gen5d_fluxfix/supp/nuwro"):
        (r / x).mkdir(parents=True, exist_ok=True)
    os.symlink("/nonexistent/cvmfs/libssl.so.1.0.1e", r / "env/genie_compat/libssl.so.10")   # a dangling shim link
    os.symlink(str(r / "staged"), r / "env/nuwro/link_to_staged")                          # rm -rf must not follow it
    files = {"eav139_order3.sbatch": b"sbatch\n", "inputs.json": b"{}\n", "binding-files.sha256": b"bf\n",
             "verify-before.json": b"vb\n", "cnull/cnull_p1.root": b"p1root" * 50}
    for k, v in files.items(): (r / k).write_bytes(v)
    (r / "cnull/cnull_supp.root").write_bytes(b"supp"); (r / "tmp/probe_ttree.C").write_text("c\n")
    head = subprocess.run(["git", "-C", str(dep), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    return r, {k: h(v) for k, v in files.items()}, head

def remote(case, mode="dry", tweak=None, squeue_out=""):
    d = Path(W, case); d.mkdir()
    r, shas, head = make_root(d)
    b = body.replace(R0, str(r)).replace(M, head)
    real = dict(re.findall(r"^chk (\S+) ([0-9a-f]{64})$", body, re.M))
    for k, want in real.items():
        b = b.replace(f"chk {k} {want}", f"chk {k} {shas[k]}")
    stub = d / "squeue"; stub.write_text(f"#!/bin/bash\nprintf '%b' {squeue_out!r}\n"); stub.chmod(0o755)
    b = b.replace("q=$(squeue ", f"q=$({stub} ")
    if tweak: tweak(r, d)
    (d / "remote.sh").write_text(b)
    before = sorted(str(p.relative_to(r)) for p in r.rglob("*"))
    p = subprocess.run(["/usr/bin/env", "-i", "PATH=/usr/bin:/bin", "HOME=/tmp", "/bin/bash", "--noprofile", "--norc",
                        "-s", "--", mode], stdin=open(d / "remote.sh"), capture_output=True, text=True)
    after = sorted(str(p2.relative_to(r)) for p2 in r.rglob("*")) if r.exists() else []
    return p.returncode, p.stdout + p.stderr, r, before, after

def check(name, ok, detail=""):
    results.append((name, ok)); print(("PASS " if ok else "FAIL ") + name + ("" if ok else "\n" + detail))

# the rewrite touched exactly the root, M, the five shas and squeue
rc, out, r, before, after = remote("good-dry", "dry")
check("dry: rc 0, DRY OK, removes nothing, prints target-bytes",
      rc == 0 and out.rstrip().endswith("DRY OK") and before == after and re.search(r"^target-bytes \d+$", out, re.M) is not None, out)
check("dry: WOULD REMOVE lists exactly the 11 literal targets",
      re.findall(r"^WOULD REMOVE \S+/(\S+)$", out, re.M) == ["deploy", "code", "env", "tmp", "cnull", "gen5d", "gen5d_fluxfix",
      "eav139_order3.sbatch", "inputs.json", "binding-files.sha256", "verify-before.json"], out)
rc, out, r, before, after = remote("good-run", "run")
kept = {"STAGE-PASS.txt", "staged", "staged/sub", "staged/sub/a.root", "stage", "stage/stage.log", "job-63352965.out", "job-63352965.err"}
check("run: rc 0, RUN OK, only the kept set remains (staged/, marker, stage/, job outputs)",
      rc == 0 and out.rstrip().endswith("RUN OK") and set(after) == kept, out + "\nafter=" + str(after))
fb = re.findall(r"^staged-fingerprint-(?:before|after) (\w+)$", out, re.M)
check("run: staged fingerprint before == after; freed-bytes == target-bytes",
      len(fb) == 2 and fb[0] == fb[1] and re.search(r"^target-bytes (\d+)$", out, re.M).group(1) == re.search(r"^freed-bytes (\d+)$", out, re.M).group(1), out)
check("run: rm -rf did not follow env/nuwro/link_to_staged (staged/sub/a.root intact)", (r / "staged/sub/a.root").read_bytes() == b"A" * 100)

def refuses(case, mode, tweak=None, squeue_out="", rx=""):
    rc, out, r, before, after = remote(case, mode, tweak, squeue_out)
    check(f"{case} ({mode}): rc 9, nothing removed" + (f", '{rx}'" if rx else ""),
          rc == 9 and before == after and "REMOTE-REFUSED" in out and (re.search(rx, out) is not None if rx else True), out)

for mode in ("dry", "run"):
    refuses(f"squeue-eav139-{mode}", mode, squeue_out="eav139_order3|RUNNING\n", rx="an order3 or RS5 job")
    refuses(f"squeue-ensll5d-{mode}", mode, squeue_out="other|RUNNING\nensll5ddbg_rerun|PENDING\n", rx="an order3 or RS5 job")
for k in ("eav139_order3.sbatch", "inputs.json", "binding-files.sha256", "verify-before.json", "cnull/cnull_p1.root"):
    refuses("badsha-" + k.replace("/", "_"), "run", lambda r, d, k=k: (r / k).write_bytes(b"changed"), rx=re.escape(k) + " sha256 is")
    refuses("link-" + k.replace("/", "_"), "run", lambda r, d, k=k: ((d / "x").write_bytes((r / k).read_bytes()), (r / k).unlink(),
            os.symlink(d / "x", r / k)), rx="symlink")
for x in ("deploy", "code", "env", "tmp", "cnull", "gen5d", "gen5d_fluxfix"):
    refuses("missing-" + x, "run", lambda r, d, x=x: shutil.rmtree(r / x), rx=x + " missing")
refuses("link-env", "run", lambda r, d: (shutil.move(str(r / "env"), str(d / "env")), os.symlink(d / "env", r / "env")), rx="env missing")
refuses("wronghead", "run", lambda r, d: (subprocess.run(["git", "-C", str(r / "deploy"), "commit", "-q", "--allow-empty", "-m", "y"],
        env=dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t"), check=True)),
        rx="deploy HEAD is")
refuses("nomark", "run", lambda r, d: (r / "STAGE-PASS.txt").write_text("STAGE PASS\n\n"), rx="STAGE-PASS")
refuses("nostaged", "run", lambda r, d: shutil.rmtree(r / "staged"), rx="staged/ missing")
rc, out, r, before, after = remote("badmode", "zap")
check("badmode: rc 9, nothing removed", rc == 9 and before == after and "mode zap" in out, out)

# --- local gates, on a copy whose ssh is `false` and whose ledger/python are test files (no NERSC contact)
def local(case, env_extra, ledger_rows, mode="dry"):
    d = Path(W, "local-" + case); d.mkdir()
    led = d / "ledger.tsv"; led.write_text("".join("\t".join(r) + "\n" for r in ledger_rows))
    txt = S.read_text().replace("LEDGER=/Users/josephbailey/.cov2d/window-ledger.tsv", f"LEDGER={led}")
    txt = txt.replace("SSH=(ssh -o ControlPath=none -o ConnectTimeout=20 -o BatchMode=yes -o LogLevel=ERROR)", "SSH=(false)")
    c = S.parent / f".zz-cl2-{case}.sh"     # beside the original, so HERE resolves in the checkout (fleet-hosts.txt at HEAD)
    c.write_text(txt); c.chmod(0o700)
    try:
        env = {"PATH": os.environ["PATH"], "HOME": os.environ["HOME"], **env_extra}
        p = subprocess.run(["bash", str(c), mode, str(d / "OUT")], capture_output=True, text=True, env=env)
    finally:
        c.unlink()
    return p.returncode, p.stdout + p.stderr, d

GO = {"CLEANUP_GO": "DIR-GO-ORDER3CLEAN-2-20261217", "EAV139_COV2D_ACK": "ACK-COV2D-ORDER3CLEAN2-20261217T120000Z"}
OPEN = [("2026-12-17T12:00:00Z", "OPEN", GO["EAV139_COV2D_ACK"], "lane=limitation-resolver families=-")]
rc, out, d = local("ok", GO, OPEN)
check("local ok: every gate passes, then the (false) ssh refuses 6 with OUT/start.txt naming the go and ack",
      rc == 6 and "ledger: ack OPEN" in out and "REFUSED: the ssh returned 1" in out
      and GO["CLEANUP_GO"] in (d / "OUT/start.txt").read_text(), out)
RS5DBG = [("t", "OPEN", "ACK-COV2D-Y-20261217T110000Z", "lane=x families=ensll5ddbg_rerun")]
for case, env, rows, rx in (
        ("rs5dbg-open", GO, OPEN + RS5DBG, "RS5 window"),
        ("go-1b", {**GO, "CLEANUP_GO": "DIR-GO-ORDER3CLEAN-1B-20261217"}, OPEN, "CLEANUP_GO is not"),
        ("go-none", {"EAV139_COV2D_ACK": GO["EAV139_COV2D_ACK"]}, OPEN, "CLEANUP_GO is not"),
        ("ack-bad", {**GO, "EAV139_COV2D_ACK": "ack"}, OPEN, "not an ACK-COV2D token"),
        ("ack-not-open", GO, [], "not OPEN in the ledger"),
        ("ack-released", GO, OPEN + [("t", "RELEASE", GO["EAV139_COV2D_ACK"])], "not OPEN in the ledger"),
        ("ack-other-lane", GO, [("t", "OPEN", GO["EAV139_COV2D_ACK"], "lane=cov2d")], "not the limitation-resolver lane"),
        ("rs5-open", GO, OPEN + [("t", "OPEN", "ACK-COV2D-X-20261217T110000Z", "lane=ens-build families=ensll5ddbg_rerun")], "RS5 window")):
    rc, out, d = local(case, env, rows)
    check(f"local {case}: refuses 3 ('{rx}'), no OUT made", rc == 3 and rx in out and not (d / "OUT").exists(), out)
rc, out, d = local("usage", GO, OPEN, mode="nuke")
check("local usage: rc 2", rc == 2 and "usage" in out, out)

n_ok = sum(ok for _, ok in results)
print(f"RESULT {n_ok}/{len(results)} passed")
sys.exit(0 if n_ok == len(results) else 1)
