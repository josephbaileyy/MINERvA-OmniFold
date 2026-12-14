#!/usr/bin/env python3
"""Harness for step 2k's generated prep connect (eav139_2k_prep_connect.sh). No NERSC: every case runs the REAL connect
from a sparse clone whose origin is a local bare repository, with a throwaway SSH CA cert as the NERSC cert and a stub
`ssh` first on PATH that answers each remote call from a scenario file. The stub computes the deploy's sha256s from
the clone and the fetch's remote stat/re-hash from a local mirror of the job root, so the digest checks run for real.

Until order 3's FETCH commits config-139.json, setUpModule commits a FIXTURE config (make_pvl_config139.py on a
planted receipt) and the connect generated from it on top of HEAD in the clone, and pushes that as the bare origin's
main; afterwards it uses the committed files. Fleet (Linux) only: the committed fleet power predicate must PASS on this
host (order 3's helper decides), and no run may exec pmset, ioreg or caffeinate.

    python3 -I -B test_connect_2k.py        (needs git, ssh-keygen, shasum, numpy)

DISK (binding 3's rule): refuses below 10 GB free; ONE bare clone and ONE sparse clone per run; every case's files
in its own TemporaryDirectory. Expected values (block list, pinned files, NEED_BYTES, the ratio-file set) are
computed here from records the generator does not read, or pinned literally.
"""
import hashlib
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import textwrap
import time
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
K = "docs/orchestration/state/v2-20261130/eavail139/binding-2k"
WT = Path(subprocess.run(["git", "-C", str(HERE), "rev-parse", "--show-toplevel"], capture_output=True, text=True,
                         check=True).stdout.strip())
CONNECT = "eav139_2k_prep_connect.sh"
ROOT = "/pscratch/sd/j/josephrb/eav139-2k-pvl139-20261215"
NAME = "eav139_pvl139"
RUNG = "L-5D-PV"
ENVSH = "/pscratch/sd/j/josephrb/MINERvA-OmniFold/setup_salloc_env.sh"
LAUNCHER = f"{K}/sbatch_pvl_prep139.sh"
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(WT / "nd-unfolding" / "pv-ladder"))
import make_connect_2k as MC  # noqa: E402
import make_pvl_config139 as G  # noqa: E402


def _load(name, path):
    s = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


O3 = _load("o3harness", HERE.parent / "binding-order3/test_connect_order3.py")   # its recorded fixtures + helpers
TB = _load("tb2k", HERE / "test_binding_2k.py")                                    # its planted order 3 receipt

# the pinned block list (a new replacement needs this file edited)
BLOCKS = ["header", "constants", "gates-echo", "paths", "jobscript", "deploy", "remote-sha", "cpu-nodes", "cpu-msg",
          "cpu-arg", "submit", "fetch-tar", "evidence", "stat-comment", "rehash-msg", "final-echo"]

STUB = textwrap.dedent(r'''
    #!/usr/bin/env python3
    import hashlib, json, os, re, sys, time
    sc = json.load(open(os.environ["STUB_SCENARIO"]))
    cmd = " ".join(sys.argv[1:])
    with open(os.environ["STUB_LOG"], "a") as f:
        f.write(cmd.replace("\n", "\\n") + "\n")
    def out(s, rc=0):
        sys.stdout.write(s); sys.stdout.flush(); sys.exit(rc)
    clone, root, put, mirror = (os.environ[k] for k in ("STUB_CLONE", "STUB_ROOT", "STUB_PUT", "STUB_MIRROR"))
    if "squeue --all -h -u josephrb" in cmd:
        n = sum(1 for l in open(os.environ["STUB_LOG"]) if "squeue --all -h -u josephrb" in l)
        out(sc.get("squeue2", sc.get("squeue", "")) if n >= 2 else sc.get("squeue", ""))
    if "sacct -X -n -P -u josephrb" in cmd:
        out(sc.get("sacct_user", ""))
    if cmd.endswith("showquota"):
        out(sc["showquota"])
    if cmd.endswith("timeout 120 iris"):
        out(sc["iris"])
    if "cd " + root + " && stat -c '%F|%h|%s|%n' -- " in cmd:      # the fetch's remote stat of the products
        paths = cmd.split("-- ", 1)[1].rstrip('"').split()
        rows = []
        for p in paths:
            q = os.path.join(mirror, p)
            st = os.lstat(q)
            kind = "symbolic link" if os.path.islink(q) else "regular file"
            rows.append(f"{kind}|{st.st_nlink}|{st.st_size}|{p}")
        out("\n".join(rows) + "\n")
    if "stat -c '%X %s %n'" in cmd:
        now = int(time.time()); age = int(sc.get("atime_age_days", 10)) * 86400
        paths = cmd.split("stat -c '%X %s %n'", 1)[1].rstrip('"').split()
        out(f"{now}\n" + "".join(f"{now - age} 1 {p}\n" for p in paths))
    if "SYMLINK-COMPONENT" in cmd:
        out(sc.get("canonical_out", ""), sc.get("canonical_rc", 0))
    if "sbatch --test-only" in cmd:
        open(os.path.join(put, "TEST-ONLY-STDIN"), "wb").write(sys.stdin.buffer.read())
        out("", sc.get("test_only_rc", 0))
    if "git clone" in cmd:
        out(sc.get("deploy_out", ""), sc.get("deploy_rc", 0))
    if "cat > " in cmd:
        dst = cmd.split("cat > ", 1)[1].rstrip('"').strip()
        data = sys.stdin.buffer.read()
        p = os.path.join(put, dst.replace("/", "%"))
        if os.path.exists(p):
            out("", 1)                                           # set -C on the remote
        open(p, "wb").write(data)
        out("", sc.get("put_rc", 0))
    if "cd " + root + " && sha256sum -- " in cmd:               # the fetch's remote re-hash of the products
        paths = cmd.split("sha256sum -- ", 1)[1].rstrip('"').split()
        out("".join(f"{hashlib.sha256(open(os.path.join(mirror, p), 'rb').read()).hexdigest()}  {p}\n" for p in paths))
    if "cd " + root + "/deploy; sha256sum" in cmd:              # the submit's re-hash of the pinned files
        inner = cmd.split("sha256sum", 1)[1].rstrip('"').split()
        lines = []
        for p in inner:
            h = hashlib.sha256(open(os.path.join(clone, p), "rb").read()).hexdigest()
            if sc.get("corrupt_sha") and p.endswith(sc["corrupt_sha"]):
                h = "0" * 64
            lines.append(f"{h}  {p}")
        out("\n".join(lines) + "\n")
    if "sbatch --parsable" in cmd:
        out(sc.get("jid", "12345") + "\n")
    if re.search(r"sacct -X -n -P -j \d+ -o JobID,JobName,State(?!,)", cmd):
        out(sc.get("reg_rows", "12345|" + sc["name"] + "|PENDING\n"), sc.get("reg_rc", 0))
    if "sacct -X -n -P -j" in cmd:
        out(sc.get("job_row", ""))
    if "sacct -n -P -j" in cmd:
        out(sc.get("steps_rows", ""))
    if "/job-" in cmd and ".out" in cmd and "cat " in cmd:
        out(sc.get("job_out", ""))
    if "/job-" in cmd and ".err" in cmd and "cat " in cmd:
        out("")
    if "tar --null" in cmd:
        sys.stdout.buffer.write(open(sc["tar"], "rb").read()); sys.exit(0)
    sys.stderr.write("STUB: unexpected command: " + cmd + "\n"); sys.exit(97)
''').lstrip()

MIN_FREE = 10 * 10**9
SHARED = {}


def git(*a, cwd=None, env=None):
    return subprocess.run(["git", *a], cwd=cwd, capture_output=True, text=True, check=True, env=env).stdout.strip()


def setUpModule():
    if not sys.platform.startswith("linux"):
        raise SystemExit("REFUSED: this harness runs on a fleet (Linux) host only")
    rc, power, text = O3.predicate(HERE)
    if power is None:
        raise SystemExit(f"REFUSED: not a fleet host by the committed predicate (rc {rc}): " + text[-300:])
    free = shutil.disk_usage(tempfile.gettempdir()).free
    if free < MIN_FREE:
        raise SystemExit(f"REFUSED: {free / 1e9:.1f} GB free under {tempfile.gettempdir()}, below 10 GB")
    SHARED["td"] = tempfile.TemporaryDirectory(prefix="k2-connect-harness-")
    t = Path(SHARED["td"].name)
    head = git("-C", str(WT), "rev-parse", "HEAD")
    bare, clone = t / "origin.git", t / "clone"
    subprocess.run(["git", "clone", "-q", "--bare", str(WT), str(bare)], check=True)
    subprocess.run(["git", "-C", str(bare), "branch", "-f", "main", head], check=True)
    subprocess.run(["git", "clone", "-q", "--shared", "--no-checkout", "-b", "main", str(bare), str(clone)], check=True)
    sparse = sorted({K + "/", MC.PARENT, "docs/orchestration/fleet-hosts.txt", "docs/orchestration/fleet-power/",
                     *MC.JOB_FILES, *(G.BASE, G.INPUTS139, G.ANCHOR, G.UA_MANIFEST)})
    subprocess.run(["git", "-C", str(clone), "sparse-checkout", "set", "--no-cone", *sparse], check=True)
    subprocess.run(["git", "-C", str(clone), "checkout", "-q", "main"], check=True)
    fixture = not (clone / MC.CONFIG).is_file()
    if fixture:   # a FIXTURE config and its connect, committed on top of HEAD (the real ones come after the FETCH)
        rcpt = TB.receipt(t)
        cfg_text = G.render(G.build(rcpt))
        (clone / MC.CONFIG).write_text(cfg_text)
        sys.path.insert(0, str(clone / K))
        text = MC.derive((clone / MC.PARENT).read_bytes(), MC.files_sha(clone),
                         MC.deploy_bytes(MC.DEPLOY_SIZE.read_text()) + MC.OUT_BYTES)[0]
        (clone / K / CONNECT).write_text(text)
        idn = {"GIT_AUTHOR_NAME": "zz-test", "GIT_AUTHOR_EMAIL": "zz@invalid", "GIT_COMMITTER_NAME": "zz-test",
               "GIT_COMMITTER_EMAIL": "zz@invalid", "PATH": os.environ["PATH"], "HOME": str(t)}
        git("-C", str(clone), "add", MC.CONFIG, f"{K}/{CONNECT}", env=idn)
        git("-C", str(clone), "commit", "-q", "--no-verify", "-m", "zz fixture config + connect", env=idn)
        git("-C", str(clone), "push", "-q", "origin", "HEAD:main", env=idn)
    m = git("-C", str(clone), "rev-parse", "HEAD")
    SHARED.update(bare=bare, clone=clone, m=m, fixture=fixture, cfg=json.loads((clone / MC.CONFIG).read_text()),
                  cfg_sha=hashlib.sha256((clone / MC.CONFIG).read_bytes()).hexdigest())


def tearDownModule():
    if "td" in SHARED:
        SHARED["td"].cleanup()


class Rig:
    def __init__(self, scenario=None, cert_hours=4):
        self._td = tempfile.TemporaryDirectory(prefix="k2-connect-case-")
        t = self.t = Path(self._td.name)
        self.clone, self.m = SHARED["clone"], SHARED["m"]
        home = self.home = t / "home"
        (home / ".ssh").mkdir(parents=True)
        subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(t / "ca")], check=True)
        subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(home / ".ssh" / "nersc")], check=True)
        validity = f"-5m:+{cert_hours * 60}m" if cert_hours > 0 else "-60m:+20m"
        subprocess.run(["ssh-keygen", "-q", "-s", str(t / "ca"), "-I", "test", "-n", "josephrb", "-V", validity,
                        str(home / ".ssh" / "nersc.pub")], check=True)
        (t / "bin").mkdir()
        for name, body in (("ssh", STUB), ("pmset", O3.MSTUB), ("ioreg", O3.MSTUB), ("caffeinate", O3.MSTUB)):
            (t / "bin" / name).write_text(body)
            (t / "bin" / name).chmod(0o755)
        self.mark = t / "exec-marks"
        self.put = t / "put"
        self.put.mkdir()
        self.mirror = t / "mirror"          # the job root's files, as the remote stat/re-hash sees them
        self.mirror.mkdir()
        self.log = t / "ssh.log"
        self.log.write_text("")
        self.scen = t / "scenario.json"
        base = {"showquota": O3.quota("17.77"), "iris": O3.IRIS_1205, "name": NAME}
        self.scen.write_text(json.dumps({**base, **(scenario or {})}))
        self.sublog = t / "EAV139_LOG"
        self.out = t / "OUT"

    def set(self, **kw):
        self.scen.write_text(json.dumps({**json.loads(self.scen.read_text()), **kw}))

    def env(self):
        env = dict(os.environ)
        env.update({"PATH": f"{self.t / 'bin'}:{os.environ['PATH']}", "HOME": str(self.home),
                    "STUB_SCENARIO": str(self.scen), "STUB_LOG": str(self.log), "STUB_CLONE": str(self.clone),
                    "STUB_ROOT": ROOT, "STUB_PUT": str(self.put), "STUB_MIRROR": str(self.mirror),
                    "EAV139_LOG": str(self.sublog), "EAV139_COV2D_ACK": "TEST-NO-ACK", "EAV139_DIRECTOR_GO": "TEST-NO-GO",
                    "STUB_MARK": str(self.mark)})
        for k in ("EAV139_EXEMPT_JOBS", "POWER"):
            env.pop(k, None)
        return env

    def cleanup(self):
        self._td.cleanup()

    def run(self, *args):
        env = self.env()
        got = subprocess.run(["bash", "-c", "command -v ssh"], capture_output=True, text=True, env=env).stdout.strip()
        assert got == str(self.t / "bin" / "ssh"), f"ssh resolves to {got}, not the stub"
        p = subprocess.run(["bash", str(self.clone / K / CONNECT), *args], capture_output=True, text=True, env=env,
                           stdin=subprocess.DEVNULL)
        st = git("-C", str(self.clone), "status", "--porcelain")
        assert st == "", f"the connect left its checkout dirty: {st[:200]}"
        assert not self.mark.exists(), f"a Linux run executed a macOS tool: {self.mark.read_text()[:200]}"
        return p.returncode, p.stdout + p.stderr

    def calls(self):
        return [ln for ln in self.log.read_text().splitlines() if ln.strip()]


class RigCase(unittest.TestCase):
    def make(self, *a, **kw):
        r = Rig(*a, **kw)
        self.addCleanup(r.cleanup)
        return r


def inputs_read():
    """The inputs pvl_ratios.py reads, by its own config keys (pvl_ratios.py:88-117), and the env script."""
    c = SHARED["cfg"]
    r = c["rungs"][RUNG]
    return sorted({r["npz"]["path"], r["nc"]["e"]["path"], c["reference"]["path"], ENVSH,
                   *(v["path"] for v in c["vertices"].values())})


class TestDerivation(unittest.TestCase):
    def parent(self):
        return (WT / MC.PARENT).read_bytes()

    def test_parent_pin_is_the_live_parent(self):
        self.assertEqual(hashlib.sha256(self.parent()).hexdigest(), MC.PARENT_SHA256)

    def test_block_list_is_pinned(self):
        self.assertEqual([b[0] for b in MC.blocks("x", 1)], BLOCKS)

    def test_kept_lines_byte_for_byte_in_order(self):
        text, spans = MC.derive(self.parent(), "a" * 64 + " x", 1)
        plines = self.parent().decode().splitlines(keepends=True)
        inside = {k for _n, i, j in spans for k in range(i, j + 1)}
        kept = [ln for k, ln in enumerate(plines) if k not in inside]
        out = text.splitlines(keepends=True)
        it = iter(out)
        self.assertTrue(all(any(ln == o for o in it) for ln in kept), "a kept parent line is missing or out of order")
        news = "".join(b[3] for b in MC.blocks("a" * 64 + " x", 1)).splitlines(keepends=True)
        self.assertEqual(len(out), len(kept) + len(news))

    def test_parent_drift_refuses(self):
        with self.assertRaises(MC.Stop):
            MC.derive(self.parent() + b"\n", "x", 1)

    def test_an_anchor_that_is_not_once_refuses(self):
        p = self.parent()
        anchor = b'nodes = [l.split()[2] for l in sb if l.startswith("#SBATCH -N ") and len(l.split()) == 3]\n'
        for bad in (p.replace(anchor, b""), p.replace(anchor, anchor + anchor)):
            orig = MC.PARENT_SHA256
            try:
                MC.PARENT_SHA256 = hashlib.sha256(bad).hexdigest()
                with self.assertRaises(MC.Stop) as cm:
                    MC.derive(bad, "x", 1)
                self.assertIn("cpu-nodes", str(cm.exception))
            finally:
                MC.PARENT_SHA256 = orig

    def test_no_config_refuses(self):
        if (WT / MC.CONFIG).is_file():
            self.skipTest("config-139.json is committed")
        with self.assertRaises(MC.Stop) as cm:
            MC.files_sha(WT)
        self.assertIn("after order 3's FETCH", str(cm.exception))

    def test_pinned_files_cover_the_job_imports(self):
        """Independently of JOB_FILES: the launcher's python targets and every repo module they import by name."""
        want = {LAUNCHER, MC.CONFIG}
        sb = (WT / LAUNCHER).read_text()
        base = {"D": "", "V": "nd-unfolding/pv-ladder/", "K": K + "/"}
        steps = re.findall(r"^\s*for step in ([^;#]+); do", sb, re.M)
        self.assertEqual(len(steps), 1)
        todo = []
        for v, p in re.findall(r'"\$(D|V|K)/([^"]+\.py)"', sb):
            todo += [base[v] + p.replace("$step", s) for s in steps[0].split()] if "$step" in p else [base[v] + p]
        self.assertTrue(todo)
        dirs = ["nd-unfolding/pv-ladder", "3d-unfolding/genie", "3d-unfolding", "nd-unfolding", K,
                "docs/orchestration/state/v2-20261130/eavail139/binding-f0-ratios"]
        while todo:
            f = todo.pop()
            if f in want:
                continue
            want.add(f)
            src = (WT / f).read_text()
            for mod in set(re.findall(r"^\s*import (\w+)", src, re.M)) | set(re.findall(r"^\s*from (\w+) import", src, re.M)):
                if mod in ("ROOT", "unfold_3d_omnifold_unbinned"):     # gen5d_to_rootpreds.main only; load() is numpy
                    continue
                hits = [f"{d}/{mod}.py" for d in dirs if (WT / d / f"{mod}.py").is_file()]
                if hits:
                    todo.append(hits[0])
        self.assertEqual(sorted(want), sorted(MC.JOB_FILES))

    def test_need_bytes_from_the_deploy_receipt(self):
        kv = dict(re.findall(r"^(size-pack|size|tree_bytes): (\d+)$", MC.DEPLOY_SIZE.read_text(), re.M))
        self.assertEqual(MC.deploy_bytes(MC.DEPLOY_SIZE.read_text()) + MC.OUT_BYTES,
                         (int(kv["size-pack"]) + int(kv["size"])) * 1024 + int(kv["tree_bytes"]) + 64 * 2**20)

    def test_generated_connect_names_no_order3_artifact(self):
        text = (SHARED["clone"] / K / CONNECT).read_text()
        for w in ("INPUTS", "STAGE-PASS", "phi_t", "order3-receipt", "eav139_order3.sbatch", "staged"):
            self.assertNotIn(w, text)
        self.assertIn("NAME=" + NAME + "\n", text)
        self.assertIn("ROOT=" + ROOT + "\n", text)

    def test_committed_connect_is_the_derivation(self):
        if SHARED["fixture"]:
            self.skipTest("config-139.json not committed yet: the fixture connect is generated in setUpModule")
        rc = MC.main(["--check", str(HERE / CONNECT)])
        self.assertEqual(rc, 0)


class TestSubmit(RigCase):
    def submit(self, r, *extra):
        return r.run("submit", str(r.out), r.m, *extra)

    def test_usage_refusals_make_no_call(self):
        r = self.make()
        for args in ([], ["submit"], ["submit", str(r.out)], ["submit", "rel", r.m], ["submit", str(r.out), "x" * 40]):
            rc, out = r.run(*args)
            self.assertEqual(rc, 2, out)
        self.assertEqual(r.calls(), [])

    def test_check_only_makes_no_call(self):
        r = self.make()
        rc, out = self.submit(r, "--check-only")
        self.assertEqual(rc, 0, out)
        self.assertIn("local gates passed: 2k prep job, 11 pinned files", out)
        self.assertEqual(r.calls(), [])
        self.assertFalse(r.out.exists())

    def test_good_submit(self):
        r = self.make()
        rc, out = self.submit(r)
        self.assertEqual(rc, 0, out)
        self.assertEqual(r.sublog.read_text(), f"12345 1200 {NAME}\n")
        sb = [c for c in r.calls() if "sbatch --parsable" in c]
        self.assertEqual(len(sb), 1)
        opts = (f"--qos=debug --time=00:20:00 --job-name={NAME} --output={ROOT}/job-%j.out --error={ROOT}/job-%j.err")
        self.assertIn(f"sbatch --parsable {opts} {ROOT}/deploy/{LAUNCHER} {ROOT}/deploy {r.m} {ROOT}/out", sb[0])
        to = [c for c in r.calls() if "sbatch --test-only" in c]
        self.assertEqual(len(to), 1)
        self.assertIn(f"sbatch --test-only {opts}", to[0])
        self.assertEqual((r.put / "TEST-ONLY-STDIN").read_bytes(), (SHARED["clone"] / LAUNCHER).read_bytes())
        self.assertIn("m3246 CPU", out)
        self.assertIn("this job holds 0.33", out)

    def test_call_order(self):
        r = self.make()
        rc, out = self.submit(r)
        self.assertEqual(rc, 0, out)
        keys = ["squeue --all", "sacct -X -n -P -u josephrb", "showquota", "SYMLINK-COMPONENT", "stat -c '%X %s %n'",
                "sbatch --test-only", "git clone", "cat > " + ROOT + "/binding-files.sha256", "deploy; sha256sum",
                "timeout 120 iris", "squeue --all", "sbatch --parsable", "sacct -X -n -P -j 12345"]
        idx, pos = [], 0
        calls = r.calls()
        for k in keys:
            hit = next(i for i in range(pos, len(calls)) if k in calls[i])
            idx.append(hit)
            pos = hit + 1
        self.assertEqual(idx, sorted(idx))

    def test_canonical_and_purge_lists_are_the_inputs_read(self):
        r = self.make()
        rc, out = self.submit(r)
        self.assertEqual(rc, 0, out)
        can = next(c for c in r.calls() if "SYMLINK-COMPONENT" in c)
        listed = can.split("for p in ", 1)[1].split("; do", 1)[0].split()
        self.assertEqual(sorted(listed), sorted(inputs_read() + ["/pscratch/sd/j/josephrb"]))
        self.assertNotIn(ROOT, listed)
        st = next(c for c in r.calls() if "stat -c '%X %s %n'" in c)
        self.assertEqual(sorted(st.split("stat -c '%X %s %n'", 1)[1].rstrip('"').split()), inputs_read())
        self.assertNotIn(G.BKG_NAME, can)          # the bkg dump is not read by pvl_ratios.py

    def test_deploy_requires_a_new_root(self):
        r = self.make({"deploy_rc": 9})
        rc, out = self.submit(r)
        self.assertEqual(rc, 6, out)
        self.assertIn("the job root exists", out)
        dep = next(c for c in r.calls() if "git clone" in c)
        self.assertIn(f"test ! -e {ROOT} && test ! -L {ROOT} || exit 9; mkdir {ROOT};", dep)
        self.assertIn("umask 077", dep)
        self.assertNotIn("mkdir -p", dep)
        self.assertFalse(any("sbatch --parsable" in c for c in r.calls()))
        self.assertFalse(r.sublog.exists() and r.sublog.read_text())

    def test_canonical_refuses_before_test_only(self):
        r = self.make({"canonical_out": "MISSING " + ENVSH + "\n", "canonical_rc": 1})
        rc, out = self.submit(r)
        self.assertEqual(rc, 7, out)
        self.assertFalse(any("sbatch" in c for c in r.calls()))

    def test_purge_margin_refuses(self):
        r = self.make({"atime_age_days": 49})
        rc, out = self.submit(r)
        self.assertEqual(rc, 7, out)
        self.assertIn("STAGE FIRST", out)
        self.assertFalse(any("git clone" in c for c in r.calls()))

    def test_remote_digest_mismatch(self):
        r = self.make({"corrupt_sha": "pvl_ratios.py"})
        rc, out = self.submit(r)
        self.assertEqual(rc, 7, out)
        self.assertIn("remote digests differ", out)
        self.assertFalse(any("sbatch --parsable" in c for c in r.calls()))

    def test_remote_sha_covers_every_pinned_file(self):
        r = self.make()
        rc, out = self.submit(r)
        self.assertEqual(rc, 0, out)
        call = next(c for c in r.calls() if "deploy; sha256sum" in c)
        self.assertEqual(sorted(call.split("sha256sum", 1)[1].rstrip('"').split()), sorted(MC.JOB_FILES))

    def test_fence(self):
        r = self.make({"squeue": f"999|{NAME}|PENDING\n"})
        rc, out = self.submit(r)
        self.assertEqual(rc, 5, out)
        r2 = self.make({"squeue2": "998|enss0_x|RUNNING\n"})
        rc, out = self.submit(r2)
        self.assertEqual(rc, 5, out)
        self.assertFalse(any("sbatch --parsable" in c for c in r2.calls()))

    def test_cpu_gate_reads_the_launcher_nodes(self):
        iris = re.sub(r"^(m3246\s+\S+\s+\S+\s+)(\S+)(\s+)(\S+)", lambda m: f"{m[1]}100.0{m[3]}120.0",
                      O3.IRIS_1205, count=1, flags=re.M)
        r = self.make({"iris": iris})
        rc, out = self.submit(r)
        self.assertEqual(rc, 7, out)
        self.assertIn("the job holds 0.33 node-h", out)
        self.assertFalse(any("sbatch --parsable" in c for c in r.calls()))

    def test_out_exists_refuses(self):
        r = self.make()
        r.out.mkdir()
        rc, out = self.submit(r)
        self.assertEqual(rc, 3, out)
        self.assertEqual(r.calls(), [])


def ratio_files(cfg, drop=None, extra=None, inputs=None, bad_vertex=None):
    """The prep's ratio files as pvl_ratios.py writes them (pvl_ratios.py:58-71,104-157), from the config."""
    pin = lambda s: {"path": s["path"], "sha256": s["sha256"]}
    rc = cfg["rungs"][RUNG]
    wi = {"npz": pin(rc["npz"]), "cv": pin(rc["nc"]["e"]), "reference": pin(cfg["reference"])}
    wi.update({n: pin(v) for n, v in cfg["vertices"].items()})
    files = {"tune_v1.json": json.dumps({"schema": "pvl-ratio/1", "vertex": "tune_v1", "r": [1.0]}).encode()}
    for n in cfg["vertices"]:
        src = wi[n] if n != bad_vertex else {"path": "x", "sha256": "0" * 64}
        files[n + ".json"] = json.dumps({"schema": "pvl-ratio/1", "vertex": n, "source": src,
                                         "reference": wi["reference"], "r": [1.01]}).encode()
        files[n + "_sq.json"] = json.dumps({"schema": "pvl-ratio/1", "vertex": n + "_sq", "fallback_of": n}).encode()
    sha = {f: hashlib.sha256(b).hexdigest() for f, b in files.items()}
    verts = {"tune_v1": {"ratio_file": "tune_v1.json", "ratio_sha256": sha["tune_v1.json"], "identity": True}}
    for n in cfg["vertices"]:
        verts[n] = {"ratio_file": n + ".json", "ratio_sha256": sha[n + ".json"]}
        verts[n + "_sq"] = {"ratio_file": n + "_sq.json", "ratio_sha256": sha[n + "_sq.json"], "fallback_of": n}
    files["ratios.json"] = json.dumps({"schema": "pvl-ratios/1", "rung": RUNG, "inputs": inputs or wi,
                                       "vertices": verts}).encode()
    if drop:
        files.pop(drop)
    return {f"prep/ratios/{RUNG}/{f}": b for f, b in files.items()} | (extra or {})


def fetch_scenario(rig, files=None, job_out=None, state="COMPLETED", qos="debug", listing=None, members=None):
    cfg = SHARED["cfg"]
    files = ratio_files(cfg) if files is None else files
    for rel, b in files.items():
        q = rig.mirror / "out" / rel
        q.parent.mkdir(parents=True, exist_ok=True)
        q.write_bytes(b)
    tarm = {"./" + rel: b for rel, b in files.items()}
    tarm["./inventory/prep-cdef.jsonl"] = b"{}\n"
    tarm["./logs/env-prep-12345.log"] = b"env\n"
    tarm.update(members or {})
    tar = rig.t / "out.tar"
    O3.make_tar(tar, tarm)
    rig.sublog.write_text(f"12345 1200 {NAME}\n")
    lst = listing if listing is not None else [
        f"{hashlib.sha256(b).hexdigest()}  ./{rel[len('prep/'):]}" for rel, b in sorted(files.items())
        if rel.startswith("prep/")]
    lines = job_out if job_out is not None else (
        [f"[pvl] config-139 sha256 {SHARED['cfg_sha']}"] + [f"[pvl] {RUNG} {n}: tiers {{}}" for n in cfg["vertices"]]
        + lst + ["[pvl] prep rc=0 end=2026-12-15T01:02:03Z"])
    return {"job_row": f"12345|{NAME}|{state}|0:0|318|billing=256,cpu=256,mem=487802M,node=1|{qos}|m3246|10G\n",
            "steps_rows": "12345.batch|10G|12G|318\n", "job_out": "\n".join(lines) + "\n", "tar": str(tar)}


class TestFetch(RigCase):
    def fetch(self, r, **kw):
        r.set(**fetch_scenario(r, **kw))
        return r.run("fetch", "12345", str(r.out), r.m)

    def nfiles(self):
        return 1 + 1 + 2 * len(SHARED["cfg"]["vertices"])

    def test_good_fetch(self):
        r = self.make()
        rc, out = self.fetch(r)
        self.assertEqual(rc, 0, out)
        self.assertIn(f"EVIDENCE OK: {self.nfiles()} ratio files", out)
        self.assertIn(f"remote re-hash of {self.nfiles()} ratio files OK", out)
        tarcall = next(c for c in r.calls() if "tar --null" in c)
        self.assertIn(f"cd {ROOT}/out", tarcall)
        self.assertNotIn("deploy", tarcall)
        self.assertTrue((r.out / "out" / "prep" / "ratios" / RUNG / "ratios.json").is_file())
        self.assertTrue((r.out / "out" / "inventory" / "prep-cdef.jsonl").is_file())

    def test_unlogged_job_makes_no_call(self):
        r = self.make()
        rc, out = r.run("fetch", "12345", str(r.out), r.m)
        self.assertEqual(rc, 3, out)
        self.assertEqual(r.calls(), [])

    def test_wrong_qos_or_state(self):
        for kw in ({"qos": "regular"}, {"state": "FAILED"}):
            r = self.make()
            rc, out = self.fetch(r, **kw)
            self.assertEqual(rc, 7, out)
            self.assertIn("is not one COMPLETED 0:0 debug m3246", out)

    def test_missing_vertex_file(self):
        name = sorted(SHARED["cfg"]["vertices"])[0]
        r = self.make()
        rc, out = self.fetch(r, files=ratio_files(SHARED["cfg"], drop=name + ".json"))
        self.assertEqual(rc, 7, out)
        self.assertIn("not exactly the ratio files", out)

    def test_a_cells_file_is_refused(self):
        r = self.make()
        rc, out = self.fetch(r, files=ratio_files(SHARED["cfg"], extra={f"prep/cells/{RUNG}.json": b"{}"}))
        self.assertEqual(rc, 7, out)
        self.assertIn("not exactly the ratio files", out)

    def test_listed_sha_must_match(self):
        files = ratio_files(SHARED["cfg"])
        lst = [f"{'0' * 64 if 'tune_v1' in rel else hashlib.sha256(b).hexdigest()}  ./{rel[5:]}"
               for rel, b in sorted(files.items())]
        r = self.make()
        rc, out = self.fetch(r, listing=lst)
        self.assertEqual(rc, 7, out)
        self.assertIn("the job listed", out)

    def test_ratios_inputs_must_be_the_config_pins(self):
        cfg = SHARED["cfg"]
        wrong = {"npz": {"path": "/pscratch/x.npz", "sha256": "1" * 64}}
        r = self.make()
        rc, out = self.fetch(r, files=ratio_files(cfg, inputs=wrong))
        self.assertEqual(rc, 7, out)
        self.assertIn("ratios.json: schema, rung or inputs", out)
        r2 = self.make()
        rc, out = self.fetch(r2, files=ratio_files(cfg, bad_vertex=sorted(cfg["vertices"])[0]))
        self.assertEqual(rc, 7, out)
        self.assertIn("is not the config vertex at its pins", out)

    def test_prep_lines(self):
        cfg_line = f"[pvl] config-139 sha256 {SHARED['cfg_sha']}"
        files = ratio_files(SHARED["cfg"])
        lst = [f"{hashlib.sha256(b).hexdigest()}  ./{rel[5:]}" for rel, b in sorted(files.items())]
        end = "[pvl] prep rc=0 end=2026-12-15T01:02:03Z"
        for lines, why in (([cfg_line] + lst + ["[pvl] prep rc=1 end=2026-12-15T01:02:03Z"], "prep rc=0"),
                           ([f"[pvl] config-139 sha256 {'2' * 64}"] + lst + [end], "config-139 sha256"),
                           ([cfg_line] + lst + [end, end], "prep rc=0"),
                           ([cfg_line, "[pvl] ratios L-5D-PV failed"] + lst + [end], "refusing or failed")):
            r = self.make()
            rc, out = self.fetch(r, job_out=lines)
            self.assertEqual(rc, 7, (why, out))
            self.assertIn(why, out)

    def test_remote_rehash_must_match(self):
        r = self.make()
        r.set(**fetch_scenario(r))
        (r.mirror / "out" / "prep" / "ratios" / RUNG / "tune_v1.json").write_bytes(b"changed")
        rc, out = r.run("fetch", "12345", str(r.out), r.m)
        self.assertEqual(rc, 7, out)

    def test_remote_stat_refuses_links(self):
        r = self.make()
        r.set(**fetch_scenario(r))
        q = r.mirror / "out" / "prep" / "ratios" / RUNG / "tune_v1.json"
        os.link(q, r.t / "extra-link")
        rc, out = r.run("fetch", "12345", str(r.out), r.m)
        self.assertEqual(rc, 7, out)
        self.assertIn("not a regular single-link file", out)

    def test_tar_members_refused(self):
        for m in ({"./deploy/x.json": b"{}"}, {"./prep/x.npz": b"z"}, {"./top.json": b"{}"}, {"./logs/x.json": b"{}"}):
            r = self.make()
            rc, out = self.fetch(r, members=m)
            self.assertEqual(rc, 7, (m, out))
            self.assertIn("REFUSED: tar member", out)

    def test_stop_line(self):
        cfg_line = f"[pvl] config-139 sha256 {SHARED['cfg_sha']}"
        r = self.make()
        rc, out = self.fetch(r, job_out=[cfg_line, "[STOP] something"])
        self.assertEqual(rc, 8, out)
        self.assertTrue((r.out / "STOP-LINES.txt").read_text().startswith("[STOP] something"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
