#!/usr/bin/env python3
"""Harness for step 2k's generated prep connect (eav139_2k_prep_connect.sh). No NERSC: every case runs the REAL connect
from a sparse clone whose origin is a local bare repository, with a throwaway SSH CA cert as the NERSC cert and a stub
`ssh` first on PATH that answers each remote call from a scenario file. The stub computes the deploy's sha256s from
the clone and the fetch's remote stat/re-hash from a local mirror of the job root, so the digest checks run for real.
The fetch's remote listing (find) and, unless a case supplies a canned tar, its remote tar run FOR REAL on that mirror:
the stub executes the connect's own remote command with the job root rewritten to the mirror.

Until order 3's FETCH commits config-139.json, setUpModule commits a FIXTURE receipt, the config the clone's
make_pvl_config139.py writes from it, and the connect make_connect_2k.render gives, on top of HEAD in the clone, and
pushes that as the bare origin's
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
import pvl_lib as L  # noqa: E402  (the rung grid, independently of make_connect_2k's ast read)

GRID = MC.rung_grid(WT)
AXES = list(L.RUNGS[RUNG][1])
FINE = {a: [float(x) for x in L.FINE[a]] for a in AXES}
NC = 1
for _a in AXES:
    NC *= len(FINE[_a]) - 1

# the pinned block list (a new replacement needs this file edited)
BLOCKS = ["header", "constants", "gates-echo", "paths", "jobscript", "deploy", "remote-sha", "gate-comment", "gate-binds", "nodes",
          "nodes-msg", "gate-arg", "submit", "fetch-tar", "evidence", "stat-comment", "rehash-msg", "final-echo"]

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
        out(sc.get("job_err", ""))
    if "sha256sum -- /pscratch/" in cmd:                         # the fetch's remote walk + re-hash of the inputs
        paths = cmd.split("sha256sum -- ", 1)[1].rstrip('"').split()
        pins = sc["input_pins"]
        if sc.get("input_link"):
            out("INPUT-LINK " + sc["input_link"] + "\n", 1)
        out("".join(f"{'0' * 64 if p == sc.get('input_bad') else pins[p]}  {p}\n" for p in paths))
    if "find . -mindepth 1" in cmd or ("tar --null" in cmd and "tar" not in sc):
        # the connect's own remote command, run here with the job root rewritten to the local mirror
        import subprocess
        remote = cmd[cmd.index("/usr/bin/env -i"):].replace(root, mirror)
        p = subprocess.run(["bash", "-c", remote], stdout=subprocess.PIPE)
        sys.stdout.buffer.write(p.stdout); sys.stdout.flush()
        sys.exit(p.returncode)
    if "tar --null" in cmd:
        sys.stdout.buffer.write(open(sc["tar"], "rb").read()); sys.exit(0)
    sys.stderr.write("STUB: unexpected command: " + cmd + "\n"); sys.exit(97)
''').lstrip()

MIN_FREE = 10 * 10**9
SHARED = {}


def git(*a, cwd=None, env=None):
    return subprocess.run(["git", *a], cwd=cwd, capture_output=True, text=True, check=True, env=env).stdout.strip()


def setUpModule():
    raise unittest.SkipTest("the connect is retired (the director, STOP-FILE-1223, 2026-12-23) and refuses on line 2; "
                            "test_retired.py in binding-order3 checks that. These cases ran on the live bytes: "
                            "git show 3ead892a8f92452cc28d42a94d9d0706770ac597")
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
    real_rcpt = []          # read 2: once config-139.json is committed, the order 3 receipt it records (render reads it)
    if (WT / MC.CONFIG).is_file():
        real_rcpt = [json.loads((WT / MC.CONFIG).read_text())["generated_by"]["sources"]["order3_receipt"]["path"]]
    sparse = sorted({K + "/", MC.PARENT, "docs/orchestration/fleet-hosts.txt", "docs/orchestration/fleet-power/",
                     *MC.JOB_FILES, *(G.BASE, G.INPUTS139, G.ANCHOR, G.UA_MANIFEST), *real_rcpt})
    subprocess.run(["git", "-C", str(clone), "sparse-checkout", "set", "--no-cone", *sparse], check=True)
    subprocess.run(["git", "-C", str(clone), "checkout", "-q", "main"], check=True)
    fixture = not (clone / MC.CONFIG).is_file()
    idn = {"GIT_AUTHOR_NAME": "zz-test", "GIT_AUTHOR_EMAIL": "zz@invalid", "GIT_COMMITTER_NAME": "zz-test",
           "GIT_COMMITTER_EMAIL": "zz@invalid", "PATH": os.environ["PATH"], "HOME": str(t)}
    rerendered = False
    if fixture:   # a FIXTURE receipt, config and connect, committed on top of HEAD (the real ones come after the FETCH)
        rdir = clone / K / "receipts" / "zz-fixture-order3"
        rdir.mkdir(parents=True)
        rcpt = TB.receipt(rdir)
        git("-C", str(clone), "add", str(rcpt.relative_to(clone)), env=idn)
        git("-C", str(clone), "commit", "-q", "--no-verify", "-m", "zz fixture order 3 receipt", env=idn)
        subprocess.run([sys.executable, "-I", "-B", str(clone / K / "make_pvl_config139.py"), "--receipt", str(rcpt),
                        "--out", str(clone / MC.CONFIG)], check=True, capture_output=True, cwd=str(clone))
        text = MC.render(clone)
        (clone / K / CONNECT).write_text(text)
        (clone / K / CONNECT).chmod(0o755)
        git("-C", str(clone), "add", MC.CONFIG, f"{K}/{CONNECT}", env=idn)
        git("-C", str(clone), "commit", "-q", "--no-verify", "-m", "zz fixture config + connect", env=idn)
        git("-C", str(clone), "push", "-q", "origin", "HEAD:main", env=idn)
    else:   # KI-153 (5): the behaviour tests run the connect THIS checkout's generator renders, never only the
        # committed one. A `connect` mutant changes make_connect_2k.py, and its named test must see the mutated
        # connect. Without a mutant the render equals the committed file, so nothing is committed; the repo file's
        # own drift is test_committed_connect_is_the_derivation's job (it checks HERE, not this clone).
        text = MC.render(clone)
        cp = clone / K / CONNECT
        if cp.read_text() != text:
            cp.write_text(text)
            cp.chmod(0o755)
            git("-C", str(clone), "add", f"{K}/{CONNECT}", env=idn)
            git("-C", str(clone), "commit", "-q", "--no-verify", "-m", "zz re-rendered connect", env=idn)
            git("-C", str(clone), "push", "-q", "origin", "HEAD:main", env=idn)
            rerendered = True
    m = git("-C", str(clone), "rev-parse", "HEAD")
    cfg = json.loads((clone / MC.CONFIG).read_text())
    rc = cfg["rungs"][RUNG]
    pins = {rc["npz"]["path"]: rc["npz"]["sha256"], rc["nc"]["e"]["path"]: rc["nc"]["e"]["sha256"],
            cfg["reference"]["path"]: cfg["reference"]["sha256"]}
    pins.update({v["path"]: v["sha256"] for v in cfg["vertices"].values()})
    code = {f: hashlib.sha256((clone / "nd-unfolding/pv-ladder" / f).read_bytes()).hexdigest()
            for f in ("pvl_ratios.py", "pvl_lib.py")}
    fpins = {rel: hashlib.sha256((clone / rel).read_bytes()).hexdigest() for rel in MC.JOB_FILES}
    SHARED.update(bare=bare, clone=clone, m=m, fixture=fixture, rerendered=rerendered, cfg=cfg, input_pins=pins,
                  code=code, pins=fpins, cfg_sha=hashlib.sha256((clone / MC.CONFIG).read_bytes()).hexdigest())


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
        base = {"showquota": O3.quota("17.77"), "iris": O3.IRIS_1205, "name": NAME, "input_pins": SHARED["input_pins"]}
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
    """The inputs pvl_ratios.py reads, by its own config keys (pvl_ratios.py:88-117); no env script (E7)."""
    c = SHARED["cfg"]
    r = c["rungs"][RUNG]
    return sorted({r["npz"]["path"], r["nc"]["e"]["path"], c["reference"]["path"],
                   *(v["path"] for v in c["vertices"].values())})


class TestDerivation(unittest.TestCase):
    def parent(self):
        return (WT / MC.PARENT).read_bytes()

    def test_parent_pin_is_the_live_parent(self):
        self.assertEqual(hashlib.sha256(self.parent()).hexdigest(), MC.PARENT_SHA256)

    def test_block_list_is_pinned(self):
        self.assertEqual([b[0] for b in MC.blocks("x", 1, GRID)], BLOCKS)

    def test_kept_lines_byte_for_byte_in_order(self):
        text, spans = MC.derive(self.parent(), "a" * 64 + " x", 1, GRID)
        plines = self.parent().decode().splitlines(keepends=True)
        inside = {k for _n, i, j in spans for k in range(i, j + 1)}
        kept = [ln for k, ln in enumerate(plines) if k not in inside]
        out = text.splitlines(keepends=True)
        it = iter(out)
        self.assertTrue(all(any(ln == o for o in it) for ln in kept), "a kept parent line is missing or out of order")
        news = "".join(b[3] for b in MC.blocks("a" * 64 + " x", 1, GRID)).splitlines(keepends=True)
        self.assertEqual(len(out), len(kept) + len(news))

    def test_parent_drift_refuses(self):
        with self.assertRaises(MC.Stop):
            MC.derive(self.parent() + b"\n", "x", 1, GRID)

    def test_an_anchor_that_is_not_once_refuses(self):
        p = self.parent()
        anchor = b'nodes = [l.split()[2] for l in sb if l.startswith("#SBATCH -N ") and len(l.split()) == 3]\n'
        for bad in (p.replace(anchor, b""), p.replace(anchor, anchor + anchor)):
            orig = MC.PARENT_SHA256
            try:
                MC.PARENT_SHA256 = hashlib.sha256(bad).hexdigest()
                with self.assertRaises(MC.Stop) as cm:
                    MC.derive(bad, "x", 1, GRID)
                self.assertIn("nodes:", str(cm.exception))
            finally:
                MC.PARENT_SHA256 = orig

    def test_gate_binds_checks_the_launchers_long_forms(self):
        # 12-15: the m3246_g gate's own program, cut from the derived connect, run on planted launchers (the rig
        # deploys the committed launcher only)
        text, _ = MC.derive(self.parent(), "a" * 64 + " x", 1, GRID)
        m = re.search(r"# the m3246_g balance gate.*?python3 -I -B -c '\n(.*?)' \\\n", text, re.S)
        self.assertIsNotNone(m)
        prog = m.group(1)
        self.assertIn('"#SBATCH --account=m3246_g"', prog)
        self.assertNotIn('"#SBATCH -A m3246_g"', prog)
        sb0 = (WT / LAUNCHER).read_text()
        with tempfile.TemporaryDirectory() as d:
            iris = Path(d, "iris.txt"); iris.write_text(O3.IRIS_1205)
            def gate(sb):
                p = Path(d, "l.sh"); p.write_text(sb)
                return subprocess.run([sys.executable, "-I", "-B", "-c", prog, str(iris), "1200", str(p)],
                                      capture_output=True, text=True)
            ok = gate(sb0)
            self.assertEqual(ok.returncode, 0, ok.stderr)
            self.assertIn("m3246_g GPU:", ok.stdout)
            self.assertIn("this job holds 0.33", ok.stdout)
            bad = {"cpu account": sb0.replace("#SBATCH --account=m3246_g", "#SBATCH --account=m3246"),
                   "no account": sb0.replace("#SBATCH --account=m3246_g\n", ""),
                   "cpu node": sb0.replace("#SBATCH --constraint=gpu", "#SBATCH --constraint=cpu"),
                   "no constraint": sb0.replace("#SBATCH --constraint=gpu\n", ""),
                   "short account after": sb0.replace("#SBATCH --nodes=1", "#SBATCH --nodes=1\n#SBATCH -A m3246"),
                   "short constraint after": sb0.replace("#SBATCH --nodes=1", "#SBATCH --nodes=1\n#SBATCH -C cpu"),
                   "doubled account": sb0.replace("#SBATCH --account=m3246_g", "#SBATCH --account=m3246_g\n#SBATCH --account=m3246_g"),
                   "two node lines": sb0.replace("#SBATCH --nodes=1", "#SBATCH --nodes=1\n#SBATCH --nodes=2")}
            for k, sb in bad.items():
                with self.subTest(k=k):
                    self.assertNotEqual(sb, sb0, k)
                    self.assertNotEqual(gate(sb).returncode, 0, k)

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

    def test_kept_parent_lines_named_here(self):
        """Test-owned literals: order 3 lines the derivation must keep verbatim (the cert, the fence, the
        registration, the STOP lines, the remote stat), whatever the generator's own spans say."""
        text = (SHARED["clone"] / K / CONNECT).read_text().splitlines()
        parent = self.parent().decode().splitlines()
        kept = ['left=$(set -o pipefail; TZ=UTC ssh-keygen -L -f "$HOME/.ssh/nersc-cert.pub" | python3 -I -B -c \'',
                '[ "$left" -gt "$NEED" ] 2>/dev/null || refuse 4 "the NERSC cert has under $NEED s left ($left)"',
                '  reg_row() {',
                # KI 122/123/129 (12-16) + read 1: the supervised ssh_live and its alive(), the rec helper, and the [STOP]
                # scan of stdout AND stderr (binary-safe)
                'alive() {', 'ssh_live() {', 'rec() {',
                '  STOPS=$(grep -a -h \'^\\[STOP\\]\' "$OUT/job.out" "$OUT/job.err") && sgrc=0 || sgrc=$?   # && || : safe under errexit',
                '  ssh_live "$HOST" "${RB[*]} \\"cd $ROOT && stat -c \'%F|%h|%s|%n\' -- $(awk \'{ printf "%s ", $2 }\' "$OUT/products.sha256")\\"" \\']
        for ln in kept:
            with self.subTest(line=ln[:50]):
                self.assertEqual(parent.count(ln), 1, ln)
                self.assertEqual(text.count(ln), 1, ln)
        new = '  cmp -s "$OUT/products.sha256" "$OUT/products-remote.sha256" || refuse 7 "the remote ratio files differ from the fetched digests"'
        self.assertEqual(text.count(new), 1)

    def test_rung_grid_is_pvl_lib(self):
        """The evidence's axes and edges are pvl_lib's (imported here), as JSON argv of the generated connect."""
        self.assertEqual(GRID, (AXES, FINE))
        text = (SHARED["clone"] / K / CONNECT).read_text()
        self.assertEqual(text.count("'" + json.dumps(AXES, separators=(",", ":")) + "'"), 1)
        self.assertEqual(text.count("'" + json.dumps(FINE, separators=(",", ":")) + "'"), 1)
        self.assertEqual(NC, 65856)

    def test_generated_connect_parses(self):
        """bash -n on the generated connect: an apostrophe inside a single-quoted python block breaks it (read 2 fix)."""
        p = subprocess.run(["bash", "-n", str(SHARED["clone"] / K / CONNECT)], capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stderr)

    def test_no_env_script_or_placeholder(self):
        text = (SHARED["clone"] / K / CONNECT).read_text()
        for w in ("setup_salloc_env", "ENVSH", "__RUNG__", "__AXES__", "__FINE__"):
            self.assertNotIn(w, text)

    def test_check_wants_bytes_regular_file_and_exec_bit(self):
        orig = MC.REPO
        MC.REPO = SHARED["clone"]
        try:
            with tempfile.TemporaryDirectory() as td:
                good = Path(td) / "c.sh"
                good.write_bytes((SHARED["clone"] / K / CONNECT).read_bytes())
                good.chmod(0o755)
                self.assertEqual(MC.main(["--check", str(good)]), 0)
                crlf = Path(td) / "crlf.sh"
                crlf.write_bytes(good.read_bytes().replace(b"\n", b"\r\n"))
                crlf.chmod(0o755)
                link = Path(td) / "link.sh"
                link.symlink_to(good)
                noexec = Path(td) / "noexec.sh"
                noexec.write_bytes(good.read_bytes())
                noexec.chmod(0o644)
                part = Path(td) / "part.sh"
                part.write_bytes(good.read_bytes())
                part.chmod(0o645)
                for bad in (crlf, link, noexec, part):
                    with self.subTest(case=bad.name):
                        self.assertEqual(MC.main(["--check", str(bad)]), 1)
        finally:
            MC.REPO = orig

    def test_config_must_be_the_generator_output_on_a_tracked_receipt(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "zz-repo"
            for rel in (f"{K}/make_pvl_config139.py", G.BASE, G.INPUTS139, G.ANCHOR, G.UA_MANIFEST):
                (root / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(WT / rel, root / rel)
            env = {"PATH": "/usr/bin:/bin", "HOME": td, "GIT_CONFIG_NOSYSTEM": "1"}
            g = lambda *a: subprocess.run(["git", "-C", str(root), *a], check=True, capture_output=True, env=env)
            g("init", "-q")
            g("add", "-A")
            g("-c", "user.name=zz", "-c", "user.email=zz@zz.invalid", "commit", "-q", "-m", "zz base")
            rdir = root / K / "receipts" / "zz"
            rdir.mkdir(parents=True)
            rcpt = TB.receipt(rdir)
            gen = [sys.executable, "-I", "-B", str(root / K / "make_pvl_config139.py"), "--receipt"]
            subprocess.run(gen + [str(rcpt), "--out", str(root / MC.CONFIG)], check=True, capture_output=True)
            notc = "is not committed at HEAD with these bytes"
            with self.assertRaises(MC.Stop) as cm:                    # an untracked receipt
                MC.config_is_derived(root)
            self.assertIn(notc, str(cm.exception))
            g("add", str(rcpt.relative_to(root)))
            with self.assertRaises(MC.Stop) as cm:                    # a staged, uncommitted receipt (read 2)
                MC.config_is_derived(root)
            self.assertIn(notc, str(cm.exception))
            g("-c", "user.name=zz", "-c", "user.email=zz@zz.invalid", "commit", "-q", "-m", "zz receipt")
            MC.config_is_derived(root)                                 # the good case
            rb = rcpt.read_bytes()
            rcpt.write_bytes(rb + b" ")                                # committed, then changed in the tree
            with self.assertRaises(MC.Stop) as cm:
                MC.config_is_derived(root)
            self.assertIn(notc, str(cm.exception))
            rcpt.write_bytes(rb)
            good = (root / MC.CONFIG).read_bytes()
            for bad in (good + b" ", good.replace(b"\n", b"\r\n")):    # drift; CRLF, which --check would accept
                (root / MC.CONFIG).write_bytes(bad)
                with self.assertRaises(MC.Stop) as cm:
                    MC.config_is_derived(root)
                self.assertIn("is not make_pvl_config139.py's output", str(cm.exception))
            (root / MC.CONFIG).write_bytes(good)
            outside = Path(td) / "order3-receipt.json"
            shutil.copyfile(rcpt, outside)
            (root / MC.CONFIG).unlink()
            subprocess.run(gen + [str(outside), "--out", str(root / MC.CONFIG)], check=True, capture_output=True)
            with self.assertRaises(MC.Stop) as cm:                    # a receipt outside the checkout
                MC.config_is_derived(root)
            self.assertIn("is not a repo-relative regular file", str(cm.exception))

    def test_render_checks_the_config(self):
        orig = MC.config_is_derived

        def called(repo):
            raise MC.Stop("zz-config-check-called")
        MC.config_is_derived = called
        try:
            with self.assertRaises(MC.Stop) as cm:
                MC.render(SHARED["clone"])
            self.assertIn("zz-config-check-called", str(cm.exception))
        finally:
            MC.config_is_derived = orig

    def test_committed_connect_is_the_derivation(self):
        if SHARED["fixture"]:
            self.skipTest("config-139.json not committed yet: the fixture connect is generated in setUpModule")
        rc = MC.main(["--check", str(HERE / CONNECT)])
        self.assertEqual(rc, 0)

    def test_the_clone_connect_was_not_rerendered(self):
        # D03 (director, KI-153 (5)): without a mutant, setUpModule's render equals the clone's committed connect, so
        # nothing was re-committed. True here means the clone's generator and committed connect disagree, which the
        # re-render would otherwise paper over (a connect mutant makes it True, as it should).
        self.assertFalse(SHARED["rerendered"], "setUpModule re-rendered the connect: generator and committed differ")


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
        self.assertIn("m3246_g GPU: allocated 180000.0, charged 159803.2, remaining 20196.8 node-h", out)
        self.assertIn("this job holds 0.33", out)
        self.assertTrue((r.out / "gpu-balance.txt").is_file())
        self.assertFalse((r.out / "cpu-balance.txt").exists())

    def test_input_rehash_before_the_job(self):
        # KI 129 (read 2's SUBMIT residual): a wrong-bytes input refuses before --test-only, the deploy and sbatch
        r = self.make()
        r.set(input_bad=inputs_read()[0])
        rc, out = self.submit(r)
        self.assertEqual(rc, 7, out)
        self.assertIn("an input is not at its config-139.json pin before the job", out)
        for k in ("sbatch --test-only", "git clone", "sbatch --parsable"):
            self.assertFalse(any(k in c for c in r.calls()), k)

    def test_input_rehash_before_the_job_covers_exactly_the_inputs_read(self):
        r = self.make()
        rc, out = self.submit(r)
        self.assertEqual(rc, 0, out)
        pre = [c for c in r.calls() if "sha256sum -- /pscratch/" in c]
        self.assertEqual(len(pre), 1, pre)
        self.assertEqual(sorted(pre[0].split("sha256sum -- ", 1)[1].rstrip('"').split()), inputs_read())
        self.assertEqual((r.out / "inputs-pre.sha256").read_text(), (r.out / "inputs-pre-remote.sha256").read_text())

    def test_input_rows_refuse_two_pins_for_one_path(self):
        # read 1 #15: a path listed twice with different pins refuses (a dict would keep one pin and pass the other's
        # bytes); the same pin twice is one row. The program is MC.INPUT_ROWS, used before and after the job.
        lines = (SHARED["clone"] / K / CONNECT).read_text().split("\n")
        progs = []      # each `python3 -I -B -c '` program of the generated connect that builds the input rows
        for i, l in enumerate(lines):
            if l.endswith("python3 -I -B -c '"):
                j = next(k for k in range(i + 1, len(lines)) if lines[k].endswith("' \\"))
                body = "\n".join(lines[i + 1:j + 1])[:-3]
                if "pairs = [" in body:
                    progs.append(body)
        self.assertEqual(len(progs), 2, "the pre-job and post-job input-row programs")
        def cfg(vpin):
            return {"rungs": {MC.RUNG: {"npz": {"path": "/pscratch/a.npz", "sha256": "a" * 64},
                                        "nc": {"e": {"path": "/pscratch/e.nc", "sha256": "b" * 64}}}},
                    "reference": {"path": "/pscratch/ref.npz", "sha256": "c" * 64},
                    "vertices": {"v1": {"path": "/pscratch/a.npz", "sha256": vpin}}}
        with tempfile.TemporaryDirectory() as t:
            for (vpin, ok), prog in [(c, q) for c in (("d" * 64, False), ("a" * 64, True)) for q in progs]:
                f = Path(t) / "c.json"
                f.write_text(json.dumps(cfg(vpin)))
                p = subprocess.run([sys.executable, "-I", "-B", "-c", prog, str(f), MC.RUNG], capture_output=True, text=True)
                with self.subTest(vpin=vpin[:1], prog=progs.index(prog)):
                    if ok:
                        self.assertEqual(p.returncode, 0, p.stderr)
                        self.assertEqual(p.stdout.count("/pscratch/a.npz"), 1)
                    else:
                        self.assertNotEqual(p.returncode, 0)
                        self.assertIn("an input path has two different pins: ['/pscratch/a.npz']", p.stderr)

    def test_call_order(self):
        r = self.make()
        rc, out = self.submit(r)
        self.assertEqual(rc, 0, out)
        keys = ["squeue --all", "sacct -X -n -P -u josephrb", "showquota", "SYMLINK-COMPONENT", "stat -c '%X %s %n'",
                "sha256sum -- /pscratch/", "sbatch --test-only", "git clone", "cat > " + ROOT + "/binding-files.sha256", "deploy; sha256sum",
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
        r = self.make({"canonical_out": "MISSING " + inputs_read()[0] + "\n", "canonical_rc": 1})
        rc, out = self.submit(r)
        self.assertEqual(rc, 7, out)
        self.assertFalse(any("sbatch" in c for c in r.calls()))

    def canonical_cmd(self):
        r = self.make()
        rc, out = self.submit(r)
        self.assertEqual(rc, 0, out)
        can = next(c for c in r.calls() if "SYMLINK-COMPONENT" in c)
        return can[can.index("/usr/bin/env -i"):]

    def test_canonical_command_run_for_real(self):
        """The connect's own canonical remote command, run here with /pscratch/sd/j/josephrb rewritten to a temp
        scratch: regular files pass; a directory, a missing input or a symlinked component refuses."""
        cmd = self.canonical_cmd()
        with tempfile.TemporaryDirectory() as td:
            scr = Path(td) / "scr"
            local = cmd.replace("/pscratch/sd/j/josephrb", str(scr))

            def lay(kind=None, which=0):
                if scr.exists():
                    shutil.rmtree(scr)
                scr.mkdir()
                for k, pth in enumerate(inputs_read()):
                    q = scr / pth[len("/pscratch/sd/j/josephrb/"):]
                    q.parent.mkdir(parents=True, exist_ok=True)
                    if k == which and kind == "dir":
                        q.mkdir()
                    elif k == which and kind == "missing":
                        pass
                    elif k == which and kind == "link":
                        (scr / "zz-real").write_bytes(b"x")
                        q.symlink_to(scr / "zz-real")
                    else:
                        q.write_bytes(b"x")
                return subprocess.run(["bash", "-c", local], capture_output=True, text=True)
            self.assertEqual(lay().returncode, 0)
            for kind, word in (("dir", "NOT-A-REGULAR-FILE"), ("missing", "MISSING"), ("link", "SYMLINK-COMPONENT")):
                with self.subTest(kind=kind):
                    p = lay(kind)
                    self.assertEqual(p.returncode, 1, p.stdout + p.stderr)
                    self.assertIn(word, p.stdout)

    def test_cert_too_short_refuses_before_any_call(self):
        r = self.make(cert_hours=0)
        rc, out = self.submit(r)
        self.assertEqual(rc, 4, out)
        self.assertEqual(r.calls(), [])

    def test_test_only_refusal(self):
        r = self.make({"test_only_rc": 1})
        rc, out = self.submit(r)
        self.assertEqual(rc, 6, out)
        self.assertIn("sbatch --test-only refused", out)
        self.assertFalse(any("git clone" in c or "sbatch --parsable" in c for c in r.calls()))

    def test_no_registration_row_is_reported(self):
        r = self.make({"reg_rows": ""})
        rc, out = self.submit(r)
        self.assertEqual(rc, 6, out)
        self.assertIn("IS submitted and logged, but no sacct row", out)
        self.assertEqual(r.sublog.read_text(), f"12345 1200 {NAME}\n")
        self.assertEqual(sum("sacct -X -n -P -j 12345 -o JobID,JobName,State" in c for c in r.calls()), 2)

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
        # 12-15: the m3246_g gate (half the balance): 0.5 left -> half 0.25 < 0.33 refuses; 0.7 left -> 0.35 passes
        for left, want in (("119.5", 7), ("119.3", 0)):
            with self.subTest(left=left):
                iris = re.sub(r"^(m3246_g\s+\S+\s+\S+\s+)(\S+)(\s+)(\S+)", lambda m: f"{m[1]}{left}{m[3]}120.0",
                              O3.IRIS_1205, count=1, flags=re.M)
                self.assertNotEqual(iris, O3.IRIS_1205)
                r = self.make({"iris": iris})
                rc, out = self.submit(r)
                self.assertEqual(rc, want, out)
                if want:   # a refusal prints the gate's last line only
                    self.assertIn("the job holds 0.33 node-h > half the m3246_g balance 0.5", out)
                else:
                    self.assertIn("remaining 0.7 node-h; this job holds 0.33", out)
                self.assertEqual(any("sbatch --parsable" in c for c in r.calls()), not want)

    def test_out_exists_refuses(self):
        r = self.make()
        r.out.mkdir()
        rc, out = self.submit(r)
        self.assertEqual(rc, 3, out)
        self.assertEqual(r.calls(), [])


def _cells(cfg, name):
    """(rho, label, assigned) for one vertex, deterministic and producer-shaped (pvl_lib.gated_shape_ratio): a few
    noisy/off cells, and for a config pz_max every cell above it off (pvl_ratios.py:119-124)."""
    import numpy as np
    i = np.arange(NC)
    rho = 1.0 + 0.01 * ((i * 7 + len(name)) % 11 - 5)
    label = np.where(i % 13 == 0, "off", np.where(i % 17 == 0, "noisy", np.where(i % 3 == 0, "coarse", "fine")))
    pzm = cfg["vertices"][name].get("pz_max") if name in cfg["vertices"] else None
    if pzm is not None:
        idx = np.unravel_index(i, tuple(len(FINE[a]) - 1 for a in AXES))
        label = np.where(np.asarray(FINE["pz"][1:])[idx[AXES.index("pz")]] > float(pzm), "off", label)
    return rho, label.astype(object), (label == "fine") | (label == "coarse")


def ratio_files(cfg, drop=None, extra=None, inputs=None, bad_vertex=None, edit=None, raw=None, code=None, rows=None,
                top=None):
    """The prep's ratio files as pvl_ratios.py writes them (pvl_ratios.py:66-71,104-157), numerically: r = rho*k and
    _sq r = rho^2*k2 on the assigned cells (1 elsewhere), k and k2 keeping the prior truth weight (pvl_lib.normalize,
    computed here with numpy as the producer does). `edit` changes the parsed ratio records, `raw` replaces a file's
    bytes, `rows` changes ratios.json rows, `top` its top level, before the digests are taken."""
    import numpy as np
    pin = lambda s: {"path": s["path"], "sha256": s["sha256"]}
    rc = cfg["rungs"][RUNG]
    wi = {"npz": pin(rc["npz"]), "cv": pin(rc["nc"]["e"]), "reference": pin(cfg["reference"])}
    wi.update({n: pin(v) for n, v in cfg["vertices"].items()})
    names = list(cfg["vertices"])
    p = 1.0 + (np.arange(NC) % 5)
    base = lambda name, r, **kw: {"schema": "pvl-ratio/1", "vertex": name, "label": name, "axes": list(AXES),
                                  "edges": {a: list(FINE[a]) for a in AXES}, "r": np.asarray(r, float).tolist(), **kw}

    def normalize(rho, a):
        k = p[a].sum() / (p[a] * rho[a]).sum()
        r = np.ones_like(rho)
        r[a] = rho[a] * k
        return r, float(k)
    recs, cells = {"tune_v1.json": base("tune_v1", np.ones(NC), identity=True)}, {}
    for n in names:
        rho, label, a = _cells(cfg, n)
        r, k = normalize(rho, a)
        r2, k2 = normalize(rho ** 2, a)
        cells[n] = (rho, label, r2, k2)
        src = wi[n] if n != bad_vertex else {"path": "x", "sha256": "0" * 64}
        kw = {"k": k, "stat_max": 0.3, "source": src, "reference": wi["reference"]}
        if cfg["vertices"][n].get("pz_max") is not None:
            kw["pz_max_cells"] = float(cfg["vertices"][n]["pz_max"])
        recs[n + ".json"] = base(n, r, **kw)
    if edit:
        edit(recs)
    ser = lambda rec: (json.dumps(rec, indent=1) + "\n").encode()
    files = {f: ser(rec) for f, rec in recs.items()}
    files.update(raw or {})
    sha = {f: hashlib.sha256(b).hexdigest() for f, b in files.items()}
    sq = {}
    for n in names:
        rho, label, r2, k2 = cells[n]
        sq[n + "_sq.json"] = base(n + "_sq", r2, k=k2, fallback_of=n, base_ratio_sha256=sha[n + ".json"])
    if edit:
        edit(sq)
    for f, rec in sq.items():
        files[f] = (raw or {}).get(f, ser(rec))
        sha[f] = hashlib.sha256(files[f]).hexdigest()
    verts = {"tune_v1": {"ratio_file": "tune_v1.json", "ratio_sha256": sha["tune_v1.json"], "identity": True}}
    for n in names:
        rho, label, _r2, _k2 = cells[n]
        verts[n] = {"ratio_file": n + ".json", "ratio_sha256": sha[n + ".json"], "k": recs[n + ".json"].get("k"),
                    "rho": rho.tolist(), "label": list(label),
                    "fallback": {"ratio_file": n + "_sq.json", "ratio_sha256": sha[n + "_sq.json"]}}
        verts[n + "_sq"] = {"ratio_file": n + "_sq.json", "ratio_sha256": sha[n + "_sq.json"], "fallback_of": n}
    if rows:
        rows(verts)
    R = {"schema": "pvl-ratios/1", "rung": RUNG, "axes": list(AXES), "n_cells": NC, "prior_truth_weight": p.tolist(),
         "inputs": inputs or wi, "vertices": verts, "code": code or SHARED["code"]}
    R.update(top or {})
    files["ratios.json"] = ser(R)
    if drop:
        files.pop(drop)
    return {f"prep/ratios/{RUNG}/{f}": b for f, b in files.items()} | (extra or {})


BASE_FILES = {}


def base_files():
    if not BASE_FILES:
        BASE_FILES.update(ratio_files(SHARED["cfg"]))
    return dict(BASE_FILES)


def inv_record(label, script, outcome, **kw):
    """One mnv_guard_inventory/1 line as mnv_guarded_run.write_inventory writes it (its checked fields)."""
    rec = {"schema": "mnv_guard_inventory/1", "label": label, "script": f"{ROOT}/deploy/{script}",
           "script_sha256": SHARED["pins"][script], "guard_installed": True, "refusal_site": None, "outcome": outcome}
    rec.update(kw)
    return (json.dumps(rec) + "\n").encode()


def inv_files(**over):
    d = {"inventory/prep-cdef.jsonl": inv_record("pvl:prep-cdef", f"{K}/check_def139_inputs.py", "child-systemexit:0"),
         f"inventory/prep-ratios-{RUNG}.jsonl": inv_record(f"pvl:prep-ratios-{RUNG}", "nd-unfolding/pv-ladder/pvl_ratios.py", "child-systemexit:0"),
         "logs/env-prep-12345.log": b"env\n"}
    d.update(over)
    return d


def fetch_scenario(rig, files=None, job_out=None, job_err="", state="COMPLETED", qos="gpu_debug", listing=None, account="m3246_g",
                   members=None, inv=None, mirror_extra=None):
    """The job root as the remote holds it, in the mirror: <ROOT>/out/{prep,inventory,logs,tmp}. The listing and the
    tar run for real on it unless `members` is given (a canned tar of the fetchable files plus those members)."""
    cfg = SHARED["cfg"]
    files = base_files() if files is None else files
    inv = inv_files() if inv is None else inv
    out = rig.mirror / "out"
    for d in ("prep/cells", "inventory", "logs", "tmp"):
        (out / d).mkdir(parents=True, exist_ok=True)
    (out / "tmp" / "zz-scratch.bin").write_bytes(b"t")
    for rel, b in {**files, **inv, **(mirror_extra or {})}.items():
        q = out / rel
        q.parent.mkdir(parents=True, exist_ok=True)
        q.write_bytes(b)
    sc = {}
    if members is not None:
        tar = rig.t / "out.tar"
        O3.make_tar(tar, {"./" + rel: b for rel, b in {**files, **inv}.items()} | members)
        sc["tar"] = str(tar)
    rig.sublog.write_text(f"12345 1200 {NAME}\n")
    lst = listing if listing is not None else [
        f"{hashlib.sha256(b).hexdigest()}  ./{rel[len('prep/'):]}" for rel, b in sorted(files.items())
        if rel.startswith("prep/")]
    lines = job_out if job_out is not None else (
        [f"[pvl] config-139 sha256 {SHARED['cfg_sha']}"] + [f"[pvl] {RUNG} {n}: tiers {{}}" for n in cfg["vertices"]]
        + lst + ["[pvl] prep rc=0 end=2026-12-15T01:02:03Z"])
    return sc | {"job_row": f"12345|{NAME}|{state}|0:0|318|billing=256,cpu=256,mem=487802M,node=1|{qos}|{account}|10G\n",
                 "steps_rows": "12345.batch|10G|12G|318\n", "job_out": "\n".join(lines) + "\n", "job_err": job_err}


class TestFetch(RigCase):
    def fetch(self, r, **kw):
        r.set(**fetch_scenario(r, **kw))
        return r.run("fetch", "12345", str(r.out), r.m)

    def refused(self, why, rc_want=7, **kw):
        r = self.make()
        rc, out = self.fetch(r, **kw)
        self.assertEqual(rc, rc_want, (why, out[-1500:]))
        self.assertIn(why, out)
        return r, out

    def nfiles(self):
        return 1 + 1 + 2 * len(SHARED["cfg"]["vertices"])

    def test_good_fetch(self):
        r = self.make()
        rc, out = self.fetch(r)
        self.assertEqual(rc, 0, out)
        self.assertIn(f"EVIDENCE OK: {self.nfiles()} ratio files", out)
        self.assertIn(f"{NC} cells each", out)
        self.assertIn(f"remote re-hash of {self.nfiles()} ratio files and {len(inputs_read())} inputs OK", out)
        tarcall = next(c for c in r.calls() if "tar --null" in c)
        self.assertIn(f"cd {ROOT}/out", tarcall)
        self.assertNotIn("deploy", tarcall)
        self.assertTrue((r.out / "out" / "prep" / "ratios" / RUNG / "ratios.json").is_file())
        self.assertTrue((r.out / "out" / "inventory" / "prep-cdef.jsonl").is_file())
        self.assertFalse((r.out / "out" / "tmp").exists())
        rh = next(c for c in r.calls() if "sha256sum -- /pscratch/" in c)
        self.assertEqual(sorted(rh.split("sha256sum -- ", 1)[1].rstrip('"').split()), inputs_read())
        listing = (r.out / "out-listing.txt").read_text().splitlines()
        cells = [l[:2] for l in listing if l.endswith("|prep/cells")]   # a directory line, as an assertion (mutant run)
        self.assertEqual(cells, ["d|"], "the listing names prep/cells once, as a directory")

    def test_unlogged_job_makes_no_call(self):
        r = self.make()
        rc, out = r.run("fetch", "12345", str(r.out), r.m)
        self.assertEqual(rc, 3, out)
        self.assertEqual(r.calls(), [])

    def test_wrong_qos_or_state(self):
        # 12-15: the CPU job's row (debug on m3246) no longer passes
        for kw in ({"qos": "regular"}, {"state": "FAILED"}, {"qos": "debug"}, {"account": "m3246"},
                   {"qos": "debug", "account": "m3246"}, {"qos": "gpu_regular"}):
            self.refused("is not one COMPLETED 0:0 gpu_debug m3246_g", **kw)

    def test_missing_vertex_file(self):
        name = sorted(SHARED["cfg"]["vertices"])[0]
        self.refused("not exactly the ratio files", files=ratio_files(SHARED["cfg"], drop=name + ".json"))

    def test_a_cells_file_is_refused(self):
        self.refused("not exactly the ratio files",
                     files=ratio_files(SHARED["cfg"], extra={f"prep/cells/{RUNG}.json": b"{}"}))

    def test_listed_sha_must_match(self):
        files = base_files()
        lst = [f"{'0' * 64 if 'tune_v1' in rel else hashlib.sha256(b).hexdigest()}  ./{rel[5:]}"
               for rel, b in sorted(files.items())]
        self.refused("the job listed", listing=lst)

    def test_ratios_inputs_and_code_must_be_the_pins(self):
        cfg = SHARED["cfg"]
        why = "ratios.json: schema, rung, axes, n_cells, inputs or code"
        self.refused(why, files=ratio_files(cfg, inputs={"npz": {"path": "/pscratch/x.npz", "sha256": "1" * 64}}))
        self.refused(why, files=ratio_files(cfg, code={**SHARED["code"], "pvl_lib.py": "2" * 64}))
        self.refused("is not a usable ratio of the config vertex at its pins",
                     files=ratio_files(cfg, bad_vertex=sorted(cfg["vertices"])[0]))

    def test_unusable_ratio_content(self):
        """read 1 of stages 1+2: the content row_weight and the 139 table need, file by file."""
        cfg = SHARED["cfg"]
        v = sorted(cfg["vertices"])[0]

        def put(f, **kw):
            return lambda recs: recs[f].update(kw) if f in recs else None
        cases = [
            ("tune_v1.json is not the identity", dict(edit=put("tune_v1.json", identity=False))),
            ("tune_v1.json is not the identity", dict(edit=put("tune_v1.json", r=[1.0] * (NC - 1) + [1.5]))),
            ("tune_v1.json is not the identity", dict(raw={"tune_v1.json": b"not json\n"})),
            (f"{v}.json is not a usable ratio", dict(edit=put(f"{v}.json", r=[1.01] * (NC - 1)))),
            (f"{v}.json is not a usable ratio", dict(edit=put(f"{v}.json", r=[1.01] * (NC - 1) + [-0.5]))),
            (f"{v}.json is not a usable ratio", dict(edit=put(f"{v}.json", r=[1.01] * (NC - 1) + [0]))),
            (f"{v}.json is not a usable ratio", dict(edit=put(f"{v}.json", k=0))),
            (f"{v}.json is not a usable ratio", dict(edit=put(f"{v}.json", axes=AXES[::-1]))),
            (f"{v}.json is not a usable ratio", dict(edit=put(f"{v}.json", edges={a: FINE[a][:-1] for a in AXES}))),
            (f"{v}.json is not a usable ratio", dict(edit=put(f"{v}.json", schema="pvl-ratio/2"))),
            (f"{v}_sq.json is not a usable fallback", dict(edit=put(f"{v}_sq.json", fallback_of="zz"))),
            (f"{v}_sq.json is not a usable fallback", dict(edit=put(f"{v}_sq.json", base_ratio_sha256="3" * 64))),
            (f"{v}_sq.json is not a usable fallback", dict(edit=put(f"{v}_sq.json", r=[1.02] * (NC - 1) + [float("nan")]))),
            (f"{v}_sq.json is not a usable fallback", dict(edit=put(f"{v}_sq.json", r=[1.02] * (NC - 1) + [float("inf")]))),
            (f"{v}.json is not a usable ratio", dict(edit=put(f"{v}.json", r=[1.01] * (NC - 1) + ["1.01"]))),
        ]
        for why, kw in cases:
            with self.subTest(why=why, kw=sorted(kw)):
                self.refused(why, files=ratio_files(cfg, **kw))

    def test_prep_lines(self):
        cfg_line = f"[pvl] config-139 sha256 {SHARED['cfg_sha']}"
        files = base_files()
        lst = [f"{hashlib.sha256(b).hexdigest()}  ./{rel[5:]}" for rel, b in sorted(files.items())]
        end = "[pvl] prep rc=0 end=2026-12-15T01:02:03Z"
        one_rc, one_cfg = "not exactly one [pvl] prep rc= line", "not exactly one [pvl] config-139 sha256 line"
        bad = "holds a [pvl] refusing, failed or [STOP] line"
        for kw, why in ((dict(job_out=[cfg_line] + lst + ["[pvl] prep rc=1 end=2026-12-15T01:02:03Z"]), one_rc),
                        (dict(job_out=[f"[pvl] config-139 sha256 {'2' * 64}"] + lst + [end]), one_cfg),
                        (dict(job_out=[cfg_line] + lst + [end, end]), one_rc),
                        (dict(job_out=[cfg_line, "[pvl] ratios L-5D-PV failed"] + lst + [end]), bad),
                        (dict(job_err="[pvl] ratios L-5D-PV failed\n"), bad),
                        (dict(job_err="[pvl] refusing: zz\n"), bad),
                        (dict(job_err=f"[pvl] config-139 sha256 {'2' * 64}\n"), one_cfg),
                        (dict(job_err=end + "\n"), one_rc)):
            with self.subTest(why=why, kw=str(kw)[:80]):
                self.refused(why, **kw)

    def test_inventories_required(self):
        lab = f"pvl:prep-ratios-{RUNG}"
        key = f"inventory/prep-ratios-{RUNG}.jsonl"
        script = "nd-unfolding/pv-ladder/pvl_ratios.py"
        inv = {k: b for k, b in inv_files().items() if k != key}
        self.refused(f"no {key} record", inv=inv)
        self.refused("no inventory/prep-cdef.jsonl record", inv=inv_files(**{"inventory/prep-cdef.jsonl": b""}))
        why = f"{key} is not one successful guarded {lab} record at the pinned script"
        good = inv_record(lab, script, "child-systemexit:0")
        for case, b in (("junk", b"not JSON\n"), ("two", good + good), ("label", inv_record("pvl:zz", script, "child-systemexit:0")),
                        ("script", inv_record(lab, script, "child-systemexit:0", script_sha256="4" * 64)),
                        ("outcome", inv_record(lab, script, "child-exception:ValueError")),
                        ("outcome-ok", inv_record(lab, script, "ok")),
                        ("site", inv_record(lab, script, "child-systemexit:0", refusal_site="import-resolution")),
                        ("guard", inv_record(lab, script, "child-systemexit:0", guard_installed=False)),
                        ("schema", inv_record(lab, script, "child-systemexit:0", schema="mnv_guard_inventory/2"))):
            with self.subTest(case=case):
                self.refused(why, inv=inv_files(**{key: b}))

    def test_ratio_numbers_follow_rho_k_and_the_pz_cut(self):
        """read 2 of stages 1+2: the numbers row_weight and the (B) table use, tied to the row's rho, label, k and the
        prior truth weight; no truth cut on this rung; the config's pz_max applied to cells."""
        cfg = SHARED["cfg"]
        cut = [n for n in sorted(cfg["vertices"]) if cfg["vertices"][n].get("pz_max") is not None]
        free = [n for n in sorted(cfg["vertices"]) if cfg["vertices"][n].get("pz_max") is None]
        self.assertTrue(cut and free, "the fixture config needs a vertex with and one without pz_max")
        v, f = cut[0], free[0]

        def put(fn, **kw):
            return lambda recs: recs[fn].update(kw) if fn in recs else None

        def scale(fn, x):
            return lambda recs: recs[fn].update(r=[y if y == 1 else y * x for y in recs[fn]["r"]]) if fn in recs else None

        def assign_above(verts):
            import numpy as np
            idx = np.unravel_index(np.arange(NC), tuple(len(FINE[a]) - 1 for a in AXES))
            hi = np.asarray(FINE["pz"][1:])[idx[AXES.index("pz")]]
            i = int(np.nonzero(hi > float(cfg["vertices"][v]["pz_max"]))[0][0])
            verts[v]["label"][i] = "fine"
        rel = "r is not rho*k / rho^2*k2 on the assigned cells and 1 elsewhere"
        cases = [
            (f"{v}: a truth cut, or pz_max_cells not the config pz_max",
             dict(edit=put(f"{v}.json", truth_cut={"axis": "bogus", "below": 1}))),
            (f"{f}: a truth cut, or pz_max_cells not the config pz_max",
             dict(edit=put(f"{f}_sq.json", truth_cut={"axis": "pz", "below": 10.0}))),
            (f"{v}: a truth cut, or pz_max_cells not the config pz_max", dict(edit=put(f"{v}.json", pz_max_cells=20.0))),
            (f"{f}: a truth cut, or pz_max_cells not the config pz_max", dict(edit=put(f"{f}.json", pz_max_cells=10.0))),
            (f"{v}: a cell above pz_max", dict(rows=assign_above)),
            (f"{v}.json / {v}_sq.json: {rel}", dict(edit=scale(f"{v}_sq.json", 1.0001))),
            (f"{f}.json / {f}_sq.json: {rel}", dict(edit=scale(f"{f}.json", 0.999))),
            (f"{f}: k or k2 does not keep the prior truth weight",
             dict(top={"prior_truth_weight": [1.0] * NC})),
            (f"ratios.json row {f}: no rho/label on the grid, or k unlike its file",
             dict(rows=lambda vs: vs[f].update(k=vs[f]["k"] * 2))),
            (f"ratios.json row {f}: no rho/label on the grid, or k unlike its file",
             dict(rows=lambda vs: vs[f].update(label=vs[f]["label"][:-1]))),
            (f"{f}.json is not a usable ratio of the config vertex at its pins",
             dict(edit=put(f"{f}.json", reference={"path": "/pscratch/zz.npz", "sha256": "5" * 64}))),
            (f"{f}_sq.json is not a usable fallback", dict(edit=put(f"{f}_sq.json", k=0))),
            ("ratios.json: schema, rung, axes, n_cells, inputs or code", dict(top={"n_cells": NC - 1})),
        ]
        for why, kw in cases:
            with self.subTest(why=why):
                self.refused(why, files=ratio_files(cfg, **kw))

    def test_input_walk_refuses_a_link_after_the_job(self):
        r = self.make()
        sc = fetch_scenario(r)
        r.set(**sc, input_link=inputs_read()[0])
        rc, out = r.run("fetch", "12345", str(r.out), r.m)
        self.assertEqual(rc, 6, out)
        self.assertIn("the remote input walk or sha256 failed", out)

    def test_input_walk_command_run_for_real(self):
        """The fetch's own remote input command, run here with /pscratch/sd/j/josephrb rewritten to a temp scratch:
        regular files are hashed; a symlinked component or a directory refuses before any hash."""
        r = self.make()
        rc, out = self.fetch(r)
        self.assertEqual(rc, 0, out)
        call = next(c for c in r.calls() if "sha256sum -- /pscratch/" in c)
        cmd = call[call.index("/usr/bin/env -i"):]
        with tempfile.TemporaryDirectory() as td:
            scr = Path(td) / "scr"
            local = cmd.replace("/pscratch/sd/j/josephrb", str(scr))

            def lay(kind=None):
                if scr.exists():
                    shutil.rmtree(scr)
                scr.mkdir()
                for k, pth in enumerate(inputs_read()):
                    q = scr / pth[len("/pscratch/sd/j/josephrb/"):]
                    q.parent.mkdir(parents=True, exist_ok=True)
                    if k == 0 and kind == "dir":
                        q.mkdir()
                    elif k == 0 and kind == "link":
                        (scr / "zz-real").write_bytes(b"x")
                        q.symlink_to(scr / "zz-real")
                    else:
                        q.write_bytes(b"x")
                return subprocess.run(["bash", "-c", local], capture_output=True, text=True)
            p = lay()
            self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
            self.assertEqual(len(p.stdout.splitlines()), len(inputs_read()))
            for kind, word in (("dir", "INPUT-NOT-REGULAR"), ("link", "INPUT-LINK")):
                with self.subTest(kind=kind):
                    p = lay(kind)
                    self.assertEqual(p.returncode, 1, p.stdout + p.stderr)
                    self.assertIn(word, p.stdout)
                    self.assertNotRegex(p.stdout, r"[0-9a-f]{64}  ")

    def test_listing_must_equal_the_fetch(self):
        self.refused("the fetch is not every file of <ROOT>/out", mirror_extra={"prep/zz.npz": b"z"})
        self.refused("not only the directories prep, inventory, logs and tmp", mirror_extra={"zz-other/x.log": b"z"})
        self.refused("not only the directories prep, inventory, logs and tmp", mirror_extra={"zz-top.json": b"{}"})

    def test_listing_sizes_equal_the_fetch(self):
        """A canned tar; the remote log then grows: the listing's size is not the fetched size."""
        r = self.make()
        r.set(**fetch_scenario(r, members={}))
        (r.mirror / "out" / "logs" / "env-prep-12345.log").write_bytes(b"env, and more\n")
        rc, out = r.run("fetch", "12345", str(r.out), r.m)
        self.assertEqual(rc, 7, out)
        self.assertIn("logs/env-prep-12345.log: fetched 4 bytes, listed 14", out)

    def test_listing_refuses_a_link(self):
        r = self.make()
        sc = fetch_scenario(r)
        (r.mirror / "out" / "logs" / "zz-link.log").symlink_to(r.mirror / "out" / "logs" / "env-prep-12345.log")
        r.set(**sc)
        rc, out = r.run("fetch", "12345", str(r.out), r.m)
        self.assertEqual(rc, 7, out)
        self.assertIn("is of type l, not a file or a directory", out)

    def test_a_large_output_is_not_fetched_and_refuses(self):
        r = self.make()
        sc = fetch_scenario(r)
        with open(r.mirror / "out" / "prep" / "zz-big.json", "wb") as f:
            f.truncate(65 << 20)                                     # sparse: 65 MiB listed, no disk
        r.set(**sc)
        rc, out = r.run("fetch", "12345", str(r.out), r.m)
        self.assertEqual(rc, 7, out)
        self.assertIn("the fetch is not every file of <ROOT>/out", out)
        self.assertFalse((r.out / "out" / "prep" / "zz-big.json").exists())

    def test_remote_rehash_must_match(self):
        """A canned tar of the job's files; the remote copy then changes, at the SAME size: only the re-hash sees it."""
        r = self.make()
        r.set(**fetch_scenario(r, members={}))
        q = r.mirror / "out" / "prep" / "ratios" / RUNG / "tune_v1.json"
        b = q.read_bytes()
        q.write_bytes(b.replace(b'"label": "tune_v1"', b'"label": "tune_v2"', 1))
        self.assertEqual(len(q.read_bytes()), len(b))
        self.assertNotEqual(q.read_bytes(), b)
        rc, out = r.run("fetch", "12345", str(r.out), r.m)
        self.assertEqual(rc, 7, out)
        self.assertIn("the remote ratio files differ from the fetched digests", out)

    def test_input_rehash_after_the_job(self):
        r = self.make()
        sc = fetch_scenario(r)
        r.set(**sc, input_bad=inputs_read()[-1])
        rc, out = r.run("fetch", "12345", str(r.out), r.m)
        self.assertEqual(rc, 7, out)
        self.assertIn("an input is not at its config-139.json pin after the job", out)

    def test_remote_stat_refuses_links(self):
        r = self.make()
        r.set(**fetch_scenario(r))
        q = r.mirror / "out" / "prep" / "ratios" / RUNG / "tune_v1.json"
        os.link(q, r.t / "extra-link")
        rc, out = r.run("fetch", "12345", str(r.out), r.m)
        self.assertEqual(rc, 7, out)
        self.assertIn("not a regular single-link file", out)

    def test_tar_members_refused(self):
        for m in ({"./deploy/x.json": b"{}"}, {"./prep/x.npz": b"z"}, {"./top.json": b"{}"}, {"./logs/x.json": b"{}"},
                  {"./prep/../../x.json": b"{}"}, {"prep/y.json": b"{}"}, {"./tmp/x.log": b"x"}):
            with self.subTest(member=sorted(m)):
                self.refused("REFUSED: tar member", members=m)

    def test_tar_link_duplicate_and_size_refused(self):
        import tarfile
        for kind in ("symlink", "hardlink", "duplicate", "big"):
            with self.subTest(kind=kind):
                r = self.make()
                sc = fetch_scenario(r, members={})
                tar = r.t / "zz.tar"
                with tarfile.open(tar, "w") as t:
                    t.add(str(r.mirror / "out" / "inventory" / "prep-cdef.jsonl"), arcname="./inventory/prep-cdef.jsonl")
                    ti = tarfile.TarInfo("./logs/zz.log")
                    if kind == "symlink":
                        ti.type, ti.linkname = tarfile.SYMTYPE, "/etc/passwd"
                        t.addfile(ti)
                    elif kind == "hardlink":
                        ti.type, ti.linkname = tarfile.LNKTYPE, "./inventory/prep-cdef.jsonl"
                        t.addfile(ti)
                    elif kind == "duplicate":
                        t.add(str(r.mirror / "out" / "inventory" / "prep-cdef.jsonl"), arcname="./inventory/prep-cdef.jsonl")
                    else:
                        ti.size = 64 << 20
                        with open("/dev/zero", "rb") as z:
                            t.addfile(ti, z)
                sc["tar"] = str(tar)
                r.set(**sc)
                rc, out = r.run("fetch", "12345", str(r.out), r.m)
                self.assertEqual(rc, 7, out)
                self.assertIn("extract:", out)
                self.assertFalse((r.out / "out" / "logs" / "zz.log").exists())

    def test_stop_line(self):
        cfg_line = f"[pvl] config-139 sha256 {SHARED['cfg_sha']}"
        r, out = self.refused("[STOP] something", rc_want=8, job_out=[cfg_line, "[STOP] something"])
        self.assertTrue((r.out / "STOP-LINES.txt").read_text().startswith("[STOP] something"))

    def test_stop_line_on_stderr_is_a_stop(self):
        # KI 129 (read 2's MINOR): a [STOP] on the job's stderr is a STOP (exit 8, saved and printed), no longer exit 7
        cfg_line = f"[pvl] config-139 sha256 {SHARED['cfg_sha']}"
        r, out = self.refused("the job STOPped", rc_want=8, job_out=[cfg_line], job_err="[STOP] zz in stderr\n")
        self.assertEqual((r.out / "STOP-LINES.txt").read_text(), "[STOP] zz in stderr\n")


if __name__ == "__main__":
    unittest.main(verbosity=2)
