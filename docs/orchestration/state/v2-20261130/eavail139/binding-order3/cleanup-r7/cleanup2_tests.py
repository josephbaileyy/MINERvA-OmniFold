"""o3r7-cleanup-2.sh tests on the fleet, no NERSC contact. Remote half: the script's `plan` body with the root, the
expected shas and squeue rewritten per case to a fake root and a stub; local half: the gates with ssh replaced."""
import hashlib, os, re, shutil, subprocess, sys, tempfile
from pathlib import Path

S = Path(sys.argv[1]).resolve()
W = Path(sys.argv[2]); W.mkdir()
R0 = "/pscratch/sd/j/josephrb/eav139-order3-20261215"
K0 = "/pscratch/sd/j/josephrb/eav139-order3-r7-cnull-20261217"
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

DUMMY = "0" * 64

def remote(case, mode="dry", tweak=None, squeue_out="", inv="auto", squeue_second=None, between=None):
    """mode run with inv="auto" first runs dry on the same root and passes its inventory-sha256 (as the operator
    does); between(r, d) runs after that dry. squeue_second: what squeue prints from its second call on."""
    d = Path(W, case); d.mkdir()
    r, shas, head = make_root(d)
    k = d / "kept"
    b = body.replace(R0, str(r)).replace(K0, str(k)).replace(M, head)
    real = dict(re.findall(r"^chk (\S+) ([0-9a-f]{64})$", body, re.M))
    for x, want in real.items():
        b = b.replace(f"chk {x} {want}", f"chk {x} {shas[x]}")
    later = squeue_out if squeue_second is None else squeue_second
    stub = d / "squeue"
    stub.write_text(f"#!/bin/bash\nif [ -e {d}/sq.n ]; then printf '%b' {later!r}; else : > {d}/sq.n; printf '%b' {squeue_out!r}; fi\n")
    stub.chmod(0o755)
    assert b.count("q=$(squeue ") == 1
    b = b.replace("q=$(squeue ", f"q=$({stub} ")
    if tweak: tweak(r, d)
    (d / "remote.sh").write_text(b)
    def go(*args):
        p = subprocess.run(["/usr/bin/env", "-i", "PATH=/usr/bin:/bin", "HOME=/tmp", "/bin/bash", "--noprofile", "--norc",
                            "-s", "--", *args], stdin=open(d / "remote.sh"), capture_output=True, text=True)
        return p.returncode, p.stdout + p.stderr
    if mode == "run" and inv == "auto":
        drc, dout = go("dry")
        m = re.search(r"^inventory-sha256 ([0-9a-f]{64})$", dout, re.M)
        assert drc == 0 and m, dout
        inv = m.group(1)
        (d / "sq.n").unlink()                     # squeue_second counts from the run's own calls
        if between: between(r, d)
    before = sorted(str(p.relative_to(r)) for p in r.rglob("*"))
    rc, out = go(mode, inv) if mode == "run" and inv is not None else go(mode)
    after = sorted(str(p2.relative_to(r)) for p2 in r.rglob("*")) if r.exists() else []
    return rc, out, r, before, after

def check(name, ok, detail=""):
    results.append((name, ok)); print(("PASS " if ok else "FAIL ") + name + ("" if ok else "\n" + detail))

# the rewrite touched exactly the root, M, the five shas and squeue
rc, out, r, before, after = remote("good-dry", "dry")
check("dry: rc 0, DRY OK, removes nothing, prints apparent + allocated target bytes, cnull bytes and the inventory",
      rc == 0 and out.rstrip().endswith("DRY OK") and before == after and not (r.parent / "kept").exists()
      and all(re.search(rf"^{x} \d+$", out, re.M) for x in ("target-bytes-apparent", "target-bytes-allocated",
                                                             "kept-cnull-bytes-apparent"))
      and re.search(r"^inventory-sha256 [0-9a-f]{64}$", out, re.M) is not None, out)
check("dry: WOULD MOVE cnull to the kept dir; WOULD REMOVE lists exactly the 10 literal targets",
      re.findall(r"^WOULD MOVE \S+/(cnull) -> (\S+)$", out, re.M) == [("cnull", str(r.parent / "kept/cnull"))]
      and re.findall(r"^WOULD REMOVE \S+/(\S+)$", out, re.M) == ["deploy", "code", "env", "tmp", "gen5d", "gen5d_fluxfix",
      "eav139_order3.sbatch", "inputs.json", "binding-files.sha256", "verify-before.json"], out)
check("dry: deploy git status is reported (0 lines on a clean clone)", re.search(r"^deploy-status-lines 0$", out, re.M) is not None, out)
rc, out, r, before, after = remote("dirty-deploy", "dry", lambda r, d: (r / "deploy/untracked.txt").write_text("u\n"))
check("dry: an untracked deploy file is listed", rc == 0 and re.search(r"^deploy-status-lines 1$", out, re.M) is not None
      and "  deploy-status: ?? untracked.txt" in out, out)
rc, out, r, before, after = remote("good-run", "run")
kept = {"STAGE-PASS.txt", "staged", "staged/sub", "staged/sub/a.root", "stage", "stage/stage.log", "job-63352965.out", "job-63352965.err"}
check("run: rc 0, RUN OK, only the kept set remains (staged/, marker, stage/, job outputs)",
      rc == 0 and out.rstrip().endswith("RUN OK") and set(after) == kept, out + "\nafter=" + str(after))
kd = r.parent / "kept/cnull"
check("run: cnull moved whole to the kept dir (both roots, same bytes)",
      sorted(p.name for p in kd.iterdir()) == ["cnull_p1.root", "cnull_supp.root"]
      and (kd / "cnull_p1.root").read_bytes() == b"p1root" * 50 and f"kept {kd} (cnull_p1.root " in out, out)
fb = re.findall(r"^staged-fingerprint-(?:before|after) (\w+)$", out, re.M)
num = lambda k: re.search(rf"^{k} (\d+)$", out, re.M).group(1)
check("run: staged fingerprint before == after; freed == target bytes (apparent and allocated)",
      len(fb) == 2 and fb[0] == fb[1] and num("target-bytes-apparent") == num("freed-bytes-apparent")
      and num("target-bytes-allocated") == num("freed-bytes-allocated"), out)
check("run: rm -rf did not follow env/nuwro/link_to_staged (staged/sub/a.root intact)", (r / "staged/sub/a.root").read_bytes() == b"A" * 100)
check("run: the second squeue check ran before REMOVING", out.index("REMOVING") > 0 and (r.parent / "sq.n").exists(), out)

def refuses(case, mode, tweak=None, squeue_out="", rx="", inv=DUMMY, **kw):
    rc, out, r, before, after = remote(case, mode, tweak, squeue_out, inv=inv, **kw)
    check(f"{case} ({mode}): rc 9, nothing removed or moved" + (f", '{rx}'" if rx else ""),
          rc == 9 and before == after and "REMOTE-REFUSED" in out and "REMOVING" not in out
          and not (r.parent / "kept/cnull").exists() and (re.search(rx, out) is not None if rx else True), out)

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
for mode in ("dry", "run"):
    refuses(f"kept-exists-{mode}", mode, lambda r, d: (d / "kept").mkdir(), rx="the kept dir .* exists")
refuses("run-no-inventory", "run", inv=None, rx="run needs the dry's inventory digest")
refuses("run-wrong-inventory", "run", rx="the inventory is [0-9a-f]{64}, not the dry's 0{64}")
refuses("run-file-added-after-dry", "run", inv="auto", between=lambda r, d: (r / "tmp/new.txt").write_text("n\n"),
        rx="the inventory is .* not the dry's")
refuses("run-file-grown-after-dry", "run", inv="auto", between=lambda r, d: (r / "gen5d/nuwro_flat5d/x").write_text("x"),
        rx="the inventory is .* not the dry's")
refuses("run-squeue-second-check", "run", inv="auto", squeue_second="ensll5d_x|PENDING\n", rx="squeue \\(before removing\\)")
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
        ("ack-other-lane", GO, [("t", "OPEN", GO["EAV139_COV2D_ACK"], "lane=another-lane families=-")], "not the limitation-resolver lane"),
        ("ack-lane-suffix", GO, [("t", "OPEN", GO["EAV139_COV2D_ACK"], "lane=limitation-resolver-debug families=-")],
         "not the limitation-resolver lane"),
        ("ack-lane-twice", GO, [("t", "OPEN", GO["EAV139_COV2D_ACK"], "lane=x lane=limitation-resolver families=-")], "does not parse"),
        ("row-unparsed", GO, OPEN + [("t", "OPEN", "ACK-COV2D-Z-20261217T110000Z", "free text")], "does not parse"),
        ("rs5-open", GO, OPEN + [("t", "OPEN", "ACK-COV2D-X-20261217T110000Z", "lane=ens-build families=ensll5ddbg_rerun")], "RS5 window"),
        ("rs5-lane-only", GO, OPEN + [("t", "OPEN", "ACK-COV2D-X-20261217T110000Z", "lane=ens-build families=-")], "RS5 window"),
        ("rs5-second-family", GO, OPEN + [("t", "OPEN", "ACK-COV2D-X-20261217T110000Z", "lane=y families=a_job,ensll5d_b")], "RS5 window"),
        ("run-no-inventory", GO, OPEN, "run needs CLEANUP_INVENTORY")):
    if case == "run-no-inventory":
        rc, out, d = local(case, env, rows, mode="run")
        check(f"local {case}: refuses 3 ('{rx}'), no OUT made", rc == 3 and rx in out and not (d / "OUT").exists(), out)
        continue
    rc, out, d = local(case, env, rows)
    check(f"local {case}: refuses 3 ('{rx}'), no OUT made", rc == 3 and rx in out and not (d / "OUT").exists(), out)
rc, out, d = local("not-rs5", GO, OPEN + [("t", "OPEN", "ACK-COV2D-W-20261217T110000Z", "lane=y families=x_ensll5d")])
check("local not-rs5: a family containing but not starting with ensll5d passes the ledger gate",
      rc == 6 and "ledger: ack OPEN" in out, out)
rc, out, d = local("run-inventory", {**GO, "CLEANUP_INVENTORY": "a" * 64}, OPEN, mode="run")
check("local run: CLEANUP_INVENTORY reaches start.txt and the ssh argv",
      rc == 6 and "inventory " + "a" * 64 in (d / "OUT/start.txt").read_text()
      and ("run " + "a" * 64 + " < remote.sh") in (d / "OUT/start.txt").read_text(), out)
rc, out, d = local("usage", GO, OPEN, mode="nuke")
check("local usage: rc 2", rc == 2 and "usage" in out, out)

n_ok = sum(ok for _, ok in results)
print(f"RESULT {n_ok}/{len(results)} passed")
sys.exit(0 if n_ok == len(results) else 1)
